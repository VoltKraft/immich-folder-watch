//! Follow local sync renames using observations of the original files.
use super::reconcile::{problem, tombstone};
use super::*;
use ifw_persistence::SyncEntry;
use safe_fs::{FileIdentity, FileObservation};
use std::fs::File;

/// Bound the paths retained for matching, independently of unrelated entries.
pub(super) fn charge_candidate(budget: &mut MappingReadBudget, path: &Path) -> io::Result<()> {
    let full = || io::Error::other("rename candidates exceed the scan budget");
    budget.max_rows = budget.max_rows.checked_sub(1).ok_or_else(full)?;
    budget.max_bytes = budget
        .max_bytes
        .checked_sub(64 + path.as_os_str().len())
        .ok_or_else(full)?;
    Ok(())
}

pub(super) enum LocalFile<'a> {
    Restored(VerifiedFile),
    Transferred(&'a VerifiedFile),
    Published(File),
}

impl LocalFile<'_> {
    fn identity(&self) -> io::Result<FileIdentity> {
        match self {
            Self::Restored(file) => Ok(file.identity()),
            Self::Transferred(file) => Ok(file.identity()),
            Self::Published(pin) => FileIdentity::from_file(pin),
        }
    }

    pub(super) fn on_current<T>(
        &self,
        parent: &Directory,
        name: &OsStr,
        inspect: impl FnOnce(&VerifiedFile) -> io::Result<T>,
    ) -> io::Result<Option<T>> {
        let reopened;
        let selected = match self {
            Self::Restored(file) => file,
            Self::Transferred(file) => file,
            Self::Published(pin) => {
                // The transferred file remains pinned from staging through publication.
                reopened = parent.open_file(name)?;
                if reopened.identity() != FileIdentity::from_file(pin)? {
                    return Ok(None);
                }
                &reopened
            }
        };
        if !selected.is_current_single_link()? {
            return Ok(None);
        }
        inspect(selected).map(Some)
    }
}

pub(super) struct ConfirmedLocal {
    file: FileState,
    pub(super) parent: Option<File>,
    pub(super) fingerprint: Fingerprint,
    pub(super) asset: String,
    pub(super) observed_album: Option<UtcTicks>,
}

enum FileState {
    Present {
        observation: FileObservation,
        restored: bool,
    },
    Removed {
        identity: FileIdentity,
        digest: Option<String>,
    },
    Replaced,
}

impl ConfirmedLocal {
    pub(super) fn saw_live_name(&mut self) {
        if self.was_unlinked() {
            self.file = FileState::Replaced;
        }
    }

    pub(super) fn check_occupant(&mut self, identity: FileIdentity) {
        if !self.identifies(identity) {
            self.file = FileState::Replaced;
        }
    }

    pub(super) fn identifies(&self, identity: FileIdentity) -> bool {
        matches!(&self.file, FileState::Present { observation, .. } if observation.identity() == identity)
    }

    pub(super) fn was_unlinked(&self) -> bool {
        self.removed_identity().is_some()
    }

    pub(super) fn removed_identity(&self) -> Option<FileIdentity> {
        match self.file {
            FileState::Removed { identity, .. } => Some(identity),
            _ => None,
        }
    }

    /// A persisted mapping proves the old size and time only. Before using a
    /// newly observed file to trash that asset, compare the saved local hash
    /// to the bytes of the exact original that Immich would move to trash.
    pub(super) async fn matches_trash_original(
        &self,
        http: &AccessHttp<'_>,
    ) -> Result<bool, Failure> {
        let expected = match &self.file {
            FileState::Present {
                observation,
                restored: true,
            } => super::repairs::digest(&mut observation.reader())?,
            FileState::Removed {
                digest: Some(digest),
                ..
            } => digest.clone(),
            FileState::Replaced => return Ok(false),
            _ => return Ok(true),
        };
        let mut digest = super::repairs::MediaDigest::default();
        http.download_asset(&self.asset, &mut digest).await?;
        Ok(digest.finish() == expected)
    }
}

impl Source {
    fn observe_parent(&self, path: &Path, parent: &Directory) -> io::Result<Option<File>> {
        let Some(dir) = path.parent().filter(|p| !p.as_os_str().is_empty()) else {
            return Ok(None);
        };
        let name = dir
            .file_name()
            .ok_or_else(|| io::Error::other("invalid media parent"))?;
        let pin = self.parent(dir)?.observe_child_directory(name)?;
        if !parent.matches_observation(&pin)? {
            return Err(io::Error::other("media parent changed during observation"));
        }
        Ok(Some(pin))
    }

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
        synchronized: UtcTicks,
        selected: LocalFile<'_>,
    ) {
        let Ok(identity) = selected.identity() else {
            return;
        };
        let canonical = self.path_key(path);
        if !self.confirmed.contains_key(&canonical)
            && (self.confirmed.len() >= 256 || self.rename_index.contains(&canonical))
        {
            #[cfg(windows)]
            let shared;
            #[cfg(windows)]
            let new_publication = matches!(&selected, LocalFile::Published(_));
            #[cfg(windows)]
            let selected = match selected {
                LocalFile::Published(exclusive) => {
                    if !self.rename_index.reserve_publication(
                        &canonical,
                        asset,
                        fingerprint,
                        synchronized,
                        identity,
                    ) {
                        return;
                    }
                    let Some(name) = path.file_name() else { return };
                    // The staging handle denies data opens on NTFS. Keep the
                    // same object pinned across the switch to a shared reader.
                    let Ok(pin) = parent.observe_child_file(name) else {
                        return;
                    };
                    if pin.identity() != identity {
                        return;
                    }
                    drop(exclusive);
                    let Ok(reader) = parent.open_single_link_file(name) else {
                        return;
                    };
                    if reader.identity() != pin.identity()
                        || Fingerprint::read(&reader).ok() != Some(fingerprint)
                    {
                        return;
                    }
                    shared = reader;
                    LocalFile::Transferred(&shared)
                }
                other => other,
            };
            self.rename_index.observe(
                canonical,
                parent,
                path,
                asset,
                fingerprint,
                synchronized,
                identity,
                &selected,
                #[cfg(windows)]
                new_publication,
                #[cfg(windows)]
                self.rename_events.as_ref(),
            );
            return;
        }
        if let Some(prior) = self.confirmed.get_mut(&canonical)
            && prior.asset == asset
            && prior.fingerprint == fingerprint
        {
            // Another object with the same length and timestamp does not
            // inherit the authority of the original file observation.
            if !matches!(&prior.file, FileState::Present{observation, ..} if observation.identity() == identity)
            {
                prior.file = FileState::Replaced;
            }
            return;
        }
        let Some(name) = path.file_name() else { return };
        let Ok(file) = parent.observe_child_file(name) else {
            return;
        };
        if file.identity() != identity {
            return;
        }
        let Ok(parent_pin) = self.observe_parent(path, parent) else {
            return;
        };
        let restored = matches!(selected, LocalFile::Restored(_));
        let observation = match selected {
            LocalFile::Restored(held) => {
                if !held.is_current_single_link().unwrap_or(false)
                    || Fingerprint::read(&held).ok() != Some(fingerprint)
                {
                    return;
                }
                held.into_readable_observation()
            }
            _ => file,
        };
        self.confirmed.insert(
            canonical,
            ConfirmedLocal {
                file: FileState::Present {
                    observation,
                    restored,
                },
                parent: parent_pin,
                fingerprint,
                asset: asset.into(),
                observed_album: None,
            },
        );
    }

    pub(super) fn release_unlinked_files(&mut self) {
        for witness in self.confirmed.values_mut() {
            if let FileState::Present {
                observation,
                restored,
            } = &witness.file
            {
                match observation.is_unlinked() {
                    Ok(false) => continue,
                    Err(_) => {
                        // Release the pin so an ambiguous delete-on-close can finish.
                        witness.file = FileState::Replaced;
                        continue;
                    }
                    Ok(true) => {}
                }
                // NTFS finishes a pending deletion after the last handle closes.
                // Read a restored original here while its file handle still exists.
                witness.file = if *restored {
                    match super::repairs::digest(&mut observation.reader()) {
                        Ok(digest) => FileState::Removed {
                            identity: observation.identity(),
                            digest: Some(digest),
                        },
                        Err(_) => FileState::Replaced,
                    }
                } else {
                    FileState::Removed {
                        identity: observation.identity(),
                        digest: None,
                    }
                };
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) async fn reconcile_moves(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        mappings: &HashMap<PathBuf, SyncEntry>,
        remote_locations: &HashMap<String, usize>,
        excluded_ids: &HashMap<String, usize>,
        others: super::reconcile::OtherSources<'_>,
    ) -> Result<bool, Failure> {
        let mut missing = HashMap::new();
        for (canonical, prior) in &self.confirmed {
            let FileState::Present {
                observation: held, ..
            } = &prior.file
            else {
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
        let mut remaining = super::reconcile::READ_SOURCE;
        self.find_renamed_files(root, Path::new(""), 0, &mut remaining, &missing, &mut found)?;
        if let Some((dest, row)) = found.into_iter().next() {
            let old = Path::new(&row.relative_path);
            let canonical = self.path_key(old);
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
                    && matches!(&prior.file, FileState::Present{observation, ..} if observation.identity() == file.identity())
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
                let parent_pin = self.observe_parent(&dest, &parent)?;
                let target_album = self.album_for(&dest)?;
                let target = dest
                    .to_str()
                    .ok_or_else(|| problem("invalid renamed filename"))?;
                let dest_key = self
                    .mapping()?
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
                let entry = self
                    .mapping()?
                    .validate_entry(raw)
                    .map_err(io::Error::other)?;
                let original = self
                    .mapping()?
                    .validate_stored(row)
                    .map_err(io::Error::other)?;
                committed(storage.try_move_mapping(original, entry))?;
                let mut moved = self
                    .confirmed
                    .remove(&canonical)
                    .expect("held move observation");
                moved.parent = parent_pin;
                self.confirmed.insert(self.path_key(&dest), moved);
            } else {
                let count = mappings
                    .values()
                    .filter(|r| {
                        r.status == EntryStatus::Synchronized && r.asset_id.as_ref() == Some(asset)
                    })
                    .count();
                if count != 1
                    || excluded_ids.contains_key(asset)
                    || remote_locations.get(asset) != Some(&1)
                {
                    return Err(problem(
                        "filtered rename has ambiguous ownership; remote original retained",
                    ));
                }
                if !prior.matches_trash_original(http).await? {
                    return Err(self.reject_restored_file(&canonical));
                }
                others
                    .check_exclusive_asset(http, storage, self, root, row)
                    .await?;
                let original = self
                    .mapping()?
                    .validate_stored(row)
                    .map_err(io::Error::other)?;
                let marked = tombstone(storage, row, self.mapping()?)?;
                let outcome = async {
                    if !unchanged()? {
                        return Err(problem("file changed before sending the trash request"));
                    }
                    http.trash_asset(asset).await.map_err(Failure::from)
                }
                .await;
                if let Err(error) = outcome {
                    committed(storage.try_replace_mapping(marked, original))?;
                    return Err(error);
                }
                self.confirmed.remove(&canonical);
            }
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
        remaining: &mut MappingReadBudget,
        wanted: &HashMap<[u8; 24], &'a SyncEntry>,
        found: &mut Vec<(PathBuf, &'a SyncEntry)>,
    ) -> io::Result<()> {
        if depth > 128 {
            return Err(io::Error::other("watch tree exceeds 128 levels"));
        }
        directory.visit_entries(
            || check_inventory_stop(&self.stop_requested),
            |entry| {
                let path = parent.join(&entry.name);
                match entry.kind {
                    EntryKind::File => {
                        // Moving a tracked file out of the filter is meaningful.
                        // Check even excluded names, but retain only identity matches.
                        let id = directory.single_link_identity(&entry.name)?;
                        if let Some(row) = wanted.get(&id.to_bytes()) {
                            charge_candidate(remaining, &path)?;
                            found.push((path, *row));
                        }
                    }
                    EntryKind::Directory
                        if self.recursive && self.filter.may_contain_files(&path) =>
                    {
                        let child = directory.media_child(&entry.name)?;
                        self.find_renamed_files(
                            &child,
                            &path,
                            depth + 1,
                            remaining,
                            wanted,
                            found,
                        )?;
                    }
                    _ => (),
                }
                Ok(())
            },
        )
    }
}
