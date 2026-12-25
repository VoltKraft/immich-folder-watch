//! Reconcile a complete remote inventory with a pinned watch root.
use super::*;
use ifw_http::RemoteAsset;
use ifw_persistence::SyncEntry;
use std::{
    collections::HashSet,
    io::{Read, Write},
};
mod literal_albums;
mod selection;
pub(super) use literal_albums::GuardedAlbums;

const DISK_RESERVE: u64 = 1024 * 1024 * 1024;
const RESERVE_MESSAGE: &str = "The download would exhaust the configured free-space reserve.";
// The earlier byte count is a hint. An original can shrink without changing its ID.
const RESERVE_ORIGINAL_RECHECK: Duration = Duration::from_secs(60);
pub(super) const READ_SOURCE: MappingReadBudget = MappingReadBudget {
    max_rows: SCAN_LIMIT,
    max_bytes: 64 << 20,
};

#[derive(Clone, Copy)]
pub(super) struct OtherSources<'a> {
    pub(super) before: &'a [Source],
    pub(super) after: &'a [Source],
}

impl OtherSources<'_> {
    fn check_album_mirror(
        self,
        parent: &Directory,
        file: &VerifiedFile,
        remaining: &mut usize,
    ) -> io::Result<()> {
        let parent_id = parent.directory_identity()?;
        for peer in self.before.iter().chain(self.after) {
            let held = peer
                .root
                .as_ref()
                .ok_or_else(|| io::Error::other("another watch root is unavailable"))?;
            // Separate root names can still reach this directory or the same
            // single-link file through a mounted entry under another name.
            if (peer.sync && !peer.sync_inventory_complete)
                || peer.contains_album_mirror(held, Path::new(""), parent_id, file, remaining)?
                || !peer.check_root(held)?
            {
                return Err(io::Error::other(
                    "another source can address this album mirror",
                ));
            }
        }
        Ok(())
    }

    fn owns_mapping(self, source: &Source, row: &SyncEntry) -> bool {
        self.before.iter().chain(self.after).any(|peer| {
            peer.sync
                && peer.root.is_some()
                && source.root_path == peer.root_path
                && peer.selects_sync_mapping(Path::new(&row.relative_path), &row.album_name)
        })
    }

    /// Read-only ownership check across multiple flat roots and album memberships.
    /// Require one live filesystem and exactly one selected location. A cross-volume copy followed by unlink has no stable
    /// file identity at the destination and cannot prove a local deletion.
    pub(super) async fn check_exclusive_asset(
        self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        source: &Source,
        root: &Directory,
        row: &SyncEntry,
    ) -> Result<(), Failure> {
        if self.before.iter().chain(self.after).any(|peer| !peer.sync) {
            return Err(problem(
                "filtered move has an upload-only peer; remote original retained",
            ));
        }
        self.check_sync_peers(storage, source, root, row)?;
        Self::check_memberships(http, row).await
    }

    fn check_sync_peers(
        self,
        storage: &StorageHandle,
        source: &Source,
        root: &Directory,
        row: &SyncEntry,
    ) -> Result<(), Failure> {
        let asset = row
            .asset_id
            .as_deref()
            .ok_or_else(|| problem("missing asset identity"))?;
        let ambiguous =
            || problem("other sources or albums make deletion ambiguous; remote original retained");
        if source.album.is_empty() && !(self.before.is_empty() && self.after.is_empty()) {
            return Err(ambiguous());
        }
        let selected = source.path_key(&std::fs::canonicalize(&source.path)?);
        let volume = root.directory_identity()?.to_bytes();
        for peer in self.before.iter().chain(self.after).filter(|s| s.sync) {
            let Some(held) = &peer.root else {
                return Err(ambiguous());
            };
            let other = peer.path_key(&std::fs::canonicalize(&peer.path)?);
            if peer.album.is_empty()
                || peer.album == source.album
                || selected.starts_with(&other)
                || other.starts_with(&selected)
                || !peer.check_root(held)?
                || root.same_directory(held)?
                || held.directory_identity()?.to_bytes()[..8] != volume[..8]
            {
                return Err(ambiguous());
            }
            let mut conflict = false;
            let selected = peer.selected_history(storage, |row, _| {
                conflict |= row.asset_id.as_deref().is_none_or(|id| id == asset);
                false
            })?;
            if conflict
                || !peer.local_changes_settled(held, &selected.mappings, &mut HashMap::new())?
            {
                return Err(ambiguous());
            }
        }
        Ok(())
    }

    async fn check_memberships(http: &AccessHttp<'_>, row: &SyncEntry) -> Result<(), Failure> {
        let asset = row
            .asset_id
            .as_deref()
            .ok_or_else(|| problem("missing asset identity"))?;
        let ambiguous =
            || problem("other sources or albums make deletion ambiguous; remote original retained");
        // An asset can have another membership even if its second album has
        // no configured source and therefore no local mapping.
        let mut matched = row.album_name.is_empty()
            && http
                .unassigned_assets()
                .await?
                .iter()
                .any(|r| r.id == asset);
        let mut remaining = SCAN_LIMIT;
        let albums = http.list_albums().await?;
        if !row.album_name.is_empty()
            && albums
                .iter()
                .filter(|(_, name)| name == &row.album_name)
                .count()
                != 1
        {
            return Err(ambiguous());
        }
        for (id, name) in albums {
            let rows = http.album_assets(&id).await?;
            remaining = remaining.checked_sub(rows.len()).ok_or_else(ambiguous)?;
            if rows.iter().any(|row| row.id == asset) {
                if matched || name != row.album_name {
                    return Err(ambiguous());
                }
                matched = true;
            }
        }
        if !matched {
            return Err(ambiguous());
        }
        Ok(())
    }
}

pub(super) struct RemoteFile {
    pub(super) path: PathBuf,
    pub(super) album: String,
    pub(super) asset: RemoteAsset,
    present: bool,
}

#[derive(Default)]
struct AlbumDirectories {
    names: HashMap<PathBuf, Option<String>>,
    by_id: HashMap<String, PathBuf>,
    ambiguous: bool,
    unusable_ids: Vec<String>,
}

impl AlbumDirectories {
    fn complete(&self) -> bool {
        !self.ambiguous && self.unusable_ids.is_empty()
    }
}

pub(super) struct Inventory {
    root: Directory,
    albums: Vec<(String, String)>,
    directories: AlbumDirectories,
    files: Vec<RemoteFile>,
    ids: HashSet<String>,
    flat_found: bool,
    complete: bool,
    former_layouts: Vec<literal_albums::FormerLayout>,
}

impl RemoteFile {
    fn bytes(&self) -> usize {
        256 + self.path.as_os_str().len()
            + self.album.len()
            + self.asset.id.len()
            + self.asset.filename.len()
    }
}

struct Pull {
    source: usize,
    remote: RemoteFile,
    rowid: Option<i64>,
    compare_existing: bool,
    mapped_original: bool,
    previous_album: Option<String>,
    retry: Option<PullRetry>,
}

pub(super) struct FailedDownload {
    source: usize,
    destination: PathBuf,
    id: String,
    space: Option<SpaceWait>,
}

#[derive(Clone, Copy)]
struct PullRetry {
    order: usize,
    space: Option<SpaceWait>,
}

#[derive(Clone, Copy)]
struct SpaceWait {
    check_at: Instant,
    refresh_at: Instant,
    original_prefix: u64,
}

impl SpaceWait {
    fn new(now: Instant, original_prefix: u64) -> Self {
        Self {
            check_at: now + ALBUM_POLL_INTERVAL,
            refresh_at: now + RESERVE_ORIGINAL_RECHECK,
            original_prefix,
        }
    }

    fn still_waiting(
        mut self,
        now: Instant,
        available: impl FnOnce() -> io::Result<u64>,
    ) -> io::Result<Option<Self>> {
        if now >= self.check_at {
            let headroom = available()?.checked_sub(DISK_RESERVE);
            if headroom.is_some_and(|n| n >= self.original_prefix || now >= self.refresh_at) {
                return Ok(None);
            }
            self.check_at = now + ALBUM_POLL_INTERVAL;
            if now < self.refresh_at {
                self.check_at = self.check_at.min(self.refresh_at);
            }
        }
        Ok(Some(self))
    }
}

enum DeleteKind {
    MissingLocal { unique: bool },
    MissingRemote,
}
struct DeleteCheck {
    source: usize,
    path: PathBuf,
    rowid: i64,
    asset_id: Option<String>,
    synchronized_at: UtcTicks,
    kind: DeleteKind,
}

struct AlbumCheckBudget {
    before_download: usize,
    before_rename: usize,
}

#[derive(Default)]
struct Budget {
    count: usize,
    bytes: usize,
}
impl Budget {
    fn exceeded(&self) -> bool {
        self.count > SCAN_LIMIT || self.bytes > READ_SOURCE.max_bytes
    }
    fn add(&mut self, count: usize, bytes: usize) -> Result<(), Failure> {
        self.count = self.count.saturating_add(count);
        self.bytes = self.bytes.saturating_add(bytes);
        if self.exceeded() {
            return Err(problem("combined sync inventory exceeds its size limit"));
        }
        Ok(())
    }
}

/// An upload can replace the only SQLite row for a recent deletion.
/// Like the shipping watcher, retain its original deadline in this session
/// even if the old asset has yet to appear in any remote inventory.
pub(super) struct ReplacedDeletion {
    asset_id: Option<String>,
    destination: PathBuf,
    expires: UtcTicks,
}

impl Source {
    pub(super) fn remember_replaced_deletion(
        &mut self,
        previous: Option<SyncEntry>,
        now: UtcTicks,
    ) {
        if let Some(row) = previous
            && row.status == EntryStatus::Tombstone
            && let Some(expires) = row.tombstone_expires_at_utc
            && expires > now
        {
            self.replaced_deletions.push(ReplacedDeletion {
                asset_id: row.asset_id,
                destination: self.destination_key(Path::new(&row.relative_path)),
                expires,
            });
        }
    }
}

#[derive(Default)]
struct Plan {
    pulls: Vec<Pull>,
    deletes: Vec<DeleteCheck>,
    budget: Budget,
}

impl Plan {
    /// Check the final destinations after any interrupted removal or rename
    /// has updated its mapping. The sets cannot outgrow the bounded pull plan.
    fn suppress_recent_deletions(
        &mut self,
        sources: &mut [Source],
        storage: &StorageHandle,
    ) -> io::Result<()> {
        let now = utc(SystemTime::now())?;
        for source in sources.iter_mut() {
            source.replaced_deletions.retain(|mark| mark.expires > now);
        }
        if self.pulls.is_empty() || (sources.len() == 1 && sources[0].replaced_deletions.is_empty())
        {
            return Ok(());
        }
        let mut ids = HashMap::new();
        // A replaced mark still excludes other claimants. The source that
        // committed the replacement must be able to sync its next edit.
        let mut paths = HashMap::new();
        for item in &self.pulls {
            ids.insert(item.remote.asset.id.clone(), None);
            paths.insert(
                sources[item.source].destination_key(&item.remote.path),
                None,
            );
        }
        // MappingSource binds the active account and configured root even
        // for upload-only folders and mirrors with no remote inventory.
        for (index, source) in sources.iter().enumerate() {
            for (position, mark) in source.replaced_deletions.iter().enumerate() {
                // Immich may return the old ID for a byte-identical upload.
                // Only its committed replacement at this exact path can
                // compare the original again before expiry.
                if let Some(id) = &mark.asset_id
                    && let Some(owner) = ids.get_mut(id)
                    && let Some((prior, slot)) = owner.replace((index, position))
                    && (prior != index
                        || source.replaced_deletions[slot].destination != mark.destination)
                {
                    ids.remove(id);
                }
                if let Some(owner) = paths.get_mut(&mark.destination)
                    && owner.replace(index).is_some_and(|prior| prior != index)
                {
                    paths.remove(&mark.destination);
                }
            }
            if sources.len() == 1 {
                // This source already applied its persisted marks locally.
                continue;
            }
            source.visit_history(storage, |row, _| {
                check_inventory_stop(&source.stop_requested)?;
                if row.status == EntryStatus::Tombstone
                    && row.tombstone_expires_at_utc.is_some_and(|end| end > now)
                {
                    if let Some(id) = row.asset_id {
                        ids.remove(&id);
                    }
                    paths.remove(&source.destination_key(Path::new(&row.relative_path)));
                }
                Ok(())
            })?;
        }
        self.pulls.retain(|item| {
            let source = &mut sources[item.source];
            let destination = source.destination_key(&item.remote.path);
            if ids.get(&item.remote.asset.id).is_some_and(|owner| {
                owner.is_none_or(|(index, slot)| {
                    index == item.source
                        && item.mapped_original
                        && source.replaced_deletions[slot].destination == destination
                })
            }) && paths.get(&destination).is_some_and(|owner| {
                owner.is_none_or(|index| index == item.source && item.mapped_original)
            }) {
                return true;
            }
            // A suppressed pull no longer claims the destination during
            // download ordering. Also protect it from an overlapping inbox.
            source.hold_deleted_path(&item.remote.path);
            false
        });
        Ok(())
    }

    fn pull(
        &mut self,
        source: usize,
        root: &Path,
        remote: RemoteFile,
        row: Option<&SyncEntry>,
        previous_album: Option<&str>,
    ) -> Result<(), Failure> {
        self.budget.add(
            1,
            remote.bytes()
                + root.as_os_str().len()
                + remote.path.as_os_str().len()
                + previous_album.map_or(0, str::len),
        )?;
        let compare_existing = remote.present
            && (previous_album.is_some()
                || row.is_none_or(|r| r.status != EntryStatus::Synchronized));
        self.pulls.push(Pull {
            source,
            mapped_original: remote.present
                && previous_album.is_none()
                && row.is_some_and(|r| {
                    r.status == EntryStatus::Synchronized
                        && r.asset_id.as_deref() == Some(&remote.asset.id)
                }),
            remote,
            rowid: row.map(|r| r.rowid),
            compare_existing,
            previous_album: previous_album.map(str::to_owned),
            retry: None,
        });
        Ok(())
    }

    fn deletion(
        &mut self,
        source: usize,
        row: &SyncEntry,
        kind: DeleteKind,
    ) -> Result<(), Failure> {
        self.budget.add(
            1,
            160 + row.relative_path.len() + row.asset_id.as_ref().map_or(0, String::len),
        )?;
        self.deletes.push(DeleteCheck {
            source,
            path: PathBuf::from(&row.relative_path),
            rowid: row.rowid,
            asset_id: row.asset_id.clone(),
            synchronized_at: row.last_synchronized_at_utc,
            kind,
        });
        Ok(())
    }
}

enum PullOutcome {
    Downloaded,
    Existing,
    Deferred,
    WaitingForSpace(SpaceWait),
}

impl UploadWorker {
    pub(super) async fn sync_downloads(
        &mut self,
        http: &AccessHttp<'_>,
        report: &mut ScanReport,
        observer: TransferObserver<'_>,
    ) -> HashMap<PathBuf, usize> {
        if let Some(history) = &self.removal_history {
            history.begin_inventory();
        }
        for source in &mut self.sources {
            source.sync_ready = false;
            source.sync_inventory_complete = false;
            source.blocked.clear();
            source.removal_guards.clear();
            source.removal_replacements.clear();
        }
        let mut inventories = Vec::new();
        let mut inventory_budget = Budget::default();
        let mut complete = true;
        for (index, source) in self.sources.iter_mut().enumerate().filter(|(_, s)| s.sync) {
            match source
                .remote_inventory(http, &self.storage, report, &mut inventory_budget)
                .await
            {
                Ok(inventory) => {
                    complete &= inventory.complete
                        && inventory.directories.complete()
                        && (source.album.is_empty() || inventory.flat_found);
                    inventories.push((index, inventory));
                }
                Err(error) => {
                    complete = false;
                    report.error(&source.path, &error.message);
                    if inventory_budget.exceeded() {
                        return HashMap::new();
                    }
                }
            }
        }
        // Bind mounts or alternate Windows spellings can identify the same directory.
        let mut identities = HashMap::new();
        for source in &mut self.sources {
            if let Some(held) = &source.root {
                match held.directory_identity() {
                    Ok(identity) => {
                        let shared = identities
                            .entry(identity.to_bytes())
                            .or_insert_with(|| source.root_path.clone());
                        source.root_path.clone_from(shared);
                    }
                    Err(error) => {
                        complete = false;
                        report.error(&source.path, &error.to_string());
                    }
                }
            }
        }
        let roots: Vec<_> = self
            .sources
            .iter()
            .map(|s| s.path_key(&s.root_path))
            .collect();
        let mut plan = Plan::default();
        let inventories_complete = complete;
        complete &= inventories.iter().all(|(_, i)| i.former_layouts.is_empty());
        let (held_layouts, guarded_peers) = GuardedAlbums::conflicts(&self.sources);
        if self.previous_memberships_pending
            && let Some(journal) = &mut self.membership
        {
            match selection::retain_receipts(&self.sources, &self.storage, journal) {
                Ok(()) => self.previous_memberships_pending = false,
                Err(error) => {
                    report.deferred(Path::new("Album membership history"), &error.to_string())
                }
            }
        }
        for (index, inventory) in inventories {
            let (before, rest) = self.sources.split_at_mut(index);
            let (source, after) = rest.split_first_mut().expect("inventoried source");
            if guarded_peers.contains(&index) {
                report.deferred(&source.path, "another configured source has a disputed Linux album directory; overlapping source temporarily paused");
                continue;
            }
            let separate = !roots.iter().enumerate().any(|(i, peer)| {
                i != index && (roots[index].starts_with(peer) || peer.starts_with(&roots[index]))
            });
            let pulls = plan.pulls.len();
            let deletes = plan.deletes.len();
            let fully_listed = inventory.complete
                && inventory.directories.complete()
                && (source.album.is_empty() || inventory.flat_found);
            match source
                .prepare_pulls(
                    index,
                    inventory,
                    complete && separate,
                    inventories_complete && separate && !held_layouts.contains(&index),
                    http,
                    &self.storage,
                    self.membership.as_mut(),
                    self.removals.as_mut(),
                    self.removal_history.as_ref(),
                    OtherSources { before, after },
                    &mut plan,
                    report,
                )
                .await
            {
                Ok(ready) => {
                    source.sync_ready = ready;
                    source.sync_inventory_complete =
                        ready && fully_listed && source.suspended_album_names.is_none();
                    complete &= ready && source.suspended_album_names.is_none();
                }
                Err(error) => {
                    if self.stop_requested.load(Ordering::Acquire) {
                        return HashMap::new();
                    }
                    plan.pulls.truncate(pulls);
                    plan.deletes.truncate(deletes);
                    complete = false;
                    report.error(&source.path, &error.message);
                    if plan.budget.exceeded() {
                        for source in &mut self.sources {
                            source.sync_ready = false;
                            source.sync_inventory_complete = false;
                        }
                        return HashMap::new();
                    }
                }
            }
        }
        let guards = GuardedAlbums::observe(&self.sources);
        plan.pulls
            .retain(|p| guards.permits(&self.sources[p.source], p.source, &p.remote.path));
        if let Err(error) = plan.suppress_recent_deletions(&mut self.sources, &self.storage) {
            for item in &plan.pulls {
                self.sources[item.source].hold_deleted_path(&item.remote.path);
            }
            for source in &mut self.sources {
                source.sync_ready = false;
                source.sync_inventory_complete = false;
            }
            report.error(Path::new("Recent deletions"), &error.to_string());
            return HashMap::new();
        }
        if !self.layout_ready(report) {
            return HashMap::new();
        }
        let claimed = self
            .run_pulls(plan.pulls, &mut plan.budget, http, report, observer)
            .await;
        self.finish_membership_pass(report);
        if complete && !plan.deletes.is_empty() {
            // Transfers may have taken time since the peer roots were listed.
            for source in self.sources.iter().filter(|s| s.sync) {
                let current = source
                    .root
                    .as_ref()
                    .is_some_and(|root| source.check_root(root).unwrap_or(false));
                if !current {
                    report.error(
                        &source.path,
                        "a sync root changed after inventory; deletions deferred",
                    );
                    return claimed;
                }
            }
            self.run_deletion_checks(plan.deletes, http, report).await;
        }
        claimed
    }

    async fn run_pulls(
        &mut self,
        mut pulls: Vec<Pull>,
        budget: &mut Budget,
        http: &AccessHttp<'_>,
        report: &mut ScanReport,
        observer: TransferObserver<'_>,
    ) -> HashMap<PathBuf, usize> {
        // Stable ties retain the source, album and asset enumeration order.
        pulls.sort_by(|a, b| {
            let a = a.remote.asset.created.or(a.remote.asset.modified);
            let b = b.remote.asset.created.or(b.remote.asset.modified);
            a.is_none().cmp(&b.is_none()).then_with(|| {
                if self.oldest_first {
                    a.cmp(&b)
                } else {
                    b.cmp(&a)
                }
            })
        });
        let mut claimed = HashMap::new();
        pulls.retain(|item| {
            let source = &self.sources[item.source];
            if let std::collections::hash_map::Entry::Vacant(entry) =
                claimed.entry(source.destination_key(&item.remote.path))
            {
                entry.insert(item.source);
                true
            } else {
                false
            }
        });
        self.order_download_retries(&mut pulls, &claimed, budget, report);
        let candidates = pulls.iter().filter(|item| !item.remote.present).count();
        // Comparisons stream full originals too. Rotate their independent allowance
        // so recurring mismatches cannot starve later local files or new downloads.
        let comparisons = pulls.iter().filter(|item| item.compare_existing).count();
        let start = self.comparison_cursor.checked_rem(comparisons).unwrap_or(0);
        self.comparison_cursor = start + self.batch.min(comparisons);
        let mut comparison_slots =
            (0..comparisons).map(|index| (index + comparisons - start) % comparisons);
        let mut position = 0;
        let mut operation = TransferCounts {
            direction: TransferDirection::Download,
            processed: 0,
            total: candidates,
        };
        let mut available = self.batch;
        let mut failed_attempts = Vec::new();
        for item in pulls {
            let (before_sources, rest) = self.sources.split_at_mut(item.source);
            let (source, after_sources) = rest.split_first_mut().expect("inventoried source");
            let root = source.root.as_ref().expect("inventoried root").clone();
            position += usize::from(!item.remote.present);
            let progress = CandidateProgress {
                observer,
                position,
                candidates,
                operation,
            };
            let allow_comparison = item.compare_existing
                && comparison_slots
                    .next()
                    .is_some_and(|slot| slot < self.batch);
            let before = available;
            let previous_wait = item.retry.and_then(|retry| retry.space);
            let row = source.planned_row(&self.storage, &item.remote.path, item.rowid);
            let result = match (row, item.previous_album.as_deref()) {
                (Ok(Some(row)), Some(previous)) => {
                    if allow_comparison {
                        source
                            .adopt_album_selection(
                                http,
                                &self.storage,
                                &root,
                                &item.remote,
                                &row,
                                previous,
                                self.membership.as_mut(),
                                OtherSources {
                                    before: before_sources,
                                    after: after_sources,
                                },
                            )
                            .await
                    } else {
                        Ok(PullOutcome::Deferred)
                    }
                }
                (Ok(row), None) => {
                    source
                        .pull_file(
                            http,
                            &self.storage,
                            &self.account,
                            &root,
                            &item.remote,
                            row.as_ref(),
                            self.membership.as_mut(),
                            &progress,
                            &mut available,
                            allow_comparison,
                            previous_wait,
                        )
                        .await
                }
                (Ok(None), Some(_)) => Err(problem("previous album mapping no longer exists")),
                (Err(error), _) => Err(error),
            };
            let used_slot = before != available;
            if !item.remote.present && (used_slot || result.is_err()) {
                operation.processed += 1;
            }
            let retry = |space| FailedDownload {
                source: item.source,
                destination: source.destination_key(&item.remote.path),
                id: item.remote.asset.id,
                space,
            };
            match result {
                Ok(PullOutcome::Downloaded) => report.downloaded += 1,
                Ok(PullOutcome::Existing) => {
                    self.previous_memberships_pending |= item.previous_album.is_some();
                    continue;
                }
                Ok(PullOutcome::Deferred) => {
                    report.pending += 1;
                    if previous_wait.is_some() {
                        // Space returned, but another original got this batch slot.
                        report.revisit_download_space(Instant::now() + DEBOUNCE);
                    }
                    if item.retry.is_some() {
                        self.failed_downloads.push(retry(None));
                    }
                }
                Ok(PullOutcome::WaitingForSpace(wait)) => {
                    report.error(&source.path.join(&item.remote.path), RESERVE_MESSAGE);
                    report.revisit_download_space(wait.check_at);
                    if used_slot {
                        failed_attempts.push(retry(Some(wait)));
                    } else {
                        self.failed_downloads.push(retry(Some(wait)));
                    }
                }
                Err(error) => {
                    report.error(&source.path.join(&item.remote.path), &error.message);
                    if used_slot {
                        failed_attempts.push(retry(None));
                    } else if previous_wait.is_some() {
                        report.revisit_download_space(Instant::now() + ALBUM_POLL_INTERVAL);
                        self.failed_downloads.push(retry(previous_wait));
                    }
                }
            }
            source.blocked.insert(source.path_key(&item.remote.path));
        }
        self.failed_downloads.extend(failed_attempts);
        if operation.processed != 0 {
            self.last_operation = Some(operation);
        }
        claimed
    }

    fn order_download_retries(
        &mut self,
        pulls: &mut [Pull],
        claimed: &HashMap<PathBuf, usize>,
        budget: &mut Budget,
        report: &mut ScanReport,
    ) {
        if self.failed_downloads.is_empty() {
            return;
        }
        let previous = std::mem::take(&mut self.failed_downloads);
        let by_path: HashMap<_, _> = previous
            .iter()
            .enumerate()
            .map(|(order, failure)| (failure.destination.as_path(), (order, failure)))
            .collect();
        for item in pulls.iter_mut().filter(|item| !item.remote.present) {
            let path = self.sources[item.source].destination_key(&item.remote.path);
            if let Some(&(order, failure)) = by_path.get(path.as_path())
                && failure.id == item.remote.asset.id
            {
                item.retry = Some(PullRetry {
                    order,
                    space: failure.space,
                });
            }
        }
        // An unavailable album page cannot retire a known reserve refusal. Keep
        // unresolved pairs within the same count and byte limits as the plan.
        for failure in previous {
            if failure.space.is_some()
                && !self.sources[failure.source].sync_inventory_complete
                && !claimed.contains_key(&failure.destination)
                && budget
                    .add(
                        1,
                        256 + failure.destination.as_os_str().len() + failure.id.len(),
                    )
                    .is_ok()
            {
                self.failed_downloads.push(failure);
                report.revisit_download_space(Instant::now() + ALBUM_POLL_INTERVAL);
            }
        }
        // A stable sort keeps fresh originals in transfer order, ahead of the retry queue.
        pulls.sort_by_key(|item| item.retry.map(|retry| retry.order));
    }

    async fn run_deletion_checks(
        &mut self,
        deletes: Vec<DeleteCheck>,
        http: &AccessHttp<'_>,
        report: &mut ScanReport,
    ) {
        let mut album_budget = AlbumCheckBudget {
            before_download: SCAN_LIMIT,
            before_rename: SCAN_LIMIT,
        };
        let mut upload_budget = upload_peers::Budgets::default();
        for item in deletes {
            let (before, rest) = self.sources.split_at_mut(item.source);
            let (source, after) = rest.split_first_mut().expect("inventoried source");
            let root = source.root.as_ref().expect("inventoried root").clone();
            let result = async {
                let row = source
                    .planned_row(&self.storage, &item.path, Some(item.rowid))?
                    .ok_or_else(|| problem("missing mapped deletion"))?;
                if row.status != EntryStatus::Synchronized
                    || row.asset_id != item.asset_id
                    || row.last_synchronized_at_utc != item.synchronized_at
                    || !source.check_root(&root)?
                {
                    return Err(problem(
                        "mapping or watch root changed before deletion; originals retained",
                    ));
                }
                match item.kind {
                    DeleteKind::MissingLocal { unique } => {
                        if !unique {
                            return Err(problem("other changes, sources or memberships make local deletion ambiguous; remote original retained"));
                        }
                        let Some(mark) = source
                            .confirm_local_delete(
                                http,
                                &self.storage,
                                &root,
                                &row,
                                OtherSources { before, after },
                                &mut upload_budget,
                            )
                            .await?
                        else {
                            return Ok(false);
                        };
                        if !source.album.is_empty()
                            && let Some(journal) = self.removals.as_mut()
                        {
                            removal::record_local_trash(journal, &mark)?;
                        }
                        Ok(true)
                    }
                    DeleteKind::MissingRemote => source
                        .confirm_remote_delete(
                            http,
                            &self.storage,
                            self.membership.as_ref(),
                            self.removals.as_mut(),
                            &root,
                            &row,
                            OtherSources { before, after },
                            &mut album_budget,
                        )
                        .await
                        .map(|_| true),
                }
            }
            .await;
            match result {
                Ok(true) => (),
                Ok(false) => report.pending += 1,
                Err(error) => report.error(&source.path.join(&item.path), &error.message),
            }
        }
    }
}

pub(super) fn problem(message: &str) -> Failure {
    Failure {
        message: message.into(),
        retry: false,
    }
}

fn media_name(name: &str) -> bool {
    #[cfg(windows)]
    {
        if name.ends_with([' ', '.']) || name.contains(['<', '>', ':', '"', '|', '?', '*']) {
            return false;
        }
        let base = name
            .split('.')
            .next()
            .unwrap_or("")
            .trim_end()
            .to_uppercase();
        if matches!(&*base, "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$")
            || ["COM", "LPT"].into_iter().any(|p| {
                base.strip_prefix(p).is_some_and(|n| {
                    matches!(
                        n,
                        "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" | "¹" | "²" | "³"
                    )
                })
            })
        {
            return false;
        }
    }
    !name.trim().is_empty()
        && !name.bytes().any(|c| c.is_ascii_control())
        && safe_fs::validate_child(OsStr::new(name)).is_ok()
}

// The shipping worker compares Windows paths with StringComparer.OrdinalIgnoreCase.
#[cfg(any(windows, test))]
pub(super) fn ordinal_units(
    input: impl Iterator<Item = u16>,
    rules: &ifw_persistence::config_yaml::TextRules,
) -> Vec<u16> {
    let mut result = Vec::with_capacity(input.size_hint().0);
    for unit in char::decode_utf16(input) {
        match unit {
            Ok(value) => {
                result.extend_from_slice(rules.ordinal_scalar(value).encode_utf16(&mut [0; 2]))
            }
            Err(error) => result.push(error.unpaired_surrogate()),
        }
    }
    result
}

fn directory_spelling(name: &str) -> String {
    name.trim()
        .chars()
        .map(|c| {
            if c == '/' || (cfg!(windows) && "\\<>:\"|?*".contains(c)) {
                '_'
            } else {
                c
            }
        })
        .collect()
}

pub(super) fn checked_dir_name(name: &str) -> Result<PathBuf, Failure> {
    let text = directory_spelling(name);
    if safe_fs::internal_name(OsStr::new(name))
        || import_stage(OsStr::new(&text))
        || !media_name(&text)
    {
        return Err(problem(
            "album name cannot be represented by a safe local directory",
        ));
    }
    Ok(PathBuf::from(text))
}

impl Inventory {
    fn new(root: Directory) -> Self {
        Self {
            root,
            albums: Vec::new(),
            directories: AlbumDirectories::default(),
            files: Vec::new(),
            ids: HashSet::new(),
            flat_found: false,
            complete: true,
            former_layouts: Vec::new(),
        }
    }

    fn leaf_present(&self, folder: &Path, filename: &OsStr) -> io::Result<bool> {
        let folder = folder.as_os_str();
        if folder.is_empty() {
            return self.root.entry_present(filename);
        }
        if self.root.entry_present(folder)? {
            return self.root.media_child(folder)?.entry_present(filename);
        }
        // A missing album folder proves absence, but says nothing about whether
        // the volume accepts this leaf. Check it on the held root before allowing
        // changes that require a complete inventory. Never create a directory here.
        self.root.entry_present(filename)?;
        Ok(false)
    }

    fn destination(
        &self,
        source: &Source,
        folder: &Path,
        filename: &str,
    ) -> io::Result<Option<(PathBuf, bool)>> {
        if !media_name(filename) {
            return Ok(None);
        }
        let path = folder.join(filename);
        let present = source.selects_sync_file(&path)
            && !source.former_album_paths.contains(folder)
            && match self.leaf_present(folder, OsStr::new(filename)) {
                Ok(present) => present,
                // The native filesystem can impose additional limits on a leaf.
                Err(error) if error.kind() == io::ErrorKind::InvalidFilename => return Ok(None),
                Err(error) => return Err(error),
            };
        Ok(Some((path, present)))
    }

    fn append_album(
        &mut self,
        source: &Source,
        folder: &Path,
        album: &str,
        assets: Vec<RemoteAsset>,
        budget: &mut Budget,
        report: &mut ScanReport,
    ) -> Result<(), Failure> {
        if self.files.len().saturating_add(assets.len()) > SCAN_LIMIT {
            return Err(problem("remote source inventory exceeds its size limit"));
        }
        for asset in assets {
            // Charge every returned asset, including an unrepresentable name,
            // before retaining its ID or constructing a local path.
            budget.add(
                1,
                304 + folder.as_os_str().len()
                    + usize::from(!folder.as_os_str().is_empty())
                    + album.len()
                    + 2 * asset.id.len()
                    + 2 * asset.filename.len(),
            )?;
            let Some((path, present)) = self.destination(source, folder, &asset.filename)? else {
                self.complete = false;
                let preview: String = asset.filename.chars().take(80).collect();
                report.error(
                    &source.path.join(folder),
                    &format!("remote asset has an unsafe filename {preview:?}; download skipped"),
                );
                self.ids.insert(asset.id);
                continue;
            };
            self.ids.insert(asset.id.clone());
            self.files.push(RemoteFile {
                present,
                path,
                album: album.to_owned(),
                asset,
            });
        }
        Ok(())
    }
}

struct SelectedHistory {
    mappings: HashMap<PathBuf, SyncEntry>,
    excluded: HashSet<PathBuf>,
}

impl Source {
    /// Reserve every excluded name against aliases and reuse. Keep the
    /// entire row for any path the current filter could match (even if
    /// its album changed) and any other evidence needed by this pass.
    fn selected_history(
        &self,
        storage: &StorageHandle,
        evidence: impl FnMut(&SyncEntry, &Path) -> bool,
    ) -> io::Result<SelectedHistory> {
        self.selected_history_under(storage, None, evidence)
    }

    pub(super) fn selected_album_rows(
        &self,
        storage: &StorageHandle,
        folder: &Path,
    ) -> io::Result<HashMap<PathBuf, SyncEntry>> {
        let key = self.path_key(folder);
        Ok(self
            .selected_history_under(storage, Some(&key), |_, _| false)?
            .mappings)
    }

    fn selected_history_under(
        &self,
        storage: &StorageHandle,
        folder: Option<&Path>,
        mut evidence: impl FnMut(&SyncEntry, &Path) -> bool,
    ) -> io::Result<SelectedHistory> {
        let mut excluded = HashSet::new();
        let mut space = READ_SOURCE.max_bytes;
        let duplicate = || io::Error::other("multiple stored mappings select the same local path");
        let rows = self.history_subset(storage, |row| {
            // A rename prepares its rows before changing either directory
            // or album. Applying those rows must finish without cancellation.
            check_inventory_stop(&self.stop_requested)?;
            let path = Path::new(&row.relative_path);
            let key = self.path_key(path);
            if folder.is_some_and(|prefix| !key.starts_with(prefix)) {
                return Ok(false);
            }
            if evidence(row, &key) || self.selects_sync_file(path) {
                return Ok(true);
            }
            space = space
                .checked_sub(size_of::<PathBuf>() + key.as_os_str().len())
                .ok_or_else(|| {
                    io::Error::other("excluded mapping names exceed the scan byte budget")
                })?;
            if !excluded.insert(key) {
                return Err(duplicate());
            }
            Ok(false)
        })?;
        let mappings = self.index_mappings(rows)?;
        if mappings.keys().any(|key| excluded.contains(key)) {
            return Err(duplicate());
        }
        Ok(SelectedHistory { mappings, excluded })
    }

    /// Accumulate private evidence only. Any failure invalidates all earlier
    /// pages, so the caller may publish results only on successful return.
    fn visit_history(
        &self,
        storage: &StorageHandle,
        mut visit: impl FnMut(SyncEntry, usize) -> io::Result<()>,
    ) -> io::Result<()> {
        let source = self.mapping()?;
        let mut cursor = None;
        loop {
            let page = committed(storage.try_get_source_page(source.clone(), cursor))?;
            for (row, cost) in page.entries {
                visit(row, cost)?;
            }
            let Some(next) = page.next else {
                return Ok(());
            };
            cursor = Some(next);
        }
    }

    /// Keep the existing limit for retained records.
    pub(super) fn history_subset(
        &self,
        storage: &StorageHandle,
        mut retain: impl FnMut(&SyncEntry) -> io::Result<bool>,
    ) -> io::Result<Vec<SyncEntry>> {
        let mut budget = READ_SOURCE;
        let mut selected = Vec::new();
        self.visit_history(storage, |row, cost| {
            if retain(&row)? {
                let limit = || io::Error::other("mapping read exceeds its resource limit");
                budget.max_rows = budget.max_rows.checked_sub(1).ok_or_else(limit)?;
                budget.max_bytes = budget.max_bytes.checked_sub(cost).ok_or_else(limit)?;
                selected.push(row);
            }
            Ok(())
        })?;
        Ok(selected)
    }

    pub(super) fn path_key(&self, path: &Path) -> PathBuf {
        #[cfg(windows)]
        {
            use std::{
                ffi::OsString,
                os::windows::ffi::{OsStrExt, OsStringExt},
            };
            let units = ordinal_units(path.as_os_str().encode_wide(), self.text_profile.rules());
            PathBuf::from(OsString::from_wide(&units))
        }
        #[cfg(not(windows))]
        {
            path.to_owned()
        }
    }

    pub(super) fn destination_key(&self, relative: &Path) -> PathBuf {
        self.path_key(&self.root_path.join(relative))
    }

    fn hold_deleted_path(&mut self, relative: &Path) {
        let key = self.path_key(relative);
        self.blocked.insert(key.clone());
        self.removal_guards.insert(key);
    }

    fn planned_row(
        &self,
        storage: &StorageHandle,
        path: &Path,
        rowid: Option<i64>,
    ) -> Result<Option<SyncEntry>, Failure> {
        let text = path
            .to_str()
            .ok_or_else(|| problem("invalid remote destination path"))?;
        let key = self
            .mapping()?
            .clone()
            .file(text)
            .map_err(io::Error::other)?;
        let row = committed(storage.try_get_mapping(key, READ_ONE))?;
        if row.as_ref().map(|r| r.rowid) != rowid {
            return Err(problem(
                "the file mapping changed after the remote inventory",
            ));
        }
        Ok(row)
    }

    pub(super) fn index_mappings(
        &self,
        rows: Vec<SyncEntry>,
    ) -> io::Result<HashMap<PathBuf, SyncEntry>> {
        let mut mappings = HashMap::with_capacity(rows.len());
        for row in rows {
            let key = self.path_key(Path::new(&row.relative_path));
            if mappings.insert(key, row).is_some() {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "multiple stored mappings select the same local path",
                ));
            }
        }
        Ok(mappings)
    }

    pub(super) fn selects_sync_file(&self, path: &Path) -> bool {
        (self.recursive || path.components().count() == 1)
            && path
                .components()
                .all(|part| matches!(part, Component::Normal(_)))
            && self.filter.file(path)
    }

    pub(super) fn selects_sync_mapping(&self, path: &Path, album: &str) -> bool {
        if !self.selects_sync_file(path) {
            return false;
        }
        let mut parts = path.components();
        if self.album.is_empty()
            && let Some(folder) = parts.next()
            && parts.next().is_some()
        {
            return self
                .album_names
                .get(&self.path_key(Path::new(folder.as_os_str())))
                .and_then(Option::as_ref)
                .is_some_and(|name| name == album);
        }
        self.album == album
    }

    fn album_directories(
        &self,
        root: &Directory,
        albums: &[(String, String)],
        budget: &mut Budget,
        report: &mut ScanReport,
    ) -> Result<AlbumDirectories, Failure> {
        let mut directories = AlbumDirectories::default();
        for (id, name) in albums {
            let folder = if let Ok(path) = checked_dir_name(name) {
                if !self.filter.permits_album_directory(&path) {
                    continue;
                }
                // Test the component on the held volume even for an empty album.
                match root.entry_present(path.as_os_str()) {
                    Ok(_) => Some(path),
                    Err(error) if error.kind() == io::ErrorKind::InvalidFilename => None,
                    Err(error) => return Err(error.into()),
                }
            } else {
                None
            };
            let Some(folder) = folder else {
                budget.add(0, 32 + id.len())?;
                directories.unusable_ids.push(id.clone());
                let preview: String = name.chars().take(80).collect();
                report.error(&self.path, &format!(
                    "Immich album {preview:?} cannot be represented by a safe local directory; rename the album to resume its sync"
                ));
                // An earlier prototype flattened reserved components before
                // checking them. Protect that spelling as well as a witnessed
                // previous name against another album claiming the directory.
                let legacy = directory_spelling(name).replace('\\', "_");
                if media_name(&legacy) {
                    budget.add(0, 64 + legacy.len())?;
                    directories
                        .names
                        .insert(self.path_key(Path::new(&legacy)), None);
                }
                if let Some(prior) = self.server_folders.get(id) {
                    budget.add(0, 64 + prior.as_os_str().len())?;
                    directories.names.insert(self.path_key(prior), None);
                }
                continue;
            };
            budget.add(
                0,
                144 + id.len() + 2 * folder.as_os_str().len() + name.len(),
            )?;
            match directories.names.entry(self.path_key(&folder)) {
                std::collections::hash_map::Entry::Vacant(entry) => {
                    entry.insert(Some(name.clone()));
                }
                std::collections::hash_map::Entry::Occupied(mut entry) => {
                    if entry.get_mut().take().is_some() {
                        directories.ambiguous = true;
                        report.error(
                            &self.path.join(&folder),
                            "multiple Immich albums select the same local directory",
                        );
                    }
                }
            }
            directories.by_id.insert(id.clone(), folder);
        }
        if !directories.complete() {
            directories
                .by_id
                .retain(|_, folder| directories.names[&self.path_key(folder)].is_some());
        }
        Ok(directories)
    }

    /// Record initial destination presence while each fully listed album is admitted.
    /// A failed page never establishes absence for a destructive operation.
    async fn remote_inventory(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        report: &mut ScanReport,
        budget: &mut Budget,
    ) -> Result<Inventory, Failure> {
        let former_layouts = if cfg!(target_os = "linux") && self.album.is_empty() {
            literal_albums::former_layouts(self, storage)?
        } else {
            Vec::new()
        };
        let root = self.held_root()?;
        self.release_unlinked_files();
        self.rename_index.release_unlinked();
        let albums = http.list_albums().await?;
        for (id, name) in &albums {
            budget.add(0, 64 + id.len() + name.len())?;
        }
        let mut inventory = Inventory::new(root);
        inventory.former_layouts = former_layouts;
        let mut directories = AlbumDirectories::default();
        if self.album.is_empty() {
            // Complete the directory index before requesting any album's contents.
            directories = self.album_directories(&inventory.root, &albums, budget, report)?;
            match http.unassigned_assets().await {
                Ok(assets) => {
                    inventory.append_album(self, Path::new(""), "", assets, budget, report)?
                }
                Err(error) => {
                    inventory.complete = false;
                    report.error(&self.path, &error.to_string());
                }
            }
        }
        for (id, name) in &albums {
            let folder = if self.album.is_empty() {
                let Some(folder) = directories.by_id.get(id) else {
                    continue;
                };
                folder.as_path()
            } else {
                if *name != self.album {
                    continue;
                }
                if inventory.flat_found {
                    return Err(problem("multiple Immich albums match the configured name"));
                }
                inventory.flat_found = true;
                Path::new("")
            };
            match http.album_assets(id).await {
                Ok(assets) => inventory.append_album(self, folder, name, assets, budget, report)?,
                Err(error) => {
                    inventory.complete = false;
                    report.error(&self.path.join(folder), &error.to_string());
                }
            }
        }
        if !self.album.is_empty() && !inventory.flat_found {
            // Only a successful list can establish that the album is missing.
            // Keep the source available for the first upload that creates it.
            let album = if self.album.len() <= 4096 {
                &self.album
            } else {
                "[album name too long to display]"
            };
            let message = format!(
                "The configured Immich album '{album}' does not exist. Choose an existing album to download its files, or clear the album name to synchronize all albums and unassigned assets. Uploading a local file will create the configured album."
            );
            report.report_failure(&self.path, &message);
            report.sync_error = Some(message);
        }
        if !directories.unusable_ids.is_empty() || self.suspended_album_names.is_some() {
            self.check_historical_directories(&mut directories, &inventory, http, storage, report)
                .await?;
        }
        inventory.directories = directories;
        inventory.albums = albums;
        Ok(inventory)
    }

    // On a cold restart an old row records the remote title and asset ID, but
    // does not record an album ID. A different album may now own that title.
    async fn check_historical_directories(
        &self,
        directories: &mut AlbumDirectories,
        inventory: &Inventory,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        report: &mut ScanReport,
    ) -> Result<(), Failure> {
        // A live rename will vacate the old directory before another album
        // can use it. manage_folders verifies the original pin and contents,
        // and a refused move stops transfers for this source.
        let moving: HashSet<_> = self
            .server_folders
            .iter()
            .filter(|(id, prior)| {
                directories
                    .by_id
                    .get(*id)
                    .is_some_and(|dest| dest != *prior)
                    && self
                        .folders
                        .as_ref()
                        .is_some_and(|old| old.contains_key(*prior))
            })
            .map(|(_, prior)| self.path_key(prior))
            .collect();
        let cold: HashSet<_> = directories
            .by_id
            .iter()
            .filter(|(id, folder)| self.server_folders.get(*id) != Some(*folder))
            .map(|(_, folder)| self.path_key(folder))
            .filter(|folder| !moving.contains(folder))
            .filter(|folder| !self.former_album_paths.contains(folder))
            .collect();
        if cold.is_empty() {
            return Ok(());
        }
        let mut memberships: HashMap<&str, Option<&str>> = HashMap::new();
        for remote in &inventory.files {
            memberships
                .entry(&remote.asset.id)
                .and_modify(|name| *name = None)
                .or_insert(Some(&remote.album));
        }
        // A cold directory needs evidence for every synchronized mapping,
        // even one outside today's filter. Remember only borrowed keys from
        // the bounded directory and remote inventories, never a row per file.
        let mut rejected = std::collections::BTreeSet::new();
        let mut witnesses = HashMap::new();
        self.visit_history(storage, |row, _| {
            check_inventory_stop(&self.stop_requested)?;
            if row.status != EntryStatus::Synchronized {
                return Ok(());
            }
            let Some(folder) = Path::new(&row.relative_path)
                .parent()
                .and_then(|p| p.components().next())
                .and_then(|part| cold.get(&self.path_key(Path::new(part.as_os_str()))))
            else {
                return Ok(());
            };
            let Some(Some(name)) = directories.names.get(folder) else {
                return Ok(());
            };
            let proof = row
                .asset_id
                .as_deref()
                .and_then(|id| memberships.get_key_value(id));
            match proof {
                Some((&id, &Some(album))) if name == &row.album_name && name == album => {
                    witnesses.insert(id, folder);
                }
                _ => {
                    rejected.insert(folder);
                }
            }
            Ok(())
        })?;
        // A missing or oversized membership proof can only close previously
        // mapped folders. Keep the ordinary inventory budget for independent work.
        let mut membership_budget = Budget::default();
        'hidden: for id in &directories.unusable_ids {
            if witnesses.is_empty() {
                break;
            }
            let assets = match http.album_assets(id).await {
                Ok(assets) => assets,
                Err(_) => {
                    rejected.extend(witnesses.values().copied());
                    break;
                }
            };
            for asset in assets {
                if membership_budget
                    .add(1, 64 + asset.id.len() + asset.filename.len())
                    .is_err()
                {
                    rejected.extend(witnesses.values().copied());
                    break 'hidden;
                }
                if let Some(folder) = witnesses.remove(asset.id.as_str()) {
                    rejected.insert(folder);
                }
            }
        }
        for folder in rejected {
            report.error(&self.path.join(folder), "the previous album membership cannot verify this directory; existing files and mappings retained");
            directories.names.insert(folder.clone(), None);
            directories.ambiguous = true;
        }
        directories
            .by_id
            .retain(|_, folder| directories.names[&self.path_key(folder)].is_some());
        Ok(())
    }

    async fn bind_grouped_directories(
        &mut self,
        inventory: &mut Inventory,
        allow_changes: bool,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        budget: &mut Budget,
        report: &mut ScanReport,
    ) -> Result<bool, Failure> {
        let directories = &mut inventory.directories;
        let current = if (allow_changes || self.folder_handles_limited)
            && directories.unusable_ids.is_empty()
        {
            let current = albums::observe(
                &inventory.root,
                &self.filter,
                self.folders.as_ref(),
                &self.stop_requested,
            )?;
            self.folder_handles_limited = current.is_none();
            if self.folder_handles_limited {
                self.release_displaced_folders(&inventory.root, storage)?;
            }
            current
        } else {
            None
        };
        if self.folder_handles_limited {
            // Preserve the last complete observations and their album IDs. A
            // partial pass cannot recognize a moved or replaced album directory.
            self.suspended_album_names
                .get_or_insert_with(|| std::mem::take(&mut self.album_names));
            self.album_names.clear();
            for (id, path) in &directories.by_id {
                let key = self.path_key(path);
                if self.server_folders.get(id) == Some(path)
                    && let Some(Some(name)) = directories.names.get(&key)
                    && self.still_observes_folder(&inventory.root, path)?
                {
                    self.album_names.insert(key, Some(name.clone()));
                }
            }
            report.deferred(&self.path, "not enough file handles to verify all album folders; album changes are deferred while unassigned photos and verified albums can still sync");
            return Ok(false);
        }
        if !directories.unusable_ids.is_empty()
            || self.suspended_album_names.is_some() && !allow_changes
        {
            self.suspended_album_names
                .get_or_insert_with(|| std::mem::take(&mut self.album_names));
            for (id, prior) in &self.server_folders {
                if directories.by_id.get(id) != Some(prior) {
                    directories.names.insert(self.path_key(prior), None);
                    if let Some(dest) = directories.by_id.get(id) {
                        directories.names.insert(self.path_key(dest), None);
                    }
                }
            }
            self.album_names = std::mem::take(&mut directories.names);
            return Ok(false);
        }

        // Folder changes must use the names paired with the original pins.
        if let Some(previous) = &mut self.suspended_album_names {
            std::mem::swap(previous, &mut self.album_names);
        }
        let previous_folders = if let Some(current) = current {
            match self
                .manage_folders(
                    http,
                    storage,
                    &inventory.root,
                    &inventory.albums,
                    report,
                    current,
                )
                .await
            {
                Ok(previous) => previous,
                Err(error) => {
                    if let Some(previous) = &mut self.suspended_album_names {
                        std::mem::swap(previous, &mut self.album_names);
                    }
                    return Err(error);
                }
            }
        } else {
            None
        };
        let changed = previous_folders.is_some();
        if let Some(previous) = previous_folders {
            // Until the server confirms the new listing, keep the names and
            // physical directory observations that qualified the mutations.
            let recovering = self.suspended_album_names.is_some();
            self.suspended_album_names = Some(std::mem::take(&mut self.album_names));
            let after = self.folders.replace(previous);
            *directories = self.album_directories(
                &inventory.root,
                &http.list_albums().await?,
                budget,
                report,
            )?;
            if !directories.unusable_ids.is_empty() || recovering && !directories.complete() {
                self.album_names = std::mem::take(&mut directories.names);
                return Ok(true);
            }
            self.folders = after;
        }
        if allow_changes {
            self.rebaseline_album_folders = false;
        }
        self.suspended_album_names = None;
        self.server_folders = std::mem::take(&mut directories.by_id);
        self.album_names = std::mem::take(&mut directories.names);
        Ok(changed)
    }

    #[allow(clippy::too_many_arguments)]
    async fn prepare_pulls(
        &mut self,
        index: usize,
        mut inventory: Inventory,
        allow_changes: bool,
        allow_layout_change: bool,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        membership: Option<&mut pending::Journal>,
        removals: Option<&mut pending::Journal>,
        removal_history: Option<&AlbumRemovalHistory>,
        others: OtherSources<'_>,
        plan: &mut Plan,
        report: &mut ScanReport,
    ) -> Result<bool, Failure> {
        if !inventory.former_layouts.is_empty()
            && self
                .reconcile_former_layouts(
                    &mut inventory,
                    allow_layout_change,
                    http,
                    storage,
                    others,
                    report,
                )
                .await?
        {
            report.pending += 1;
            return Ok(false);
        }
        if self.album.is_empty()
            && self
                .bind_grouped_directories(
                    &mut inventory,
                    allow_changes,
                    http,
                    storage,
                    &mut plan.budget,
                    report,
                )
                .await?
        {
            report.pending += 1;
            return Ok(false);
        }
        let Inventory {
            root,
            albums,
            mut files,
            ids,
            flat_found,
            complete,
            ..
        } = inventory;
        let allow_changes = allow_changes && !self.folder_handles_limited;
        let named_albums = selection::named_albums(&albums);
        let flat_album = if complete && flat_found {
            albums
                .iter()
                .find(|(_, name)| *name == self.album)
                .map(|(id, _)| id.as_str())
        } else {
            None
        };
        self.flat_album_in_inventory = flat_album.is_some();
        if let Some(id) = flat_album
            && self.flat_album_id.as_deref() != Some(id)
        {
            // Membership belongs to one exact album, including after a same-name
            // recreation. Keep one ID per source regardless of its photo count.
            self.flat_album_id = Some(id.to_owned());
            for witness in self.confirmed.values_mut() {
                witness.observed_album = None;
            }
            self.rename_index.clear_album_membership();
        }
        if complete && self.suspended_album_names.is_none() && (self.album.is_empty() || flat_found)
        {
            self.recover_times(storage)?;
        }
        let member = match (flat_album, membership.as_deref()) {
            (Some(album), Some(journal)) if !journal.entries.is_empty() => {
                Some((album, journal, root.directory_identity()?))
            }
            _ => None,
        };
        // An excluded file may share a remote ID with a selected file.
        // Count such mappings even when their full payload is unnecessary.
        // This secondary index cannot exceed the remote inventory.
        let mut excluded_ids = HashMap::<String, usize>::new();
        let SelectedHistory {
            mut mappings,
            excluded,
        } = self.selected_history(storage, |row, key| {
            if self.confirmed.contains_key(key)
                || self.rename_index.contains(key)
                || member.is_some_and(|(album, journal, parent)| {
                    journal.entries.contains_key(&membership::mapping_key(
                        &self.resume_scope,
                        parent,
                        album,
                        row,
                    ))
                })
            {
                return true;
            }
            if let Some(id) = row.asset_id.as_ref().filter(|id| ids.contains(*id)) {
                if row.status != EntryStatus::Synchronized || row.tombstone_expires_at_utc.is_some()
                {
                    return true;
                }
                if !self.selects_sync_file(Path::new(&row.relative_path)) {
                    *excluded_ids.entry(id.clone()).or_default() += 1;
                }
            }
            false
        })?;
        let now = utc(SystemTime::now())?;
        let mut guarded_ids = HashSet::new();
        if !self.album.is_empty() || removals.as_ref().is_some_and(|j| !j.entries.is_empty()) {
            let mut check = removal::Inventory {
                root: &root,
                storage,
                removals,
                memberships: membership.as_deref(),
                history: removal_history,
                album: flat_album,
                assets: &ids,
                now,
            };
            for (key, row) in &mut mappings {
                if !self.selects_sync_mapping(Path::new(&row.relative_path), &row.album_name) {
                    continue;
                }
                let recovered = check.guard(self, key, row);
                match recovered {
                    Ok(false) => continue,
                    Ok(true) => (),
                    Err(error) => {
                        report.error(&self.path.join(&row.relative_path), &error.to_string())
                    }
                }
                self.blocked.insert(key.clone());
                self.removal_guards.insert(key.clone());
                if let Some(id) = &row.asset_id {
                    guarded_ids.insert(id.clone());
                }
            }
        }
        // Preserve the original membership key for a still-ambiguous tombstone.
        // Its old synchronization time cannot be recovered from the marked row.
        if self.removal_guards.is_empty()
            && let (Some(album), Some(journal)) = (flat_album, membership)
            && let Err(error) = self.retain_album_members(journal, &root, album, mappings.values())
        {
            self.membership_error = Some(error.to_string());
        }
        mappings.retain(|key, _| !self.removal_guards.contains(key));
        let tombstones: HashSet<_> = mappings
            .values()
            .filter(|row| row.tombstone_expires_at_utc.is_some_and(|end| end > now))
            .filter_map(|row| row.asset_id.clone())
            .collect();
        self.confirmed.retain(|path, prior| {
            mappings.get(path).is_some_and(|r| {
                r.status == EntryStatus::Synchronized && r.asset_id.as_ref() == Some(&prior.asset)
            })
        });
        let mut locations = HashMap::<String, usize>::new();
        for remote in &files {
            *locations.entry(remote.asset.id.clone()).or_default() += 1;
        }
        self.rename_index.retain(&mappings);
        if self
            .reconcile_index_moves(
                http,
                storage,
                &root,
                &mappings,
                &excluded,
                &excluded_ids,
                &files,
                others,
                allow_changes,
                report,
            )
            .await?
        {
            report.pending += 1;
            return Ok(false);
        }
        let deferred_renames = self.blocked.clone();
        if allow_changes
            && self
                .reconcile_moves(
                    http,
                    storage,
                    &root,
                    &mappings,
                    &locations,
                    &excluded_ids,
                    others,
                )
                .await?
        {
            report.pending += 1;
            return Ok(false);
        }
        // Immich retains its original filename after a local rename. A sole
        // persisted mapping in the same album continues to own its local name.
        let mut album_mappings: HashMap<(&str, &str), Option<&Path>> = HashMap::new();
        for row in mappings
            .values()
            .filter(|r| r.status == EntryStatus::Synchronized)
        {
            if let Some(id) = row.asset_id.as_deref() {
                let path = Path::new(&row.relative_path);
                if self.selects_sync_mapping(path, &row.album_name) {
                    album_mappings
                        .entry((id, &row.album_name))
                        .and_modify(|entry| *entry = None)
                        .or_insert(Some(path));
                }
            }
        }
        for remote in &mut files {
            if let Some(Some(path)) =
                album_mappings.get(&(remote.asset.id.as_str(), remote.album.as_str()))
                && remote.path != *path
            {
                remote.present = entry_present(&root, path)?;
                remote.path = path.to_path_buf();
            }
        }
        let mut names = HashMap::<PathBuf, (usize, bool)>::new();
        for remote in &files {
            let (count, occupied) = names.entry(self.path_key(&remote.path)).or_default();
            *count += 1;
            *occupied |= remote.present;
        }
        let mut mapped_ids = excluded_ids;
        for row in mappings
            .values()
            .filter(|r| r.status == EntryStatus::Synchronized)
        {
            if let Some(id) = row.asset_id.as_ref() {
                *mapped_ids.entry(id.clone()).or_default() += 1;
            }
        }
        self.missing_since.retain(|path, _| {
            self.confirmed.contains_key(path) || self.rename_index.contains(path)
        });
        for remote in files {
            let canonical = self.path_key(&remote.path);
            if remote.present {
                self.observe_live_name(&canonical);
            }
            if guarded_ids.contains(&remote.asset.id)
                || deferred_renames.contains(&canonical)
                || excluded.contains(&canonical)
            {
                continue;
            }
            let row = mappings.get(&canonical);
            if !self.selects_sync_mapping(&remote.path, &remote.album) {
                continue;
            }
            if tombstones.contains(&remote.asset.id)
                || row.is_some_and(|r| r.tombstone_expires_at_utc.is_some_and(|end| end > now))
            {
                self.hold_deleted_path(&remote.path);
                continue;
            }
            // An expired tombstone cannot reserve an empty name for the
            // previous album. An occupied legacy name can still need recovery.
            if let Some(row) = row.filter(|r| {
                (r.status == EntryStatus::Synchronized || remote.present)
                    && !self.selects_sync_mapping(Path::new(&r.relative_path), &r.album_name)
            }) {
                if allow_changes
                    && flat_album.is_some()
                    && remote.present
                    && names[&canonical].0 == 1
                    && row.status == EntryStatus::Synchronized
                    && row.tombstone_expires_at_utc.is_none()
                    && row.asset_id.as_deref() == Some(&remote.asset.id)
                    && mapped_ids.get(&remote.asset.id) == Some(&1)
                    && locations.get(&remote.asset.id) == Some(&1)
                    && Path::new(&row.relative_path) == remote.path
                    && !others.owns_mapping(self, row)
                    && let Some(Some(previous)) = named_albums.get(row.album_name.as_str())
                {
                    plan.pull(index, &self.root_path, remote, Some(row), Some(previous))?;
                    continue;
                }
                self.blocked.insert(canonical.clone());
                if !others.owns_mapping(self, row) {
                    self.removal_guards.insert(canonical);
                    report.error(&self.path.join(&remote.path), "local mapping belongs to the previous sync selection; both originals retained");
                }
                continue;
            }
            let (count, occupied) = names[&canonical];
            if count > 1 {
                let active = row.filter(|r| r.status == EntryStatus::Synchronized);
                if let Some(mapped) = active.and_then(|r| r.asset_id.as_deref()) {
                    if mapped != remote.asset.id {
                        continue;
                    }
                } else if occupied
                    || active.is_some()
                    || row.is_some_and(|r| r.tombstone_expires_at_utc.is_none())
                {
                    if self.blocked.insert(canonical) {
                        self.removal_guards.insert(self.path_key(&remote.path));
                        report.error(
                            &self.path.join(&remote.path),
                            "multiple remote assets select this filename; kept all originals",
                        );
                    }
                    continue;
                }
                // An unclaimed, empty name participates in the ordinary global
                // download order. run_pulls selects one ID before any transfer.
            }
            if let Some(row) = row.filter(|r| {
                r.status == EntryStatus::Synchronized
                    && r.asset_id.as_deref() == Some(&remote.asset.id)
            }) && !self.mapped_entry_present(&root, &remote.path, &canonical)?
            {
                self.blocked.insert(canonical.clone());
                let unique = locations[&remote.asset.id] == 1 && mapped_ids[&remote.asset.id] == 1;
                if allow_changes {
                    plan.deletion(index, row, DeleteKind::MissingLocal { unique })?;
                } else {
                    report.deferred(
                        &self.path.join(&remote.path),
                        "other sources or albums make deletion ambiguous; remote original retained",
                    );
                }
                continue;
            }
            self.missing_since.remove(&canonical);
            plan.pull(index, &self.root_path, remote, row, None)?;
        }
        // An album change can leave an interrupted removal at a name the
        // new album never lists. Protect the occupied name from every
        // upload inbox, even when there was no pull to suppress above.
        for (key, row) in &mappings {
            let relative = Path::new(&row.relative_path);
            if row.status == EntryStatus::Tombstone
                && !self.removal_guards.contains(key)
                && self.selects_sync_file(relative)
                && !self.selects_sync_mapping(relative, &row.album_name)
                && !others.owns_mapping(self, row)
                && entry_present(&root, relative)?
            {
                self.hold_deleted_path(relative);
                if row.tombstone_expires_at_utc.is_none_or(|end| end <= now) {
                    report.error(&self.path.join(relative), "local mapping belongs to the previous sync selection; both originals retained");
                }
            }
        }
        for row in mappings
            .values()
            .filter(|r| r.status == EntryStatus::Synchronized)
        {
            let relative = Path::new(&row.relative_path);
            if deferred_renames.contains(&self.path_key(relative)) {
                continue;
            }
            if !self.selects_sync_mapping(relative, &row.album_name) {
                self.blocked.insert(self.path_key(relative));
                if !others.owns_mapping(self, row) {
                    self.removal_guards.insert(self.path_key(relative));
                }
                continue;
            }
            if row.asset_id.as_ref().is_some_and(|id| !ids.contains(id)) {
                if complete && (self.album.is_empty() || flat_found) {
                    if allow_changes {
                        plan.deletion(index, row, DeleteKind::MissingRemote)?;
                    } else {
                        report.deferred(
                            &self.path.join(relative),
                            "incomplete or overlapping inventory; local original retained",
                        );
                    }
                }
                // A missing remote can leave a retained local original.
                // Overlapping inboxes must also respect that decision.
                self.hold_deleted_path(relative);
            }
        }
        self.blocked.extend(excluded);
        Ok(complete)
    }

    #[allow(clippy::too_many_arguments)]
    async fn pull_file(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        account: &str,
        root: &Directory,
        remote: &RemoteFile,
        row: Option<&SyncEntry>,
        membership: Option<&mut pending::Journal>,
        progress: &CandidateProgress<'_>,
        available: &mut usize,
        allow_comparison: bool,
        space: Option<SpaceWait>,
    ) -> Result<PullOutcome, Failure> {
        let name = remote
            .path
            .file_name()
            .ok_or_else(|| problem("mapping has no filename"))?;
        if !self.check_root(root)? {
            return Err(problem("watch root changed during inventory"));
        }
        // A missing mapped file may be a local deletion. Never recreate it on a poll.
        let key = self.path_key(&remote.path);
        if row.is_some_and(|r| r.status == EntryStatus::Synchronized)
            && !self.mapped_entry_present(root, &remote.path, &key)?
        {
            return Err(problem(
                "mapped local file is missing; remote original retained",
            ));
        }
        let parent = match (row, remote.path.parent().and_then(Path::file_name)) {
            (None, Some(folder)) => {
                let child = root.ensure_directory(folder)?;
                require_media(&child, folder)?;
                child
            }
            _ => self.parent(&remote.path)?,
        };
        let present = parent.entry_present(name)?;
        if present != remote.present {
            if present {
                self.observe_live_name(&key);
            }
            return Err(problem(
                "local filename changed since remote inventory; both originals retained",
            ));
        }
        let existing;
        let identity;
        let witness;
        let fingerprint = if present {
            let mut held = parent.open_file(name)?;
            self.rename_index.check_occupant(&key, &held);
            if let Some(obs) = self.confirmed.get_mut(&key) {
                obs.check_occupant(held.identity());
            }
            if let Some(row) = row.filter(|r| r.status == EntryStatus::Synchronized) {
                if row.asset_id.as_deref() != Some(&remote.asset.id) {
                    return Err(problem("another remote asset owns the local mapping"));
                }
                let current = Fingerprint::read(&held)?;
                if current.size == row.file_size
                    && current.modified == row.last_write_time_utc
                    && held.is_current_entry()?
                {
                    self.correct_times(storage, &remote.asset, row, &mut held)?;
                    let identity = held.identity();
                    let fingerprint = Fingerprint::read(&held)?;
                    let pin = self.pin_album_member(membership.is_some(), &parent, name, identity);
                    self.remember_local(
                        &remote.path,
                        &parent,
                        &remote.asset.id,
                        fingerprint,
                        row.last_synchronized_at_utc,
                        moves::LocalFile::Restored(held),
                    );
                    let admit = match membership {
                        Some(journal) => {
                            let result = self.record_album_member(
                                journal,
                                row,
                                &parent,
                                pin.as_ref(),
                                fingerprint,
                            );
                            self.membership_observed(result)
                        }
                        None => true,
                    };
                    if admit {
                        self.observe_album_membership(
                            remote,
                            identity,
                            &parent,
                            row.last_synchronized_at_utc,
                        );
                    }
                }
                return Ok(PullOutcome::Existing);
            }
            // The first inventory may find a user's unrelated file with the same
            // name. Only an exact streamed comparison can adopt the remote ID.
            if !allow_comparison {
                return Ok(PullOutcome::Deferred);
            }
            let mut comparison = Compare {
                file: &mut held,
                different: false,
            };
            let before = Fingerprint::read(comparison.file)?;
            let result = http.download_asset(&remote.asset.id, &mut comparison).await;
            if comparison.different {
                return Err(problem(
                    "local and remote originals have different contents; both retained",
                ));
            }
            result?;
            if comparison.file.read(&mut [0u8; 1])? != 0
                || Fingerprint::read(comparison.file)? != before
            {
                return Err(problem(
                    "existing local file differs from the remote original",
                ));
            }
            existing = held;
            witness = moves::LocalFile::Transferred(&existing);
            identity = existing.identity();
            if !existing.is_current_entry()? {
                return Err(problem("existing file changed before recording the match"));
            }
            before
        } else {
            if let Some(wait) = space
                && let Some(wait) =
                    wait.still_waiting(Instant::now(), || parent.available_space())?
            {
                return Ok(PullOutcome::WaitingForSpace(wait));
            }
            if *available == 0 {
                return Ok(PullOutcome::Deferred);
            }
            let mut stage = parent.begin_download(name)?;
            let mut destination = ReservedSpace {
                stage: &mut stage,
                written: 0,
                refused_prefix: None,
            };
            *available -= 1;
            let result = progress
                .transfer(
                    TransferDirection::Download,
                    &self.path.join(&remote.path),
                    http.download_asset_to(
                        &remote.asset.id,
                        &mut destination,
                        None,
                        |destination| destination.check_space(0),
                    ),
                )
                .await;
            if let Err(error) = result {
                let refused = destination.refused_prefix;
                stage.cancel()?;
                if let Some(prefix) = refused {
                    return Ok(PullOutcome::WaitingForSpace(SpaceWait::new(
                        Instant::now(),
                        prefix,
                    )));
                }
                return Err(error.into());
            }
            if let Some(created) = remote.asset.created {
                let modified = if cfg!(windows) {
                    remote.asset.modified.unwrap_or(created)
                } else {
                    created
                };
                stage.set_times(system_time(created)?, system_time(modified)?)?;
            }
            if !self.check_root(root)? || !self.parent(&remote.path)?.same_directory(&parent)? {
                stage.cancel()?;
                return Err(problem("destination changed while downloading"));
            }
            // Once the name is visible a local editor can change the same
            // inode before publication returns. Only the staged bytes and
            // times describe the original received from the server.
            let fingerprint = Fingerprint::from_metadata(&stage.metadata()?)?;
            let published = stage.hold_identity()?;
            identity = safe_fs::FileIdentity::from_file(&published)?;
            stage.publish().map_err(io::Error::other)?;
            if identity != parent.single_link_identity(name)? {
                return Err(problem("published download changed identity"));
            }
            witness = moves::LocalFile::Published(published);
            fingerprint
        };
        if !self.check_root(root)? || !self.parent(&remote.path)?.same_directory(&parent)? {
            return Err(problem("destination changed before recording the download"));
        }
        let completion = utc(SystemTime::now())?;
        let row = self
            .mapping()?
            .validate_entry(RawEntry {
                account_scope: Some(account.into()),
                source_path: self.path.to_str().map(str::to_owned),
                relative_path: remote.path.to_str().map(str::to_owned),
                asset_id: Some(remote.asset.id.clone()),
                album_name: Some(remote.album.clone()),
                file_size: i64::try_from(fingerprint.size).map_err(io::Error::other)?,
                last_write_time_utc: fingerprint.modified,
                direction: TransferDirection::Download as i32,
                status: EntryStatus::Synchronized as i32,
                last_synchronized_at_utc: completion,
                tombstone_expires_at_utc: None,
            })
            .map_err(io::Error::other)?;
        let update = if present {
            MappingWrite::MappingOnly(row)
        } else {
            MappingWrite::CompletedTransfer(row)
        };
        committed(storage.try_write_mapping(update))?;
        if !present {
            (progress.observer.completed)(CompletedTransfer::Downloaded {
                path: &self.path.join(&remote.path),
                asset_id: &remote.asset.id,
            });
        }
        let pin = self.pin_album_member(membership.is_some(), &parent, name, identity);
        self.remember_local(
            &remote.path,
            &parent,
            &remote.asset.id,
            fingerprint,
            completion,
            witness,
        );
        let mut admit = true;
        if self.flat_album_in_inventory
            && let Some(journal) = membership
        {
            let observation = (|| -> io::Result<bool> {
                let key = self
                    .mapping()?
                    .clone()
                    .file(
                        remote
                            .path
                            .to_str()
                            .ok_or_else(|| io::Error::other("invalid member path"))?,
                    )
                    .map_err(io::Error::other)?;
                let row = committed(storage.try_get_mapping(key, READ_ONE))?
                    .ok_or_else(|| io::Error::other("the new album member mapping disappeared"))?;
                Ok(row.asset_id.as_deref() == Some(&remote.asset.id)
                    && row.last_synchronized_at_utc == completion
                    && self.record_album_member(
                        journal,
                        &row,
                        &parent,
                        pin.as_ref(),
                        fingerprint,
                    )?)
            })();
            admit = self.membership_observed(observation);
        }
        if admit {
            self.observe_album_membership(remote, identity, &parent, completion);
        }
        Ok(if present {
            PullOutcome::Existing
        } else {
            PullOutcome::Downloaded
        })
    }

    fn mapped_entry_present(
        &mut self,
        root: &Directory,
        relative: &Path,
        key: &Path,
    ) -> io::Result<bool> {
        let present = entry_present(root, relative)?;
        if present {
            self.observe_live_name(key);
        }
        Ok(present)
    }

    fn observe_live_name(&mut self, key: &Path) {
        self.rename_index.saw_name(key);
        if let Some(obs) = self.confirmed.get_mut(key) {
            obs.saw_live_name();
        }
    }

    fn observe_album_membership(
        &mut self,
        remote: &RemoteFile,
        identity: safe_fs::FileIdentity,
        parent: &Directory,
        synchronized: UtcTicks,
    ) {
        if !self.flat_album_in_inventory {
            return;
        }
        let key = self.path_key(&remote.path);
        if let Some(witness) = self.confirmed.get_mut(&key) {
            witness.observed_album = (witness.asset == remote.asset.id
                && witness.identifies(identity))
            .then_some(synchronized);
        } else {
            self.rename_index.observe_album_member(
                &key,
                &remote.asset.id,
                synchronized,
                identity,
                parent,
            );
        }
    }

    pub(super) fn matches_album_member(
        &self,
        key: &Path,
        row: &SyncEntry,
        parent: &Directory,
        identity: safe_fs::FileIdentity,
        fingerprint: Fingerprint,
    ) -> io::Result<bool> {
        if let Some(witness) = self.confirmed.get(key) {
            return Ok(witness.observed_album == Some(row.last_synchronized_at_utc)
                && row.asset_id.as_deref() == Some(&witness.asset)
                && witness.fingerprint == fingerprint
                && witness.identifies(identity)
                && match &witness.parent {
                    Some(pin) => parent.matches_observation(pin)?,
                    None => match &self.root {
                        Some(root) => root.same_directory(parent)?,
                        None => false,
                    },
                });
        }
        self.rename_index
            .matches_album_member(key, row, identity, parent)
    }

    fn local_changes_settled(
        &self,
        root: &Directory,
        mappings: &HashMap<PathBuf, SyncEntry>,
        files: &mut HashMap<PathBuf, io::Result<Fingerprint>>,
    ) -> io::Result<bool> {
        let mut report = ScanReport::default();
        self.inventory(
            root,
            Path::new(""),
            &mut |_, _| {},
            &InventoryLimit::Bounded(Cell::new(SCAN_LIMIT)),
            &mut |path, file| {
                files.insert(path, file.map(|f| f.fingerprint));
            },
            &mut report,
        )?;
        Ok(report.failed == 0
            && files.iter().all(|(p, f)| {
                let Ok(fingerprint) = f else { return false };
                mappings.get(&self.path_key(p)).is_some_and(|r| {
                    r.status == EntryStatus::Synchronized
                        && r.file_size == fingerprint.size
                        && r.last_write_time_utc == fingerprint.modified
                })
            }))
    }

    async fn confirm_local_delete(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        row: &SyncEntry,
        others: OtherSources<'_>,
        budget: &mut upload_peers::Budgets,
    ) -> Result<Option<SyncEntry>, Failure> {
        let relative = Path::new(&row.relative_path);
        let canonical = self.path_key(relative);
        let current = self.parent(relative)?;
        let (removed_id, overflow_digest) = if let Some(witness) = self.confirmed.get(&canonical) {
            let removed = witness.removed_identity().ok_or_else(|| {
                problem("local unlink was not observed; remote original retained")
            })?;
            if row.asset_id.as_deref() != Some(&witness.asset)
                || witness.fingerprint.size != row.file_size
                || witness.fingerprint.modified != row.last_write_time_utc
                || !match &witness.parent {
                    Some(pin) => current.matches_observation(pin)?,
                    None => root.same_directory(&current)?,
                }
            {
                return Err(problem(
                    "other changes, sources or memberships make local deletion ambiguous; remote original retained",
                ));
            }
            (removed, None)
        } else {
            self.rename_index
                .removed_file(&canonical, row, &current)?
                .ok_or_else(|| {
                    problem(
                        "local absence was not observed in this session; remote original retained",
                    )
                })?
        };
        let name = relative
            .file_name()
            .ok_or_else(|| problem("mapping has no leaf"))?;
        if current.entry_present(name)? {
            self.observe_live_name(&canonical);
            return Err(problem("local filename changed during deletion check"));
        }
        if !self.check_root(root)? {
            return Err(problem(
                "directory identity or local filename changed during deletion check",
            ));
        }
        if self
            .missing_since
            .entry(canonical.clone())
            .or_insert_with(Instant::now)
            .elapsed()
            < DEBOUNCE
        {
            return Ok(None);
        }
        let previous = self
            .mapping()?
            .validate_stored(row)
            .map_err(io::Error::other)?;
        let id = row
            .asset_id
            .as_deref()
            .ok_or_else(|| problem("local deletion has no asset mapping"))?;
        let matches = if let Some(digest) = overflow_digest {
            http.active_original_digest(id, row.file_size).await? == digest
        } else if let Some(witness) = self.confirmed.get(&canonical) {
            witness.matches_trash_original(http).await?
        } else {
            true
        };
        if !matches {
            self.rename_index.forget(&canonical);
            return Err(self.reject_restored_file(&canonical));
        }
        others.check_sync_peers(storage, self, root, row)?;
        let peers = upload_peers::Target {
            source: self,
            root,
            row,
            removed_id,
        };
        let before = others.upload_inventory(storage, &peers, None, &mut budget.initial)?;
        let original = if before.needs_original {
            budget.content = budget.content.checked_sub(row.file_size)
                .filter(|left| *left >= before.comparison_bytes)
                .ok_or_else(|| problem("upload peer comparison exceeds the scan byte budget; remote original retained"))?;
            Some(http.active_original_digest(id, row.file_size).await?)
        } else {
            None
        };
        OtherSources::check_memberships(http, row).await?;
        if let Some(digest) = original.as_deref()
            && others.upload_inventory(
                storage,
                &peers,
                Some((digest, &mut budget.content)),
                &mut budget.comparison,
            )? != before
        {
            return Err(problem(
                "another upload source changed during content comparison",
            ));
        }
        // Another source's transfer or the membership checks may have taken time.
        // A newly copied/renamed local file makes trashing the original ambiguous.
        let latest = self.selected_history(storage, |_, _| false)?;
        let mut files = HashMap::new();
        let settled = self.local_changes_settled(root, &latest.mappings, &mut files);
        if files.keys().any(|path| self.path_key(path) == canonical) {
            self.observe_live_name(&canonical);
            return Err(problem("local filename changed during deletion check"));
        }
        if !settled? {
            return Err(problem(
                "other sources or albums make deletion ambiguous; remote original retained",
            ));
        }
        // A second mirror may have gained a pending copy during the remote
        // membership query or the comparison of same-size inbox files.
        others.check_sync_peers(storage, self, root, row)?;
        let marked = tombstone(storage, row, self.mapping()?)?;
        let last_check = (|| -> Result<(), Failure> {
            let peers = upload_peers::Target {
                source: self,
                root,
                row,
                removed_id,
            };
            if others.upload_inventory(storage, &peers, None, &mut budget.final_check)? != before {
                return Err(problem(
                    "another upload source changed before sending the trash request",
                ));
            }
            if current.entry_present(name)? {
                self.observe_live_name(&canonical);
                return Err(problem(
                    "local file changed before sending the trash request",
                ));
            }
            if !self.parent(relative)?.same_directory(&current)?
                || !self.check_root(root)?
                || !self.confirmed.contains_key(&canonical)
                    && self
                        .rename_index
                        .removed_file(&canonical, row, &current)?
                        .is_none()
            {
                return Err(problem(
                    "local directory changed before sending the trash request",
                ));
            }
            Ok(())
        })();
        if let Err(error) = last_check {
            committed(storage.try_replace_mapping(marked, previous))?;
            return Err(error);
        }
        if let Err(error) = http.trash_asset(id).await {
            committed(storage.try_replace_mapping(marked, previous))?;
            return Err(error.into());
        }
        self.confirmed.remove(&canonical);
        self.rename_index.forget(&canonical);
        self.missing_since.remove(&canonical);
        Ok(Some(marked))
    }

    /// Re-read the unique album ID and every page. A new occupant of the same
    /// destination also prevents removal of the current file.
    async fn confirm_album_absence(
        &self,
        http: &AccessHttp<'_>,
        album_id: &str,
        asset_id: &str,
        relative: &Path,
    ) -> Result<(), Failure> {
        let albums = http.list_albums().await?;
        let mut matches = albums.iter().filter(|(_, name)| *name == self.album);
        if matches.next().map(|(id, _)| id.as_str()) != Some(album_id) || matches.next().is_some() {
            return Err(problem(
                "the selected album changed identity; local copy retained",
            ));
        }
        let key = self.path_key(relative);
        if http
            .album_assets(album_id)
            .await?
            .iter()
            .any(|asset| asset.id == asset_id || self.path_key(Path::new(&asset.filename)) == key)
        {
            return Err(problem(
                "album membership or destination changed; local copy retained",
            ));
        }
        Ok(())
    }

    fn contains_album_mirror(
        &self,
        directory: &Directory,
        relative: &Path,
        mirror_parent: safe_fs::FileIdentity,
        mirror: &VerifiedFile,
        remaining: &mut usize,
    ) -> io::Result<bool> {
        let compatible_volume = |id| {
            if mirror.identity().same_volume(id) {
                Ok(())
            } else {
                Err(io::Error::other(
                    "another filesystem may expose this album mirror",
                ))
            }
        };
        let directory_id = directory.directory_identity()?;
        compatible_volume(directory_id)?;
        compatible_volume(mirror_parent)?;
        if directory_id == mirror_parent {
            return Ok(true);
        }
        if relative.components().count() > 128 {
            return Err(io::Error::other("watch tree exceeds 128 levels"));
        }
        // Charge every visited root as well, including empty directories.
        *remaining = remaining
            .checked_sub(1)
            .ok_or_else(|| io::Error::other("peer source check exceeded its entry budget"))?;
        for child in directory.entries_with_budget(remaining)? {
            let path = relative.join(&child.name);
            let shared = match child.kind {
                EntryKind::File if self.filter.file(&path) => {
                    let identity = directory.file_identity(&child.name)?;
                    compatible_volume(identity)?;
                    identity == mirror.identity()
                }
                EntryKind::Directory if self.recursive && self.filter.may_contain_files(&path) => {
                    self.contains_album_mirror(
                        &directory.media_child(&child.name)?,
                        &path,
                        mirror_parent,
                        mirror,
                        remaining,
                    )?
                }
                _ => false,
            };
            if shared {
                return Ok(true);
            }
        }
        Ok(false)
    }

    #[allow(clippy::too_many_arguments)]
    async fn confirm_remote_delete(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        membership: Option<&pending::Journal>,
        removals: Option<&mut pending::Journal>,
        root: &Directory,
        row: &SyncEntry,
        others: OtherSources<'_>,
        budget: &mut AlbumCheckBudget,
    ) -> Result<(), Failure> {
        let relative = Path::new(&row.relative_path);
        let id = row
            .asset_id
            .as_deref()
            .ok_or_else(|| problem("remote deletion has no asset mapping"))?;
        let trashed = http.asset_trashed(id).await?;
        if !entry_present(root, relative)? {
            if !trashed || !self.check_root(root)? {
                return Err(problem(
                    "missing local file or changed watch root; mapping retained",
                ));
            }
            tombstone(storage, row, self.mapping()?)?;
            return Ok(());
        }
        let parent = self.parent(relative)?;
        let name = relative
            .file_name()
            .ok_or_else(|| problem("mapping has no leaf"))?;
        let mut held = parent.open_single_link_file(name)?;
        let first = Fingerprint::read(&held)?;
        if first.size != row.file_size || first.modified != row.last_write_time_utc {
            return Err(problem(
                "local file changed since synchronization; local copy retained",
            ));
        }
        let key = self.path_key(relative);
        let mut from_receipt = false;
        let album = if trashed {
            None
        } else {
            let album = self.flat_album_id.as_deref().filter(|_| self.flat_album_in_inventory).ok_or_else(|| {
                problem(
                    "asset is active and no unique flat album was observed; local file retained",
                )
            })?;
            from_receipt =
                !self.matches_album_member(&key, row, &parent, held.identity(), first)?;
            if from_receipt
                && self.recorded_member_matches(membership, album, row, &parent, &held)?
                    != Some(true)
            {
                return Err(problem(
                    "original file and album membership were not observed together; local file retained",
                ));
            }
            // A known alias, unavailable directory or exhausted peer budget
            // must not trigger another download of a potentially large original.
            budget.before_download = budget.before_download.min(budget.before_rename);
            others.check_album_mirror(&parent, &held, &mut budget.before_download)?;
            self.confirm_album_absence(http, album, id, relative)
                .await?;
            Some(album)
        };
        // The server must still hold the whole original. Hash the held local file
        // after the network checks, including when an editor restores its old mtime.
        let mut original = super::repairs::MediaDigest::default();
        http.download_asset(id, &mut original).await?;
        if http.asset_trashed(id).await? != trashed {
            return Err(problem("remote asset state changed; local file retained"));
        }
        let original = original.finish();
        let stamp = held.change_stamp()?;
        if super::repairs::digest(&mut held)? != original || held.change_stamp()? != stamp {
            return Err(problem(
                "remote original or local file changed; local file retained",
            ));
        }
        let mark = tombstone_record(row, self.mapping()?)?;
        let journal = removals.ok_or_else(|| {
            problem("the private album recovery history is unavailable; original retained")
        })?;
        let recovery_area = removal::recovery_area()?;
        let generation = removal::prepare(journal, &parent, row, &held, &original, &mark)?;
        let stamp = if let Some(album) = album {
            // From the joint observation through recovery this handle pins the
            // same file. A later write through an existing handle follows the
            // original into recovery, including writes after the content check.
            // A large local file can take time to hash. Recheck membership and
            // destination occupancy after that read before retiring the name.
            self.confirm_album_absence(http, album, id, relative)
                .await?;
            others.check_album_mirror(&parent, &held, &mut budget.before_rename)?;
            held.change_stamp()?
        } else {
            stamp
        };
        if Fingerprint::read(&held)? != first
            || !held.is_current_single_link()?
            || !self.check_root(root)?
            || !self.parent(relative)?.same_directory(&parent)?
        {
            return Err(problem(
                "remote original or local file changed; local file retained",
            ));
        }
        if let Some(album) = album
            && from_receipt
            && self.recorded_member_matches(membership, album, row, &parent, &held)? != Some(true)
        {
            return Err(problem(
                "recorded file identity changed during the original check; local file retained",
            ));
        }
        // A writer may have changed the file while SQLite waited for its
        // reservation. Even after this final check an existing editor can
        // still write. Move the original into recovery instead of unlinking it.
        let source = self.path.clone();
        let root = root.clone();
        let relative = relative.to_owned();
        committed(
            storage.try_replace_mapping_with_move(row.clone(), mark, move || {
                let check = || -> io::Result<()> {
                    if !root.same_directory(&media_root(&source)?)?
                        || !parent.same_directory(&Self::parent_from(root, &relative)?)?
                        || Fingerprint::read(&held)? != first
                        || held.change_stamp()? != stamp
                        || !held.is_current_single_link()?
                    {
                        return Err(io::Error::other(
                            "watch root or file changed before local removal",
                        ));
                    }
                    Ok(())
                };
                check().map_err(safe_fs::PublishError::BeforeRename)?;
                held.move_to_recovery(recovery_area, &generation)
            }),
        )?;
        self.confirmed.remove(&key);
        self.rename_index.forget(&key);
        Ok(())
    }

    pub(super) fn check_root(&self, held: &Directory) -> io::Result<bool> {
        self.require_available()?;
        held.same_directory(&media_root(&self.path)?)
    }
}

pub(super) fn tombstone_record(
    row: &SyncEntry,
    source: &MappingSource,
) -> io::Result<ValidatedEntry> {
    let completed = utc(SystemTime::now())?;
    let expiry =
        UtcTicks::from_ticks(completed.ticks() + 120 * 10_000_000).map_err(io::Error::other)?;
    source
        .validate_entry(RawEntry {
            account_scope: Some(row.account_scope.clone()),
            source_path: Some(row.source_path.clone()),
            relative_path: Some(row.relative_path.clone()),
            asset_id: row.asset_id.clone(),
            album_name: Some(row.album_name.clone()),
            file_size: i64::try_from(row.file_size).map_err(io::Error::other)?,
            last_write_time_utc: row.last_write_time_utc,
            direction: row.direction as i32,
            status: EntryStatus::Tombstone as i32,
            last_synchronized_at_utc: completed,
            tombstone_expires_at_utc: Some(expiry),
        })
        .map_err(io::Error::other)
}

pub(super) fn tombstone(
    storage: &StorageHandle,
    row: &SyncEntry,
    source: &MappingSource,
) -> io::Result<SyncEntry> {
    let record = tombstone_record(row, source)?;
    let completed = record.last_synchronized_at_utc();
    let expiry = record.tombstone_expires_at_utc();
    let source_path = record.source_path().to_owned();
    let relative_path = record.relative_path().to_owned();
    committed(storage.try_replace_mapping(row.clone(), record))?;
    Ok(SyncEntry {
        source_path,
        relative_path,
        status: EntryStatus::Tombstone,
        last_synchronized_at_utc: completed,
        tombstone_expires_at_utc: expiry,
        ..row.clone()
    })
}

pub(super) fn system_time(utc: UtcTicks) -> io::Result<SystemTime> {
    let (seconds, nanos) = utc.to_unix_time();
    SystemTime::UNIX_EPOCH
        .checked_add(Duration::new(seconds.max(0) as u64, nanos))
        .and_then(|time| time.checked_sub(Duration::from_secs(seconds.min(0).unsigned_abs())))
        .ok_or_else(|| io::Error::other("original timestamp exceeds the filesystem clock range"))
}

struct ReservedSpace<'a> {
    stage: &'a mut safe_fs::Download,
    written: u64,
    refused_prefix: Option<u64>,
}

impl ReservedSpace<'_> {
    fn check_space(&mut self, bytes: usize) -> io::Result<()> {
        let available = self.stage.available_space()?;
        check_download_reserve(available, bytes as u64).inspect_err(|_| {
            // Cancel releases this stage's allocation. Remember how much of
            // the original a fresh attempt would need to reach this write.
            self.refused_prefix = Some(self.written.saturating_add(bytes as u64));
        })
    }
}

fn check_download_reserve(available: u64, bytes: u64) -> io::Result<()> {
    if available
        .checked_sub(bytes)
        .is_none_or(|left| left < DISK_RESERVE)
    {
        return Err(io::Error::new(io::ErrorKind::StorageFull, RESERVE_MESSAGE));
    }
    Ok(())
}

impl Write for ReservedSpace<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.check_space(bytes.len())?;
        let written = self.stage.write(bytes)?;
        self.written += written as u64;
        Ok(written)
    }
    fn flush(&mut self) -> io::Result<()> {
        self.stage.flush()
    }
}

struct Compare<'a> {
    file: &'a mut VerifiedFile,
    different: bool,
}
impl Write for Compare<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        let mut buffer = [0; 16384];
        for chunk in bytes.chunks(buffer.len()) {
            match self.file.read_exact(&mut buffer[..chunk.len()]) {
                Ok(()) if chunk == &buffer[..chunk.len()] => (),
                Ok(()) => self.different = true,
                Err(err) if err.kind() == io::ErrorKind::UnexpectedEof => self.different = true,
                Err(err) => return Err(err),
            }
            if self.different {
                return Err(io::Error::other("local content differs"));
            }
        }
        Ok(bytes.len())
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[cfg(test)]
mod planning_tests {
    use super::*;

    #[tokio::test]
    async fn replacement_upload_does_not_release_a_late_original_in_the_same_watcher() {
        compare_replacement("old").await;
    }

    #[tokio::test]
    async fn duplicate_replacement_only_reopens_the_committed_path_for_edits() {
        compare_replacement("synthetic-asset").await;
    }

    async fn compare_replacement(previous_id: &str) {
        use super::super::tests::{Fixture, Server, advance};
        let fixture = Fixture::new();
        let (mut worker, storage) = fixture.start("sync", 1);
        let owner = &mut worker.sources[0];
        owner.sync_ready = true;
        owner.sync_inventory_complete = true;
        let now = SystemTime::now();
        let entry = owner
            .mapping()
            .unwrap()
            .validate_entry(RawEntry {
                account_scope: Some(worker.account.clone()),
                source_path: Some(owner.path.to_str().unwrap().into()),
                relative_path: Some("photo.jpg".into()),
                asset_id: Some(previous_id.into()),
                album_name: Some("Test".into()),
                file_size: 4,
                last_write_time_utc: utc(now).unwrap(),
                direction: TransferDirection::Download as i32,
                status: EntryStatus::Tombstone as i32,
                last_synchronized_at_utc: utc(now).unwrap(),
                tombstone_expires_at_utc: Some(utc(now + Duration::from_secs(120)).unwrap()),
            })
            .unwrap();
        committed(storage.handle().try_upsert_mapping(entry)).unwrap();
        std::fs::write(owner.path.join("photo.jpg"), b"replacement").unwrap();
        let server = Server::default();
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let report = worker.scan_with(&server).await.unwrap();
        assert_eq!((report.uploaded, report.failed), (1, 0));
        let key = worker.sources[0]
            .mapping()
            .unwrap()
            .clone()
            .file("photo.jpg")
            .unwrap();
        let row = committed(storage.handle().try_get_mapping(key, READ_ONE))
            .unwrap()
            .unwrap();
        assert_eq!(row.asset_id.as_deref(), Some("synthetic-asset"));
        assert_eq!(row.status, EntryStatus::Synchronized);

        // The peer first advertises the old ID after the replacement is committed.
        let mut plan = Plan::default();
        for (id, name) in [
            (previous_id, "late.jpg"),
            ("different", "photo.jpg"),
            ("synthetic-asset", "photo.jpg"),
            ("other", "other.jpg"),
        ] {
            let remote = RemoteFile {
                path: name.into(),
                album: "Test".into(),
                asset: RemoteAsset {
                    id: id.into(),
                    filename: name.into(),
                    created: None,
                    modified: None,
                },
                present: name == "photo.jpg",
            };
            let mapping = (name == "photo.jpg").then_some(&row);
            plan.pull(0, &worker.sources[0].root_path, remote, mapping, None)
                .unwrap_or_else(|e| panic!("{}", e.message));
        }
        plan.suppress_recent_deletions(&mut worker.sources, &worker.storage)
            .unwrap();
        assert_eq!(
            plan.pulls
                .iter()
                .map(|p| (p.remote.asset.id.as_str(), p.remote.path.as_path()))
                .collect::<Vec<_>>(),
            [
                ("synthetic-asset", Path::new("photo.jpg")),
                ("other", Path::new("other.jpg"))
            ]
        );
        storage.shutdown().unwrap();
    }

    #[test]
    fn a_peer_without_an_inventory_can_hold_only_live_matching_downloads() {
        compare_peer_history(PeerHistory::Unopened);
    }

    #[test]
    fn disconnected_upload_drive_still_blocks_only_matching_downloads() {
        compare_peer_history(PeerHistory::Disconnected);
    }

    #[test]
    fn first_mirror_inventory_respects_an_unopened_upload_peers_deletion() {
        compare_peer_history(PeerHistory::MirrorFirst);
    }

    enum PeerHistory {
        Unopened,
        Disconnected,
        MirrorFirst,
    }

    fn compare_peer_history(state: PeerHistory) {
        let fixture = super::super::tests::Fixture::new();
        let (mut worker, storage) = fixture.start_config(
            "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../media, syncMode: sync, extensions: [jpg]}
    - {path: ../media/holidays, syncMode: uploadAll, albumName: Winter, extensions: [jpg]}",
            1,
        );
        let peer = &worker.sources[1];
        let past = utc(SystemTime::UNIX_EPOCH).unwrap();
        let future = utc(SystemTime::now() + Duration::from_secs(120)).unwrap();
        for (name, id, expiry) in [
            ("one.png", "live", future),
            ("two.png", "live", past),
            ("three.png", "expired", past),
            ("four.png", "absent", future),
            ("replacement.jpg", "", future),
        ] {
            let entry = peer
                .mapping()
                .unwrap()
                .validate_entry(RawEntry {
                    account_scope: Some(worker.account.clone()),
                    source_path: Some(peer.path.to_str().unwrap().into()),
                    relative_path: Some(name.into()),
                    asset_id: (!id.is_empty()).then(|| id.into()),
                    album_name: Some("Winter".into()),
                    file_size: 4,
                    last_write_time_utc: past,
                    direction: TransferDirection::Download as i32,
                    status: EntryStatus::Tombstone as i32,
                    last_synchronized_at_utc: past,
                    tombstone_expires_at_utc: Some(expiry),
                })
                .unwrap();
            committed(storage.handle().try_upsert_mapping(entry)).unwrap();
        }
        if matches!(state, PeerHistory::MirrorFirst) {
            std::fs::create_dir_all(&peer.path).unwrap();
            worker.sources[0].held_root().unwrap();
            assert!(worker.sources[1].root.is_none());
        } else if matches!(state, PeerHistory::Disconnected) {
            let path = peer.path.clone();
            std::fs::create_dir_all(&path).unwrap();
            worker.sources[1].held_root().unwrap();
            let target = worker.sources[0].path.clone();
            worker
                .check_attached(
                    |candidate| candidate == path,
                    |paths| {
                        if paths.len() == 2 {
                            return Err(());
                        }
                        assert_eq!(paths, &[target.as_path()]);
                        Ok(())
                    },
                )
                .unwrap();
            assert!(worker.sources[1].held_root().is_err());
        }
        let mut plan = Plan::default();
        for id in ["live", "expired", "other", "replacement", "unrelated"] {
            let filename = format!("{id}.jpg");
            let remote = RemoteFile {
                path: match id {
                    "replacement" => Path::new("holidays").join(&filename),
                    "unrelated" => "replacement.jpg".into(),
                    _ => filename.clone().into(),
                },
                album: "Summer".into(),
                asset: RemoteAsset {
                    id: id.into(),
                    filename,
                    created: None,
                    modified: None,
                },
                present: false,
            };
            plan.pull(0, &worker.sources[0].root_path, remote, None, None)
                .unwrap_or_else(|e| panic!("{}", e.message));
        }
        plan.suppress_recent_deletions(&mut worker.sources, &worker.storage)
            .unwrap();
        assert_eq!(
            plan.pulls
                .iter()
                .map(|p| p.remote.asset.id.as_str())
                .collect::<Vec<_>>(),
            ["expired", "other", "unrelated"]
        );
        let target = &worker.sources[0];
        assert_eq!(
            target.blocked,
            HashSet::from([
                target.path_key(Path::new("live.jpg")),
                target.path_key(&Path::new("holidays").join("replacement.jpg"))
            ])
        );
        assert_eq!(target.removal_guards, target.blocked);
        storage.shutdown().unwrap();
    }

    #[test]
    fn incomplete_inventory_keeps_only_unresolved_reserve_failures() {
        let fixture = super::super::tests::Fixture::new();
        let (mut worker, storage) = fixture.start("sync", 1);
        let path = worker.sources[0].destination_key(Path::new("low.jpg"));
        let mut report = ScanReport::default();
        for (name, space) in [
            ("network.jpg", None),
            ("low.jpg", Some(SpaceWait::new(Instant::now(), 128))),
        ] {
            worker.failed_downloads.push(FailedDownload {
                source: 0,
                destination: worker.sources[0].destination_key(Path::new(name)),
                id: name.into(),
                space,
            });
        }
        worker.sources[0].sync_inventory_complete = false;
        worker.order_download_retries(
            &mut [],
            &HashMap::new(),
            &mut Budget::default(),
            &mut report,
        );
        assert_eq!(worker.failed_downloads.len(), 1);
        assert!(report.download_space_deadline.is_some());
        let mut replacement = Pull {
            source: 0,
            remote: RemoteFile {
                path: "low.jpg".into(),
                album: "Test".into(),
                asset: RemoteAsset {
                    id: "replacement".into(),
                    filename: "low.jpg".into(),
                    modified: None,
                    created: None,
                },
                present: false,
            },
            rowid: None,
            compare_existing: false,
            mapped_original: false,
            previous_album: None,
            retry: None,
        };
        let mut report = ScanReport::default();
        worker.order_download_retries(
            std::slice::from_mut(&mut replacement),
            &HashMap::from([(path, 0)]),
            &mut Budget::default(),
            &mut report,
        );
        assert!(replacement.retry.is_none() && report.download_space_deadline.is_none());
        assert!(worker.failed_downloads.is_empty());
        storage.shutdown().unwrap();
    }

    #[test]
    fn reserve_wait_checks_the_held_volume_at_intervals_and_recovers_at_equality() {
        let start = Instant::now();
        let wait = SpaceWait::new(start, 0);
        let before = wait.check_at - Duration::from_millis(1);
        let wait = wait
            .still_waiting(before, || panic!("early capacity query"))
            .unwrap()
            .unwrap();
        let wait = wait
            .still_waiting(wait.check_at, || Ok(DISK_RESERVE - 1))
            .unwrap()
            .unwrap();
        assert_eq!(wait.check_at, start + ALBUM_POLL_INTERVAL * 2);
        assert!(
            wait.still_waiting(wait.check_at, || Ok(DISK_RESERVE))
                .unwrap()
                .is_none()
        );
    }

    #[test]
    fn cancelled_stage_remembers_the_entire_prefix_but_rechecks_the_original() {
        let start = Instant::now();
        let mut wait = SpaceWait::new(start, 80_000 + 32_000);
        assert!(
            wait.still_waiting(wait.check_at, || Ok(DISK_RESERVE + 112_000))
                .unwrap()
                .is_none()
        );
        // The discarded prefix now fits on its own. A fresh request could
        // still fail at the same write, so revalidate only at the upper bound.
        while wait.check_at < wait.refresh_at {
            wait = wait
                .still_waiting(wait.check_at, || Ok(DISK_RESERVE + 111_999))
                .unwrap()
                .unwrap();
        }
        assert_eq!(wait.check_at, start + RESERVE_ORIGINAL_RECHECK);
        assert!(
            wait.still_waiting(wait.check_at, || Ok(DISK_RESERVE))
                .unwrap()
                .is_none()
        );
        let wait = wait
            .still_waiting(wait.check_at, || Ok(DISK_RESERVE - 1))
            .unwrap()
            .unwrap();
        assert_eq!(
            wait.check_at,
            start + RESERVE_ORIGINAL_RECHECK + ALBUM_POLL_INTERVAL
        );
    }

    #[test]
    fn download_reserve_checks_empty_originals_and_each_write_at_the_exact_boundary() {
        for (available, bytes, fits) in [
            (DISK_RESERVE - 1, 0, false),
            (DISK_RESERVE, 0, true),
            (DISK_RESERVE, 1, false),
            (DISK_RESERVE + 1, 1, true),
            (DISK_RESERVE + 1, 2, false),
            (0, u64::MAX, false),
        ] {
            let result = check_download_reserve(available, bytes);
            assert_eq!(result.is_ok(), fits);
            if let Err(error) = result {
                assert_eq!(error.kind(), io::ErrorKind::StorageFull);
                assert_eq!(
                    error.to_string(),
                    "The download would exhaust the configured free-space reserve."
                );
            }
        }
    }

    #[test]
    fn album_titles_use_native_separator_rules_after_checking_reserved_components() {
        assert_eq!(
            checked_dir_name("Trips/2026").ok(),
            Some("Trips_2026".into())
        );
        assert_eq!(
            checked_dir_name(r"Trips\2026").ok(),
            Some(
                if cfg!(windows) {
                    "Trips_2026"
                } else {
                    r"Trips\2026"
                }
                .into()
            )
        );
        assert!(checked_dir_name(r"Trips\.IFW-internal-photo").is_err());
    }

    #[test]
    fn unusable_album_preserves_former_and_flattened_directories_in_either_list_order() {
        let fixture = super::super::tests::Fixture::new();
        let (mut worker, storage) = fixture.start("sync", 1);
        let source = &mut worker.sources[0];
        source
            .server_folders
            .insert("reserved".into(), "Prior".into());
        let root = Directory::open_root(&source.path).unwrap();
        let long = "x".repeat(300);
        for separator in ["/", "\\"] {
            let mut albums = vec![
                ("alias".into(), "Trips_.IFW-Internal-work".into()),
                (
                    "reserved".into(),
                    format!("Trips{separator}.IFW-Internal-work"),
                ),
                ("other".into(), "Prior".into()),
                ("healthy".into(), "Family".into()),
                ("long".into(), long.clone()),
            ];
            for _ in 0..2 {
                let mut report = ScanReport::default();
                let directories = source
                    .album_directories(&root, &albums, &mut Budget::default(), &mut report)
                    .unwrap_or_else(|e| panic!("{}", e.message));
                assert_eq!(directories.unusable_ids.len(), 2);
                assert!(!directories.complete());
                assert_eq!(
                    directories.by_id,
                    HashMap::from([("healthy".into(), PathBuf::from("Family"))])
                );
                for folder in ["Prior", "Trips_.IFW-Internal-work"] {
                    assert_eq!(directories.names[&source.path_key(Path::new(folder))], None);
                }
                assert_eq!(report.failed, 2);
                assert!(report.errors.iter().any(|e| e.contains("Internal-work")));
                assert!(report.errors.iter().all(|e| !e.contains(&long)));
                albums.reverse();
            }
        }
        storage.shutdown().unwrap();
    }

    #[test]
    fn new_album_rejects_an_overlong_leaf_before_treating_the_inventory_as_complete() {
        let fixture = super::super::tests::Fixture::new();
        let (mut worker, storage) = fixture.start("sync", 1);
        let source = &mut worker.sources[0];
        source.album.clear();
        source.recursive = true;
        std::fs::write(source.path.join("sibling.jpg"), b"unrelated root file").unwrap();
        let mut inventory = Inventory::new(Directory::open_root(&source.path).unwrap());
        let mut budget = Budget::default();
        let mut report = ScanReport::default();
        let album = Path::new("New album");
        let photos = [
            ("long", format!("{}.jpg", "a".repeat(300))),
            ("nt-limit", format!("{}.jpg", "a".repeat(32_768))),
            ("ok", "sibling.jpg".into()),
        ]
        .into_iter()
        .map(|(id, filename)| RemoteAsset {
            id: id.into(),
            filename,
            created: None,
            modified: None,
        })
        .collect();
        inventory
            .append_album(source, album, "New album", photos, &mut budget, &mut report)
            .unwrap_or_else(|e| panic!("{}", e.message));
        assert!(!inventory.complete);
        assert_eq!(report.failed, 2);
        assert_eq!(
            inventory.ids,
            HashSet::from(["long".into(), "nt-limit".into(), "ok".into()])
        );
        assert_eq!(inventory.files.len(), 1);
        assert_eq!(inventory.files[0].path, album.join("sibling.jpg"));
        assert!(!inventory.files[0].present);
        assert!(!source.path.join(album).exists());
        storage.shutdown().unwrap();
    }

    #[test]
    fn unrepresentable_original_retains_its_id_and_budget_without_hiding_a_sibling() {
        let fixture = super::super::tests::Fixture::new();
        let (worker, storage) = fixture.start("sync", 1);
        let source = &worker.sources[0];
        let mut inventory = Inventory::new(Directory::open_root(&source.path).unwrap());
        let mut budget = Budget {
            count: SCAN_LIMIT - 2,
            bytes: 0,
        };
        let mut report = ScanReport::default();
        let photo = |id: &str, filename: String| RemoteAsset {
            id: id.into(),
            filename,
            created: None,
            modified: None,
        };
        let name = format!("not/a-leaf-{}.jpg", "x".repeat(512));
        let photos = vec![
            photo("rejected", name.clone()),
            photo("sibling", "other.jpg".into()),
        ];
        inventory
            .append_album(
                source,
                Path::new(""),
                "Test",
                photos,
                &mut budget,
                &mut report,
            )
            .unwrap_or_else(|e| panic!("{}", e.message));
        assert!(!inventory.complete);
        assert_eq!(
            inventory.ids,
            HashSet::from(["rejected".into(), "sibling".into()])
        );
        assert_eq!(inventory.files.len(), 1);
        assert_eq!(inventory.files[0].path, Path::new("other.jpg"));
        assert_eq!(budget.count, SCAN_LIMIT);
        assert!(budget.bytes >= 2 * name.len());
        assert_eq!(report.failed, 1);
        let error = report.sync_error.as_deref().unwrap();
        assert!(error.contains("remote asset has an unsafe filename"));
        assert!(!error.contains(&name));
        assert!(
            inventory
                .append_album(
                    source,
                    Path::new(""),
                    "Test",
                    vec![photo("later", "next.jpg".into())],
                    &mut budget,
                    &mut report,
                )
                .is_err()
        );
        assert!(!inventory.ids.contains("later"));
        storage.shutdown().unwrap();
    }

    #[test]
    fn original_filename_must_be_one_authorized_native_child() {
        assert!(media_name("photo.jpg"));
        assert_eq!(media_name(r"album\photo.jpg"), cfg!(target_os = "linux"));
        for name in [
            "album/photo.jpg",
            ".",
            "..",
            "line\nbreak.jpg",
            r"album\.IFW-Internal-stage.jpg",
        ] {
            assert!(!media_name(name), "{name:?}");
        }
        #[cfg(windows)]
        for name in ["LPT1.jpg", "photo.jpg.", "one:two.jpg"] {
            assert!(!media_name(name), "{name:?}");
        }
    }

    #[test]
    fn aggregate_budget_accepts_the_boundary_and_rejects_a_later_source() {
        let mut entries = Budget::default();
        assert!(entries.add(SCAN_LIMIT - 1, 0).is_ok());
        assert!(entries.add(1, 0).is_ok());
        assert!(entries.add(1, 0).is_err());
        let mut bytes = Budget::default();
        assert!(bytes.add(0, READ_SOURCE.max_bytes - 1).is_ok());
        assert!(bytes.add(0, 1).is_ok());
        assert!(bytes.add(0, usize::MAX).is_err());
    }
}
