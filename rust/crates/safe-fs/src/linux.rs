use super::staging::transaction_name;
use super::{
    Directory, EntryKind, FileAccess, FileIdentity, ObjectInfo, PublishError, VerifiedFile, denied,
};
use std::collections::{HashMap, VecDeque};
use std::ffi::{CString, OsStr, OsString, c_char, c_int};
use std::fs::{File, OpenOptions};
use std::io::{self, Read};
use std::os::fd::{AsRawFd, FromRawFd};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

// Linux UAPI differs between x86_64 and arm64 for these two flags.
#[cfg(target_arch = "x86_64")]
const O_DIRECTORY: c_int = 0x10000;
#[cfg(target_arch = "x86_64")]
const O_NOFOLLOW: c_int = 0x20000;
#[cfg(target_arch = "aarch64")]
const O_DIRECTORY: c_int = 0x4000;
#[cfg(target_arch = "aarch64")]
const O_NOFOLLOW: c_int = 0x8000;
const O_CLOEXEC: c_int = 0x80000;
const O_NONBLOCK: c_int = 0x800;
const O_PATH: c_int = 0x200000;
const FUSE_SUPER_MAGIC: i64 = 0x6573_5546;

// x86_64 and aarch64 Linux statfs, including the reserved libc fields.
#[repr(C)]
#[derive(Default)]
struct StatFs {
    fs_type: i64,
    block_size: i64,
    counts: [u64; 5],
    fsid: [i32; 2],
    name_length: i64,
    fragment_size: i64,
    flags: i64,
    spare: [i64; 4],
}

const _: () = assert!(size_of::<StatFs>() == 120);

#[repr(C)]
struct ExportHandle {
    length: u32,
    kind: c_int,
    payload: [u8; 20],
}

// The stable 256-byte kernel UAPI reserves the tail for extension. The
// filesystem reports which requested fields it could actually supply.
#[derive(Default)]
#[repr(C)]
struct Statx {
    mask: u32,
    _block_size: u32,
    _attributes: u64,
    links: u32,
    uid: u32,
    _gid: u32,
    mode: u16,
    _spare: u16,
    inode: u64,
    _size_blocks_times_and_rdev: [u64; 12],
    device_major: u32,
    device_minor: u32,
    mount_id: u64,
    _remaining: [u64; 13],
}

const _: () = assert!(size_of::<Statx>() == 256);
const _: () = assert!(std::mem::offset_of!(Statx, device_major) == 136);
const _: () = assert!(std::mem::offset_of!(Statx, mount_id) == 144);
const _: () = assert!(std::mem::offset_of!(Statx, inode) == 32);

unsafe extern "C" {
    fn fcntl(fd: c_int, command: c_int, ...) -> c_int;
    fn fstatfs(fd: c_int, result: *mut StatFs) -> c_int;
    fn name_to_handle_at(
        fd: c_int,
        path: *const c_char,
        handle: *mut ExportHandle,
        mount_id: *mut c_int,
        flags: c_int,
    ) -> c_int;
    fn fgetxattr(
        fd: c_int,
        name: *const c_char,
        value: *mut std::ffi::c_void,
        size: usize,
    ) -> isize;
    fn openat(dirfd: c_int, path: *const c_char, flags: c_int, ...) -> c_int;
    fn mkdirat(dirfd: c_int, path: *const c_char, mode: u32) -> c_int;
    fn unlinkat(dirfd: c_int, path: *const c_char, flags: c_int) -> c_int;
    fn renameat2(
        from_fd: c_int,
        from: *const c_char,
        to_fd: c_int,
        to: *const c_char,
        flags: u32,
    ) -> c_int;
    fn geteuid() -> u32;
    fn statx(dirfd: c_int, path: *const c_char, flags: c_int, mask: u32, info: *mut Statx)
    -> c_int;
}

pub(super) fn filesystem_type(file: &File) -> io::Result<i64> {
    let mut stats = StatFs::default();
    // SAFETY: the held descriptor and full native output remain live for the call.
    if unsafe { fstatfs(file.as_raw_fd(), &mut stats) } != 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(stats.fs_type)
}

pub(super) fn rename_token(file: &File) -> io::Result<Option<super::RenameToken>> {
    rename_token_on(file, filesystem_type(file)?)
}

pub(super) fn rename_token_on(
    file: &File,
    filesystem: i64,
) -> io::Result<Option<super::RenameToken>> {
    let fd = file.as_raw_fd();
    // The filesystem's export handle contains its inode generation. Unknown
    // layouts and zero generations cannot establish continuity after close.
    let (kind, size, generation) = match filesystem {
        0x0102_1994 => (1, 12, 0),     // tmpfs: generation, 64-bit inode
        0xef53 => (1, 8, 4),           // ext: inode, generation
        0x9123_683e => (0x4d, 20, 16), // btrfs: object, subvolume, generation
        _ => return Ok(None),
    };
    let mut handle = ExportHandle {
        length: 20,
        kind: 0,
        payload: [0; 20],
    };
    let mut mount_id = 0;
    // SAFETY: AT_EMPTY_PATH addresses the borrowed descriptor itself. The C
    // header advertises exactly the number of writable trailing bytes.
    if unsafe { name_to_handle_at(fd, c"".as_ptr(), &mut handle, &mut mount_id, 0x1000) } != 0 {
        let error = io::Error::last_os_error();
        return match error.raw_os_error() {
            Some(1 | 13 | 22 | 38 | 75 | 95) => Ok(None),
            _ => Err(error),
        };
    }
    if handle.kind != kind
        || handle.length != size
        || mount_id <= 0
        || handle.payload[generation..generation + 4] == [0; 4]
    {
        return Ok(None);
    }
    Ok(Some(super::RenameToken {
        mount_id,
        filesystem,
        payload: handle.payload,
    }))
}

pub(super) fn read_directory_attribute(
    directory: &File,
    name: &std::ffi::CStr,
    buffer: &mut [u8],
) -> io::Result<usize> {
    // SAFETY: directory and the NUL-terminated name stay borrowed for the
    // call, and the buffer is writable for exactly the supplied length.
    let count = unsafe {
        fgetxattr(
            directory.as_raw_fd(),
            name.as_ptr(),
            buffer.as_mut_ptr().cast(),
            buffer.len(),
        )
    };
    if count < 0 {
        Err(io::Error::last_os_error())
    } else {
        Ok(count as usize)
    }
}

pub(super) fn open_root(path: &Path) -> io::Result<File> {
    OpenOptions::new()
        .read(true)
        .custom_flags(O_DIRECTORY | O_NOFOLLOW)
        .open(path)
}

fn open_at(parent: &File, name: &OsStr, flags: c_int) -> io::Result<File> {
    let name = CString::new(name.as_bytes())?;
    // SAFETY: parent is borrowed throughout, name is NUL-terminated and the
    // mode is supplied for creation. A successful result is a fresh owned fd.
    let fd = unsafe {
        openat(
            parent.as_raw_fd(),
            name.as_ptr(),
            flags | O_CLOEXEC | O_NOFOLLOW,
            0o600_u32,
        )
    };
    if fd < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: ownership of this new descriptor has not been transferred yet.
    Ok(unsafe { File::from_raw_fd(fd) })
}

pub(super) fn open_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    open_at(parent, name, O_DIRECTORY)
}

pub(super) fn ensure_private_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    check_private_child(parent, ensure_directory(parent, name)?)
}

pub(super) fn open_private_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    check_private_child(parent, open_directory(parent, name)?)
}

fn check_private_child(parent: &File, directory: File) -> io::Result<File> {
    require_private(&directory)?;
    require_same_mount(parent, &directory)?;
    Ok(directory)
}

fn require_same_mount(parent: &File, child: &File) -> io::Result<()> {
    const STATX_MNT_ID: u32 = 0x1000;
    if stat_handle(parent, STATX_MNT_ID)?.mount_id != stat_handle(child, STATX_MNT_ID)?.mount_id {
        return Err(denied("a private profile entry crosses a mount boundary"));
    }
    Ok(())
}

pub(super) fn require_private_member(parent: &File, file: &File) -> io::Result<()> {
    require_private(parent)?;
    require_same_mount(parent, file)?;
    require_private_file(file)
}

pub(super) fn create_private_file(parent: &File, name: &OsStr) -> io::Result<File> {
    require_private(parent)?;
    let file = open_at(parent, name, 2 | 0x40 | 0x80)?; // O_RDWR | O_CREAT | O_EXCL
    require_private_file(&file)?;
    Ok(file)
}

fn require_private_file(file: &File) -> io::Result<()> {
    let stat = stat_handle(file, 0xb)?; // type, mode and owner
    // SAFETY: geteuid takes no pointers and returns this process's effective UID.
    if stat.mode & 0o170777 != 0o100600 || stat.uid != unsafe { geteuid() } {
        return Err(denied("private file requires owner-only read/write access"));
    }
    Ok(())
}

pub(super) fn rename_private_file(
    file: &VerifiedFile,
    destination: &OsStr,
) -> Result<(), PublishError> {
    let parent = &file.parent.0.file;
    require_private(parent).map_err(PublishError::BeforeRename)?;
    let from =
        CString::new(file.name.as_bytes()).map_err(|e| PublishError::BeforeRename(e.into()))?;
    let to =
        CString::new(destination.as_bytes()).map_err(|e| PublishError::BeforeRename(e.into()))?;
    rename_noreplace(parent, &from, parent, &to).map_err(PublishError::RenameOutcomeUnknown)
}

pub(super) fn observe_child_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    open_directory(parent, name)
}

pub(super) fn rename_child_directory(
    parent: &Directory,
    old: &OsStr,
    new: &OsStr,
    expected: &File,
) -> io::Result<()> {
    let witness = info(expected)?;
    witness.require(EntryKind::Directory)?;
    let source = &parent.0.file;
    if entry_info(source, old)?.identity != witness.identity {
        return Err(denied("album directory identity changed"));
    }
    if parent.entry_present(new)? {
        return Err(io::ErrorKind::AlreadyExists.into());
    }
    let from = CString::new(old.as_bytes())?;
    let to = CString::new(new.as_bytes())?;
    let transaction = Transaction::new(parent)?;
    if let Err(error) = rename_noreplace(source, &from, &transaction.directory, c"album") {
        let _ = transaction.remove_directory();
        return Err(error);
    }
    let publish = || {
        if entry_info(&transaction.directory, OsStr::new("album"))?.identity != witness.identity {
            return Err(denied("album directory changed during rename"));
        }
        rename_noreplace(&transaction.directory, c"album", source, &to)
    };
    if let Err(error) = publish() {
        if rename_noreplace(&transaction.directory, c"album", source, &from).is_err() {
            return Err(io::Error::other(
                "album rename requires inspection of the private transaction and original name",
            ));
        }
        transaction.remove_directory()?;
        return Err(error);
    }
    source.sync_all()?;
    transaction.directory.sync_all()?;
    transaction.remove_directory()
}

pub(super) fn ensure_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    let leaf = CString::new(name.as_bytes())?;
    // SAFETY: parent and its single NUL-terminated child name stay borrowed.
    if unsafe { mkdirat(parent.as_raw_fd(), leaf.as_ptr(), 0o700) } != 0 {
        let error = io::Error::last_os_error();
        if error.kind() != io::ErrorKind::AlreadyExists {
            return Err(error);
        }
    }
    open_directory(parent, name)
}

pub(super) fn available_space(file: &File) -> io::Result<u64> {
    // glibc's 64-bit statvfs layout on both supported Linux targets.
    #[repr(C)]
    #[derive(Default)]
    struct StatVfs {
        block_size: u64,
        fragment_size: u64,
        blocks: u64,
        blocks_free: u64,
        blocks_available: u64,
        files: u64,
        files_free: u64,
        files_available: u64,
        fsid: u64,
        flags: u64,
        name_max: u64,
        tail: [u32; 6],
    }
    unsafe extern "C" {
        fn fstatvfs(fd: c_int, result: *mut StatVfs) -> c_int;
    }
    let mut stats = StatVfs::default();
    // SAFETY: the borrowed file descriptor is valid and the output has the native layout.
    if unsafe { fstatvfs(file.as_raw_fd(), &mut stats) } != 0 {
        return Err(io::Error::last_os_error());
    }
    stats
        .blocks_available
        .checked_mul(stats.fragment_size)
        .ok_or_else(|| io::Error::other("invalid volume capacity"))
}

fn stat_handle(file: &File, required: u32) -> io::Result<Statx> {
    let mut metadata = Statx::default();
    // SAFETY: AT_EMPTY_PATH queries this borrowed descriptor. The buffer has
    // the UAPI size and alignment on both supported targets.
    if unsafe {
        statx(
            file.as_raw_fd(),
            c"".as_ptr(),
            0x1000,
            required,
            &mut metadata,
        )
    } != 0
    {
        return Err(io::Error::last_os_error());
    }
    if metadata.mask & required != required {
        return Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "filesystem omitted required identity or metadata fields",
        ));
    }
    Ok(metadata)
}

pub(super) fn info(file: &File) -> io::Result<ObjectInfo> {
    // Match the legacy required field mask and also require ctime.
    let metadata = stat_handle(file, 0x747 | 0x80)?;
    let kind = match metadata.mode & 0xf000 {
        0x8000 => EntryKind::File,
        0x4000 => EntryKind::Directory,
        0xa000 => return Err(denied("symbolic links are outside the watch grant")),
        _ => EntryKind::Other,
    };
    Ok(ObjectInfo {
        kind,
        identity: FileIdentity {
            volume: (u64::from(metadata.device_major) << 32) | u64::from(metadata.device_minor),
            file: metadata.inode.into(),
        },
        links: metadata.links.into(),
    })
}

pub(super) fn open_entry_for_metadata(parent: &File, name: &OsStr) -> io::Result<File> {
    open_at(parent, name, O_PATH)
}

pub(super) use open_entry_for_metadata as observe_child_file;

pub(super) fn is_unlinked(file: &File) -> io::Result<bool> {
    Ok(info(file)?.links == 0)
}

pub(super) fn entry_info(parent: &File, name: &OsStr) -> io::Result<ObjectInfo> {
    info(&open_entry_for_metadata(parent, name)?)
}

fn proc_fd(file: &File) -> String {
    format!("/proc/self/fd/{}", file.as_raw_fd())
}

pub(super) fn read_pinned(pin: &File) -> io::Result<File> {
    let readable = OpenOptions::new()
        .read(true)
        .custom_flags(O_NONBLOCK)
        .open(proc_fd(pin))?;
    readable.try_lock_shared()?;
    Ok(readable)
}

pub(super) fn write_pinned(pin: &File) -> io::Result<File> {
    // Opening the pinned object grants write access without truncating it.
    OpenOptions::new()
        .write(true)
        .custom_flags(O_NONBLOCK)
        .open(proc_fd(pin))
}

pub(super) fn rename_link(
    parent: &File,
    source: &OsStr,
    destination: &OsStr,
    expected: FileIdentity,
) -> Result<(), PublishError> {
    let current = entry_info(parent, source).map_err(PublishError::BeforeRename)?;
    if current.kind != EntryKind::File || current.links != 2 || current.identity != expected {
        return Err(PublishError::BeforeRename(denied(
            "private source link changed",
        )));
    }
    let from = CString::new(source.as_bytes()).map_err(|e| PublishError::BeforeRename(e.into()))?;
    let to =
        CString::new(destination.as_bytes()).map_err(|e| PublishError::BeforeRename(e.into()))?;
    rename_noreplace(parent, &from, parent, &to).map_err(PublishError::RenameOutcomeUnknown)
}

pub(super) fn change_stamp(file: &File) -> io::Result<[u8; 16]> {
    use std::os::unix::fs::MetadataExt;
    let metadata = file.metadata()?;
    let mut stamp = [0; 16];
    stamp[..8].copy_from_slice(&metadata.ctime().to_be_bytes());
    stamp[8..].copy_from_slice(&metadata.ctime_nsec().to_be_bytes());
    Ok(stamp)
}

/// Pins the exact empty private containers that may accompany verified
/// originals during a Linux album-directory move.
pub struct AlbumMoveContents {
    containers: HashMap<OsString, File>,
    expected_files: usize,
    entry_limit: usize,
}

impl AlbumMoveContents {
    /// Repeat the complete bounded inspection. A newly substituted empty
    /// directory at the same internal name cannot inherit the original pin.
    pub fn verify(&self, dir: &Directory) -> io::Result<()> {
        let current = dir.observe_album_move(self.expected_files, self.entry_limit)?;
        if self.containers.len() != current.containers.len() {
            return Err(denied("the private album containers changed"));
        }
        for (name, pin) in &self.containers {
            let now = current
                .containers
                .get(name)
                .ok_or_else(|| denied("a private album container moved"))?;
            if info(pin)?.identity != info(now)?.identity {
                return Err(denied("a private album container was replaced"));
            }
        }
        Ok(())
    }
}

fn transaction_component(name: &OsStr) -> bool {
    name.as_bytes()
        .strip_prefix(super::INTERNAL_PREFIX.as_bytes())
        .is_some_and(|s| s.len() == 32 && s.iter().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')))
}

fn transaction_names(parent: &File, remaining: &mut usize) -> io::Result<Vec<OsString>> {
    let mut names = Vec::new();
    enumerate(parent, |name| {
        *remaining = remaining
            .checked_sub(1)
            .ok_or_else(|| denied("album recovery search limit reached"))?;
        if transaction_component(&name) {
            names.push(name);
        }
        Ok(())
    })?;
    Ok(names)
}

fn recovery_directory(
    parent: &File,
    name: &OsStr,
    mount: u64,
    private: bool,
) -> io::Result<Option<File>> {
    let pin = match open_at(parent, name, O_PATH | O_DIRECTORY) {
        Ok(pin) => pin,
        Err(e)
            if matches!(
                e.kind(),
                io::ErrorKind::NotFound | io::ErrorKind::NotADirectory
            ) =>
        {
            return Ok(None);
        }
        Err(e) => return Err(e),
    };
    if stat_handle(&pin, 0x1000)?.mount_id != mount {
        return Ok(None);
    }
    if private {
        match require_private(&pin) {
            Err(e) if e.kind() == io::ErrorKind::PermissionDenied => return Ok(None),
            result => result?,
        }
    }
    Ok(Some(pin))
}

impl Directory {
    /// Locate an interrupted two-step album rename below this held Linux directory.
    /// Both generated transaction directories must still be private and every
    /// component must share the root mount. The limit covers all enumerated names.
    /// The relative path is an observation for recovery; this call moves no entries.
    pub fn staged_album_location(
        &self,
        expected: &[u8; 24],
        entry_limit: usize,
    ) -> io::Result<Option<PathBuf>> {
        let root = &self.0.file;
        let mount = stat_handle(root, 0x1000)?.mount_id;
        let mut remaining = entry_limit;
        let album = OsStr::new("album");
        for outer in transaction_names(root, &mut remaining)? {
            let Some(container) = recovery_directory(root, &outer, mount, true)? else {
                continue;
            };
            for inner in transaction_names(&container, &mut remaining)? {
                let Some(transaction) = recovery_directory(&container, &inner, mount, true)? else {
                    continue;
                };
                let Some(original) = recovery_directory(&transaction, album, mount, false)? else {
                    continue;
                };
                if &info(&original)?.identity.to_bytes() != expected {
                    continue;
                }
                for (parent, name, held, private) in [
                    (&transaction, album, &original, false),
                    (&container, inner.as_os_str(), &transaction, true),
                    (root, outer.as_os_str(), &container, true),
                ] {
                    let current = recovery_directory(parent, name, mount, private)?
                        .ok_or_else(|| denied("the staged album path changed during inspection"))?;
                    if info(&current)?.identity != info(held)?.identity {
                        return Err(denied("the staged album path changed during inspection"));
                    }
                }
                return Ok(Some(Path::new(&outer).join(&inner).join(album)));
            }
        }
        Ok(None)
    }

    /// Count regular files before moving a former album. Completed downloads
    /// can leave empty private transaction containers in a shared parent.
    /// Unknown reserved names, nonempty containers, mounts and other entries
    /// require inspection before the containing directory can move.
    pub fn observe_album_move(
        &self,
        expected_files: usize,
        entry_limit: usize,
    ) -> io::Result<AlbumMoveContents> {
        let parent = &self.0.file;
        const MOUNT_ID: u32 = 0x1000;
        let mount = stat_handle(parent, MOUNT_ID)?.mount_id;
        let mut files = 0;
        let mut containers = HashMap::new();
        let mut remaining = entry_limit;
        enumerate(parent, |name| {
            remaining = remaining
                .checked_sub(1)
                .ok_or_else(|| denied("album directory exceeds the move verification limit"))?;
            if super::internal_name(&name) {
                if !transaction_component(&name) {
                    return Err(denied("album contains an unrelated reserved entry"));
                }
                let directory = open_directory(parent, &name)?;
                require_private(&directory)?;
                if stat_handle(&directory, MOUNT_ID)?.mount_id != mount {
                    return Err(denied("album contains a mounted private directory"));
                }
                enumerate(&directory, |_| {
                    Err(denied("album contains a nonempty private transaction"))
                })?;
                check_entry(parent, &name, &directory)?;
                containers.insert(name, directory);
            } else {
                super::validate_child(&name)?;
                let file = open_at(parent, &name, O_PATH)?;
                info(&file)?.require(EntryKind::File)?;
                if stat_handle(&file, MOUNT_ID)?.mount_id != mount {
                    return Err(denied("album contains a mounted file"));
                }
                files += 1;
            }
            Ok(())
        })?;
        if files != expected_files {
            return Err(denied(
                "the previous directory has missing or unrelated entries",
            ));
        }
        Ok(AlbumMoveContents {
            containers,
            expected_files,
            entry_limit,
        })
    }

    /// Flush this held directory after publishing private profile entries.
    pub fn sync_entries(&self) -> io::Result<()> {
        self.0.file.sync_all()
    }

    /// Flush the filesystem containing this directory, including dirty shared
    /// mappings. Unlike sync_entries this can wait for unrelated writes on the
    /// same filesystem. Use only when opening a file would disturb live locks.
    pub fn sync_filesystem(&self) -> io::Result<()> {
        unsafe extern "C" {
            fn syncfs(fd: c_int) -> c_int;
        }
        // SAFETY: Linux syncfs borrows the live directory descriptor for the
        // synchronous call. It does not retain the fd or access Rust memory.
        if unsafe { syncfs(self.0.file.as_raw_fd()) } != 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(())
    }

    /// Observe this pinned directory for comparison within a protected namespace.
    pub fn directory_identity(&self) -> io::Result<FileIdentity> {
        Ok(info(&self.0.file)?.identity)
    }

    /// Identify a FUSE view through the held directory, independently of its path.
    pub fn is_fuse(&self) -> io::Result<bool> {
        Ok(filesystem_type(&self.0.file)? == FUSE_SUPER_MAGIC)
    }

    /// Inspect one ordinary file through an O_PATH descriptor. This does not open
    /// a separate readable SQLite descriptor or disturb process-associated locks.
    pub fn single_link_identity(&self, name: &OsStr) -> io::Result<FileIdentity> {
        super::validate_child(name)?;
        let object = entry_info(&self.0.file, name)?;
        object.require(EntryKind::File)?;
        if object.links != 1 {
            return Err(denied("expected an ordinary single-link file"));
        }
        Ok(object.identity)
    }
}

// The rename and both newly created directory entries must be durable
// before SQLite can replace the mapping, even after an interrupted move.
fn sync_recovery_move(parent: &File, area: &File, recovery: &File) -> io::Result<()> {
    recovery.sync_all()?;
    area.sync_all()?;
    parent.sync_all()
}

pub(super) fn recovered_file(
    parent: &File,
    area_name: &OsStr,
    generation: &OsStr,
    leaf: &OsStr,
    confirm: bool,
) -> io::Result<File> {
    let area = open_private_directory(parent, area_name)?;
    let dir = open_private_directory(&area, generation)?;
    let file = open_at(&dir, leaf, O_PATH)?;
    require_same_mount(&dir, &file)?;
    if confirm {
        sync_recovery_move(parent, &area, &dir)?;
    }
    check_entry(&dir, leaf, &file)?;
    check_entry(&area, generation, &dir)?;
    check_entry(parent, area_name, &area)?;
    Ok(file)
}

// Linux x86_64 and aarch64 UAPI. A shared flock alone cannot exclude a
// writer that doesn't participate in the locking protocol.
struct UploadLease(File);

impl UploadLease {
    fn acquire(selected: &VerifiedFile) -> io::Result<Self> {
        const F_SETSIG: c_int = 10;
        const SIGURG: c_int = 23;
        const F_SETLEASE: c_int = 1024;
        const F_RDLCK: c_int = 0;
        const F_SETOWN: c_int = 8;
        // A FUSE lease protects the proxy inode. The Documents portal can
        // grant both flock and a read lease while a host writer holds the
        // backing file. Neither operation then authorizes its removal.
        if filesystem_type(&selected.file)? == FUSE_SUPER_MAGIC {
            return Err(denied(
                "Cannot verify writers through FUSE. Local file retained. Use a directly accessible folder or turn off deletion after upload.",
            ));
        }
        // Use a separate open description. Dropping it releases the lease
        // on every exit, without affecting the upload reader or its clones.
        let file = read_pinned(&selected.file)?;
        if info(&file)?.identity != selected.identity {
            return Err(denied("upload file changed before writer exclusion"));
        }
        // Select a default-ignored notification before acquiring the lease,
        // then clear its owner. No process-wide signal disposition is changed.
        // F_GETLEASE reports a break as soon as a writer requests one.
        for (command, value) in [(F_SETSIG, SIGURG), (F_SETLEASE, F_RDLCK), (F_SETOWN, 0)] {
            // SAFETY: all three commands take a promoted integer argument.
            // The independently opened descriptor stays live across each call.
            if unsafe { fcntl(file.as_raw_fd(), command, value) } == -1 {
                return Err(io::Error::last_os_error());
            }
        }
        Ok(Self(file))
    }

    fn check(&self, selected: &VerifiedFile) -> io::Result<()> {
        const F_GETLEASE: c_int = 1025;
        const F_RDLCK: c_int = 0;
        // SAFETY: F_GETLEASE has no additional argument and self owns the fd.
        if unsafe { fcntl(self.0.as_raw_fd(), F_GETLEASE) } != F_RDLCK
            || !info(&self.0)?.agrees_with_entry(selected.identity, &info(&selected.file)?)
        {
            return Err(denied("upload file changed or requested for writing"));
        }
        Ok(())
    }
}

impl VerifiedFile {
    /// Retain the same inode, including future writes through existing handles,
    /// under its original filename in a fresh, excluded recovery directory.
    pub fn move_to_recovery(
        &self,
        area: super::RecoveryArea,
        generation: &[u8; 32],
    ) -> Result<(), PublishError> {
        use PublishError::{AfterRename, BeforeRename, RenameOutcomeUnknown};
        let parent = &self.parent.0.file;
        let area_name = area.name();
        let name = super::staging::recovery_generation(generation);
        let prepare = || -> io::Result<_> {
            if !self.is_current_single_link()? {
                return Err(denied("media identity changed before recovery"));
            }
            let area = ensure_private_directory(parent, area_name)?;
            check_entry(parent, area_name, &area)?;
            let recovery = ensure_private_directory(&area, &name)?;
            if super::entry_present_at(&recovery, &self.name)? {
                return Err(io::ErrorKind::AlreadyExists.into());
            }
            let leaf = CString::new(self.name.as_bytes())?;
            Ok((area, recovery, leaf))
        };
        let (area, recovery, leaf) = prepare().map_err(BeforeRename)?;
        rename_noreplace(parent, &leaf, &recovery, &leaf).map_err(RenameOutcomeUnknown)?;
        let verify = || {
            let moved = entry_info(&recovery, &self.name)?;
            if moved.links != 1 || !info(&self.file)?.agrees_with_entry(self.identity, &moved) {
                return Err(denied("media identity changed during recovery"));
            }
            check_entry(&area, &name, &recovery)?;
            check_entry(parent, area_name, &area)
        };
        if let Err(error) = verify() {
            // A different public entry may have won the race to the initial
            // rename. Never unlink it or overwrite a newly occupied public name.
            if rename_noreplace(&recovery, &leaf, parent, &leaf).is_err() {
                return Err(AfterRename(io::Error::other(format!(
                    "inspect the original name and the recovery folder {}/{}",
                    area_name.to_string_lossy(),
                    name.to_string_lossy()
                ))));
            }
            return Err(AfterRename(error));
        }
        sync_recovery_move(parent, &area, &recovery).map_err(AfterRename)?;
        verify().map_err(AfterRename)
    }

    /// Probe whether an upload cleanup retry can exclude writers right now.
    /// This guard ends before any network request and never authorizes deletion.
    pub fn check_upload_cleanup(&self) -> io::Result<()> {
        UploadLease::acquire(self)?.check(self)
    }

    /// Recheck the confirmed original with writers excluded through quarantine.
    pub fn delete_after_upload<E: From<io::Error>>(
        &mut self,
        verify: impl FnOnce(&mut Self) -> Result<(), E>,
    ) -> Result<(), E> {
        let lease = UploadLease::acquire(self)?;
        lease.check(self)?;
        verify(self)?;
        lease.check(self)?;
        self.quarantine_and_remove(Some(&lease))?;
        Ok(())
    }

    /// Remove a private file whose contents are controlled by the caller.
    pub fn delete_current(&self) -> io::Result<()> {
        self.quarantine_and_remove(None)
    }

    fn quarantine_and_remove(&self, lease: Option<&UploadLease>) -> io::Result<()> {
        if !self.is_current_single_link()? {
            return Err(denied("media identity changed before deletion"));
        }
        let quarantine = Transaction::new(&self.parent)?;
        let from = CString::new(self.name.as_bytes())?;
        let source = &self.parent.0.file;
        if let Err(error) = rename_noreplace(source, &from, &quarantine.directory, c"entry") {
            // An indeterminate network result may have moved the object. Removing
            // an empty private directory cannot discard a quarantined file.
            let _ = quarantine.remove_directory();
            return Err(error);
        }
        let remove = || -> io::Result<()> {
            let moved = entry_info(&quarantine.directory, OsStr::new("entry"))?;
            if moved.links != 1 || !info(&self.file)?.agrees_with_entry(self.identity, &moved) {
                return Err(denied("media entry changed during quarantine"));
            }
            if let Some(lease) = lease {
                lease.check(self)?;
            }
            unlink_private(&quarantine.directory, OsStr::new("entry"), &self.file, 0)
        };
        if let Err(error) = remove() {
            if rename_noreplace(&quarantine.directory, c"entry", source, &from).is_err() {
                return Err(io::Error::other(
                    "local deletion requires inspection of the private quarantine and original name",
                ));
            }
            quarantine.remove_directory()?;
            return Err(error);
        }
        source.sync_all()?;
        quarantine.directory.sync_all()?;
        quarantine.remove_directory()
    }

    /// Flush the held original before recording a durable configuration decision.
    pub fn sync_contents(&self) -> io::Result<()> {
        self.file.sync_all()
    }

    /// Exchange two distinct, single-link files using their pinned parents. The caller
    /// must exclusively control both private directories, names, mounts and file contents
    /// throughout the call. The kernel exchanges names unconditionally after verification,
    /// so this operation cannot authorize a replacement in a shared media directory.
    ///
    /// The caller flushes the approved file contents before recording its exchange intent.
    /// Success includes syncing the two parents and checking each file at its new name.
    /// Both handles still refer to their original objects. After a submitted rename error
    /// or a failure following the exchange, reconcile the recorded intent before retrying.
    pub fn exchange_private_entry(&self, other: &VerifiedFile) -> Result<(), PublishError> {
        use PublishError::{AfterRename, BeforeRename, RenameOutcomeUnknown};
        if self.identity == other.identity {
            return Err(BeforeRename(denied("exchange requires two distinct files")));
        }
        if self.identity.volume != other.identity.volume {
            return Err(BeforeRename(io::ErrorKind::CrossesDevices.into()));
        }
        let left = &self.parent.0.file;
        let right = &other.parent.0.file;
        require_private(left).map_err(BeforeRename)?;
        require_private(right).map_err(BeforeRename)?;
        let from = CString::new(self.name.as_bytes()).map_err(|e| BeforeRename(e.into()))?;
        let to = CString::new(other.name.as_bytes()).map_err(|e| BeforeRename(e.into()))?;
        self.verify_exchange_entry(self).map_err(BeforeRename)?;
        other.verify_exchange_entry(other).map_err(BeforeRename)?;

        const RENAME_EXCHANGE: u32 = 2;
        // SAFETY: both checked directory descriptors and both NUL-terminated names
        // remain live until the syscall returns.
        if unsafe {
            renameat2(
                left.as_raw_fd(),
                from.as_ptr(),
                right.as_raw_fd(),
                to.as_ptr(),
                RENAME_EXCHANGE,
            )
        } != 0
        {
            return Err(RenameOutcomeUnknown(io::Error::last_os_error()));
        }
        // Attempt both directory flushes even if the first reports an error.
        left.sync_all().and(right.sync_all()).map_err(AfterRename)?;
        self.verify_exchange_entry(other).map_err(AfterRename)?;
        other.verify_exchange_entry(self).map_err(AfterRename)
    }

    fn verify_exchange_entry(&self, at: &VerifiedFile) -> io::Result<()> {
        let held = info(&self.file)?;
        let named = entry_info(&at.parent.0.file, &at.name)?;
        if held.links != 1 || named.links != 1 || !held.agrees_with_entry(self.identity, &named) {
            return Err(denied("exchange requires the selected single-link file"));
        }
        Ok(())
    }
}

impl Directory {
    /// Move the selected private child directory to a vacant name under this parent.
    /// The caller first flushes the child's data and entries and exclusively controls
    /// the private namespace and its mounts through final verification. The move
    /// syncs the parent and rechecks both names. After submission, reconcile any
    /// error before retrying.
    pub fn rename_private_child(
        &self,
        source: &OsStr,
        child: &Directory,
        destination: &OsStr,
    ) -> Result<(), PublishError> {
        require_private(&self.0.file).map_err(PublishError::BeforeRename)?;
        self.rename_owned_child(source, child, destination)
    }

    /// Publish an owner-only staging directory with one no-replace rename. The
    /// caller controls same-user writers and has verified the parent ancestry.
    /// A sticky parent protects our owned source in a shared directory.
    pub fn publish_staged_directory(
        &self,
        source: &OsStr,
        child: &Directory,
        destination: &OsStr,
    ) -> Result<(), PublishError> {
        let parent = stat_handle(&self.0.file, 0xb).map_err(PublishError::BeforeRename)?;
        // SAFETY: geteuid takes no pointers.
        if (parent.uid != 0 && parent.uid != unsafe { geteuid() })
            || (parent.mode & 0o022 != 0 && parent.mode & 0o1000 == 0)
        {
            return Err(PublishError::BeforeRename(denied(
                "staging parent permits another user to move the source",
            )));
        }
        self.rename_owned_child(source, child, destination)
    }

    fn rename_owned_child(
        &self,
        source: &OsStr,
        child: &Directory,
        destination: &OsStr,
    ) -> Result<(), PublishError> {
        use PublishError::{AfterRename, BeforeRename, RenameOutcomeUnknown};
        super::validate_child(source).map_err(BeforeRename)?;
        super::validate_child(destination).map_err(BeforeRename)?;
        if source == destination {
            return Err(BeforeRename(denied("private directory names must differ")));
        }
        let parent = &self.0.file;
        require_private(&child.0.file).map_err(BeforeRename)?;
        if self.entry_present(destination).map_err(BeforeRename)? {
            return Err(BeforeRename(io::ErrorKind::AlreadyExists.into()));
        }
        let from = CString::new(source.as_bytes()).map_err(|e| BeforeRename(e.into()))?;
        let to = CString::new(destination.as_bytes()).map_err(|e| BeforeRename(e.into()))?;
        check_entry(parent, source, &child.0.file).map_err(BeforeRename)?;
        rename_noreplace(parent, &from, parent, &to).map_err(RenameOutcomeUnknown)?;
        parent.sync_all().map_err(AfterRename)?;
        check_entry(parent, destination, &child.0.file).map_err(AfterRename)?;
        if self.entry_present(source).map_err(AfterRename)? {
            return Err(AfterRename(denied(
                "original directory name remains occupied",
            )));
        }
        Ok(())
    }
}

fn rename_noreplace(
    from: &File,
    source: &std::ffi::CStr,
    to: &File,
    destination: &std::ffi::CStr,
) -> io::Result<()> {
    // SAFETY: both parents and NUL-terminated names are held for the syscall.
    // The owner controls the source entry. RENAME_NOREPLACE protects the target.
    if unsafe {
        renameat2(
            from.as_raw_fd(),
            source.as_ptr(),
            to.as_raw_fd(),
            destination.as_ptr(),
            1,
        )
    } != 0
    {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

pub(super) fn open_file(parent: &File, name: &OsStr, access: FileAccess) -> io::Result<File> {
    if access == FileAccess::WriterLock {
        const O_RDWR: c_int = 2;
        const O_CREAT: c_int = 0o100;
        const O_EXCL: c_int = 0o200;
        match open_at(parent, name, O_RDWR | O_CREAT | O_EXCL) {
            Ok(file) => return Ok(file),
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => (),
            Err(error) => return Err(error),
        }
    }
    let pinned = open_at(parent, name, O_PATH)?;
    let selected = info(&pinned)?;
    selected.require(EntryKind::File)?;
    if matches!(
        access,
        FileAccess::ReadSingleLink
            | FileAccess::ReadSingleLinkUnlocked
            | FileAccess::WriterLock
            | FileAccess::ExistingWriterLock
    ) && selected.links != 1
    {
        return Err(denied("expected a single-link file"));
    }
    // The procfs magic link names this still-live fd. The original media name
    // can change here without selecting another object.
    let readable = if matches!(
        access,
        FileAccess::WriterLock | FileAccess::ExistingWriterLock
    ) {
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(O_NONBLOCK)
            .open(proc_fd(&pinned))?
    } else if access == FileAccess::ReadSingleLinkUnlocked {
        OpenOptions::new()
            .read(true)
            .custom_flags(O_NONBLOCK)
            .open(proc_fd(&pinned))?
    } else {
        read_pinned(&pinned)?
    };
    if info(&readable)?.identity != selected.identity {
        return Err(denied(
            "media identity changed while acquiring a read handle",
        ));
    }
    Ok(readable)
}

pub(super) fn enumerate(
    file: &File,
    mut visit: impl FnMut(OsString) -> io::Result<()>,
) -> io::Result<()> {
    // read_dir opens a separate cursor on the pinned directory. The borrowing
    // File outlives traversal, so its descriptor number cannot be reused.
    for entry in std::fs::read_dir(proc_fd(file))? {
        visit(entry?.file_name())?;
    }
    Ok(())
}

pub(super) fn random_bytes() -> io::Result<[u8; 16]> {
    let mut bytes = [0; 16];
    File::open("/dev/urandom")?.read_exact(&mut bytes)?;
    Ok(bytes)
}

fn private_directory(parent: &File) -> io::Result<(OsString, File)> {
    let name = transaction_name()?;
    let file = create_private_directory(parent, &name)?;
    Ok((name, file))
}

pub(super) fn create_private_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    let c_name = CString::new(name.as_bytes())?;
    // SAFETY: both parent and name are live until the synchronous call returns.
    if unsafe { mkdirat(parent.as_raw_fd(), c_name.as_ptr(), 0o700) } != 0 {
        return Err(io::Error::last_os_error());
    }
    let file = open_directory(parent, name)?;
    require_private(&file)?;
    Ok(file)
}

fn require_private(directory: &File) -> io::Result<()> {
    let meta = stat_handle(directory, 0xb)?; // type, mode and owner
    // SAFETY: querying the effective uid takes no pointers.
    if meta.mode & 0xf000 != 0x4000
        || meta.uid != unsafe { geteuid() }
        || meta.mode & 0o777 != 0o700
    {
        // Its protection could not be established. Leave this name alone.
        return Err(denied(
            "transaction filesystem must enforce owner-only directory access",
        ));
    }
    Ok(())
}

#[derive(Debug)]
struct Container {
    parent_id: FileIdentity,
    _parent: File,
    directory: Arc<File>,
}

#[derive(Debug, Default)]
pub(super) struct Containers(Mutex<VecDeque<Container>>);

impl Containers {
    fn for_parent(&self, parent: &File) -> io::Result<Arc<File>> {
        let parent_id = info(parent)?.identity;
        let mut entries = self
            .0
            .lock()
            .map_err(|_| io::Error::other("transaction cache interrupted"))?;
        let entry = if let Some(index) = entries.iter().position(|e| e.parent_id == parent_id) {
            entries
                .remove(index)
                .expect("index is from this locked cache")
        } else {
            let (_, directory) = private_directory(parent)?;
            if entries.len() == 64 {
                // Directory names in shared parents cannot be removed by inode.
                // Active transactions still hold their own Arc to the container.
                entries.pop_front();
            }
            Container {
                parent_id,
                _parent: parent.try_clone()?,
                directory: Arc::new(directory),
            }
        };
        let directory = Arc::clone(&entry.directory);
        entries.push_back(entry);
        Ok(directory)
    }
}

fn check_entry(parent: &File, name: &OsStr, expected: &File) -> io::Result<()> {
    if entry_info(parent, name)?.identity != info(expected)?.identity {
        return Err(denied("private transaction entry changed identity"));
    }
    Ok(())
}

fn unlink_private(parent: &File, name: &OsStr, expected: &File, flags: c_int) -> io::Result<()> {
    require_private(parent)?;
    check_entry(parent, name, expected)?;
    let name = CString::new(name.as_bytes())?;
    // SAFETY: this parent was verified 0700 under our uid; the expected object
    // and its parent stay live. There is no unlink from a shared media parent.
    if unsafe { unlinkat(parent.as_raw_fd(), name.as_ptr(), flags) } != 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

#[derive(Debug)]
pub(super) struct Transaction {
    outer: Arc<File>,
    directory: File,
    name: OsString,
}

pub(super) type RenameName = CString;

impl Transaction {
    pub(super) fn new(parent: &Directory) -> io::Result<Self> {
        let outer = parent.0.containers.for_parent(&parent.0.file)?;
        require_private(&outer)?;
        let (name, directory) = private_directory(&outer)?;
        Ok(Self {
            outer,
            directory,
            name,
        })
    }

    pub(super) fn create_payload(&self) -> io::Result<File> {
        open_at(&self.directory, OsStr::new("payload"), 2 | 0x40 | 0x80) // O_RDWR | O_CREAT | O_EXCL
    }

    pub(super) fn prepare_rename(&self, file: &File, name: &OsStr) -> io::Result<RenameName> {
        require_private(&self.directory)?;
        check_entry(&self.directory, OsStr::new("payload"), file)?;
        Ok(CString::new(name.as_bytes())?)
    }

    pub(super) fn rename_payload(
        &self,
        _file: &File,
        destination: &File,
        name: RenameName,
    ) -> io::Result<()> {
        rename_noreplace(&self.directory, c"payload", destination, &name)
    }

    pub(super) fn sync_rename(&self, destination: &File) -> io::Result<()> {
        destination.sync_all()?;
        self.directory.sync_all()
    }

    pub(super) fn remove_payload(&self, expected: &File) -> io::Result<()> {
        unlink_private(&self.directory, OsStr::new("payload"), expected, 0)
    }

    pub(super) fn remove_directory(self) -> io::Result<()> {
        unlink_private(&self.outer, &self.name, &self.directory, 0x200) // AT_REMOVEDIR
    }
}
