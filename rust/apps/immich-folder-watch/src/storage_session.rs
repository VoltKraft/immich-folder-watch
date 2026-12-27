//! Start the sync worker's storage on an exclusively controlled private profile.
pub use ifw_persistence::worker::UtcTicks;
use ifw_persistence::{
    account_history::HistoryError,
    config_file::{ActiveConfigFile, ConfigDirectory, ConfigFileError, PrivateProfileWriter},
    config_yaml::{AccountScopeError, LegacyTextProfile, PreparedConfigSave},
    initialization::{
        ContinueFailure, Initialization, InitializationError, InitializedWriter, ProfileStorage,
        SourceJournal,
    },
    recovery::{CheckpointError, SettingsDiscard, VerifiedGeneration, VerifiedSettingsStage},
    worker::{
        AlbumSession, MappingSource, Receipt, ReceiptError, ShutdownError, StorageHandle,
        StorageShutdown, StorageWorker, SubmitError,
    },
};
use std::{fmt, io, path::Path};

/// Inputs established by the host before opening an existing profile. The SHA-256
/// covers the approved on-disk YAML bytes, including any encoding marker.
pub struct StartupProfile<'a> {
    pub directory: &'a Path,
    pub backup_root: &'a Path,
    pub journal: SourceJournal,
    pub sequence: u64,
    pub profile_id: [u8; 32],
    pub approved_config_sha256: [u8; 32],
    pub text_profile: LegacyTextProfile,
}

#[derive(Debug)]
pub enum WorkerStartFailure {
    Thread(io::ErrorKind),
    Submit(SubmitError),
    Operation(ReceiptError),
}

impl fmt::Display for WorkerStartFailure {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Thread(kind) => write!(f, "could not start the SQLite worker ({kind})"),
            Self::Submit(error) => error.fmt(f),
            Self::Operation(error) => error.fmt(f),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StartupStage {
    StartThread,
    RevokeAlbums,
    ReadAccountHistory,
    ExpireTombstones,
}

/// After initialization committed, callers retain its backup and the precise
/// failing stage. Earlier successful startup operations are already durable.
pub enum StorageStartError {
    Profile(ConfigFileError),
    ConfigApprovalMismatch,
    Account(AccountScopeError),
    Initialize(InitializationError),
    AfterCommit {
        initialization: Initialization,
        stage: StartupStage,
        cause: WorkerStartFailure,
    },
}

impl fmt::Display for StorageStartError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Profile(error) => error.fmt(f),
            Self::ConfigApprovalMismatch => {
                f.write_str("the configuration differs from the approved bytes")
            }
            Self::Account(error) => error.fmt(f),
            Self::Initialize(error) => error.fmt(f),
            Self::AfterCommit { stage, cause, .. } => write!(
                f,
                "storage startup failed at {stage:?} after initialization committed ({cause})"
            ),
        }
    }
}

impl fmt::Debug for StorageStartError {
    // Keep recovery paths and user data out of diagnostics.
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}

impl std::error::Error for StorageStartError {}

fn receive<T>(submitted: Result<Receipt<T>, SubmitError>) -> Result<T, WorkerStartFailure> {
    submitted
        .map_err(WorkerStartFailure::Submit)?
        .wait()
        .map_err(WorkerStartFailure::Operation)
}

/// Own the initialized connection and the writer lock until all accepted jobs
/// drain. A repair callback can release its own session. The worker then closes
/// the connection and releases the lease after the remaining accepted work.
pub struct StorageSession {
    worker: ProfileStorage<StorageWorker>,
    session: ActiveSession,
}

struct ActiveSession {
    journal: SourceJournal,
    account_scope: String,
    text_profile: LegacyTextProfile,
    initialization: Initialization,
    albums: AlbumSession,
    expired_tombstones: usize,
}

/// Accepted jobs have finished. The original connection closes before the
/// profile writer lease is released, including when the caller drops this value.
pub struct QuiescedStorage {
    worker: ProfileStorage<StorageShutdown>,
    session: ActiveSession,
}

/// A restart refusal leaves the saved settings and its rollback generation in place.
#[derive(Debug)]
pub enum RestartSettingsError {
    Publication(CheckpointError),
    Startup(StorageStartError),
}

impl fmt::Display for RestartSettingsError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Publication(e) => e.fmt(f),
            Self::Startup(e) => e.fmt(f),
        }
    }
}

impl std::error::Error for RestartSettingsError {}

impl QuiescedStorage {
    /// Start a new logical worker from the published YAML while retaining this
    /// drain's original profile lock. Use a fresh sequence for the normal startup
    /// backup. Failure closes the drained session and leaves the saved settings
    /// and their rollback generation available for inspection or a later startup.
    pub fn restart_after_publication(
        self,
        applied: &ifw_persistence::recovery::AppliedSettings,
        fresh_sequence: u64,
        mut report_last_sync: impl FnMut(Option<UtcTicks>),
        now: impl FnOnce() -> UtcTicks,
    ) -> Result<StorageSession, RestartSettingsError> {
        let restart = self
            .worker
            .close_for_published_restart(applied)
            .map_err(RestartSettingsError::Publication)?;
        let (file, account) = StorageSession::read_starting_account(
            restart.writer(),
            self.session.text_profile,
            applied.config.sha256,
            &mut report_last_sync,
        )
        .map_err(RestartSettingsError::Startup)?;
        let initialized = restart
            .initialize(&file, self.session.journal, fresh_sequence)
            .map_err(|e| RestartSettingsError::Startup(StorageStartError::Initialize(e)))?;
        StorageSession::start_initialized(
            initialized,
            None,
            account,
            self.session.text_profile,
            self.session.journal,
            report_last_sync,
            now,
        )
        .map_err(RestartSettingsError::Startup)
    }

    /// Continue the existing storage session after this drain's private proposals
    /// have been discarded. Keeps the same approved account, initialized connection
    /// and writer lease. No startup side effects or status callbacks are repeated.
    /// The host maintains legacy exclusion and the original source-directory
    /// identities throughout the pause. After a host stop or lost source
    /// continuity, use normal startup to revoke stale album ownership instead.
    /// A failure returns the still-drained owner for explicit inspection or retry.
    pub fn continue_after_discard(
        self,
        sequence: u64,
    ) -> Result<StorageSession, Box<ContinueFailure<Self>>> {
        match self.worker.continue_after_discard(sequence) {
            Ok(worker) => Ok(StorageSession {
                worker,
                session: self.session,
            }),
            Err(failure) => Err(Box::new(ContinueFailure {
                drained: Self {
                    worker: failure.drained,
                    session: self.session,
                },
                cause: failure.cause,
            })),
        }
    }

    pub fn failed_writes(&self) -> u64 {
        self.worker.failed_writes()
    }

    /// Confirm the drained writer still owns the directory and configuration selected by the caller.
    pub fn check_editor(
        &self,
        directory: &ConfigDirectory,
        config: &ActiveConfigFile,
    ) -> Result<(), ConfigFileError> {
        self.worker.check_editor(directory, config)
    }

    /// Back up the committed database and original YAML under the worker's
    /// existing ownership. Callers can inspect failed writes before proceeding.
    pub fn backup(&mut self, sequence: u64) -> Result<VerifiedGeneration, CheckpointError> {
        self.worker.backup(sequence)
    }

    /// Seal and close a terminal checkpoint under the original writer lease.
    pub fn final_checkpoint(self, sequence: u64) -> Result<VerifiedGeneration, CheckpointError> {
        self.worker.final_checkpoint(sequence)
    }

    /// Verify the original files on ordinary shutdown. Linux hands the live
    /// WAL to the next reader. Windows must also finish the volatile index.
    pub fn close_private(self) -> Result<(), CheckpointError> {
        #[cfg(target_os = "linux")]
        {
            self.worker.close_preserving_journal()
        }
        #[cfg(windows)]
        {
            self.worker.close_private()
        }
    }

    pub(super) fn stage_settings(
        &mut self,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<VerifiedSettingsStage, CheckpointError> {
        self.worker.stage_settings(generation, save)
    }

    #[cfg(windows)]
    pub(super) fn reserve_original(
        &mut self,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<(), CheckpointError> {
        self.worker.reserve_settings_publication(generation, save)
    }

    pub(super) fn publish_settings(
        &mut self,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<ifw_persistence::recovery::AppliedSettings, CheckpointError> {
        self.worker.prepare_settings_publication(generation, save)?;
        self.worker
            .complete_settings_publication(generation.sequence, save.proposed_sha256())
    }

    /// Apply an explicit discard decision to the private proposal at this
    /// sequence while the original storage connection is drained.
    pub fn begin_discard(&self, sequence: u64) -> Result<SettingsDiscard, CheckpointError> {
        self.worker.begin_discard(sequence)
    }

    /// Resume a recorded discard. An untouched proposal returns NotStarted.
    pub fn resume_discard(&self, sequence: u64) -> Result<SettingsDiscard, CheckpointError> {
        self.worker.resume_discard(sequence)
    }
}

impl StorageSession {
    /// Run off the UI thread on a private profile with stable paths, aliases,
    /// backup root and journal family. The host has excluded legacy writers for
    /// the session's lifetime. Cooperating Rust writers contend on writer.lock.
    /// On Windows the host also supplies a private inherited ACL.
    ///
    /// The status callback belongs to this run. It first clears the previous
    /// account's time and later receives the restored clock. Sample UTC at the
    /// point of expiry. Watchers and reconciliation can start after success.
    pub fn start(
        profile: StartupProfile<'_>,
        report_last_sync: impl FnMut(Option<UtcTicks>),
        now: impl FnOnce() -> UtcTicks,
    ) -> Result<Self, StorageStartError> {
        let lease =
            PrivateProfileWriter::acquire(profile.directory).map_err(StorageStartError::Profile)?;
        Self::start_with_writer(profile, lease, report_last_sync, now)
    }

    /// Start with the host's existing private writer lease. The selected profile
    /// must identify the held directory, its original lock must still be current,
    /// and a pending settings transaction requires recovery before startup.
    /// These checks precede configuration loading, callbacks and database access.
    /// Success transfers ownership to the worker. An error releases the lease.
    /// The host maintains the same private paths and legacy exclusion as for [`Self::start`].
    pub fn start_with_writer(
        profile: StartupProfile<'_>,
        lease: PrivateProfileWriter,
        report_last_sync: impl FnMut(Option<UtcTicks>),
        now: impl FnOnce() -> UtcTicks,
    ) -> Result<Self, StorageStartError> {
        Self::start_for_watcher(profile, lease, None, report_last_sync, now)
    }

    /// The ordinary watcher can retain expired mappings whose original name is
    /// still occupied in a configured named mirror after an older interrupted move.
    pub fn start_for_watcher(
        profile: StartupProfile<'_>,
        lease: PrivateProfileWriter,
        retain: Option<ifw_persistence::worker::RetainTombstone>,
        mut report_last_sync: impl FnMut(Option<UtcTicks>),
        now: impl FnOnce() -> UtcTicks,
    ) -> Result<Self, StorageStartError> {
        lease
            .check_directory(profile.directory)
            .map_err(StorageStartError::Profile)?;
        lease.check_current().map_err(StorageStartError::Profile)?;
        let (file, account) = Self::read_starting_account(
            &lease,
            profile.text_profile,
            profile.approved_config_sha256,
            &mut report_last_sync,
        )?;
        let initialized = lease
            .initialize_storage(
                &file,
                profile.journal,
                profile.backup_root,
                profile.sequence,
                profile.profile_id,
            )
            .map_err(StorageStartError::Initialize)?;

        Self::start_initialized(
            initialized,
            retain,
            account,
            profile.text_profile,
            profile.journal,
            report_last_sync,
            now,
        )
    }

    fn read_starting_account(
        lease: &PrivateProfileWriter,
        text_profile: LegacyTextProfile,
        approved_config_sha256: [u8; 32],
        report_last_sync: &mut impl FnMut(Option<UtcTicks>),
    ) -> Result<(ActiveConfigFile, String), StorageStartError> {
        let (mut file, config) = ActiveConfigFile::open(lease.directory(), text_profile)
            .map_err(StorageStartError::Profile)?;
        if config.original_sha256() != approved_config_sha256 {
            return Err(StorageStartError::ConfigApprovalMismatch);
        }
        let account = config
            .sync_account_scope()
            .map_err(StorageStartError::Account)?;
        drop(config);
        report_last_sync(None);
        file.recheck_original()
            .map_err(StorageStartError::Profile)?;
        lease.check_current().map_err(StorageStartError::Profile)?;
        Ok((file, account))
    }

    fn start_initialized(
        (initialization, writer): (Initialization, ProfileStorage<InitializedWriter>),
        retain: Option<ifw_persistence::worker::RetainTombstone>,
        account: String,
        text_profile: LegacyTextProfile,
        journal: SourceJournal,
        mut report_last_sync: impl FnMut(Option<UtcTicks>),
        now: impl FnOnce() -> UtcTicks,
    ) -> Result<Self, StorageStartError> {
        let startup = || {
            let worker = writer.start().map_err(|e| {
                (
                    StartupStage::StartThread,
                    WorkerStartFailure::Thread(e.kind()),
                )
            })?;
            let handle = worker.handle();
            let albums = receive(handle.try_begin_album_session(account.clone(), text_profile))
                .map_err(|e| (StartupStage::RevokeAlbums, e))?;
            let last_sync = receive(handle.try_get_last_successful_sync(account.clone()))
                .map_err(|e| (StartupStage::ReadAccountHistory, e))?;
            report_last_sync(last_sync);
            let cutoff = now();
            let expired = receive(match retain {
                Some(retain) => handle.try_expire_for_watcher(cutoff, retain),
                None => handle.try_delete_expired_tombstones(cutoff),
            })
            .map_err(|e| (StartupStage::ExpireTombstones, e))?;
            Ok((worker, albums, expired))
        };
        match startup() {
            Ok((worker, albums, expired_tombstones)) => Ok(Self {
                worker,
                session: ActiveSession {
                    account_scope: account,
                    text_profile,
                    journal,
                    initialization,
                    albums,
                    expired_tombstones,
                },
            }),
            Err((stage, cause)) => Err(StorageStartError::AfterCommit {
                initialization,
                stage,
                cause,
            }),
        }
    }

    pub fn initialization(&self) -> &Initialization {
        &self.session.initialization
    }

    pub fn account_scope(&self) -> &str {
        &self.session.account_scope
    }

    pub fn revoked_albums(&self) -> usize {
        self.session.albums.revoked()
    }

    /// The ownership session created by the committed startup revocation.
    pub fn albums(&self) -> &AlbumSession {
        &self.session.albums
    }

    pub fn expired_tombstones(&self) -> usize {
        self.session.expired_tombstones
    }

    pub fn handle(&self) -> StorageHandle {
        self.worker.handle()
    }

    pub(crate) fn text_profile(&self) -> LegacyTextProfile {
        self.session.text_profile
    }

    /// Resolve a configured source for a database query using this session's
    /// approved account, original text profile and configuration directory.
    /// On Windows, rooted paths without a drive and drive-relative paths
    /// require the shipping process's current drive or per-drive directory.
    /// The resulting identity grants no filesystem access.
    pub fn mapping_source(&self, configured_source: &str) -> Result<MappingSource, HistoryError> {
        let source = configured_source.trim();
        #[cfg(windows)]
        {
            let path = Path::new(source);
            if !path.is_absolute()
                && (path.has_root()
                    || matches!(
                        path.components().next(),
                        Some(std::path::Component::Prefix(_))
                    ))
            {
                return Err(HistoryError::UnresolvedMappingKey);
            }
        }
        MappingSource::new(
            &self.session.account_scope,
            source,
            self.worker.profile_path(),
            self.session.text_profile,
        )
    }

    /// Stop admission and join the worker while retaining ownership for a backup.
    pub fn quiesce(self) -> Result<QuiescedStorage, ShutdownError> {
        Ok(QuiescedStorage {
            worker: self.worker.quiesce()?,
            session: self.session,
        })
    }

    /// Stop admission and drain the worker. Close its connection before releasing
    /// the private writer lock. Return its count of failed write operations.
    /// A call from inside the worker's own repair callback closes admission and
    /// returns [`ShutdownError::CalledFromWorker`] while the thread finishes draining.
    pub fn shutdown(self) -> Result<u64, ShutdownError> {
        Ok(self.quiesce()?.failed_writes())
    }
}

#[cfg(test)]
mod published_restart_tests;
