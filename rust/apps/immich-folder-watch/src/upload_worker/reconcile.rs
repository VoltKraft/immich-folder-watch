//! Reconcile a complete remote inventory with a pinned watch root.
use super::*;
use ifw_http::RemoteAsset;
use ifw_persistence::SyncEntry;
use std::{
    collections::HashSet,
    io::{Read, Write},
};

const DISK_RESERVE: u64 = 1024 * 1024 * 1024;
const READ_SOURCE: MappingReadBudget = MappingReadBudget {
    max_rows: SCAN_LIMIT,
    max_bytes: 64 << 20,
};

#[derive(Clone, Copy)]
pub(super) struct OtherSources<'a> {
    pub(super) before: &'a [Source],
    pub(super) after: &'a [Source],
}

impl OtherSources<'_> {
    /// For multiple flat sync roots, require one live filesystem and exactly one
    /// album membership. A cross-volume copy followed by unlink has no stable
    /// file identity at the destination and cannot prove a local deletion.
    pub(super) async fn check_trash(
        self,
        http: &AccessHttp<'_>,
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
        for peer in self.before.iter().chain(self.after) {
            let Some(held) = &peer.root else {
                return Err(ambiguous());
            };
            let other = peer.path_key(&std::fs::canonicalize(&peer.path)?);
            if !peer.sync
                || peer.album.is_empty()
                || peer.album == source.album
                || selected.starts_with(&other)
                || other.starts_with(&selected)
                || !peer.check_root(held)?
                || root.same_directory(held)?
                || held.directory_identity()?.to_bytes()[..8] != volume[..8]
            {
                return Err(ambiguous());
            }
            let rows =
                committed(storage.try_get_source_entries(peer.mapping.clone(), READ_SOURCE))?;
            if rows
                .iter()
                .any(|row| row.asset_id.as_deref().is_none_or(|id| id == asset))
            {
                return Err(ambiguous());
            }
            let rows = peer.index_mappings(rows)?;
            if !peer.local_changes_settled(held, &rows)? {
                return Err(ambiguous());
            }
        }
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

struct RemoteFile {
    path: PathBuf,
    album: String,
    asset: RemoteAsset,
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
        && name != "."
        && name != ".."
        && !name
            .bytes()
            .any(|c| c == b'/' || c == b'\\' || c.is_ascii_control())
        && !name.to_ascii_lowercase().starts_with(".ifw-internal-")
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

pub(super) fn checked_dir_name(name: &str) -> Result<PathBuf, Failure> {
    let text: String = name
        .trim()
        .chars()
        .map(|c| {
            if c == '/' || c == '\\' || (cfg!(windows) && "<>:\"|?*".contains(c)) {
                '_'
            } else {
                c
            }
        })
        .collect();
    if !media_name(&text) {
        return Err(problem(
            "album name cannot be represented by a safe local directory",
        ));
    }
    Ok(PathBuf::from(text))
}

fn append_album(
    files: &mut Vec<RemoteFile>,
    ids: &mut HashSet<String>,
    folder: &Path,
    album: &str,
    assets: Vec<RemoteAsset>,
) -> Result<(), Failure> {
    if files.len().saturating_add(assets.len()) > SCAN_LIMIT {
        return Err(problem("remote source inventory exceeds its size limit"));
    }
    for asset in assets {
        if !media_name(&asset.filename) {
            return Err(problem("remote asset has an unsafe filename"));
        }
        ids.insert(asset.id.clone());
        files.push(RemoteFile {
            path: folder.join(&asset.filename),
            album: album.to_owned(),
            asset,
        });
    }
    Ok(())
}

impl Source {
    pub(super) fn path_key(&self, path: &Path) -> PathBuf {
        #[cfg(windows)]
        {
            use std::{
                ffi::OsString,
                os::windows::ffi::{OsStrExt, OsStringExt},
            };
            let units = ordinal_units(
                path.as_os_str().encode_wide(),
                self.mapping.text_profile().rules(),
            );
            PathBuf::from(OsString::from_wide(&units))
        }
        #[cfg(not(windows))]
        {
            path.to_owned()
        }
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
            && path
                .parent()
                .into_iter()
                .flat_map(Path::ancestors)
                .filter(|parent| !parent.as_os_str().is_empty())
                .all(|parent| self.filter.directory(parent))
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
                .is_some_and(|name| name == album);
        }
        self.album == album
    }

    /// Fetch every selected album and search page before admitting local uploads.
    /// A missing configured album can be created by a new upload. It never
    /// establishes absence of assets that belonged to that album.
    #[allow(clippy::too_many_arguments)]
    pub(super) async fn reconcile(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        account: &str,
        batch: usize,
        oldest: bool,
        others: OtherSources<'_>,
        report: &mut ScanReport,
        observer: ProgressObserver<'_>,
    ) -> Result<bool, Failure> {
        let root = self.held_root()?;
        self.release_unlinked_files()?;
        let albums = http.list_albums().await?;
        let mut paths = HashMap::new();
        let mut ids = HashSet::new();
        let mut files = Vec::new();
        let mut flat_found = false;
        if self.album.is_empty() {
            append_album(
                &mut files,
                &mut ids,
                Path::new(""),
                "",
                http.unassigned_assets().await?,
            )?;
        }
        for (id, name) in &albums {
            let folder = if self.album.is_empty() {
                let folder = checked_dir_name(name)?;
                if paths.insert(self.path_key(&folder), name.clone()).is_some() {
                    return Err(problem(
                        "multiple Immich albums select the same local directory",
                    ));
                }
                if !self.filter.directory(&folder) {
                    continue;
                }
                folder
            } else {
                if *name != self.album {
                    continue;
                }
                if flat_found {
                    return Err(problem("multiple Immich albums match the configured name"));
                }
                flat_found = true;
                PathBuf::new()
            };
            append_album(
                &mut files,
                &mut ids,
                &folder,
                name,
                http.album_assets(id).await?,
            )?;
        }
        if self.album.is_empty() {
            let changed = self
                .manage_folders(http, storage, &root, &albums, report)
                .await?;
            let current = if changed {
                http.list_albums().await?
            } else {
                albums
            };
            self.server_folders = current
                .iter()
                .map(|(id, name)| Ok((id.clone(), checked_dir_name(name)?)))
                .collect::<Result<_, Failure>>()?;
            if changed {
                report.pending += 1;
                return Ok(false);
            }
        }
        self.album_names = paths;
        if self.album.is_empty() || flat_found {
            self.recover_times(storage)?;
        }
        let rows = committed(storage.try_get_source_entries(self.mapping.clone(), READ_SOURCE))?;
        let now = utc(SystemTime::now())?;
        let tombstones: HashSet<_> = rows
            .iter()
            .filter(|row| row.tombstone_expires_at_utc.is_some_and(|end| end > now))
            .filter_map(|row| row.asset_id.clone())
            .collect();
        let mappings = self.index_mappings(rows)?;
        self.confirmed.retain(|path, prior| {
            mappings.get(path).is_some_and(|r| {
                r.status == EntryStatus::Synchronized && r.asset_id.as_ref() == Some(&prior.asset)
            })
        });
        let mut locations = HashMap::<String, usize>::new();
        for remote in &files {
            *locations.entry(remote.asset.id.clone()).or_default() += 1;
        }
        if self
            .reconcile_moves(http, storage, &root, &mappings, &locations, others)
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
            {
                remote.path = path.to_path_buf();
            }
        }
        let mut names = HashMap::<PathBuf, usize>::new();
        for remote in &files {
            *names.entry(self.path_key(&remote.path)).or_default() += 1;
        }
        files.sort_by(|a, b| {
            let dates = a
                .asset
                .created
                .or(a.asset.modified)
                .cmp(&b.asset.created.or(b.asset.modified));
            (if oldest { dates } else { dates.reverse() }).then(a.path.cmp(&b.path))
        });
        let mut mapped_ids = HashMap::<String, usize>::new();
        for row in mappings
            .values()
            .filter(|r| r.status == EntryStatus::Synchronized)
        {
            if let Some(id) = row.asset_id.as_ref() {
                *mapped_ids.entry(id.clone()).or_default() += 1;
            }
        }
        self.missing_since
            .retain(|path, _| self.confirmed.contains_key(path));
        let mut stable_local = None;
        let candidates = files.len();
        for (index, remote) in files.into_iter().enumerate() {
            let canonical = self.path_key(&remote.path);
            let row = mappings.get(&canonical);
            if !self.selects_sync_mapping(&remote.path, &remote.album) {
                continue;
            }
            if row.is_some_and(|r| {
                !self.selects_sync_mapping(Path::new(&r.relative_path), &r.album_name)
            }) {
                self.blocked.insert(canonical);
                report.error(
                    &self.path.join(&remote.path),
                    "local mapping belongs to the previous sync selection; both originals retained",
                );
                continue;
            }
            if tombstones.contains(&remote.asset.id)
                || row.is_some_and(|r| r.tombstone_expires_at_utc.is_some_and(|end| end > now))
            {
                self.blocked.insert(self.path_key(&remote.path));
                continue;
            }
            if names[&canonical] > 1 {
                if let Some(mapped) = row.and_then(|r| r.asset_id.as_deref()) {
                    if mapped != remote.asset.id {
                        continue;
                    }
                } else {
                    self.blocked.insert(self.path_key(&remote.path));
                    report.error(
                        &self.path.join(&remote.path),
                        "multiple remote assets select this filename; kept all originals",
                    );
                    continue;
                }
            }
            if let Some(row) = row.filter(|r| {
                r.status == EntryStatus::Synchronized
                    && r.asset_id.as_deref() == Some(&remote.asset.id)
            }) && !entry_present(&root, &remote.path)?
            {
                self.blocked.insert(canonical.clone());
                let unique = locations[&remote.asset.id] == 1 && mapped_ids[&remote.asset.id] == 1;
                if unique && stable_local.is_none() {
                    stable_local = Some(self.local_changes_settled(&root, &mappings)?);
                }
                match self
                    .confirm_local_delete(
                        http,
                        storage,
                        &root,
                        row,
                        unique && stable_local == Some(true),
                        others,
                    )
                    .await
                {
                    Ok(true) => (),
                    Ok(false) => report.pending += 1,
                    Err(err) => report.error(&self.path.join(&remote.path), &err.message),
                }
                continue;
            }
            self.missing_since.remove(&canonical);
            if report.downloaded >= batch && row.is_none() {
                report.pending += 1;
                self.blocked.insert(self.path_key(&remote.path));
                continue;
            }
            let progress = CandidateProgress {
                observer,
                position: index + 1,
                candidates,
            };
            match self
                .pull_file(http, storage, account, &root, &remote, row, &progress)
                .await
            {
                Ok(true) => report.downloaded += 1,
                Ok(false) => (),
                Err(error) => {
                    self.blocked.insert(self.path_key(&remote.path));
                    report.error(&self.path.join(&remote.path), &error.message);
                }
            }
        }
        for row in mappings
            .values()
            .filter(|r| r.status == EntryStatus::Synchronized)
        {
            let relative = Path::new(&row.relative_path);
            if !self.selects_sync_mapping(relative, &row.album_name) {
                self.blocked.insert(self.path_key(relative));
                continue;
            }
            if row.asset_id.as_ref().is_some_and(|id| !ids.contains(id)) {
                if self.album.is_empty() || flat_found {
                    let result = self.confirm_remote_delete(http, storage, &root, row).await;
                    if let Err(error) = result {
                        report.error(&self.path.join(relative), &error.message);
                    }
                } else {
                    report.error(
                        &self.path.join(relative),
                        "configured album is missing; mapping retained",
                    );
                }
                self.blocked.insert(self.path_key(relative));
            }
        }
        Ok(true)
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
        progress: &CandidateProgress<'_>,
    ) -> Result<bool, Failure> {
        let name = remote
            .path
            .file_name()
            .ok_or_else(|| problem("mapping has no filename"))?;
        if !self.check_root(root)? {
            return Err(problem("watch root changed during inventory"));
        }
        // A missing mapped file may be a local deletion. Never recreate it on a poll.
        if row.is_some_and(|r| r.status == EntryStatus::Synchronized)
            && !entry_present(root, &remote.path)?
        {
            return Err(problem(
                "mapped local file is missing; remote original retained",
            ));
        }
        let parent = match (row, remote.path.parent().and_then(Path::file_name)) {
            (None, Some(folder)) => root.ensure_directory(folder)?,
            _ => self.parent(&remote.path)?,
        };
        let existing;
        let published;
        let identity;
        let fingerprint = if parent.entry_present(name)? {
            let mut held = parent.open_file(name)?;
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
                    self.remember_local(
                        &remote.path,
                        &parent,
                        &remote.asset.id,
                        Fingerprint::read(&held)?,
                        held.identity(),
                        Some(held),
                    );
                }
                return Ok(false);
            }
            // The first inventory may find a user's unrelated file with the same
            // name. Only an exact streamed comparison can adopt the remote ID.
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
            identity = existing.identity();
            if !existing.is_current_entry()? {
                return Err(problem("existing file changed before recording the match"));
            }
            before
        } else {
            let mut stage = parent.begin_download(name)?;
            let result = progress
                .transfer(
                    TransferDirection::Download,
                    &self.path.join(&remote.path),
                    http.download_asset(&remote.asset.id, &mut ReservedSpace(&mut stage)),
                )
                .await;
            if let Err(error) = result {
                stage.cancel()?;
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
            published = stage.hold_identity()?;
            identity = safe_fs::FileIdentity::from_file(&published)?;
            stage.publish().map_err(io::Error::other)?;
            if identity != parent.single_link_identity(name)? {
                return Err(problem("published download changed identity"));
            }
            Fingerprint::from_metadata(&published.metadata()?)?
        };
        if !self.check_root(root)? || !self.parent(&remote.path)?.same_directory(&parent)? {
            return Err(problem("destination changed before recording the download"));
        }
        let completion = utc(SystemTime::now())?;
        let row = ValidatedEntry::from_raw(
            RawEntry {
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
            },
            &self.path,
        )
        .map_err(io::Error::other)?;
        committed(storage.try_record_successful_sync(account.into(), completion))?;
        committed(storage.try_upsert_mapping(row))?;
        self.remember_local(
            &remote.path,
            &parent,
            &remote.asset.id,
            fingerprint,
            identity,
            None,
        );
        Ok(true)
    }

    fn local_changes_settled(
        &self,
        root: &Directory,
        mappings: &HashMap<PathBuf, SyncEntry>,
    ) -> io::Result<bool> {
        let mut files = HashMap::new();
        let mut budget = SCAN_LIMIT;
        let mut report = ScanReport::default();
        self.inventory(root, Path::new(""), 0, &mut budget, &mut files, &mut report)?;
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
        settled: bool,
        others: OtherSources<'_>,
    ) -> Result<bool, Failure> {
        let relative = Path::new(&row.relative_path);
        let canonical = self.path_key(relative);
        let Some(witness) = self.confirmed.get(&canonical) else {
            return Err(problem(
                "local absence was not observed in this session; remote original retained",
            ));
        };
        if !settled
            || !witness.was_unlinked()
            || witness.fingerprint.size != row.file_size
            || witness.fingerprint.modified != row.last_write_time_utc
        {
            return Err(problem(
                "other changes, sources or memberships make local deletion ambiguous; remote original retained",
            ));
        }
        let current = self.parent(relative)?;
        let name = relative
            .file_name()
            .ok_or_else(|| problem("mapping has no leaf"))?;
        if !self.check_root(root)?
            || !match &witness.parent {
                Some(pin) => current.matches_observation(pin)?,
                None => root.same_directory(&current)?,
            }
            || current.entry_present(name)?
        {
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
            return Ok(false);
        }
        let previous = ValidatedEntry::from_stored(row, &self.path).map_err(io::Error::other)?;
        let id = row
            .asset_id
            .as_deref()
            .ok_or_else(|| problem("local deletion has no asset mapping"))?;
        if !witness.matches_trash_original(http).await? {
            return Err(self.reject_restored_file(&canonical));
        }
        others.check_trash(http, storage, self, root, row).await?;
        tombstone(storage, row, &self.path)?;
        if current.entry_present(name)?
            || !self.parent(relative)?.same_directory(&current)?
            || !self.check_root(root)?
        {
            committed(storage.try_upsert_mapping(previous))?;
            return Err(problem(
                "local file or directory changed before sending the trash request",
            ));
        }
        if let Err(error) = http.trash_asset(id).await {
            committed(storage.try_upsert_mapping(previous))?;
            return Err(error.into());
        }
        self.confirmed.remove(&canonical);
        self.missing_since.remove(&canonical);
        Ok(true)
    }

    async fn confirm_remote_delete(
        &mut self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        row: &SyncEntry,
    ) -> Result<(), Failure> {
        let relative = Path::new(&row.relative_path);
        let id = row
            .asset_id
            .as_deref()
            .ok_or_else(|| problem("remote deletion has no asset mapping"))?;
        if !http.asset_trashed(id).await? {
            return Err(problem(
                "asset left the selected album but is not in the trash; local file retained",
            ));
        }
        if !entry_present(root, relative)? {
            tombstone(storage, row, &self.path)?;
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
        // Prove the exact bytes are still available in the remote trash. This
        // also protects an unrelated local replacement with identical metadata.
        let mut comparison = Compare {
            file: &mut held,
            different: false,
        };
        http.download_asset(id, &mut comparison).await?;
        if comparison.file.read(&mut [0; 1])? != 0
            || !http.asset_trashed(id).await?
            || Fingerprint::read(&held)? != first
            || !held.is_current_single_link()?
            || !self.check_root(root)?
            || !self.parent(relative)?.same_directory(&parent)?
        {
            return Err(problem(
                "trash membership or local original changed; local file retained",
            ));
        }
        let previous = ValidatedEntry::from_stored(row, &self.path).map_err(io::Error::other)?;
        tombstone(storage, row, &self.path)?;
        if let Err(error) = held.delete_current() {
            committed(storage.try_upsert_mapping(previous))?;
            return Err(error.into());
        }
        self.confirmed.remove(&self.path_key(relative));
        Ok(())
    }

    pub(super) fn check_root(&self, held: &Directory) -> io::Result<bool> {
        held.same_directory(&Directory::open_root(&self.path)?)
    }
}

pub(super) fn tombstone(storage: &StorageHandle, row: &SyncEntry, source: &Path) -> io::Result<()> {
    let completed = utc(SystemTime::now())?;
    let expiry =
        UtcTicks::from_ticks(completed.ticks() + 120 * 10_000_000).map_err(io::Error::other)?;
    let record = ValidatedEntry::from_raw(
        RawEntry {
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
        },
        source,
    )
    .map_err(io::Error::other)?;
    committed(storage.try_upsert_mapping(record))
}

pub(super) fn system_time(utc: UtcTicks) -> io::Result<SystemTime> {
    let (seconds, nanos) = utc.to_unix_time();
    SystemTime::UNIX_EPOCH
        .checked_add(Duration::new(seconds.max(0) as u64, nanos))
        .and_then(|time| time.checked_sub(Duration::from_secs(seconds.min(0).unsigned_abs())))
        .ok_or_else(|| io::Error::other("original timestamp exceeds the filesystem clock range"))
}

struct ReservedSpace<'a>(&'a mut safe_fs::Download);
impl Write for ReservedSpace<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.0.available_space()?.saturating_sub(DISK_RESERVE) < bytes.len() as u64 {
            return Err(io::Error::new(
                io::ErrorKind::StorageFull,
                "insufficient space to retain the download reserve",
            ));
        }
        self.0.write(bytes)
    }
    fn flush(&mut self) -> io::Result<()> {
        self.0.flush()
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
