//! Media reconciliation for an admitted settings and storage session.
//! Media operations always start at the held watch root. Stored paths only select rows.
use crate::storage_session::StorageSession;
use ifw_http::{AccessHttp, UploadInfo};
use ifw_legacy::{EntryStatus, TransferDirection, timestamp::UtcTicks};
use ifw_persistence::{
    config_yaml::{LegacyTextProfile, RuntimeConfig},
    repair_json::RawEntry,
    repair_model::{SourceSpellings, ValidatedEntry},
    worker::{MappingReadBudget, MappingSource, MappingWrite, Receipt, StorageHandle, SubmitError},
};
use safe_fs::{
    Directory, EntryKind, FileIdentity, VerifiedFile,
    watch::{BaselineChanges, FileBaseline},
};
use std::{
    cell::Cell,
    collections::{HashMap, HashSet},
    ffi::OsStr,
    io,
    num::NonZeroU64,
    path::{Component, Path, PathBuf},
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, Ordering},
    },
    time::{Duration, Instant, SystemTime},
};

mod albums;
mod cleanup;
mod filter;
use filter::Filter;
mod layout_receipt;
mod membership;
mod moves;
mod overlapping_uploads;
mod pending;
mod removal;
pub use pending::{JournalTransition, PendingApproval, PendingUploadEdit, prepare_saved_uploads};

/// A change of source label invalidates path-derived removal and cleanup
/// evidence. Retained recovery records can outlive a completed operation.
#[cfg(target_os = "linux")]
pub fn check_rebind_journals(
    root: &Directory,
    path: &Path,
    profile: &[u8; 32],
    account: &str,
) -> io::Result<()> {
    if root.entry_present(OsStr::new(layout_receipt::NAME))?
        || !pending::Journal::open_removals(root.clone(), path, profile, account)?
            .entries
            .is_empty()
        || !cleanup::History::open(root.clone(), path, profile, account)?.is_empty()
    {
        return Err(io::Error::other(
            "This account has album recovery or upload cleanup records. Keep the original folder path.",
        ));
    }
    Ok(())
}

pub use removal::AlbumRemovalHistory;
mod reconcile;
mod rename_moves;
mod repairs;
mod upload_peers;
mod watch;
pub use watch::WatchSources;
#[cfg(test)]
mod tests;

/// An installed-profile import copies private files *before* registering its
/// destination. Reserve the staging namespace from the first directory entry.
fn import_stage(name: &OsStr) -> bool {
    #[cfg(windows)]
    let name = name.to_ascii_lowercase();
    name.to_str()
        .and_then(|s| s.strip_prefix("ifw-import-"))
        .and_then(|s| s.split_once('-'))
        .is_some_and(|(pid, ticks)| {
            [pid, ticks]
                .iter()
                .all(|n| !n.is_empty() && n.bytes().all(|b| b.is_ascii_digit()))
        })
}

/// Inspect the held child, including a profile renamed into a running scan
/// after the last registry check. Ordinary files named prototype-v1 are fine.
fn private_profile(directory: &Directory) -> io::Result<bool> {
    Ok(directory.entry_present(OsStr::new("prototype-v1"))?
        && (directory.entry_present(OsStr::new("active"))?
            || directory.entry_present(OsStr::new("backups"))?))
}

pub const MEDIA_CONFLICT: &str =
    "Choose separate directories for media, the private prototype profile and installed profiles.";

/// Reject a source under a staging or private tree even if its own name
/// is innocuous. Only check for the marker here. Actual media operations
/// use the pinned directory handles and verify their identities.
pub fn require_media_path(path: &Path) -> io::Result<()> {
    for ancestor in path.ancestors() {
        if ancestor.file_name().is_some_and(import_stage)
            || (ancestor.join("prototype-v1").symlink_metadata().is_ok()
                && Directory::open_root(ancestor)
                    .and_then(|held| private_profile(&held))
                    .map_err(|_| io::Error::other(MEDIA_CONFLICT))?)
        {
            return Err(io::Error::other(MEDIA_CONFLICT));
        }
    }
    Ok(())
}

// A protected directory is a conflict, never evidence of a local deletion.
// Only non-mirroring upload inventories may prune a private subtree and
// continue. Recheck the held directory at the point of use, including after
// remote calls and while recovering a previously journaled move.
fn require_media(directory: &Directory, name: &OsStr) -> io::Result<()> {
    if import_stage(name) || private_profile(directory)? {
        return Err(io::Error::other(MEDIA_CONFLICT));
    }
    Ok(())
}

fn media_root(path: &Path) -> io::Result<Directory> {
    let dir = Directory::open_root(path)?;
    if let Some(parent) = path.parent() {
        require_media_path(parent)?;
    }
    if let Ok(resolved) = path.canonicalize()
        && resolved != path
    {
        require_media_path(&resolved)?;
    }
    require_media(&dir, path.file_name().unwrap_or_default())?;
    Ok(dir)
}

trait MediaDirectory {
    fn media_child(&self, name: &OsStr) -> io::Result<Directory>;
}

impl MediaDirectory for Directory {
    fn media_child(&self, name: &OsStr) -> io::Result<Directory> {
        let dir = self.open_directory(name)?;
        require_media(&dir, name)?;
        Ok(dir)
    }
}

const DEBOUNCE: Duration = Duration::from_millis(750);
/// Shipping interval for revisiting remote albums in the running watcher.
pub const ALBUM_POLL_INTERVAL: Duration = Duration::from_secs(10);
// The shipping worker revisits synchronized upload inbox entries at its five-second sweep.
const CLEANUP_RETRY_INTERVAL: Duration = Duration::from_secs(5);
const SCAN_LIMIT: usize = 100_000;
const READ_ONE: MappingReadBudget = MappingReadBudget {
    max_rows: 1,
    max_bytes: 1 << 20,
};

/// Completed attempts and currently known work for a single transfer operation.
#[derive(Clone, Copy, Debug)]
pub struct TransferCounts {
    pub direction: TransferDirection,
    pub processed: usize,
    pub total: usize,
}

/// The current media request and its position in the ordered candidate list.
/// A candidate may already be synchronized or become ineligible before transfer.
pub struct ActiveTransfer<'a> {
    pub direction: TransferDirection,
    pub path: &'a Path,
    pub position: usize,
    pub candidates: usize,
    pub operation: TransferCounts,
}

/// Called once the worker has committed a transfer's mapping and account clock.
pub enum CompletedTransfer<'a> {
    Uploaded {
        path: &'a Path,
        album: &'a str,
        asset_id: Option<&'a str>,
    },
    Downloaded {
        path: &'a Path,
        asset_id: &'a str,
    },
}

/// Live requests and committed results are independent. In particular a request
/// can finish successfully before a changed local mapping prevents its commit.
#[derive(Clone, Copy)]
pub struct TransferObserver<'a> {
    pub progress: &'a (dyn Fn(Option<ActiveTransfer<'_>>) + Sync),
    pub completed: &'a (dyn Fn(CompletedTransfer<'_>) + Sync),
}

impl<'a> TransferObserver<'a> {
    fn progress_only(progress: &'a (dyn Fn(Option<ActiveTransfer<'_>>) + Sync)) -> Self {
        Self {
            progress,
            completed: &|_| {},
        }
    }
}

struct CandidateProgress<'a> {
    observer: TransferObserver<'a>,
    position: usize,
    candidates: usize,
    operation: TransferCounts,
}

impl CandidateProgress<'_> {
    async fn transfer<T>(
        &self,
        direction: TransferDirection,
        path: &Path,
        request: impl std::future::Future<Output = T>,
    ) -> T {
        (self.observer.progress)(Some(ActiveTransfer {
            direction,
            path,
            position: self.position,
            candidates: self.candidates,
            operation: self.operation,
        }));
        let result = request.await;
        (self.observer.progress)(None);
        result
    }
}

#[derive(Debug, Default)]
pub struct ScanReport {
    pub uploaded: usize,
    pub downloaded: usize,
    pub unchanged: usize,
    pub pending: usize,
    pub failed: usize,
    /// Upload or local inventory failures from a full pass not repeated by an album poll.
    pub unchecked_upload_failures: usize,
    pub errors: Vec<String>,
    upload_errors_start: usize,
    layout_blocked: bool,
    pub operation: Option<TransferCounts>,
    pub sync_error: Option<String>,
    /// A consequence of an incomplete inventory, shown when there is no underlying error to report.
    deferred_error: Option<String>,
    /// The latest deadline of an individual file first seen busy, including
    /// the stability check after its read handle becomes available.
    pub readiness_deadline: Option<Instant>,
    /// Next full local inventory needed for a recorded upload with unfinished cleanup.
    pub cleanup_deadline: Option<Instant>,
    /// Next album pass needed to check the destination of a refused download.
    pub download_space_deadline: Option<Instant>,
    /// Full inventory at which an undersized upload queue becomes eligible.
    pub upload_batch_deadline: Option<Instant>,
    /// Ready uploads waiting only for the configured batch size or interval.
    pub waiting_for_upload_batch: usize,
    /// Latest stability check for a readable new or changed file in this inventory.
    batch_debounce_until: Option<Instant>,
}

impl ScanReport {
    pub fn album_and_upload_errors(&self) -> (&[String], &[String]) {
        self.errors.split_at(self.upload_errors_start)
    }

    fn wait_until(&mut self, deadline: Instant) {
        self.readiness_deadline = Some(
            self.readiness_deadline
                .map_or(deadline, |old| old.max(deadline)),
        );
    }

    fn revisit_cleanup(&mut self, due: Instant) {
        self.cleanup_deadline = Some(self.cleanup_deadline.map_or(due, |old| old.min(due)));
    }

    fn revisit_download_space(&mut self, due: Instant) {
        self.download_space_deadline =
            Some(self.download_space_deadline.map_or(due, |old| old.min(due)));
    }

    fn error(&mut self, path: &Path, error: &str) {
        self.sync_error = Some(format!("{}: {error}", path.display()));
        self.report_failure(path, error);
    }

    fn deferred(&mut self, path: &Path, reason: &str) {
        self.deferred_error = Some(format!("{}: {reason}", path.display()));
        self.report_failure(path, reason);
    }

    fn report_failure(&mut self, path: &Path, error: &str) {
        self.failed += 1;
        if self.errors.len() < 100 {
            self.errors.push(format!("{}: {error}", path.display()));
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct Fingerprint {
    size: u64,
    modified: UtcTicks,
}

impl Fingerprint {
    fn read(file: &VerifiedFile) -> io::Result<Self> {
        Self::from_metadata(&file.metadata()?)
    }

    fn from_metadata(metadata: &std::fs::Metadata) -> io::Result<Self> {
        #[cfg(target_os = "linux")]
        let modified = UtcTicks::from_linux_mtime(metadata);
        #[cfg(windows)]
        let modified = {
            let utc = safe_fs::WindowsWriteTime::from_metadata(metadata)?;
            UtcTicks::from_windows_utc(utc.file_time, utc.date, utc.time, utc.milliseconds)
        };
        Ok(Self {
            size: metadata.len(),
            modified: modified.map_err(io::Error::other)?,
        })
    }
}

fn utc(time: SystemTime) -> io::Result<UtcTicks> {
    let nanos = match time.duration_since(SystemTime::UNIX_EPOCH) {
        Ok(value) => value.as_nanos() as i128,
        Err(before) => -(before.duration().as_nanos() as i128),
    };
    let seconds = i64::try_from(nanos.div_euclid(1_000_000_000)).map_err(io::Error::other)?;
    let fraction = nanos.rem_euclid(1_000_000_000) as u32;
    UtcTicks::from_unix_time(seconds, fraction - fraction % 100).map_err(io::Error::other)
}

#[derive(Clone, Debug)]
enum State {
    Waiting {
        due: Instant,
        attempts: u32,
        baseline_only: bool,
    },
    Done,
    Initial,
    Failed(String),
    CleanupPending {
        due: Instant,
        attempts: u32,
        error: String,
    },
}

impl State {
    fn retry_cleanup(
        report: &mut ScanReport,
        delay: Duration,
        attempts: u32,
        error: String,
    ) -> Self {
        let due = Instant::now() + delay;
        report.revisit_cleanup(due);
        Self::CleanupPending {
            due,
            attempts,
            error,
        }
    }
}

struct Observation {
    fingerprint: Fingerprint,
    // The unmapped uploadNew baseline observes both atomic replacements and
    // native modifications at this name. Persisted mappings use size and mtime.
    baseline_file: Option<Arc<FileBaseline>>,
    state: State,
    queued: Option<QueuedUpload>,
}

impl Observation {
    fn pending_upload(&self, journaled: bool) -> bool {
        // An exhausted request stays failed until its admitted file changes.
        // Baseline checks and completed uploads with failed cleanup have no pending token.
        matches!(
            self.state,
            State::Waiting {
                baseline_only: false,
                ..
            }
        ) || (journaled && matches!(self.state, State::Failed(_)))
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct InventoryFile {
    parent: FileIdentity,
    fingerprint: Fingerprint,
    identity: FileIdentity,
}

impl InventoryFile {
    fn read(file: &VerifiedFile, parent: FileIdentity) -> io::Result<Self> {
        Ok(Self {
            parent,
            fingerprint: Fingerprint::read(file)?,
            identity: file.identity(),
        })
    }

    fn differs_from(self, previous: &Observation) -> bool {
        self.fingerprint != previous.fingerprint
            || previous.baseline_file.as_ref().is_some_and(|baseline| {
                baseline.file() != self.identity
                    || baseline.was_modified(self.parent, self.identity)
            })
    }
}

#[derive(Clone, Copy)]
struct QueuedUpload {
    modified: UtcTicks,
    sequence: NonZeroU64,
    waited_for_edit: bool,
}

struct Unreadable {
    since: Instant,
    baseline_only: bool,
}

fn readiness_error(error: &io::Error) -> bool {
    matches!(
        error.kind(),
        io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
    ) || (error.kind() == io::ErrorKind::PermissionDenied && error.raw_os_error().is_some())
        || (cfg!(windows) && matches!(error.raw_os_error(), Some(32 | 33)))
}

fn media_read_error(path: &Path, error: &io::Error) -> String {
    if cfg!(target_os = "linux")
        && matches!(error.raw_os_error(), Some(38 | 95))
        && std::env::var_os("XDG_RUNTIME_DIR")
            .is_some_and(|dir| path.starts_with(Path::new(&dir).join("doc")))
    {
        let guidance = if Path::new("/.flatpak-info").is_file() {
            "Grant the Flatpak access to this folder, reopen the app and enter the original path using Edit folder path manually."
        } else {
            "In the unpacked desktop, select the original folder directly."
        };
        return format!(
            "{error}. This Documents portal could not provide a protected media read. \
             The worker needs shared file locks. {guidance}"
        );
    }
    error.to_string()
}

struct Source {
    stop_requested: Arc<AtomicBool>,
    resume_scope: pending::Token,
    membership_source: Option<ifw_persistence::config_yaml::WatchSource>,
    membership_error: Option<String>,
    path: PathBuf,
    #[cfg(any(windows, test))]
    drive_missing: bool,
    startup_root: Option<Directory>,
    mapping: Option<MappingSource>,
    upload_mappings: overlapping_uploads::MappingRoots,
    #[cfg(windows)]
    text_profile: LegacyTextProfile,
    root: Option<Directory>,
    // Cross-source comparison only. File operations use the admitted directory.
    root_path: PathBuf,
    baseline: bool,
    baseline_changes: Arc<BaselineChanges>,
    ready_timeout: Duration,
    unreadable: HashMap<PathBuf, Unreadable>,
    upload_new: bool,
    sync: bool,
    sync_ready: bool,
    sync_inventory_complete: bool,
    blocked: HashSet<PathBuf>,
    removal_guards: HashSet<PathBuf>,
    removal_replacements: HashMap<PathBuf, removal::Replacement>,
    replaced_deletions: Vec<reconcile::ReplacedDeletion>,
    former_album_paths: HashSet<PathBuf>,
    layout_journal: Option<layout_receipt::Journal>,
    former_album_cursor: usize,
    confirmed: HashMap<PathBuf, moves::ConfirmedLocal>,
    rename_index: rename_moves::Index,
    #[cfg(windows)]
    rename_events: Option<safe_fs::watch::RenameWindow>,
    albums: ifw_persistence::worker::AlbumSession,
    folders: Option<albums::Folders>,
    folder_handles_limited: bool,
    rebaseline_album_folders: bool,
    server_folders: HashMap<String, PathBuf>,
    flat_album_id: Option<String>,
    flat_album_in_inventory: bool,
    missing_since: HashMap<PathBuf, Instant>,
    album_names: HashMap<PathBuf, Option<String>>,
    // Keep the names paired with the last directory observations until a
    // complete album listing can establish a change to those directories.
    suspended_album_names: Option<HashMap<PathBuf, Option<String>>>,
    delete_after: bool,
    recursive: bool,
    album: String,
    filter: Filter,
    files: HashMap<PathBuf, Observation>,
}

struct Candidate {
    others: Vec<overlapping_uploads::Member>,
    parent: FileIdentity,
    keep_local: bool,
    /// A plain matching mapping checked during this pass's batch-size count.
    already_unchanged: bool,
    source: usize,
    relative: PathBuf,
    fingerprint: Fingerprint,
    attempts: u32,
    queued: Option<QueuedUpload>,
    eligible_at: Instant,
    inventory_order: usize,
    cleanup_due: Option<Instant>,
    baseline_only: bool,
    pending_stamp: Option<(pending::Key, pending::Token)>,
    superseded: Option<pending::Token>,
}

impl Candidate {
    fn needs_upload_batch(
        &self,
        target: &overlapping_uploads::Target,
        worker: &UploadWorker,
    ) -> bool {
        if self.baseline_only || self.cleanup_due.is_some() {
            return false;
        }
        if target.matching(self).is_none() {
            return true;
        }
        if !target.delete_after
            && let Some((_, expected)) = cleanup::previous(worker.cleanup_history.as_ref(), target)
        {
            // Count only a verified edit. A busy file must reach process()
            // for its own error and must not flush another photo early.
            let source = &worker.sources[self.source];
            return source
                .parent(&self.relative)
                .and_then(|parent| {
                    cleanup::compare(&parent, &self.relative, self.fingerprint, expected)
                })
                .is_ok_and(|edit| edit.is_some());
        }
        false
    }

    fn retain_place(&self, next: &mut NonZeroU64) -> io::Result<QueuedUpload> {
        if let Some(queued) = self.queued {
            return Ok(queued);
        }
        let sequence = *next;
        *next = sequence
            .checked_add(1)
            .ok_or_else(|| io::Error::other("upload queue sequence exhausted"))?;
        Ok(QueuedUpload {
            modified: self.fingerprint.modified,
            sequence,
            waited_for_edit: false,
        })
    }

    fn sort_timestamp(&self) -> UtcTicks {
        self.queued
            .map_or(self.fingerprint.modified, |q| q.modified)
    }

    fn admission_order(&self) -> (u64, Instant, usize, usize) {
        (
            self.queued.map_or(u64::MAX, |q| q.sequence.get()),
            self.eligible_at,
            self.source,
            self.inventory_order,
        )
    }
}

struct UploadBatchWindow {
    interval: Duration,
    deadline: Option<Instant>,
    waiting: usize,
    gave_debounce_grace: bool,
}

pub struct UploadWorker {
    #[cfg(windows)]
    spellings: SourceSpellings,
    stop_requested: Arc<AtomicBool>,
    pending_uploads: Option<pending::Journal>,
    cleanup_history: Option<cleanup::History>,
    membership: Option<pending::Journal>,
    previous_memberships_pending: bool,
    removals: Option<pending::Journal>,
    removal_history: Option<AlbumRemovalHistory>,
    layout_journal: Option<layout_receipt::Journal>,
    storage: StorageHandle,
    account: String,
    sources: Vec<Source>,
    upload_roots: overlapping_uploads::Roots,
    next_upload_sequence: NonZeroU64,
    resume_batch_at: Option<Instant>,
    oldest_first: bool,
    comparison_cursor: usize,
    failed_downloads: Vec<reconcile::FailedDownload>,
    last_operation: Option<TransferCounts>,
    last_error: Option<(TransferDirection, String)>,
    pending_upload_count: usize,
    last_upload_failures: usize,
    continued_upload: Option<(usize, Option<String>)>,
    batch: usize,
    batch_window: Option<UploadBatchWindow>,
    retries: u32,
    base_delay: Duration,
    cleanup_sweeps: bool,
}

/// Windows canonicalization adds a verbatim prefix. A peer can still have
/// its ordinary configured spelling until its first inventory, including
/// when a one-shot scan checks downloads before opening upload folders.
#[cfg(windows)]
fn comparison_root(path: PathBuf) -> PathBuf {
    use std::{ffi::OsString, path::Prefix};

    let mut parts = path.components();
    let Some(Component::Prefix(prefix)) = parts.next() else {
        return path;
    };
    let mut ordinary = match prefix.kind() {
        Prefix::VerbatimDisk(letter) => OsString::from(format!("{}:", char::from(letter))),
        Prefix::VerbatimUNC(server, share) => {
            let mut unc = OsString::from(r"\\");
            unc.push(server);
            unc.push(r"\");
            unc.push(share);
            unc
        }
        _ => return path,
    };
    ordinary.push(parts.as_path());
    ordinary.into()
}

fn supported_mapping(
    account: &str,
    path: &str,
    profile: LegacyTextProfile,
    spellings: &SourceSpellings,
) -> io::Result<Option<MappingSource>> {
    match MappingSource::with_spellings(account, path, Path::new(path), profile, spellings) {
        Ok(source) => Ok(Some(source)),
        Err(ifw_persistence::account_history::HistoryError::UnresolvedMappingKey)
            if spellings.awaiting_confirmation(path) =>
        {
            Ok(None)
        }
        Err(error) => Err(io::Error::other(error)),
    }
}

impl UploadWorker {
    pub fn new(
        config: &RuntimeConfig,
        account: &str,
        storage: &StorageSession,
    ) -> io::Result<Self> {
        if account != storage.account_scope() {
            return Err(io::Error::other(
                "active storage belongs to another account",
            ));
        }
        let settings = config.settings();
        if settings.scheduling_errors().next().is_some() {
            return Err(io::Error::other("invalid watch or retry schedule"));
        }
        let stop_requested = Arc::new(AtomicBool::new(false));
        let mut sources = Vec::new();
        let sync_sources = settings
            .watch
            .sources
            .iter()
            .filter(|s| s.sync_mode() == "sync")
            .count();
        let spellings = SourceSpellings::capture(
            settings
                .watch
                .sources
                .iter()
                .map(|source| source.path.as_str()),
        );
        for source in &settings.watch.sources {
            let path = PathBuf::from(&source.path);
            if !path.is_absolute() {
                return Err(io::Error::other("expected the resolved runtime watch root"));
            }
            let text_profile = storage.text_profile();
            let mapping = supported_mapping(account, &source.path, text_profile, &spellings)?;
            let text = text_profile.rules();
            sources.push(Source {
                stop_requested: Arc::clone(&stop_requested),
                membership_error: None,
                resume_scope: membership::source_scope(source)?,
                membership_source: (source.sync_mode() == "sync"
                    && !source.album_name().is_empty())
                .then(|| source.clone()),
                root_path: path.clone(),
                path,
                #[cfg(any(windows, test))]
                drive_missing: false,
                startup_root: None,
                mapping,
                upload_mappings: Default::default(),
                #[cfg(windows)]
                text_profile,
                root: None,
                baseline: false,
                baseline_changes: Arc::default(),
                ready_timeout: Duration::from_secs(
                    settings.watch.file_ready_timeout_seconds as u64,
                ),
                unreadable: HashMap::new(),
                upload_new: source.sync_mode() == "uploadNew",
                sync: source.sync_mode() == "sync",
                sync_ready: false,
                sync_inventory_complete: false,
                blocked: HashSet::new(),
                removal_guards: HashSet::new(),
                removal_replacements: HashMap::new(),
                replaced_deletions: Vec::new(),
                former_album_paths: HashSet::new(),
                layout_journal: None,
                former_album_cursor: 0,
                confirmed: HashMap::new(),
                rename_index: rename_moves::Index::new(sync_sources),
                #[cfg(windows)]
                rename_events: None,
                albums: storage.albums().clone().with_native_directories(),
                folders: None,
                folder_handles_limited: false,
                rebaseline_album_folders: false,
                server_folders: HashMap::new(),
                flat_album_id: None,
                flat_album_in_inventory: false,
                missing_since: HashMap::new(),
                album_names: HashMap::new(),
                suspended_album_names: None,
                recursive: if source.sync_mode() == "sync" {
                    source.album_name().is_empty()
                } else {
                    source.include_subdirectories()
                },
                delete_after: source.sync_mode() != "sync" && source.delete_after_upload(),
                album: source.album_name().to_owned(),
                filter: Filter::new(
                    text,
                    source.extensions(),
                    source.exclude_file_names(),
                    source.exclude_directories(),
                ),
                files: HashMap::new(),
            });
        }
        Ok(Self {
            #[cfg(windows)]
            spellings,
            stop_requested,
            pending_uploads: None,
            cleanup_history: None,
            membership: None,
            previous_memberships_pending: false,
            removals: None,
            removal_history: None,
            layout_journal: None,
            storage: storage.handle(),
            account: account.to_owned(),
            upload_roots: overlapping_uploads::Roots::new(&mut sources),
            next_upload_sequence: NonZeroU64::MIN,
            resume_batch_at: None,
            sources,
            oldest_first: settings.watch.transfer_order() == "oldestFirst",
            comparison_cursor: 0,
            failed_downloads: Vec::new(),
            last_operation: None,
            last_error: None,
            pending_upload_count: 0,
            last_upload_failures: 0,
            continued_upload: None,
            batch: settings.watch.max_batch_size as usize,
            batch_window: None,
            retries: settings.retry.max_attempts as u32,
            base_delay: Duration::from_millis(settings.retry.base_delay_milliseconds as u64),
            cleanup_sweeps: true,
        })
    }

    #[cfg(windows)]
    fn refresh_source_spellings(&mut self) {
        if self.sources.iter().all(|source| source.mapping.is_some()) {
            return;
        }
        let updated = self.spellings.including(
            self.sources
                .iter()
                .filter(|s| s.mapping.is_none() && !s.drive_missing)
                .filter_map(|s| s.path.to_str()),
        );
        if self.spellings != updated {
            for source in &mut self.sources {
                let path = source.path.to_str().expect("runtime source was a string");
                // Initial construction already checked account, text profile and bounds.
                source.mapping =
                    supported_mapping(&self.account, path, source.text_profile, &updated)
                        .ok()
                        .flatten();
            }
            self.spellings = updated;
            self.upload_roots = overlapping_uploads::Roots::new(&mut self.sources);
        }
    }

    /// A finite manual scan attempts local cleanup once per recorded transfer.
    /// A later manual scan or watcher can retry from the committed mapping.
    pub fn disable_cleanup_sweeps(&mut self) {
        self.cleanup_sweeps = false;
    }

    /// In continuous monitoring, dispatch ready uploads when the queue is full
    /// or the configured interval elapses. The first interval starts after
    /// startup reconciliation. Manual scans and exports drain immediately.
    pub fn enable_upload_batching(&mut self, interval: Duration) {
        self.batch_window = Some(UploadBatchWindow {
            interval,
            deadline: None,
            waiting: 0,
            gave_debounce_grace: false,
        });
    }

    /// Run on the application worker thread. Each pass observes new and changed
    /// files and handles one batch after debounce, rechecking the same open file.
    pub async fn scan(&mut self, http: &AccessHttp<'_>) -> io::Result<ScanReport> {
        self.scan_with_progress(http, &|_| {}).await
    }

    /// Finish an in-flight upload and leave the remaining observed files for the next start.
    pub fn stop_signal(&self) -> Arc<AtomicBool> {
        self.stop_requested.clone()
    }

    /// The ordinary prototype calls this only after admitting its private profile and
    /// acquiring its single writer. An installed .NET profile cannot grant this access.
    pub fn resume_uploads(
        &mut self,
        directory: Directory,
        path: &Path,
        profile_id: &[u8; 32],
    ) -> io::Result<()> {
        let named = self
            .sources
            .iter()
            .filter(|s| s.sync && !s.album.is_empty())
            .map(|s| s.resume_scope)
            .collect::<HashSet<_>>();
        if self.sources.iter().any(|source| source.sync) {
            self.removals = Some(pending::Journal::open_removals(
                directory.clone(),
                path,
                profile_id,
                &self.account,
            )?);
        }
        if !named.is_empty() {
            match pending::Journal::open_memberships(
                directory.clone(),
                path,
                profile_id,
                &self.account,
            ) {
                // The first sync pass retains only current sources and former
                // configurations still represented by active mappings.
                Ok(journal) => {
                    self.previous_memberships_pending = true;
                    self.membership = Some(journal);
                }
                Err(error) => {
                    if let Some(source) = self
                        .sources
                        .iter_mut()
                        .find(|s| named.contains(&s.resume_scope))
                    {
                        source.membership_error = Some(error.to_string());
                    }
                }
            }
        }
        if cfg!(target_os = "linux") {
            let journal =
                layout_receipt::Journal::new(directory.clone(), profile_id, &self.account);
            for source in &mut self.sources {
                source.layout_journal = Some(journal.clone());
            }
            self.layout_journal = Some(journal);
        }
        self.cleanup_history = Some(cleanup::History::open(
            directory.clone(),
            path,
            profile_id,
            &self.account,
        )?);
        let mut journal = pending::Journal::open(directory, path, profile_id, &self.account)?;
        journal.retain_sources(
            &self
                .sources
                .iter()
                .filter(|s| s.upload_new)
                .map(|s| s.resume_scope)
                .collect(),
        );
        self.pending_uploads = Some(journal);
        Ok(())
    }

    fn layout_ready(&mut self, report: &mut ScanReport) -> bool {
        #[cfg(windows)]
        self.refresh_source_spellings();
        if let Some(journal) = &self.layout_journal
            && let Err(error) = journal.recover(&self.sources, &self.storage)
        {
            report.error(Path::new("Album migration"), &error.to_string());
            report.upload_errors_start = report.errors.len();
            report.layout_blocked = true;
            return false;
        }
        true
    }

    /// Observe live requests independently of the durable result of the scan.
    pub async fn scan_with_progress(
        &mut self,
        http: &AccessHttp<'_>,
        observer: &(dyn Fn(Option<ActiveTransfer<'_>>) + Sync),
    ) -> io::Result<ScanReport> {
        self.scan_observed(http, TransferObserver::progress_only(observer))
            .await
    }

    /// Run a full pass and deliver each completed transfer before moving to the next file.
    pub async fn scan_observed(
        &mut self,
        http: &AccessHttp<'_>,
        observer: TransferObserver<'_>,
    ) -> io::Result<ScanReport> {
        let mut report = ScanReport::default();
        if !self.layout_ready(&mut report) {
            return Ok(report);
        }
        let claimed = self.sync_downloads(http, &mut report, observer).await;
        if report.layout_blocked {
            return Ok(report);
        }
        report.upload_errors_start = report.errors.len();
        let pending_pulls = report.pending;
        let failed_pulls = report.failed;
        if let Some(error) = report.sync_error.take() {
            self.last_error = Some((TransferDirection::Download, error));
        } else if report.downloaded != 0
            || self
                .last_error
                .as_ref()
                .is_some_and(|(origin, _)| *origin == TransferDirection::Download)
        {
            self.last_error = None;
        }
        let report = self.scan_uploads(http, report, observer, &claimed).await?;
        self.pending_upload_count = report.pending - pending_pulls;
        self.last_upload_failures = report.failed - failed_pulls;
        Ok(report)
    }

    /// Reconcile the current album inventories without collecting or flushing the upload queue.
    pub async fn poll_albums(
        &mut self,
        http: &AccessHttp<'_>,
        observer: &(dyn Fn(Option<ActiveTransfer<'_>>) + Sync),
    ) -> ScanReport {
        self.poll_albums_observed(http, TransferObserver::progress_only(observer))
            .await
    }

    /// Reconcile the current album inventories with per-transfer observation.
    pub async fn poll_albums_observed(
        &mut self,
        http: &AccessHttp<'_>,
        observer: TransferObserver<'_>,
    ) -> ScanReport {
        let mut report = ScanReport::default();
        if !self.layout_ready(&mut report) {
            return report;
        }
        self.sync_downloads(http, &mut report, observer).await;
        report.upload_errors_start = report.errors.len();
        report.pending += self.pending_upload_count;
        report.waiting_for_upload_batch = self.batch_window.as_ref().map_or(0, |w| w.waiting);
        report.unchecked_upload_failures = self.last_upload_failures;
        report.operation = self.last_operation;
        if report.sync_error.is_none()
            && let Some((TransferDirection::Upload, error)) = &self.last_error
        {
            report.sync_error = Some(error.clone());
        }
        report.sync_error = report.sync_error.or(report.deferred_error.take());
        report
    }

    #[cfg(test)]
    async fn scan_with(&mut self, http: &impl UploadRemote) -> io::Result<ScanReport> {
        #[cfg(windows)]
        self.refresh_source_spellings();
        self.scan_uploads(
            http,
            ScanReport::default(),
            TransferObserver::progress_only(&|_| {}),
            &HashMap::new(),
        )
        .await
    }

    fn ready_upload(&self, candidate: &Candidate, edits: &pending::Edits) -> bool {
        !candidate.baseline_only
            && candidate.cleanup_due.is_none()
            && overlapping_uploads::Target::select(&self.storage, &self.sources, candidate)
                .is_ok_and(|target| {
                    !target.waits_for_edit(candidate, edits)
                        && candidate.needs_upload_batch(&target, self)
                })
    }

    fn can_flush_uploads(&self, ready: &mut [Candidate], edits: &pending::Edits) -> bool {
        let Some(window) = &self.batch_window else {
            return true;
        };
        if window.deadline.is_some_and(|due| Instant::now() >= due) {
            return true;
        }
        // The inventory includes unchanged mappings and uploadNew baselines.
        // Only look up enough rows to establish that a real batch is ready.
        if ready.len() < self.batch {
            return false;
        }
        let mut uploads = HashSet::new();
        for item in ready {
            if self.stop_requested.load(Ordering::Acquire) {
                break;
            }
            let source = &self.sources[item.source];
            if item.baseline_only
                || item.cleanup_due.is_some()
                || !matches!(item.waits_for_inventory(&self.sources, edits), Ok(false))
                || edits.unresolved(source, &item.relative)
            {
                continue;
            }
            let Ok(target) =
                overlapping_uploads::Target::select(&self.storage, &self.sources, item)
            else {
                continue;
            };
            if target.waits_for_edit(item, edits) {
                continue;
            }
            if !item.needs_upload_batch(&target, self)
                && let Some(row) = target.matching(item)
            {
                item.already_unchanged = !target.delete_after
                    && cleanup::previous(self.cleanup_history.as_ref(), &target).is_none()
                    && item.others.is_empty()
                    && self.sources[item.source]
                        .album_for(&item.relative)
                        .is_ok_and(|album| album == row.album_name);
            } else {
                uploads.insert(source.destination_key(&item.relative));
                if uploads.len() == self.batch {
                    return true;
                }
            }
        }
        false
    }

    fn retain_upload_place(&mut self, candidate: &Candidate) -> io::Result<()> {
        if candidate.queued.is_none() && !candidate.baseline_only && candidate.cleanup_due.is_none()
        {
            let observed = self.sources[candidate.source]
                .files
                .get_mut(&candidate.relative)
                .expect("inventory owns this candidate");
            observed.queued = Some(candidate.retain_place(&mut self.next_upload_sequence)?);
        }
        Ok(())
    }

    async fn scan_uploads(
        &mut self,
        http: &impl UploadRemote,
        mut report: ScanReport,
        observer: TransferObserver<'_>,
        claimed: &HashMap<PathBuf, usize>,
    ) -> io::Result<ScanReport> {
        let mut ready = Vec::new();
        let mut edits = pending::Edits::default();
        let mut pause_batch = self.resume_batch_at.is_some_and(|due| Instant::now() < due);
        let mut inventoried = vec![false; self.sources.len()];
        let mut directories = overlapping_uploads::Directories::new(&self.sources);
        let incomplete_sync = self
            .sources
            .iter()
            .any(|s| s.sync && !s.sync_inventory_complete);
        let (_, guarded_peers) = reconcile::GuardedAlbums::conflicts(&self.sources);
        for (index, source) in self.sources.iter_mut().enumerate() {
            if guarded_peers.contains(&index) {
                report.deferred(&source.path, "another configured source has a disputed Linux album directory; overlapping source temporarily paused");
                continue;
            }
            if source.sync && !source.sync_ready {
                continue;
            }
            // An unavailable source also hides physical overlap through aliases or mounts.
            // Resume destructive inbox work as soon as every sync inventory is available.
            if source.delete_after && incomplete_sync {
                report.deferred(
                    &source.path,
                    "sync inventory is incomplete; upload and local removal deferred",
                );
                continue;
            }
            if let Err(error) = source.collect(
                &self.storage,
                (index, &mut directories),
                &mut ready,
                &mut report,
                (self.pending_uploads.as_mut(), &mut edits),
                self.cleanup_history.as_mut(),
            ) {
                if error.kind() == io::ErrorKind::Interrupted
                    && self.stop_requested.load(Ordering::Acquire)
                {
                    break;
                }
                report.error(&source.path, &error.to_string());
            } else {
                inventoried[index] = true;
            }
        }
        if let Some(journal) = &mut self.pending_uploads {
            for (source, complete) in self.sources.iter().zip(&inventoried) {
                if source.upload_new
                    && (!complete || !source.unreadable.is_empty() || !source.blocked.is_empty())
                {
                    edits.protect_incomplete(journal, &source.resume_scope);
                }
            }
            journal.save()?;
        }
        if let Some(error) = report.sync_error.take() {
            self.last_error = Some((TransferDirection::Upload, error));
        }
        // A newly pulled path may also be visible through another configured root.
        let guards = reconcile::GuardedAlbums::observe(&self.sources);
        let mut guarded_paths = HashSet::new();
        let mut guarded_files = HashSet::new();
        for source in &self.sources {
            for relative in &source.removal_guards {
                guarded_paths.insert(source.destination_key(relative));
                if let Some(identity) = relative
                    .file_name()
                    .and_then(|leaf| source.parent(relative).ok()?.file_identity(leaf).ok())
                {
                    guarded_files.insert(identity.to_bytes());
                }
            }
        }
        ready.retain(|item| {
            let source = &self.sources[item.source];
            let path = source.destination_key(&item.relative);
            !guarded_paths.contains(&path)
                && (guarded_files.is_empty()
                    || item
                        .relative
                        .file_name()
                        .and_then(|leaf| {
                            source.parent(&item.relative).ok()?.file_identity(leaf).ok()
                        })
                        .is_some_and(|id| !guarded_files.contains(&id.to_bytes())))
                && claimed.get(&path).is_none_or(|owner| *owner == item.source)
                && guards.permits(source, item.source, &item.relative)
        });
        self.upload_roots
            .admit(&self.sources, &inventoried, &directories, &mut ready);
        // A missing directory inventory can hide an alias. Leave destructive
        // candidates ready for the next scan, including pending cleanup retries.
        if directories.incomplete(&inventoried) {
            let mut deferred_sources = HashSet::new();
            ready.retain(|item| {
                let source = &self.sources[item.source];
                if !source.delete_after
                    || item.keep_local
                    || item.others.iter().any(|peer| peer.retains(&self.sources))
                {
                    return true;
                }
                if deferred_sources.insert(item.source) {
                    report.deferred(
                        &source.path,
                        "folder inventory incomplete; upload and local removal deferred",
                    );
                    report.revisit_cleanup(Instant::now() + CLEANUP_RETRY_INTERVAL);
                }
                false
            });
        }
        drop(directories);
        ready.sort_by(|left, right| {
            let modified = left.sort_timestamp().cmp(&right.sort_timestamp());
            (left.attempts != 0 || left.cleanup_due.is_some())
                .cmp(&(right.attempts != 0 || right.cleanup_due.is_some()))
                // In a small batch, a perpetually locked file may be due again
                // before all other cleanup retries have had their turn.
                .then(left.cleanup_due.cmp(&right.cleanup_due))
                .then(if self.oldest_first {
                    modified
                } else {
                    modified.reverse()
                })
                .then_with(|| left.admission_order().cmp(&right.admission_order()))
        });
        let mut transfers = 0;
        let flush_uploads = self.can_flush_uploads(&mut ready, &edits);
        let mut waiting_uploads = HashSet::new();
        let mut shared_removals: HashMap<(usize, PathBuf), (State, bool)> = HashMap::new();
        // Even a peer with the same album as the old row must see the
        // replacement asset before its observation is marked complete.
        let mut mappings_reusable = edits.is_empty();
        let mut queued_after_flush = false;
        let candidates = ready.len();
        let continuation = self.continued_upload.take();
        let continuing = continuation.is_some();
        let mut show_upload = continuing;
        let (processed, mut error_message) = continuation.unwrap_or_default();
        let mut operation = TransferCounts {
            direction: TransferDirection::Upload,
            processed,
            total: processed.saturating_add(candidates),
        };
        let mut deferred = false;
        let mut waiting_for_edit = 0;
        for (index, candidate) in ready.into_iter().enumerate() {
            if self.stop_requested.load(Ordering::Acquire) {
                report.pending += candidates - index;
                break;
            }
            if !shared_removals.is_empty()
                && let Some((state, committed)) = shared_removals.remove(&(
                    candidate.source,
                    self.sources[candidate.source].path_key(&candidate.relative),
                ))
            {
                // One verified removal or retry for all participating albums.
                // A new arrival at this name needs a fresh inventory.
                let observation = self.sources[candidate.source]
                    .files
                    .get_mut(&candidate.relative)
                    .expect("inventory owns this candidate");
                observation.state = state;
                observation.queued = None;
                if committed {
                    if let Some((key, _)) = candidate.pending_stamp
                        && let Some(journal) = &mut self.pending_uploads
                    {
                        journal.forget_upload(&key);
                    }
                    report.unchanged += 1;
                }
                operation.processed += 1;
                continue;
            }
            // All sources sharing an unresolved edit must pin the old
            // mapping before any one of them can commit a replacement.
            match candidate.waits_for_inventory(&self.sources, &edits) {
                Ok(false) => {}
                Ok(true) => {
                    waiting_for_edit += 1;
                    continue;
                }
                Err(error) => {
                    report.error(&self.sources[candidate.source].path, &error.to_string());
                    operation.processed = operation.processed.saturating_add(1);
                    continue;
                }
            }
            if edits.unresolved(&self.sources[candidate.source], &candidate.relative) {
                report.pending += 1;
                deferred = true;
                continue;
            }
            if pause_batch || transfers >= self.batch {
                if self.batch_window.is_some() && flush_uploads && !queued_after_flush {
                    queued_after_flush = self.ready_upload(&candidate, &edits);
                }
                self.retain_upload_place(&candidate)?;
                deferred = true;
                report.pending += 1;
                continue;
            }
            // Once an upload, repair or album assignment can have changed
            // state, reselect subsequent mappings at their actual turn.
            let target = (!mappings_reusable || !candidate.already_unchanged)
                .then(|| {
                    overlapping_uploads::Target::select(&self.storage, &self.sources, &candidate)
                })
                .transpose();
            let selected = target.as_ref().ok().and_then(Option::as_ref);
            if selected.is_some_and(|t| t.waits_for_edit(&candidate, &edits)) {
                // Leave this observation ready. Its album belongs to the new
                // asset, even if the source is still on its startup baseline.
                waiting_for_edit += 1;
                continue;
            }
            if !flush_uploads && selected.is_some_and(|t| candidate.needs_upload_batch(t, self)) {
                self.retain_upload_place(&candidate)?;
                if waiting_uploads
                    .insert(self.sources[candidate.source].destination_key(&candidate.relative))
                {
                    report.pending += 1;
                    report.waiting_for_upload_batch += 1;
                }
                continue;
            }
            let delete_after = selected.is_some_and(|t| t.delete_after);
            let shared_cleanup = selected.is_some_and(|t| t.shared_cleanup);
            let cleanup_retry = self.cleanup_sweeps
                && (candidate.cleanup_due.is_some()
                    || selected.is_some_and(|t| t.retries_cleanup(&candidate)));
            let prior_transfer = candidate.pending_stamp.and_then(|_| match &target {
                Err(_) => Some(pending::UNRESOLVED),
                Ok(t) => t.as_ref()?.existing.as_ref().map(pending::transfer),
            });
            let source = &mut self.sources[candidate.source];
            let progress = CandidateProgress {
                observer,
                position: index + 1,
                candidates,
                operation,
            };
            let mut result = match target {
                Ok(None) => Ok(Outcome::Unchanged),
                Ok(Some(target)) => {
                    mappings_reusable = false;
                    process(
                        http,
                        &self.storage,
                        &self.account,
                        self.membership.as_mut(),
                        self.cleanup_history.as_mut(),
                        source,
                        &candidate,
                        target,
                        &progress,
                    )
                    .await
                }
                Err(error) => Err(error),
            };
            let mut revisit_after_commit = false;
            let attempted_cleanup = !matches!(result, Ok(Outcome::Initial | Outcome::Unchanged));
            let committed_upload = matches!(result, Ok(Outcome::Uploaded(_)));
            if !candidate.baseline_only
                && let Some((key, expected)) = &candidate.pending_stamp
                && let Some(journal) = &mut self.pending_uploads
            {
                match &result {
                    Ok(Outcome::Uploaded(_) | Outcome::Unchanged) if !delete_after => {
                        // SQLite may have waited for a reader after the last HTTP
                        // check. Bind a new version at the watched name to the
                        // row that actually committed, including its new rowid.
                        match source.committed_upload_stamp(&candidate.relative) {
                            Ok(current) if current == *expected => journal.forget_upload(key),
                            Ok(current) => {
                                source.observe_upload(
                                    &self.storage,
                                    journal,
                                    &candidate.relative,
                                    *key,
                                    current,
                                    &mut report,
                                )?;
                                journal.save()?;
                                revisit_after_commit = true;
                            }
                            Err(error) => {
                                // Keep the original token until inventory can confirm
                                // the change or absence. Other folders must still run.
                                revisit_after_commit = true;
                                if error.kind() != io::ErrorKind::NotFound {
                                    report.error(
                                        &source.path.join(&candidate.relative),
                                        &error.to_string(),
                                    );
                                    error_message.clone_from(&report.sync_error);
                                }
                            }
                        }
                    }
                    // Cleanup owns a separate verified retry and removal.
                    Ok(Outcome::Uploaded(_) | Outcome::Unchanged) => journal.forget_upload(key),
                    // This observation starts the stability window below. The next
                    // inventory must see the same version before using its slot.
                    Ok(Outcome::ChangedBeforeUpload(_, Some(stamp))) => {
                        journal.remember_edit(*key, *stamp, prior_transfer)?;
                        journal.save()?;
                    }
                    Ok(Outcome::ChangedAfterUpload) | Err(_) => {
                        // The open upload handle may now refer to an unlinked file.
                        // Save only the version observed at the watched name. An
                        // unavailable file keeps the previous token and failure.
                        if let Some(root) = &source.root
                            && let Ok(current) = source.pending_stamp(root, &candidate.relative)
                            && current != *expected
                        {
                            // A detached source must not prevent other sources from
                            // checkpointing their results at the end of this pass.
                            match source.check_root(root) {
                                Ok(true) => {
                                    journal.remember_edit(*key, current, prior_transfer)?;
                                    // The next HTTP request may never return.
                                    journal.save()?;
                                    if let Err(error) = &result {
                                        report.error(
                                            &source.path.join(&candidate.relative),
                                            &error.message,
                                        );
                                        error_message.clone_from(&report.sync_error);
                                        result = Ok(Outcome::ChangedAfterUpload);
                                    }
                                }
                                Ok(false) => {
                                    result = Err(reconcile::problem(
                                        "configured watch root changed identity",
                                    ))
                                }
                                Err(error) => result = Err(error.into()),
                            }
                        }
                    }
                    _ => {}
                }
            }
            if let Some((key, _)) = candidate.pending_stamp
                && let Some(prior) = self
                    .pending_uploads
                    .as_ref()
                    .and_then(|j| j.superseded(&key))
            {
                edits.track(source, &candidate.relative, prior);
                mappings_reusable = false;
            }
            if !matches!(result, Ok(Outcome::ChangedBeforeUpload(..))) {
                operation.processed = operation.processed.saturating_add(1);
            }
            // A pass containing only already synchronized mappings is idle.
            show_upload |= !matches!(&result, Ok(Outcome::Unchanged | Outcome::Initial));
            let observation = source
                .files
                .get_mut(&candidate.relative)
                .expect("inventory owns this candidate");
            observation.queued = None;
            match result {
                Ok(Outcome::Initial) => {
                    observation.state = State::Initial;
                    report.unchanged += 1;
                }
                Ok(Outcome::Unchanged) => {
                    observation.state = State::Done;
                    observation.baseline_file = None;
                    report.unchanged += 1;
                }
                Ok(Outcome::Uploaded(cleanup_error)) => {
                    report.uploaded += 1;
                    transfers += 1;
                    observation.state = if let Some(reason) = cleanup_error {
                        report.error(&source.path.join(&candidate.relative), &reason);
                        error_message.clone_from(&report.sync_error);
                        if self.cleanup_sweeps {
                            State::retry_cleanup(&mut report, CLEANUP_RETRY_INTERVAL, 0, reason)
                        } else {
                            State::Failed(reason)
                        }
                    } else {
                        State::Done
                    };
                }
                Ok(Outcome::ChangedBeforeUpload(fingerprint, _)) => {
                    let due = Instant::now() + DEBOUNCE;
                    observation.fingerprint = fingerprint;
                    let mut attempts = 0;
                    if !cleanup_retry && candidate.cleanup_due.is_none() {
                        let mut queued = candidate.retain_place(&mut self.next_upload_sequence)?;
                        // Let a stable edit finish at its selected slot after a
                        // fresh inventory. A writer still changing the file
                        // after this one interval must let other uploads pass.
                        if !queued.waited_for_edit {
                            queued.waited_for_edit = true;
                            self.resume_batch_at = Some(due);
                            pause_batch = true;
                        }
                        queued_after_flush = true;
                        observation.queued = Some(queued);
                        attempts = candidate.attempts;
                    }
                    observation.state = State::Waiting {
                        due,
                        attempts,
                        baseline_only: candidate.baseline_only,
                    };
                    report.wait_until(due);
                    report.pending += 1;
                    deferred = true;
                }
                Ok(Outcome::ChangedAfterUpload) => {
                    transfers += 1;
                    observation.state = State::Waiting {
                        due: Instant::now() + DEBOUNCE,
                        attempts: 0,
                        baseline_only: false,
                    };
                    report.pending += 1;
                }
                Err(error) => {
                    transfers += 1;
                    report.error(&source.path.join(&candidate.relative), &error.message);
                    error_message.clone_from(&report.sync_error);
                    let attempt = candidate.attempts + 1;
                    if error.retry && attempt < self.retries {
                        let delay = self
                            .base_delay
                            .saturating_mul(1u32 << (attempt - 1).min(30))
                            .min(Duration::from_secs(30));
                        if cleanup_retry {
                            observation.state =
                                State::retry_cleanup(&mut report, delay, attempt, error.message);
                        } else {
                            observation.state = State::Waiting {
                                due: Instant::now() + delay,
                                attempts: attempt,
                                baseline_only: candidate.baseline_only,
                            };
                            report.pending += 1;
                        }
                    } else if cleanup_retry {
                        observation.state = State::retry_cleanup(
                            &mut report,
                            CLEANUP_RETRY_INTERVAL,
                            0,
                            error.message,
                        );
                    } else {
                        observation.state = State::Failed(error.message);
                    }
                }
            }
            if revisit_after_commit {
                let due = Instant::now() + DEBOUNCE;
                observation.state = State::Waiting {
                    due,
                    attempts: 0,
                    baseline_only: false,
                };
                report.wait_until(due);
                report.pending += 1;
            }
            if attempted_cleanup && shared_cleanup {
                let state = observation.state.clone();
                for peer in candidate.cleanup_peers(&self.sources) {
                    shared_removals.insert(peer, (state.clone(), committed_upload));
                }
            }
        }
        // A failed owner already reports the reason. Do not keep a manual
        // scan spinning solely on a dependent album assignment.
        if report.uploaded != 0 || report.pending != 0 {
            report.pending += waiting_for_edit;
            deferred |= waiting_for_edit != 0;
        } else {
            operation.total = operation.total.saturating_sub(waiting_for_edit);
        }
        if candidates != 0 && show_upload {
            self.last_operation = Some(operation);
            if let Some(error) = &error_message {
                self.last_error = Some((TransferDirection::Upload, error.clone()));
            } else if matches!(self.last_error, Some((TransferDirection::Upload, _))) {
                self.last_error = None;
            }
        }
        if deferred || (continuing && report.waiting_for_upload_batch != 0) {
            self.continued_upload = Some((operation.processed, error_message));
        }
        if let Some(window) = &mut self.batch_window {
            let now = Instant::now();
            if window.deadline.is_none() || (flush_uploads && !queued_after_flush) {
                // A periodic-only source may first reveal a file on the flush
                // tick itself. Finish that inventory's stability check once;
                // subsequent arrivals or edits cannot extend the same tick.
                let grace = report.batch_debounce_until.filter(|_| {
                    transfers == 0
                        && !window.gave_debounce_grace
                        && window.deadline.is_some_and(|due| due <= now)
                });
                window.gave_debounce_grace = grace.is_some();
                window.deadline = Some(grace.unwrap_or_else(|| now + window.interval));
            }
            window.waiting = report.waiting_for_upload_batch;
            report.upload_batch_deadline = window
                .deadline
                .filter(|due| *due > now || !flush_uploads || window.gave_debounce_grace);
        }
        // On Stop, publish completed removals and late arrivals together in
        // preserve_uploads_on_stop. Keep the last durable queue until then.
        if !self.stop_requested.load(Ordering::Acquire)
            && let Some(journal) = &mut self.pending_uploads
        {
            journal.save()?;
        }
        if let Some(journal) = &mut self.cleanup_history {
            journal.save()?;
        }
        self.finish_membership_pass(&mut report);
        report.operation = self.last_operation;
        report.sync_error = self
            .last_error
            .as_ref()
            .map(|(_, e)| e.clone())
            .or(report.deferred_error.take());
        Ok(report)
    }
}

enum InventoryLimit<'a> {
    Bounded(Cell<usize>),
    Mirror {
        stop: &'a AtomicBool,
        remaining_files: Cell<usize>,
    },
    UntilStopped(&'a AtomicBool),
    FinalUploadNew,
}

fn check_inventory_stop(stop: &AtomicBool) -> io::Result<()> {
    if stop.load(Ordering::Acquire) {
        Err(io::Error::new(
            io::ErrorKind::Interrupted,
            "upload inventory stopped",
        ))
    } else {
        Ok(())
    }
}

impl InventoryLimit<'_> {
    fn charge(&self) -> io::Result<()> {
        match self {
            Self::Bounded(remaining) => remaining.set(
                remaining
                    .get()
                    .checked_sub(1)
                    .ok_or_else(|| io::Error::other("directory enumeration limit reached"))?,
            ),
            Self::UntilStopped(stop) | Self::Mirror { stop, .. } => {
                return check_inventory_stop(stop);
            }
            Self::FinalUploadNew => {}
        }
        Ok(())
    }
}

impl Source {
    fn collect(
        &mut self,
        storage: &StorageHandle,
        (index, directories): (usize, &mut overlapping_uploads::Directories),
        ready: &mut Vec<Candidate>,
        report: &mut ScanReport,
        (journal, edits): (Option<&mut pending::Journal>, &mut pending::Edits),
        cleanup_history: Option<&mut cleanup::History>,
    ) -> io::Result<()> {
        let root = self.held_root()?;
        // An unsuccessful first inventory may already have registered names.
        // Discard its unowned marks even when the next inventory also fails.
        if self.upload_new {
            self.baseline_changes.prune();
        }
        let mut inventory = HashMap::new();
        let mut inventory_order = 0;
        let limit = if self.sync {
            // Discovery streams excluded names. Only matching files occupy
            // the mirror's local candidate inventory.
            InventoryLimit::Mirror {
                stop: &self.stop_requested,
                remaining_files: Cell::new(SCAN_LIMIT),
            }
        } else {
            InventoryLimit::UntilStopped(&self.stop_requested)
        };
        self.inventory(
            &root,
            Path::new(""),
            &mut |id, parent| directories.observe(index, id, parent),
            &limit,
            &mut |path, file| {
                // Register as soon as the handle-bound inventory selects the file.
                // A slow first scan must retain changes while visiting later directories.
                let baseline = if self.upload_new
                    && (!self.baseline
                        || self
                            .unreadable
                            .get(&path)
                            .is_some_and(|wait| wait.baseline_only))
                {
                    file.as_ref().ok().map(|file| {
                        self.baseline_changes
                            .track(&path, file.parent, file.identity)
                    })
                } else {
                    None
                };
                inventory.insert(path, (inventory_order, file, baseline));
                inventory_order += 1;
            },
            report,
        )?;
        if !self.sync
            && (!self.baseline || self.files.keys().any(|path| !inventory.contains_key(path)))
        {
            self.forget_missing(storage, &root, &inventory, cleanup_history)?;
        }
        let now = Instant::now();
        self.files.retain(|path, _| inventory.contains_key(path));
        self.unreadable
            .retain(|path, _| inventory.contains_key(path));
        let mut journal = journal.filter(|_| self.upload_new);
        let root_id = journal
            .as_ref()
            .map(|_| root.directory_identity())
            .transpose()?;
        if let (Some(journal), Some(root_id)) = (journal.as_deref_mut(), root_id) {
            journal.retain_inventory(
                &self.resume_scope,
                root_id,
                inventory.keys().map(PathBuf::as_path),
            );
        }
        for (relative, (inventory_order, file, baseline)) in inventory {
            if self.album_binding(&relative) == Some(None) {
                continue;
            }
            let initial = !self.baseline && self.upload_new;
            let key = root_id.map(|id| pending::key(&self.resume_scope, id, &relative));
            let file = match file {
                Ok(value) => value,
                Err(error) => {
                    if !initial
                        && !self.unreadable.contains_key(&relative)
                        && !self.files.contains_key(&relative)
                        && let (Some(journal), Some(key)) = (journal.as_deref_mut(), key)
                    {
                        match self.pending_stamp(&root, &relative) {
                            Ok(stamp) => self
                                .observe_upload(storage, journal, &relative, key, stamp, report)?,
                            Err(e) => report.error(
                                &self.path.join(&relative),
                                &format!("could not preserve pending upload for restart: {e}"),
                            ),
                        }
                    }
                    let wait = self
                        .unreadable
                        .entry(relative.clone())
                        .or_insert(Unreadable {
                            since: now,
                            baseline_only: initial,
                        });
                    if readiness_error(&error)
                        && now.duration_since(wait.since) < self.ready_timeout
                    {
                        report.pending += 1;
                        report.wait_until(wait.since + self.ready_timeout);
                    } else if readiness_error(&error) {
                        report.error(
                            &self.path.join(relative),
                            &format!("file readiness timed out: {error}"),
                        );
                    } else {
                        let path = self.path.join(relative);
                        report.error(&path, &media_read_error(&path, &error));
                    }
                    continue;
                }
            };
            let mut baseline_only = if let Some(wait) = self.unreadable.remove(&relative) {
                report.wait_until(now + DEBOUNCE);
                wait.baseline_only
            } else {
                initial
            };
            if baseline
                .as_ref()
                .is_some_and(|mark| mark.was_modified(file.parent, file.identity))
            {
                baseline_only = false;
            }
            if self.blocked.contains(&self.path_key(&relative)) {
                continue;
            }
            if let Some(previous) = self.files.get_mut(&relative)
                && let Some(mark) = &previous.baseline_file
                && mark.needs_rebind(file.parent, file.identity)
            {
                previous.baseline_file =
                    Some(
                        self.baseline_changes
                            .rebind(&relative, file.parent, file.identity, mark),
                    );
            }
            let previous = self.files.get(&relative);
            let mut changed = previous.is_some_and(|old| file.differs_from(old));
            let saved = key.and_then(|k| journal.as_ref()?.entries.get(&k).copied());
            let waiting = previous.is_some_and(|old| old.pending_upload(saved.is_some()));
            if (previous.is_none() || changed || waiting)
                && let (Some(journal), Some(key)) = (journal.as_deref_mut(), key)
                && (!baseline_only || saved.is_some())
            {
                match self.pending_stamp(&root, &relative) {
                    Ok(current)
                        if saved == Some(current)
                            && journal.superseded(&key) == Some(pending::UNRESOLVED) =>
                    {
                        baseline_only = false;
                        self.record_edit(storage, journal, &relative, key, current, report)?;
                    }
                    Ok(current) if baseline_only => {
                        // Only the exact saved version can leave the startup baseline.
                        // Once admitted, edits during this watch belong to the live queue,
                        // including a replacement with unchanged length and mtime.
                        if saved == Some(current) {
                            baseline_only = false;
                        } else {
                            journal.forget_upload(&key);
                        }
                    }
                    Ok(current) => {
                        // A same-size edit with restored mtime must also settle again.
                        changed |= waiting && saved.is_some_and(|stamp| stamp != current);
                        self.observe_upload(storage, journal, &relative, key, current, report)?;
                    }
                    Err(e) => {
                        report.error(
                            &self.path.join(&relative),
                            &format!("could not verify pending upload for restart: {e}"),
                        );
                        if baseline_only && saved.is_some() {
                            self.unreadable.insert(
                                relative,
                                Unreadable {
                                    since: now,
                                    baseline_only: true,
                                },
                            );
                            continue;
                        }
                    }
                }
            }
            let superseded = key.and_then(|k| journal.as_ref()?.superseded(&k));
            if let Some(prior) = superseded {
                edits.track(self, &relative, prior);
            }
            let observed = self
                .files
                .entry(relative.clone())
                .or_insert_with(|| Observation {
                    fingerprint: file.fingerprint,
                    baseline_file: if baseline_only { baseline } else { None },
                    queued: None,
                    state: State::Waiting {
                        due: now + DEBOUNCE,
                        attempts: 0,
                        baseline_only,
                    },
                });
            if changed {
                observed.fingerprint = file.fingerprint;
                observed.baseline_file = None;
                // A duplicate does not replace an admitted request, but the
                // current bytes must settle again before using that place.
                let attempts = match (&observed.state, observed.queued) {
                    (State::Waiting { attempts, .. }, Some(_)) => *attempts,
                    _ => 0,
                };
                observed.state = State::Waiting {
                    due: now + DEBOUNCE,
                    attempts,
                    baseline_only: false,
                };
            }
            let (attempts, baseline_only, eligible_at, cleanup_due) = match &observed.state {
                State::Waiting {
                    due,
                    attempts,
                    baseline_only,
                } if now >= *due => (*attempts, *baseline_only, *due, None),
                State::CleanupPending { due, attempts, .. } if now >= *due => {
                    (*attempts, false, *due, Some(*due))
                }
                State::CleanupPending { due, error, .. } => {
                    report.report_failure(&self.path.join(relative), error);
                    report.revisit_cleanup(*due);
                    continue;
                }
                State::Waiting {
                    due,
                    attempts,
                    baseline_only,
                } => {
                    report.pending += 1;
                    if *attempts == 0 && !baseline_only {
                        report.batch_debounce_until = Some(
                            report
                                .batch_debounce_until
                                .map_or(*due, |old| old.max(*due)),
                        );
                    }
                    continue;
                }
                State::Failed(error) => {
                    report.report_failure(&self.path.join(relative), error);
                    continue;
                }
                State::Done | State::Initial => {
                    report.unchanged += 1;
                    continue;
                }
            };
            ready.push(Candidate {
                others: Vec::new(),
                parent: file.parent,
                keep_local: false,
                already_unchanged: false,
                source: index,
                relative,
                fingerprint: file.fingerprint,
                attempts,
                queued: observed.queued,
                eligible_at,
                inventory_order,
                baseline_only,
                cleanup_due,
                pending_stamp: key.and_then(|k| journal.as_ref()?.entries.get(&k).map(|s| (k, *s))),
                superseded,
            });
        }
        if self.upload_new && !self.baseline_changes.finish_initial() {
            report.error(
                &self.path,
                "The native file change queue overflowed. Some changes could not be observed.",
            );
        }
        self.baseline = true;
        Ok(())
    }

    fn committed_upload_stamp(&self, relative: &Path) -> io::Result<pending::Token> {
        let root = self
            .root
            .as_ref()
            .ok_or_else(|| io::Error::other("configured watch root unavailable"))?;
        let stamp = self.pending_stamp(root, relative)?;
        if !self.check_root(root)? {
            return Err(io::Error::other("configured watch root changed identity"));
        }
        Ok(stamp)
    }

    fn pending_stamp(&self, root: &Directory, relative: &Path) -> io::Result<pending::Token> {
        let parent = self.parent(relative)?;
        let name = relative
            .file_name()
            .ok_or_else(|| io::Error::other("invalid upload filename"))?;
        let root = root.directory_identity()?;
        if let Ok(observed) = parent.observe_child_file(name) {
            return Ok(pending::stamp(
                root,
                observed.identity(),
                observed.change_stamp()?,
            ));
        }
        let file = parent.open_file(name)?;
        Ok(pending::stamp(root, file.identity(), file.change_stamp()?))
    }

    fn require_available(&self) -> io::Result<()> {
        #[cfg(any(windows, test))]
        if self.drive_missing {
            return Err(io::Error::new(
                io::ErrorKind::NotFound,
                "configured drive is unavailable",
            ));
        }
        Ok(())
    }

    // Cross-source deletion checks still need the saved history while a
    // drive is disconnected. Only filesystem access requires admission.
    fn mapping(&self) -> io::Result<&MappingSource> {
        self.mapping.as_ref().ok_or_else(|| {
            io::Error::other("could not confirm the configured folder's Windows long name")
        })
    }

    fn held_root(&mut self) -> io::Result<Directory> {
        self.require_available()?;
        self.mapping()?;
        let current = media_root(&self.path)?;
        if let Some(held) = &self.root {
            if !held.same_directory(&current)? {
                return Err(io::Error::other("configured watch root changed identity"));
            }
        } else {
            if let Some(original) = &self.startup_root
                && !original.same_directory(&current)?
            {
                return Err(io::Error::other("configured watch root changed identity"));
            }
            // Pin the NTFS directory before confirming the label again. Selection
            // and the first scan can be separated by a rename or new DOS alias.
            #[cfg(windows)]
            if self.path.as_os_str().as_encoded_bytes().contains(&b'~')
                && safe_fs::existing_legacy_long_path(&self.path)?.as_os_str()
                    != self.path.as_os_str()
            {
                return Err(io::Error::other(
                    "configured watch root changed its long name",
                ));
            }
            let spelling = std::fs::canonicalize(&self.path).unwrap_or_else(|_| self.path.clone());
            #[cfg(windows)]
            let spelling = comparison_root(spelling);
            self.root_path = self.path_key(&spelling);
            if !self.check_root(&current)? {
                return Err(io::Error::other(
                    "configured watch root changed during admission",
                ));
            }
            self.root = Some(current);
            self.startup_root = None;
        }
        Ok(self.root.as_ref().expect("watch root was admitted").clone())
    }

    fn album_binding(&self, relative: &Path) -> Option<Option<&str>> {
        let parent = relative.parent()?;
        let folder = parent.components().next()?;
        self.album_names
            .get(&self.path_key(Path::new(folder.as_os_str())))
            .map(|name| name.as_deref())
            .or_else(|| self.suspended_album_names.as_ref().map(|_| None))
    }

    fn album_for(&self, relative: &Path) -> Result<String, Failure> {
        if self.sync
            && self.album.is_empty()
            && relative.components().count() > 1
            && let Some(name) = relative.components().next()
        {
            let key = Path::new(name.as_os_str());
            return match self.album_binding(relative) {
                Some(Some(name)) => Ok(name.to_owned()),
                Some(None) => Err(reconcile::problem(
                    "the album directory has no unique verified binding",
                )),
                None => Ok(key.to_string_lossy().into_owned()),
            };
        }
        Ok(self.album.clone())
    }

    /// Dropping a mapping in either upload mode only changes this account's
    /// SQLite rows. Recheck actual absence so changing a filter or recursion
    /// preference cannot discard a still-present mapping.
    fn forget_missing<T>(
        &self,
        storage: &StorageHandle,
        root: &Directory,
        inventory: &HashMap<PathBuf, T>,
        mut history: Option<&mut cleanup::History>,
    ) -> io::Result<()> {
        let mut cursor = None;
        loop {
            check_inventory_stop(&self.stop_requested)?;
            let page =
                committed(storage.try_get_synchronized_paths(self.mapping()?.clone(), cursor))?;
            for relative in page.paths {
                let path = Path::new(&relative);
                if inventory.contains_key(path) {
                    continue;
                }
                check_inventory_stop(&self.stop_requested)?;
                if !root.same_directory(&media_root(&self.path)?)? {
                    return Err(io::Error::other(
                        "configured watch root changed during reconciliation",
                    ));
                }
                if !entry_present(root, path)? {
                    let key = self
                        .mapping()?
                        .clone()
                        .file(&relative)
                        .map_err(io::Error::other)?;
                    // The stored source label can have different casing from
                    // today's configuration. The page view guards the delete.
                    let stored = if history.as_ref().is_some_and(|h| !h.is_empty()) {
                        committed(storage.try_get_mapping(key.clone(), READ_ONE))?
                    } else {
                        None
                    };
                    if committed(storage.try_delete_synchronized_path(key, &page.view))?
                        && let (Some(history), Some(row)) = (history.as_deref_mut(), stored)
                    {
                        history.forget_path(&row.source_path, &row.relative_path);
                    }
                }
            }
            cursor = page.next;
            if cursor.is_none() {
                return Ok(());
            }
        }
    }

    fn inventory(
        &self,
        directory: &Directory,
        parent: &Path,
        observe_directory: &mut impl FnMut(FileIdentity, &Path),
        limit: &InventoryLimit<'_>,
        visit: &mut impl FnMut(PathBuf, io::Result<InventoryFile>),
        report: &mut ScanReport,
    ) -> io::Result<()> {
        if parent.components().count() > 128 {
            return Err(io::Error::other("watch tree exceeds 128 levels"));
        }
        let parent_identity = directory.directory_identity()?;
        observe_directory(parent_identity, parent);
        directory.visit_entries(
            || limit.charge(),
            |entry| {
                let relative = parent.join(&entry.name);
                if entry.name.to_str().is_none() {
                    report.error(
                        &self.path.join(&relative),
                        "filename cannot be represented in the sync database",
                    );
                    return Ok(());
                }
                match entry.kind {
                    EntryKind::Directory
                        if self.recursive && self.filter.may_contain_files(&relative) =>
                    {
                        let child = directory.open_directory(&entry.name)?;
                        if self.sync {
                            require_media(&child, &entry.name)?;
                        } else if import_stage(&entry.name) || private_profile(&child)? {
                            return Ok(());
                        }
                        self.inventory(&child, &relative, observe_directory, limit, visit, report)?;
                    }
                    EntryKind::File if self.filter.file(&relative) => {
                        if let InventoryLimit::Mirror {
                            remaining_files, ..
                        } = limit
                        {
                            remaining_files.set(remaining_files.get().checked_sub(1).ok_or_else(
                                || {
                                    io::Error::other(
                                        "matching files exceed the mirror inventory limit",
                                    )
                                },
                            )?);
                        }
                        let selected = directory
                            .open_file(&entry.name)
                            .and_then(|f| InventoryFile::read(&f, parent_identity));
                        visit(relative, selected);
                    }
                    _ => {}
                }
                Ok(())
            },
        )
    }

    fn parent(&self, relative: &Path) -> io::Result<Directory> {
        self.require_available()?;
        let root = self
            .root
            .as_ref()
            .ok_or_else(|| io::Error::other("watch root is closed"))?;
        Self::parent_from(root.clone(), relative)
    }

    fn parent_from(mut parent: Directory, relative: &Path) -> io::Result<Directory> {
        for component in relative.parent().into_iter().flat_map(Path::components) {
            let Component::Normal(name) = component else {
                return Err(io::Error::other("invalid relative media path"));
            };
            parent = parent.media_child(name)?;
        }
        Ok(parent)
    }
}

fn entry_present(root: &Directory, relative: &Path) -> io::Result<bool> {
    let mut parent = root.clone();
    let mut components = relative.components().peekable();
    while let Some(component) = components.next() {
        let Component::Normal(name) = component else {
            return Err(io::Error::other(
                "stored mapping lacks a safe relative name",
            ));
        };
        if !parent.entry_present(name)? {
            return Ok(false);
        }
        if components.peek().is_none() {
            return Ok(true);
        }
        parent = parent.media_child(name)?;
    }
    Err(io::Error::other("stored mapping lacks a filename"))
}

enum Outcome {
    Unchanged,
    Initial,
    ChangedBeforeUpload(Fingerprint, Option<pending::Token>),
    ChangedAfterUpload,
    Uploaded(Option<String>),
}

struct Failure {
    message: String,
    retry: bool,
}

impl From<io::Error> for Failure {
    fn from(err: io::Error) -> Self {
        Self {
            message: err.to_string(),
            retry: true,
        }
    }
}

impl From<ifw_http::Error> for Failure {
    fn from(err: ifw_http::Error) -> Self {
        if matches!(err, ifw_http::Error::DownloadDestination(_)) {
            return Self {
                message: err.to_string(),
                retry: true,
            };
        }
        use ifw_http::Error::{Disconnected, Status, Timeout, Transport};
        let retry = matches!(
            err,
            Status(408 | 429 | 500 | 502 | 503 | 504) | Transport | Timeout | Disconnected
        );
        Self {
            message: format!("Immich request failed ({err:?})"),
            retry,
        }
    }
}

impl From<ifw_http::DownloadError> for Failure {
    fn from(error: ifw_http::DownloadError) -> Self {
        match error {
            ifw_http::DownloadError::Request(error) => error.into(),
            ifw_http::DownloadError::Destination(error) => error.into(),
        }
    }
}

fn committed<T>(receipt: Result<Receipt<T>, SubmitError>) -> io::Result<T> {
    receipt
        .map_err(io::Error::other)?
        .wait()
        .map_err(io::Error::other)
}

trait UploadRemote {
    async fn upload(
        &self,
        file: Arc<Mutex<VerifiedFile>>,
        info: UploadInfo<'_>,
    ) -> Result<Option<String>, ifw_http::Error>;
    async fn assign(&self, album: &str, asset: &str) -> Result<String, ifw_http::Error>;
    async fn active_original_digest(&self, asset: &str, expected: u64) -> Result<String, Failure>;
}

impl UploadRemote for AccessHttp<'_> {
    async fn upload(
        &self,
        file: Arc<Mutex<VerifiedFile>>,
        info: UploadInfo<'_>,
    ) -> Result<Option<String>, ifw_http::Error> {
        self.upload_asset(file, info).await
    }
    async fn assign(&self, album: &str, asset: &str) -> Result<String, ifw_http::Error> {
        let id = self.ensure_album(album).await?;
        self.add_asset_to_album(&id, asset).await?;
        Ok(id)
    }
    async fn active_original_digest(&self, asset: &str, expected: u64) -> Result<String, Failure> {
        let mut digest = repairs::MediaDigest::default();
        self.download_asset_with_length(asset, &mut digest, Some(expected))
            .await?;
        if self.asset_trashed(asset).await? {
            return Err(reconcile::problem(
                "Immich returned a trashed asset for the upload",
            ));
        }
        Ok(digest.finish())
    }
}

fn album_asset<'a>(
    album: &str,
    asset: Option<&'a str>,
    retry_missing_id: bool,
) -> Result<Option<&'a str>, Failure> {
    if album.trim().is_empty() {
        return Ok(None);
    }
    asset
        .filter(|s| !s.trim().is_empty())
        .map(Some)
        .ok_or_else(|| Failure {
            message: "Immich returned no asset ID for the requested album".into(),
            retry: retry_missing_id,
        })
}

struct ConfirmedUpload {
    asset: Option<String>,
    album_id: Option<String>,
    original_digest: Option<String>,
}

async fn upload_and_confirm(
    http: &impl UploadRemote,
    held: &Arc<Mutex<VerifiedFile>>,
    info: UploadInfo<'_>,
    album: &str,
    delete_after: bool,
    cleanup_albums: Option<&[String]>,
    verify_local: impl Fn(&mut VerifiedFile, &str) -> Result<(), Failure>,
) -> Result<ConfirmedUpload, Failure> {
    let expected = info.length;
    let asset = http.upload(Arc::clone(held), info).await?;
    // A repeat upload can return the existing ID if the first reply omitted it.
    let album_asset_id = album_asset(album, asset.as_deref(), true)?;
    let cleanup_id = if delete_after {
        Some(
            asset
                .as_deref()
                .filter(|id| !id.is_empty() && id.trim() == *id)
                .ok_or_else(|| {
                    reconcile::problem(
                        "Immich returned no exact asset ID for the upload; local file retained",
                    )
                })?,
        )
    } else {
        None
    };
    let album_id = if let Some(id) = album_asset_id
        && cleanup_albums.is_none()
    {
        Some(http.assign(album, id).await?)
    } else {
        None
    };
    let original_digest = if let Some(id) = cleanup_id {
        let digest = http
            .active_original_digest(id, expected)
            .await
            .map_err(|error| Failure {
                message: format!(
                    "Could not verify the uploaded original; local file retained: {}",
                    error.message
                ),
                retry: error.retry,
            })?;
        if let Some(cleanup_albums) = cleanup_albums {
            // A replacement may have the saved path, size and timestamp. Confirm
            // the returned original against this lease before changing its albums.
            {
                let mut selected = held
                    .lock()
                    .map_err(|_| io::Error::other("upload reader interrupted"))?;
                verify_local(&mut selected, &digest)?;
            }
            let mut assigned = HashSet::new();
            for name in std::iter::once(album).chain(cleanup_albums.iter().map(String::as_str)) {
                if !name.is_empty() && assigned.insert(name) {
                    http.assign(name, id).await?;
                }
            }
        }
        Some(digest)
    } else {
        None
    };
    Ok(ConfirmedUpload {
        asset,
        original_digest,
        album_id,
    })
}

#[allow(clippy::too_many_arguments)]
async fn process(
    http: &impl UploadRemote,
    storage: &StorageHandle,
    account: &str,
    membership: Option<&mut pending::Journal>,
    mut cleanup_history: Option<&mut cleanup::History>,
    source: &mut Source,
    item: &Candidate,
    mut target: overlapping_uploads::Target,
    progress: &CandidateProgress<'_>,
) -> Result<Outcome, Failure> {
    // A previous request may have kept this candidate queued while a
    // profile appeared at the root, above it or along this relative path.
    let root = source.held_root()?;
    let parent = Source::parent_from(root.clone(), &item.relative)?;
    if target.delete_after && parent.directory_identity()? != item.parent {
        // The cleanup decision belongs to the old directory. Inventory all
        // owners again even if the new entry has the same size and mtime.
        return Ok(Outcome::ChangedBeforeUpload(item.fingerprint, None));
    }
    let album = source.album_for(&item.relative)?;
    let matches = target.matching(item);
    let retry_cleanup = target.retries_cleanup(item);
    let prior = cleanup::previous(cleanup_history.as_deref(), &target);
    let mut edited = None;
    if matches.is_some()
        && !retry_cleanup
        && !item.baseline_only
        && let Some((_, expected)) = prior
    {
        edited = cleanup::compare(&parent, &item.relative, item.fingerprint, expected)?;
    }
    if let Some(entry) = matches
        && !retry_cleanup
        && edited.is_none()
    {
        let mut current = &entry.album_name;
        for desired in std::iter::once(&album).chain(&target.also_assign) {
            if desired.is_empty() && target.keep_album {
                continue;
            }
            if current != desired {
                if let Some(id) = album_asset(desired, entry.asset_id.as_deref(), false)? {
                    http.assign(desired, id).await?;
                }
                current = desired;
            }
        }
        if *current != entry.album_name {
            let mut updated = entry.clone();
            updated.album_name.clone_from(current);
            updated.last_synchronized_at_utc = utc(SystemTime::now())?;
            let row = target
                .mapping
                .validate_stored(&updated)
                .map_err(io::Error::other)?;
            let next = if let (Some((_, token)), Some(journal)) =
                (prior, cleanup_history.as_deref_mut())
            {
                Some(cleanup::prepare(journal, prior, &row, token)?)
            } else {
                None
            };
            target.commit(storage, MappingWrite::MappingOnly(row))?;
            if let (Some((old, _)), Some(journal)) = (prior, cleanup_history)
                && Some(old) != next
            {
                journal.forget(&old);
            }
        }
        return Ok(Outcome::Unchanged);
    }
    if !retry_cleanup && item.baseline_only {
        return Ok(Outcome::Initial);
    }

    let name = item
        .relative
        .file_name()
        .and_then(OsStr::to_str)
        .ok_or_else(|| io::Error::other("invalid media filename"))?;
    let selected = match edited {
        Some(file) => file,
        None => parent.open_file(OsStr::new(name))?,
    };
    if let Some((id, change)) = source
        .removal_replacements
        .get(&source.path_key(&item.relative))
        && (selected.identity() != *id
            || selected.change_stamp()? != *change
            || !selected.is_current_single_link()?)
    {
        return Err(reconcile::problem(
            "the replacement changed after comparison; both files retained",
        ));
    }
    let pending_change = |file: &VerifiedFile| -> io::Result<Option<pending::Token>> {
        let Some((_, expected)) = item.pending_stamp else {
            return Ok(None);
        };
        let current = pending::stamp(
            root.directory_identity()?,
            file.identity(),
            file.change_stamp()?,
        );
        Ok((current != expected).then_some(current))
    };
    if let Some(current) = pending_change(&selected)? {
        // A replacement since this inventory needs its own observation before transfer.
        return Ok(Outcome::ChangedBeforeUpload(
            Fingerprint::read(&selected)?,
            Some(current),
        ));
    }
    let fingerprint = Fingerprint::read(&selected)?;
    if fingerprint != item.fingerprint || !selected.is_current_entry()? {
        return Ok(Outcome::ChangedBeforeUpload(fingerprint, None));
    }
    if retry_cleanup {
        // An open editor must not cause another full upload and download
        // every cleanup interval. The final digest needs its own fresh guard.
        selected.check_upload_cleanup()?;
    }
    let created = match selected.metadata()?.created() {
        Ok(time) => utc(time)?,
        #[cfg(target_os = "linux")]
        Err(e) if e.kind() == io::ErrorKind::Unsupported => item.fingerprint.modified,
        Err(e) => return Err(e.into()),
    };
    let full = source.path.join(&item.relative);
    let display = full
        .to_str()
        .ok_or_else(|| io::Error::other("invalid upload display path"))?;
    let media = Arc::new(Mutex::new(selected));
    let info = UploadInfo {
        display_path: display,
        filename: name,
        length: item.fingerprint.size,
        created_ticks: created.ticks(),
        modified_ticks: item.fingerprint.modified.ticks(),
    };
    let still_selected = |file: &VerifiedFile| -> io::Result<bool> {
        Ok(file.is_current_entry()?
            && Fingerprint::read(file)? == item.fingerprint
            && source.parent(&item.relative)?.same_directory(&parent)?
            && source.check_root(&root)?)
    };
    let verify_local = |file: &mut VerifiedFile, original: &str| -> Result<(), Failure> {
        if !file.is_current_single_link()?
            || repairs::digest(file)? != original
            || !still_selected(file)?
        {
            return Err(reconcile::problem(
                "The local file or its contents differ from the verified Immich original; local file retained",
            ));
        }
        Ok(())
    };
    let cleanup_albums =
        (retry_cleanup || target.shared_cleanup).then_some(target.also_assign.as_slice());
    let ConfirmedUpload {
        asset,
        original_digest,
        album_id,
    } = progress
        .transfer(
            TransferDirection::Upload,
            &full,
            upload_and_confirm(
                http,
                &media,
                info,
                &album,
                target.delete_after,
                cleanup_albums,
                verify_local,
            ),
        )
        .await?;
    if asset.as_deref().is_none_or(|id| id.trim().is_empty()) && target.shared {
        return Err(Failure {
            message: "Immich returned no asset ID for the overlapping upload sources".into(),
            retry: true,
        });
    }
    let mut selected = media
        .lock()
        .map_err(|_| io::Error::other("upload reader interrupted"))?;
    // A writer may have restored both length and mtime while Immich was replying.
    if !still_selected(&selected)? || pending_change(&selected)?.is_some() {
        return Ok(Outcome::ChangedAfterUpload);
    }
    if let Some(original) = &original_digest {
        verify_local(&mut selected, original)?;
    }
    let completed = utc(SystemTime::now())?;
    let row = target
        .mapping
        .validate_entry(RawEntry {
            account_scope: Some(account.to_owned()),
            source_path: target.source.to_str().map(str::to_owned),
            relative_path: Some(target.relative.clone()),
            asset_id: asset.clone(),
            album_name: Some(album.clone()),
            file_size: i64::try_from(item.fingerprint.size).map_err(io::Error::other)?,
            last_write_time_utc: item.fingerprint.modified,
            direction: TransferDirection::Upload as i32,
            status: EntryStatus::Synchronized as i32,
            last_synchronized_at_utc: completed,
            tombstone_expires_at_utc: None,
        })
        .map_err(io::Error::other)?;
    let next = if let (Some(original), Some(journal)) =
        (&original_digest, cleanup_history.as_deref_mut())
    {
        Some(cleanup::prepare(
            journal,
            prior,
            &row,
            cleanup::token(original),
        )?)
    } else {
        None
    };
    target.commit(storage, MappingWrite::CompletedTransfer(row))?;
    if let (Some((old, _)), Some(journal)) = (prior, cleanup_history.as_deref_mut())
        && Some(old) != next
    {
        journal.forget(&old);
    }
    (progress.observer.completed)(CompletedTransfer::Uploaded {
        path: &full,
        album: &album,
        asset_id: asset.as_deref(),
    });
    if let Some(original) = original_digest {
        // A committed upload remains a completed transfer if a subsequent local
        // operation fails. Each cleanup retry must upload and verify a fresh lease.
        let cleanup = (|| -> Result<(), Failure> {
            // The mapping commit may have stalled while the bytes changed in place.
            selected.delete_after_upload(|file| verify_local(file, &original))?;
            let key = target
                .mapping
                .file(&target.relative)
                .map_err(io::Error::other)?;
            committed(storage.try_delete_mapping(key))?;
            if let (Some(key), Some(journal)) = (next, cleanup_history) {
                journal.forget(&key);
            }
            Ok(())
        })();
        source.remember_replaced_deletion(target.existing.take(), completed);
        return Ok(Outcome::Uploaded(cleanup.err().map(|error| {
            format!(
                "The upload was recorded, but local cleanup could not finish: {}",
                error.message
            )
        })));
    }
    source.remember_replaced_deletion(target.existing.take(), completed);
    if source.sync
        && let Some(id) = asset
    {
        source.remember_local(
            &item.relative,
            &parent,
            &id,
            item.fingerprint,
            completed,
            moves::LocalFile::Transferred(&selected),
        );
        if let (Some(journal), Some(album_id)) = (membership, album_id)
            && !source.album.is_empty()
            && target.source == source.path
        {
            let observation = (|| -> io::Result<bool> {
                if !selected.is_current_single_link()? {
                    return Ok(false);
                }
                let key = target
                    .mapping
                    .file(&target.relative)
                    .map_err(io::Error::other)?;
                if let Some(row) = committed(storage.try_get_mapping(key, READ_ONE))?
                    && row.asset_id.as_deref() == Some(&id)
                    && row.last_synchronized_at_utc == completed
                {
                    source.record_upload_member(journal, &album_id, &row, &parent, &selected)?;
                }
                Ok(true)
            })();
            source.membership_observed(observation);
        }
    }
    Ok(Outcome::Uploaded(None))
}
