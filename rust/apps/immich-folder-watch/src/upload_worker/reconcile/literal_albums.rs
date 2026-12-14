//! Earlier Linux workers replaced a literal backslash in an album title with an
//! underscore. A stored row with that exact former layout is evidence to protect
//! both directories. A directory name by itself never authorizes moving files.
use super::*;
use std::collections::{BTreeMap, BTreeSet};

const MAX_FILES: usize = 512;
const MAX_CONTENT: u64 = 1 << 30;

struct ComparisonBudget {
    remaining: u64,
}

impl ComparisonBudget {
    fn album_size(&self, total: u64, next: u64) -> Result<u64, Failure> {
        total
            .checked_add(next)
            .filter(|sum| *sum <= self.remaining)
            .ok_or_else(|| problem("the previous album exceeds the bounded original comparison"))
    }

    fn start(&mut self, size: u64) -> Result<(), Failure> {
        self.remaining = self
            .remaining
            .checked_sub(size)
            .ok_or_else(|| problem("the previous album exceeds the bounded original comparison"))?;
        Ok(())
    }
}

/// A separate configured root can reach a protected former album through
/// another native name. Compare both the path and the objects in the guarded
/// trees before admitting another source's upload or download.
#[derive(Default)]
pub(in super::super) struct GuardedAlbums {
    paths: HashSet<PathBuf>,
    objects: HashSet<[u8; 24]>,
    incomplete: HashSet<usize>,
}

impl GuardedAlbums {
    /// Pause a peer that can reach a disputed album, including a bind mount
    /// beneath an otherwise independent root. An unreadable peer cannot prove
    /// that its upload and folder-management operations are independent.
    pub(in super::super) fn conflicts(sources: &[Source]) -> (HashSet<usize>, HashSet<usize>) {
        let mut owners = HashSet::new();
        let mut peers = HashSet::new();
        for (i, owner) in sources
            .iter()
            .enumerate()
            .filter(|(_, s)| !s.former_album_paths.is_empty())
        {
            let guards = Self::observe(std::slice::from_ref(owner));
            for (j, peer) in sources.iter().enumerate() {
                if i != j && guards.overlaps(&peer.path, peer.recursive).unwrap_or(true) {
                    owners.insert(i);
                    peers.insert(j);
                }
            }
        }
        (owners, peers)
    }

    fn overlaps(&self, path: &Path, recursive: bool) -> io::Result<bool> {
        if !self.incomplete.is_empty()
            || self
                .paths
                .iter()
                .any(|p| p.starts_with(path) || path.starts_with(p))
        {
            return Ok(true);
        }
        let root = media_root(path)?;
        let mut remaining = SCAN_LIMIT;
        self.overlaps_tree(&root, &mut remaining, 0, recursive)
    }

    fn overlaps_tree(
        &self,
        dir: &Directory,
        remaining: &mut usize,
        depth: usize,
        recursive: bool,
    ) -> io::Result<bool> {
        if self.objects.contains(&dir.directory_identity()?.to_bytes()) {
            return Ok(true);
        }
        if depth > 128 {
            return Err(io::Error::other("peer tree exceeds 128 levels"));
        }
        for entry in dir.entries_with_budget(remaining)? {
            let seen = match entry.kind {
                EntryKind::Directory if recursive => {
                    self.overlaps_tree(&dir.media_child(&entry.name)?, remaining, depth + 1, true)?
                }
                EntryKind::File => self
                    .objects
                    .contains(&dir.file_identity(&entry.name)?.to_bytes()),
                _ => false,
            };
            if seen {
                return Ok(true);
            }
        }
        Ok(false)
    }

    pub(in super::super) fn observe(sources: &[Source]) -> Self {
        let mut guards = Self::default();
        let mut remaining = SCAN_LIMIT;
        for (index, source) in sources.iter().enumerate() {
            for path in &source.former_album_paths {
                guards.paths.insert(source.destination_key(path));
                let result = (|| {
                    let root = source
                        .root
                        .as_ref()
                        .ok_or_else(|| io::Error::other("unavailable watch root"))?;
                    if root.entry_present(path.as_os_str())? {
                        guards.observe_tree(
                            &root.media_child(path.as_os_str())?,
                            &mut remaining,
                            0,
                        )?;
                    }
                    Ok::<_, io::Error>(())
                })();
                if result.is_err() {
                    guards.incomplete.insert(index);
                }
            }
        }
        guards
    }

    fn observe_tree(
        &mut self,
        dir: &Directory,
        remaining: &mut usize,
        depth: usize,
    ) -> io::Result<()> {
        if depth > 128 {
            return Err(io::Error::other("album tree exceeds 128 levels"));
        }
        if !self.objects.insert(dir.directory_identity()?.to_bytes()) {
            return Ok(());
        }
        for entry in dir.entries_with_budget(remaining)? {
            match entry.kind {
                EntryKind::Directory => {
                    self.observe_tree(&dir.media_child(&entry.name)?, remaining, depth + 1)?
                }
                EntryKind::File => {
                    self.objects
                        .insert(dir.file_identity(&entry.name)?.to_bytes());
                }
                _ => return Err(io::Error::other("unknown entry in the former album")),
            }
        }
        Ok(())
    }

    pub(in super::super) fn permits(&self, source: &Source, index: usize, relative: &Path) -> bool {
        if self.paths.is_empty() {
            return true;
        }
        if source
            .destination_key(relative)
            .ancestors()
            .any(|p| self.paths.contains(p))
            || self.incomplete.iter().any(|i| *i != index)
        {
            return false;
        }
        let check = || {
            let mut dir = source
                .root
                .clone()
                .ok_or_else(|| io::Error::other("unavailable watch root"))?;
            let mut parts = relative.components().peekable();
            while let Some(part) = parts.next() {
                let child = part.as_os_str();
                if self.objects.contains(&dir.directory_identity()?.to_bytes()) {
                    return Ok(false);
                }
                if !dir.entry_present(child)? {
                    return Ok(true);
                }
                if parts.peek().is_none() {
                    return Ok(!self.objects.contains(&dir.file_identity(child)?.to_bytes()));
                }
                dir = dir.media_child(child)?;
            }
            Ok::<_, io::Error>(false)
        };
        check().unwrap_or(false)
    }
}

pub(super) struct FormerLayout {
    flat: PathBuf,
    titles: BTreeSet<String>,
}

fn former_directory(title: &str) -> Option<(PathBuf, PathBuf)> {
    if !title.contains('\\') {
        return None;
    }
    let native = checked_dir_name(title).ok()?;
    let spelling = native.to_str()?;
    if !spelling.contains('\\') {
        return None;
    }
    Some((PathBuf::from(spelling.replace('\\', "_")), native))
}

pub(super) fn former_layouts(
    source: &mut Source,
    storage: &StorageHandle,
) -> Result<Vec<FormerLayout>, Failure> {
    // One flattened directory may have a long history of excluded photos.
    // Charge each distinct spelling once. The later move still needs a
    // complete, bounded set of members and original bytes.
    let mut groups = BTreeMap::<PathBuf, BTreeSet<String>>::new();
    let mut budget = Budget::default();
    source.visit_history(storage, |row, _| {
        check_inventory_stop(&source.stop_requested)?;
        let relative = Path::new(&row.relative_path);
        if let Some((flat, native)) = former_directory(&row.album_name)
            && relative.starts_with(&flat)
            && relative != flat
        {
            let bytes =
                128 + flat.as_os_str().len() + native.as_os_str().len() + row.album_name.len();
            if groups.entry(flat).or_default().insert(row.album_name) {
                budget
                    .add(1, bytes)
                    .map_err(|_| io::Error::other("previous album names exceed the scan budget"))?;
            }
        }
        Ok(())
    })?;
    // Keep both spellings guarded even if the subsequent HTTP listing fails.
    source.former_album_paths.clear();
    for (flat, titles) in &groups {
        source.former_album_paths.insert(flat.clone());
        for title in titles {
            source.former_album_paths.insert(checked_dir_name(title)?);
        }
    }
    Ok(groups
        .into_iter()
        .map(|(flat, titles)| FormerLayout { flat, titles })
        .collect())
}

struct Member {
    file: VerifiedFile,
    stamp: [u8; 16],
    original: ValidatedEntry,
    target: ValidatedEntry,
}

#[cfg(target_os = "linux")]
type LayoutTree = safe_fs::AlbumMoveContents;
#[cfg(windows)]
type LayoutTree = ();

fn check_contents(dir: &Directory, members: &[Member], tree: &LayoutTree) -> io::Result<()> {
    #[cfg(target_os = "linux")]
    tree.verify(dir)?;
    #[cfg(windows)]
    {
        let _ = tree;
        if dir.entries(members.len())?.len() != members.len() {
            return Err(io::Error::other(
                "the previous directory has missing or unrelated entries",
            ));
        }
    }
    for member in members {
        if !member.file.is_current_single_link()? || member.file.change_stamp()? != member.stamp {
            return Err(io::Error::other(
                "a previous original changed during verification",
            ));
        }
    }
    Ok(())
}

struct LayoutMove {
    root_path: PathBuf,
    root: Directory,
    directory: Directory,
    pin: std::fs::File,
    flat: PathBuf,
    native: PathBuf,
    members: Vec<Member>,
    tree: LayoutTree,
    peers: Vec<(PathBuf, bool)>,
}

impl LayoutMove {
    fn check(&self, name: &Path, vacant: &Path) -> io::Result<()> {
        if !self.root.same_directory(&media_root(&self.root_path)?)?
            || !self
                .root
                .media_child(name.as_os_str())?
                .matches_observation(&self.pin)?
            || self.root.entry_present(vacant.as_os_str())?
        {
            return Err(io::Error::other(
                "the original album directory changed during its layout move",
            ));
        }
        check_contents(&self.directory, &self.members, &self.tree)
    }

    fn publish(&self) -> io::Result<()> {
        if !self.peers.is_empty() {
            let mut guards = GuardedAlbums::default();
            guards.paths.insert(self.root_path.join(&self.flat));
            guards.paths.insert(self.root_path.join(&self.native));
            let mut remaining = SCAN_LIMIT;
            guards.observe_tree(&self.directory, &mut remaining, 0)?;
            for (path, recursive) in &self.peers {
                if guards.overlaps(path, *recursive)? {
                    return Err(io::Error::other(
                        "another configured source now reaches the previous album directory",
                    ));
                }
            }
        }
        self.check(&self.flat, &self.native)?;
        self.root.rename_child_directory_noreplace(
            self.flat.as_os_str(),
            self.native.as_os_str(),
            &self.pin,
        )?;
        self.check(&self.native, &self.flat)
    }
}

impl Source {
    pub(super) async fn reconcile_former_layouts(
        &mut self,
        inventory: &mut Inventory,
        eligible: bool,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        others: OtherSources<'_>,
        report: &mut ScanReport,
    ) -> Result<bool, Failure> {
        let mut layouts = std::mem::take(&mut inventory.former_layouts);
        let start = self.former_album_cursor % layouts.len();
        layouts.rotate_left(start);
        self.former_album_cursor = (start + 1) % layouts.len();
        let mut budget = ComparisonBudget {
            remaining: MAX_CONTENT,
        };
        // A migration can precede the ordinary cold-start folder baseline.
        // Observe every existing directory so an unchanged unrelated folder
        // cannot be treated as a newly created local album afterwards.
        let mut eligible = eligible;
        if eligible && self.folders.is_none() {
            match super::super::albums::observe(
                &inventory.root,
                &self.filter,
                None,
                &self.stop_requested,
            ) {
                Ok(Some(folders)) => self.folders = Some(folders),
                Ok(None) => {
                    eligible = false;
                    report.error(
                        &self.path,
                        "not enough file handles to verify the previous album directory",
                    );
                }
                Err(error) => {
                    eligible = false;
                    report.error(&self.path, &error.to_string());
                }
            }
        }
        for layout in &layouts {
            let result = if eligible {
                self.move_former_album(layout, inventory, http, storage, others, &mut budget)
                    .await
            } else {
                Err(problem(
                    "another source or an incomplete album inventory prevents verification",
                ))
            };
            match result {
                Ok(()) => return Ok(true),
                Err(error) => {
                    let preview: String = layout.flat.to_string_lossy().chars().take(80).collect();
                    report.error(
                        &self.path,
                        &format!(
                            "previous Linux album directory {preview:?} retained: {}",
                            error.message
                        ),
                    );
                }
            }
        }
        self.suspended_album_names
            .get_or_insert_with(|| std::mem::take(&mut self.album_names));
        for path in &self.former_album_paths {
            inventory.directories.names.insert(path.clone(), None);
        }
        inventory
            .directories
            .by_id
            .retain(|_, path| !self.former_album_paths.contains(path));
        Ok(false)
    }

    async fn move_former_album(
        &mut self,
        layout: &FormerLayout,
        inventory: &Inventory,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        others: OtherSources<'_>,
        budget: &mut ComparisonBudget,
    ) -> Result<(), Failure> {
        if layout.titles.len() != 1 {
            return Err(problem(
                "several former album titles share the saved directory",
            ));
        }
        let title = layout.titles.first().expect("single album").as_str();
        let flat = &layout.flat;
        let native = checked_dir_name(title)?;
        let Some((id, _)) = inventory.albums.iter().find(|(_, name)| name == title) else {
            return Err(problem(
                "restore the original Immich album name and membership to resume",
            ));
        };
        if inventory.directories.by_id.get(id) != Some(&native)
            || !self.filter.permits_album_directory(flat)
            || !self.recursive
        {
            return Err(problem(
                "the saved album has no unique, included native directory",
            ));
        }
        if self.suspended_album_names.is_some()
            && self.server_folders.iter().any(|(other, prior)| {
                other != id
                    && (prior == flat || prior == &native)
                    && inventory.directories.by_id.get(other) != Some(prior)
            })
        {
            return Err(problem(
                "another album still has an unresolved claim to this directory",
            ));
        }
        let root = &inventory.root;
        if !root.entry_present(flat.as_os_str())? {
            return Err(problem(
                "the former directory is missing; return the original directory to its previous underscore name to retry",
            ));
        }
        if root.entry_present(native.as_os_str())? {
            return Err(problem(
                "the literal album directory is occupied; preserve it outside the mirror before retrying",
            ));
        }
        for path in [flat, &native] {
            let name = path
                .to_str()
                .ok_or_else(|| problem("invalid saved album name"))?;
            if committed(storage.try_get_owned_album(
                &self.albums,
                self.mapping()?.clone(),
                name.into(),
            ))?
            .is_some()
            {
                return Err(problem(
                    "a local album ownership record still selects one of the directories",
                ));
            }
        }
        let repairs = committed(storage.try_get_timestamp_repairs(
            self.mapping()?.clone(),
            READ_SOURCE,
            None,
            |_| None,
        ))?;
        if repairs.iter().any(|repair| {
            let path = Path::new(repair.original_entry().relative_path());
            path.starts_with(flat) || path.starts_with(&native)
        }) {
            return Err(problem(
                "a timestamp repair still uses an affected directory",
            ));
        }
        let pin = root.observe_child_directory(flat.as_os_str())?;
        let dir = root.media_child(flat.as_os_str())?;
        if !dir.matches_observation(&pin)? {
            return Err(problem("the previous directory changed during admission"));
        }
        let rows = self.history_subset(storage, |row| {
            let path = Path::new(&row.relative_path);
            Ok(path.starts_with(flat) || path.starts_with(&native))
        })?;
        let mut remotes = HashMap::new();
        for remote in &inventory.files {
            remotes
                .entry(remote.asset.id.as_str())
                .and_modify(|unique| *unique = None)
                .or_insert(Some(remote));
        }
        let mut members = Vec::new();
        let mut ids = HashSet::new();
        let mut total_size = 0u64;
        for row in rows {
            let relative = Path::new(&row.relative_path);
            if relative.starts_with(&native) {
                return Err(problem("the literal directory already has saved mappings"));
            }
            let Ok(tail) = relative.strip_prefix(flat) else {
                continue;
            };
            let target = native.join(tail);
            let asset = row
                .asset_id
                .as_deref()
                .ok_or_else(|| problem("a former mapping lacks its Immich ID"))?;
            total_size = budget.album_size(total_size, row.file_size)?;
            if members.len() >= MAX_FILES {
                return Err(problem(
                    "the previous album exceeds the bounded original comparison",
                ));
            }
            let remote = remotes.get(asset).copied().flatten();
            if row.album_name != title
                || row.status != EntryStatus::Synchronized
                || row.tombstone_expires_at_utc.is_some()
                || !ids.insert(asset.to_owned())
                || tail.components().count() != 1
                || !self.selects_sync_file(relative)
                || !self.selects_sync_file(&target)
                || !remote.is_some_and(|r| r.album == title && r.path == target)
            {
                return Err(problem(
                    "the previous mapping or its unique Immich membership cannot be verified",
                ));
            }
            let file = dir.open_file(tail.as_os_str())?;
            let stamp = file.change_stamp()?;
            let fp = Fingerprint::read(&file)?;
            if row.file_size != fp.size
                || row.last_write_time_utc != fp.modified
                || !file.is_current_single_link()?
            {
                return Err(problem(
                    "a former local original was edited or replaced; preserve the edit before retrying",
                ));
            }
            let original = self
                .mapping()?
                .validate_stored(&row)
                .map_err(io::Error::other)?;
            let mut raw = repairs::raw(&row)?;
            raw.relative_path = Some(
                target
                    .to_str()
                    .ok_or_else(|| problem("invalid destination path"))?
                    .into(),
            );
            let target = self
                .mapping()?
                .validate_entry(raw)
                .map_err(io::Error::other)?;
            members.push(Member {
                file,
                stamp,
                original,
                target,
            });
        }
        if members.is_empty() {
            return Err(problem(
                "the former directory no longer has the expected mappings",
            ));
        }
        #[cfg(target_os = "linux")]
        let tree = dir.observe_album_move(members.len(), MAX_FILES * 2)?;
        #[cfg(windows)]
        let tree = ();
        check_contents(&dir, &members, &tree)?;
        let mut witnesses = Vec::with_capacity(members.len());
        for member in &mut members {
            let size = u64::try_from(member.original.file_size()).map_err(io::Error::other)?;
            budget.start(size)?;
            let local = super::super::layout_receipt::content_digest(&mut member.file, size)?;
            let asset = member.original.asset_id().expect("checked asset ID");
            let remote = http.active_original_digest(asset, size).await?;
            if local != remote {
                return Err(problem(
                    "a former local original differs from Immich; preserve the edit before retrying",
                ));
            }
            let leaf = Path::new(member.original.relative_path())
                .file_name()
                .ok_or_else(|| io::Error::other("the saved original has no filename"))?;
            witnesses.push(super::super::layout_receipt::Witness::new(
                Path::new(leaf),
                asset,
                &member.file,
                &local,
            )?);
        }
        confirm_memberships(http, inventory, id, &ids).await?;
        let pairs = members
            .iter()
            .map(|m| (m.original.clone(), m.target.clone()))
            .collect();
        let held = Arc::new(LayoutMove {
            root_path: self.path.clone(),
            root: root.clone(),
            directory: dir,
            pin,
            flat: flat.clone(),
            native: native.clone(),
            members,
            tree,
            peers: others
                .before
                .iter()
                .chain(others.after)
                .map(|p| (p.path.clone(), p.recursive))
                .collect(),
        });
        held.check(flat, &native)?;
        let journal = self
            .layout_journal
            .as_ref()
            .ok_or_else(|| problem("the private profile has no album-layout recovery journal"))?;
        let receipt =
            journal.prepare(&self.path, root, flat, &native, &held.directory, witnesses)?;
        let publish = held.clone();
        committed(storage.try_move_mappings_guarded(pairs, move || publish.publish()))?;
        held.check(&native, flat)?;
        receipt.finish()?;
        let observations = self.folders.as_mut().expect("observed migration baseline");
        observations.remove(flat);
        observations.insert(
            native.clone(),
            super::super::albums::ObservedFolder::from_pin(&held.directory, held.pin.try_clone()?)?,
        );
        self.server_folders.retain(|_, p| p != flat && p != &native);
        self.server_folders.insert(id.clone(), native.clone());
        self.album_names.remove(flat);
        self.album_names
            .insert(native.clone(), Some(title.to_owned()));
        if let Some(previous) = &mut self.suspended_album_names {
            previous.remove(flat);
            previous.insert(native, Some(title.to_owned()));
        }
        Ok(())
    }
}

// A content comparison can take time. Recheck the album IDs, title and
// memberships before the rename, including albums excluded from local sync.
async fn confirm_memberships(
    http: &AccessHttp<'_>,
    inventory: &Inventory,
    owner: &str,
    expected: &HashSet<String>,
) -> Result<(), Failure> {
    let conflict =
        || problem("Immich album identity or membership changed during the original comparison");
    let albums = http.list_albums().await?;
    if albums.iter().collect::<HashSet<_>>() != inventory.albums.iter().collect::<HashSet<_>>() {
        return Err(conflict());
    }
    let mut budget = SCAN_LIMIT;
    let mut found = HashSet::new();
    for (id, _) in &albums {
        let rows = http.album_assets(id).await?;
        budget = budget.checked_sub(rows.len()).ok_or_else(conflict)?;
        for asset in rows {
            if expected.contains(&asset.id) && (id != owner || !found.insert(asset.id)) {
                return Err(conflict());
            }
        }
    }
    if &found != expected {
        return Err(conflict());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_oversized_album_leaves_the_comparison_budget_for_an_independent_album() {
        let mut budget = ComparisonBudget { remaining: 8 };
        let first = budget.album_size(0, 6).ok().unwrap();
        assert!(budget.album_size(first, 4).is_err());
        assert!(budget.album_size(0, 8).is_ok());
        assert!(budget.album_size(u64::MAX, 1).is_err());
        budget.start(3).ok().unwrap();
        assert!(budget.album_size(0, 5).is_ok());
        assert!(budget.album_size(0, 6).is_err());
    }
}
