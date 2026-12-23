//! One transfer per native path, including independently admitted uploadNew edits.
use super::*;
use ifw_persistence::{SyncEntry, worker::MappingFile};

pub(super) struct Roots(HashMap<PathBuf, Vec<usize>>);
pub(super) type MappingRoots = Arc<HashMap<PathBuf, MappingSource>>;

// A bind mount can expose a whole directory under an unrelated source
// label. Index the directories we actually visited, including empty ones.
// The index can veto deletion, never authorize opening or removing a file.
pub(super) struct Directories {
    paths: HashMap<[u8; 24], Vec<(usize, PathBuf)>>,
    remaining: Option<usize>,
    incomplete: bool,
}

impl Directories {
    pub fn new(sources: &[Source]) -> Self {
        let enabled = sources.len() > 1 && sources.iter().any(|source| source.delete_after);
        Self {
            paths: HashMap::new(),
            remaining: enabled.then_some(SCAN_LIMIT),
            incomplete: false,
        }
    }

    pub fn observe(&mut self, index: usize, id: FileIdentity, parent: &Path) {
        let Some(remaining) = &mut self.remaining else {
            return;
        };
        if *remaining == 0 {
            self.incomplete = true;
            return;
        }
        *remaining -= 1;
        self.paths
            .entry(id.to_bytes())
            .or_default()
            .push((index, parent.to_owned()));
    }

    pub fn incomplete(&self, inventoried: &[bool]) -> bool {
        self.incomplete || (self.remaining.is_some() && inventoried.contains(&false))
    }

    fn keep_alias(&self, sources: &[Source], item: &Candidate) -> bool {
        let owner = &sources[item.source];
        if !owner.delete_after {
            return false;
        }
        let Some(paths) = self
            .paths
            .get(&item.parent.to_bytes())
            .filter(|p| p.len() > 1)
        else {
            return false;
        };
        let leaf = item.relative.file_name().expect("inventoried file");
        let name = owner.path_key(&owner.path.join(&item.relative));
        paths.iter().any(|(index, parent)| {
            let other = &sources[*index];
            let relative = parent.join(leaf);
            // Equal native names already share one mapping transaction.
            // Distinct labels cannot contribute to that transaction. Never
            // remove their common original on behalf of just one label.
            other.filter.file(&relative) && other.path_key(&other.path.join(relative)) != name
        })
    }
}

impl Roots {
    pub fn new(sources: &mut [Source]) -> Self {
        let mut roots: HashMap<_, Vec<_>> = HashMap::new();
        for (index, source) in sources.iter().enumerate() {
            roots
                .entry(source.path_key(&source.path))
                .or_default()
                .push(index);
        }
        let mut overlapping = HashSet::new();
        for (path, members) in &roots {
            if members.len() > 1 {
                overlapping.insert(path.clone());
            }
            for ancestor in path.ancestors().skip(1) {
                if roots.contains_key(ancestor) {
                    overlapping.insert(path.clone());
                    overlapping.insert(ancestor.to_owned());
                }
            }
        }
        roots.retain(|root, _| overlapping.contains(root));
        let mappings = Arc::new(
            roots
                .iter()
                .filter_map(|(path, indices)| {
                    let upload = indices.iter().find(|&&i| !sources[i].sync)?;
                    Some((path.clone(), sources[*upload].mapping.clone()?))
                })
                .collect::<HashMap<_, _>>(),
        );
        for indices in roots.values() {
            for &index in indices {
                if sources[index].upload_new {
                    sources[index].upload_mappings = Arc::clone(&mappings);
                }
            }
        }
        Self(roots)
    }

    pub fn admit(
        &self,
        sources: &[Source],
        inventoried: &[bool],
        directories: &Directories,
        ready: &mut Vec<Candidate>,
    ) {
        if ready.is_empty() || (self.0.is_empty() && directories.paths.is_empty()) {
            return;
        }
        let mut observed = HashMap::new();
        for members in self.0.values() {
            for &index in members {
                if inventoried[index] && !sources[index].sync {
                    let source = &sources[index];
                    let paths = source
                        .files
                        .iter()
                        .filter(|(relative, _)| !source.unreadable.contains_key(*relative))
                        .map(|(relative, entry)| (source.path_key(relative), entry))
                        .collect::<HashMap<_, _>>();
                    observed.insert(index, paths);
                }
            }
        }
        ready.retain_mut(|item| {
            item.keep_local = directories.keep_alias(sources, item);
            let peers = self.members(sources, &observed, item);
            if peers
                .iter()
                .any(|member| member.eligible && member.index < item.source && !member.independent)
            {
                return false;
            }
            item.others = peers;
            true
        });
    }

    fn members(
        &self,
        sources: &[Source],
        observed: &HashMap<usize, HashMap<PathBuf, &Observation>>,
        candidate: &mut Candidate,
    ) -> Vec<Member> {
        let source = &sources[candidate.source];
        if source.sync || self.0.is_empty() {
            return Vec::new();
        }
        let full = source.path.join(&candidate.relative);
        let key = source.path_key(&full);
        let mut others = Vec::new();
        for ancestor in key.ancestors().skip(1) {
            let Some(indices) = self.0.get(ancestor) else {
                continue;
            };
            let relative: PathBuf = full
                .components()
                .skip(ancestor.components().count())
                .collect();
            for index in indices
                .iter()
                .copied()
                .filter(|index| *index != candidate.source)
            {
                let other = &sources[index];
                let covered = (other.recursive || relative.components().count() == 1)
                    && other.filter.file(&relative);
                if other.sync {
                    // Mirrors retain their own files and never participate in
                    // the upload-only mapping or cleanup transaction.
                    candidate.keep_local |= covered;
                    continue;
                }
                let entry = observed
                    .get(&index)
                    .and_then(|files| files.get(&other.path_key(&relative)));
                let eligible =
                    covered && entry.is_some_and(|e| e.fingerprint == candidate.fingerprint);
                others.push(Member {
                    index,
                    baseline: entry.is_some_and(|e| {
                        matches!(
                            e.state,
                            State::Initial
                                | State::Waiting {
                                    baseline_only: true,
                                    ..
                                }
                        )
                    }),
                    independent: source.upload_new || other.upload_new,
                    same_root: source.path_key(&source.path) == ancestor,
                    covered,
                    eligible,
                    relative: relative.clone(),
                });
            }
        }
        others.sort_unstable_by_key(|member| member.index);
        others
    }
}

pub(super) struct Member {
    index: usize,
    baseline: bool,
    independent: bool,
    same_root: bool,
    eligible: bool,
    covered: bool,
    relative: PathBuf,
}

impl Member {
    pub(super) fn retains(&self, sources: &[Source]) -> bool {
        self.covered && !sources[self.index].delete_after
    }
}

impl Source {
    // The pending token must identify the committed transfer even if a nested
    // source owns the only SQLite row. These are database labels only. Target
    // still verifies the two directory handles and file identities before use.
    pub(super) fn previous_upload(
        &self,
        storage: &StorageHandle,
        relative: &Path,
    ) -> io::Result<Option<SyncEntry>> {
        let lookup = |mapping: &MappingSource, path: &Path| {
            let name = path
                .to_str()
                .ok_or_else(|| io::Error::other("invalid relative media path"))?;
            let key = mapping.clone().file(name).map_err(io::Error::other)?;
            committed(storage.try_get_mapping(key, READ_ONE))
        };
        let own = lookup(self.mapping()?, relative)?;
        if own.is_some() || self.upload_mappings.is_empty() {
            return Ok(own);
        }
        let full = self.path.join(relative);
        let root = self.path_key(&self.path);
        for ancestor in self.path_key(&full).ancestors().skip(1) {
            if ancestor != root
                && let Some(mapping) = self.upload_mappings.get(ancestor)
            {
                let path = full
                    .components()
                    .skip(ancestor.components().count())
                    .collect::<PathBuf>();
                if let Some(row) = lookup(mapping, &path)? {
                    return Ok(Some(row));
                }
            }
        }
        Ok(None)
    }
}

impl Candidate {
    pub(super) fn cleanup_peers(
        &self,
        sources: &[Source],
    ) -> impl Iterator<Item = (usize, PathBuf)> {
        self.others
            .iter()
            .filter(|m| m.independent && m.eligible)
            .map(|m| (m.index, sources[m.index].path_key(&m.relative)))
    }

    pub(super) fn waits_for_inventory(
        &self,
        sources: &[Source],
        edits: &pending::Edits,
    ) -> io::Result<bool> {
        if edits.unavailable(&sources[self.source], &self.relative)? {
            return Ok(true);
        }
        // Even a non-recursive peer can own the original SQLite label.
        // Use the relative name under that peer's own directory handle.
        for member in &self.others {
            if edits.unavailable(&sources[member.index], &member.relative)? {
                return Ok(true);
            }
        }
        Ok(false)
    }
}

/// The first eligible source supplies the upload and album. Existing SQLite
/// ownership survives a reordering of the configured sources.
pub(super) struct Target {
    pub existing: Option<SyncEntry>,
    duplicate_rows: Vec<SyncEntry>,
    absent: Vec<MappingFile>,
    pub shared: bool,
    pub mapping: MappingSource,
    pub source: PathBuf,
    pub relative: String,
    pub also_assign: Vec<String>,
    pub keep_album: bool,
    pub delete_after: bool,
    pub shared_cleanup: bool,
}

impl Target {
    pub fn retries_cleanup(&self, item: &Candidate) -> bool {
        self.delete_after
            && self
                .matching(item)
                .is_some_and(|entry| entry.direction == TransferDirection::Upload)
    }

    pub fn waits_for_edit(&self, item: &Candidate, edits: &pending::Edits) -> bool {
        // Only a verified cleanup retry uploads again. A previous download
        // can still take the album-only branch in a delete-after source.
        self.matching(item).is_some_and(|entry| {
            !self.retries_cleanup(item)
                && (edits.protects(entry)
                    || self.duplicate_rows.iter().any(|row| edits.protects(row)))
        })
    }

    pub fn matching(&self, item: &Candidate) -> Option<&SyncEntry> {
        self.existing.as_ref().filter(|entry| {
            entry.status == EntryStatus::Synchronized
                && entry.file_size == item.fingerprint.size
                && entry.last_write_time_utc == item.fingerprint.modified
                // A live edit can restore the size and time of an older upload.
                // A new SQLite commit still wins after a crash before queue removal.
                // Cleanup retries always re-upload and verify the original
                // before assignment, even when the version changed.
                && ((self.delete_after && entry.direction == TransferDirection::Upload)
                    || item.superseded.is_none_or(|old| {
                        old != pending::UNRESOLVED && pending::transfer(entry) != old
                            && !self.duplicate_rows.iter().any(|row| pending::transfer(row) == old)
                    }))
        })
    }

    pub fn select(
        storage: &StorageHandle,
        sources: &[Source],
        item: &Candidate,
    ) -> Result<Self, Failure> {
        let owner = &sources[item.source];
        let relative = item
            .relative
            .to_str()
            .ok_or_else(|| io::Error::other("invalid relative media path"))?;
        // A second observation of the same slot needs no additional
        // database read. It still has a say in retaining the original.
        let shared = item.others.iter().any(|m| !m.independent || !m.same_root);
        let mut absent = Vec::new();
        let mut read = |source: &Source, relative: &str| -> io::Result<_> {
            let key = source
                .mapping()?
                .clone()
                .file(relative)
                .map_err(io::Error::other)?;
            if !shared {
                return committed(storage.try_get_mapping(key, READ_ONE));
            }
            let row = committed(storage.try_get_shared_upload_mapping(key.clone(), READ_ONE))?;
            if row.is_none() {
                absent.push(key);
            }
            Ok(row)
        };
        let mut target = Self {
            existing: read(owner, relative)?,
            duplicate_rows: Vec::new(),
            absent: Vec::new(),
            shared,
            mapping: owner.mapping()?.clone(),
            source: owner.path.clone(),
            relative: relative.into(),
            also_assign: Vec::new(),
            keep_album: false,
            shared_cleanup: false,
            // An unobserved configured peer cannot authorize removal.
            delete_after: owner.delete_after
                && !item.keep_local
                && item
                    .others
                    .iter()
                    .all(|m| !m.covered || (m.eligible && sources[m.index].delete_after)),
        };
        // A mapping under a different root cannot admit an existing file
        // into this uploadNew source's initial inventory.
        if item.baseline_only && target.existing.is_none() {
            return Ok(target);
        }
        if !shared {
            target.include_peer_albums(sources, item)?;
            return Ok(target);
        }
        let filename = item
            .relative
            .file_name()
            .ok_or_else(|| io::Error::other("missing upload filename"))?;
        let parent = owner.parent(&item.relative)?;
        let media = parent.open_file(filename)?;
        for member in item
            .others
            .iter()
            .filter(|m| !m.independent || !m.same_root)
        {
            let other = &sources[member.index];
            let relative = member
                .relative
                .to_str()
                .ok_or_else(|| io::Error::other("invalid relative media path"))?;
            let historical = read(other, relative)?;
            // Changing a filter does not move or discard the old SQLite label.
            if !member.eligible && historical.is_none() {
                continue;
            }
            if historical.as_ref().is_some_and(|row| !can_share(row)) {
                return Err(conflicting_history());
            }
            let other_parent = other.parent(&member.relative)?;
            let other_file = other_parent.open_file(filename)?;
            if !owner.check_root(owner.root.as_ref().expect("selected root"))?
                || !other.check_root(other.root.as_ref().expect("selected root"))?
                || !parent.same_directory(&other_parent)?
                || media.identity() != other_file.identity()
                || Fingerprint::read(&media)? != item.fingerprint
                || !media.is_current_entry()?
                || !other_file.is_current_entry()?
            {
                return Err(io::Error::other(
                    "overlapping upload sources no longer identify the same file",
                )
                .into());
            }
            target.delete_after &= member.eligible && other.delete_after;
            if member.eligible && !member.independent {
                target.also_assign.push(other.album_for(&member.relative)?);
            }
            let Some(row) = historical else { continue };
            if let Some(first) = &target.existing {
                if first.rowid == row.rowid
                    || target
                        .duplicate_rows
                        .iter()
                        .any(|entry| entry.rowid == row.rowid)
                {
                    continue;
                }
                if !can_share(first)
                    || first.asset_id != row.asset_id
                    || first.file_size != row.file_size
                    || first.last_write_time_utc != row.last_write_time_utc
                {
                    return Err(conflicting_history());
                }
                // Earlier prototypes could save both rows. Preserve both, and
                // avoid unlinking a file while a second persisted owner exists.
                target.delete_after = false;
                target.duplicate_rows.push(row);
            } else {
                target.existing = Some(row);
                target.mapping = other.mapping()?.clone();
            }
        }
        if let Some(row) = &target.existing {
            if !can_share(row) {
                return Err(conflicting_history());
            }
            // Keep the shipping writer's original source and relative spelling
            // when the same mapping is selected through a different folder.
            target.relative.clone_from(&row.relative_path);
            target.source = PathBuf::from(&row.source_path);
        }
        target.absent = absent;
        target.include_peer_albums(sources, item)?;
        Ok(target)
    }

    // Independent observations normally do their own album work. If the
    // original will be removed there will be no second opportunity.
    fn include_peer_albums(&mut self, sources: &[Source], item: &Candidate) -> Result<(), Failure> {
        for peer in item.others.iter().filter(|m| m.independent && m.eligible) {
            let album = sources[peer.index].album_for(&peer.relative)?;
            // An empty album on one source does not remove a membership
            // still requested by the other. Preserve its saved label too.
            if !album.is_empty()
                && self
                    .existing
                    .as_ref()
                    .is_some_and(|row| row.album_name == album)
            {
                self.keep_album = true;
            }
            if self.delete_after {
                if !peer.baseline {
                    self.also_assign.push(album);
                }
                self.shared_cleanup = true;
            }
        }
        Ok(())
    }

    /// A shared owner or one of its historical peers may change during HTTP.
    /// Recheck all old rows in the same transaction before recording a result.
    pub fn commit(&mut self, storage: &StorageHandle, update: MappingWrite) -> Result<(), Failure> {
        if !self.shared {
            committed(storage.try_write_mapping(update))?;
        } else {
            let mut rows = Vec::with_capacity(self.duplicate_rows.len() + 1);
            rows.extend(self.existing.take());
            rows.append(&mut self.duplicate_rows);
            committed(storage.try_write_shared_upload(
                rows,
                std::mem::take(&mut self.absent),
                update,
                self.mapping.text_profile(),
            ))?;
        }
        Ok(())
    }
}

fn can_share(row: &SyncEntry) -> bool {
    row.status == EntryStatus::Synchronized
        && row.direction == TransferDirection::Upload
        && row.tombstone_expires_at_utc.is_none()
        && row
            .asset_id
            .as_deref()
            .is_some_and(|id| !id.trim().is_empty())
}

fn conflicting_history() -> Failure {
    reconcile::problem(
        "Overlapping upload sources have conflicting saved mappings; resolve their history before uploading",
    )
}
