//! Follow local sync renames using observations of the original files.
use super::reconcile::{key, problem, tombstone};
use super::*;
use ifw_persistence::SyncEntry;
use safe_fs::{FileIdentity, FileObservation};
use std::fs::File;

pub(super) struct ConfirmedLocal {
    file: FileState,
    pub(super) parent: Option<File>,
    pub(super) fingerprint: Fingerprint,
    pub(super) asset: String,
    restored_digest: Option<String>,
}

enum FileState {
    Present(FileObservation),
    Removed,
    Replaced,
}

impl ConfirmedLocal {
    pub(super) fn was_unlinked(&self) -> bool {
        matches!(self.file, FileState::Removed)
    }

    /// A persisted mapping proves the old size and time only. Before using a
    /// newly observed file to trash that asset, compare the saved local hash
    /// to the bytes of the exact original that Immich would move to trash.
    pub(super) async fn matches_trash_original(
        &self,
        http: &AccessHttp<'_>,
    ) -> Result<bool, Failure> {
        let Some(expected) = &self.restored_digest else {
            return Ok(true);
        };
        let mut digest = super::repairs::MediaDigest::default();
        http.download_asset(&self.asset, &mut digest).await?;
        Ok(digest.finish() == *expected)
    }
}

impl Source {
    pub(super) fn reject_restored_file(&mut self, key: &Path) -> Failure {
        self.confirmed.remove(key);
        self.missing_since.remove(key);
        problem(
            "restored local file differs from the mapped Immich original; remote original retained",
        )
    }

    pub(super) fn remember_local(
        &mut self,
        path: &Path,
        parent: &Directory,
        asset: &str,
        fingerprint: Fingerprint,
        identity: FileIdentity,
        restored_file: Option<&mut VerifiedFile>,
    ) {
        let canonical = key(path);
        if let Some(prior) = self.confirmed.get_mut(&canonical) {
            if prior.asset == asset && prior.fingerprint == fingerprint {
                // Another object with the same length and timestamp does not
                // inherit the authority of the original file observation.
                if !matches!(&prior.file, FileState::Present(pin) if pin.identity() == identity) {
                    prior.file = FileState::Replaced;
                }
                return;
            }
        } else if self.confirmed.len() >= 256 {
            return;
        }
        let Some(name) = path.file_name() else { return };
        let Ok(file) = parent.observe_child_file(name) else {
            return;
        };
        if file.identity() != identity {
            return;
        }
        let parent_pin = match path.parent().filter(|dir| !dir.as_os_str().is_empty()) {
            Some(dir) => {
                let Some(name) = dir.file_name() else { return };
                let Ok(pin) = self
                    .parent(dir)
                    .and_then(|p| p.observe_child_directory(name))
                else {
                    return;
                };
                if !parent.matches_observation(&pin).unwrap_or(false) {
                    return;
                }
                Some(pin)
            }
            None => None,
        };
        let restored_digest = match restored_file {
            Some(held) => {
                let Ok(digest) = super::repairs::digest(held) else {
                    return;
                };
                if !held.is_current_single_link().unwrap_or(false)
                    || Fingerprint::read(held).ok() != Some(fingerprint)
                {
                    return;
                }
                Some(digest)
            }
            None => None,
        };
        self.confirmed.insert(
            canonical,
            ConfirmedLocal {
                file: FileState::Present(file),
                parent: parent_pin,
                fingerprint,
                asset: asset.into(),
                restored_digest,
            },
        );
    }

    pub(super) fn release_unlinked_files(&mut self) -> io::Result<()> {
        for witness in self.confirmed.values_mut() {
            if let FileState::Present(file) = &witness.file
                && file.is_unlinked()?
            {
                witness.file = FileState::Removed;
            }
        }
        Ok(())
    }

    pub(super) async fn reconcile_moves(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        mappings: &HashMap<PathBuf, SyncEntry>,
        remote_locations: &HashMap<String, usize>,
        single_source: bool,
    ) -> Result<bool, Failure> {
        let mut missing = HashMap::new();
        for (canonical, prior) in &self.confirmed {
            let FileState::Present(held) = &prior.file else {
                continue;
            };
            let Some(row) = mappings.get(canonical) else {
                continue;
            };
            let old = Path::new(&row.relative_path);
            if !self.selects_sync_mapping(old, &row.album_name)
                || !remote_locations.contains_key(&prior.asset)
                || entry_present(root, old)?
            {
                continue;
            }
            if missing.insert(held.identity().to_bytes(), row).is_some() {
                return Err(problem("multiple missing paths identify the same file"));
            }
        }
        if missing.is_empty() {
            return Ok(false);
        }
        let mut found = Vec::new();
        let mut remaining = SCAN_LIMIT;
        self.find_renamed_files(root, Path::new(""), 0, &mut remaining, &missing, &mut found)?;
        if let Some((dest, row)) = found.into_iter().next() {
            let old = Path::new(&row.relative_path);
            let canonical = key(old);
            let prior = &self.confirmed[&canonical];
            let name = dest
                .file_name()
                .ok_or_else(|| problem("missing rename destination"))?;
            let parent = self.parent(&dest)?;
            let file = parent.open_file(name)?;
            let old_parent = self.parent(old)?;
            let old_parent_matches = match &prior.parent {
                Some(pin) => old_parent.matches_observation(pin)?,
                None => old_parent.same_directory(root)?,
            };
            let unchanged = || -> io::Result<bool> {
                Ok(old_parent_matches
                    && matches!(&prior.file, FileState::Present(pin) if pin.identity() == file.identity())
                    && self.check_root(root)?
                    && self.parent(old)?.same_directory(&old_parent)?
                    && !entry_present(root, old)?
                    && self.parent(&dest)?.same_directory(&parent)?
                    && file.is_current_single_link()?
                    && Fingerprint::read(&file)? == prior.fingerprint
                    && prior.fingerprint.modified == row.last_write_time_utc
                    && prior.fingerprint.size == row.file_size)
            };
            if !unchanged()? {
                return Err(problem(
                    "renamed file or folder changed; existing mapping retained",
                ));
            }
            let asset = &prior.asset;
            if self.selects_sync_file(&dest) {
                let target_album = self.album_for(&dest);
                let target = dest
                    .to_str()
                    .ok_or_else(|| problem("invalid renamed filename"))?;
                let dest_key = self
                    .mapping
                    .clone()
                    .file(target)
                    .map_err(io::Error::other)?;
                let existing = committed(storage.try_get_mapping(dest_key, READ_ONE))?;
                if existing.is_some_and(|mapped| mapped.rowid != row.rowid) {
                    return Err(problem("renamed file has a different destination mapping"));
                }
                if target_album != row.album_name && !target_album.is_empty() {
                    // A local move adds membership. Immich's original filename
                    // and all earlier album memberships are preserved.
                    let album = http.ensure_album(&target_album).await?;
                    if !unchanged()? {
                        return Err(problem("file changed before album assignment"));
                    }
                    http.add_asset_to_album(&album, asset).await?;
                }
                if !unchanged()? {
                    return Err(problem("file changed before recording its new path"));
                }
                let mut raw = super::repairs::raw(row)?;
                raw.relative_path = Some(target.into());
                raw.album_name = Some(target_album);
                raw.last_synchronized_at_utc = utc(SystemTime::now())?;
                let entry = ValidatedEntry::from_raw(raw, &self.path).map_err(io::Error::other)?;
                let original =
                    ValidatedEntry::from_stored(row, &self.path).map_err(io::Error::other)?;
                committed(storage.try_move_mapping(original, entry))?;
            } else {
                let count = mappings
                    .values()
                    .filter(|r| {
                        r.status == EntryStatus::Synchronized && r.asset_id.as_ref() == Some(asset)
                    })
                    .count();
                if !single_source || count != 1 || remote_locations.get(asset) != Some(&1) {
                    return Err(problem(
                        "filtered rename has ambiguous ownership; remote original retained",
                    ));
                }
                if !prior.matches_trash_original(http).await? {
                    return Err(self.reject_restored_file(&canonical));
                }
                let original =
                    ValidatedEntry::from_stored(row, &self.path).map_err(io::Error::other)?;
                tombstone(storage, row, &self.path)?;
                let outcome = async {
                    if !unchanged()? {
                        return Err(problem("file changed before sending the trash request"));
                    }
                    http.trash_asset(asset).await.map_err(Failure::from)
                }
                .await;
                if let Err(error) = outcome {
                    committed(storage.try_upsert_mapping(original))?;
                    return Err(error);
                }
            }
            self.confirmed.remove(&canonical);
            self.missing_since.remove(&canonical);
            return Ok(true); // Refresh the remote inventory after each committed move.
        }
        Ok(false)
    }

    fn find_renamed_files<'a>(
        &self,
        directory: &Directory,
        parent: &Path,
        depth: usize,
        remaining: &mut usize,
        wanted: &HashMap<[u8; 24], &'a SyncEntry>,
        found: &mut Vec<(PathBuf, &'a SyncEntry)>,
    ) -> io::Result<()> {
        if depth > 128 {
            return Err(io::Error::other("watch tree exceeds 128 levels"));
        }
        let children = directory.entries(*remaining)?;
        *remaining -= children.len();
        for entry in children {
            let path = parent.join(&entry.name);
            match entry.kind {
                EntryKind::File => {
                    let id = directory.single_link_identity(&entry.name)?;
                    if let Some(row) = wanted.get(&id.to_bytes()) {
                        found.push((path, *row));
                    }
                }
                EntryKind::Directory if self.recursive && self.filter.directory(&path) => {
                    let child = directory.open_directory(&entry.name)?;
                    self.find_renamed_files(&child, &path, depth + 1, remaining, wanted, found)?;
                }
                _ => (),
            }
        }
        Ok(())
    }
}
