//! Bridge a synchronized mapping and recovery of its local original.
//! The private journal supplies an identity, never a filesystem or database path.
use super::*;
use ifw_persistence::SyncEntry;
use sha2::{Digest, Sha256};

/// Existing journals and newly retained originals share this on-disk name.
pub(super) fn recovery_area() -> io::Result<safe_fs::RecoveryArea> {
    safe_fs::RecoveryArea::new(".ifw-internal-album-removals")
}

fn key_at(row: &SyncEntry, ticks: u64) -> pending::Key {
    let mut sha = Sha256::new();
    for field in [
        &row.account_scope,
        &row.source_key,
        &row.source_path,
        &row.relative_path_key,
        &row.relative_path,
        &row.album_name,
        row.asset_id.as_deref().unwrap_or_default(),
    ] {
        sha.update((field.len() as u64).to_le_bytes());
        sha.update(field);
    }
    sha.update(row.rowid.to_le_bytes());
    sha.update(row.file_size.to_le_bytes());
    sha.update((row.direction as i32).to_le_bytes());
    sha.update(row.last_write_time_utc.ticks().to_le_bytes());
    sha.update(ticks.to_le_bytes());
    let mut key = [0; 88];
    key[56..].copy_from_slice(&sha.finalize());
    key
}

fn key(row: &SyncEntry) -> pending::Key {
    key_at(row, row.last_synchronized_at_utc.ticks())
}

fn content_key(mut key: pending::Key) -> pending::Key {
    key[0] = 1;
    key
}

fn completion_key(row: &SyncEntry) -> pending::Key {
    let mut key = key_at(row, 0);
    key[0] = 2;
    key
}

// A successful local unlink has no recovery move. The exact same 120-second
// interval occurs on an older worker that could stop before moving a photo.
// Bind this acknowledgement to the complete marked row and both timestamps.
fn local_trash_stamp(row: &SyncEntry) -> Option<pending::Token> {
    let expires = row.tombstone_expires_at_utc?;
    let mut stamp = [0; 32];
    stamp[..8].copy_from_slice(&row.last_synchronized_at_utc.ticks().to_le_bytes());
    stamp[8..16].copy_from_slice(&expires.ticks().to_le_bytes());
    stamp[16..].copy_from_slice(b"IFW-LOCAL-DELETE");
    Some(stamp)
}

fn local_trash_completed(journal: &pending::Journal, row: &SyncEntry) -> bool {
    local_trash_stamp(row)
        .is_some_and(|stamp| journal.entries.get(&completion_key(row)) == Some(&stamp))
}

pub(super) fn record_local_trash(
    journal: &mut pending::Journal,
    row: &SyncEntry,
) -> io::Result<()> {
    let stamp = local_trash_stamp(row)
        .ok_or_else(|| io::Error::other("missing local deletion deadline"))?;
    journal.remember(completion_key(row), stamp)?;
    journal.save()
}

// Pair the exact synchronized row and the exact prospective tombstone. Retrying
// a withheld move reuses this slot. A clock value alone cannot identify a file.
fn note_completion(
    journal: &mut pending::Journal,
    row: &SyncEntry,
    mark: &ValidatedEntry,
) -> io::Result<()> {
    let mut times = [0; 32];
    times[..8].copy_from_slice(&row.last_synchronized_at_utc.ticks().to_le_bytes());
    times[8..16].copy_from_slice(&mark.last_synchronized_at_utc().ticks().to_le_bytes());
    journal.remember(completion_key(row), times)?;
    journal.save()
}

// A zero witness permits the existing in-session, handle-proven move on a
// filesystem without durable native generations. It grants no restart authority.
const LIVE_ONLY: pending::Token = [0; 32];

fn identity(
    root: &Directory,
    file: safe_fs::FileIdentity,
    generation: Option<[u8; 32]>,
) -> io::Result<pending::Token> {
    let Some((parent, file_generation)) = root.recorded_generation()?.zip(generation) else {
        return Ok(LIVE_ONLY);
    };
    Ok(Sha256::new()
        .chain_update(root.directory_identity()?.to_bytes())
        .chain_update(parent)
        .chain_update(file.to_bytes())
        .chain_update(file_generation)
        .finalize()
        .into())
}

pub(super) fn prepare(
    journal: &mut pending::Journal,
    root: &Directory,
    row: &SyncEntry,
    file: &VerifiedFile,
    original: &str,
    mark: &ValidatedEntry,
) -> io::Result<pending::Token> {
    let key = key(row);
    let stamp = identity(root, file.identity(), file.recorded_generation()?)?;
    if journal
        .entries
        .get(&key)
        .is_some_and(|prior| *prior != stamp)
    {
        return Err(io::Error::other(
            "the filename now identifies another original; both files retained",
        ));
    }
    journal.remember(key, stamp)?;
    journal.remember(content_key(key), Sha256::digest(original.as_bytes()).into())?;
    note_completion(journal, row, mark)?;
    Ok(journal.recovery_generation(&key))
}

fn require_original(
    root: &Directory,
    pin: safe_fs::FileObservation,
    expected: &pending::Token,
) -> io::Result<()> {
    if identity(root, pin.identity(), pin.recorded_generation()?)? != *expected {
        return Err(io::Error::other(
            "a different file occupies the recorded recovery name; both originals retained",
        ));
    }
    Ok(())
}

fn recovered(
    root: &Directory,
    generation: &pending::Token,
    leaf: &OsStr,
    expected: &pending::Token,
) -> io::Result<bool> {
    match root.observe_recovery(recovery_area()?, generation, leaf) {
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(false),
        result => {
            require_original(root, result?, expected)?;
            Ok(true)
        }
    }
}

fn cancel_unpublished(
    journal: &mut pending::Journal,
    row: &SyncEntry,
    key: pending::Key,
    mut file: VerifiedFile,
) -> io::Result<()> {
    // The album can return after an editor wrote through the original handle
    // and restored the mtime. Keep the intent until the bytes also agree.
    let expected = journal.entries.get(&content_key(key)).ok_or_else(|| {
        io::Error::other("missing original checksum during album recovery; both originals retained")
    })?;
    let before = file.change_stamp()?;
    if <pending::Token>::from(Sha256::digest(repairs::digest(&mut file)?.as_bytes())) != *expected
        || before != file.change_stamp()?
        || !file.is_current_single_link()?
    {
        return Err(io::Error::other(
            "local original changed during album recovery; both originals retained",
        ));
    }
    journal.forget(&key);
    journal.forget(&content_key(key));
    journal.forget(&completion_key(row));
    journal.save()
}

/// Finalize a move found at its exact private destination, including when a
/// previous database checkpoint is reopened. An open editor may have changed
/// the moved file's bytes or times since its original identity was recorded.
pub(super) fn reconcile(
    journal: &mut pending::Journal,
    restored: bool,
    root: &Directory,
    source: &Source,
    storage: &StorageHandle,
    row: &SyncEntry,
) -> io::Result<bool> {
    let key = key(row);
    let Some(&stamp) = journal.entries.get(&key) else {
        return Ok(false);
    };
    let relative = Path::new(&row.relative_path);
    let parent = source.parent(relative)?;
    let leaf = relative
        .file_name()
        .ok_or_else(|| io::Error::other("mapping has no leaf"))?;
    safe_fs::validate_child(leaf)?;
    if stamp == LIVE_ONLY {
        // Only a continuous in-process observation can authorize this parent.
        let file = parent.open_single_link_file(leaf)?;
        if !source.matches_album_member(
            &source.path_key(relative),
            row,
            &parent,
            file.identity(),
            Fingerprint::read(&file)?,
        )? {
            return Err(io::Error::other(
                "the filesystem cannot identify the original after interruption; inspect its original and recovery names",
            ));
        }
        if restored {
            cancel_unpublished(journal, row, key, file)?;
        }
        return Ok(false);
    }
    let generation = journal.recovery_generation(&key);
    if !recovered(&parent, &generation, leaf, &stamp)? {
        let file = parent.open_single_link_file(leaf)?;
        if identity(&parent, file.identity(), file.recorded_generation()?)? == stamp {
            if restored {
                cancel_unpublished(journal, row, key, file)?;
            }
            return Ok(false);
        }
        return Err(io::Error::other(
            "the recorded album original is missing or replaced; both originals retained",
        ));
    }
    let leaf = leaf.to_owned();
    let relative = relative.to_owned();
    let mark = reconcile::tombstone_record(row, source.mapping()?)?;
    let source = source.path.clone();
    let root = root.clone();
    note_completion(journal, row, &mark)?;
    committed(
        storage.try_replace_mapping_with_move(row.clone(), mark, move || {
            let check = || {
                require_original(
                    &parent,
                    parent.confirm_recovery(recovery_area()?, &generation, &leaf)?,
                    &stamp,
                )?;
                if root.same_directory(&media_root(&source)?)?
                    && parent.same_directory(&Source::parent_from(root.clone(), &relative)?)?
                    && recovered(&parent, &generation, &leaf, &stamp)?
                {
                    Ok(())
                } else {
                    Err(io::Error::other("the recovered album original changed"))
                }
            };
            check().map_err(safe_fs::PublishError::AfterRename)
        }),
    )?;
    Ok(true)
}

pub(super) type Replacement = (safe_fs::FileIdentity, [u8; 16]);

/// A completed move may be followed by a genuinely different photo at the old
/// name. Check its bytes against the original accepted by Immich, including
/// when an editor has since modified the archived copy through an open handle.
pub(super) fn replacement(
    journal: &pending::Journal,
    root: &Directory,
    row: &SyncEntry,
) -> io::Result<Option<Replacement>> {
    let Some(times) = journal.entries.get(&completion_key(row)) else {
        return Ok(None);
    };
    if times[8..16] != row.last_synchronized_at_utc.ticks().to_le_bytes() {
        return Ok(None);
    }
    let prior = key_at(row, u64::from_le_bytes(times[..8].try_into().unwrap()));
    let Some((&stamp, content)) = journal
        .entries
        .get(&prior)
        .zip(journal.entries.get(&content_key(prior)))
    else {
        return Ok(None);
    };
    let leaf = OsStr::new(&row.relative_path);
    let hold = || {
        io::Error::other(
            "the original or its duplicate still occupies the filename; both files retained",
        )
    };
    if stamp == LIVE_ONLY || !recovered(root, &journal.recovery_generation(&prior), leaf, &stamp)? {
        return Err(hold());
    }
    let mut visible = root.open_single_link_file(leaf)?;
    let changed = visible.change_stamp()?;
    if identity(root, visible.identity(), visible.recorded_generation()?)? == stamp
        || <pending::Token>::from(Sha256::digest(repairs::digest(&mut visible)?.as_bytes()))
            == *content
        || changed != visible.change_stamp()?
        || !visible.is_current_single_link()?
    {
        return Err(hold());
    }
    Ok(Some((visible.identity(), changed)))
}

#[derive(Clone)]
pub struct AlbumRemovalHistory {
    directory: Directory,
    path: PathBuf,
    id: [u8; 32],
    reader: Arc<Mutex<ifw_persistence::recovery::AlbumCheckpointHistory>>,
    import: Option<u64>,
}

impl AlbumRemovalHistory {
    pub fn new(
        directory: Directory,
        path: &Path,
        backups: &Path,
        id: [u8; 32],
        import: Option<u64>,
    ) -> Self {
        Self {
            directory,
            path: path.into(),
            id,
            reader: Arc::new(Mutex::new(
                ifw_persistence::recovery::AlbumCheckpointHistory::new(backups.into(), id),
            )),
            import,
        }
    }

    pub(super) fn begin_inventory(&self) {
        if let Ok(mut reader) = self.reader.lock() {
            reader.begin_inventory();
        }
    }

    fn imported(&self, row: &SyncEntry) -> bool {
        self.import.is_some_and(|seq| {
            self.reader
                .lock()
                .ok()
                .and_then(|mut reader| reader.checkpoint_has_album_tombstone(seq, row).ok())
                .unwrap_or(false)
        })
    }
    /// The 5ec834d worker sampled UTC once for both tombstone columns.
    /// Identical timing alone never proves that a removal should be completed.
    pub(super) fn plausible(row: &SyncEntry) -> bool {
        row.asset_id.is_some()
            && row.tombstone_expires_at_utc.is_some_and(|end| {
                end.ticks()
                    .checked_sub(row.last_synchronized_at_utc.ticks())
                    == Some(120 * 10_000_000)
            })
    }

    pub(super) fn previous(&self, row: &SyncEntry) -> io::Result<Option<SyncEntry>> {
        self.reader
            .lock()
            .map_err(|_| io::Error::other("album checkpoint reader interrupted"))?
            .prior_album_mapping(row)
            .map_err(io::Error::other)
    }
}

pub(super) struct Inventory<'a> {
    pub root: &'a Directory,
    pub storage: &'a StorageHandle,
    pub removals: Option<&'a mut pending::Journal>,
    pub memberships: Option<&'a pending::Journal>,
    pub history: Option<&'a AlbumRemovalHistory>,
    pub album: Option<&'a str>,
    pub assets: &'a HashSet<String>,
    pub now: UtcTicks,
}

impl Inventory<'_> {
    /// Return true when this scan must keep the filename out of both transfer plans.
    pub(super) fn guard(
        &mut self,
        source: &mut Source,
        local_key: &Path,
        row: &mut SyncEntry,
    ) -> io::Result<bool> {
        if row.status == EntryStatus::Synchronized {
            let Some(journal) = self
                .removals
                .as_deref_mut()
                .filter(|j| !j.entries.is_empty())
            else {
                return Ok(false);
            };
            let restored = (source.album.is_empty() || self.album.is_some())
                && row
                    .asset_id
                    .as_ref()
                    .is_some_and(|id| self.assets.contains(id));
            return reconcile(journal, restored, self.root, source, self.storage, row);
        }
        // Only flat, named albums need the old membership tombstone migration.
        if source.album.is_empty() {
            return Ok(false);
        }
        let relative = Path::new(&row.relative_path);
        if !AlbumRemovalHistory::plausible(row) {
            return Ok(false);
        }
        if self
            .removals
            .as_deref()
            .is_some_and(|journal| local_trash_completed(journal, row))
        {
            // The ordinary pull checks still honour the mark until expiry.
            // A new local file can be uploaded without resuming an old move.
            return Ok(false);
        }
        if !entry_present(self.root, relative)? {
            if let Some(journal) = self.memberships
                && membership::conflicting_parent(
                    journal,
                    &source.resume_scope,
                    self.root.directory_identity()?,
                )
                && !self.history.is_some_and(|history| history.imported(row))
            {
                return Err(io::Error::other("configured watch root changed identity"));
            }
            return Ok(false);
        }
        if let Some(journal) = self.removals.as_deref()
            && let Some(file) = replacement(journal, self.root, row)?
        {
            source
                .removal_replacements
                .insert(local_key.to_owned(), file);
            return Ok(row
                .tombstone_expires_at_utc
                .is_some_and(|end| end > self.now));
        }
        let history = self.history.ok_or_else(|| {
            io::Error::other(
                "the previous album removal requires its original profile and checkpoints",
            )
        })?;
        if let Some(prior) = source.resume_old_album_removal(
            history,
            self.root,
            self.storage,
            self.memberships,
            self.album,
            row,
        )? {
            *row = prior;
        }
        Ok(false)
    }
}

impl Source {
    pub(super) fn resume_old_album_removal(
        &self,
        history: &AlbumRemovalHistory,
        root: &Directory,
        storage: &StorageHandle,
        membership: Option<&pending::Journal>,
        album: Option<&str>,
        row: &SyncEntry,
    ) -> io::Result<Option<SyncEntry>> {
        let hold = || {
            io::Error::other(
                "a previous removal left the filename occupied; preserve or move this file before retrying",
            )
        };
        if history.imported(row) || !AlbumRemovalHistory::plausible(row) {
            return Ok(None);
        }
        let Some((journal, album)) = membership.zip(album) else {
            return Err(hold());
        };
        let prior = history.previous(row)?.ok_or_else(hold)?;
        let name = OsStr::new(&row.relative_path);
        let file = root.open_single_link_file(name)?;
        if self.recorded_member_matches(Some(journal), album, &prior, root, &file)? != Some(true) {
            return Err(hold());
        }
        let entry = self
            .mapping()?
            .validate_stored(&prior)
            .map_err(io::Error::other)?;
        let expected = Fingerprint::read(&file)?;
        let stamp = file.change_stamp()?;
        let root = root.clone();
        let path = self.path.clone();
        committed(
            storage.try_replace_mapping_with_move(row.clone(), entry, move || {
                let check = || {
                    if root.same_directory(&media_root(&path)?)?
                        && file.is_current_single_link()?
                        && file.change_stamp()? == stamp
                        && Fingerprint::read(&file)? == expected
                    {
                        Ok(())
                    } else {
                        Err(hold())
                    }
                };
                check().map_err(safe_fs::PublishError::BeforeRename)
            }),
        )?;
        Ok(Some(prior))
    }
}

impl UploadWorker {
    pub fn use_album_checkpoints(&mut self, history: AlbumRemovalHistory) {
        self.removal_history = Some(history);
    }
    /// An older worker could commit a tombstone before moving its original. Use
    /// only configured roots for filesystem access. Unconfigured named sources
    /// may be removable drives or another account, and cannot authorize expiry.
    /// A replacement at the same path cannot prove the original file is absent.
    pub fn retain_interrupted_removals(
        runtime: &RuntimeConfig,
        account: String,
        history: AlbumRemovalHistory,
        text_profile: LegacyTextProfile,
        roots: &[(PathBuf, Directory)],
    ) -> io::Result<ifw_persistence::worker::RetainTombstone> {
        struct ExpirySource {
            root: Directory,
            named_scopes: Vec<pending::Token>,
            selections: Vec<(String, Filter)>,
        }
        let configured = &runtime.settings().watch.sources;
        if configured.len() != roots.len() {
            return Err(io::Error::other("missing validated watch folders"));
        }
        let mut sources = HashMap::new();
        for (source, (path, root)) in configured.iter().zip(roots) {
            if Path::new(&source.path) != path {
                return Err(io::Error::other("watch folders changed during startup"));
            }
            if source.sync_mode() != "sync" {
                continue;
            }
            let filter = Filter::new(
                text_profile.rules(),
                source.extensions(),
                source.exclude_file_names(),
                source.exclude_directories(),
            );
            let selected = sources
                .entry(source.path.clone())
                .or_insert_with(|| ExpirySource {
                    root: root.clone(),
                    named_scopes: Vec::new(),
                    selections: Vec::new(),
                });
            if !selected.selections.is_empty() && !selected.root.same_directory(root)? {
                return Err(io::Error::other("configured watch root changed identity"));
            }
            if !source.album_name().is_empty() {
                selected
                    .named_scopes
                    .push(membership::source_scope(source)?);
            }
            selected
                .selections
                .push((source.album_name().to_owned(), filter));
        }
        // Only a vacant name needs a cold-start comparison. Read the private
        // journal at most once for this expiry transaction, under the writer.
        let memberships = std::cell::OnceCell::new();
        let completions = std::cell::OnceCell::new();
        Ok(Box::new(move |row| {
            let name = OsStr::new(&row.relative_path);
            if safe_fs::validate_child(name).is_err() {
                return false;
            }
            // Expiry ends suppression of remote downloads. It does not show
            // whether a local file still belongs to this named album. Keep
            // its row until we can check the original account and root, even
            // for imported marks made with two separate clock readings.
            if row.account_scope != account {
                return true;
            }
            let Some((root, source)) = sources.get_key_value(&row.source_path) else {
                return true;
            };
            // An excluded file still needs protection if it exists. An
            // empty name in this configured root can expire as usual.
            let previous_album = !source
                .selections
                .iter()
                .any(|(album, filter)| album == &row.album_name && filter.file(Path::new(name)));
            // The import checkpoint rules out an interrupted Rust move,
            // but cannot assign the occupied file to a different album.
            // The shipping worker samples the clock twice, so a mark for
            // that other album need not span exactly 120 seconds.
            if !previous_album
                && (!AlbumRemovalHistory::plausible(row) || row.album_name.is_empty())
            {
                return false;
            }
            // Avoid opening an import checkpoint for every vacant name.
            let needs_recovery = || previous_album || !history.imported(row);
            let Ok(dir) = media_root(Path::new(root)) else {
                return needs_recovery();
            };
            if !source.root.same_directory(&dir).unwrap_or(false)
                || dir.entry_present(name).unwrap_or(true)
            {
                return needs_recovery();
            }
            if source.named_scopes.is_empty() {
                return false;
            }
            let Ok(journal) = memberships.get_or_init(|| {
                pending::Journal::open_memberships(
                    history.directory.clone(),
                    &history.path,
                    &history.id,
                    &account,
                )
            }) else {
                return needs_recovery();
            };
            let Ok(parent) = dir.directory_identity() else {
                return needs_recovery();
            };
            if !source
                .named_scopes
                .iter()
                .any(|scope| membership::conflicting_parent(journal, scope, parent))
            {
                return false;
            }
            // A completed local unlink has no pending move. A different
            // folder receipt cannot undo its exact row and timestamp proof.
            let recorded = completions.get_or_init(|| {
                pending::Journal::open_removals(
                    history.directory.clone(),
                    &history.path,
                    &history.id,
                    &account,
                )
            });
            !recorded
                .as_ref()
                .is_ok_and(|j| local_trash_completed(j, row))
                && needs_recovery()
        }))
    }
}
