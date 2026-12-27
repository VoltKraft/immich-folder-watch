//! Read the active YAML through a held profile directory and recheck it before a save.

use crate::config_yaml::{
    DecodedConfig, Failure, LegacyTextProfile, MAX_FILE_BYTES, PreparedConfigSave,
    decode_with_profile,
};
use crate::recovery::{RecoveryError, private_root};
use safe_fs::{Directory, FileLock, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    fmt,
    io::{self, Read, Seek},
    path::{Path, PathBuf},
};

/// Errors omit paths, YAML and configuration values.
#[derive(Debug, PartialEq, Eq)]
pub enum ConfigFileError {
    Io(io::ErrorKind),
    Decode(Failure),
    TooLarge,
    EntryChanged,
    ContentsChanged,
    DifferentOriginal,
    DifferentProfile,
    PrivateProfile(RecoveryError),
    DirectoryChanged,
    WriterLockChanged,
    SettingsTransactionReservationPresent,
}

impl fmt::Display for ConfigFileError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Io(kind) => write!(f, "configuration read failed ({kind})"),
            Self::Decode(error) => error.fmt(f),
            Self::TooLarge => f.write_str("configuration exceeds the file size limit"),
            Self::EntryChanged => {
                f.write_str("the original single-link configuration entry has changed")
            }
            Self::ContentsChanged => f.write_str("the configuration contents have changed"),
            Self::DifferentOriginal => {
                f.write_str("the draft was prepared from different configuration bytes")
            }
            Self::DifferentProfile => {
                f.write_str("the editor and storage worker hold different profile objects")
            }
            Self::PrivateProfile(error) => error.fmt(f),
            Self::DirectoryChanged => f.write_str("the selected profile directory has changed"),
            Self::WriterLockChanged => f.write_str("the profile writer lock has changed"),
            Self::SettingsTransactionReservationPresent => {
                f.write_str("the profile contains a reserved settings transaction entry")
            }
        }
    }
}

impl std::error::Error for ConfigFileError {}

impl From<io::Error> for ConfigFileError {
    fn from(error: io::Error) -> Self {
        Self::Io(error.kind())
    }
}

/// Per-profile name reserved for settings transaction recovery.
pub const SETTINGS_TRANSACTION_RESERVATION: &str = "settings-transactions";

/// Check the reserved settings transaction name under this held profile directory.
/// Any occupant requires inspection before normal startup. Absence describes
/// this lookup only. The host retains responsibility for writer exclusion.
pub fn require_settings_transaction_absent(profile: &Directory) -> Result<(), ConfigFileError> {
    if profile.entry_present(OsStr::new(SETTINGS_TRANSACTION_RESERVATION))? {
        return Err(ConfigFileError::SettingsTransactionReservationPresent);
    }
    Ok(())
}

/// A selected profile directory and the absolute spelling used for relative settings.
pub struct ConfigDirectory {
    directory: Directory,
    logical_path: PathBuf,
}

impl ConfigDirectory {
    /// Pin the directory once. The host checks this handle before passing the
    /// selection to the editor. The logical path grants no filesystem access.
    pub fn open(path: &Path) -> Result<Self, ConfigFileError> {
        Ok(Self {
            directory: Directory::open_root(path)?,
            logical_path: path.to_owned(),
        })
    }

    pub fn directory(&self) -> &Directory {
        &self.directory
    }

    pub fn logical_path(&self) -> &Path {
        &self.logical_path
    }
}

/// Cooperating Rust writers hold this lease through the final SQLite close.
/// The host owns the private profile and its stable ancestors, protects the
/// lock entry and has separately stopped and excluded legacy writers.
pub struct PrivateProfileWriter {
    profile: ConfigDirectory,
    lock: FileLock,
    #[cfg(target_os = "linux")]
    pub(crate) selected_wal: std::sync::Mutex<Option<crate::initialization::WalSelection>>,
    pub(crate) interrupted_journal: Option<crate::initialization::unfinished_journal::Interrupted>,
}

impl PrivateProfileWriter {
    /// Check the transaction reservation before opening the persistent empty
    /// writer.lock and again under the acquired lock. Contention is reported
    /// as an I/O error of kind WouldBlock.
    pub fn acquire(path: &Path) -> Result<Self, ConfigFileError> {
        let directory = private_root(path).map_err(ConfigFileError::PrivateProfile)?;
        Self::claim(directory, path, Directory::try_lock_file)
    }

    /// Reacquire the persistent lock left by the original storage session
    /// through the editor's held directory. Both the lock and that directory
    /// must already exist.
    pub fn acquire_selected(selected: &ConfigDirectory) -> Result<Self, ConfigFileError> {
        let current =
            private_root(selected.logical_path()).map_err(ConfigFileError::PrivateProfile)?;
        if !selected.directory().same_directory(&current)? {
            return Err(ConfigFileError::DirectoryChanged);
        }
        let writer = Self::claim(
            selected.directory().clone(),
            selected.logical_path(),
            Directory::try_lock_existing_file,
        )?;
        writer.check_current()?;
        Ok(writer)
    }

    pub(crate) fn claim_publication(path: &Path) -> Result<Self, ConfigFileError> {
        let directory = private_root(path).map_err(ConfigFileError::PrivateProfile)?;
        let lock = directory.try_lock_existing_file(OsStr::new("writer.lock"))?;
        let writer = Self {
            profile: ConfigDirectory {
                directory,
                logical_path: path.to_owned(),
            },
            lock,
            #[cfg(target_os = "linux")]
            selected_wal: std::sync::Mutex::new(None),
            interrupted_journal: None,
        };
        writer.check_directory(path)?;
        Ok(writer)
    }

    pub(crate) fn lock_identity(&self) -> [u8; 24] {
        self.lock.identity().to_bytes()
    }

    fn claim(
        directory: Directory,
        path: &Path,
        open: fn(&Directory, &OsStr) -> io::Result<FileLock>,
    ) -> Result<Self, ConfigFileError> {
        require_settings_transaction_absent(&directory)?;
        let lock = open(&directory, OsStr::new("writer.lock"))?;
        require_settings_transaction_absent(&directory)?;
        Ok(Self {
            profile: ConfigDirectory {
                directory,
                logical_path: path.to_owned(),
            },
            lock,
            #[cfg(target_os = "linux")]
            selected_wal: std::sync::Mutex::new(None),
            interrupted_journal: None,
        })
    }

    pub fn directory(&self) -> &Directory {
        self.profile.directory()
    }

    pub(crate) fn profile(&self) -> &ConfigDirectory {
        &self.profile
    }

    #[cfg(windows)]
    pub(crate) fn sync_ntfs_names(&self) -> io::Result<()> {
        self.directory()
            .sync_local_ntfs_at(self.profile.logical_path())
    }

    /// Check the original path and lock before inspecting the reservation.
    pub fn check_current(&self) -> Result<(), ConfigFileError> {
        self.check_directory(self.profile.logical_path())?;
        require_settings_transaction_absent(self.directory())
    }

    /// Recheck the SQLite pathname's parent against the held profile before
    /// handing it to the initializer. The host keeps the path stable thereafter.
    pub fn check_directory(&self, path: &Path) -> Result<(), ConfigFileError> {
        let current = private_root(path).map_err(ConfigFileError::PrivateProfile)?;
        if !self.directory().same_directory(&current)? {
            return Err(ConfigFileError::DirectoryChanged);
        }
        if !self.lock.is_current()? {
            return Err(ConfigFileError::WriterLockChanged);
        }
        Ok(())
    }
}

/// The original config.yaml and its profile directory stay open for the lifetime of this guard.
pub struct ActiveConfigFile {
    file: VerifiedFile,
    original_sha256: [u8; 32],
}

impl ActiveConfigFile {
    pub(super) fn original_sha256(&self) -> [u8; 32] {
        self.original_sha256
    }

    /// Open the ordinary, single-link config.yaml relative to an admitted private
    /// directory. The document retains its encoding and any decoding errors. Only
    /// the product decoder decides whether it can be turned into an editable draft.
    pub fn open(
        profile: &Directory,
        text_profile: LegacyTextProfile,
    ) -> Result<(Self, DecodedConfig), ConfigFileError> {
        let (file, document) = Self::inspect(profile, text_profile)?;
        Ok((file, document.map_err(ConfigFileError::Decode)?))
    }

    /// Hold and hash an ordinary bounded configuration even when its YAML is
    /// unreadable. Recovery can recheck those original bytes without replacing them.
    pub fn inspect(
        profile: &Directory,
        text_profile: LegacyTextProfile,
    ) -> Result<(Self, Result<DecodedConfig, Failure>), ConfigFileError> {
        let mut file = profile.open_single_link_file(OsStr::new("config.yaml"))?;
        let mut bytes = Vec::new();
        read_current(&mut file, |part| bytes.extend_from_slice(part))?;
        let document = decode_with_profile(&bytes, text_profile);
        let original_sha256 = match &document {
            Ok(document) => document.original_sha256(),
            Err(_) => Sha256::digest(&bytes).into(),
        };
        Ok((
            Self {
                file,
                original_sha256,
            },
            document,
        ))
    }

    pub(super) fn matches_original(&self, other: &VerifiedFile, sha256: [u8; 32]) -> bool {
        self.file.identity() == other.identity() && self.original_sha256 == sha256
    }

    /// Recheck the original entry and its exact bytes for a prepared save. Call
    /// under the application's exclusive writer ownership and keep that ownership
    /// through publication. A successful readback alone cannot exclude a later edit.
    pub fn verify_source(&mut self, save: &PreparedConfigSave) -> Result<(), ConfigFileError> {
        if save.original_sha256() != self.original_sha256 {
            return Err(ConfigFileError::DifferentOriginal);
        }
        self.recheck_original()
    }

    /// Re-read the original single-link entry and compare its exact bytes at this point in time.
    pub fn recheck_original(&mut self) -> Result<(), ConfigFileError> {
        let mut hash = Sha256::new();
        read_current(&mut self.file, |part| hash.update(part))?;
        if <[u8; 32]>::from(hash.finalize()) != self.original_sha256 {
            return Err(ConfigFileError::ContentsChanged);
        }
        Ok(())
    }
}

fn current_entry(file: &VerifiedFile) -> Result<(), ConfigFileError> {
    if file.is_current_single_link()? {
        Ok(())
    } else {
        Err(ConfigFileError::EntryChanged)
    }
}

fn read_current(
    file: &mut VerifiedFile,
    mut consume: impl FnMut(&[u8]),
) -> Result<(), ConfigFileError> {
    current_entry(file)?;
    let size = file.metadata()?.len();
    if size > MAX_FILE_BYTES as u64 {
        return Err(ConfigFileError::TooLarge);
    }
    file.rewind()?;
    let mut remaining = size;
    let mut buffer = [0; 16 * 1024];
    while remaining > 0 {
        let count = remaining.min(buffer.len() as u64) as usize;
        if let Err(error) = file.read_exact(&mut buffer[..count]) {
            return Err(if error.kind() == io::ErrorKind::UnexpectedEof {
                ConfigFileError::ContentsChanged
            } else {
                error.into()
            });
        }
        consume(&buffer[..count]);
        remaining -= count as u64;
    }
    if file.metadata()?.len() != size {
        return Err(ConfigFileError::ContentsChanged);
    }
    current_entry(file)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        path::PathBuf,
        sync::atomic::{AtomicU64, Ordering},
    };

    const ORIGINAL: &[u8] = b"# A\nretry: {maxAttempts: 5}\n";
    const SAME_LENGTH_EDIT: &[u8] = b"# B\nretry: {maxAttempts: 5}\n";
    const TEXT: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;

    struct Profile(PathBuf);

    impl Profile {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            loop {
                let path = std::env::temp_dir().join(format!(
                    "ifw-config-file-{}-{}",
                    std::process::id(),
                    NEXT.fetch_add(1, Ordering::Relaxed)
                ));
                let builder = fs::DirBuilder::new();
                #[cfg(unix)]
                let mut builder = builder;
                #[cfg(unix)]
                std::os::unix::fs::DirBuilderExt::mode(&mut builder, 0o700);
                match builder.create(&path) {
                    Ok(()) => return Self(path),
                    Err(error) if error.kind() == io::ErrorKind::AlreadyExists => continue,
                    Err(error) => panic!("create temporary profile: {error}"),
                }
            }
        }

        fn file(&self) -> PathBuf {
            self.0.join("config.yaml")
        }

        fn open(&self) -> Result<(ActiveConfigFile, DecodedConfig), ConfigFileError> {
            ActiveConfigFile::open(&Directory::open_root(&self.0)?, TEXT)
        }

        fn prepared(&self) -> (ActiveConfigFile, PreparedConfigSave) {
            fs::write(self.file(), ORIGINAL).unwrap();
            let (active, doc) = self.open().unwrap();
            let mut edit = doc.into_editable().unwrap();
            edit.set_retry_max_attempts(9);
            (active, edit.prepare_save().unwrap())
        }
    }

    impl Drop for Profile {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn the_settings_reservation_rejects_files_and_even_empty_directories() {
        let profile = Profile::new();
        let directory = Directory::open_root(&profile.0).unwrap();
        let reservation = profile.0.join("settings-transactions");
        assert_eq!(require_settings_transaction_absent(&directory), Ok(()));
        assert!(!reservation.exists());
        fs::write(&reservation, b"unrecognized reservation").unwrap();
        assert_eq!(
            require_settings_transaction_absent(&directory),
            Err(ConfigFileError::SettingsTransactionReservationPresent)
        );
        assert_eq!(fs::read(&reservation).unwrap(), b"unrecognized reservation");
        fs::remove_file(&reservation).unwrap();
        fs::create_dir(&reservation).unwrap();
        assert!(matches!(
            PrivateProfileWriter::acquire(&profile.0),
            Err(ConfigFileError::SettingsTransactionReservationPresent)
        ));
        assert!(!profile.0.join("writer.lock").exists());
        assert_eq!(fs::read_dir(&reservation).unwrap().count(), 0);
    }

    #[test]
    fn recovering_an_editor_requires_the_existing_writer_lock() {
        let profile = Profile::new();
        let selected = ConfigDirectory::open(&profile.0).unwrap();
        assert!(matches!(
            PrivateProfileWriter::acquire_selected(&selected),
            Err(ConfigFileError::Io(io::ErrorKind::NotFound))
        ));
        assert!(!profile.0.join("writer.lock").exists());
        drop(PrivateProfileWriter::acquire(&profile.0).unwrap());
        PrivateProfileWriter::acquire_selected(&selected).unwrap();
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_rebound_editor_directory_gets_no_recovery_lock() {
        use std::os::unix::fs::DirBuilderExt;

        let profile = Profile::new();
        let selected_path = profile.0.join("editor");
        fs::DirBuilder::new()
            .mode(0o700)
            .create(&selected_path)
            .unwrap();
        let selected = ConfigDirectory::open(&selected_path).unwrap();
        let original = profile.0.join("original");
        fs::rename(&selected_path, &original).unwrap();
        fs::DirBuilder::new()
            .mode(0o700)
            .create(&selected_path)
            .unwrap();
        assert!(matches!(
            PrivateProfileWriter::acquire_selected(&selected),
            Err(ConfigFileError::DirectoryChanged)
        ));
        assert!(!selected_path.join("writer.lock").exists());
        assert!(!original.join("writer.lock").exists());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn the_settings_reservation_checks_only_the_held_directory_and_leaf() {
        use std::os::unix::fs::symlink;
        let root = Profile::new();
        let selected = root.0.join("selected");
        let moved = root.0.join("moved");
        fs::create_dir(&selected).unwrap();
        let held = Directory::open_root(&selected).unwrap();
        fs::rename(&selected, &moved).unwrap();
        fs::create_dir(&selected).unwrap();
        let replacement = Directory::open_root(&selected).unwrap();
        let target = root.0.join("missing");
        symlink(&target, moved.join("settings-transactions")).unwrap();
        symlink(&target, selected.join("unrelated")).unwrap();
        assert_eq!(
            require_settings_transaction_absent(&held),
            Err(ConfigFileError::SettingsTransactionReservationPresent)
        );
        assert_eq!(require_settings_transaction_absent(&replacement), Ok(()));
        assert_eq!(
            fs::read_link(moved.join("settings-transactions")).unwrap(),
            target
        );
        assert!(!target.exists());
    }

    #[test]
    fn only_one_writer_can_claim_the_persistent_empty_marker() {
        let profile = Profile::new();
        let other = Profile::new();
        let acquire = || PrivateProfileWriter::acquire(&profile.0);
        let first = acquire().unwrap();
        first.check_directory(&profile.0).unwrap();
        assert_eq!(
            first.check_directory(&other.0),
            Err(ConfigFileError::DirectoryChanged)
        );
        assert!(matches!(
            acquire(),
            Err(ConfigFileError::Io(io::ErrorKind::WouldBlock))
        ));
        drop(first);
        let marker = profile.0.join("writer.lock");
        assert_eq!(fs::metadata(&marker).unwrap().len(), 0);
        drop(acquire().unwrap());
        fs::write(&marker, b"existing data").unwrap();
        assert!(acquire().is_err());
        assert_eq!(fs::read(&marker).unwrap(), b"existing data");
        fs::remove_file(&marker).unwrap();
        fs::write(profile.file(), []).unwrap();
        fs::hard_link(profile.file(), &marker).unwrap();
        assert!(acquire().is_err());
        assert!(fs::read(profile.file()).unwrap().is_empty());
    }

    #[cfg(unix)]
    #[test]
    fn detects_a_replaced_empty_marker_before_handoff() {
        let profile = Profile::new();
        let lease = PrivateProfileWriter::acquire(&profile.0).unwrap();
        let marker = profile.0.join("writer.lock");
        fs::rename(&marker, profile.0.join("moved.lock")).unwrap();
        fs::write(&marker, []).unwrap();
        assert_eq!(
            lease.check_directory(&profile.0),
            Err(ConfigFileError::WriterLockChanged)
        );
    }

    #[test]
    fn matches_the_held_original_across_readbacks_and_refuses_an_in_place_edit() {
        let profile = Profile::new();
        let (mut active, save) = profile.prepared();
        assert_eq!(active.verify_source(&save), Ok(()));
        assert_eq!(active.verify_source(&save), Ok(()));
        let other = decode_with_profile(SAME_LENGTH_EDIT, TEXT)
            .unwrap()
            .into_editable()
            .unwrap();
        assert_eq!(
            active.verify_source(&other.prepare_save().unwrap()),
            Err(ConfigFileError::DifferentOriginal)
        );
        assert_eq!(fs::read(profile.file()).unwrap(), ORIGINAL);
        fs::write(profile.file(), SAME_LENGTH_EDIT).unwrap();
        assert_eq!(
            active.verify_source(&save),
            Err(ConfigFileError::ContentsChanged)
        );
    }

    #[test]
    fn refuses_a_missing_entry_and_a_new_file_with_the_exact_original_bytes() {
        let profile = Profile::new();
        let (mut active, save) = profile.prepared();
        fs::rename(profile.file(), profile.0.join("previous.yaml")).unwrap();
        assert_eq!(
            active.verify_source(&save),
            Err(ConfigFileError::EntryChanged)
        );
        fs::write(profile.file(), ORIGINAL).unwrap();
        assert_eq!(
            active.verify_source(&save),
            Err(ConfigFileError::EntryChanged)
        );
        assert_eq!(fs::read(profile.file()).unwrap(), ORIGINAL);
    }

    #[test]
    fn refuses_new_hard_links_and_oversized_originals_at_open_and_readback() {
        let profile = Profile::new();
        let (mut active, save) = profile.prepared();
        let alias = profile.0.join("linked.yaml");
        fs::hard_link(profile.file(), &alias).unwrap();
        assert_eq!(
            active.verify_source(&save),
            Err(ConfigFileError::EntryChanged)
        );
        assert!(profile.open().is_err());
        fs::remove_file(alias).unwrap();
        fs::OpenOptions::new()
            .write(true)
            .open(profile.file())
            .unwrap()
            .set_len(MAX_FILE_BYTES as u64 + 1)
            .unwrap();
        assert_eq!(active.verify_source(&save), Err(ConfigFileError::TooLarge));
        assert!(matches!(profile.open(), Err(ConfigFileError::TooLarge)));
    }

    #[test]
    fn retains_the_shipping_read_only_result_of_lossy_decoding() {
        let profile = Profile::new();
        let original = b"# \xff\nretry: {maxAttempts: 0}";
        fs::write(profile.file(), original).unwrap();
        let (_active, doc) = profile.open().unwrap();
        assert!(doc.had_decoding_errors());
        assert_eq!(doc.settings().scheduling_errors().count(), 1);
        assert!(doc.into_editable().is_err());
        assert_eq!(fs::read(profile.file()).unwrap(), original);
    }
}
