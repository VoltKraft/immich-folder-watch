//! Handle-bound operations beneath a configured media directory.
//!
//! Media access begins by resolving the configured root. Each
//! child operation takes one native name relative to a retained parent. A
//! directory may be renamed while open on Linux. Its replacement receives no
//! authority from the original pathname.

use std::ffi::{OsStr, OsString};
use std::fs::{File, FileTimes, Metadata};
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::{Component, Path, PathBuf};
use std::sync::Arc;
use std::time::SystemTime;

#[cfg(not(all(
    any(target_os = "linux", windows),
    any(target_arch = "x86_64", target_arch = "aarch64")
)))]
compile_error!("safe-fs requires Linux or Windows on x86_64 or aarch64");

#[cfg(target_os = "linux")]
#[path = "linux.rs"]
mod native;
#[cfg(target_os = "linux")]
pub use native::AlbumMoveContents;

mod staging;
pub use staging::{Download, PublishError, RecoveryArea};
mod unlink;
#[cfg(target_os = "linux")]
mod unlink_linux;
#[cfg(any(windows, test))]
mod unlink_windows;
pub mod watch;
pub use unlink::{UnlinkObserver, UnlinkParent, UnlinkToken};

#[cfg(windows)]
mod legacy_config_path;
#[cfg(windows)]
pub use legacy_config_path::{existing_legacy_long_path, expand_legacy_config_path};

#[cfg(windows)]
#[path = "windows.rs"]
mod native;
#[cfg(windows)]
pub use native::{
    WindowsWriteTime, windows_common_data_directory, windows_local_data_directory,
    windows_login_user_sid, windows_path_starts_with,
};
#[cfg(test)]
#[path = "../tests/support/mod.rs"]
mod test_support;
#[cfg(any(windows, test))]
mod windows_identity;

// Existing transactions use this namespace on disk. A recovery area must
// remain invisible to ordinary enumeration, including after an upgrade.
const INTERNAL_PREFIX: &str = ".ifw-internal-";

/// Whether any component uses the filesystem adapter's reserved prefix. Both separator
/// spellings are significant in remote names, including on Linux.
pub fn internal_name(name: &OsStr) -> bool {
    name.as_encoded_bytes()
        .split(|b| matches!(b, b'/' | b'\\'))
        .any(|part| {
            part.get(..INTERNAL_PREFIX.len())
                .is_some_and(|prefix| prefix.eq_ignore_ascii_case(INTERNAL_PREFIX.as_bytes()))
        })
}

/// Check a single native child name, including the names reserved for internal
/// files. Directory operations repeat this check before accessing the entry.
pub fn validate_child(name: &OsStr) -> io::Result<()> {
    let bytes = name.as_encoded_bytes();
    if bytes.is_empty()
        || matches!(bytes, b"." | b"..")
        || bytes.contains(&0)
        || bytes.contains(&b'/')
        || internal_name(name)
        || (cfg!(windows)
            && (bytes.contains(&b'\\')
                || bytes.contains(&b':')
                || bytes.ends_with(b" ")
                || bytes.ends_with(b".")))
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "expected one authorized child name",
        ));
    }
    Ok(())
}

fn denied(reason: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::PermissionDenied, reason)
}

fn generated_filename(name: &OsStr) -> io::Result<()> {
    validate_child(name)?;
    let bytes = name.as_encoded_bytes();
    if bytes.ends_with(b".")
        || !bytes
            .iter()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'-' | b'_'))
    {
        return Err(denied("expected a generated ASCII filename"));
    }
    Ok(())
}

/// An OS object identifier is comparable only while the selected object is pinned.
/// It carries no authority to mutate a file after closing its handle.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct FileIdentity {
    volume: u64,
    file: u128,
}

/// Session-local evidence for comparing objects across a rename. It cannot
/// open a file or authorize deletion. Compare the live names, contents and
/// mapping independently before changing an existing mapping.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RenameToken {
    #[cfg(target_os = "linux")]
    mount_id: i32,
    #[cfg(target_os = "linux")]
    filesystem: i64,
    #[cfg(target_os = "linux")]
    payload: [u8; 20],
}

/// Pins a single ordinary file while allowing its owner to rename or unlink it.
pub struct FileObservation {
    file: File,
    identity: FileIdentity,
}

fn recorded_generation(file: &File) -> io::Result<Option<[u8; 32]>> {
    let mut stamp = [0; 32];
    #[cfg(target_os = "linux")]
    {
        let filesystem = native::filesystem_type(file)?;
        if let Some(token) = native::rename_token_on(file, filesystem)? {
            // The export handle contains the filesystem's inode generation. A
            // mount ID is session-local and can change on an ordinary reboot.
            stamp[0] = 1;
            stamp[1..9].copy_from_slice(&token.filesystem.to_be_bytes());
            stamp[9..29].copy_from_slice(&token.payload);
            return Ok(Some(stamp));
        }
        // Only use a native birth time from tmpfs, ext, btrfs or XFS. A
        // remote or translated filesystem may synthesize its creation time.
        if !matches!(filesystem, 0x0102_1994 | 0xef53 | 0x9123_683e | 0x5846_5342) {
            return Ok(None);
        }
        stamp[13..21].copy_from_slice(&filesystem.to_be_bytes());
    }
    let Some(birth) = file
        .metadata()?
        .created()
        .ok()
        .and_then(|time| time.duration_since(std::time::UNIX_EPOCH).ok())
        .filter(|time| !time.is_zero())
    else {
        return Ok(None);
    };
    stamp[0] = 2;
    stamp[1..9].copy_from_slice(&birth.as_secs().to_be_bytes());
    stamp[9..13].copy_from_slice(&birth.subsec_nanos().to_be_bytes());
    Ok(Some(stamp))
}

impl FileObservation {
    /// Generation of the held object, when its filesystem supplies one suitable
    /// for comparison after reopening. Always compare the native object ID too.
    pub fn recorded_generation(&self) -> io::Result<Option<[u8; 32]>> {
        recorded_generation(&self.file)
    }

    /// Change timestamp of this held object, including edits that restore its mtime.
    pub fn change_stamp(&self) -> io::Result<[u8; 16]> {
        native::change_stamp(&self.file)
    }

    /// Borrow the original bytes of an observation made from a verified reader.
    /// A metadata-only observation has no guaranteed read access.
    pub fn reader(&self) -> impl Read + Seek + '_ {
        &self.file
    }

    pub fn identity(&self) -> FileIdentity {
        self.identity
    }

    /// A moved file still has a link. A pending Windows deletion can finish
    /// only after all observers release their handles.
    pub fn is_unlinked(&self) -> io::Result<bool> {
        native::is_unlinked(&self.file)
    }
}

impl FileIdentity {
    /// Compare native volume identifiers while the original object is held.
    pub fn same_volume(self, other: Self) -> bool {
        self.volume == other.volume
    }

    /// Identify a regular file through the caller's already open handle.
    pub fn from_file(file: &File) -> io::Result<Self> {
        Self::from_handle(file, EntryKind::File)
    }

    /// Identify an ordinary directory through the caller's already open handle.
    pub fn from_directory(directory: &File) -> io::Result<Self> {
        Self::from_handle(directory, EntryKind::Directory)
    }

    fn from_handle(file: &File, kind: EntryKind) -> io::Result<Self> {
        let selected = native::info(file)?;
        selected.require(kind)?;
        Ok(selected.identity)
    }

    /// Big-endian volume and file identifiers for comparison while a hard-link
    /// witness preserves the object. The bytes alone cannot authorize recovery.
    pub fn to_bytes(self) -> [u8; 24] {
        let mut bytes = [0; 24];
        bytes[..8].copy_from_slice(&self.volume.to_be_bytes());
        bytes[8..].copy_from_slice(&self.file.to_be_bytes());
        bytes
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum EntryKind {
    Directory,
    File,
    Other,
}

#[derive(Debug)]
struct ObjectInfo {
    kind: EntryKind,
    identity: FileIdentity,
    links: u64,
}

impl ObjectInfo {
    fn require(&self, kind: EntryKind) -> io::Result<()> {
        if self.kind != kind {
            return Err(denied("unexpected filesystem object type"));
        }
        Ok(())
    }

    fn agrees_with_entry(&self, acquired: FileIdentity, entry: &Self) -> bool {
        self.kind == EntryKind::File
            && entry.kind == EntryKind::File
            && self.identity == acquired
            && entry.identity == acquired
    }
}

#[derive(Debug, Eq, PartialEq)]
pub struct Entry {
    pub name: OsString,
    pub kind: EntryKind,
}

#[derive(Debug)]
struct DirectoryHandles {
    file: File,
    // Windows pins the ancestors against rename for the lifetime of this lease.
    _parent: Option<Directory>,
    #[cfg(target_os = "linux")]
    containers: Arc<native::Containers>,
    #[cfg(windows)]
    enumeration: std::sync::Mutex<()>,
}

/// A pinned directory and its ancestor handles. Cloning shares the capability
/// with a queued operation without opening any names again.
#[derive(Clone, Debug)]
pub struct Directory(Arc<DirectoryHandles>);

#[derive(Clone, Copy, PartialEq, Eq)]
enum FileAccess {
    Read,
    ReadSingleLink,
    #[cfg(target_os = "linux")]
    ReadSingleLinkUnlocked,
    #[cfg(windows)]
    ReadDenyWriteAndDelete,
    #[cfg(windows)]
    LegacyConfigGuard,
    RepairTimes,
    WriterLock,
    ExistingWriterLock,
}

fn entry_present_at(parent: &File, name: &OsStr) -> io::Result<bool> {
    match native::open_entry_for_metadata(parent, name) {
        Ok(_) => Ok(true),
        // ENOENT on Linux and ERROR_FILE_NOT_FOUND on Windows. A missing
        // volume or inaccessible parent must not certify an absent child.
        Err(error) if error.raw_os_error() == Some(2) => Ok(false),
        Err(error) => Err(error),
    }
}

impl Directory {
    /// Directory generation that is unaffected by creating or removing siblings.
    pub fn recorded_generation(&self) -> io::Result<Option<[u8; 32]>> {
        #[cfg(windows)]
        if !self.is_local_ntfs()? {
            return Ok(None);
        }
        recorded_generation(&self.0.file)
    }

    /// Reopen only the exact original name in a recorded recovery
    /// generation for identity comparison. This grants no mutation capability.
    pub fn observe_recovery(
        &self,
        area: RecoveryArea,
        generation: &[u8; 32],
        leaf: &OsStr,
    ) -> io::Result<FileObservation> {
        self.recovery_file(area, generation, leaf, false)
    }

    /// Confirm an interrupted move before committing its removal record.
    /// On Linux repeat the directory flushes that may have been interrupted.
    /// Compare the returned observation with the recorded original before commit.
    pub fn confirm_recovery(
        &self,
        area: RecoveryArea,
        generation: &[u8; 32],
        leaf: &OsStr,
    ) -> io::Result<FileObservation> {
        self.recovery_file(area, generation, leaf, true)
    }

    fn recovery_file(
        &self,
        area: RecoveryArea,
        generation: &[u8; 32],
        leaf: &OsStr,
        confirm: bool,
    ) -> io::Result<FileObservation> {
        validate_child(leaf)?;
        let file = native::recovered_file(
            &self.0.file,
            area.name(),
            &staging::recovery_generation(generation),
            leaf,
            confirm,
        )?;
        let selected = native::info(&file)?;
        selected.require(EntryKind::File)?;
        if selected.links != 1 {
            return Err(denied("the recovered original has another link"));
        }
        Ok(FileObservation {
            file,
            identity: selected.identity,
        })
    }

    /// Bytes available to the caller on the filesystem of this held directory.
    pub fn available_space(&self) -> io::Result<u64> {
        native::available_space(&self.0.file)
    }

    /// Observe a generation-bearing identity through this directory's held handle.
    pub fn rename_token(&self) -> io::Result<Option<RenameToken>> {
        native::rename_token(&self.0.file)
    }

    fn from_file(file: File, parent: Option<Self>) -> io::Result<Self> {
        native::info(&file)?.require(EntryKind::Directory)?;
        #[cfg(target_os = "linux")]
        let containers = parent
            .as_ref()
            .map(|p| Arc::clone(&p.0.containers))
            .unwrap_or_default();
        Ok(Self(Arc::new(DirectoryHandles {
            file,
            _parent: parent,
            #[cfg(target_os = "linux")]
            containers,
            #[cfg(windows)]
            enumeration: std::sync::Mutex::new(()),
        })))
    }

    /// Pin an absolute root supplied by the settings or portal adapter. Its
    /// ancestors are part of that initial grant. The final entry must be a real
    /// directory, including when the input has a trailing separator or dot.
    pub fn open_root(path: &Path) -> io::Result<Self> {
        if !path.is_absolute()
            || path.components().any(|c| {
                c == Component::ParentDir
                    || matches!(c, Component::Normal(name) if internal_name(name))
            })
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "expected an absolute normalized watch root",
            ));
        }
        let root: PathBuf = path.components().collect();
        Self::from_file(native::open_root(&root)?, None)
    }

    pub fn open_directory(&self, name: &OsStr) -> io::Result<Self> {
        validate_child(name)?;
        Self::from_file(
            native::open_directory(&self.0.file, name)?,
            Some(self.clone()),
        )
    }

    /// Create or open one ordinary child below this directory without following links.
    pub fn ensure_directory(&self, name: &OsStr) -> io::Result<Self> {
        validate_child(name)?;
        Self::from_file(
            native::ensure_directory(&self.0.file, name)?,
            Some(self.clone()),
        )
    }

    /// Reserve a new child in a caller-controlled parent with stable ancestors.
    /// Existing entries are never opened as the new directory. On Linux the
    /// effective user owns a mode-0700 directory. On Windows its protected
    /// DACL grants inheritable full access to this user, SYSTEM and administrators.
    /// A failed privacy check can leave an empty directory for inspection.
    pub fn create_private_directory_new(&self, name: &OsStr) -> io::Result<Self> {
        validate_child(name)?;
        Self::from_file(
            native::create_private_directory(&self.0.file, name)?,
            Some(self.clone()),
        )
    }

    /// Create or admit a private profile directory through its chosen parent.
    /// Requires the effective user's protected directory policy. On Linux the
    /// child must also belong to the same mount as the held parent.
    pub fn ensure_private_directory(&self, name: &OsStr) -> io::Result<Self> {
        validate_child(name)?;
        Self::from_file(
            native::ensure_private_directory(&self.0.file, name)?,
            Some(self.clone()),
        )
    }

    /// Admit an existing private child under the same policy as its creation
    /// without recreating a directory missing from an interrupted operation.
    pub fn open_private_directory(&self, name: &OsStr) -> io::Result<Self> {
        validate_child(name)?;
        Self::from_file(
            native::open_private_directory(&self.0.file, name)?,
            Some(self.clone()),
        )
    }

    /// Check an optional member through its metadata handle, without taking any
    /// lock or opening file data. Missing names are allowed during admission.
    pub fn check_private_file_if_present(&self, name: &OsStr) -> io::Result<()> {
        validate_child(name)?;
        let file = match native::open_entry_for_metadata(&self.0.file, name) {
            Ok(file) => file,
            Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(()),
            Err(error) => return Err(error),
        };
        let observed = native::info(&file)?;
        observed.require(EntryKind::File)?;
        if observed.links != 1 {
            return Err(denied("a private profile member has another link"));
        }
        native::require_private_member(&self.0.file, &file)
    }

    /// Open a single-link private profile member on its original mount. Recheck
    /// the actual read handle independently of any earlier metadata inspection.
    pub fn open_private_file(&self, name: &OsStr) -> io::Result<VerifiedFile> {
        self.check_private_file_if_present(name)?;
        let file = self.open_single_link_file(name)?;
        native::require_private_member(&self.0.file, &file.file)?;
        Ok(file)
    }

    /// Create a new writable file relative to a held, caller-controlled private
    /// directory. An existing name or alias is preserved. The caller can flush
    /// the result and keep its identity alive while reopening it for publication.
    pub fn create_private_file_noreplace(&self, name: &OsStr) -> io::Result<File> {
        self.create_profile_member(name, native::create_private_file)
    }

    /// Create a private receipt in a user-selected profile root. On Windows,
    /// give it the application user's protected file ACL at creation because
    /// the root may use the ordinary account's inherited permissions.
    pub fn create_private_receipt(&self, name: &OsStr) -> io::Result<File> {
        #[cfg(windows)]
        let create = native::create_protected_file;
        #[cfg(unix)]
        let create = native::create_private_file;
        let file = self.create_profile_member(name, create)?;
        native::require_private_member(&self.0.file, &file)?;
        Ok(file)
    }

    fn create_profile_member(
        &self,
        name: &OsStr,
        create: fn(&File, &OsStr) -> io::Result<File>,
    ) -> io::Result<File> {
        generated_filename(name)?;
        let file = create(&self.0.file, name)?;
        let created = native::info(&file)?;
        if created.kind != EntryKind::File
            || created.links != 1
            || self.single_link_identity(name)? != created.identity
        {
            return Err(denied("new private file changed during creation"));
        }
        Ok(file)
    }

    /// Retain an identity witness without preventing a subsequent user rename.
    pub fn observe_child_directory(&self, name: &OsStr) -> io::Result<File> {
        validate_child(name)?;
        let file = native::observe_child_directory(&self.0.file, name)?;
        native::info(&file)?.require(EntryKind::Directory)?;
        Ok(file)
    }

    /// Read the identity of a named ordinary file relative to this held
    /// directory, without following a link or opening a data handle. A file
    /// with several hard links can be compared to an already pinned object.
    pub fn file_identity(&self, name: &OsStr) -> io::Result<FileIdentity> {
        validate_child(name)?;
        let object = native::entry_info(&self.0.file, name)?;
        object.require(EntryKind::File)?;
        Ok(object.identity)
    }

    /// Pin the enumerated ordinary filename with metadata-only access. Reject
    /// hard links, reparse points, NTFS alternate spellings and replaced entries.
    pub fn observe_child_file(&self, name: &OsStr) -> io::Result<FileObservation> {
        validate_child(name)?;
        let file = native::observe_child_file(&self.0.file, name)?;
        let object = native::info(&file)?;
        object.require(EntryKind::File)?;
        if object.links != 1 || object.identity != self.single_link_identity(name)? {
            return Err(denied("expected the same single-link media file"));
        }
        Ok(FileObservation {
            file,
            identity: object.identity,
        })
    }

    pub fn matches_observation(&self, observation: &File) -> io::Result<bool> {
        let selected = native::info(observation)?;
        selected.require(EntryKind::Directory)?;
        Ok(selected.identity == self.directory_identity()?)
    }

    /// Distinguish removal from a move outside the selected watch tree.
    pub fn observation_is_unlinked(observation: &File) -> io::Result<bool> {
        native::info(observation)?.require(EntryKind::Directory)?;
        native::is_unlinked(observation)
    }

    /// Rename the selected child directory within its held watch root, preserving
    /// an occupied destination and checking the still-live identity witness.
    pub fn rename_child_directory_noreplace(
        &self,
        old: &OsStr,
        new: &OsStr,
        expected: &File,
    ) -> io::Result<()> {
        validate_child(old)?;
        validate_child(new)?;
        native::rename_child_directory(self, old, new, expected)
    }

    /// Check whether a name under this held directory is occupied. A link or
    /// reparse point counts as present. Never follow the entry or open its data.
    pub fn entry_present(&self, name: &OsStr) -> io::Result<bool> {
        validate_child(name)?;
        entry_present_at(&self.0.file, name)
    }

    /// Read a Linux user attribute from this open directory. The size of
    /// the supplied buffer bounds the read even if the attribute changes.
    #[cfg(target_os = "linux")]
    pub fn read_user_attribute(
        &self,
        name: &std::ffi::CStr,
        buffer: &mut [u8],
    ) -> io::Result<usize> {
        if !name.to_bytes().starts_with(b"user.")
            || name.to_bytes() == b"user."
            || buffer.is_empty()
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "expected a user attribute and a nonempty buffer",
            ));
        }
        native::read_directory_attribute(&self.0.file, name, buffer)
    }

    fn file_lease(&self, name: &OsStr, access: FileAccess) -> io::Result<VerifiedFile> {
        validate_child(name)?;
        let file = native::open_file(&self.0.file, name, access)?;
        let info = native::info(&file)?;
        info.require(EntryKind::File)?;
        Ok(VerifiedFile {
            file,
            identity: info.identity,
            parent: self.clone(),
            name: name.into(),
        })
    }

    /// Authorize a regular file for reading, hashing and metadata observations.
    pub fn open_file(&self, name: &OsStr) -> io::Result<VerifiedFile> {
        self.file_lease(name, FileAccess::Read)
    }

    /// Open an ordinary file and require a current single link. Linux checks the
    /// pinned metadata handle before opening a data descriptor, so rejecting a
    /// known alias cannot release this process's existing SQLite record locks.
    pub fn open_single_link_file(&self, name: &OsStr) -> io::Result<VerifiedFile> {
        let held = self.file_lease(name, FileAccess::ReadSingleLink)?;
        if !held.is_current_single_link()? {
            return Err(denied("expected the current single-link file"));
        }
        Ok(held)
    }

    /// Open a generated single-link file read-only without acquiring a shared
    /// lock. For protocols that acquire an exclusive lock separately or need
    /// to inspect the file while their own process holds that lock.
    #[cfg(target_os = "linux")]
    pub fn open_unlocked_single_link_file(&self, name: &OsStr) -> io::Result<VerifiedFile> {
        generated_filename(name)?;
        let held = self.file_lease(name, FileAccess::ReadSingleLinkUnlocked)?;
        if !held.is_current_single_link()? {
            return Err(denied("expected the current single-link file"));
        }
        Ok(held)
    }

    /// Pin a regular single-link file while denying writes and replacement.
    #[cfg(windows)]
    pub fn hold_read_only_file(&self, name: &OsStr) -> io::Result<VerifiedFile> {
        let held = self.file_lease(name, FileAccess::ReadDenyWriteAndDelete)?;
        if !held.is_current_single_link()? {
            return Err(denied("expected the current single-link file"));
        }
        Ok(held)
    }

    /// Pin the registered executable against replacement and verify the actual
    /// process image mapping. A copy with identical bytes is a different file.
    #[cfg(windows)]
    pub fn hold_running_image(&self, name: &OsStr) -> io::Result<VerifiedFile> {
        let held = self.hold_read_only_file(name)?;
        if !native::is_running_image(&held.file)? {
            return Err(denied(
                "the registered file is not the running worker image",
            ));
        }
        Ok(held)
    }

    /// Hold a retained configuration without writing it. Readers which share
    /// writes (including other Rust importers) remain compatible. The shipping
    /// desktop opens its configuration with only read sharing.
    #[cfg(windows)]
    pub fn hold_legacy_config(&self, name: &OsStr) -> io::Result<VerifiedFile> {
        let held = self.file_lease(name, FileAccess::LegacyConfigGuard)?;
        if !held.is_current_single_link()? {
            return Err(denied(
                "expected the current single-link legacy configuration",
            ));
        }
        Ok(held)
    }

    /// Open the two canonical ASCII names of a hard-linked private payload.
    /// The owner keeps the directory, its mounts and entries stable throughout
    /// inspection. Enumeration rejects alternate spellings and short aliases.
    /// Both metadata handles must match the independently recorded identity
    /// before either data handle is opened.
    pub fn open_linked_pair(
        &self,
        first: &OsStr,
        second: &OsStr,
        entry_limit: usize,
        expected_id: [u8; 24],
    ) -> io::Result<(VerifiedFile, VerifiedFile)> {
        self.open_linked_pair_with_candidate(first, second, entry_limit, expected_id, None)
    }

    // A Windows replacement also needs the candidate's exact spelling in this
    // bounded inventory. Its single-link identity is checked on the DELETE handle.
    fn open_linked_pair_with_candidate(
        &self,
        first: &OsStr,
        second: &OsStr,
        entry_limit: usize,
        expected_id: [u8; 24],
        candidate: Option<&OsStr>,
    ) -> io::Result<(VerifiedFile, VerifiedFile)> {
        validate_child(first)?;
        validate_child(second)?;
        let a = first.as_encoded_bytes();
        let b = second.as_encoded_bytes();
        if !a.is_ascii() || !b.is_ascii() || a.eq_ignore_ascii_case(b) {
            return Err(denied("expected two distinct canonical ASCII names"));
        }
        let entries = self.entries(entry_limit)?;
        for name in [first, second].into_iter().chain(candidate) {
            if !entries
                .iter()
                .any(|e| e.name == name && e.kind == EntryKind::File)
            {
                return Err(denied("missing canonical file name"));
            }
        }
        let first_pin = native::open_entry_for_metadata(&self.0.file, first)?;
        let second_pin = native::open_entry_for_metadata(&self.0.file, second)?;
        let first_info = native::info(&first_pin)?;
        let second_info = native::info(&second_pin)?;
        let identity = first_info.identity;
        if identity.to_bytes() != expected_id
            || !first_info.agrees_with_entry(identity, &second_info)
            || first_info.links != 2
            || second_info.links != 2
        {
            return Err(denied("expected exactly two links to one regular file"));
        }
        let open = |pin: &File, name: &OsStr| -> io::Result<VerifiedFile> {
            let held = VerifiedFile {
                file: native::read_pinned(pin)?,
                parent: self.clone(),
                name: name.to_owned(),
                identity,
            };
            held.require_current_pair_member()?;
            Ok(held)
        };
        Ok((open(&first_pin, first)?, open(&second_pin, second)?))
    }

    /// Claim a persistent empty lock file in a caller-controlled directory.
    /// Every cooperating writer must use the same name and leave it in place
    /// across shutdown. The caller prevents rebinding of this private entry.
    pub fn try_lock_file(&self, name: &OsStr) -> io::Result<FileLock> {
        self.lock_file(name, FileAccess::WriterLock, false, File::try_lock)
    }

    /// Acquire an existing empty single-link lock without ever creating it.
    pub fn try_lock_existing_file(&self, name: &OsStr) -> io::Result<FileLock> {
        self.lock_file(name, FileAccess::ExistingWriterLock, false, File::try_lock)
    }

    /// Claim the persistent writer lock after verifying the private file's
    /// ownership, permissions and Linux mount on the handle that will be locked.
    pub fn try_lock_private_file(&self, name: &OsStr) -> io::Result<FileLock> {
        self.check_private_file_if_present(name)?;
        self.lock_file(name, FileAccess::WriterLock, true, File::try_lock)
    }

    /// Share a private persistent lock with other readers. An exclusive
    /// `try_lock_private_file` on this name conflicts until every reader exits.
    pub fn try_lock_private_file_shared(&self, name: &OsStr) -> io::Result<FileLock> {
        self.check_private_file_if_present(name)?;
        self.lock_file(name, FileAccess::WriterLock, true, File::try_lock_shared)
    }

    fn lock_file(
        &self,
        name: &OsStr,
        access: FileAccess,
        private: bool,
        lock: fn(&File) -> Result<(), std::fs::TryLockError>,
    ) -> io::Result<FileLock> {
        let held = self.file_lease(name, access)?;
        if private {
            native::require_private_member(&self.0.file, &held.file)?;
        }
        if held.metadata()?.len() != 0 || !held.is_current_single_link()? {
            return Err(denied("expected an empty single-link writer lock"));
        }
        lock(&held.file)?;
        if !held.is_current_single_link()? {
            return Err(denied("writer lock entry changed"));
        }
        Ok(FileLock { held })
    }

    /// Compare live directory handles. Both handles must still be held.
    pub fn same_directory(&self, other: &Self) -> io::Result<bool> {
        Ok(native::info(&self.0.file)?.identity == native::info(&other.0.file)?.identity)
    }

    /// Acquire explicit timestamp-write authority over the selected file.
    pub fn open_for_time_repair(&self, name: &OsStr) -> io::Result<TimeRepairFile> {
        self.file_lease(name, FileAccess::RepairTimes)
            .map(TimeRepairFile)
    }

    /// Create a private stage for a single destination name. The destination
    /// is claimed atomically during publication.
    pub fn begin_download(&self, name: &OsStr) -> io::Result<Download> {
        validate_child(name)?;
        Download::new(self, name)
    }

    /// Enumerate immediate children under this same directory handle. A link,
    /// denied or disappearing entry, malformed result, or exceeded limit fails
    /// the entire call. The limit includes reserved names encountered on disk.
    pub fn entries(&self, mut limit: usize) -> io::Result<Vec<Entry>> {
        self.entries_with_budget(&mut limit)
    }

    /// Charge names to the caller's shared walk budget, including reserved
    /// entries and entries visited before an error.
    pub fn entries_with_budget(&self, remaining: &mut usize) -> io::Result<Vec<Entry>> {
        let mut entries = Vec::new();
        self.visit_entries(
            || {
                *remaining = remaining
                    .checked_sub(1)
                    .ok_or_else(|| io::Error::other("directory enumeration limit reached"))?;
                Ok(())
            },
            |entry| {
                entries.push(entry);
                Ok(())
            },
        )?;
        Ok(entries)
    }

    /// Visit each verified child in native enumeration order through the held directory.
    /// Before inspecting each name, including reserved entries, call `before_entry` for
    /// cancellation or budgeting. An error from either callback or the filesystem means
    /// the inventory is incomplete. On Windows the cursor is exclusive to this call;
    /// callbacks may open children but must not enumerate this same handle again.
    pub fn visit_entries(
        &self,
        mut before_entry: impl FnMut() -> io::Result<()>,
        mut visit: impl FnMut(Entry) -> io::Result<()>,
    ) -> io::Result<()> {
        self.visit_child_names(|name| {
            before_entry()?;
            if internal_name(&name) {
                return Ok(());
            }
            validate_child(&name)?;
            let kind = native::entry_info(&self.0.file, &name)?.kind;
            visit(Entry { name, kind })
        })
    }

    /// Stream names from the held directory without inspecting or following children.
    /// Names include links and reserved entries and do not authorize any operation.
    /// Use this for exclusion checks, never as a verified media inventory. A matching
    /// child must still be opened through the same directory. The callback must not
    /// start another enumeration on this handle.
    pub fn visit_child_names(
        &self,
        mut visit: impl FnMut(OsString) -> io::Result<()>,
    ) -> io::Result<()> {
        #[cfg(windows)]
        let _scan = self
            .0
            .enumeration
            .lock()
            .map_err(|_| io::Error::other("directory enumeration interrupted"))?;
        native::enumerate(&self.0.file, |name| {
            if name == "." || name == ".." {
                return Ok(());
            }
            visit(name)
        })
    }
}

/// Data, identity and timestamps all refer to the same open file. Reads and
/// seeks never reopen the displayed name.
#[derive(Debug)]
pub struct VerifiedFile {
    file: File,
    identity: FileIdentity,
    parent: Directory,
    name: OsString,
}

/// The OS lock ends on drop. The empty file remains for the next acquisition.
pub struct FileLock {
    held: VerifiedFile,
}

impl FileLock {
    /// Identity of the still-locked file. A stored identity alone cannot acquire a lock.
    pub fn identity(&self) -> FileIdentity {
        self.held.identity()
    }

    /// Check that the original empty file still owns the agreed name.
    pub fn is_current(&self) -> io::Result<bool> {
        Ok(self.held.metadata()?.len() == 0 && self.held.is_current_single_link()?)
    }
}

impl VerifiedFile {
    /// Exclude cooperating Linux readers until this handle closes. The lock
    /// stays with the original inode if a replacement takes its name.
    #[cfg(target_os = "linux")]
    pub fn try_lock_exclusive(&self) -> io::Result<()> {
        self.file.try_lock()?;
        if !self.is_current_single_link()? {
            return Err(denied("expected the current single-link file"));
        }
        Ok(())
    }

    /// Compare a previously recorded generation with this held media file.
    pub fn recorded_generation(&self) -> io::Result<Option<[u8; 32]>> {
        recorded_generation(&self.file)
    }

    /// Borrow the already selected file for streaming comparison.
    pub fn reader(&self) -> impl Read + Seek + '_ {
        &self.file
    }

    /// Append and flush one record through the verified file handle. The caller
    /// exclusively owns the private directory, file contents and writer lock.
    /// No pathname is reopened. A changed name, an extra link or an alias is
    /// refused. An I/O error can leave a partial record for the caller to handle.
    pub fn append_private_record(&self, bytes: &[u8]) -> io::Result<()> {
        self.parent.check_private_file_if_present(&self.name)?;
        if !self.is_current_single_link()? {
            return Err(denied("the private record file changed before append"));
        }
        let mut output = native::write_pinned(&self.file)?;
        if FileIdentity::from_file(&output)? != self.identity() || !self.is_current_single_link()? {
            return Err(denied(
                "the opened private record file changed before append",
            ));
        }
        output.seek(SeekFrom::End(0))?;
        output.write_all(bytes)?;
        output.sync_data()?;
        if !self.is_current_single_link()? {
            return Err(denied("the private record file changed during append"));
        }
        Ok(())
    }

    /// Observe a generation-bearing identity without opening the name again.
    pub fn rename_token(&self) -> io::Result<Option<RenameToken>> {
        native::rename_token(&self.file)
    }

    /// Recheck a queued observation against the actual opened upload object.
    pub fn change_stamp(&self) -> io::Result<[u8; 16]> {
        native::change_stamp(&self.file)
    }

    /// Publish a single-link file at a distinct generated name in its original
    /// private parent. The caller controls the source name, directory and file
    /// contents until verification and flushes file data before publication.
    /// Flush the parent using the platform's directory barrier for durability.
    pub fn rename_private_noreplace(&self, destination: &OsStr) -> Result<(), PublishError> {
        use PublishError::{AfterRename, BeforeRename, RenameOutcomeUnknown};
        generated_filename(&self.name).map_err(BeforeRename)?;
        generated_filename(destination).map_err(BeforeRename)?;
        if self
            .name
            .as_encoded_bytes()
            .eq_ignore_ascii_case(destination.as_encoded_bytes())
        {
            return Err(BeforeRename(denied("expected distinct private filenames")));
        }
        if !self.is_current_single_link().map_err(BeforeRename)? {
            return Err(BeforeRename(denied(
                "private source file changed before rename",
            )));
        }
        if self
            .parent
            .entry_present(destination)
            .map_err(BeforeRename)?
        {
            return Err(BeforeRename(io::ErrorKind::AlreadyExists.into()));
        }
        if let Err(error) = native::rename_private_file(self, destination) {
            // An ambiguous network result can report a collision after moving the
            // file. Call it a refusal only if the original is still at its name.
            if let RenameOutcomeUnknown(cause) = &error
                && cause.kind() == io::ErrorKind::AlreadyExists
                && self.is_current_single_link().unwrap_or(false)
                && self.parent.entry_present(destination).unwrap_or(false)
            {
                return Err(BeforeRename(io::ErrorKind::AlreadyExists.into()));
            }
            return Err(error);
        }
        let held = native::info(&self.file).map_err(AfterRename)?;
        let target = native::entry_info(&self.parent.0.file, destination).map_err(AfterRename)?;
        if held.links != 1
            || target.links != 1
            || !held.agrees_with_entry(self.identity, &target)
            || self.parent.entry_present(&self.name).map_err(AfterRename)?
        {
            return Err(AfterRename(denied(
                "private file names changed after publication",
            )));
        }
        Ok(())
    }

    /// Retain the selected read handle while releasing its directory chain.
    pub fn into_readable_observation(self) -> FileObservation {
        FileObservation {
            file: self.file,
            identity: self.identity,
        }
    }

    fn require_current_pair_member(&self) -> io::Result<()> {
        if !self.current_info()?.is_some_and(|info| info.links == 2) {
            return Err(denied("hard-link pair changed during inspection"));
        }
        Ok(())
    }

    pub fn metadata(&self) -> io::Result<Metadata> {
        self.file.metadata()
    }

    /// Identity observed at acquisition. Use `is_current_entry` to revalidate it.
    pub fn identity(&self) -> FileIdentity {
        self.identity
    }

    /// Missing or replaced entries cease to match. A lookup error such as a
    /// reparse point, denial or unsupported identity stays an error.
    pub fn is_current_entry(&self) -> io::Result<bool> {
        Ok(self.current_info()?.is_some())
    }

    /// Recheck the original directory entry and the held object's current
    /// hard-link count. Another writer can create an alias after this check.
    pub fn is_current_single_link(&self) -> io::Result<bool> {
        Ok(self.current_info()?.is_some_and(|held| held.links == 1))
    }

    fn current_info(&self) -> io::Result<Option<ObjectInfo>> {
        match native::entry_info(&self.parent.0.file, &self.name) {
            Ok(entry) => {
                // Some filesystems can change the index of a live file after a rename.
                let held = native::info(&self.file)?;
                Ok(held
                    .agrees_with_entry(self.identity, &entry)
                    .then_some(held))
            }
            Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(None),
            Err(e) => Err(e),
        }
    }
}

impl Read for VerifiedFile {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        self.file.read(bytes)
    }
}

impl Seek for VerifiedFile {
    fn seek(&mut self, pos: SeekFrom) -> io::Result<u64> {
        self.file.seek(pos)
    }
}

#[derive(Debug)]
pub struct TimeRepairFile(VerifiedFile);

impl TimeRepairFile {
    /// Read/hash the selected file before committing a repair intent.
    pub fn media(&mut self) -> &mut VerifiedFile {
        &mut self.0
    }

    /// Apply times to the retained object after the caller verifies the digest
    /// and journals its intent. Linux supports updating mtime. Windows also
    /// updates creation time. Reject an observed alias or changed entry.
    pub fn set_times(&self, created: SystemTime, modified: SystemTime) -> io::Result<()> {
        if !self.0.is_current_single_link()? {
            return Err(denied(
                "timestamp repair requires the same single-link file",
            ));
        }
        let times = FileTimes::new().set_modified(modified);
        #[cfg(windows)]
        let times = std::os::windows::fs::FileTimesExt::set_created(times, created);
        #[cfg(target_os = "linux")]
        let _ = created;
        self.0.file.set_times(times)
    }
}

#[cfg(test)]
mod identity_tests {
    use super::*;

    #[test]
    fn shared_profile_reservations_exclude_a_writer_until_the_last_reader_exits() {
        let fixture = test_support::Synthetic::new();
        let root = fixture.root();
        let markers = root
            .ensure_private_directory(OsStr::new("reservations"))
            .unwrap();
        let name = OsStr::new("default.lock");
        let first = markers.try_lock_private_file_shared(name).unwrap();
        let second = markers.try_lock_private_file_shared(name).unwrap();
        assert_eq!(first.identity(), second.identity());
        assert!(
            matches!(markers.try_lock_private_file(name), Err(e) if e.kind() == io::ErrorKind::WouldBlock)
        );
        drop(first);
        assert!(
            matches!(markers.try_lock_private_file(name), Err(e) if e.kind() == io::ErrorKind::WouldBlock)
        );
        let identity = second.identity();
        drop(second);
        let writer = markers.try_lock_private_file(name).unwrap();
        assert_eq!(writer.identity(), identity);
        assert!(
            matches!(markers.try_lock_private_file_shared(name), Err(e) if e.kind() == io::ErrorKind::WouldBlock)
        );
        drop(writer);
        assert_eq!(
            markers
                .try_lock_private_file_shared(name)
                .unwrap()
                .identity(),
            identity
        );
    }

    #[test]
    fn identities_require_the_requested_handle_kind() {
        let fixture = test_support::Synthetic::new();
        let root = fixture.root();
        let entry = OsStr::new("regular-file");
        std::fs::write(fixture.0.join(entry), b"original").unwrap();
        let file = File::open(fixture.0.join(entry)).unwrap();
        assert_eq!(
            FileIdentity::from_directory(&root.0.file).unwrap(),
            root.directory_identity().unwrap()
        );
        assert_eq!(
            FileIdentity::from_file(&file).unwrap(),
            root.file_identity(entry).unwrap()
        );
        assert!(FileIdentity::from_file(&root.0.file).is_err());
        assert!(FileIdentity::from_directory(&file).is_err());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn recovery_finds_only_the_pinned_album_in_a_private_transaction() {
        use std::{
            fs,
            os::unix::fs::{DirBuilderExt, PermissionsExt, symlink},
        };
        let fixture = test_support::Synthetic::new();
        let root = fixture.root();
        let visible = fixture.0.join("original");
        fs::create_dir(&visible).unwrap();
        fs::write(visible.join("photo"), b"original").unwrap();
        let identity = root
            .open_directory(OsStr::new("original"))
            .unwrap()
            .directory_identity()
            .unwrap()
            .to_bytes();
        let outer = ".ifw-internal-1234567890abcdef1234567890abcdef";
        let inner = ".ifw-internal-abcdef0123456789abcdef0123456789";
        let transaction = Path::new(outer).join(inner);
        fs::DirBuilder::new()
            .mode(0o700)
            .create(fixture.0.join(outer))
            .unwrap();
        fs::DirBuilder::new()
            .mode(0o700)
            .create(fixture.0.join(&transaction))
            .unwrap();
        let relative = transaction.join("album");
        let staged = fixture.0.join(&relative);
        fs::rename(&visible, &staged).unwrap();
        fs::create_dir(&visible).unwrap();
        fs::write(visible.join("photo"), b"replacement").unwrap();
        assert_eq!(
            root.staged_album_location(&identity, 3).unwrap(),
            Some(relative)
        );
        assert!(root.staged_album_location(&identity, 1).is_err());
        let replacement = root
            .open_directory(OsStr::new("original"))
            .unwrap()
            .directory_identity()
            .unwrap()
            .to_bytes();
        assert_eq!(root.staged_album_location(&replacement, 3).unwrap(), None);
        fs::set_permissions(
            fixture.0.join(&transaction),
            fs::Permissions::from_mode(0o755),
        )
        .unwrap();
        assert_eq!(root.staged_album_location(&identity, 3).unwrap(), None);
        fs::set_permissions(
            fixture.0.join(transaction),
            fs::Permissions::from_mode(0o700),
        )
        .unwrap();
        let saved = fixture.0.join("saved");
        fs::rename(&staged, &saved).unwrap();
        symlink(&saved, &staged).unwrap();
        assert_eq!(root.staged_album_location(&identity, 4).unwrap(), None);
        assert_eq!(fs::read(saved.join("photo")).unwrap(), b"original");
        assert_eq!(fs::read(visible.join("photo")).unwrap(), b"replacement");
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn an_album_move_accepts_only_empty_private_transaction_containers() {
        use std::{
            fs,
            os::unix::fs::{DirBuilderExt, PermissionsExt, symlink},
        };
        let fixture = test_support::Synthetic::new();
        let root = fixture.root();
        fs::write(fixture.0.join("photo.jpg"), b"original").unwrap();
        let cache = fixture
            .0
            .join(".ifw-internal-1234567890abcdef1234567890abcdef");
        fs::DirBuilder::new().mode(0o700).create(&cache).unwrap();
        let held = root.observe_album_move(1, 2).unwrap();
        held.verify(&root).unwrap();
        assert!(root.observe_album_move(1, 1).is_err());
        fs::set_permissions(&cache, fs::Permissions::from_mode(0o755)).unwrap();
        assert!(held.verify(&root).is_err());
        fs::set_permissions(&cache, fs::Permissions::from_mode(0o700)).unwrap();
        fs::write(cache.join("keep"), b"unrelated").unwrap();
        assert!(held.verify(&root).is_err());
        fs::rename(&cache, fixture.0.join(".ifw-internal-other")).unwrap();
        symlink(fixture.0.join(".ifw-internal-other"), &cache).unwrap();
        assert!(held.verify(&root).is_err());
        fs::remove_file(&cache).unwrap();
        fs::remove_dir_all(fixture.0.join(".ifw-internal-other")).unwrap();
        fs::DirBuilder::new().mode(0o700).create(&cache).unwrap();
        assert!(held.verify(&root).is_err());
    }

    #[test]
    fn child_name_filter_keeps_the_open_parent_and_propagates_interruptions() {
        let fixture = test_support::Synthetic::new();
        let root = fixture.root();
        let original = fixture.0.join("original");
        std::fs::create_dir(&original).unwrap();
        let held = root.open_directory(OsStr::new("original")).unwrap();
        std::fs::write(original.join("kept"), b"synthetic").unwrap();
        #[cfg(target_os = "linux")]
        {
            std::fs::rename(&original, fixture.0.join("moved")).unwrap();
            std::fs::create_dir(&original).unwrap();
            std::fs::write(original.join("replacement"), b"unrelated").unwrap();
        }
        assert!(
            held.visit_child_names(|_| Err(io::Error::other("stop")))
                .is_err()
        );
        let mut names = Vec::new();
        held.visit_child_names(|name| {
            names.push(name);
            Ok(())
        })
        .unwrap();
        assert_eq!(names, [OsString::from("kept")]);
    }

    #[test]
    fn a_shared_walk_budget_counts_hidden_names_and_compares_linked_files() {
        let fixture = test_support::Synthetic::new();
        let root = fixture.root();
        let a = fixture.0.join("first.jpg");
        std::fs::write(&a, b"synthetic album control").unwrap();
        std::fs::hard_link(&a, fixture.0.join("other.jpg")).unwrap();
        std::fs::create_dir(fixture.0.join(".ifw-internal-recovery")).unwrap();
        let mut remaining = 3;
        assert_eq!(root.entries_with_budget(&mut remaining).unwrap().len(), 2);
        assert_eq!(remaining, 0);
        assert!(root.entries_with_budget(&mut remaining).is_err());
        assert_eq!(
            root.file_identity(OsStr::new("first.jpg")).unwrap(),
            root.file_identity(OsStr::new("other.jpg")).unwrap()
        );
        assert!(root.single_link_identity(OsStr::new("first.jpg")).is_err());
    }

    #[test]
    fn private_file_publication_preserves_collisions_and_follows_the_verified_file() {
        use std::io::Write;
        let fixture = test_support::Synthetic::new();
        let parent = fixture
            .root()
            .create_private_directory_new(OsStr::new("output"))
            .unwrap();
        let staged = OsStr::new("sync-state.partial");
        let final_name = OsStr::new("sync-state.db");
        let mut writing = parent.create_private_file_noreplace(staged).unwrap();
        writing.write_all(b"sealed database").unwrap();
        writing.sync_all().unwrap();
        #[cfg(target_os = "linux")]
        assert_eq!(
            std::os::unix::fs::MetadataExt::mode(&writing.metadata().unwrap()) & 0o777,
            0o600
        );
        let identity = FileIdentity::from_file(&writing).unwrap();
        let held = parent.open_single_link_file(staged).unwrap();
        assert_eq!(held.identity(), identity);
        assert_eq!(
            parent
                .create_private_file_noreplace(staged)
                .unwrap_err()
                .kind(),
            io::ErrorKind::AlreadyExists
        );
        let occupied = OsStr::new("occupied.db");
        parent
            .create_private_file_noreplace(occupied)
            .unwrap()
            .write_all(b"keep")
            .unwrap();
        assert!(
            matches!(held.rename_private_noreplace(occupied), Err(PublishError::BeforeRename(e)) if e.kind() == io::ErrorKind::AlreadyExists)
        );
        assert_eq!(
            io::read_to_string(parent.open_single_link_file(occupied).unwrap()).unwrap(),
            "keep"
        );
        assert!(held.is_current_single_link().unwrap());
        assert!(matches!(
            held.rename_private_noreplace(OsStr::new("../escape")),
            Err(PublishError::BeforeRename(_))
        ));
        held.rename_private_noreplace(final_name).unwrap();
        assert!(!parent.entry_present(staged).unwrap());
        let published = parent.open_single_link_file(final_name).unwrap();
        assert_eq!(published.identity(), identity);
        assert_eq!(io::read_to_string(published).unwrap(), "sealed database");
    }

    #[test]
    fn a_replaced_private_stage_cannot_be_published_by_its_previous_reader() {
        let fixture = test_support::Synthetic::new();
        let parent = fixture.root();
        let source = OsStr::new("original.partial");
        parent.create_private_file_noreplace(source).unwrap();
        let old = parent.open_single_link_file(source).unwrap();
        std::fs::rename(fixture.0.join(source), fixture.0.join("preserved")).unwrap();
        parent.create_private_file_noreplace(source).unwrap();
        assert!(matches!(
            old.rename_private_noreplace(OsStr::new("final.db")),
            Err(PublishError::BeforeRename(_))
        ));
        assert!(!parent.entry_present(OsStr::new("final.db")).unwrap());
        assert_ne!(parent.single_link_identity(source).unwrap(), old.identity());
        assert_eq!(
            parent
                .single_link_identity(OsStr::new("preserved"))
                .unwrap(),
            old.identity()
        );
    }

    #[test]
    fn private_directory_creation_is_exclusive_and_pins_the_selected_child() {
        let profile = test_support::Synthetic::new();
        let root = profile.root();
        let name = OsStr::new("restore");
        let held = root.create_private_directory_new(name).unwrap();
        assert!(
            held.same_directory(&root.open_directory(name).unwrap())
                .unwrap()
        );
        std::fs::write(profile.0.join("restore/witness"), b"preserve").unwrap();
        assert!(root.create_private_directory_new(name).is_err());
        assert_eq!(
            std::fs::read(profile.0.join("restore/witness")).unwrap(),
            b"preserve"
        );
        std::fs::write(profile.0.join("ordinary-file"), b"keep").unwrap();
        assert!(
            root.create_private_directory_new(OsStr::new("ordinary-file"))
                .is_err()
        );
        assert_eq!(
            std::fs::read(profile.0.join("ordinary-file")).unwrap(),
            b"keep"
        );
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn private_directory_rejects_a_symlink_and_is_owner_only_on_creation() {
        use std::os::unix::fs::{MetadataExt, PermissionsExt, symlink};
        let profile = test_support::Synthetic::new();
        let root = profile.root();
        let held = root
            .create_private_directory_new(OsStr::new("new"))
            .unwrap();
        let meta = held.0.file.metadata().unwrap();
        assert_eq!(meta.permissions().mode() & 0o777, 0o700);
        assert_eq!(meta.uid(), std::fs::metadata(&profile.0).unwrap().uid());
        let alias = profile.0.join("alias");
        symlink(profile.0.join("new"), &alias).unwrap();
        assert!(
            root.create_private_directory_new(OsStr::new("alias"))
                .is_err()
        );
        assert_eq!(std::fs::read_link(alias).unwrap(), profile.0.join("new"));
        assert!(held.entries(0).unwrap().is_empty());
    }

    #[test]
    fn current_entry_requires_agreement_with_the_live_handle_and_the_acquisition() {
        let acquired = FileIdentity {
            volume: 41,
            file: 5,
        };
        let changed = FileIdentity {
            volume: 41,
            file: 9,
        };
        let info = |identity| ObjectInfo {
            kind: EntryKind::File,
            identity,
            links: 1,
        };
        assert!(info(acquired).agrees_with_entry(acquired, &info(acquired)));
        assert!(!info(changed).agrees_with_entry(acquired, &info(acquired)));
        assert!(!info(acquired).agrees_with_entry(acquired, &info(changed)));
        assert!(!info(changed).agrees_with_entry(acquired, &info(changed)));
    }
}
