//! A bounded SQLite worker for sync history on an already admitted profile.
mod albums;
mod repair_write;
pub use albums::AlbumSession;

use crate::SyncEntry;
use crate::account_history::{HistoryError, get_last_successful_sync, record_successful_sync};
use crate::config_yaml::LegacyTextProfile;
use crate::initialization::WorkerLease;
pub use crate::mapping::{MappingPathMode, MappingWrite};
pub use crate::mapping_read::{
    MappingFile, MappingReadBudget, MappingSource, SourceCursor, SourcePage,
    SynchronizedPathCursor, SynchronizedPathPage, SynchronizedPathView,
};
use crate::repair_model::{ValidatedEntry, ValidatedRepair};
use ifw_legacy::timestamp::LocalClockTicks;
pub use ifw_legacy::timestamp::UtcTicks;
use rusqlite::Connection;
use std::path::PathBuf;
use std::{
    error::Error,
    fmt, io,
    sync::{
        Arc, Mutex, TryLockError,
        mpsc::{self, Receiver, SyncSender, TrySendError},
    },
    thread::{self, JoinHandle},
};

/// Maximum waiting jobs, in addition to the one currently executing on SQLite.
pub const QUEUE_CAPACITY: usize = 16;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SubmitError {
    /// The queue is full or another caller is submitting or closing admission.
    Busy,
    Stopped,
}

impl fmt::Display for SubmitError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::Busy => "SQLite worker admission is busy",
            Self::Stopped => "SQLite worker admission has closed",
        })
    }
}
impl Error for SubmitError {}

#[derive(Debug, PartialEq, Eq)]
pub enum ReceiptError {
    History(HistoryError),
    /// The worker exited before it could deliver the operation's outcome.
    WorkerStopped,
}

impl fmt::Display for ReceiptError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::History(error) => error.fmt(f),
            Self::WorkerStopped => f.write_str("SQLite worker stopped before delivering a result"),
        }
    }
}
impl Error for ReceiptError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::History(error) => Some(error),
            Self::WorkerStopped => None,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ShutdownError {
    ThreadPanicked,
    /// Admission is closed. This callback's own thread will drain after it returns.
    CalledFromWorker,
}

impl fmt::Display for ShutdownError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::ThreadPanicked => "SQLite worker panicked before returning its connection",
            Self::CalledFromWorker => "the SQLite worker cannot join its own callback",
        })
    }
}
impl Error for ShutdownError {}

/// One accepted job's result. Dropping this receipt leaves the job queued or running.
#[derive(Debug)]
pub struct Receipt<T>(Receiver<Result<T, HistoryError>>);

impl<T> Receipt<T> {
    /// Wait off the UI thread. A successful write result follows its SQLite commit.
    pub fn wait(self) -> Result<T, ReceiptError> {
        self.0
            .recv()
            .map_err(|_| ReceiptError::WorkerStopped)?
            .map_err(ReceiptError::History)
    }
}

type Reply<T> = SyncSender<Result<T, HistoryError>>;

/// Called only for expired named-album mappings, with database labels that grant no path access.
pub type RetainTombstone = Box<dyn FnMut(&SyncEntry) -> bool + Send>;

type LocalOffset = Box<dyn Fn(LocalClockTicks) -> Option<i16> + Send>;

enum Job {
    Get(String, Reply<Option<UtcTicks>>),
    GetSource(MappingSource, MappingReadBudget, Reply<Vec<SyncEntry>>),
    GetSourcePage(MappingSource, Option<SourceCursor>, Reply<SourcePage>),
    GetSynchronizedPaths(
        MappingSource,
        Option<SynchronizedPathCursor>,
        Reply<SynchronizedPathPage>,
    ),
    GetRepairs(
        MappingSource,
        MappingReadBudget,
        Option<PathBuf>,
        LocalOffset,
        Reply<Vec<ValidatedRepair>>,
    ),
    GetMapping(
        MappingFile,
        MappingReadBudget,
        bool,
        Reply<Option<SyncEntry>>,
    ),
    Record(String, UtcTicks, Reply<()>),
    ExpireTombstones(UtcTicks, Option<RetainTombstone>, Reply<usize>),
    RevokeAlbums(String, Reply<usize>),
    Albums(Box<albums::Job>),
    UpsertMapping(
        MappingWrite,
        Option<Box<SyncEntry>>,
        Option<crate::mapping::AlbumPublication>,
        Reply<()>,
    ),
    UpdateSharedUpload(
        Vec<SyncEntry>,
        Vec<MappingFile>,
        MappingWrite,
        LegacyTextProfile,
        Reply<()>,
    ),
    MoveMappings(
        Vec<(ValidatedEntry, ValidatedEntry)>,
        Option<crate::mapping::MovePublication>,
        Reply<()>,
    ),
    DeleteMapping(MappingFile, Option<SynchronizedPathView>, Reply<bool>),
    WriteRepair(Box<repair_write::Write>, Reply<()>),
}

/// A cloneable submission handle. All handles share the same admission state.
#[derive(Clone, Debug)]
pub struct StorageHandle {
    // Keep the only sender in this slot. Removing it closes the job stream
    // even when an application retains submission handles through shutdown.
    queue: Arc<Mutex<Option<SyncSender<Job>>>>,
}

impl StorageHandle {
    /// Revoke the stopped worker's album ownership in this exact account across all
    /// sources. Wait for the commit before reading its previous completion at startup.
    pub fn try_revoke_album_ownership(
        &self,
        account_scope: String,
    ) -> Result<Receipt<usize>, SubmitError> {
        self.try_submit(|reply| Job::RevokeAlbums(account_scope, reply))
    }

    /// Submit a read without waiting for a queue slot or a database lock.
    pub fn try_get_last_successful_sync(
        &self,
        account_scope: String,
    ) -> Result<Receipt<Option<UtcTicks>>, SubmitError> {
        self.try_submit(|reply| Job::Get(account_scope, reply))
    }

    /// Submit a durable completion. The returned receipt reports any storage failure.
    pub fn try_record_successful_sync(
        &self,
        account_scope: String,
        completed: UtcTicks,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| Job::Record(account_scope, completed, reply))
    }

    /// Expire stored tombstones in every account and source through the given
    /// inclusive UTC cutoff. The receipt reports the count after commit.
    pub fn try_delete_expired_tombstones(
        &self,
        now: UtcTicks,
    ) -> Result<Receipt<usize>, SubmitError> {
        self.try_submit(|reply| Job::ExpireTombstones(now, None, reply))
    }

    /// Keep a potentially interrupted named-album removal until the watcher can inspect it.
    pub fn try_expire_for_watcher(
        &self,
        now: UtcTicks,
        retain: RetainTombstone,
    ) -> Result<Receipt<usize>, SubmitError> {
        self.try_submit(|reply| Job::ExpireTombstones(now, Some(retain), reply))
    }

    /// Insert or update one validated synchronization mapping. Every transfer,
    /// metadata change or tombstone preserves the account's completion clock.
    pub fn try_upsert_mapping(&self, entry: ValidatedEntry) -> Result<Receipt<()>, SubmitError> {
        self.try_write_mapping(MappingWrite::MappingOnly(entry))
    }

    /// Atomically save the selected mapping and, for a completed transfer, its
    /// timestamp as the account's latest successful sync if it advances the clock.
    pub fn try_write_mapping(&self, update: MappingWrite) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| Job::UpsertMapping(update, None, None, reply))
    }

    /// Update the selected mapping only if its full original row still matches
    /// inside the SQLite write transaction. Preserve the account transfer clock.
    pub fn try_replace_mapping(
        &self,
        expected: SyncEntry,
        replacement: ValidatedEntry,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| {
            Job::UpsertMapping(
                MappingWrite::MappingOnly(replacement),
                Some(Box::new(expected)),
                None,
                reply,
            )
        })
    }

    /// Publish a local filesystem change while the exact expected mapping is held
    /// under a write reservation. A failed publication rolls back the replacement.
    pub fn try_replace_mapping_with_move(
        &self,
        expected: SyncEntry,
        replacement: ValidatedEntry,
        publish: impl FnOnce() -> Result<(), safe_fs::PublishError> + Send + 'static,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| {
            Job::UpsertMapping(
                MappingWrite::MappingOnly(replacement),
                Some(Box::new(expected)),
                Some(Box::new(publish)),
                reply,
            )
        })
    }

    /// Record one upload after verifying existing and absent overlapping mappings.
    /// The first expected row owns the transfer. Recheck all original rows in the
    /// same transaction and preserve secondary album labels, row IDs and journals.
    pub fn try_update_shared_upload(
        &self,
        expected: Vec<SyncEntry>,
        absent: Vec<MappingFile>,
        transferred: ValidatedEntry,
        profile: LegacyTextProfile,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_write_shared_upload(
            expected,
            absent,
            MappingWrite::MappingOnly(transferred),
            profile,
        )
    }

    /// Verify the overlapping source mappings and commit their update and any
    /// successful transfer time together. A stale selection rolls back both.
    pub fn try_write_shared_upload(
        &self,
        expected: Vec<SyncEntry>,
        absent: Vec<MappingFile>,
        update: MappingWrite,
        profile: LegacyTextProfile,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| Job::UpdateSharedUpload(expected, absent, update, profile, reply))
    }

    /// Move the exact synchronized mapping to a vacant name in the same source
    /// while retaining its rowid, transfer history and unrelated memberships.
    pub fn try_move_mapping(
        &self,
        expected: ValidatedEntry,
        target: ValidatedEntry,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_move_mappings(vec![(expected, target)])
    }

    /// Move synchronized mappings in one source together. All expected rows,
    /// destination keys and repair journals are checked before the first update.
    pub fn try_move_mappings(
        &self,
        entries: Vec<(ValidatedEntry, ValidatedEntry)>,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| Job::MoveMappings(entries, None, reply))
    }

    /// Once the database has reserved its writer and validated every row, publish
    /// the already verified filesystem move. An error rolls back all mapping changes.
    /// The callback runs on the storage thread and must not wait on this queue.
    pub fn try_move_mappings_guarded(
        &self,
        entries: Vec<(ValidatedEntry, ValidatedEntry)>,
        publish: impl FnOnce() -> std::io::Result<()> + Send + 'static,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| Job::MoveMappings(entries, Some(Box::new(publish)), reply))
    }

    /// Delete the selected database mapping, returning whether it existed.
    /// Success follows its commit and grants no authority over the media file.
    pub fn try_delete_mapping(&self, file: MappingFile) -> Result<Receipt<bool>, SubmitError> {
        self.try_submit(|reply| Job::DeleteMapping(file, None, reply))
    }

    /// Delete one synchronized path after the caller confirmed local absence.
    /// Verify the page's view again inside the database write reservation.
    pub fn try_delete_synchronized_path(
        &self,
        file: MappingFile,
        view: &SynchronizedPathView,
    ) -> Result<Receipt<bool>, SubmitError> {
        self.try_submit(|reply| Job::DeleteMapping(file, Some(view.clone()), reply))
    }

    /// Submit a complete, ordered snapshot of this watch source, including tombstones.
    /// A failed receipt never publishes a prefix of the source.
    pub fn try_get_source_entries(
        &self,
        source: MappingSource,
        budget: MappingReadBudget,
    ) -> Result<Receipt<Vec<SyncEntry>>, SubmitError> {
        self.try_submit(|reply| Job::GetSource(source, budget, reply))
    }

    /// Scan all mappings and tombstones without retaining the entire history.
    /// Discard every page on any failure. Only the final receipt establishes
    /// a complete inventory. Do not write to the source between pages.
    pub fn try_get_source_page(
        &self,
        source: MappingSource,
        cursor: Option<SourceCursor>,
    ) -> Result<Receipt<SourcePage>, SubmitError> {
        self.try_submit(|reply| Job::GetSourcePage(source, cursor, reply))
    }

    /// Validate the complete source on the first call, then read synchronized paths
    /// in physical row order. Each receipt releases its SQLite transaction.
    /// Pass the returned cursor to the same worker and source until it returns
    /// `None`. Checked single-mapping deletions may run between pages. Other
    /// changes to the database invalidate the cursor and require a new scan.
    pub fn try_get_synchronized_paths(
        &self,
        source: MappingSource,
        cursor: Option<SynchronizedPathCursor>,
    ) -> Result<Receipt<SynchronizedPathPage>, SubmitError> {
        self.try_submit(|reply| Job::GetSynchronizedPaths(source, cursor, reply))
    }

    /// List every pending repair in stored relative-key order, including journals
    /// without a mapping. The labels in the receipt grant no filesystem access.
    /// A relative source in the JSON requires the original store's explicit
    /// working directory. Offset-free dates require its qualified local offset.
    pub fn try_get_timestamp_repairs(
        &self,
        source: MappingSource,
        budget: MappingReadBudget,
        journal_cwd: Option<PathBuf>,
        local_offset: impl Fn(LocalClockTicks) -> Option<i16> + Send + 'static,
    ) -> Result<Receipt<Vec<ValidatedRepair>>, SubmitError> {
        self.try_submit(|reply| {
            Job::GetRepairs(source, budget, journal_cwd, Box::new(local_offset), reply)
        })
    }

    /// Commit a timestamp repair on this watch source. Repeating an identical
    /// intent preserves the original row. Relative stored source labels and
    /// offset-free dates require the same explicit context as repair reads.
    pub fn try_save_timestamp_repair(
        &self,
        source: MappingSource,
        repair: ValidatedRepair,
        original_cwd: Option<PathBuf>,
        local_offset: impl Fn(LocalClockTicks) -> Option<i16> + Send + 'static,
    ) -> Result<Receipt<()>, SubmitError> {
        self.submit_repair(
            source,
            repair,
            repair_write::Operation::Save,
            original_cwd,
            Box::new(local_offset),
        )
    }

    /// Commit removal of the matching repair. With an update, compare the
    /// original mapping and write both changes atomically. Without an update,
    /// keep any present mapping intact. A missing pending repair is idempotent.
    pub fn try_complete_timestamp_repair(
        &self,
        source: MappingSource,
        repair: ValidatedRepair,
        updated: Option<ValidatedEntry>,
        original_cwd: Option<PathBuf>,
        local_offset: impl Fn(LocalClockTicks) -> Option<i16> + Send + 'static,
    ) -> Result<Receipt<()>, SubmitError> {
        self.submit_repair(
            source,
            repair,
            repair_write::Operation::Complete(updated),
            original_cwd,
            Box::new(local_offset),
        )
    }

    fn submit_repair(
        &self,
        source: MappingSource,
        repair: ValidatedRepair,
        operation: repair_write::Operation,
        original_cwd: Option<PathBuf>,
        local_offset: LocalOffset,
    ) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| {
            Job::WriteRepair(
                Box::new(repair_write::Write {
                    source,
                    repair,
                    operation,
                    original_cwd,
                    local_offset,
                }),
                reply,
            )
        })
    }

    /// Look up a single persisted mapping in one committed view. An ambiguous
    /// historical spelling or exhausted result budget is an error.
    pub fn try_get_mapping(
        &self,
        file: MappingFile,
        budget: MappingReadBudget,
    ) -> Result<Receipt<Option<SyncEntry>>, SubmitError> {
        self.try_submit(|reply| Job::GetMapping(file, budget, false, reply))
    }

    /// Look up a shared upload in a single committed view and refuse a pending
    /// timestamp repair at that key, including a journal with no mapping.
    pub fn try_get_shared_upload_mapping(
        &self,
        file: MappingFile,
        budget: MappingReadBudget,
    ) -> Result<Receipt<Option<SyncEntry>>, SubmitError> {
        self.try_submit(|reply| Job::GetMapping(file, budget, true, reply))
    }

    fn try_submit<T>(&self, job: impl FnOnce(Reply<T>) -> Job) -> Result<Receipt<T>, SubmitError> {
        let slot = match self.queue.try_lock() {
            Ok(slot) => slot,
            Err(TryLockError::WouldBlock) => return Err(SubmitError::Busy),
            Err(TryLockError::Poisoned(poison)) => poison.into_inner(),
        };
        let sender = slot.as_ref().ok_or(SubmitError::Stopped)?;
        // Each accepted job sends exactly once. Sending its result can never
        // wait for the caller to consume or free a receipt.
        let (reply, receiver) = mpsc::sync_channel(1);
        let sent = sender.try_send(job(reply));
        // A rejected callback may own this worker. Release admission before
        // dropping the payload so its destructor can close the same queue.
        drop(slot);
        sent.map_err(|error| match error {
            TrySendError::Full(_) => SubmitError::Busy,
            TrySendError::Disconnected(_) => SubmitError::Stopped,
        })?;
        Ok(Receipt(receiver))
    }
}

/// Outcome after the worker has finished all accepted jobs and joined.
pub struct StorageShutdown {
    pub connection: Connection,
    /// Saturating count of failed accepted write attempts, including failures
    /// observed by their callers and attempts followed by a successful retry.
    pub failed_writes: u64,
}

impl fmt::Debug for StorageShutdown {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("StorageShutdown")
            .field("failed_writes", &self.failed_writes)
            .finish_non_exhaustive()
    }
}

pub(crate) struct WorkerSession {
    mode: MappingPathMode,
    albums: albums::State,
    // Kept with the connection during running, unwinding and thread-result delivery.
    _lease: Option<WorkerLease>,
}

#[cfg(target_os = "linux")]
impl WorkerSession {
    pub(crate) fn lease_mut(&mut self) -> Option<&mut WorkerLease> {
        self._lease.as_mut()
    }
}

type Stopped = (StorageShutdown, WorkerSession);

/// Reserve the replacement thread before moving the admitted connection out of its owner.
pub(crate) struct WaitingWorker {
    input: SyncSender<Stopped>,
    worker: StorageWorker,
}

impl WaitingWorker {
    pub(crate) fn attach(self, state: Stopped) -> StorageWorker {
        // The new thread waits for this single handoff before it can process jobs or exit.
        self.input
            .send(state)
            .unwrap_or_else(|_| unreachable!("worker awaits its connection"));
        self.worker
    }
}

/// Owns the worker and its original connection until shutdown. The owner should
/// shut down off the UI thread. Dropping the owner from within a repair callback
/// closes admission and lets that same thread drain and release its connection.
pub struct StorageWorker {
    handle: StorageHandle,
    thread: Option<JoinHandle<Option<Stopped>>>,
}

impl StorageWorker {
    /// Transfer one idle, already admitted connection to a dedicated thread.
    /// SQLite's configured lock waits still apply to accepted jobs and drain.
    /// Failure to start the thread closes the supplied connection.
    pub fn start(db: Connection) -> io::Result<Self> {
        Self::start_for_profile(db, None)
    }

    pub(crate) fn start_for_profile(
        db: Connection,
        lease: Option<WorkerLease>,
    ) -> io::Result<Self> {
        let mode = if cfg!(windows) {
            MappingPathMode::Insensitive
        } else {
            MappingPathMode::Sensitive
        };
        Self::start_owned(db, mode, lease)
    }

    /// Use the path comparison selected for this profile for every mapping write.
    pub fn start_with_path_mode(db: Connection, mode: MappingPathMode) -> io::Result<Self> {
        Self::start_owned(db, mode, None)
    }

    fn start_owned(
        db: Connection,
        mode: MappingPathMode,
        lease: Option<WorkerLease>,
    ) -> io::Result<Self> {
        Ok(Self::reserve_thread()?.attach((
            StorageShutdown {
                connection: db,
                failed_writes: 0,
            },
            WorkerSession {
                mode,
                albums: albums::State::default(),
                _lease: lease,
            },
        )))
    }

    pub(crate) fn reserve_thread() -> io::Result<WaitingWorker> {
        let (sender, jobs) = mpsc::sync_channel(QUEUE_CAPACITY);
        let (input, initial) = mpsc::sync_channel::<Stopped>(1);
        let thread = thread::Builder::new()
            .name("ifw-sqlite".into())
            .spawn(move || {
                // Keep the returned pair intact. Even during panic or self-drop
                // its connection (first field) closes before the lease (second).
                let mut stopped = initial.recv().ok()?;
                let (
                    StorageShutdown {
                        connection: db,
                        failed_writes,
                    },
                    session,
                ) = &mut stopped;
                let mode = session.mode;
                let albums = &mut session.albums;
                // Rebuild derived proofs on the first job after a drain.
                let mut proof = None;
                let mut read_proof = None;
                let mut path_view = Arc::new(());
                for job in jobs {
                    let before_changes = db.total_changes();
                    let single_delete = matches!(&job, Job::DeleteMapping(..));
                    // A connection does not increment its own SQLite data_version.
                    if matches!(
                        &job,
                        Job::Record(..) | Job::RevokeAlbums(..) | Job::ExpireTombstones(..)
                    ) {
                        read_proof = None;
                    }
                    let failed_write = match job {
                        Job::Get(scope, reply) => {
                            let _ = reply.try_send(get_last_successful_sync(db, &scope));
                            false
                        }
                        Job::GetSource(source, budget, reply) => {
                            let _ = reply.try_send(crate::mapping_read::source(
                                db,
                                &source,
                                mode,
                                budget,
                                &mut read_proof,
                            ));
                            false
                        }
                        Job::GetSourcePage(source, cursor, reply) => {
                            let _ = reply.try_send(crate::mapping_read::source_page(
                                db,
                                source,
                                mode,
                                cursor,
                                &path_view,
                                &mut read_proof,
                            ));
                            false
                        }
                        Job::GetSynchronizedPaths(source, cursor, reply) => {
                            let _ = reply.try_send(crate::mapping_read::synchronized_paths(
                                db,
                                source,
                                mode,
                                cursor,
                                &path_view,
                                &mut read_proof,
                            ));
                            false
                        }
                        Job::GetRepairs(source, budget, cwd, local_offset, reply) => {
                            let result = crate::mapping_read::repairs::read(
                                db,
                                &source,
                                mode,
                                budget,
                                cwd.as_deref(),
                                local_offset,
                            );
                            let _ = reply.try_send(result);
                            false
                        }
                        Job::GetMapping(file, budget, require_no_repair, reply) => {
                            let _ = reply.try_send(crate::mapping_read::file(
                                db,
                                &file,
                                mode,
                                budget,
                                require_no_repair,
                                &mut read_proof,
                            ));
                            false
                        }
                        Job::Record(scope, completed, reply) => {
                            // The shipping account clock has no triggers or foreign keys.
                            let result = record_successful_sync(db, &scope, completed);
                            if result.is_err() {
                                proof = None;
                            }
                            write_result(reply, result)
                        }
                        Job::RevokeAlbums(scope, reply) => {
                            proof = None;
                            *albums = albums::State::default();
                            write_result(
                                reply,
                                albums::revoke(db, &scope).map(|result| result.removed),
                            )
                        }
                        Job::Albums(request) => albums.run(*request, db, mode),
                        Job::ExpireTombstones(now, retain, reply) => {
                            proof = None;
                            write_result(
                                reply,
                                crate::tombstones::delete_expired_tombstones(db, now, retain),
                            )
                        }
                        Job::DeleteMapping(file, view, reply) => {
                            let result = crate::mapping::delete(
                                db,
                                &file,
                                mode,
                                &mut read_proof,
                                view.as_ref().map(|v| (v, &path_view)),
                            );
                            // Removing a mapping leaves all surviving account and repair
                            // identities concordant. External commits change data_version.
                            if result.is_err() {
                                proof = None;
                            }
                            // A stale precondition refused the operation before any write.
                            // The caller can obtain a fresh page and still checkpoint on Stop.
                            let stale_view =
                                matches!(result, Err(HistoryError::MappingViewChanged));
                            write_result(reply, result) && !stale_view
                        }
                        Job::WriteRepair(request, reply) => {
                            // Saving a standalone journal can introduce an identity even
                            // without changing any mapping. data_version excludes our writes.
                            proof = None;
                            read_proof = None;
                            write_result(reply, request.run(db, mode))
                        }
                        Job::UpsertMapping(entry, expected, publish, reply) => {
                            let result = crate::mapping::upsert(
                                db,
                                &entry,
                                expected.as_deref(),
                                publish,
                                mode,
                                &mut proof,
                                &mut read_proof,
                            );
                            let refused_move =
                                matches!(result, Err(HistoryError::AlbumOriginalMove(_)));
                            write_result(reply, result) && !refused_move
                        }
                        Job::UpdateSharedUpload(expected, absent, transferred, profile, reply) => {
                            proof = None;
                            read_proof = None;
                            write_result(
                                reply,
                                crate::mapping::update_shared_upload(
                                    db,
                                    &expected,
                                    &absent,
                                    &transferred,
                                    mode,
                                    profile,
                                ),
                            )
                        }
                        Job::MoveMappings(entries, publish, reply) => {
                            proof = None;
                            read_proof = None;
                            write_result(
                                reply,
                                crate::mapping::relocate(db, &entries, mode, publish),
                            )
                        }
                    };
                    // This connection's own commits leave PRAGMA data_version unchanged.
                    // A checked single-row deletion can only shrink a validated source.
                    if !single_delete && db.total_changes() != before_changes {
                        Arc::make_mut(&mut path_view);
                    }
                    if failed_write {
                        *failed_writes = failed_writes.saturating_add(1);
                    }
                }
                Some(stopped)
            })?;
        let handle = StorageHandle {
            queue: Arc::new(Mutex::new(Some(sender))),
        };
        Ok(WaitingWorker {
            worker: Self {
                handle,
                thread: Some(thread),
            },
            input,
        })
    }

    pub fn handle(&self) -> StorageHandle {
        self.handle.clone()
    }

    /// Close admission for every handle, finish accepted jobs in queue order,
    /// join the thread and return its connection and count of failed writes.
    /// Within the worker's own callback, closes admission and returns
    /// [`ShutdownError::CalledFromWorker`]. Already accepted work stays queued.
    pub fn shutdown(self) -> Result<StorageShutdown, ShutdownError> {
        self.stop_session().map(|(shutdown, _)| shutdown)
    }

    pub(crate) fn stop_session(mut self) -> Result<Stopped, ShutdownError> {
        self.drain()
            .expect("the owning worker has its thread")?
            .ok_or(ShutdownError::ThreadPanicked)
    }

    fn drain(&mut self) -> Option<Result<Option<Stopped>, ShutdownError>> {
        let thread = self.thread.take()?;
        self.handle
            .queue
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .take();
        if thread.thread().id() == thread::current().id() {
            return Some(Err(ShutdownError::CalledFromWorker));
        }
        Some(thread.join().map_err(|_| ShutdownError::ThreadPanicked))
    }
}

fn write_result<T>(reply: Reply<T>, result: Result<T, HistoryError>) -> bool {
    let failed = result.is_err();
    let _ = reply.try_send(result);
    failed
}

impl Drop for StorageWorker {
    fn drop(&mut self) {
        drop(self.drain());
    }
}
