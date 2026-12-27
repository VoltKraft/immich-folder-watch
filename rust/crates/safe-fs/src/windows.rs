use super::staging::transaction_name;
use super::windows_identity;
use super::{
    Directory, EntryKind, FileAccess, FileIdentity, ObjectInfo, PublishError, VerifiedFile, denied,
    internal_name,
};
use std::ffi::{OsStr, OsString, c_void};
use std::fs::{File, OpenOptions};
use std::io;
use std::mem::{size_of, size_of_val};
use std::os::windows::ffi::{OsStrExt, OsStringExt};
use std::os::windows::fs::{MetadataExt, OpenOptionsExt};
use std::os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle};
use std::path::{Component, Path, PathBuf, Prefix};
use std::ptr;

#[path = "windows_private_directory.rs"]
mod private_directory;

const READ_ATTRIBUTES: u32 = 0x80;
const READ_CONTROL: u32 = 0x20000;
const WRITE_ATTRIBUTES: u32 = 0x100;
const SYNCHRONIZE: u32 = 0x100000;
const DIRECTORY_ACCESS: u32 = SYNCHRONIZE | READ_ATTRIBUTES | 1; // FILE_LIST_DIRECTORY
const SHARE_READ_WRITE: u32 = 3;
const SHARE_ALL: u32 = 7;
const OPEN_REPARSE_POINT: u32 = 0x200000;
const BACKUP_SEMANTICS: u32 = 0x02000000;
const FILE_SYNCHRONOUS_IO_NONALERT: u32 = 0x20;
const FILE_DIRECTORY_FILE: u32 = 1;
const FILE_NON_DIRECTORY_FILE: u32 = 0x40;
const FILE_OPEN: u32 = 1;
const FILE_CREATE: u32 = 2;
const DELETE: u32 = 0x10000;

#[repr(C)]
struct UnicodeString {
    length: u16,
    maximum_length: u16,
    buffer: *const u16,
}

#[repr(C)]
struct ObjectAttributes {
    length: u32,
    root: RawHandle,
    name: *const UnicodeString,
    attributes: u32,
    security_descriptor: *const c_void,
    security_qos: *const c_void,
}

#[derive(Default)]
#[repr(C)]
struct IoStatusBlock {
    status_or_pointer: usize,
    information: usize,
}

#[derive(Default)]
#[repr(C)]
struct HandleInformation {
    attributes: u32,
    created: [u32; 2],
    accessed: [u32; 2],
    written: [u32; 2],
    serial: u32,
    size_high: u32,
    size_low: u32,
    links: u32,
    index_high: u32,
    index_low: u32,
}

#[derive(Default)]
#[repr(C)]
struct FileIdInfo {
    volume: u64,
    identifier: [u8; 16],
}

#[repr(C)]
struct LinkOrRenameInformation {
    flags: u32,
    root: RawHandle,
    name_bytes: u32,
    first_unit: u16,
}

const _: () = assert!(size_of::<ObjectAttributes>() == 48);
const _: () = assert!(size_of::<UnicodeString>() == 16);
const _: () = assert!(size_of::<IoStatusBlock>() == 16);
const _: () = assert!(size_of::<HandleInformation>() == 52);
const _: () = assert!(size_of::<FileIdInfo>() == 24);
const _: () = assert!(size_of::<LinkOrRenameInformation>() == 24);
const _: () = assert!(std::mem::offset_of!(LinkOrRenameInformation, first_unit) == 20);

#[link(name = "ntdll")]
unsafe extern "system" {
    fn NtCreateFile(
        out: *mut RawHandle,
        access: u32,
        attributes: *const ObjectAttributes,
        status: *mut IoStatusBlock,
        allocation: *const i64,
        flags: u32,
        share: u32,
        disposition: u32,
        options: u32,
        ea: *const c_void,
        ea_size: u32,
    ) -> i32;
    fn RtlNtStatusToDosError(status: i32) -> u32;
    fn NtQueryVolumeInformationFile(
        file: RawHandle,
        status: *mut IoStatusBlock,
        information: *mut c_void,
        bytes: u32,
        class: u32,
    ) -> i32;
    fn NtSetInformationFile(
        file: RawHandle,
        status: *mut IoStatusBlock,
        information: *const c_void,
        bytes: u32,
        class: u32,
    ) -> i32;
}

#[link(name = "kernel32")]
unsafe extern "system" {
    fn CompareStringOrdinal(
        a: *const u16,
        an: i32,
        b: *const u16,
        bn: i32,
        ignore_case: i32,
    ) -> i32;
    fn FileTimeToSystemTime(file_time: *const [u32; 2], utc: *mut [u16; 8]) -> i32;
    fn GetFileInformationByHandle(file: RawHandle, information: *mut HandleInformation) -> i32;
    fn GetFileInformationByHandleEx(
        file: RawHandle,
        class: i32,
        result: *mut c_void,
        bytes: u32,
    ) -> i32;
    fn GetFileType(file: RawHandle) -> u32;
    fn GetModuleHandleW(name: *const u16) -> RawHandle;
    fn GetProcAddress(module: RawHandle, name: *const std::ffi::c_char) -> *const c_void;
    fn CreateFileMappingW(
        file: RawHandle,
        security: *const c_void,
        protection: u32,
        high_size: u32,
        low_size: u32,
        name: *const u16,
    ) -> RawHandle;
    fn MapViewOfFile(
        mapping: RawHandle,
        access: u32,
        high_offset: u32,
        low_offset: u32,
        bytes: usize,
    ) -> *mut c_void;
    fn FlushViewOfFile(view: *const c_void, bytes: usize) -> i32;
    fn UnmapViewOfFile(view: *const c_void) -> i32;
    fn ReOpenFile(original: RawHandle, access: u32, share: u32, flags: u32) -> RawHandle;
    fn GetFinalPathNameByHandleW(file: RawHandle, name: *mut u16, capacity: u32, flags: u32)
    -> u32;
    fn GetVolumeInformationByHandleW(
        file: RawHandle,
        volume: *mut u16,
        volume_size: u32,
        serial: *mut u32,
        maximum_component_length: *mut u32,
        flags: *mut u32,
        fs_name: *mut u16,
        fs_name_size: u32,
    ) -> i32;
    fn SetFileInformationByHandle(
        file: RawHandle,
        class: i32,
        information: *const c_void,
        bytes: u32,
    ) -> i32;
}

#[repr(C)]
struct FolderId(u32, u16, u16, [u8; 8]);

#[link(name = "shell32")]
unsafe extern "system" {
    fn SHGetKnownFolderPath(
        folder: *const FolderId,
        flags: u32,
        token: RawHandle,
        output: *mut *mut u16,
    ) -> i32;
}

#[link(name = "ole32")]
unsafe extern "system" {
    fn CoTaskMemFree(memory: *mut c_void);
}

fn special_folder(id: &FolderId, fallback: Option<&str>) -> Option<PathBuf> {
    let mut buffer: *mut u16 = ptr::null_mut();
    // SAFETY: immutable GUID, writable pointer, current user and KF_FLAG_DEFAULT.
    // The Shell can return allocated memory even on failure. Release it once.
    let hr = unsafe { SHGetKnownFolderPath(id, 0, ptr::null_mut(), &mut buffer) };
    let selected = if hr < 0 {
        fallback.and_then(std::env::var_os)
    } else if buffer.is_null() {
        None
    } else {
        // SAFETY: on success the API supplies a terminated UTF-16 allocation.
        let mut len = 0;
        while unsafe { *buffer.add(len) } != 0 {
            len += 1;
        }
        Some(OsString::from_wide(unsafe {
            std::slice::from_raw_parts(buffer, len)
        }))
    };
    // SAFETY: the Shell owns the allocator for this result; NULL is accepted.
    unsafe { CoTaskMemFree(buffer.cast()) };
    selected
        .filter(|p| !p.to_string_lossy().trim().is_empty())
        .map(PathBuf::from)
}

/// Current user's LocalAppData with the Shell and environment fallback order
/// used by .NET, including UserProfile/AppData/Local when LocalAppData is empty.
pub fn windows_local_data_directory() -> io::Result<PathBuf> {
    const LOCAL: FolderId = FolderId(
        0xf1b32785,
        0x6fba,
        0x4fcf,
        [0x9d, 0x55, 0x7b, 0x8e, 0x7f, 0x15, 0x70, 0x91],
    );
    const PROFILE: FolderId = FolderId(
        0x5e6c858f,
        0x0e22,
        0x4760,
        [0x9a, 0xfe, 0xea, 0x33, 0x17, 0xb6, 0x71, 0x73],
    );
    special_folder(&LOCAL, Some("LOCALAPPDATA"))
        .or_else(|| {
            special_folder(&PROFILE, Some("USERPROFILE")).map(|p| p.join("AppData").join("Local"))
        })
        .filter(|p| p.is_absolute())
        .ok_or_else(|| io::Error::other("no absolute per-user data directory"))
}

/// Locate the machine-wide data directory selected by the Windows Shell.
pub fn windows_common_data_directory() -> io::Result<PathBuf> {
    const PROGRAM_DATA: FolderId = FolderId(
        0x62ab5d82,
        0xfdc1,
        0x4dc3,
        [0xa9, 0xdd, 0x07, 0x0d, 0x1d, 0x49, 0x5d, 0x97],
    );
    // The WPF fallback is a fixed machine path, never a caller-controlled donor.
    let path =
        special_folder(&PROGRAM_DATA, None).unwrap_or_else(|| PathBuf::from(r"C:\ProgramData"));
    if !path.is_absolute() {
        return Err(denied("no absolute machine data directory"));
    }
    Ok(path)
}

pub use private_directory::windows_login_user_sid;

/// Compare Windows path components using native case-insensitive ordinal
/// comparison. Include Win32 aliases ending in dots or spaces for exclusion.
pub fn windows_path_starts_with(path: &Path, root: &Path) -> io::Result<bool> {
    fn units(name: &OsStr) -> Vec<u16> {
        let mut result: Vec<_> = name.encode_wide().collect();
        while matches!(result.last(), Some(32 | 46)) {
            result.pop();
        }
        result
    }
    let mut parts = path.components();
    for wanted in root.components() {
        let Some(actual) = parts.next() else {
            return Ok(false);
        };
        let (a, b) = (units(actual.as_os_str()), units(wanted.as_os_str()));
        if a == b {
            continue;
        }
        if a.is_empty() || b.is_empty() {
            return Ok(false);
        }
        let length = |n: usize| {
            i32::try_from(n).map_err(|_| io::Error::other("Windows path component too long"))
        };
        let (an, bn) = (length(a.len())?, length(b.len())?);
        // SAFETY: both UTF-16 slices live throughout the call and their exact
        // lengths are representable as signed integers. CSTR_EQUAL is 2.
        match unsafe { CompareStringOrdinal(a.as_ptr(), an, b.as_ptr(), bn, 1) } {
            0 => return Err(io::Error::last_os_error()),
            2 => (),
            _ => return Ok(false),
        }
    }
    Ok(true)
}

/// The UTC calendar Windows assigns to a last-write FILETIME. Windows owns
/// its leap-second table, and can report a 60th second in this calendar.
pub struct WindowsWriteTime {
    pub file_time: u64,
    /// Year, month and day of month.
    pub date: [u16; 3],
    /// Hour, minute and second.
    pub time: [u16; 3],
    pub milliseconds: u16,
}

impl WindowsWriteTime {
    /// Convert the timestamp from the supplied handle metadata without opening any pathname.
    pub fn from_metadata(metadata: &std::fs::Metadata) -> io::Result<Self> {
        let file_time = metadata.last_write_time();
        let words = [file_time as u32, (file_time >> 32) as u32];
        let mut utc = [0u16; 8];
        // SAFETY: FILETIME is two DWORDs (low, high), and SYSTEMTIME consists
        // of eight WORDs. Both aligned arrays live for the entire call.
        if unsafe { FileTimeToSystemTime(&words, &mut utc) } == 0 {
            return Err(io::Error::last_os_error());
        }
        let [year, month, _, day, hour, minute, second, milliseconds] = utc;
        Ok(Self {
            file_time,
            date: [year, month, day],
            time: [hour, minute, second],
            milliseconds,
        })
    }
}

#[link(name = "bcrypt")]
unsafe extern "system" {
    fn BCryptGenRandom(algorithm: RawHandle, buffer: *mut u8, bytes: u32, flags: u32) -> i32;
}

fn check_nt(status: i32) -> io::Result<()> {
    if status < 0 {
        // SAFETY: NTSTATUS translation has no pointer or lifetime preconditions.
        return Err(io::Error::from_raw_os_error(
            unsafe { RtlNtStatusToDosError(status) } as i32,
        ));
    }
    Ok(())
}

pub(super) fn open_root(path: &Path) -> io::Result<File> {
    open_root_with_flags(path, 0)
}

pub(super) fn open_notification_root(path: &Path) -> io::Result<File> {
    const FILE_FLAG_OVERLAPPED: u32 = 0x4000_0000;
    open_root_with_flags(path, FILE_FLAG_OVERLAPPED)
}

fn open_root_with_flags(path: &Path, flags: u32) -> io::Result<File> {
    let Some(Component::Prefix(prefix)) = path.components().next() else {
        return Err(denied("a Windows drive or UNC root is required"));
    };
    if !matches!(
        prefix.kind(),
        Prefix::Disk(_) | Prefix::VerbatimDisk(_) | Prefix::UNC(_, _) | Prefix::VerbatimUNC(_, _)
    ) {
        return Err(denied("device namespaces are outside the watch grant"));
    }
    let directory = OpenOptions::new()
        .access_mode(DIRECTORY_ACCESS)
        .share_mode(SHARE_READ_WRITE)
        .custom_flags(BACKUP_SEMANTICS | OPEN_REPARSE_POINT | flags)
        .open(path)?;
    if path.file_name().is_some() {
        public_handle(directory)
    } else {
        Ok(directory)
    }
}

fn open_relative(
    parent: &File,
    name: &OsStr,
    access: u32,
    share: u32,
    disposition: u32,
    options: u32,
) -> io::Result<File> {
    open_with_security(parent, name, access, share, disposition, options, None)
}

fn open_with_security(
    parent: &File,
    name: &OsStr,
    access: u32,
    share: u32,
    disposition: u32,
    options: u32,
    security: Option<&private_directory::Descriptor>,
) -> io::Result<File> {
    let text: Vec<_> = name.encode_wide().collect();
    let length = u16::try_from(text.len().saturating_mul(2)).map_err(|_| {
        io::Error::new(
            io::ErrorKind::InvalidFilename,
            "child name exceeds the NT name limit",
        )
    })?;
    let name = UnicodeString {
        length,
        maximum_length: length,
        buffer: text.as_ptr(),
    };
    let attributes = ObjectAttributes {
        length: size_of::<ObjectAttributes>() as u32,
        root: parent.as_raw_handle(),
        name: &name,
        attributes: 0x40,
        security_descriptor: security.map_or(ptr::null(), private_directory::Descriptor::as_ptr),
        security_qos: ptr::null(),
    };
    let mut raw = ptr::null_mut();
    let mut io_status = IoStatusBlock::default();
    // SAFETY: all input buffers, the counted UTF-16 name and parent are live.
    // SYNCHRONIZE and synchronous I/O keep the status block valid to completion.
    let status = unsafe {
        NtCreateFile(
            &mut raw,
            access | SYNCHRONIZE,
            &attributes,
            &mut io_status,
            ptr::null(),
            0x80,
            share,
            disposition,
            options | FILE_SYNCHRONOUS_IO_NONALERT | OPEN_REPARSE_POINT,
            ptr::null(),
            0,
        )
    };
    check_nt(status)?;
    // SAFETY: a successful synchronous NtCreateFile creates an owned handle.
    Ok(unsafe { File::from_raw_handle(raw) })
}

pub(super) fn ensure_private_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    private_directory::ensure(parent, name).and_then(public_handle)
}

pub(super) fn open_private_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    private_directory::open(parent, name).and_then(public_handle)
}

pub(super) fn require_private_member(_parent: &File, file: &File) -> io::Result<()> {
    private_directory::require_member(file)
}

pub(super) fn create_private_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    private_directory::create(parent, name)
}

pub(super) fn create_private_file(parent: &File, name: &OsStr) -> io::Result<File> {
    open_relative(
        parent,
        name,
        0x40000000 | READ_ATTRIBUTES, // GENERIC_WRITE and readable file identity
        SHARE_ALL,
        FILE_CREATE,
        FILE_NON_DIRECTORY_FILE,
    )
    .and_then(public_handle)
}

pub(super) fn create_protected_file(parent: &File, name: &OsStr) -> io::Result<File> {
    let descriptor = private_directory::Descriptor::for_file()?;
    open_with_security(
        parent,
        name,
        0x40000000 | READ_ATTRIBUTES,
        SHARE_ALL,
        FILE_CREATE,
        FILE_NON_DIRECTORY_FILE,
        Some(&descriptor),
    )
    .and_then(public_handle)
}

pub(super) fn rename_private_file(
    file: &VerifiedFile,
    destination: &OsStr,
) -> Result<(), PublishError> {
    let target = RenameName::new(destination).map_err(PublishError::BeforeRename)?;
    let source = file
        .current_deletion_handle(SHARE_READ_WRITE)
        .map_err(PublishError::BeforeRename)?;
    set_entry_name(&source, &file.parent.0.file, target, NameOperation::Rename)
        .map_err(PublishError::RenameOutcomeUnknown)
}

pub(super) fn open_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    open_directory_with_access(parent, name, DIRECTORY_ACCESS)
}

fn open_directory_with_access(parent: &File, name: &OsStr, access: u32) -> io::Result<File> {
    open_relative(
        parent,
        name,
        access,
        SHARE_READ_WRITE,
        FILE_OPEN,
        FILE_DIRECTORY_FILE,
    )
    .and_then(public_handle)
}

pub(super) fn ensure_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    const FILE_OPEN_IF: u32 = 3;
    open_relative(
        parent,
        name,
        DIRECTORY_ACCESS,
        SHARE_READ_WRITE,
        FILE_OPEN_IF,
        FILE_DIRECTORY_FILE,
    )
    .and_then(public_handle)
}

pub(super) fn observe_child_directory(parent: &File, name: &OsStr) -> io::Result<File> {
    open_relative(
        parent,
        name,
        READ_ATTRIBUTES,
        SHARE_ALL,
        FILE_OPEN,
        FILE_DIRECTORY_FILE,
    )
    .and_then(public_handle)
}

pub(super) fn rename_child_directory(
    parent: &Directory,
    old: &OsStr,
    new: &OsStr,
    expected: &File,
) -> io::Result<()> {
    let witness = info(expected)?;
    witness.require(EntryKind::Directory)?;
    let pinned = open_relative(
        &parent.0.file,
        old,
        DELETE | READ_ATTRIBUTES,
        SHARE_READ_WRITE,
        FILE_OPEN,
        FILE_DIRECTORY_FILE,
    )
    .and_then(public_handle)?;
    let selected = info(&pinned)?;
    selected.require(EntryKind::Directory)?;
    if selected.identity != witness.identity {
        return Err(denied("album directory identity changed"));
    }
    set_entry_name(
        &pinned,
        &parent.0.file,
        RenameName::new(new)?,
        NameOperation::Rename,
    )
}

pub(super) fn available_space(file: &File) -> io::Result<u64> {
    #[repr(C)]
    #[derive(Default)]
    struct FullSize {
        total_units: i64,
        caller_available: i64,
        actual_available: i64,
        sectors_per_unit: u32,
        bytes_per_sector: u32,
    }
    let mut status = IoStatusBlock::default();
    let mut size = FullSize::default();
    // SAFETY: this synchronous handle stays open and FileFsFullSizeInformation (7)
    // writes a FILE_FS_FULL_SIZE_INFORMATION into the supplied native buffer.
    check_nt(unsafe {
        NtQueryVolumeInformationFile(
            file.as_raw_handle(),
            &mut status,
            (&raw mut size).cast(),
            size_of::<FullSize>() as u32,
            7,
        )
    })?;
    if status.information != size_of::<FullSize>() {
        return Err(io::Error::other("incomplete volume information"));
    }
    u64::try_from(size.caller_available)
        .ok()
        .and_then(|units| units.checked_mul(u64::from(size.sectors_per_unit)))
        .and_then(|n| n.checked_mul(u64::from(size.bytes_per_sector)))
        .ok_or_else(|| io::Error::other("invalid volume capacity"))
}

pub(super) fn open_file(parent: &File, name: &OsStr, requested: FileAccess) -> io::Result<File> {
    if matches!(
        requested,
        FileAccess::WriterLock | FileAccess::ExistingWriterLock
    ) {
        const FILE_OPEN_IF: u32 = 3;
        return open_relative(
            parent,
            name,
            0x80000000 | 0x40000000,
            SHARE_READ_WRITE,
            if requested == FileAccess::WriterLock {
                FILE_OPEN_IF
            } else {
                FILE_OPEN
            },
            FILE_NON_DIRECTORY_FILE,
        )
        .and_then(public_handle);
    }
    let (access, share) = match requested {
        FileAccess::ReadDenyWriteAndDelete => (0x80000000, 1), // GENERIC_READ, FILE_SHARE_READ
        // Request write data so a subsequent .NET File.ReadAllText (or Save)
        // with FileShare.Read conflicts. Never truncate or write the held file.
        FileAccess::LegacyConfigGuard => (0x80000000 | 2, SHARE_READ_WRITE),
        FileAccess::RepairTimes => (0x80000000 | WRITE_ATTRIBUTES, SHARE_ALL),
        _ => (0x80000000, SHARE_ALL),
    };
    open_relative(
        parent,
        name,
        access,
        share,
        FILE_OPEN,
        FILE_NON_DIRECTORY_FILE,
    )
    .and_then(public_handle)
}

pub(super) fn is_running_image(file: &File) -> io::Result<bool> {
    // Compare the loader's mapped image to a read-only data view of the held
    // handle. Looking up current_exe() would identify a pathname, not the
    // image which actually entered this process.
    let module: Vec<_> = "ntdll.dll".encode_utf16().chain(Some(0)).collect();
    let ntdll = unsafe { GetModuleHandleW(module.as_ptr()) };
    let current = unsafe { GetModuleHandleW(ptr::null()) };
    if ntdll.is_null() || current.is_null() {
        return Err(io::Error::last_os_error());
    }
    let address = unsafe { GetProcAddress(ntdll, c"NtAreMappedFilesTheSame".as_ptr()) };
    if address.is_null() {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: this is the NT entry point's IMAGE, DATA view signature.
    let compare: unsafe extern "system" fn(*const c_void, *const c_void) -> i32 =
        unsafe { std::mem::transmute(address) };
    let mapping =
        unsafe { CreateFileMappingW(file.as_raw_handle(), ptr::null(), 2, 0, 0, ptr::null()) }; // PAGE_READONLY
    if mapping.is_null() {
        return Err(io::Error::last_os_error());
    }
    let mapping = unsafe { OwnedHandle::from_raw_handle(mapping) };
    let view = unsafe { MapViewOfFile(mapping.as_raw_handle(), 4, 0, 0, 1) }; // FILE_MAP_READ
    if view.is_null() {
        return Err(io::Error::last_os_error());
    }
    let same = unsafe { compare(current, view) } == 0;
    if unsafe { UnmapViewOfFile(view) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(same)
}

pub(super) fn open_entry_for_metadata(parent: &File, name: &OsStr) -> io::Result<File> {
    open_relative(parent, name, READ_ATTRIBUTES, SHARE_ALL, FILE_OPEN, 0)
}

pub(super) fn observe_child_file(parent: &File, name: &OsStr) -> io::Result<File> {
    let file = open_entry_for_metadata(parent, name)?;
    let normalized = final_name(&file, 4)?;
    if internal_name(&normalized) || Path::new(&normalized).file_name() != Some(name) {
        return Err(denied(
            "media observation requires the enumerated file name",
        ));
    }
    Ok(file)
}

pub(super) fn change_stamp(file: &File) -> io::Result<[u8; 16]> {
    #[derive(Default)]
    #[repr(C)]
    struct BasicInfo {
        created: i64,
        accessed: i64,
        written: i64,
        changed: i64,
        attributes: u32,
    }
    let mut info = BasicInfo::default();
    // SAFETY: FileBasicInfo (0) fills this FILE_BASIC_INFO while its handle is held.
    if unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle(),
            0,
            (&mut info as *mut BasicInfo).cast(),
            size_of::<BasicInfo>() as u32,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    if info.changed == 0 {
        return Err(denied("filesystem did not provide a file change time"));
    }
    let mut stamp = [0; 16];
    stamp[..8].copy_from_slice(&info.created.to_be_bytes());
    stamp[8..].copy_from_slice(&info.changed.to_be_bytes());
    Ok(stamp)
}

pub(super) fn is_unlinked(file: &File) -> io::Result<bool> {
    match crate::unlink_windows::last_link_removed(file) {
        Err(e) if matches!(e.raw_os_error(), Some(1 | 50 | 87 | 124)) => {}
        result => return result,
    }
    #[derive(Default)]
    #[repr(C)]
    struct StandardInfo {
        allocation_size: i64,
        end_of_file: i64,
        links: u32,
        delete_pending: u8,
        directory: u8,
    }
    let mut status = StandardInfo::default();
    // SAFETY: FileStandardInfo accepts this FILE_STANDARD_INFO layout and the
    // handle remains valid for the entire synchronous query.
    if unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle(),
            1,
            (&mut status as *mut StandardInfo).cast(),
            size_of::<StandardInfo>() as u32,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    if status.delete_pending != 0 || status.links == 0 {
        return Err(io::Error::other(
            "filesystem cannot confirm a detached final link",
        ));
    }
    Ok(false)
}

pub(super) fn read_pinned(pin: &File) -> io::Result<File> {
    reopen_pinned(pin, 0x80000000)
}

pub(super) fn write_pinned(pin: &File) -> io::Result<File> {
    reopen_pinned(pin, 0x40000000 | READ_ATTRIBUTES)
}

fn reopen_pinned(pin: &File, access: u32) -> io::Result<File> {
    // SAFETY: pin owns a live filesystem handle. ReOpenFile grants a new
    // synchronous handle to that object, independent of its current name.
    let handle = unsafe { ReOpenFile(pin.as_raw_handle(), access, SHARE_ALL, OPEN_REPARSE_POINT) };
    if handle as isize == -1 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: a successful ReOpenFile transfers ownership of the new handle.
    public_handle(unsafe { File::from_raw_handle(handle) })
}

pub(super) fn entry_info(parent: &File, name: &OsStr) -> io::Result<ObjectInfo> {
    info(&public_handle(open_entry_for_metadata(parent, name)?)?)
}

fn public_handle(file: File) -> io::Result<File> {
    // NTFS short names can alias a reserved long name. Query the normalized
    // name of the selected handle solely to reject such aliases. No subsequent
    // operation resolves the returned path. Denial or unavailable information
    // must keep the caller from using the entry.
    if internal_name(&final_name(&file, 4)?) {
        return Err(denied(
            "internal transaction entries are outside the media grant",
        ));
    }
    Ok(file)
}

pub(super) fn final_name(file: &File, volume_format: u32) -> io::Result<OsString> {
    let mut name = vec![0u16; 256];
    loop {
        // SAFETY: the buffer is live with the stated UTF-16 capacity. Flags
        // select the volume format for the normalized name of this open handle.
        let length = unsafe {
            GetFinalPathNameByHandleW(
                file.as_raw_handle(),
                name.as_mut_ptr(),
                name.len() as u32,
                volume_format,
            )
        } as usize;
        if length == 0 {
            return Err(io::Error::last_os_error());
        }
        if length < name.len() {
            return Ok(OsString::from_wide(&name[..length]));
        }
        if length == name.len() || length > 32768 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "invalid normalized entry name length",
            ));
        }
        name.resize(length, 0);
    }
}

fn identity(file: &File, basic: &HandleInformation) -> io::Result<FileIdentity> {
    let mut id = FileIdInfo::default();
    // SAFETY: correctly sized, aligned output for FileIdInfo; file stays open.
    if unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle(),
            18,
            (&mut id as *mut FileIdInfo).cast(),
            size_of::<FileIdInfo>() as u32,
        )
    } != 0
        && let Some(id) = windows_identity::reported(id.volume, u128::from_le_bytes(id.identifier))
    {
        return Ok(id);
    }
    let fs = filesystem_name(file)?;
    let index = (u64::from(basic.index_high) << 32) | u64::from(basic.index_low);
    windows_identity::legacy(&fs, basic.serial, index)
}

// NTFS file references can be reused. The watcher supplies causal rename
// events separately for ordinary files that have no persistent object ID.
pub(super) fn rename_token(_file: &File) -> io::Result<Option<super::RenameToken>> {
    Ok(None)
}

pub(super) fn filesystem_name(file: &File) -> io::Result<String> {
    let mut fs_name = [0u16; 32];
    // SAFETY: unused outputs may be null. fs_name has the supplied UTF-16 capacity.
    if unsafe {
        GetVolumeInformationByHandleW(
            file.as_raw_handle(),
            ptr::null_mut(),
            0,
            ptr::null_mut(),
            ptr::null_mut(),
            ptr::null_mut(),
            fs_name.as_mut_ptr(),
            fs_name.len() as u32,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    let length = fs_name
        .iter()
        .position(|&c| c == 0)
        .ok_or_else(|| io::Error::other("invalid filesystem name"))?;
    Ok(String::from_utf16_lossy(&fs_name[..length]))
}

fn handle_information(file: &File) -> io::Result<HandleInformation> {
    let mut basic = HandleInformation::default();
    // SAFETY: output is a live BY_HANDLE_FILE_INFORMATION with the documented layout.
    if unsafe { GetFileInformationByHandle(file.as_raw_handle(), &mut basic) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(basic)
}

fn matches_notify_reference(file: &File, expected: FileIdentity) -> io::Result<bool> {
    let basic = handle_information(file)?;
    let index = (u64::from(basic.index_high) << 32) | u64::from(basic.index_low);
    Ok(index != 0 && u128::from(index) == expected.file && identity(file, &basic)? == expected)
}

impl VerifiedFile {
    /// Bind an extended NTFS notification's 64-bit file reference to the
    /// full identity independently obtained from this open object.
    pub fn matches_notify_reference(&self, expected: FileIdentity) -> io::Result<bool> {
        matches_notify_reference(&self.file, expected)
    }
}

pub(super) fn info(file: &File) -> io::Result<ObjectInfo> {
    let basic = handle_information(file)?;
    if basic.attributes & 0x400 != 0 {
        return Err(denied("reparse points are outside the watch grant"));
    }
    // SAFETY: GetFileType borrows the live handle without changing ownership.
    let disk = unsafe { GetFileType(file.as_raw_handle()) } == 1;
    let kind = if !disk {
        EntryKind::Other
    } else if basic.attributes & 0x10 != 0 {
        EntryKind::Directory
    } else {
        EntryKind::File
    };
    Ok(ObjectInfo {
        kind,
        identity: identity(file, &basic)?,
        links: basic.links.into(),
    })
}

fn dir_records(
    mut bytes: &[u8],
    visit: &mut impl FnMut(OsString) -> io::Result<()>,
) -> io::Result<()> {
    // FILE_ID_BOTH_DIR_INFO on both supported 64-bit ABIs. Read individual
    // fields from bytes to avoid alignment assumptions for variable-length names.
    const NAME_OFFSET: usize = 104;
    let malformed = || io::Error::new(io::ErrorKind::InvalidData, "invalid directory record");
    loop {
        let header = bytes.get(..NAME_OFFSET).ok_or_else(malformed)?;
        let next = u32::from_le_bytes(header[0..4].try_into().unwrap()) as usize;
        let length = u32::from_le_bytes(header[60..64].try_into().unwrap()) as usize;
        if length == 0
            || !length.is_multiple_of(2)
            || (next != 0 && (!next.is_multiple_of(8) || next < NAME_OFFSET + length))
        {
            return Err(malformed());
        }
        let name = bytes
            .get(NAME_OFFSET..NAME_OFFSET + length)
            .ok_or_else(malformed)?;
        let (pairs, _) = name.as_chunks::<2>();
        let wide: Vec<_> = pairs.iter().copied().map(u16::from_le_bytes).collect();
        visit(OsString::from_wide(&wide))?;
        if next == 0 {
            return Ok(());
        }
        bytes = bytes.get(next..).ok_or_else(malformed)?;
    }
}

pub(super) fn enumerate(
    file: &File,
    mut visit: impl FnMut(OsString) -> io::Result<()>,
) -> io::Result<()> {
    let mut buffer = vec![0u64; 8192]; // 64 KiB, naturally aligned for LARGE_INTEGER fields.
    let capacity = size_of_val(buffer.as_slice());
    let mut class = 11; // FileIdBothDirectoryRestartInfo
    loop {
        // SAFETY: writable, aligned output has exactly capacity bytes. The caller
        // serializes this handle's directory cursor and holds the File throughout.
        if unsafe {
            GetFileInformationByHandleEx(
                file.as_raw_handle(),
                class,
                buffer.as_mut_ptr().cast(),
                capacity as u32,
            )
        } == 0
        {
            let err = io::Error::last_os_error();
            return if err.raw_os_error() == Some(18) {
                Ok(())
            } else {
                Err(err)
            }; // ERROR_NO_MORE_FILES
        }
        // SAFETY: the vector is initialized and every u64 bit pattern is valid.
        let bytes = unsafe { std::slice::from_raw_parts(buffer.as_ptr().cast::<u8>(), capacity) };
        dir_records(bytes, &mut visit)?;
        class = 10; // FileIdBothDirectoryInfo continues the cursor.
    }
}

pub(super) fn random_bytes() -> io::Result<[u8; 16]> {
    let mut bytes = [0; 16];
    // SAFETY: the output array has 16 writable bytes. The system-preferred
    // RNG flag allows a null algorithm provider.
    check_nt(unsafe {
        BCryptGenRandom(ptr::null_mut(), bytes.as_mut_ptr(), bytes.len() as u32, 2)
    })?;
    Ok(bytes)
}

fn mark_delete(file: &File) -> io::Result<()> {
    let delete: u8 = 1; // FILE_DISPOSITION_INFO.DeleteFile is a BOOLEAN.
    // SAFETY: FileDispositionInfo takes a one-byte input and a live handle.
    if unsafe {
        SetFileInformationByHandle(file.as_raw_handle(), 4, (&delete as *const u8).cast(), 1)
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

pub(super) struct RenameName {
    text: Vec<u16>,
    name_bytes: u16,
}

impl RenameName {
    fn new(name: &OsStr) -> io::Result<Self> {
        let text: Vec<_> = name.encode_wide().collect();
        let name_bytes = u16::try_from(text.len().saturating_mul(2)).map_err(|_| {
            io::Error::new(
                io::ErrorKind::InvalidInput,
                "destination name exceeds the NT name limit",
            )
        })?;
        Ok(Self { text, name_bytes })
    }
}

pub(super) fn recovered_file(
    parent: &File,
    area_name: &OsStr,
    generation: &OsStr,
    leaf: &OsStr,
    _confirm: bool,
) -> io::Result<File> {
    // These two internal components are constructed by the caller. Keep the
    // directories pinned against rename, and reject reparse points at each step.
    let open_dir = |parent: &File, child: &OsStr| {
        let handle = open_relative(
            parent,
            child,
            DIRECTORY_ACCESS,
            SHARE_READ_WRITE,
            FILE_OPEN,
            FILE_DIRECTORY_FILE,
        )?;
        info(&handle)?.require(EntryKind::Directory)?;
        Ok::<_, io::Error>(handle)
    };
    let area = open_dir(parent, area_name)?;
    let dir = private_directory::open(&area, generation)?;
    info(&dir)?.require(EntryKind::Directory)?;
    open_relative(
        &dir,
        leaf,
        READ_ATTRIBUTES,
        SHARE_ALL,
        FILE_OPEN,
        FILE_NON_DIRECTORY_FILE,
    )
}

impl VerifiedFile {
    fn current_deletion_handle(&self, share: u32) -> io::Result<File> {
        let deletion = open_relative(
            &self.parent.0.file,
            &self.name,
            DELETE | READ_ATTRIBUTES,
            share,
            FILE_OPEN,
            FILE_NON_DIRECTORY_FILE,
        )
        .and_then(public_handle)?;
        let selected = info(&deletion)?;
        if selected.links != 1 || !info(&self.file)?.agrees_with_entry(self.identity, &selected) {
            return Err(denied("media identity changed before deletion"));
        }
        Ok(deletion)
    }

    const FILE_SHARE_READ: u32 = 1;

    /// Check the sharing mode before retrying an upload. Release the handle
    /// before any request and acquire a fresh one for final verification.
    pub fn check_upload_cleanup(&self) -> io::Result<()> {
        self.current_deletion_handle(Self::FILE_SHARE_READ)
            .map(drop)
    }

    /// Exclude existing and new writers during the final content check and
    /// until the same handle has marked the original for deletion.
    pub fn delete_after_upload<E: From<io::Error>>(
        &mut self,
        verify: impl FnOnce(&mut Self) -> Result<(), E>,
    ) -> Result<(), E> {
        let deletion = self.current_deletion_handle(Self::FILE_SHARE_READ)?;
        verify(self)?;
        if !self.is_current_single_link()? || info(&deletion)?.identity != self.identity {
            return Err(denied("upload file changed before deletion").into());
        }
        mark_delete(&deletion)?;
        Ok(())
    }

    /// Remove a private file whose contents are controlled by the caller.
    pub fn delete_current(&self) -> io::Result<()> {
        mark_delete(&self.current_deletion_handle(SHARE_READ_WRITE)?)
    }

    /// Rename the held object into a fresh excluded directory. Shared writers
    /// continue writing to that recoverable original even after this returns.
    pub fn move_to_recovery(
        &self,
        area: super::RecoveryArea,
        generation: &[u8; 32],
    ) -> Result<(), PublishError> {
        let prepare = || -> io::Result<_> {
            let selected = self.current_deletion_handle(SHARE_READ_WRITE)?;
            let leaf = RenameName::new(&self.name)?;
            const FILE_OPEN_IF: u32 = 3;
            let area = open_relative(
                &self.parent.0.file,
                area.name(),
                DIRECTORY_ACCESS,
                SHARE_READ_WRITE,
                FILE_OPEN_IF,
                FILE_DIRECTORY_FILE,
            )?;
            info(&area)?.require(EntryKind::Directory)?;
            let recovery =
                private_directory::ensure(&area, &super::staging::recovery_generation(generation))?;
            info(&recovery)?.require(EntryKind::Directory)?;
            if super::entry_present_at(&recovery, &self.name)? {
                return Err(io::ErrorKind::AlreadyExists.into());
            }
            Ok((selected, leaf, area, recovery))
        };
        let (selected, leaf, _area, recovery) = prepare().map_err(PublishError::BeforeRename)?;
        set_entry_name(&selected, &recovery, leaf, NameOperation::Rename)
            .map_err(PublishError::RenameOutcomeUnknown)
    }

    /// Flush the existing bytes of a caller-owned private NTFS settings file.
    /// Reopen the pinned file for flushing without writing through its pathname.
    pub fn sync_private_ntfs(&self) -> io::Result<()> {
        self.parent.require_local_ntfs()?;
        let writable = write_pinned(&self.file)?;
        let selected = info(&writable)?;
        selected.require(EntryKind::File)?;
        if selected.identity != self.identity || !self.is_current_entry()? {
            return Err(denied("private settings file changed before flush"));
        }
        writable.sync_all()
    }

    /// Flush an existing prefix of a private mapped NTFS file. The caller
    /// keeps the original mapping alive and idle throughout this operation.
    pub fn sync_private_ntfs_mapping(&self, length: usize) -> io::Result<()> {
        self.parent.require_local_ntfs()?;
        let writable = reopen_pinned(&self.file, 0x80000000 | 0x40000000)?;
        let selected = info(&writable)?;
        selected.require(EntryKind::File)?;
        if selected.identity != self.identity || !self.is_current_single_link()? {
            return Err(denied("private mapping changed before flush"));
        }
        if length == 0 || length as u64 > writable.metadata()?.len() {
            return Err(io::ErrorKind::InvalidInput.into());
        }
        // SAFETY: the live read/write handle backs an unnamed PAGE_READWRITE
        // section. Zero maximum size uses the existing length without growth.
        let mapping = unsafe {
            CreateFileMappingW(writable.as_raw_handle(), ptr::null(), 4, 0, 0, ptr::null())
        };
        if mapping.is_null() {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: the new handle is owned here. Map only the requested
        // prefix with FILE_MAP_WRITE and never form a Rust reference to it.
        let mapping = unsafe { OwnedHandle::from_raw_handle(mapping) };
        let view = unsafe { MapViewOfFile(mapping.as_raw_handle(), 2, 0, 0, length) };
        if view.is_null() {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: this view spans length bytes. Release it exactly once,
        // even on flush failure, without disturbing the caller's mapping.
        let failure =
            (unsafe { FlushViewOfFile(view, length) } == 0).then(io::Error::last_os_error);
        if unsafe { UnmapViewOfFile(view) } == 0 {
            return Err(io::Error::last_os_error());
        }
        if let Some(error) = failure {
            return Err(error);
        }
        writable.sync_all()?;
        if !self.is_current_single_link()? {
            return Err(denied("private mapping changed during flush"));
        }
        Ok(())
    }
}

pub(super) fn rename_link(
    parent: &File,
    source: &OsStr,
    destination: &OsStr,
    expected: FileIdentity,
) -> Result<(), PublishError> {
    let name = RenameName::new(destination).map_err(PublishError::BeforeRename)?;
    // Acquire DELETE on the selected name specifically. The other hard link
    // to the same object must retain its original name.
    let file = open_relative(
        parent,
        source,
        DELETE | READ_ATTRIBUTES,
        SHARE_ALL,
        FILE_OPEN,
        FILE_NON_DIRECTORY_FILE,
    )
    .and_then(public_handle)
    .map_err(PublishError::BeforeRename)?;
    let selected = info(&file).map_err(PublishError::BeforeRename)?;
    if selected.kind != EntryKind::File || selected.links != 2 || selected.identity != expected {
        return Err(PublishError::BeforeRename(denied(
            "private source link changed",
        )));
    }
    set_entry_name(&file, parent, name, NameOperation::Rename)
        .map_err(PublishError::RenameOutcomeUnknown)
}

impl Directory {
    /// Normalized NT device path of the pinned directory, for alias comparisons.
    /// A returned name grants no filesystem access.
    pub fn windows_device_path(&self) -> io::Result<PathBuf> {
        final_name(&self.0.file, 2).map(PathBuf::from)
    }

    /// Match both the held directory's file index and its full volume/file ID.
    pub fn matches_notify_reference(&self, expected: FileIdentity) -> io::Result<bool> {
        matches_notify_reference(&self.0.file, expected)
    }

    /// Identify this held directory in a caller-controlled namespace.
    pub fn directory_identity(&self) -> io::Result<FileIdentity> {
        Ok(info(&self.0.file)?.identity)
    }

    /// Identify an ordinary single-link file without opening its data.
    pub fn single_link_identity(&self, name: &OsStr) -> io::Result<FileIdentity> {
        super::validate_child(name)?;
        let object = entry_info(&self.0.file, name)?;
        object.require(EntryKind::File)?;
        if object.links != 1 {
            return Err(denied("expected an ordinary single-link file"));
        }
        Ok(object.identity)
    }

    /// Check the held directory's volume before creating private settings files.
    /// Open an installed path on the machine-wide drive mapping. A standard
    /// user's DOS device namespace can give the same drive letter a different
    /// target. Open the global volume root explicitly, then retain every
    /// ordinary component against rename and reject reparse points.
    pub fn open_machine_directory(path: &Path) -> io::Result<Self> {
        Self::open_machine_directory_with_access(path, DIRECTORY_ACCESS)
    }

    /// Retain the file and its entire machine directory chain with sufficient
    /// access to inspect each live object's owner and DACL throughout the service import.
    pub fn hold_machine_source_file(&self, path: &Path, name: &OsStr) -> io::Result<VerifiedFile> {
        let parent =
            Self::open_machine_directory_with_access(path, DIRECTORY_ACCESS | READ_CONTROL)?;
        if !parent.same_directory(self)? {
            return Err(denied("the machine source directory changed"));
        }
        parent.hold_read_only_file(name)
    }

    fn open_machine_directory_with_access(path: &Path, access: u32) -> io::Result<Self> {
        let mut parts = path.components();
        let Some(Component::Prefix(prefix)) = parts.next() else {
            return Err(denied("expected an absolute machine drive path"));
        };
        let (Prefix::Disk(letter) | Prefix::VerbatimDisk(letter)) = prefix.kind() else {
            return Err(denied("expected a local machine drive letter"));
        };
        if !letter.is_ascii_alphabetic() || parts.next() != Some(Component::RootDir) {
            return Err(denied("expected an absolute machine drive path"));
        }
        let root = format!(r"\\?\GLOBALROOT\GLOBAL??\{}:\", char::from(letter));
        let handle = OpenOptions::new()
            .access_mode(access)
            .share_mode(SHARE_READ_WRITE)
            .custom_flags(BACKUP_SEMANTICS | OPEN_REPARSE_POINT)
            .open(root)?;
        let mut held = Self::from_file(handle, None)?;
        held.require_local_ntfs()?;
        for part in parts {
            let Component::Normal(name) = part else {
                return Err(denied("expected ordinary machine directory components"));
            };
            super::validate_child(name)?;
            let next = open_directory_with_access(&held.0.file, name, access)?;
            held = Self::from_file(next, Some(held))?;
        }
        if !held.same_directory(&Self::open_root(path)?)? {
            return Err(denied(
                "the selected directory differs from the machine path",
            ));
        }
        Ok(held)
    }

    /// Require a local NTFS volume GUID and filesystem name. A network share,
    /// unsupported filesystem or failed query returns an error without mutation.
    pub fn require_local_ntfs(&self) -> io::Result<()> {
        if self.is_local_ntfs()? {
            return Ok(());
        }
        Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "private settings transactions require a local NTFS volume",
        ))
    }

    /// Report whether NTFS directory flushing applies to this pinned directory.
    pub fn is_local_ntfs(&self) -> io::Result<bool> {
        // VOLUME_NAME_GUID is unavailable for network shares, including mapped
        // drives. Query the held directory; never resolve the returned name.
        let name = match final_name(&self.0.file, 1) {
            Ok(name) => name,
            Err(error) if error.raw_os_error() == Some(3) => return Ok(false),
            Err(error) => return Err(error),
        };
        Ok(name.as_encoded_bytes().starts_with(br"\\?\Volume{")
            && filesystem_name(&self.0.file)?.eq_ignore_ascii_case("NTFS"))
    }

    /// Flush this selected private directory at its host-maintained absolute path.
    /// Open its last component under a pinned parent and compare its original ID.
    /// MS-FSA 2.1.5.7 product note 80 limits this behavior to NTFS.
    pub fn sync_local_ntfs_at(&self, path: &Path) -> io::Result<()> {
        self.require_local_ntfs()?;
        let name = path
            .file_name()
            .ok_or_else(|| denied("expected a private directory below a volume root"))?;
        super::validate_child(name)?;
        let parent = Directory::open_root(
            path.parent()
                .ok_or_else(|| denied("expected a directory parent"))?,
        )?;
        parent.require_local_ntfs()?;
        // ReOpenFile on the original directory fails even with backup semantics.
        // Only the named child receives write access; the parent remains read-only.
        let writable = public_handle(open_relative(
            &parent.0.file,
            name,
            0x40000000 | READ_ATTRIBUTES,
            SHARE_READ_WRITE,
            FILE_OPEN,
            FILE_DIRECTORY_FILE,
        )?)?;
        let selected = info(&writable)?;
        selected.require(EntryKind::Directory)?;
        if selected.identity != self.directory_identity()? {
            return Err(denied("private directory changed before flush"));
        }
        writable.sync_all()?;
        if info(&writable)?.identity != self.directory_identity()? {
            return Err(denied("private directory changed during flush"));
        }
        Ok(())
    }

    /// Give a retained original a second canonical name in its private parent.
    /// The caller controls the entries, file contents and both names until this
    /// returns. On error inspect both entries before attempting recovery.
    pub fn link_verified_file_noreplace(
        &self,
        original: &VerifiedFile,
        original_name: &OsStr,
        witness: &OsStr,
        entry_limit: usize,
    ) -> io::Result<()> {
        super::validate_child(original_name)?;
        super::validate_child(witness)?;
        let source = original_name.as_encoded_bytes();
        let target = witness.as_encoded_bytes();
        if original.name != original_name
            || !source.is_ascii()
            || !target.is_ascii()
            || source.eq_ignore_ascii_case(target)
            || self.directory_identity()? != original.parent.directory_identity()?
            || !original.is_current_single_link()?
        {
            return Err(denied("expected the held original in its private parent"));
        }
        self.require_local_ntfs()?;
        // Reserve one enumeration slot for the new link. NT lookups are
        // case-insensitive and may accept an 8.3 alias of a different spelling.
        let entries = self.entries(entry_limit.saturating_sub(1))?;
        if !entries
            .iter()
            .any(|e| e.name == original_name && e.kind == EntryKind::File)
        {
            return Err(denied("missing canonical original file name"));
        }
        self.link_private_file_noreplace(&original.file, original_name, witness)?;
        self.open_linked_pair(
            original_name,
            witness,
            entry_limit,
            original.identity.to_bytes(),
        )?;
        Ok(())
    }

    /// Withdraw only the witness name from the exact two-link pair in a stable
    /// private directory. The caller supplies the known original and witness
    /// names in that order. On error inspect both names before another attempt.
    pub fn withdraw_linked_witness(
        &self,
        original_name: &OsStr,
        witness: &OsStr,
        entry_limit: usize,
        expected_id: [u8; 24],
    ) -> io::Result<()> {
        self.require_local_ntfs()?;
        let (original, _) =
            self.open_linked_pair(original_name, witness, entry_limit, expected_id)?;
        // A new relative open binds deletion to the witness name. A duplicated
        // or reopened original handle can still refer to the other name.
        let selected = public_handle(open_relative(
            &self.0.file,
            witness,
            DELETE | READ_ATTRIBUTES,
            SHARE_ALL,
            FILE_OPEN,
            FILE_NON_DIRECTORY_FILE,
        )?)?;
        let object = info(&selected)?;
        if object.kind != EntryKind::File
            || object.links != 2
            || object.identity != original.identity
        {
            return Err(denied("private witness changed before withdrawal"));
        }
        let flags: u32 = 1 | 2; // FILE_DISPOSITION_DELETE | FILE_DISPOSITION_POSIX_SEMANTICS
        // SAFETY: FileDispositionInfoEx takes one DWORD. The selected, live
        // handle has DELETE access and was opened through the witness name.
        if unsafe {
            SetFileInformationByHandle(
                selected.as_raw_handle(),
                21,
                (&flags as *const u32).cast(),
                size_of_val(&flags) as u32,
            )
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        drop(selected);
        if !original.is_current_single_link()? || self.entry_present(witness)? {
            return Err(denied(
                "withdrawal did not leave the original single-link file",
            ));
        }
        Ok(())
    }

    /// Replace the active file through its held NTFS parent while a second
    /// canonical name retains the original. The caller owns the namespace
    /// and file contents exclusively, supplies the approved native identities
    /// and keeps its writer lock through reconciliation. Existing readers of
    /// the original retain that object. Inspect all three names after a
    /// submitted rename fails or its result cannot be confirmed.
    pub fn replace_witnessed_original(
        &self,
        candidate: &OsStr,
        active: &OsStr,
        rollback: &OsStr,
        entry_limit: usize,
        candidate_id: [u8; 24],
        original_id: [u8; 24],
    ) -> Result<(), PublishError> {
        use PublishError::{AfterRename, BeforeRename, RenameOutcomeUnknown};

        super::validate_child(candidate).map_err(BeforeRename)?;
        let spelling = candidate.as_encoded_bytes();
        if !spelling.is_ascii()
            || spelling.eq_ignore_ascii_case(active.as_encoded_bytes())
            || spelling.eq_ignore_ascii_case(rollback.as_encoded_bytes())
            || candidate_id == original_id
        {
            return Err(BeforeRename(denied(
                "expected a distinct private candidate",
            )));
        }
        self.require_local_ntfs().map_err(BeforeRename)?;
        let (_original, retained) = self
            .open_linked_pair_with_candidate(
                active,
                rollback,
                entry_limit,
                original_id,
                Some(candidate),
            )
            .map_err(BeforeRename)?;
        let source = open_relative(
            &self.0.file,
            candidate,
            DELETE | READ_ATTRIBUTES,
            SHARE_ALL,
            FILE_OPEN,
            FILE_NON_DIRECTORY_FILE,
        )
        .and_then(public_handle)
        .map_err(BeforeRename)?;
        let selected = info(&source).map_err(BeforeRename)?;
        if selected.kind != EntryKind::File
            || selected.links != 1
            || selected.identity.to_bytes() != candidate_id
        {
            return Err(BeforeRename(denied(
                "private replacement candidate changed",
            )));
        }
        let name = RenameName::new(active).map_err(BeforeRename)?;
        set_entry_name(&source, &self.0.file, name, NameOperation::Replace)
            .map_err(RenameOutcomeUnknown)?;
        drop(source);
        if self.entry_present(candidate).map_err(AfterRename)?
            || self.single_link_identity(active).map_err(AfterRename)? != selected.identity
            || !retained.is_current_single_link().map_err(AfterRename)?
        {
            return Err(AfterRename(denied(
                "could not confirm both settings files after replacement",
            )));
        }
        Ok(())
    }

    /// Add a witness for the held single-link file in this private staging directory.
    /// The caller controls both names and file contents and verifies the resulting
    /// pair before recording it. An occupied witness is preserved. On error leave
    /// the incomplete stage in place for inspection.
    pub fn link_private_file_noreplace(
        &self,
        source: &File,
        source_name: &OsStr,
        witness: &OsStr,
    ) -> io::Result<()> {
        super::validate_child(source_name)?;
        super::validate_child(witness)?;
        let named = public_handle(open_entry_for_metadata(&self.0.file, source_name)?)?;
        let selected = info(&named)?;
        // FileLinkInformation needs no data access. Reopen the caller's actual
        // object synchronously so the native status block cannot outlive the call.
        let link_source = reopen_pinned(source, READ_ATTRIBUTES)?;
        let held = info(&link_source)?;
        if held.links != 1
            || selected.links != 1
            || !held.agrees_with_entry(held.identity, &selected)
        {
            return Err(denied("expected the original single-link private file"));
        }
        set_entry_name(
            &link_source,
            &self.0.file,
            RenameName::new(witness)?,
            NameOperation::Link,
        )
    }
}

#[repr(u32)]
enum NameOperation {
    Rename = 10,  // FileRenameInformation
    Link = 11,    // FileLinkInformation
    Replace = 65, // FileRenameInformationEx
}

fn set_entry_name(
    file: &File,
    destination: &File,
    name: RenameName,
    operation: NameOperation,
) -> io::Result<()> {
    let RenameName { text, name_bytes } = name;
    let offset = std::mem::offset_of!(LinkOrRenameInformation, first_unit);
    let size = (offset + usize::from(name_bytes)).max(size_of::<LinkOrRenameInformation>());
    let mut record = vec![0usize; size.div_ceil(size_of::<usize>())];
    let raw = record.as_mut_ptr().cast::<u8>();
    let header = raw.cast::<LinkOrRenameInformation>();
    let mut io_status = IoStatusBlock::default();
    // SAFETY: record is pointer-aligned and large enough for the native header
    // and the counted UTF-16 flexible array. FILE_LINK_INFORMATION and
    // FILE_RENAME_INFORMATION share this layout on both supported 64-bit targets.
    // Only FileRenameInformationEx uses the full flags field. The ordinary
    // rename and link classes use a zero ReplaceIfExists byte.
    // Target and source handles outlive this synchronous operation.
    let status = unsafe {
        if matches!(operation, NameOperation::Replace) {
            // FILE_RENAME_REPLACE_IF_EXISTS | FILE_RENAME_POSIX_SEMANTICS
            (&raw mut (*header).flags).write(3);
        }
        (&raw mut (*header).root).write(destination.as_raw_handle());
        (&raw mut (*header).name_bytes).write(u32::from(name_bytes));
        ptr::copy_nonoverlapping(text.as_ptr(), raw.add(offset).cast::<u16>(), text.len());
        NtSetInformationFile(
            file.as_raw_handle(),
            &mut io_status,
            raw.cast(),
            size as u32,
            operation as u32,
        )
    };
    check_nt(status)
}

#[derive(Debug)]
pub(super) struct Transaction {
    directory: File,
}

impl Transaction {
    pub(super) fn new(parent: &Directory) -> io::Result<Self> {
        let name = transaction_name()?;
        let directory = open_relative(
            &parent.0.file,
            &name,
            DIRECTORY_ACCESS | DELETE,
            SHARE_READ_WRITE,
            FILE_CREATE,
            FILE_DIRECTORY_FILE,
        )?;
        info(&directory)?.require(EntryKind::Directory)?;
        Ok(Self { directory })
    }

    pub(super) fn create_payload(&self) -> io::Result<File> {
        // An exclusive handle prevents competing opens until publication or cancellation.
        let file = open_relative(
            &self.directory,
            OsStr::new("payload"),
            0xc0000000 | DELETE,
            0,
            FILE_CREATE,
            FILE_NON_DIRECTORY_FILE,
        )?;
        info(&file)?.require(EntryKind::File)?;
        Ok(file)
    }

    pub(super) fn rename_payload(
        &self,
        file: &File,
        destination: &File,
        name: RenameName,
    ) -> io::Result<()> {
        set_entry_name(file, destination, name, NameOperation::Rename)
    }

    pub(super) fn prepare_rename(&self, _file: &File, name: &OsStr) -> io::Result<RenameName> {
        RenameName::new(name)
    }

    pub(super) fn remove_payload(&self, file: &File) -> io::Result<()> {
        mark_delete(file)
    }

    pub(super) fn remove_directory(self) -> io::Result<()> {
        mark_delete(&self.directory)
    }
}
