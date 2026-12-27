//! A folder name alone never grants permission to rename or remove an Immich album.
use super::reconcile::{checked_dir_name, problem};
use super::*;
use ifw_persistence::{SyncEntry, worker::MappingFile};
use std::fs::File;

#[derive(Clone)]
pub(super) struct ObservedFolder {
    pin: Arc<File>,
    id: [u8; 24],
}

impl ObservedFolder {
    pub(super) fn from_pin(dir: &Directory, pin: File) -> io::Result<Self> {
        if !dir.matches_observation(&pin)? {
            return Err(io::Error::other(
                "album directory changed during observation",
            ));
        }
        Ok(Self {
            pin: Arc::new(pin),
            id: dir.directory_identity()?.to_bytes(),
        })
    }
}

fn name(folder: &Path) -> Result<&str, Failure> {
    folder
        .to_str()
        .ok_or_else(|| problem("album directory has no Unicode name"))
}

pub(super) type Folders = HashMap<PathBuf, ObservedFolder>;

pub(super) fn observe(
    root: &Directory,
    filter: &Filter,
    previous: Option<&Folders>,
    stop: &AtomicBool,
) -> io::Result<Option<Folders>> {
    match observe_all(root, filter, previous, stop) {
        Ok(directories) => Ok(Some(directories)),
        Err(error) if handle_limit(&error) => Ok(None),
        Err(error) => Err(error),
    }
}

/// Enumerate completely before publishing an album-directory observation.
/// Files and excluded directories have no representation in that observation.
fn visit_album_directories(
    root: &Directory,
    filter: &Filter,
    stop: &AtomicBool,
    mut visit: impl FnMut(PathBuf, Directory) -> io::Result<()>,
) -> io::Result<()> {
    let mut remaining = SCAN_LIMIT;
    root.visit_entries(
        || check_inventory_stop(stop),
        |entry| {
            if entry.kind == EntryKind::Directory
                && filter.permits_album_directory(Path::new(&entry.name))
            {
                remaining = remaining.checked_sub(1).ok_or_else(|| {
                    io::Error::other("album directories exceed the mirror inventory limit")
                })?;
                let folder = root.media_child(&entry.name)?;
                visit(PathBuf::from(entry.name), folder)?;
            }
            Ok(())
        },
    )
}

fn handle_limit(error: &io::Error) -> bool {
    #[cfg(target_os = "linux")]
    let limited = matches!(error.raw_os_error(), Some(23 | 24)); // ENFILE, EMFILE
    #[cfg(windows)]
    let limited = matches!(error.raw_os_error(), Some(4 | 8 | 14 | 1450 | 1816));
    limited
}

fn observe_all(
    root: &Directory,
    filter: &Filter,
    previous: Option<&Folders>,
    stop: &AtomicBool,
) -> io::Result<Folders> {
    let prior_ids: HashMap<_, _> = previous
        .into_iter()
        .flat_map(|folders| folders.values())
        .map(|folder| (folder.id, folder))
        .collect();
    let mut directories = HashMap::new();
    let mut additional_pin = None;
    visit_album_directories(root, filter, stop, |path, folder| {
        if let Some(&prior) = prior_ids.get(&folder.directory_identity()?.to_bytes())
            && folder.matches_observation(&prior.pin)?
        {
            directories.insert(path, prior.clone());
            return Ok(());
        }
        let pin = root.observe_child_directory(path.as_os_str())?;
        let observation = ObservedFolder::from_pin(&folder, pin)?;
        additional_pin = Some(Arc::clone(&observation.pin));
        directories.insert(path, observation);
        Ok(())
    })?;
    if let Some(pin) = additional_pin {
        // Keep working room for the HTTP client, SQLite and transient filesystem
        // handles before committing a larger set of long-lived witnesses. On
        // exhaustion this entire provisional snapshot is dropped.
        let _headroom: Vec<_> = (0..32)
            .map(|_| pin.try_clone())
            .collect::<io::Result<_>>()?;
    }
    Ok(directories)
}

fn matches_current(root: &Directory, name: &Path, pin: &File) -> io::Result<bool> {
    if !root.entry_present(name.as_os_str())? {
        return Ok(false);
    }
    root.media_child(name.as_os_str())?.matches_observation(pin)
}

impl Source {
    pub(super) fn still_observes_folder(&self, root: &Directory, path: &Path) -> io::Result<bool> {
        let Some(old) = self.folders.as_ref().and_then(|folders| folders.get(path)) else {
            return Ok(false);
        };
        match matches_current(root, path, &old.pin) {
            Err(error) if handle_limit(&error) => Ok(false),
            result => result,
        }
    }

    /// Release displaced witnesses only after their local ownership has been
    /// revoked. A witness still present elsewhere in this root can qualify a
    /// later rename. No remote change follows from this read-only inventory.
    pub(super) fn release_displaced_folders(
        &mut self,
        root: &Directory,
        storage: &StorageHandle,
    ) -> Result<(), Failure> {
        let mapping = self.mapping()?.clone();
        let Some(old) = &mut self.folders else {
            return Ok(());
        };
        let mut present = HashSet::new();
        let inspection =
            visit_album_directories(root, &self.filter, &self.stop_requested, |_, folder| {
                present.insert(folder.directory_identity()?.to_bytes());
                Ok(())
            });
        let complete = match inspection {
            Ok(()) => true,
            Err(error) if handle_limit(&error) => false,
            Err(error) => return Err(error.into()),
        };
        let mut displaced = HashSet::new();
        for (path, old) in old.iter() {
            if !present.contains(&old.id)
                && (complete || Directory::observation_is_unlinked(&old.pin)?)
            {
                displaced.insert(path.clone());
            }
        }
        if displaced.is_empty() {
            return Ok(());
        }
        for path in &displaced {
            if let Some(directory) = path.to_str()
                && let Some(id) = committed(storage.try_get_owned_album(
                    &self.albums,
                    mapping.clone(),
                    directory.into(),
                ))?
            {
                let revoked = committed(storage.try_remove_owned_album(
                    &self.albums,
                    mapping.clone(),
                    directory.into(),
                    id,
                ))?;
                if !revoked {
                    return Err(problem(
                        "album ownership changed while retiring a displaced directory; its witness was retained",
                    ));
                }
            }
        }
        old.retain(|path, _| !displaced.contains(path));
        self.server_folders
            .retain(|_, path| !displaced.contains(path));
        self.rebaseline_album_folders = true;
        Ok(())
    }

    pub(super) async fn manage_folders(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        remote: &[(String, String)],
        report: &mut ScanReport,
        mut current: Folders,
    ) -> Result<Option<HashMap<PathBuf, ObservedFolder>>, Failure> {
        let Some(mut before) = self.folders.take() else {
            self.folders = Some(current);
            return Ok(None);
        };
        let result = self
            .folder_changes(
                http,
                storage,
                root,
                remote,
                &mut before,
                &mut current,
                report,
            )
            .await;
        match result {
            Ok(changed) => {
                self.folders = Some(current);
                // A changed listing must be verified before its new
                // observations can replace the last qualified bindings.
                Ok(changed.then_some(before))
            }
            Err(error) => {
                self.folders = Some(before);
                Err(error)
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    async fn folder_changes(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        remote: &[(String, String)],
        old: &mut HashMap<PathBuf, ObservedFolder>,
        current: &mut HashMap<PathBuf, ObservedFolder>,
        report: &mut ScanReport,
    ) -> Result<bool, Failure> {
        let mut changed = false;
        let mut carried = HashSet::new();
        let ids: HashMap<_, _> = current
            .iter()
            .map(|(name, folder)| (folder.id, name))
            .collect();
        let mut renamed_ids = HashSet::new();
        let previous_names: Vec<_> = old.keys().cloned().collect();
        for prior in &previous_names {
            let Some(held) = old.get(prior) else {
                continue;
            };
            if current.get(prior).is_some_and(|now| now.id == held.id) {
                continue;
            }
            let prior_text = name(prior)?;
            let dest = ids.get(&held.id).copied();
            if let Some(dest) = dest {
                carried.insert(dest.clone());
            }
            let owned = committed(storage.try_get_owned_album(
                &self.albums,
                self.mapping()?.clone(),
                prior_text.into(),
            ))?;
            // Finish validating the selected history (including collisions
            // with excluded paths) before revoking a lease or renaming an album.
            let rename = if let Some(dest) = dest {
                let rows = self.selected_album_rows(storage, prior)?;
                let plan = self.prepare_album_move(storage, prior, dest, name(dest)?, rows)?;
                Some((dest, plan))
            } else {
                None
            };
            let Some(album) = owned else {
                if let Some((_, plan)) = rename {
                    plan.apply(storage, None)?;
                }
                continue;
            };
            let revoked = committed(storage.try_remove_owned_album(
                &self.albums,
                self.mapping()?.clone(),
                prior_text.into(),
                album.clone(),
            ))?;
            if !revoked || root.entry_present(prior.as_os_str())? {
                report.error(
                    &self.path.join(prior),
                    "old folder name is occupied or its album lease changed; remote album retained",
                );
                continue;
            }
            let exact = remote
                .iter()
                .any(|(id, name)| id == &album && name == prior_text)
                && remote.iter().filter(|(_, n)| n == prior_text).count() == 1;
            if !exact {
                report.error(
                    &self.path.join(prior),
                    "remote album ID or name changed; ownership revoked",
                );
                continue;
            }
            if let Some((dest, plan)) = rename {
                let target = name(dest)?;
                if !matches_current(root, dest, &held.pin)?
                    || old.contains_key(dest)
                    || remote.iter().any(|(_, n)| n == target)
                    || committed(storage.try_get_owned_album(
                        &self.albums,
                        self.mapping()?.clone(),
                        target.into(),
                    ))?
                    .is_some()
                {
                    report.error(
                        &self.path.join(dest),
                        "album rename has a conflicting destination; ownership revoked",
                    );
                    continue;
                }
                http.rename_album(&album, target).await?;
                changed = true;
                renamed_ids.insert(album.clone());
                plan.apply(storage, None)?;
                if matches_current(root, dest, &held.pin)?
                    && !root.entry_present(prior.as_os_str())?
                {
                    committed(storage.try_save_owned_album(
                        &self.albums,
                        self.mapping()?.clone(),
                        target.into(),
                        album.clone(),
                    ))?;
                    let observation = old.remove(prior).expect("held source directory");
                    old.insert(dest.clone(), observation);
                    self.server_folders.insert(album, dest.clone());
                    self.album_names.remove(&self.path_key(prior));
                    self.album_names
                        .insert(self.path_key(dest), Some(target.into()));
                }
            } else {
                if !Directory::observation_is_unlinked(&held.pin)?
                    || !self.check_album_root(root)?
                    || root.entry_present(prior.as_os_str())?
                {
                    continue;
                }
                // Delete the collection only; never trash its assets as a group.
                http.delete_album(&album).await?;
                old.remove(prior);
                self.server_folders.remove(&album);
                self.album_names.remove(&self.path_key(prior));
                changed = true;
            }
        }
        let remote_directories: HashSet<_> = remote
            .iter()
            .filter_map(|(_, name)| checked_dir_name(name).ok())
            .map(|path| self.path_key(&path))
            .collect();
        for (path, selected) in current.iter() {
            // After a gap, establish a fresh baseline for new names without
            // manufacturing a former handle or creating an owned remote album.
            if self.rebaseline_album_folders
                || old.contains_key(path)
                || carried.contains(path)
                || remote_directories.contains(&self.path_key(path))
            {
                continue;
            }
            if !self.check_album_root(root)? || !matches_current(root, path, &selected.pin)? {
                continue;
            }
            let target = name(path)?;
            if let Some(id) = http.create_owned_album(target).await? {
                changed = true;
                if matches_current(root, path, &selected.pin)? {
                    committed(storage.try_save_owned_album(
                        &self.albums,
                        self.mapping()?.clone(),
                        target.into(),
                        id.clone(),
                    ))?;
                    // This very directory received the lease. A partial
                    // post-create listing must retain its identity as well.
                    old.insert(path.clone(), selected.clone());
                    self.server_folders.insert(id, path.clone());
                    self.album_names
                        .insert(self.path_key(path), Some(target.into()));
                }
            }
        }
        for (id, new_name) in remote {
            let Some(prior) = self.server_folders.get(id) else {
                continue;
            };
            let dest = checked_dir_name(new_name)?;
            if prior == &dest
                || renamed_ids.contains(id)
                || !self.filter.permits_album_directory(prior)
                || !self.filter.permits_album_directory(&dest)
            {
                continue;
            }
            if remote.iter().any(|(other, n)| {
                other != id
                    && checked_dir_name(n).is_ok_and(|p| self.path_key(&p) == self.path_key(&dest))
            }) {
                return Err(problem("remote album rename has an ambiguous destination"));
            }
            let destination_key = self.path_key(&dest);
            if self
                .server_folders
                .iter()
                .any(|(other, former)| other != id && self.path_key(former) == destination_key)
            {
                return Err(problem(
                    "remote album rename selects another album's previous directory; choose separate album names",
                ));
            }
            let Some(held) = old.get(prior) else {
                continue;
            };
            if !current.get(prior).is_some_and(|seen| seen.id == held.id)
                || !matches_current(root, prior, &held.pin)?
                || root.entry_present(dest.as_os_str())?
            {
                return Err(problem(
                    "remote album rename cannot move the original local directory into a vacant name",
                ));
            }
            // Remote naming can only move a tree containing the synchronized
            // media of that same album. Preserve unrelated or edited files.
            let rows = self.selected_album_rows(storage, prior)?;
            if !self.only_album_files(&rows, root, prior)? {
                return Err(problem(
                    "remote rename would move unrelated or edited files",
                ));
            }
            let plan = self.prepare_album_move(storage, prior, &dest, new_name, rows)?;
            let original = prior.clone();
            let prefix = self.path_key(prior);
            self.apply_remote_album_move(
                storage,
                id,
                plan,
                DirectoryMove {
                    root: root.clone(),
                    prior: prior.clone(),
                    dest: dest.clone(),
                    pin: held.pin.clone(),
                    published: Arc::new(AtomicBool::new(false)),
                },
            )?;
            changed = true;
            // This individual rename and its mappings have committed. If
            // another destination is occupied, retry it with this same pin
            // already at the qualified name.
            let observation = old.remove(&original).expect("held source directory");
            old.insert(dest.clone(), observation);
            let observed = current
                .remove(&original)
                .expect("verified current directory");
            current.insert(dest.clone(), observed);
            self.album_names.remove(&prefix);
            self.album_names
                .insert(destination_key, Some(new_name.clone()));
            self.server_folders.insert(id.clone(), dest);
        }
        Ok(changed)
    }

    fn apply_remote_album_move(
        &mut self,
        storage: &StorageHandle,
        id: &str,
        plan: AlbumMove,
        directory: DirectoryMove,
    ) -> Result<(), Failure> {
        let source = self.mapping()?.clone();
        let prior = name(&directory.prior)?;
        let dest = name(&directory.dest)?;
        let binding =
            committed(storage.try_get_owned_album(&self.albums, source.clone(), prior.into()))?;
        if let Some(owner) = binding.as_deref()
            && (owner != id
                || !committed(storage.try_remove_owned_album(
                    &self.albums,
                    source.clone(),
                    prior.into(),
                    id.into(),
                ))?)
        {
            return Err(problem("remote rename conflicts with another album lease"));
        }

        // Only the pinned directory authorizes publication. Open children
        // can prevent the NTFS rename even if they allow delete sharing.
        let prefix = self.path_key(&directory.prior);
        self.confirmed.retain(|path, _| !path.starts_with(&prefix));
        self.missing_since
            .retain(|path, _| !path.starts_with(&prefix));
        #[cfg(windows)]
        self.rename_index.release_album_files(&prefix);

        let result = plan.apply(storage, Some(directory.clone()));
        if binding.is_some() && self.check_album_root(&directory.root)? {
            // A storage error can arrive after the directory has moved.
            // Never restore authority after publication, on a replacement
            // directory, or when both names exist.
            let (selected, vacant) = match &result {
                Ok(()) => (dest, prior),
                Err(_) if !directory.published.load(Ordering::Acquire) => (prior, dest),
                Err(_) => return result.map_err(Into::into),
            };
            if matches_current(&directory.root, Path::new(selected), &directory.pin)?
                && !directory.root.entry_present(OsStr::new(vacant))?
            {
                committed(storage.try_save_owned_album(
                    &self.albums,
                    source,
                    selected.into(),
                    id.into(),
                ))?;
            }
        }
        result.map_err(Into::into)
    }

    fn check_album_root(&self, root: &Directory) -> io::Result<bool> {
        root.same_directory(&media_root(&self.path)?)
    }

    fn only_album_files(
        &self,
        rows: &HashMap<PathBuf, SyncEntry>,
        root: &Directory,
        prior: &Path,
    ) -> io::Result<bool> {
        let child = root.media_child(prior.as_os_str())?;
        for entry in child.entries(SCAN_LIMIT)? {
            if entry.kind != EntryKind::File {
                return Ok(false);
            }
            let relative = prior.join(&entry.name);
            let Some(row) = rows.get(&self.path_key(&relative)) else {
                return Ok(false);
            };
            if !self.selects_sync_mapping(&relative, &row.album_name) {
                return Ok(false);
            }
            let fp = Fingerprint::read(&child.open_file(&entry.name)?)?;
            if row.status != EntryStatus::Synchronized
                || row.file_size != fp.size
                || row.last_write_time_utc != fp.modified
            {
                return Ok(false);
            }
        }
        Ok(true)
    }

    // A folder may be physically vacant but still have imported mappings.
    // Validate every target before changing either the remote title or the
    // local directory, even if the conflict is on the very last photo.
    fn prepare_album_move(
        &self,
        storage: &StorageHandle,
        old: &Path,
        new: &Path,
        new_album: &str,
        rows: HashMap<PathBuf, SyncEntry>,
    ) -> io::Result<AlbumMove> {
        let mut plan = AlbumMove::default();
        let prior_key = self.path_key(old);
        let mut rows: Vec<_> = rows.into_values().collect();
        rows.sort_unstable_by_key(|row| row.rowid);
        for row in rows {
            check_inventory_stop(&self.stop_requested)?;
            let relative = Path::new(&row.relative_path);
            // Use the same component comparison as selected_album_rows.
            // Imported Windows paths can retain an earlier case spelling.
            let mut parts = relative.components();
            let Some(Component::Normal(first)) = parts.next() else {
                return Err(io::Error::other("invalid stored album path"));
            };
            if self.path_key(Path::new(first)) != prior_key {
                return Err(io::Error::other("stored album path changed before rename"));
            }
            let tail = parts.as_path();
            if tail.as_os_str().is_empty() {
                continue;
            }
            let target = new.join(tail);
            if !self.selects_sync_mapping(relative, &row.album_name)
                || !self.selects_sync_file(&target)
            {
                continue;
            }
            let label = target
                .to_str()
                .ok_or_else(|| io::Error::other("invalid renamed mapping path"))?;
            let key = self
                .mapping()?
                .clone()
                .file(label)
                .map_err(io::Error::other)?;
            let mut replacement = super::repairs::raw(&row)?;
            replacement.relative_path = Some(label.into());
            replacement.album_name = Some(new_album.into());
            let entry = self
                .mapping()?
                .validate_entry(replacement)
                .map_err(io::Error::other)?;
            let original = self
                .mapping()?
                .clone()
                .file(&row.relative_path)
                .map_err(io::Error::other)?;
            let source =
                committed(storage.try_get_shared_upload_mapping(original.clone(), READ_ONE))?;
            if !source.is_some_and(|found| found == row) {
                return Err(io::Error::other("album mapping changed before rename"));
            }
            let existing = committed(storage.try_get_shared_upload_mapping(key, READ_ONE))?;
            if row.status == EntryStatus::Synchronized
                && row.asset_id.is_some()
                && existing
                    .as_ref()
                    .is_none_or(|target| target.rowid == row.rowid)
            {
                // Preserve the exact row ID, including case-only renames. A
                // failure must not publish a second copy of this mapping.
                let original = self
                    .mapping()?
                    .validate_stored(&row)
                    .map_err(io::Error::other)?;
                plan.moves.push((original, entry));
                continue;
            }
            if let Some(existing) = existing {
                if existing.rowid == row.rowid {
                    return Err(io::Error::other(
                        "renamed mapping still selects the original row",
                    ));
                }
                let present = self
                    .mapping()?
                    .validate_stored(&existing)
                    .map_err(io::Error::other)?;
                if !entry.equivalent(&present, ifw_persistence::repair_model::PathMode::Sensitive) {
                    return Err(io::Error::other(
                        "renamed mapping destination is already occupied",
                    ));
                }
                // An older copy-before-removal rename left an equivalent row.
                plan.legacy.push((original, None));
            } else {
                // Relocation accepts only synchronized photos with an asset ID.
                plan.legacy.push((original, Some(entry)));
            }
        }
        Ok(plan)
    }
}

#[derive(Clone)]
struct DirectoryMove {
    root: Directory,
    prior: PathBuf,
    dest: PathBuf,
    pin: Arc<File>,
    published: Arc<AtomicBool>,
}

impl DirectoryMove {
    fn publish(self) -> io::Result<()> {
        self.root
            .rename_child_directory_noreplace(
                self.prior.as_os_str(),
                self.dest.as_os_str(),
                &self.pin,
            )
            .map_err(|error| {
                io::Error::new(
                    error.kind(),
                    format!("renaming local album directory: {error}"),
                )
            })?;
        self.published.store(true, Ordering::Release);
        Ok(())
    }
}

#[derive(Default)]
struct AlbumMove {
    moves: Vec<(ValidatedEntry, ValidatedEntry)>,
    legacy: Vec<(MappingFile, Option<ValidatedEntry>)>,
}

impl AlbumMove {
    fn apply(self, storage: &StorageHandle, directory: Option<DirectoryMove>) -> io::Result<()> {
        // Rekey the entire synchronized set in one transaction. For a remote
        // rename reserve the writer before publishing the local directory.
        if self.moves.is_empty() {
            if let Some(directory) = directory {
                directory.publish()?;
            }
        } else if let Some(directory) = directory {
            committed(storage.try_move_mappings_guarded(self.moves, move || directory.publish()))?;
        } else {
            committed(storage.try_move_mappings(self.moves))?;
        }
        for (original, replacement) in self.legacy {
            if let Some(entry) = replacement {
                committed(storage.try_upsert_mapping(entry))?;
            }
            committed(storage.try_delete_mapping(original))?;
        }
        Ok(())
    }
}

#[test]
fn album_move_checks_every_destination_and_rolls_back_a_late_conflict() {
    let fixture = super::tests::Fixture::new();
    let (mut worker, storage) = fixture.start_config(
        "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}\nwatch:\n  sources:\n    - path: ../media\n      syncMode: sync\n      extensions: [jpg]\n",
        1,
    );
    let source = &mut worker.sources[0];
    let db = storage.handle();
    let time = utc(SystemTime::UNIX_EPOCH).unwrap();
    let prior = Path::new("Test");
    let dest = Path::new("Moved");
    source
        .album_names
        .insert(source.path_key(prior), Some("Test".into()));
    let add = |dir: &Path, album: &str, file: &str, asset: &str| {
        let entry = source
            .mapping()
            .unwrap()
            .validate_entry(RawEntry {
                account_scope: Some(worker.account.clone()),
                source_path: Some(source.path.to_str().unwrap().into()),
                relative_path: Some(dir.join(file).to_str().unwrap().into()),
                asset_id: Some(asset.into()),
                album_name: Some(album.into()),
                file_size: 4,
                last_write_time_utc: time,
                direction: TransferDirection::Download as i32,
                status: EntryStatus::Synchronized as i32,
                last_synchronized_at_utc: time,
                tombstone_expires_at_utc: None,
            })
            .unwrap();
        committed(db.try_upsert_mapping(entry)).unwrap();
    };
    let stored = if cfg!(windows) {
        Path::new("test")
    } else {
        prior
    };
    add(stored, "Test", "a.jpg", "first");
    add(prior, "Test", "b.jpg", "second");
    let plan = || {
        let rows = source.selected_album_rows(&db, prior)?;
        source.prepare_album_move(&db, prior, dest, "Moved", rows)
    };
    let ready = plan().unwrap();
    assert_eq!(ready.moves.len(), 2);
    add(dest, "Moved", "b.jpg", "other");
    let all = || source.history_subset(&db, |_| Ok(true)).unwrap();
    let before = all();
    assert_eq!(before.len(), 3);
    assert_eq!(
        plan().err().unwrap().to_string(),
        "renamed mapping destination is already occupied"
    );
    assert_eq!(all(), before);
    // A conflicting row committed after the initial checks must also
    // leave the live lease on the original directory for a later retry.
    let root = media_root(&source.path).unwrap();
    std::fs::create_dir(source.path.join(prior)).unwrap();
    let directory = DirectoryMove {
        root: root.clone(),
        prior: prior.to_owned(),
        dest: dest.to_owned(),
        pin: Arc::new(root.observe_child_directory(prior.as_os_str()).unwrap()),
        published: Arc::new(AtomicBool::new(false)),
    };
    let mapping = source.mapping().unwrap().clone();
    committed(db.try_save_owned_album(
        &source.albums,
        mapping.clone(),
        "Test".into(),
        "owned".into(),
    ))
    .unwrap();
    assert!(
        source
            .apply_remote_album_move(&db, "owned", ready, directory.clone())
            .is_err()
    );
    assert!(!directory.published.load(Ordering::Acquire));
    assert!(matches_current(&root, prior, &directory.pin).unwrap());
    assert!(!root.entry_present(dest.as_os_str()).unwrap());
    assert_eq!(source.history_subset(&db, |_| Ok(true)).unwrap(), before);
    assert_eq!(
        committed(db.try_get_owned_album(&source.albums, mapping.clone(), "Test".into()))
            .unwrap()
            .as_deref(),
        Some("owned")
    );
    assert!(
        committed(db.try_get_owned_album(&source.albums, mapping, "Moved".into()))
            .unwrap()
            .is_none()
    );
    storage.shutdown().unwrap();
}
