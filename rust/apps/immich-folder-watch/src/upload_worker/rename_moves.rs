//! Bounded session evidence for mapped files outside the first open-file observations.
mod unlink;
use super::moves::LocalFile;
use super::reconcile::{OtherSources, RemoteFile, problem};
use super::*;
use ifw_persistence::SyncEntry;
use safe_fs::{FileIdentity, RenameToken};
use std::io::Read;

struct Witness {
    asset: String,
    proof: Proof,
    identity: FileIdentity,
    fingerprint: Fingerprint,
    synchronized: UtcTicks,
    unlink: Option<unlink::Observation>,
}

enum Proof {
    // Keep an uncompleted Windows publication bound to its original mapping.
    // A later restore scan cannot promote a replacement at this name.
    #[cfg(windows)]
    UnconfirmedPublication,
    Generation {
        file: RenameToken,
        parent: RenameToken,
    },
    #[cfg(windows)]
    Watch {
        mark: safe_fs::watch::RenameMark,
        parent: FileIdentity,
    },
    // The same raw ID and attributes may suggest an ambiguous rename. They can
    // only defer a duplicate upload, never establish a move or a deletion.
    Unverified,
}

#[derive(PartialEq, Eq)]
enum IdentityMatch {
    Proven,
    Different,
    Ambiguous,
}

impl Witness {
    fn matches(&self, row: &SyncEntry) -> bool {
        row.status == EntryStatus::Synchronized
            && row.asset_id.as_deref() == Some(&self.asset)
            && row.last_synchronized_at_utc == self.synchronized
            && row.file_size == self.fingerprint.size
            && row.last_write_time_utc == self.fingerprint.modified
    }

    fn identify(
        &self,
        directory: &Directory,
        file: &VerifiedFile,
        #[cfg(windows)] window: Option<&safe_fs::watch::RenameWindow>,
        #[cfg(windows)] old: &Path,
        #[cfg(windows)] new: &Path,
    ) -> io::Result<IdentityMatch> {
        if self.identity != file.identity() {
            return Ok(IdentityMatch::Different);
        }
        // A download can invalidate its own pre-scan notification window.
        // On local NTFS the live unlink observation still holds both the
        // original file and its parent. Neither ID can have been recycled.
        #[cfg(windows)]
        if matches!(self.proof, Proof::Unverified | Proof::Watch { .. })
            && let Some(pin) = &self.unlink
            && pin.pins_original(directory, self.identity)?
            && file.is_current_single_link()?
        {
            return Ok(IdentityMatch::Proven);
        }
        match &self.proof {
            Proof::Generation {
                file: expected,
                parent,
            } => match file.rename_token()? {
                Some(actual) if &actual != expected => Ok(IdentityMatch::Different),
                Some(_) if directory.rename_token()?.as_ref() == Some(parent) => {
                    Ok(IdentityMatch::Proven)
                }
                _ => Ok(IdentityMatch::Ambiguous),
            },
            #[cfg(windows)]
            Proof::Watch { mark, parent }
                if directory.matches_notify_reference(*parent)?
                    && file.matches_notify_reference(self.identity)?
                    && window.is_some_and(|w| {
                        w.proves_since(mark, old, new, *parent, file.identity())
                    }) =>
            {
                Ok(IdentityMatch::Proven)
            }
            _ => Ok(IdentityMatch::Ambiguous),
        }
    }

    fn charge(path: &Path, asset: &str) -> usize {
        // Include two maximum-size kernel handles, map slots and owned text.
        1024 + 2 * path.as_os_str().len() + asset.len()
    }
}

#[cfg(all(test, windows))]
#[test]
fn pinned_ntfs_rename_requires_the_original_file_and_parent() {
    use std::fs;

    let fixture = super::tests::Fixture::new();
    let (worker, _storage) = fixture.start("sync", 1);
    let media = &worker.sources[0].path;
    let parent = Directory::open_root(media).unwrap();
    let other = Directory::open_root(&media.join("holidays")).unwrap();
    let old = Path::new("download.jpg");
    let new = Path::new("renamed.jpg");
    fs::write(media.join(old), b"original").unwrap();
    let held = parent.open_single_link_file(old.as_os_str()).unwrap();
    let id = held.identity();
    let fingerprint = Fingerprint::read(&held).unwrap();
    let clock = utc(SystemTime::now()).unwrap();
    let mut index = Index::new(1);
    assert!(index.reserve_publication(old, "asset", fingerprint, clock, id));
    index.observe(
        old.to_owned(),
        &parent,
        old,
        "asset",
        fingerprint,
        clock,
        id,
        &LocalFile::Transferred(&held),
        true,
        None,
    );
    drop(held);
    fs::rename(media.join(old), media.join(new)).unwrap();
    let moved = parent.open_single_link_file(new.as_os_str()).unwrap();
    let witness = index.entries.get_mut(old).unwrap();
    let classify = |w: &Witness, dir, file| w.identify(dir, file, None, old, new).unwrap();
    assert!(classify(witness, &parent, &moved) == IdentityMatch::Proven);
    assert!(classify(witness, &other, &moved) == IdentityMatch::Ambiguous);
    fs::write(media.join(old), b"original").unwrap();
    let copy = parent.open_single_link_file(old.as_os_str()).unwrap();
    assert!(classify(witness, &parent, &copy) == IdentityMatch::Different);
    witness.unlink.as_mut().unwrap().reject();
    assert!(classify(witness, &parent, &moved) == IdentityMatch::Ambiguous);
}

#[cfg(windows)]
#[test]
fn indexed_album_move_releases_only_selected_children() {
    let fixture = super::tests::Fixture::new();
    let (mut worker, _storage) = fixture.start("sync", 1);
    let source = &mut worker.sources[0];
    source.held_root().unwrap();
    let mut index = Index::new(1);
    let clock = utc(SystemTime::now()).unwrap();
    for folder in ["Spring", "Springtime"] {
        let relative = Path::new(folder).join("photo.jpg");
        std::fs::create_dir(source.path.join(folder)).unwrap();
        std::fs::write(source.path.join(&relative), b"original").unwrap();
        let parent = source.parent(&relative).unwrap();
        let held = parent
            .open_single_link_file(OsStr::new("photo.jpg"))
            .unwrap();
        let key = source.path_key(&relative);
        index.observe(
            key.clone(),
            &parent,
            &relative,
            folder,
            Fingerprint::read(&held).unwrap(),
            clock,
            held.identity(),
            &LocalFile::Transferred(&held),
            false,
            None,
        );
        assert!(index.entries[&key].unlink.is_some());
    }
    let bytes = index.bytes;
    index.release_album_files(&source.path_key(Path::new("spring")));
    assert_eq!(index.bytes, bytes);
    for folder in ["Spring", "Springtime"] {
        let key = source.path_key(&Path::new(folder).join("photo.jpg"));
        assert_eq!(index.entries[&key].unlink.is_some(), folder == "Springtime");
    }
    std::fs::rename(source.path.join("Spring"), source.path.join("Summer")).unwrap();
}

pub(super) struct Index {
    entries: HashMap<PathBuf, Witness>,
    bytes: usize,
    limit: usize,
    cursor: usize,
    unlink_pool: unlink::Pool,
}

impl Index {
    pub(super) fn new(sync_sources: usize) -> Self {
        Self {
            entries: HashMap::new(),
            bytes: 0,
            limit: (32 << 20) / sync_sources.max(1),
            cursor: 0,
            unlink_pool: unlink::Pool::default(),
        }
    }

    pub(super) fn contains(&self, name: &Path) -> bool {
        self.entries.contains_key(name)
    }

    #[cfg(windows)]
    pub(super) fn reserve_publication(
        &mut self,
        path: &Path,
        asset: &str,
        fingerprint: Fingerprint,
        synchronized: UtcTicks,
        identity: FileIdentity,
    ) -> bool {
        self.remove(path);
        self.insert(
            path.to_owned(),
            Witness {
                asset: asset.to_owned(),
                proof: Proof::UnconfirmedPublication,
                identity,
                fingerprint,
                synchronized,
                unlink: None,
            },
        );
        self.contains(path)
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn observe(
        &mut self,
        key: PathBuf,
        parent: &Directory,
        path: &Path,
        asset: &str,
        fingerprint: Fingerprint,
        synchronized: UtcTicks,
        identity: FileIdentity,
        selected: &LocalFile<'_>,
        #[cfg(windows)] new_publication: bool,
        #[cfg(windows)] window: Option<&safe_fs::watch::RenameWindow>,
    ) {
        let Some(name) = path.file_name() else { return };
        if let Some(previous) = self.entries.get_mut(&key)
            && previous.asset == asset
            && previous.synchronized == synchronized
            && previous.fingerprint == fingerprint
        {
            #[cfg(windows)]
            if matches!(previous.proof, Proof::UnconfirmedPublication) && !new_publication {
                return;
            }
            // Do not rebind a mapping to a replacement. An event-based witness
            // may refresh its mark while the old file is still at its name.
            if previous.identity != identity {
                if let Some(obs) = &mut previous.unlink {
                    obs.reject();
                }
                return;
            }
            if let Proof::Generation {
                file,
                parent: expected_parent,
            } = &previous.proof
            {
                // Re-arm after a move back only for the same file and parent generations.
                if previous
                    .unlink
                    .as_ref()
                    .is_none_or(unlink::Observation::needs_rearm)
                {
                    let _ = selected.on_current(parent, name, |held| {
                        if held.rename_token()?.as_ref() == Some(file)
                            && parent.rename_token()?.as_ref() == Some(expected_parent)
                        {
                            previous.unlink.take();
                            previous.unlink = self
                                .unlink_pool
                                .observe(parent, path, held, true, fingerprint)
                                .ok();
                        }
                        Ok(())
                    });
                }
                return;
            }
        }
        if !self.contains(&key) && self.bytes + Witness::charge(&key, asset) > self.limit {
            return;
        }
        let Ok(Some(proof)) = selected.on_current(parent, name, |held| {
            if let (Some(file), Some(parent)) = (held.rename_token()?, parent.rename_token()?) {
                return Ok(Proof::Generation { file, parent });
            }
            #[cfg(windows)]
            if let Some(mark) = window.and_then(|w| w.mark()) {
                let id = parent.directory_identity()?;
                if parent.matches_notify_reference(id)?
                    && held.matches_notify_reference(identity)?
                    && held.is_current_single_link()?
                    && parent.single_link_identity(name)? == held.identity()
                {
                    return Ok(Proof::Watch { mark, parent: id });
                }
            }
            Ok(Proof::Unverified)
        }) else {
            return;
        };
        // Windows refreshes its native rename mark independently of the continuous unlink pin.
        let mut unlink = self
            .remove(&key)
            .filter(|w| {
                w.asset == asset
                    && w.synchronized == synchronized
                    && w.fingerprint == fingerprint
                    && w.identity == identity
            })
            .and_then(|w| w.unlink);
        if unlink.is_none() {
            unlink = selected
                .on_current(parent, name, |held| {
                    self.unlink_pool.observe(
                        parent,
                        path,
                        held,
                        matches!(selected, LocalFile::Restored(_)),
                        fingerprint,
                    )
                })
                .ok()
                .flatten();
        }
        #[cfg(windows)]
        if new_publication && unlink.is_none() {
            self.reserve_publication(&key, asset, fingerprint, synchronized, identity);
            return;
        }
        self.insert(
            key,
            Witness {
                asset: asset.to_owned(),
                proof,
                identity,
                fingerprint,
                synchronized,
                unlink,
            },
        );
    }

    fn insert(&mut self, path: PathBuf, witness: Witness) {
        let charge = Witness::charge(&path, &witness.asset);
        if self.bytes + charge <= self.limit {
            self.bytes += charge;
            self.entries.insert(path, witness);
        }
    }

    fn remove(&mut self, path: &Path) -> Option<Witness> {
        let prior = self.entries.remove(path)?;
        self.bytes -= Witness::charge(path, &prior.asset);
        Some(prior)
    }

    pub(super) fn retain(&mut self, mappings: &HashMap<PathBuf, SyncEntry>) {
        self.entries.retain(|path, prior| {
            if mappings.get(path).is_some_and(|row| prior.matches(row)) {
                true
            } else {
                self.bytes -= Witness::charge(path, &prior.asset);
                false
            }
        });
        self.unlink_pool.prune();
    }

    pub(super) fn release_unlinked(&mut self) {
        for witness in self.entries.values_mut() {
            if let Some(observation) = &mut witness.unlink {
                observation.release(witness.fingerprint.size);
            }
        }
    }

    pub(super) fn clear_album_membership(&mut self) {
        for witness in self.entries.values_mut() {
            if let Some(observation) = &mut witness.unlink {
                observation.observed_album = false;
            }
        }
    }

    pub(super) fn observe_album_member(
        &mut self,
        key: &Path,
        asset: &str,
        synchronized: UtcTicks,
        identity: FileIdentity,
        parent: &Directory,
    ) {
        if let Some(witness) = self.entries.get_mut(key)
            && witness.asset == asset
            && witness.synchronized == synchronized
            && witness.identity == identity
            && let Some(observation) = &mut witness.unlink
        {
            observation.observed_album = observation.watches_current_name(parent).unwrap_or(false);
        }
    }

    pub(super) fn matches_album_member(
        &self,
        key: &Path,
        row: &SyncEntry,
        identity: FileIdentity,
        parent: &Directory,
    ) -> io::Result<bool> {
        match self
            .entries
            .get(key)
            .filter(|w| w.matches(row) && w.identity == identity)
            .and_then(|w| w.unlink.as_ref())
        {
            Some(observation) if observation.observed_album => {
                observation.watches_current_name(parent)
            }
            _ => Ok(false),
        }
    }

    pub(super) fn removed_file(
        &self,
        key: &Path,
        row: &SyncEntry,
        parent: &Directory,
    ) -> io::Result<Option<(FileIdentity, Option<&str>)>> {
        match self
            .entries
            .get(key)
            .filter(|w| w.matches(row))
            .and_then(|w| Some((w.identity, w.unlink.as_ref()?)))
        {
            Some((id, witness)) => Ok(witness.removed(parent)?.map(|digest| (id, digest))),
            None => Ok(None),
        }
    }

    pub(super) fn forget(&mut self, key: &Path) {
        self.remove(key);
    }

    // A validated directory move also has to close handles beyond the
    // first 256 files. Keep identity and failed publication records until
    // the next mapping inventory, even if the directory move fails.
    #[cfg(windows)]
    pub(super) fn release_album_files(&mut self, prefix: &Path) {
        for (path, witness) in &mut self.entries {
            if path.starts_with(prefix) {
                witness.unlink = None;
            }
        }
        self.unlink_pool.prune();
    }

    pub(super) fn saw_name(&mut self, key: &Path) {
        if let Some(obs) = self.entries.get_mut(key).and_then(|w| w.unlink.as_mut()) {
            obs.saw_name();
        }
    }

    pub(super) fn check_occupant(&mut self, key: &Path, held: &VerifiedFile) {
        let Some(witness) = self.entries.get_mut(key) else {
            return;
        };
        let Some(obs) = &mut witness.unlink else {
            return;
        };
        if witness.identity != held.identity()
            || matches!(&witness.proof, Proof::Generation { file, .. }
                if held.rename_token().ok().flatten().as_ref() != Some(file))
        {
            obs.reject();
        }
    }
}

impl Source {
    /// Enumerate each affected parent once. The cheap file ID selects candidates
    /// only; the generation from the actual open file must also match.
    fn rename_candidates<'a>(
        &self,
        mappings: &'a HashMap<PathBuf, SyncEntry>,
    ) -> Result<Vec<(PathBuf, &'a SyncEntry, bool)>, Failure> {
        let mut parents = HashMap::<&Path, HashMap<[u8; 24], Vec<&SyncEntry>>>::new();
        for (key, witness) in &self.rename_index.entries {
            let row = &mappings[key];
            let old = Path::new(&row.relative_path);
            if !self.selects_sync_mapping(old, &row.album_name) {
                continue;
            }
            let Some(leaf) = old.file_name() else {
                continue;
            };
            let parent = match self.parent(old) {
                Ok(parent) => parent,
                Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
                Err(e) => return Err(e.into()),
            };
            if !parent.entry_present(leaf)? {
                parents
                    .entry(old.parent().expect("checked relative filename"))
                    .or_default()
                    .entry(witness.identity.to_bytes())
                    .or_default()
                    .push(row);
            }
        }

        let mut candidates = Vec::new();
        let mut remaining = super::reconcile::READ_SOURCE;
        for (relative, wanted) in parents {
            // Each old name in the group belongs to this same lexical parent.
            let first = wanted.values().next().expect("nonempty missing group")[0];
            let dir = self.parent(Path::new(&first.relative_path))?;
            dir.visit_entries(
                || check_inventory_stop(&self.stop_requested),
                |entry| {
                    if entry.kind == EntryKind::File {
                        let dest = relative.join(&entry.name);
                        if self.selects_sync_file(&dest) {
                            let id = dir.file_identity(&entry.name)?;
                            if let Some(rows) = wanted.get(&id.to_bytes()) {
                                super::moves::charge_candidate(&mut remaining, &dest)?;
                                candidates.push((dest, rows[0], rows.len() == 1));
                            }
                        }
                    }
                    Ok(())
                },
            )?;
        }
        let mut counts = HashMap::new();
        for (_, row, _) in &candidates {
            *counts.entry(row.rowid).or_insert(0) += 1;
        }
        for (_, row, unique) in &mut candidates {
            *unique &= counts[&row.rowid] == 1;
        }
        candidates.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.rowid.cmp(&b.1.rowid)));
        Ok(candidates)
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) async fn reconcile_index_moves(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        mappings: &HashMap<PathBuf, SyncEntry>,
        excluded: &std::collections::HashSet<PathBuf>,
        excluded_ids: &HashMap<String, usize>,
        files: &[RemoteFile],
        others: OtherSources<'_>,
        allow_move: bool,
        report: &mut ScanReport,
    ) -> Result<bool, Failure> {
        let mut candidates = self.rename_candidates(mappings)?;
        let count = candidates.len();
        if count == 0 {
            return Ok(false);
        }
        let start = self.rename_index.cursor % count;
        candidates.rotate_left(start);
        let mut comparisons = 0;
        for (i, (target, row, unique)) in candidates.into_iter().enumerate() {
            let old_key = self.path_key(Path::new(&row.relative_path));
            let witness = &self.rename_index.entries[&old_key];
            let dest_key = self.path_key(&target);
            let old = Path::new(&row.relative_path);
            let identify = |dir: &Directory, file: &VerifiedFile| {
                witness.identify(
                    dir,
                    file,
                    #[cfg(windows)]
                    self.rename_events.as_ref(),
                    #[cfg(windows)]
                    old,
                    #[cfg(windows)]
                    &target,
                )
            };
            let opened = (|| -> io::Result<_> {
                let dir = self.parent(&target)?;
                let file = dir.open_file(target.file_name().expect("enumerated filename"))?;
                let identity = identify(&dir, &file)?;
                Ok((dir, file, identity))
            })();
            let (dir, mut file, identity) = match opened {
                Ok(opened) => opened,
                Err(error) => {
                    self.blocked.insert(dest_key);
                    self.blocked.insert(old_key);
                    report.error(&self.path.join(&target), &error.to_string());
                    continue;
                }
            };
            if identity == IdentityMatch::Different
                || (identity == IdentityMatch::Ambiguous
                    && Fingerprint::read(&file)? != witness.fingerprint)
            {
                continue;
            }
            self.blocked.insert(dest_key.clone());
            self.blocked.insert(old_key.clone());
            if !allow_move || !unique || identity != IdentityMatch::Proven {
                report.error(
                    &self.path.join(&target),
                    "local rename identity is ambiguous; both originals retained",
                );
                continue;
            }
            if comparisons >= 4 {
                report.pending += 1;
                continue;
            }
            comparisons += 1;
            self.rename_index.cursor = (start + i + 1) % count;
            let expected = &witness.asset;
            #[cfg(windows)]
            let mut keep_pin = false;
            let check = async {
                let name = old
                    .file_name()
                    .ok_or_else(|| problem("missing mapped filename"))?;
                let target_text = target
                    .to_str()
                    .ok_or_else(|| problem("invalid renamed filename"))?;
                let mut remote = files.iter().filter(|r| &r.asset.id == expected);
                if !remote.next().is_some_and(|r| r.album == row.album_name)
                    || remote.next().is_some()
                    || files
                        .iter()
                        .any(|r| &r.asset.id != expected && self.path_key(&r.path) == dest_key)
                    || mappings
                        .values()
                        .filter(|r| r.asset_id.as_ref() == Some(expected))
                        .count()
                        != 1
                    || mappings.contains_key(&dest_key)
                    || excluded.contains(&dest_key)
                    || excluded_ids.contains_key(expected)
                    || self.album_for(&target)? != row.album_name
                {
                    return Err(problem(
                        "renamed file has ambiguous ownership; both originals retained",
                    ));
                }
                let changed = file.change_stamp()?;
                let unchanged = |held: &VerifiedFile| -> io::Result<bool> {
                    Ok(identify(&dir, held)? == IdentityMatch::Proven
                        && self.check_root(root)?
                        && self.parent(&target)?.same_directory(&dir)?
                        && !dir.entry_present(name)?
                        && held.is_current_single_link()?
                        && held.change_stamp()? == changed
                        && Fingerprint::read(held)? == witness.fingerprint)
                };
                if !unchanged(&file)? {
                    return Err(problem("renamed file changed; existing mapping retained"));
                }
                // Reuse the read-only ownership checks across configured roots and albums.
                others
                    .check_exclusive_asset(http, storage, self, root, row)
                    .await?;
                let remote = http
                    .active_original_digest(expected, witness.fingerprint.size)
                    .await?;
                let mut local = super::repairs::MediaDigest::default();
                let bytes = io::copy(&mut (&mut file).take(witness.fingerprint.size), &mut local)?;
                if bytes != witness.fingerprint.size
                    || local.finish() != remote
                    || !unchanged(&file)?
                {
                    return Err(problem(
                        "renamed file differs from the active Immich original; both retained",
                    ));
                }
                let original = self
                    .mapping()?
                    .validate_stored(row)
                    .map_err(io::Error::other)?;
                let mut raw = super::repairs::raw(row)?;
                raw.relative_path = Some(target_text.into());
                let replacement = self
                    .mapping()?
                    .validate_entry(raw)
                    .map_err(io::Error::other)?;
                // Decide while the verified link is still present. A delete
                // during the database commit must reach the observation.
                #[cfg(windows)]
                if let Some(pin) = &witness.unlink {
                    keep_pin = pin.pins_original(&dir, witness.identity)?;
                }
                committed(storage.try_move_mapping(original, replacement))?;
                Ok::<_, Failure>(())
            }
            .await;
            if let Err(error) = check {
                report.error(&self.path.join(&target), &error.message);
                continue;
            }
            let mut moved = self
                .rename_index
                .remove(&old_key)
                .expect("verified original witness");
            // Linux watches the old name. On NTFS keep the continuous
            // file and parent observation across a second immediate move
            // or unlink, even before a new inventory can run.
            #[cfg(target_os = "linux")]
            {
                moved.unlink = None;
            }
            #[cfg(windows)]
            {
                if !keep_pin {
                    moved.unlink = None;
                }
                if let Some(pin) = &mut moved.unlink {
                    pin.observed_album = false;
                }
            }
            self.rename_index.insert(dest_key, moved);
            self.missing_since.remove(&old_key);
            return Ok(true);
        }
        Ok(false)
    }
}
