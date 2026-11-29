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
        }
    }
}

impl std::error::Error for ConfigFileError {}

impl From<io::Error> for ConfigFileError {
    fn from(error: io::Error) -> Self {
        Self::Io(error.kind())
    }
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
    directory: Directory,
    lock: FileLock,
}

impl PrivateProfileWriter {
    /// Open or create the persistent empty writer.lock relative to the private
    /// directory. Contention is reported as an I/O error of kind WouldBlock.
    pub fn acquire(path: &Path) -> Result<Self, ConfigFileError> {
        let directory = private_root(path).map_err(ConfigFileError::PrivateProfile)?;
        let lock = directory.try_lock_file(OsStr::new("writer.lock"))?;
        Ok(Self { directory, lock })
    }

    pub fn directory(&self) -> &Directory {
        &self.directory
    }

    /// Recheck the SQLite pathname's parent against the held profile before
    /// handing it to the initializer. The host keeps the path stable thereafter.
    pub fn check_directory(&self, path: &Path) -> Result<(), ConfigFileError> {
        let current = private_root(path).map_err(ConfigFileError::PrivateProfile)?;
        if !self.directory.same_directory(&current)? {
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
    /// Open the ordinary, single-link config.yaml relative to an admitted private
    /// directory. The document retains its encoding and any decoding errors. Only
    /// the product decoder decides whether it can be turned into an editable draft.
    pub fn open(
        profile: &Directory,
        text_profile: LegacyTextProfile,
    ) -> Result<(Self, DecodedConfig), ConfigFileError> {
        let mut file = profile.open_single_link_file(OsStr::new("config.yaml"))?;
        let mut bytes = Vec::new();
        read_current(&mut file, |part| bytes.extend_from_slice(part))?;
        let document =
            decode_with_profile(&bytes, text_profile).map_err(ConfigFileError::Decode)?;
        let original_sha256 = document.original_sha256();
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
