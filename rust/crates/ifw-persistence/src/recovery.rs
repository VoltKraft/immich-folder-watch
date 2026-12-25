//! Seal the original shipping config and standalone SQLite backup as one recovery generation.
use crate::{
    backup::{BackupError, PinnedBackup, generation_name, ordinary_path},
    config_file::{
        ActiveConfigFile, ConfigDirectory, ConfigFileError, require_settings_transaction_absent,
    },
    pre_migration::{ExistingLayout, inspect_existing},
    validate_input,
    worker::StorageShutdown,
};
use safe_fs::{Directory, EntryKind, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    fmt,
    fs::{self, File, OpenOptions},
    io::{self, Read, Seek, Write},
    path::{Component, Path, PathBuf},
};

#[cfg(target_os = "linux")]
mod settings_publish;
#[cfg(target_os = "linux")]
pub use settings_publish::{resume_settings_publication, withdraw_settings_publication};

#[cfg(windows)]
mod settings_original;
#[cfg(windows)]
pub use settings_original::inspect_settings_original;
#[cfg(windows)]
mod settings_publish_windows;
#[cfg(windows)]
pub use settings_publish_windows::{
    ReconciledLegacySettings, reconcile_legacy_settings_replacement, resume_settings_publication,
    withdraw_settings_publication,
};

mod album_mapping;
pub use album_mapping::AlbumCheckpointHistory;
#[cfg(target_os = "linux")]
pub(crate) use album_mapping::page_digest;
mod restore;
pub use restore::{ProfileRestore, restore_profile_copy};
mod settings_stage;
pub(crate) use settings_stage::DiscardRequest;
pub use settings_stage::{SettingsDiscard, VerifiedSettingsStage, verify_settings_stage};

const CONFIG: &str = "config.yaml";
const SNAPSHOT: &str = "snapshot.db";
const MANIFEST: &str = "recovery.manifest";
const MEMBERS: [&str; 3] = [SNAPSHOT, CONFIG, MANIFEST];
const MAGIC: &[u8; 8] = b"IFWREC01";
const MANIFEST_LEN: usize = 132;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RecoveryError {
    InvalidDirectory,
    InvalidFile,
    PrivateAccessRequired,
    Collision,
    IncompleteSet,
    InvalidManifest,
    WrongGeneration,
    ConfigApprovalMismatch,
    ContentMismatch,
    InvalidSnapshot,
    PublicationUncertain,
    #[cfg(windows)]
    LegacyBackupRecoveryRequired,
    DiscardInProgress,
    DiscardUncertain,
    Io,
}

impl fmt::Display for RecoveryError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.write_str(match self {
            Self::InvalidDirectory => "expected a stable ordinary recovery directory",
            Self::InvalidFile => "recovery file type, identity or link count is invalid",
            Self::PrivateAccessRequired => "recovery storage requires private access",
            Self::Collision => "the requested recovery workspace is already reserved",
            Self::IncompleteSet => "recovery generation contains missing or unexpected members",
            Self::InvalidManifest => "invalid recovery manifest",
            Self::WrongGeneration => "recovery profile or sequence differs from the expected value",
            Self::ConfigApprovalMismatch => "configuration bytes differ from the caller's approval",
            Self::ContentMismatch => "recovery file contents or layout differ",
            Self::InvalidSnapshot => {
                "recovery database failed standalone layout or integrity checks"
            }
            Self::DiscardInProgress => {
                "a settings discard already began; resume the selected operation"
            }
            Self::DiscardUncertain => "reopen the selected settings discard and verify its state",
            #[cfg(windows)]
            Self::LegacyBackupRecoveryRequired => "existing backup is outside local NTFS: withdraw the original settings or reconcile the already installed legacy replacement",
            Self::PublicationUncertain => "recovery publication requires inspection",
            Self::Io => "could not access recovery files",
        })
    }
}

impl std::error::Error for RecoveryError {}

impl From<io::Error> for RecoveryError {
    fn from(_: io::Error) -> Self {
        Self::Io
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct RecoveryFile {
    pub bytes: u64,
    pub sha256: [u8; 32],
}

/// The sealed rollback generation and the configuration installed by its approved edit.
#[derive(Debug, Eq, PartialEq)]
pub struct AppliedSettings {
    pub generation: VerifiedGeneration,
    pub config: RecoveryFile,
}

#[derive(Debug, PartialEq, Eq)]
pub struct VerifiedGeneration {
    pub layout: ExistingLayout,
    pub sequence: u64,
    pub profile_id: [u8; 32],
    pub config: RecoveryFile,
    pub snapshot: RecoveryFile,
}

impl VerifiedGeneration {
    // Big-endian integers. The two reserved bytes must be zero. Each fixed file
    // slot stores its byte count followed by the raw SHA-256 of exactly those bytes.
    fn encode(&self) -> Vec<u8> {
        let layout = self.layout;
        let flags = u8::from(layout.has_account_status)
            | (u8::from(layout.has_owned_albums) << 1)
            | (u8::from(layout.has_timestamp_repairs) << 2);
        let mut bytes = Vec::with_capacity(MANIFEST_LEN);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(&self.sequence.to_be_bytes());
        bytes.extend_from_slice(&self.profile_id);
        bytes.extend_from_slice(&[layout.user_version as u8, flags, 0, 0]);
        for file in [&self.config, &self.snapshot] {
            bytes.extend_from_slice(&file.bytes.to_be_bytes());
            bytes.extend_from_slice(&file.sha256);
        }
        bytes
    }

    fn decode(bytes: &[u8; MANIFEST_LEN]) -> Result<Self, RecoveryError> {
        if &bytes[..8] != MAGIC || bytes[48] > 1 || bytes[49] > 7 || bytes[50..52] != [0; 2] {
            return Err(RecoveryError::InvalidManifest);
        }
        let file = |record: &[u8]| RecoveryFile {
            bytes: u64::from_be_bytes(record[..8].try_into().expect("fixed size field")),
            sha256: record[8..].try_into().expect("fixed size field"),
        };
        Ok(Self {
            sequence: u64::from_be_bytes(bytes[8..16].try_into().expect("fixed size field")),
            profile_id: bytes[16..48].try_into().expect("fixed size field"),
            layout: ExistingLayout {
                user_version: i64::from(bytes[48]),
                has_account_status: bytes[49] & 1 != 0,
                has_owned_albums: bytes[49] & 2 != 0,
                has_timestamp_repairs: bytes[49] & 4 != 0,
            },
            config: file(&bytes[52..92]),
            snapshot: file(&bytes[92..132]),
        })
    }
}

fn directory_path(path: &Path) -> Result<PathBuf, RecoveryError> {
    ordinary_path(path).map_err(|_| RecoveryError::InvalidDirectory)?;
    if path.components().any(|c| c == Component::ParentDir) {
        return Err(RecoveryError::InvalidDirectory);
    }
    // Inspect ordinary components, including ancestors supplied by the caller.
    // A trailing separator must not cause metadata lookup to follow a final link.
    let mut current = PathBuf::new();
    for component in path.components() {
        current.push(component);
        if let Component::Normal(_) = component {
            let metadata = fs::symlink_metadata(&current)?;
            if !metadata.is_dir() || is_reparse(&metadata) {
                return Err(RecoveryError::InvalidDirectory);
            }
        }
    }
    Ok(current)
}

fn is_reparse(metadata: &fs::Metadata) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        metadata.file_attributes() & 0x400 != 0
    }
    #[cfg(unix)]
    {
        metadata.is_symlink()
    }
}

fn require_private(metadata: &fs::Metadata) -> Result<(), RecoveryError> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if metadata.permissions().mode() & 0o077 != 0 {
            return Err(RecoveryError::PrivateAccessRequired);
        }
    }
    #[cfg(windows)]
    let _ = metadata; // The caller protects the inherited ACL.
    Ok(())
}

pub(super) fn private_root(path: &Path) -> Result<Directory, RecoveryError> {
    let path = directory_path(path)?;
    require_private(&fs::symlink_metadata(&path)?)?;
    Ok(Directory::open_root(&path)?)
}

pub(super) fn profile_directory(path: &Path) -> Result<ConfigDirectory, RecoveryError> {
    ConfigDirectory::open(&directory_path(path)?).map_err(|_| RecoveryError::Io)
}

/// Check the reserved entry through the original directory, then confirm the
/// pathname still denotes that directory before using SQLite or starting a backup.
pub(super) fn require_current_settings_profile(
    profile: &ConfigDirectory,
) -> Result<(), ConfigFileError> {
    require_settings_transaction_absent(profile.directory())?;
    if !profile
        .directory()
        .same_directory(&Directory::open_root(profile.logical_path())?)?
    {
        return Err(ConfigFileError::DirectoryChanged);
    }
    Ok(())
}

/// Backup location and profile identity selected when the storage worker started.
pub(super) struct RecoveryDestination {
    path: PathBuf,
    directory: Directory,
    profile_id: [u8; 32],
    last_drained_checkpoint: Option<[u8; 32]>,
    publication_database: Option<safe_fs::FileIdentity>,
    // Only stages reserved during the current drain can authorize its continuation.
    stages: std::collections::BTreeMap<u64, settings_stage::DrainStage>,
    incomplete_stage: bool,
}

#[derive(Debug, PartialEq, Eq)]
pub enum CheckpointError {
    WriterLeaseRequired,
    Profile(ConfigFileError),
    Snapshot(BackupError),
    Close(BackupError),
    Recovery(RecoveryError),
}

impl fmt::Display for CheckpointError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::WriterLeaseRequired => {
                out.write_str("the original profile writer lease is required")
            }
            Self::Profile(error) => error.fmt(out),
            Self::Snapshot(error) => error.fmt(out),
            Self::Close(BackupError::Busy) => {
                out.write_str("the active database is busy during shutdown")
            }
            Self::Close(_) => {
                out.write_str("could not confirm a clean shutdown of the active database")
            }
            Self::Recovery(error) => error.fmt(out),
        }
    }
}

impl std::error::Error for CheckpointError {}

impl RecoveryDestination {
    #[cfg(windows)]
    pub(super) fn preflight_backup_namespace(&self) -> Result<(), RecoveryError> {
        // On NTFS the paired backup must publish each new generation in this
        // directory. Check the actual flush right before reserving its sequence.
        if self.directory.is_local_ntfs()? {
            self.directory.sync_local_ntfs_at(&self.path)?;
        }
        Ok(())
    }

    pub(crate) fn is_last_drained_checkpoint(&self, generation: &VerifiedGeneration) -> bool {
        self.last_drained_checkpoint == Some(Sha256::digest(generation.encode()).into())
    }

    /// Sampling for a later publication must not change normal startup errors:
    /// the initializer separately qualifies the database and journal for SQLite.
    pub(crate) fn bind_publication_database(&mut self, directory: &safe_fs::Directory) {
        self.publication_database = directory
            .single_link_identity(OsStr::new("sync-state.db"))
            .ok();
    }

    pub(super) fn check_database_identity(
        &self,
        owner: &crate::config_file::PrivateProfileWriter,
    ) -> Result<safe_fs::FileIdentity, RecoveryError> {
        let database = owner
            .directory()
            .single_link_identity(OsStr::new("sync-state.db"))?;
        if self.publication_database != Some(database) {
            return Err(RecoveryError::InvalidFile);
        }
        Ok(database)
    }

    fn check_publication_input(
        &self,
        owner: &crate::config_file::PrivateProfileWriter,
        admitted: &mut AdmittedConfig,
        generation: &VerifiedGeneration,
        save: &crate::config_yaml::PreparedConfigSave,
    ) -> Result<(VerifiedGeneration, safe_fs::FileIdentity), RecoveryError> {
        self.check_directory()?;
        self.require_separate_backup(owner.directory())?;
        if self.incomplete_stage {
            return Err(RecoveryError::IncompleteSet);
        }
        if let Some((&sequence, _)) = self.stages.first_key_value() {
            self.require_discarded(owner, admitted, sequence)?;
        }
        let database = self.check_database_identity(owner)?;
        let sealed = verify_generation(&self.path, generation.sequence, self.profile_id)?;
        if !self.is_last_drained_checkpoint(generation)
            || sealed != *generation
            || sealed.config != admitted.original
            || admitted.original.sha256 != save.original_sha256()
        {
            return Err(RecoveryError::WrongGeneration);
        }
        check_bytes(&mut admitted.file, &sealed.config)?;
        Ok((sealed, database))
    }

    pub(super) fn open(path: &Path, profile_id: [u8; 32]) -> Result<Self, RecoveryError> {
        Ok(Self {
            directory: private_root(path)?,
            path: path.to_owned(),
            profile_id,
            last_drained_checkpoint: None,
            publication_database: None,
            stages: Default::default(),
            incomplete_stage: false,
        })
    }

    pub(super) fn path(&self) -> &Path {
        &self.path
    }

    pub(super) fn profile_id(&self) -> [u8; 32] {
        self.profile_id
    }

    pub(super) fn check_directory(&self) -> Result<(), RecoveryError> {
        if !self.directory.same_directory(&private_root(&self.path)?)? {
            return Err(RecoveryError::InvalidDirectory);
        }
        Ok(())
    }

    /// Capture the drained worker's committed view with its original approved YAML.
    /// The caller holds the same profile's writer lease, excludes legacy writers
    /// and keeps the source and destination paths stable throughout. Inspect a
    /// reserved generation after failure. A fresh sequence can be tried while
    /// the original connection and configuration are still held.
    pub(super) fn capture(
        &self,
        worker: &mut StorageShutdown,
        config: &mut AdmittedConfig,
        sequence: u64,
    ) -> Result<VerifiedGeneration, CheckpointError> {
        self.check_directory().map_err(CheckpointError::Recovery)?;
        single_link(&config.file).map_err(CheckpointError::Recovery)?;
        check_bytes(&mut config.file, &config.original).map_err(CheckpointError::Recovery)?;
        #[cfg(windows)]
        self.preflight_backup_namespace()
            .map_err(CheckpointError::Recovery)?;
        let (snapshot, layout) =
            snapshot_worker(worker, &self.path, sequence).map_err(CheckpointError::Snapshot)?;
        let generation = seal(
            &self.path,
            sequence,
            self.profile_id,
            layout,
            &snapshot,
            config,
            &mut None,
        )
        .map_err(CheckpointError::Recovery)?;
        self.check_directory().map_err(CheckpointError::Recovery)?;
        Ok(generation)
    }
}

fn snapshot_worker(
    worker: &mut StorageShutdown,
    root: &Path,
    sequence: u64,
) -> Result<(PathBuf, ExistingLayout), BackupError> {
    let tx = worker.connection.transaction()?;
    let version = tx.query_one("PRAGMA main.user_version", [], |row| row.get(0))?;
    let layout = crate::pre_migration::inspect_existing(&tx, version)?;
    if layout.user_version != 1
        || !layout.has_owned_albums
        || !layout.has_account_status
        || !layout.has_timestamp_repairs
    {
        return Err(crate::SnapshotError::UnsupportedSchema.into());
    }
    let snapshot = PinnedBackup::save_view(&*tx, root, sequence)?;
    tx.rollback()?;
    Ok((snapshot, layout))
}

fn single_link(file: &VerifiedFile) -> Result<(), RecoveryError> {
    if !file.is_current_single_link()? {
        return Err(RecoveryError::InvalidFile);
    }
    Ok(())
}

pub(super) struct AdmittedConfig {
    file: VerifiedFile,
    original: RecoveryFile,
}

impl AdmittedConfig {
    pub(super) fn matches_editor(&self, editor: &ActiveConfigFile) -> bool {
        editor.matches_original(&self.file, self.original.sha256)
    }
}

pub(super) fn admit_config(
    directory: &Directory,
    expected_config_sha256: [u8; 32],
) -> Result<AdmittedConfig, RecoveryError> {
    // On Linux the adapter rejects hard links before opening a data descriptor.
    // Closing a separate descriptor on a live SQLite file would release process locks.
    let mut file = directory
        .open_single_link_file(OsStr::new(CONFIG))
        .map_err(|_| RecoveryError::InvalidFile)?;
    let original = transfer(&mut file, io::sink())?;
    if original.sha256 != expected_config_sha256 {
        return Err(RecoveryError::ConfigApprovalMismatch);
    }
    Ok(AdmittedConfig { file, original })
}

/// Only a freshly reserved hot-recovery workspace can discard these files.
/// A missing list means the caller keeps the generation. The manifest publisher
/// drops all witnesses before submitting the first operation on its final name.
pub(super) type UnpublishedMembers = Option<Vec<(&'static str, File)>>;

struct PrivateDirectory {
    path: PathBuf,
    directory: Directory,
}

impl PrivateDirectory {
    fn child(parent: &Directory, root: &Path, name: &str) -> Result<Self, RecoveryError> {
        let path = root.join(name);
        let directory = parent.open_directory(OsStr::new(name))?;
        require_private(&fs::symlink_metadata(&path)?)?;
        Ok(Self { path, directory })
    }

    fn generation(root: &Path, sequence: u64) -> Result<Self, RecoveryError> {
        Self::child(&private_root(root)?, root, &generation_name(sequence))
    }

    fn inventory(&self, expected: &[&str]) -> Result<(), RecoveryError> {
        // entries() counts internal staging names against the limit even when
        // they are hidden from the returned list. Each expected name must be present.
        let entries = self
            .directory
            .entries(expected.len())
            .map_err(|_| RecoveryError::IncompleteSet)?;
        if entries.len() != expected.len()
            || !expected.iter().all(|name| {
                entries
                    .iter()
                    .any(|e| e.name == OsStr::new(name) && e.kind == EntryKind::File)
            })
        {
            return Err(RecoveryError::IncompleteSet);
        }
        Ok(())
    }

    fn create_member(&self, name: &str) -> Result<File, RecoveryError> {
        #[cfg(windows)]
        {
            create_private_child(&self.directory, OsStr::new(name))
        }
        #[cfg(target_os = "linux")]
        {
            create_private(&self.path.join(name))
        }
    }

    fn member(&self, name: &str) -> Result<VerifiedFile, RecoveryError> {
        let file = self
            .directory
            .open_single_link_file(OsStr::new(name))
            .map_err(|_| RecoveryError::InvalidFile)?;
        require_private(&file.metadata()?)?;
        Ok(file)
    }

    fn sync(&self) -> Result<(), RecoveryError> {
        sync_directory(&self.path)
    }

    fn create_seal_member(
        &self,
        name: &'static str,
        unpublished: &mut UnpublishedMembers,
    ) -> Result<File, RecoveryError> {
        let file = self.create_member(name)?;
        if let Some(created) = unpublished {
            created.push((name, file.try_clone()?));
        }
        Ok(file)
    }

    fn publish_manifest(
        &self,
        data: &[u8],
        unpublished: &mut UnpublishedMembers,
    ) -> Result<(), RecoveryError> {
        let staged = self.path.join("recovery.partial");
        let mut output = self.create_seal_member("recovery.partial", unpublished)?;
        output.write_all(data)?;
        output.sync_all()?;
        drop(output);
        *unpublished = None;
        fs::hard_link(&staged, self.path.join(MANIFEST)).map_err(|error| {
            if error.kind() == io::ErrorKind::AlreadyExists {
                RecoveryError::IncompleteSet
            } else {
                RecoveryError::PublicationUncertain
            }
        })?;
        fs::remove_file(staged).map_err(|_| RecoveryError::PublicationUncertain)?;
        self.sync().map_err(|_| RecoveryError::PublicationUncertain)
    }
}

fn sync_directory(path: &Path) -> Result<(), RecoveryError> {
    #[cfg(unix)]
    File::open(path)?.sync_all()?;
    #[cfg(windows)]
    let _ = path;
    Ok(())
}

fn create_private(path: &Path) -> Result<File, RecoveryError> {
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    options.open(path).map_err(private_create_error)
}

fn private_create_error(error: io::Error) -> RecoveryError {
    if error.kind() == io::ErrorKind::AlreadyExists {
        RecoveryError::IncompleteSet
    } else {
        RecoveryError::Io
    }
}

#[cfg(windows)]
fn create_private_child(directory: &Directory, name: &OsStr) -> Result<File, RecoveryError> {
    directory
        .create_private_file_noreplace(name)
        .map_err(private_create_error)
}

pub(super) fn transfer(
    file: &mut VerifiedFile,
    destination: impl Write,
) -> Result<RecoveryFile, RecoveryError> {
    let result = measure_bytes(file, destination, u64::MAX)?;
    single_link(file)?;
    Ok(result)
}

fn measure_bytes(
    file: &mut VerifiedFile,
    mut destination: impl Write,
    limit: u64,
) -> Result<RecoveryFile, RecoveryError> {
    file.rewind()?;
    let bytes = file.metadata()?.len();
    if bytes > limit {
        return Err(RecoveryError::ContentMismatch);
    }
    let mut remaining = bytes;
    let mut hash = Sha256::new();
    let mut buffer = [0; 16 * 1024];
    while remaining != 0 {
        let count = remaining.min(buffer.len() as u64) as usize;
        file.read_exact(&mut buffer[..count])?;
        hash.update(&buffer[..count]);
        destination.write_all(&buffer[..count])?;
        remaining -= count as u64;
    }
    // The caller revalidates the single link or witnessed pair after reading.
    if file.metadata()?.len() != bytes {
        return Err(RecoveryError::ContentMismatch);
    }
    Ok(RecoveryFile {
        bytes,
        sha256: hash.finalize().into(),
    })
}

/// Verify a generation under a caller-controlled, stable, private backup root.
///
/// Supply the sequence and opaque profile ID independently of the directory contents.
/// Fixed members must be ordinary single-link files. Verification reads only and checks
/// the standalone SQLite database's original catalog and integrity as well as both hashes.
/// The private owner protects the manifest against replacement together with its payloads.
/// Publication flushes each file. Linux and local NTFS also flush the generation
/// and its parent. Windows requires a private inherited ACL. An existing remote
/// backup can be inspected, but its host controls persistence across power loss.
/// A generation records the state at capture. A pre-initialization generation can survive a failed
/// source commit. The caller decides whether that state is appropriate for a recovery.
pub fn verify_generation(
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
) -> Result<VerifiedGeneration, RecoveryError> {
    Ok(open_verified(private_backup_root, sequence, profile_id)?.record)
}

struct VerifiedSources {
    record: VerifiedGeneration,
    config: VerifiedFile,
    snapshot: VerifiedFile,
}

fn check_bytes(file: &mut VerifiedFile, expected: &RecoveryFile) -> Result<(), RecoveryError> {
    if measure_bytes(file, io::sink(), expected.bytes)? != *expected {
        return Err(RecoveryError::ContentMismatch);
    }
    single_link(file)
}

fn check_snapshot(
    path: &Path,
    layout: ExistingLayout,
) -> Result<rusqlite::Connection, RecoveryError> {
    validate_input(path).map_err(|_| RecoveryError::InvalidSnapshot)?;
    let (db, version) =
        PinnedBackup::read_view(path, false).map_err(|_| RecoveryError::InvalidSnapshot)?;
    // A donor may have persisted a large default page cache. Use a local
    // target in KiB before the integrity scan and the subsequent page walk.
    db.execute_batch("PRAGMA main.cache_size=-2048")
        .map_err(|_| RecoveryError::InvalidSnapshot)?;
    if inspect_existing(&db, version).map_err(|_| RecoveryError::InvalidSnapshot)? != layout {
        return Err(RecoveryError::ContentMismatch);
    }
    Ok(db)
}

fn open_verified(
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
) -> Result<VerifiedSources, RecoveryError> {
    let mut remaining = u64::MAX;
    open_verified_bounded(private_backup_root, sequence, profile_id, &mut remaining)?
        .map(|(_, files)| files)
        .ok_or(RecoveryError::InvalidSnapshot)
}

fn open_verified_bounded(
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    remaining: &mut u64,
) -> Result<Option<(rusqlite::Connection, VerifiedSources)>, RecoveryError> {
    let generation = PrivateDirectory::generation(private_backup_root, sequence)?;
    generation.inventory(&MEMBERS)?;
    let mut file = generation.member(MANIFEST)?;
    if file.metadata()?.len() != MANIFEST_LEN as u64 {
        return Err(RecoveryError::InvalidManifest);
    }
    let mut bytes = [0; MANIFEST_LEN];
    file.read_exact(&mut bytes)?;
    let manifest = VerifiedGeneration::decode(&bytes)?;
    if manifest.profile_id != profile_id || manifest.sequence != sequence {
        return Err(RecoveryError::WrongGeneration);
    }
    let Some(left) = remaining
        .checked_sub(manifest.config.bytes)
        .and_then(|bytes| bytes.checked_sub(manifest.snapshot.bytes))
    else {
        return Ok(None);
    };
    *remaining = left;
    let mut config = generation.member(CONFIG)?;
    let mut snapshot = generation.member(SNAPSHOT)?;
    check_bytes(&mut config, &manifest.config)?;
    check_bytes(&mut snapshot, &manifest.snapshot)?;
    let db = check_snapshot(&generation.path.join(SNAPSHOT), manifest.layout)?;
    single_link(&file)?;
    if file.metadata()?.len() != MANIFEST_LEN as u64 {
        return Err(RecoveryError::InvalidManifest);
    }
    generation.inventory(&MEMBERS)?;
    Ok(Some((
        db,
        VerifiedSources {
            record: manifest,
            config,
            snapshot,
        },
    )))
}

pub(super) fn seal(
    root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    layout: ExistingLayout,
    snapshot_path: &Path,
    source: &mut AdmittedConfig,
    unpublished: &mut UnpublishedMembers,
) -> Result<VerifiedGeneration, RecoveryError> {
    let backup_root = private_root(root)?;
    let generation = PrivateDirectory::child(&backup_root, root, &generation_name(sequence))?;
    if generation.path.join(SNAPSHOT) != snapshot_path {
        return Err(RecoveryError::WrongGeneration);
    }
    generation.inventory(&[SNAPSHOT])?;
    let mut output = generation.create_seal_member(CONFIG, unpublished)?;
    let config = transfer(&mut source.file, &mut output)?;
    if config != source.original {
        return Err(RecoveryError::ContentMismatch);
    }
    output.sync_all()?;
    drop(output);
    generation.sync()?;
    if transfer(&mut generation.member(CONFIG)?, io::sink())? != config {
        return Err(RecoveryError::ContentMismatch);
    }
    let snapshot = transfer(&mut generation.member(SNAPSHOT)?, io::sink())?;
    if transfer(&mut source.file, io::sink())? != config {
        return Err(RecoveryError::ContentMismatch);
    }
    let manifest = VerifiedGeneration {
        layout,
        sequence,
        profile_id,
        config,
        snapshot,
    };
    generation.inventory(&[SNAPSHOT, CONFIG])?;
    generation.publish_manifest(&manifest.encode(), unpublished)?;
    #[cfg(windows)]
    if backup_root
        .is_local_ntfs()
        .map_err(|_| RecoveryError::PublicationUncertain)?
    {
        // The snapshot and both sealed members have flushed their own data.
        // Publish the three final names and the new generation in its parent.
        generation
            .directory
            .sync_local_ntfs_at(&generation.path)
            .and_then(|()| backup_root.sync_local_ntfs_at(root))
            .map_err(|_| RecoveryError::PublicationUncertain)?;
    }
    if verify_generation(root, sequence, profile_id)? != manifest {
        return Err(RecoveryError::ContentMismatch);
    }
    if transfer(&mut source.file, io::sink())? != manifest.config {
        return Err(RecoveryError::ContentMismatch);
    }
    Ok(manifest)
}
