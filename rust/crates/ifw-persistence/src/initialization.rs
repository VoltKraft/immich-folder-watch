//! Initialize a known existing shipping database after sealing its original SQLite view.
pub(crate) mod committed_wal;
#[cfg(target_os = "linux")]
mod displaced_wal;
mod hot_journal;
#[cfg(target_os = "linux")]
pub(crate) use hot_journal::admit_rebind;
pub(crate) mod stopped_wal;
pub(crate) mod unfinished_journal;
use crate::{
    SnapshotError,
    backup::{self, BackupError, PinnedBackup},
    config_file::{
        ActiveConfigFile, ConfigDirectory, ConfigFileError, PrivateProfileWriter,
        require_settings_transaction_absent,
    },
    config_yaml::PreparedConfigSave,
    pre_migration::{ExistingLayout, PreMigrationBackup, inspect_catalog, v1_catalog},
    recovery::{
        self, AdmittedConfig, CheckpointError, DiscardRequest, RecoveryDestination, RecoveryError,
        SettingsDiscard, VerifiedGeneration, VerifiedSettingsStage,
    },
    worker::{ShutdownError, StorageHandle, StorageShutdown, StorageWorker, WorkerSession},
};
use rusqlite::{
    Connection, ErrorCode, OpenFlags, Transaction, TransactionBehavior, config::DbConfig,
};
use std::{
    fmt, fs,
    io::{self, Read},
    path::{Path, PathBuf},
    time::Duration,
};

/// Journal family independently established by the caller on the admitted profile.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SourceJournal {
    /// Ordinary rollback mode established by the profile owner. Missing WAL
    /// sidecars alone do not establish this mode on a stopped database.
    Rollback,
    /// Active WAL mode with the original ordinary WAL and SHM available.
    Wal,
    /// An exclusively controlled, fully checkpointed WAL database with neither companion.
    QuiescentWal,
}

/// The original layout and the closed, published backup from this invocation.
#[derive(Debug, PartialEq, Eq)]
pub struct Initialization {
    pub previous: ExistingLayout,
    pub backup_path: PathBuf,
}

/// The same idle SQLite connection that committed the paired profile initialization.
/// Dropping the writer closes the connection. The independent recovery receipt stays valid.
pub struct InitializedWriter {
    connection: Connection,
    // Keep the lock and WAL observations through an abandoned startup.
    lease: Option<WorkerLease>,
}

impl InitializedWriter {
    fn new(connection: Connection) -> Self {
        Self {
            connection,
            lease: None,
        }
    }

    /// Transfer the initialized connection directly to the bounded storage worker.
    /// A thread creation failure closes the connection. The caller retains the receipt.
    pub fn start(self) -> io::Result<StorageWorker> {
        StorageWorker::start_for_profile(self.connection, self.lease)
    }
}

/// The initialized connection, the exact YAML used to seal its migration and
/// the original recovery destination travel together through start and drain.
pub struct ProfileStorage<T> {
    // Drop the connection or join the worker before releasing the writer lock.
    storage: T,
    profile: ProfileOwnership,
    // SQLite retains the same open files through start, drain and continuation.
    wal_pair: Option<io::Result<WalSelection>>,
    recovery: RecoveryDestination,
    config: AdmittedConfig,
    paused: Option<WorkerSession>,
}

enum ProfileOwnership {
    External(ConfigDirectory),
    Leased(std::sync::Arc<PrivateProfileWriter>),
}

impl ProfileOwnership {
    fn selection(&self) -> &ConfigDirectory {
        match self {
            Self::External(profile) => profile,
            Self::Leased(writer) => writer.profile(),
        }
    }

    fn check_current(&self) -> Result<(), ConfigFileError> {
        match self {
            Self::External(profile) => recovery::require_current_settings_profile(profile),
            Self::Leased(writer) => writer.check_current(),
        }
    }
}

impl<T> ProfileStorage<T> {
    pub fn profile_path(&self) -> &Path {
        self.profile.selection().logical_path()
    }

    fn transition<U, E>(
        self,
        operation: impl FnOnce(T) -> Result<U, E>,
    ) -> Result<ProfileStorage<U>, E> {
        Ok(ProfileStorage {
            storage: operation(self.storage)?,
            profile: self.profile,
            wal_pair: self.wal_pair,
            recovery: self.recovery,
            config: self.config,
            paused: self.paused,
        })
    }
}

impl ProfileStorage<InitializedWriter> {
    pub fn start(self) -> io::Result<ProfileStorage<StorageWorker>> {
        if let Some(pair) = &self.wal_pair {
            let selected = pair
                .as_ref()
                .map_err(|error| io::Error::from(error.kind()))?;
            let pair = &selected.ids;
            let ProfileOwnership::Leased(owner) = &self.profile else {
                return Err(io::Error::other("missing WAL owner"));
            };
            let check = || {
                owner.check_current().map_err(io::Error::other)?;
                #[cfg(target_os = "linux")]
                selected.original.check(owner).map_err(io::Error::other)?;
                let database = self
                    .recovery
                    .check_database_identity(owner)
                    .map_err(io::Error::other)?;
                let volume = owner.directory().directory_identity()?;
                if !volume.same_volume(database)
                    || pair.iter().any(|file| !volume.same_volume(*file))
                {
                    return Err(io::Error::other("SQLite WAL files changed during startup"));
                }
                #[cfg(windows)]
                if &wal_identity(owner.directory())? != pair {
                    return Err(io::Error::other("SQLite WAL files changed during startup"));
                }
                Ok(())
            };
            check()?;
            // SQLite rebuilds SHM through a mapping. FULL commits need not
            // persist the index before the first external transfer.
            #[cfg(target_os = "linux")]
            {
                // Closing another data descriptor would release *all* this
                // process's POSIX locks, including those of a surviving reader.
                owner.directory().sync_filesystem()?;
            }
            #[cfg(windows)]
            {
                let directory = owner.directory();
                let wal = directory.open_single_link_file(WAL_NAME.as_ref())?;
                let shm = directory.open_single_link_file(SHM_NAME.as_ref())?;
                if &[wal.identity(), shm.identity()] != pair {
                    return Err(io::Error::other("SQLite WAL files changed before flush"));
                }
                wal.sync_private_ntfs()?;
                // Both copies of the WAL index header occupy region zero.
                shm.sync_private_ntfs_mapping(32 * 1024)?;
                owner.sync_ntfs_names()?;
            }
            check()?;
        }
        self.transition(InitializedWriter::start)
    }
}

const WAL_NAME: &str = "sync-state.db-wal";
const SHM_NAME: &str = "sync-state.db-shm";

type WalPair = [safe_fs::FileIdentity; 2];

struct WalSelection {
    ids: WalPair,
    #[cfg(target_os = "linux")]
    original: std::sync::Arc<PinnedDatabase>,
}

#[cfg(windows)]
pub(crate) type WorkerLease = std::sync::Arc<PrivateProfileWriter>;

#[cfg(target_os = "linux")]
pub(crate) struct WorkerLease {
    owner: std::sync::Arc<PrivateProfileWriter>,
    wal: Option<std::sync::Arc<PinnedDatabase>>,
}

impl WalSelection {
    fn observe(directory: &safe_fs::Directory) -> io::Result<Self> {
        #[cfg(target_os = "linux")]
        {
            let original = PinnedDatabase::observe_wal(directory)?;
            let [wal, shm] = original.wal_pair.as_ref().expect("observed WAL pair");
            let ids = [wal.identity(), shm.identity()];
            Ok(Self {
                ids,
                original: std::sync::Arc::new(original),
            })
        }
        #[cfg(windows)]
        Ok(Self {
            ids: wal_identity(directory)?,
        })
    }
}

fn wal_identity(directory: &safe_fs::Directory) -> io::Result<WalPair> {
    Ok([
        directory.single_link_identity(WAL_NAME.as_ref())?,
        directory.single_link_identity(SHM_NAME.as_ref())?,
    ])
}

impl ProfileStorage<StorageWorker> {
    pub fn handle(&self) -> StorageHandle {
        self.storage.handle()
    }

    /// Join the worker and retain the committed connection for recovery.
    pub fn quiesce(self) -> Result<ProfileStorage<StorageShutdown>, ShutdownError> {
        let (storage, paused) = self.storage.stop_session()?;
        Ok(ProfileStorage {
            storage,
            paused: Some(paused),
            profile: self.profile,
            wal_pair: self.wal_pair,
            config: self.config,
            recovery: self.recovery,
        })
    }
}

/// Verification or native worker-thread admission failed. The caller retains its
/// drained connection, original writer lease and sealed stages for inspection or retry.
pub struct ContinueFailure<T> {
    pub drained: T,
    pub cause: ContinueError,
}

#[derive(Debug, PartialEq, Eq)]
pub enum ContinueError {
    Verify(CheckpointError),
    Thread(io::ErrorKind),
}

impl fmt::Display for ContinueError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Verify(error) => error.fmt(f),
            Self::Thread(kind) => write!(f, "could not continue the SQLite worker ({kind})"),
        }
    }
}
impl std::error::Error for ContinueError {}

impl<T> fmt::Display for ContinueFailure<T> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.cause.fmt(f)
    }
}
impl<T> std::error::Error for ContinueFailure<T> {}

impl<T> fmt::Debug for ContinueFailure<T> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.cause.fmt(f)
    }
}

// Closing SQLite releases its references to all three objects. Keep metadata
// handles across the handoff so a new file cannot reuse a recorded identity.
// On Linux these are O_PATH handles. Closing an extra readable descriptor
// could release SQLite's process-wide locks.
struct PinnedDatabase {
    main: safe_fs::FileObservation,
    wal_pair: Option<[safe_fs::FileObservation; 2]>,
}

impl PinnedDatabase {
    fn check(&self, owner: &PrivateProfileWriter) -> Result<(), CheckpointError> {
        let directory = owner.directory();
        if let Some([wal, shm]) = &self.wal_pair
            && wal_identity(directory).ok() != Some([wal.identity(), shm.identity()])
        {
            #[cfg(target_os = "linux")]
            self.record_separation(directory)
                .map_err(|error| CheckpointError::Close(error.into()))?;
            return Err(CheckpointError::Close(BackupError::UnsafeJournal));
        }
        let main = directory
            .single_link_identity("sync-state.db".as_ref())
            .map_err(|e| CheckpointError::Recovery(e.into()))?;
        if main != self.main.identity() {
            return Err(CheckpointError::Recovery(RecoveryError::InvalidFile));
        }
        Ok(())
    }
}

/// A verified, still-current settings publication and its original writer lock.
/// The previous SQLite connection has closed. The original private backup root and
/// the exact published edit remain pinned through creation of the replacement worker.
pub struct PublishedProfileRestart {
    // The restart callback can fail before the next connection is opened.
    #[cfg(target_os = "linux")]
    _guard: Option<WorkerLease>,
    writer: std::sync::Arc<PrivateProfileWriter>,
    database: std::sync::Arc<PinnedDatabase>,
    destination: RecoveryDestination,
    applied: recovery::AppliedSettings,
}

impl PublishedProfileRestart {
    pub fn writer(&self) -> &PrivateProfileWriter {
        &self.writer
    }

    /// Reopen and verify the saved result under the retained lease, then seal the
    /// normal fresh startup generation. Refuse a changed profile or recovery root.
    pub fn initialize(
        self,
        original: &ActiveConfigFile,
        journal: SourceJournal,
        fresh_sequence: u64,
    ) -> Result<(Initialization, ProfileStorage<InitializedWriter>), InitializationError> {
        self.writer
            .check_current()
            .map_err(|e| before(InitializationFailure::Profile(e)))?;
        self.destination
            .check_directory()
            .map_err(|e| before(InitializationFailure::Recovery(e)))?;
        if original.original_sha256() != self.applied.config.sha256 {
            return Err(before(InitializationFailure::Recovery(
                RecoveryError::ConfigApprovalMismatch,
            )));
        }
        let checked = self
            .destination
            .confirm_published(
                &self.writer,
                self.applied.generation.sequence,
                self.applied.config.sha256,
            )
            .map_err(|e| before(InitializationFailure::Recovery(e)))?;
        if checked != self.applied {
            return Err(before(InitializationFailure::Recovery(
                RecoveryError::WrongGeneration,
            )));
        }
        // The startup callback runs after close. A missing pair here can hide
        // commits even when the main database looks like a clean, stopped WAL.
        self.database.check(&self.writer).map_err(|e| match e {
            CheckpointError::Recovery(cause) => before(InitializationFailure::Recovery(cause)),
            _ => before(InitializationFailure::UnsafeJournal),
        })?;
        if self.database.wal_pair.is_some() != (journal != SourceJournal::Rollback) {
            return Err(before(InitializationFailure::UnsafeJournal));
        }
        // A profile first opened without sidecars can now have committed frames.
        let journal = match journal {
            SourceJournal::Rollback => SourceJournal::Rollback,
            SourceJournal::Wal | SourceJournal::QuiescentWal => {
                let database = self.writer.profile().logical_path().join("sync-state.db");
                let observed = SourceJournal::detect(&database)
                    .map_err(source_failure)
                    .map_err(before)?;
                if observed != SourceJournal::Wal {
                    return Err(before(InitializationFailure::UnsafeJournal));
                }
                observed
            }
        };
        initialize_selected_profile(
            ProfileOwnership::Leased(self.writer),
            None,
            journal,
            self.destination.path(),
            fresh_sequence,
            self.destination.profile_id(),
            ConfigApproval::Held(original),
        )
    }
}

impl ProfileStorage<StorageShutdown> {
    fn pin_private_database(
        &self,
        owner: &PrivateProfileWriter,
    ) -> Result<std::sync::Arc<PinnedDatabase>, CheckpointError> {
        let directory = owner.directory();
        let expected = self.check_private_database(owner)?;
        // Share the original observations with the session guard. Only one
        // metadata handle per file should bridge the closed connection.
        #[cfg(target_os = "linux")]
        if let Some(Ok(selection)) = &self.wal_pair {
            return Ok(selection.original.clone());
        }
        let main = directory
            .observe_child_file("sync-state.db".as_ref())
            .map_err(|e| CheckpointError::Recovery(e.into()))?;
        if self
            .recovery
            .check_database_identity(owner)
            .map_err(CheckpointError::Recovery)?
            != main.identity()
        {
            return Err(CheckpointError::Recovery(RecoveryError::InvalidFile));
        }
        let wal_pair = if let Some(pair) = expected {
            let pin = |name: &str| {
                directory
                    .observe_child_file(name.as_ref())
                    .map_err(|_| CheckpointError::Close(BackupError::UnsafeJournal))
            };
            let wal = pin(WAL_NAME)?;
            let shm = pin(SHM_NAME)?;
            if [wal.identity(), shm.identity()] != pair {
                return Err(CheckpointError::Close(BackupError::UnsafeJournal));
            }
            Some([wal, shm])
        } else {
            None
        };
        Ok(std::sync::Arc::new(PinnedDatabase { main, wal_pair }))
    }

    /// Close this drain's SQLite connection after verifying a completed publication.
    /// The existing lock is moved to the next startup. A pending decision or a
    /// receipt from another drain cannot initiate or complete a publication here.
    pub fn close_for_published_restart(
        self,
        applied: &recovery::AppliedSettings,
    ) -> Result<PublishedProfileRestart, CheckpointError> {
        let ProfileOwnership::Leased(owner) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        owner.check_current().map_err(CheckpointError::Profile)?;
        if !self
            .recovery
            .is_last_drained_checkpoint(&applied.generation)
        {
            return Err(CheckpointError::Recovery(RecoveryError::WrongGeneration));
        }
        let checked = self
            .recovery
            .confirm_published(owner, applied.generation.sequence, applied.config.sha256)
            .map_err(CheckpointError::Recovery)?;
        if checked != *applied {
            return Err(CheckpointError::Recovery(RecoveryError::WrongGeneration));
        }
        let database = self.pin_private_database(owner)?;
        let writer = owner.clone();
        self.storage
            .connection
            .close()
            .map_err(|(_, error)| CheckpointError::Close(error.into()))?;
        Ok(PublishedProfileRestart {
            #[cfg(target_os = "linux")]
            _guard: self.paused.and_then(WorkerSession::into_lease),
            writer,
            database,
            destination: self.recovery,
            applied: checked,
        })
    }

    /// Continue this logical session after all its own settings stages have been
    /// explicitly discarded. A fresh queue takes the same connection and album
    /// authority. Old handles remain closed. The host maintains legacy exclusion.
    pub fn continue_after_discard(
        mut self,
        sequence: u64,
    ) -> Result<ProfileStorage<StorageWorker>, Box<ContinueFailure<Self>>> {
        let mut prepare = || {
            let ProfileOwnership::Leased(owner) = &self.profile else {
                return Err(ContinueError::Verify(CheckpointError::WriterLeaseRequired));
            };
            let check = |error| ContinueError::Verify(CheckpointError::Profile(error));
            owner.check_current().map_err(check)?;
            self.recovery
                .require_discarded(owner, &mut self.config, sequence)
                .map_err(|error| ContinueError::Verify(CheckpointError::Recovery(error)))?;
            self.check_private_database(owner)
                .map_err(ContinueError::Verify)?;
            StorageWorker::reserve_thread().map_err(|error| ContinueError::Thread(error.kind()))
        };
        let waiting = match prepare() {
            Ok(value) => value,
            Err(cause) => {
                return Err(Box::new(ContinueFailure {
                    drained: self,
                    cause,
                }));
            }
        };
        let session = self
            .paused
            .take()
            .expect("a drained profile retains its worker session");
        self.recovery.finish_drain();
        Ok(ProfileStorage {
            storage: waiting.attach((self.storage, session)),
            paused: None,
            profile: self.profile,
            wal_pair: self.wal_pair,
            config: self.config,
            recovery: self.recovery,
        })
    }

    pub fn failed_writes(&self) -> u64 {
        self.storage.failed_writes
    }

    /// Match the two held file identities and the exact bytes approved when each
    /// was opened. The caller also rechecks the current directory and both names.
    pub fn matches_editor(&self, editor: &ActiveConfigFile) -> bool {
        self.config.matches_editor(editor)
    }

    /// Verify that this drained worker still owns the profile displayed by the editor.
    pub fn check_editor(
        &self,
        directory: &ConfigDirectory,
        editor: &ActiveConfigFile,
    ) -> Result<(), ConfigFileError> {
        self.profile.check_current()?;
        if !self
            .profile
            .selection()
            .directory()
            .same_directory(directory.directory())?
            || !self.matches_editor(editor)
        {
            return Err(ConfigFileError::DifferentProfile);
        }
        Ok(())
    }

    /// Save to a new sequence under the original private root. The profile
    /// owner continues excluding other writers until this value is dropped.
    pub fn backup(&mut self, sequence: u64) -> Result<VerifiedGeneration, CheckpointError> {
        self.profile
            .check_current()
            .map_err(CheckpointError::Profile)?;
        #[cfg(target_os = "linux")]
        if let ProfileOwnership::Leased(owner) = &self.profile
            && self.wal_pair.is_some()
        {
            self.check_private_database(owner)?;
        }
        let generation = self
            .recovery
            .capture(&mut self.storage, &mut self.config, sequence)?;
        self.profile
            .check_current()
            .map_err(CheckpointError::Profile)?;
        self.recovery.confirm_drained_checkpoint(&generation);
        Ok(generation)
    }

    fn check_private_database(
        &self,
        owner: &PrivateProfileWriter,
    ) -> Result<Option<WalPair>, CheckpointError> {
        owner.check_current().map_err(CheckpointError::Profile)?;
        // Check the companion names even if the main file is also gone.
        // Returning just the main file later must not allow a stale restart.
        let expected = if let Some(pair) = &self.wal_pair {
            let unsafe_pair = || CheckpointError::Close(BackupError::UnsafeJournal);
            let selected = pair.as_ref().map_err(|_| unsafe_pair())?;
            #[cfg(target_os = "linux")]
            {
                selected.original.check(owner)?;
                selected
                    .original
                    .resume_if_restored(owner.directory())
                    .map_err(|e| CheckpointError::Close(e.into()))?;
            }
            let expected = &selected.ids;
            #[cfg(windows)]
            if wal_identity(owner.directory()).as_ref().ok() != Some(expected) {
                return Err(unsafe_pair());
            }
            Some(*expected)
        } else {
            None
        };
        self.recovery
            .check_database_identity(owner)
            .map_err(CheckpointError::Recovery)?;
        Ok(expected)
    }

    /// Seal the last backup and close the active database before acknowledging
    /// a terminal checkpoint. A sealed backup alone does not make the active
    /// profile independent of its volatile WAL index after a power loss.
    /// On failure the backup sequence may already be occupied.
    pub fn final_checkpoint(
        mut self,
        sequence: u64,
    ) -> Result<VerifiedGeneration, CheckpointError> {
        let ProfileOwnership::Leased(owner) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        self.check_private_database(owner)?;
        let sealed = self.backup(sequence)?;
        self.close_private()?;
        Ok(sealed)
    }

    /// Return the original database and live WAL to the next Linux reader.
    /// Keep SQLite's automatic checkpoint disabled and refuse to acknowledge
    /// the handoff if any name stopped referring to its original file.
    #[cfg(target_os = "linux")]
    pub fn close_preserving_journal(self) -> Result<(), CheckpointError> {
        let ProfileOwnership::Leased(owner) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        let pinned = self.pin_private_database(owner)?;
        self.storage
            .connection
            .close()
            .map_err(|(_, error)| CheckpointError::Close(error.into()))?;
        owner.check_current().map_err(CheckpointError::Profile)?;
        pinned.check(owner)
    }

    /// Close a stopped private writer without creating a backup. Keep the
    /// lease until the WAL is fully checkpointed and the close is verified.
    pub fn close_private(self) -> Result<(), CheckpointError> {
        let ProfileOwnership::Leased(owner) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        let wal = self.check_private_database(owner)?.is_some();
        let db = &self.storage.connection;
        let checkpoint = checkpoint_before_close(db, owner, wal);
        if wal {
            // TRUNCATE can wait for readers. Check the names even if it timed
            // out, before the next process can mistake a lost pair for a clean stop.
            self.check_private_database(owner)?;
        }
        checkpoint.map_err(CheckpointError::Close)?;
        if wal {
            // SQLite removes sidecars by name on last close.
            db.set_db_config(DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE, false)
                .map_err(|error| CheckpointError::Close(error.into()))?;
            // Only a successful TRUNCATE permits SQLite to remove the pair.
            #[cfg(target_os = "linux")]
            if let Some(mut lease) = self.paused.and_then(WorkerSession::into_lease) {
                lease.wal = None;
            }
        }
        self.storage
            .connection
            .close()
            .map_err(|(_, error)| CheckpointError::Close(error.into()))?;
        if wal {
            verify_wal_close(owner).map_err(CheckpointError::Close)?;
        }
        owner.check_current().map_err(CheckpointError::Profile)?;
        self.recovery
            .check_database_identity(owner)
            .map_err(CheckpointError::Recovery)?;
        Ok(())
    }

    /// Abandon the selected private stage using the drained worker's original
    /// writer lease, approved file identity, backup destination and profile ID.
    pub fn begin_discard(&self, sequence: u64) -> Result<SettingsDiscard, CheckpointError> {
        self.discard_settings(sequence, DiscardRequest::Begin)
    }

    /// Continue a recorded discard. An intact private stage remains untouched.
    pub fn resume_discard(&self, sequence: u64) -> Result<SettingsDiscard, CheckpointError> {
        self.discard_settings(sequence, DiscardRequest::Resume)
    }

    fn discard_settings(
        &self,
        sequence: u64,
        request: DiscardRequest,
    ) -> Result<SettingsDiscard, CheckpointError> {
        let ProfileOwnership::Leased(writer) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        self.recovery
            .discard(writer, Some(&self.config), sequence, request)
    }

    /// Reserve the original configuration for this checked edit under the drained writer.
    /// Normal startup stays closed until platform recovery resolves the reservation.
    /// The host keeps legacy writers excluded and both private namespaces stable.
    pub fn reserve_settings_publication(
        &mut self,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<(), CheckpointError> {
        let ProfileOwnership::Leased(owner) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        owner.check_current().map_err(CheckpointError::Profile)?;
        self.recovery
            .reserve_publication(owner, &mut self.config, generation, save)
            .map_err(CheckpointError::Recovery)
    }

    /// Record approval for an actual configuration replacement under this drain.
    /// Windows records a separate live-volume candidate and the original NTFS
    /// rollback link. The original-only Windows reservation remains withdrawable
    /// through its existing API and cannot authorize a replacement.
    pub fn prepare_settings_publication(
        &mut self,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<(), CheckpointError> {
        #[cfg(target_os = "linux")]
        {
            self.reserve_settings_publication(generation, save)
        }
        #[cfg(windows)]
        {
            let ProfileOwnership::Leased(owner) = &self.profile else {
                return Err(CheckpointError::WriterLeaseRequired);
            };
            owner.check_current().map_err(CheckpointError::Profile)?;
            self.recovery
                .prepare_ntfs_application(owner, &mut self.config, generation, save)
                .map_err(CheckpointError::Recovery)
        }
    }

    /// Complete the recorded publication using this writer's original lock.
    /// The previous logical worker stays drained after replacement. The host must
    /// reopen the editor and start the new settings before resuming synchronization.
    pub fn complete_settings_publication(
        &self,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<recovery::AppliedSettings, CheckpointError> {
        let ProfileOwnership::Leased(owner) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        self.recovery
            .complete_publication(owner, sequence, approved)
    }

    /// Write a private copy of a prepared edit beside the last confirmed
    /// drained checkpoint. The caller keeps legacy writers excluded and owns
    /// the distinct, stable backup root (with a private inherited ACL on
    /// Windows). On error a reserved stage is left for independent inspection.
    /// Staging never changes the active configuration or its reservation.
    pub fn stage_settings(
        &mut self,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<VerifiedSettingsStage, CheckpointError> {
        let ProfileOwnership::Leased(writer) = &self.profile else {
            return Err(CheckpointError::WriterLeaseRequired);
        };
        writer.check_current().map_err(CheckpointError::Profile)?;
        let stage = self
            .recovery
            .stage_settings(writer.directory(), &mut self.config, generation, save)
            .map_err(CheckpointError::Recovery)?;
        writer.check_current().map_err(CheckpointError::Profile)?;
        Ok(stage)
    }
}

/// State of the source transaction when initialization returned an error.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SourceOutcome {
    /// The initializer had not started its write transaction.
    Unchanged,
    /// SQLite rolled back the reserved transaction successfully.
    RolledBack,
    /// The commit or rollback result requires inspection before another attempt.
    Uncertain,
}

#[derive(Debug, PartialEq, Eq)]
pub enum InitializationFailure {
    Backup(BackupError),
    Profile(ConfigFileError),
    Recovery(RecoveryError),
    Source(SnapshotError),
    Busy,
    Database,
    UnsafeJournal,
    SourceChanged,
    ReadOnly,
}

impl fmt::Display for InitializationFailure {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Backup(error) => error.fmt(out),
            Self::Profile(error) => error.fmt(out),
            Self::Recovery(error) => error.fmt(out),
            Self::Source(error) => error.fmt(out),
            Self::Busy => out.write_str("SQLite initialization was busy"),
            Self::Database => out.write_str("SQLite initialization failed"),
            Self::UnsafeJournal => out.write_str("the source journal requires separate admission"),
            Self::SourceChanged => {
                out.write_str("the database no longer matches its selected backup")
            }
            Self::ReadOnly => out.write_str("the source database opened read-only"),
        }
    }
}

/// A known published backup remains available even if the source commit fails.
/// An uncertain publication is reported by the backup error for the requested
/// sequence. Its reserved directory requires inspection before recovery.
#[derive(PartialEq, Eq)]
pub struct InitializationError {
    pub cause: InitializationFailure,
    pub backup_path: Option<PathBuf>,
    pub outcome: SourceOutcome,
}

impl fmt::Debug for InitializationError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.debug_struct("InitializationError")
            .field("cause", &self.cause)
            .field("backup_published", &self.backup_path.is_some())
            .field("outcome", &self.outcome)
            .finish()
    }
}

impl fmt::Display for InitializationError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{} (source {:?})", self.cause, self.outcome)
    }
}
impl std::error::Error for InitializationError {}

impl From<rusqlite::Error> for InitializationFailure {
    fn from(error: rusqlite::Error) -> Self {
        match error.sqlite_error_code() {
            Some(ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked) => Self::Busy,
            Some(ErrorCode::ReadOnly) => Self::ReadOnly,
            _ => Self::Database,
        }
    }
}

fn source_failure(error: BackupError) -> InitializationFailure {
    match error {
        BackupError::Source(cause) => InitializationFailure::Source(cause),
        BackupError::Busy => InitializationFailure::Busy,
        BackupError::UnsafeJournal => InitializationFailure::UnsafeJournal,
        other => InitializationFailure::Backup(other),
    }
}

fn before(cause: InitializationFailure) -> InitializationError {
    InitializationError {
        cause,
        backup_path: None,
        outcome: SourceOutcome::Unchanged,
    }
}

fn abort(
    tx: Transaction<'_>,
    cause: InitializationFailure,
    backup_path: Option<PathBuf>,
) -> InitializationError {
    // A failed COMMIT can leave the transaction active (e.g. an unrelated reader
    // in rollback mode). Observe the explicit rollback before closing the writer.
    let outcome = if !tx.is_autocommit() && tx.rollback().is_ok() {
        SourceOutcome::RolledBack
    } else {
        SourceOutcome::Uncertain
    };
    InitializationError {
        cause,
        backup_path,
        outcome,
    }
}

fn require_finalized_journal(source: &Path) -> Result<(), BackupError> {
    // On this admitted, single-database profile SQLite finalizes a rollback
    // journal by deleting it, truncating it, or zeroing the first 28 bytes.
    // Opening a writable connection against a hot journal could recover the
    // source before its state has been accepted and backed up.
    let path = backup::sidecar(source, "-journal");
    let mut file = match fs::File::open(path) {
        Ok(file) => file,
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(()),
        Err(_) => return Err(BackupError::UnsafeJournal),
    };
    let len = file
        .metadata()
        .map_err(|_| BackupError::UnsafeJournal)?
        .len()
        .min(28) as usize;
    let mut header = [0; 28];
    file.read_exact(&mut header[..len])
        .map_err(|_| BackupError::UnsafeJournal)?;
    if header != [0; 28] {
        return Err(BackupError::UnsafeJournal);
    }
    Ok(())
}

fn checkpoint_before_close(
    db: &Connection,
    owner: &PrivateProfileWriter,
    wal: bool,
) -> Result<(), BackupError> {
    let mode: String = db.query_one("PRAGMA main.journal_mode", [], |row| row.get(0))?;
    if (mode == "wal") != wal {
        return Err(BackupError::UnsafeJournal);
    }
    if !wal {
        return Ok(());
    }
    let path = owner.profile().logical_path().join("sync-state.db");
    backup::check_source_files(&path, true)?;
    let result: (i64, i64, i64) =
        db.query_one("PRAGMA main.wal_checkpoint(TRUNCATE)", [], |row| {
            Ok((row.get(0)?, row.get(1)?, row.get(2)?))
        })?;
    if result.0 != 0 {
        return Err(BackupError::Busy);
    }
    if result != (0, 0, 0) {
        return Err(BackupError::UnsafeJournal);
    }
    Ok(())
}

fn verify_wal_close(owner: &PrivateProfileWriter) -> Result<(), BackupError> {
    let path = owner.profile().logical_path().join("sync-state.db");
    #[cfg(target_os = "linux")]
    owner.directory().sync_entries()?;
    #[cfg(windows)]
    owner.sync_ntfs_names()?;
    if SourceJournal::detect(&path)? != SourceJournal::QuiescentWal {
        return Err(BackupError::UnsafeJournal);
    }
    Ok(())
}

pub(crate) fn open_writer(
    source: &Path,
    journal: SourceJournal,
) -> Result<Connection, InitializationFailure> {
    let flags = OpenFlags::SQLITE_OPEN_READ_WRITE
        | OpenFlags::SQLITE_OPEN_NOFOLLOW
        | OpenFlags::SQLITE_OPEN_PRIVATE_CACHE;
    let db = Connection::open_with_flags(source, flags)?;
    if db.is_readonly("main")? {
        return Err(InitializationFailure::ReadOnly);
    }
    db.set_db_config(DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE, true)?;
    db.busy_timeout(Duration::from_millis(100))?;
    db.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA main.synchronous=FULL")?;
    let sync: i64 = db.query_one("PRAGMA main.synchronous", [], |r| r.get(0))?;
    let mode: String = db.query_one("PRAGMA main.journal_mode", [], |r| r.get(0))?;
    let allowed = match journal {
        SourceJournal::Rollback => matches!(mode.as_str(), "delete" | "truncate" | "persist"),
        SourceJournal::Wal | SourceJournal::QuiescentWal => mode == "wal",
    };
    if !allowed || sync < 2 {
        return Err(InitializationFailure::UnsafeJournal);
    }
    Ok(db)
}

fn backup_reserved(
    tx: &Transaction<'_>,
    source: &Path,
    journal: SourceJournal,
    root: &Path,
    sequence: u64,
) -> Result<Initialization, InitializationFailure> {
    let version: i64 = tx.query_one("PRAGMA main.user_version", [], |r| r.get(0))?;
    let previous = inspect_catalog(tx, version).map_err(InitializationFailure::Source)?;
    let pin = match journal {
        SourceJournal::Rollback => PreMigrationBackup::open_rollback(source),
        SourceJournal::Wal => PreMigrationBackup::open(source),
        SourceJournal::QuiescentWal => return Err(InitializationFailure::UnsafeJournal),
    }
    .map_err(source_failure)?;
    if pin.layout() != previous {
        return Err(InitializationFailure::Source(
            SnapshotError::UnsupportedSchema,
        ));
    }
    let backup_path = pin
        .save(root, sequence)
        .map_err(InitializationFailure::Backup)?;
    Ok(Initialization {
        previous,
        backup_path,
    })
}

fn extend_schema(tx: &Transaction<'_>, layout: ExistingLayout) -> rusqlite::Result<()> {
    if !(layout.has_owned_albums && layout.has_timestamp_repairs && layout.has_account_status) {
        // Preserve the catalog's existing LF/CRLF convention in new definitions.
        let crlf: bool = tx.query_one(
            "SELECT instr(sql, char(13)||char(10)) <> 0 FROM main.sqlite_schema WHERE name='sync_entries'",
            [], |r| r.get(0),
        )?;
        let create_table = |definition: &'static str| {
            if crlf {
                tx.execute_batch(&definition.replace('\n', "\r\n"))
            } else {
                tx.execute_batch(definition)
            }
        };
        if !layout.has_owned_albums {
            create_table(v1_catalog::OWNED_ALBUMS)?;
        }
        if !layout.has_timestamp_repairs {
            create_table(v1_catalog::TIMESTAMP_REPAIRS)?;
        }
        if !layout.has_account_status {
            create_table(v1_catalog::ACCOUNT_STATUS)?;
            tx.execute(
                "INSERT INTO main.sync_account_status(account_scope, last_successful_sync_utc)
                 SELECT account_scope, MAX(last_synchronized_at_utc)
                 FROM main.sync_entries WHERE status = 0 GROUP BY account_scope",
                [],
            )?;
        }
    }
    if layout.user_version == 0 {
        tx.pragma_update(Some("main"), "user_version", 1)?;
    }
    Ok(())
}

/// Back up one admitted v0/v1 database and initialize its missing shipping tables.
///
/// The caller owns the private profile, all ancestor names and aliases, and the
/// established journal family throughout this call. For live WAL the caller admits a
/// WAL and SHM. For quiescent WAL the original owner has closed all connections
/// normally and both companions are absent. Windows requires single-link provenance for the database
/// and sidecars. The backup destination follows [`PinnedBackup::save`].
/// An application taking over a live profile must separately exclude old workers
/// and their re-entry. This storage operation holds a SQLite writer reservation.
/// A settings transaction entry in the database's parent blocks initialization,
/// including for callers that initialize the database without opening its YAML.
///
/// The writer opens the existing file with a private cache and FULL synchronous
/// mode. A pending rollback journal requires separate recovery. A fresh reader
/// backs up the committed view while the write reservation prevents a competing
/// SQLite commit. DDL and the optional transfer-history backfill commit together.
///
/// Every invocation requires a fresh backup sequence, including an already
/// complete v1 layout. Existing account history is preserved. After an error
/// retain any returned backup and inspect uncertain outcomes before retrying.
pub fn initialize_existing(
    source: &Path,
    journal: SourceJournal,
    private_backup_root: &Path,
    sequence: u64,
) -> Result<Initialization, InitializationError> {
    backup::ordinary_path(source)
        .map_err(source_failure)
        .map_err(before)?;
    let parent = source
        .parent()
        .ok_or_else(|| before(InitializationFailure::Source(SnapshotError::NotRegularFile)))?;
    let directory = ConfigDirectory::open(parent).map_err(|error| {
        if error == ConfigFileError::Io(io::ErrorKind::NotFound) {
            before(InitializationFailure::Source(SnapshotError::Unavailable))
        } else {
            before(InitializationFailure::Profile(error))
        }
    })?;
    initialize(
        &directory,
        None,
        source,
        journal,
        private_backup_root,
        sequence,
        |_| Ok(()),
    )
    .map(|(receipt, _)| receipt)
}

/// Seal and verify the original config and database together before initializing the database.
///
/// The caller exclusively controls the existing profile, its stable ancestor paths, aliases
/// and journal family, and prevents other engines from restarting through completion. Supply
/// an independently established profile identity and a fresh sequence in a private backup
/// root. The fixed shipping siblings are `config.yaml` and `sync-state.db`. See
/// [`recovery::verify_generation`] for generation verification and filesystem durability.
///
/// Supply the SHA-256 of the exact configuration bytes the caller approved, including
/// encoding markers and line endings. A mismatch returns before opening SQLite or
/// reserving the backup generation.
pub fn initialize_profile(
    profile_dir: &Path,
    journal: SourceJournal,
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    expected_config_sha256: [u8; 32],
) -> Result<Initialization, InitializationError> {
    initialize_profile_writer(
        profile_dir,
        journal,
        private_backup_root,
        sequence,
        profile_id,
        expected_config_sha256,
    )
    .map(|(receipt, _)| receipt)
}

/// Perform the same sealed migration as [`initialize_profile`] and keep its committed
/// connection for a subsequent worker. Keep the receipt independently of the worker
/// so the original recovery generation remains available if starting the thread fails.
/// The caller maintains exclusive ownership of the profile through worker shutdown.
pub fn initialize_profile_writer(
    profile_dir: &Path,
    journal: SourceJournal,
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    expected_config_sha256: [u8; 32],
) -> Result<(Initialization, InitializedWriter), InitializationError> {
    initialize_profile_session(
        profile_dir,
        journal,
        private_backup_root,
        sequence,
        profile_id,
        expected_config_sha256,
    )
    .map(|(receipt, profile)| (receipt, profile.storage))
}

/// Initialize the same profile as [`initialize_profile_writer`] and retain its
/// original private recovery root for subsequent backups of the drained worker.
pub fn initialize_profile_session(
    profile_dir: &Path,
    journal: SourceJournal,
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    expected_config_sha256: [u8; 32],
) -> Result<(Initialization, ProfileStorage<InitializedWriter>), InitializationError> {
    let profile = recovery::profile_directory(profile_dir)
        .map_err(|error| before(InitializationFailure::Recovery(error)))?;
    initialize_selected_profile(
        ProfileOwnership::External(profile),
        None,
        journal,
        private_backup_root,
        sequence,
        profile_id,
        ConfigApproval::Digest(expected_config_sha256),
    )
}

impl PrivateProfileWriter {
    /// Classify the existing database of this leased profile without opening
    /// a SQLite writer. A rollback journal is admitted by `initialize_storage`
    /// only after checking the selected configuration and the original files.
    /// As for `SourceJournal::detect`, call before opening SQLite connections.
    pub fn detect_storage_journal(&mut self) -> Result<SourceJournal, BackupError> {
        #[cfg(target_os = "linux")]
        self.reconcile_displaced_wal()?;
        self.interrupted_journal = None;
        self.check_current()
            .map_err(|_| BackupError::PrivateRootRequired)?;
        let source = self.profile().logical_path().join("sync-state.db");
        let journal = SourceJournal::observe_files(&source)?;
        match require_finalized_journal(&source) {
            Ok(()) => (),
            Err(BackupError::UnsafeJournal) if journal == SourceJournal::Rollback => {
                // This profile already requires inspection unless the additional
                // reads positively identify an interrupted single-database journal.
                self.interrupted_journal = Some(
                    unfinished_journal::Interrupted::inspect(self.directory())
                        .map_err(|_| BackupError::UnsafeJournal)?,
                );
            }
            Err(cause) => return Err(cause),
        }
        Ok(journal)
    }

    /// Start on the exact directory protected by this lease. Bind the YAML
    /// selected for recovery to the held file used to derive the worker account.
    /// The returned storage owns the lease through worker shutdown and backup.
    /// Close all SQLite connections to this profile in this process first.
    pub fn initialize_storage(
        mut self,
        original: &ActiveConfigFile,
        journal: SourceJournal,
        private_backup_root: &Path,
        sequence: u64,
        profile_id: [u8; 32],
    ) -> Result<(Initialization, ProfileStorage<InitializedWriter>), InitializationError> {
        self.check_current()
            .map_err(|error| before(InitializationFailure::Profile(error)))?;
        let interrupted = self.interrupted_journal.take();
        initialize_selected_profile(
            ProfileOwnership::Leased(std::sync::Arc::new(self)),
            interrupted,
            journal,
            private_backup_root,
            sequence,
            profile_id,
            ConfigApproval::Held(original),
        )
    }
}

enum ConfigApproval<'a> {
    Digest([u8; 32]),
    Held(&'a ActiveConfigFile),
}

fn initialize_selected_profile(
    ownership: ProfileOwnership,
    unfinished: Option<unfinished_journal::Interrupted>,
    journal: SourceJournal,
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approval: ConfigApproval<'_>,
) -> Result<(Initialization, ProfileStorage<InitializedWriter>), InitializationError> {
    let profile = ownership.selection();
    #[cfg(target_os = "linux")]
    if let ProfileOwnership::Leased(writer) = &ownership {
        writer
            .reconcile_displaced_wal()
            .map_err(|_| before(InitializationFailure::UnsafeJournal))?;
    }
    require_settings_transaction_absent(profile.directory())
        .map_err(|error| before(InitializationFailure::Profile(error)))?;
    if journal == SourceJournal::Wal && matches!(ownership, ProfileOwnership::Leased(_)) {
        committed_wal::verify(profile.directory())
            .map_err(source_failure)
            .map_err(before)?;
    }
    let recovery = RecoveryDestination::open(private_backup_root, profile_id)
        .map_err(|error| before(InitializationFailure::Recovery(error)))?;
    #[cfg(windows)]
    recovery
        .preflight_backup_namespace()
        .map_err(|error| before(InitializationFailure::Recovery(error)))?;
    let digest = match approval {
        ConfigApproval::Digest(digest) => digest,
        ConfigApproval::Held(original) => original.original_sha256(),
    };
    let mut config = recovery::admit_config(profile.directory(), digest)
        .map_err(|error| before(InitializationFailure::Recovery(error)))?;
    if let ConfigApproval::Held(original) = approval
        && !config.matches_editor(original)
    {
        return Err(before(InitializationFailure::Profile(
            ConfigFileError::EntryChanged,
        )));
    }
    let recovery = {
        let mut bound = recovery;
        bound.bind_publication_database(profile.directory());
        bound
    };
    let mut seal = |result: &Initialization, unpublished: &mut recovery::UnpublishedMembers| {
        recovery::seal(
            private_backup_root,
            sequence,
            profile_id,
            result.previous,
            &result.backup_path,
            &mut config,
            unpublished,
        )
        .map(|_| ())
    };
    let (receipt, mut writer) = match unfinished {
        Some(files) if files.published => {
            if journal != SourceJournal::Rollback {
                return Err(before(InitializationFailure::UnsafeJournal));
            }
            let ProfileOwnership::Leased(writer) = &ownership else {
                return Err(before(InitializationFailure::UnsafeJournal));
            };
            hot_journal::initialize(writer, files, private_backup_root, sequence, seal)?
        }
        other => initialize(
            profile,
            other,
            &profile.logical_path().join("sync-state.db"),
            journal,
            private_backup_root,
            sequence,
            |result| seal(result, &mut None),
        )?,
    };
    // SQLite keeps both files open from initialization through handoff. Bind
    // their identities here, before returning control to the caller. Report a
    // selection failure at start so the caller still gets the committed receipt.
    let wal_pair = (journal != SourceJournal::Rollback
        && matches!(ownership, ProfileOwnership::Leased(_)))
    .then(|| WalSelection::observe(profile.directory()));
    if let ProfileOwnership::Leased(owner) = &ownership {
        #[cfg(target_os = "linux")]
        let lease = WorkerLease {
            owner: owner.clone(),
            wal: wal_pair
                .as_ref()
                .and_then(|pair| pair.as_ref().ok())
                .map(|pair| pair.original.clone()),
        };
        #[cfg(windows)]
        let lease = owner.clone();
        writer.lease = Some(lease);
    }
    Ok((
        receipt,
        ProfileStorage {
            storage: writer,
            profile: ownership,
            wal_pair,
            recovery,
            config,
            paused: None,
        },
    ))
}

fn initialize(
    profile: &ConfigDirectory,
    unfinished: Option<unfinished_journal::Interrupted>,
    source: &Path,
    journal: SourceJournal,
    private_backup_root: &Path,
    sequence: u64,
    seal_generation: impl FnOnce(&Initialization) -> Result<(), RecoveryError>,
) -> Result<(Initialization, InitializedWriter), InitializationError> {
    recovery::require_current_settings_profile(profile)
        .map_err(|error| before(InitializationFailure::Profile(error)))?;
    backup::check_source_files(source, journal == SourceJournal::Wal)
        .map_err(source_failure)
        .map_err(before)?;
    if let Some(unfinished) = &unfinished {
        if journal != SourceJournal::Rollback {
            return Err(before(InitializationFailure::UnsafeJournal));
        }
        unfinished
            .check(profile.directory())
            .map_err(source_failure)
            .map_err(before)?;
    } else {
        require_finalized_journal(source)
            .map_err(source_failure)
            .map_err(before)?;
    }
    if journal == SourceJournal::QuiescentWal {
        return stopped_wal::initialize(
            profile,
            source,
            private_backup_root,
            sequence,
            seal_generation,
        );
    }
    // Inspect through a read-only connection before opening a writer. Keep its
    // read transaction until reservation, then obtain a fresh view under the
    // reservation because WAL writers could have committed since this first read.
    let (preflight, version) = PinnedBackup::read_view(source, journal == SourceJournal::Wal)
        .map_err(source_failure)
        .map_err(before)?;
    if !matches!(version, 0 | 1) {
        return Err(before(InitializationFailure::Source(
            SnapshotError::UnsupportedVersion(version),
        )));
    }
    if let Some(unfinished) = &unfinished {
        // This read-only connection has the original pager's SHARED lock.
        // Validate its complete catalog and data before asking for write access.
        crate::pre_migration::inspect_existing(&preflight, version)
            .map_err(|e| before(InitializationFailure::Source(e)))?;
        unfinished
            .check(profile.directory())
            .map_err(source_failure)
            .map_err(before)?;
    }
    let mut writer = open_writer(source, journal).map_err(before)?;
    let tx = writer
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(InitializationFailure::from)
        .map_err(before)?;
    if let Some(unfinished) = unfinished
        && let Err(error) = unfinished.check(profile.directory())
    {
        return Err(abort(tx, source_failure(error), None));
    }
    drop(preflight);
    if let Err(error) = recovery::require_current_settings_profile(profile) {
        return Err(abort(tx, InitializationFailure::Profile(error), None));
    }
    let result = match backup_reserved(&tx, source, journal, private_backup_root, sequence) {
        Ok(result) => result,
        Err(cause) => return Err(abort(tx, cause, None)),
    };
    if let Err(error) = seal_generation(&result) {
        return Err(abort(
            tx,
            InitializationFailure::Recovery(error),
            Some(result.backup_path),
        ));
    }
    commit_layout(tx, &result)?;
    Ok((result, InitializedWriter::new(writer)))
}

fn commit_layout(tx: Transaction<'_>, result: &Initialization) -> Result<(), InitializationError> {
    // Keep the transaction object through COMMIT errors to check the rollback.
    if let Err(error) =
        extend_schema(&tx, result.previous).and_then(|()| tx.execute_batch("COMMIT"))
    {
        return Err(abort(tx, error.into(), Some(result.backup_path.clone())));
    }
    drop(tx);
    Ok(())
}
