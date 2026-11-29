//! A bounded SQLite worker for sync history on an already admitted profile.
mod repair_write;

use crate::SyncEntry;
use crate::account_history::{HistoryError, get_last_successful_sync, record_successful_sync};
use crate::album_store::{AlbumError, AlbumStore};
pub use crate::mapping::MappingPathMode;
pub use crate::mapping_read::{MappingFile, MappingReadBudget, MappingSource};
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
}

impl fmt::Display for ShutdownError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("SQLite worker panicked before returning its connection")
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

type LocalOffset = Box<dyn Fn(LocalClockTicks) -> Option<i16> + Send>;

enum Job {
    Get(String, Reply<Option<UtcTicks>>),
    GetSource(MappingSource, MappingReadBudget, Reply<Vec<SyncEntry>>),
    GetRepairs(
        MappingSource,
        MappingReadBudget,
        Option<PathBuf>,
        LocalOffset,
        Reply<Vec<ValidatedRepair>>,
    ),
    GetMapping(MappingFile, MappingReadBudget, Reply<Option<SyncEntry>>),
    Record(String, UtcTicks, Reply<()>),
    ExpireTombstones(UtcTicks, Reply<usize>),
    RevokeAlbums(String, Reply<usize>),
    UpsertMapping(ValidatedEntry, Reply<()>),
    DeleteMapping(MappingFile, Reply<bool>),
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
        self.try_submit(|reply| Job::ExpireTombstones(now, reply))
    }

    /// Insert or update one validated synchronization mapping. Every transfer,
    /// metadata change or tombstone preserves the account's completion clock.
    pub fn try_upsert_mapping(&self, entry: ValidatedEntry) -> Result<Receipt<()>, SubmitError> {
        self.try_submit(|reply| Job::UpsertMapping(entry, reply))
    }

    /// Delete the selected database mapping, returning whether it existed.
    /// Success follows its commit and grants no authority over the media file.
    pub fn try_delete_mapping(&self, file: MappingFile) -> Result<Receipt<bool>, SubmitError> {
        self.try_submit(|reply| Job::DeleteMapping(file, reply))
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
        self.try_submit(|reply| Job::GetMapping(file, budget, reply))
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
        sender.try_send(job(reply)).map_err(|error| match error {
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

/// Owns the worker and its original connection until shutdown. The owner should
/// shut down off the UI thread. Drop also closes admission, drains and joins.
pub struct StorageWorker {
    handle: StorageHandle,
    thread: Option<JoinHandle<StorageShutdown>>,
}

impl StorageWorker {
    /// Transfer one idle, already admitted connection to a dedicated thread.
    /// SQLite's configured lock waits still apply to accepted jobs and drain.
    /// Failure to start the thread closes the supplied connection.
    pub fn start(db: Connection) -> io::Result<Self> {
        let mode = if cfg!(windows) {
            MappingPathMode::Insensitive
        } else {
            MappingPathMode::Sensitive
        };
        Self::start_with_path_mode(db, mode)
    }

    /// Use the path comparison selected for this profile for every mapping write.
    pub fn start_with_path_mode(mut db: Connection, mode: MappingPathMode) -> io::Result<Self> {
        let (sender, jobs) = mpsc::sync_channel(QUEUE_CAPACITY);
        let thread = thread::Builder::new()
            .name("ifw-sqlite".into())
            .spawn(move || {
                let mut failed_writes = 0_u64;
                let mut proof = None;
                let mut read_proof = None;
                for job in jobs {
                    // A connection does not increment its own SQLite data_version.
                    if matches!(
                        &job,
                        Job::Record(..) | Job::RevokeAlbums(..) | Job::ExpireTombstones(..)
                    ) {
                        read_proof = None;
                    }
                    let failed_write = match job {
                        Job::Get(scope, reply) => {
                            let _ = reply.try_send(get_last_successful_sync(&mut db, &scope));
                            false
                        }
                        Job::GetSource(source, budget, reply) => {
                            let _ = reply.try_send(crate::mapping_read::source(
                                &mut db,
                                &source,
                                mode,
                                budget,
                                &mut read_proof,
                            ));
                            false
                        }
                        Job::GetRepairs(source, budget, cwd, local_offset, reply) => {
                            let result = crate::mapping_read::repairs::read(
                                &mut db,
                                &source,
                                mode,
                                budget,
                                cwd.as_deref(),
                                local_offset,
                            );
                            let _ = reply.try_send(result);
                            false
                        }
                        Job::GetMapping(file, budget, reply) => {
                            let _ = reply.try_send(crate::mapping_read::file(
                                &mut db,
                                &file,
                                mode,
                                budget,
                                &mut read_proof,
                            ));
                            false
                        }
                        Job::Record(scope, completed, reply) => {
                            // The shipping account clock has no triggers or foreign keys.
                            let result = record_successful_sync(&mut db, &scope, completed);
                            if result.is_err() {
                                proof = None;
                            }
                            write_result(reply, result)
                        }
                        Job::RevokeAlbums(scope, reply) => {
                            proof = None;
                            write_result(reply, revoke_album_ownership(&mut db, &scope))
                        }
                        Job::ExpireTombstones(now, reply) => {
                            proof = None;
                            write_result(
                                reply,
                                crate::tombstones::delete_expired_tombstones(&mut db, now),
                            )
                        }
                        Job::DeleteMapping(file, reply) => {
                            let result =
                                crate::mapping::delete(&mut db, &file, mode, &mut read_proof);
                            // Removing a mapping leaves all surviving account and repair
                            // identities concordant. External commits change data_version.
                            if result.is_err() {
                                proof = None;
                            }
                            write_result(reply, result)
                        }
                        Job::WriteRepair(request, reply) => {
                            // Saving a standalone journal can introduce an identity even
                            // without changing any mapping. data_version excludes our writes.
                            proof = None;
                            read_proof = None;
                            write_result(reply, request.run(&mut db, mode))
                        }
                        Job::UpsertMapping(entry, reply) => write_result(
                            reply,
                            crate::mapping::upsert(
                                &mut db,
                                &entry,
                                mode,
                                &mut proof,
                                &mut read_proof,
                            ),
                        ),
                    };
                    if failed_write {
                        failed_writes = failed_writes.saturating_add(1);
                    }
                }
                StorageShutdown {
                    connection: db,
                    failed_writes,
                }
            })?;
        let handle = StorageHandle {
            queue: Arc::new(Mutex::new(Some(sender))),
        };
        Ok(Self {
            handle,
            thread: Some(thread),
        })
    }

    pub fn handle(&self) -> StorageHandle {
        self.handle.clone()
    }

    /// Close admission for every handle, finish accepted jobs in queue order,
    /// join the thread and return its connection and count of failed writes.
    pub fn shutdown(mut self) -> Result<StorageShutdown, ShutdownError> {
        self.drain().expect("the owning worker has its thread")
    }

    fn drain(&mut self) -> Option<Result<StorageShutdown, ShutdownError>> {
        let thread = self.thread.take()?;
        self.handle
            .queue
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .take();
        Some(thread.join().map_err(|_| ShutdownError::ThreadPanicked))
    }
}

fn revoke_album_ownership(db: &mut Connection, account_scope: &str) -> Result<usize, HistoryError> {
    if account_scope.trim().is_empty() {
        return Err(HistoryError::InvalidAccount);
    }
    let mut tx = crate::mapping::begin_write(db)?;
    let removed = AlbumStore::new(&mut tx)
        .and_then(|store| store.revoke(account_scope))
        .map_err(|error| match error {
            AlbumError::Busy => HistoryError::Busy,
            AlbumError::Schema(source) => HistoryError::Source(source),
            _ => HistoryError::Database,
        })?;
    tx.commit()?;
    Ok(removed)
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
