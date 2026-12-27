//! A failed cleanup leaves an upload mapping, even if an open writer
//! subsequently changes the original without changing its size or time.
//! Only use this private observation to recheck a selected upload. It
//! cannot select a path or authorize deletion.
use super::{
    overlapping_uploads::Target,
    pending::{Journal, Key, Token},
};
use ifw_legacy::{EntryStatus, TransferDirection, timestamp::UtcTicks};
use ifw_persistence::repair_model::ValidatedEntry;
use safe_fs::Directory;
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    io,
    path::{Path, PathBuf},
};

// A refused provider can leave every photo in a large inbox pending.
// Partition by the stored path so each durable write replaces only a
// small part of the history. Never use a persisted path to access media.
const BUCKETS: u16 = 1024;
const MAX_ENTRIES: usize = 1 << 20;
// One extra proposal can coexist with the committed digest during a retry.
const MAX_STORED: usize = MAX_ENTRIES + 1;
fn has_capacity(count: usize, replacing: bool) -> bool {
    count < if replacing { MAX_STORED } else { MAX_ENTRIES }
}
const PREFIX: &str = "upload-cleanup-";
fn bucket(key: &Key) -> u16 {
    u16::from_be_bytes([key[0], key[1]]) % BUCKETS
}

pub(super) struct History {
    directory: Directory,
    path: PathBuf,
    profile: Token,
    account: String,
    chunks: BTreeMap<u16, Journal>,
    count: usize,
    unsaved_removals: usize,
}

impl History {
    #[cfg(test)]
    pub(super) fn observed_count(&self) -> usize {
        self.count
    }

    pub(super) fn open(
        directory: Directory,
        path: &Path,
        profile: &Token,
        account: &str,
    ) -> io::Result<Self> {
        let mut present = [false; BUCKETS as usize];
        directory.visit_child_names(|name| {
            if let Some(name) = name.to_str()
                && let Some(prefix) = name.get(..PREFIX.len())
                && prefix.eq_ignore_ascii_case(PREFIX)
                && let Some((tag, _)) = name[PREFIX.len()..].split_once('-')
                && tag.len() == 3
                && let Ok(id) = u16::from_str_radix(tag, 16)
                && id < BUCKETS
            {
                present[usize::from(id)] = true;
            }
            Ok(())
        })?;
        let mut history = Self {
            directory,
            path: path.to_owned(),
            profile: *profile,
            account: account.to_owned(),
            chunks: BTreeMap::new(),
            count: 0,
            unsaved_removals: 0,
        };
        for id in 0..BUCKETS {
            if present[usize::from(id)] {
                history.chunk(id)?;
            }
        }
        Ok(history)
    }

    fn chunk(&mut self, id: u16) -> io::Result<&mut Journal> {
        use std::collections::btree_map::Entry;
        match self.chunks.entry(id) {
            Entry::Occupied(entry) => Ok(entry.into_mut()),
            Entry::Vacant(entry) => {
                let journal = Journal::open_named(
                    self.directory.clone(),
                    &self.path,
                    &self.profile,
                    &self.account,
                    &format!("{PREFIX}{id:03x}"),
                    b"IFWCLN01",
                )?;
                if journal.entries.keys().any(|k| bucket(k) != id)
                    || self.count + journal.entries.len() > MAX_STORED
                {
                    return Err(io::Error::other("invalid upload cleanup history"));
                }
                self.count += journal.entries.len();
                Ok(entry.insert(journal))
            }
        }
    }

    pub(super) fn forget(&mut self, key: &Key) {
        if let Some(chunk) = self.chunks.get_mut(&bucket(key))
            && chunk.entries.contains_key(key)
        {
            chunk.forget(key);
            self.count -= 1;
            self.unsaved_removals += 1;
        }
    }

    pub(super) fn is_empty(&self) -> bool {
        self.count == 0
    }

    pub(super) fn forget_path(&mut self, source: &str, relative: &str) {
        let low = path_key(source, relative);
        self.prune(low, None, None);
    }

    fn prune(&mut self, mut low: Key, prior: Option<Key>, next: Option<Key>) {
        let Some(chunk) = self.chunks.get(&bucket(&low)) else {
            return;
        };
        low[32..].fill(0);
        let mut high = low;
        high[32..].fill(255);
        let stale: Vec<_> = chunk
            .entries
            .range(low..=high)
            .map(|(k, _)| *k)
            .filter(|k| Some(*k) != prior && Some(*k) != next)
            .collect();
        for abandoned in stale {
            self.forget(&abandoned);
        }
    }

    pub(super) fn save(&mut self) -> io::Result<()> {
        for chunk in self.chunks.values_mut() {
            chunk.save()?;
        }
        self.unsaved_removals = 0;
        Ok(())
    }
}

fn path_key(source: &str, relative: &str) -> Key {
    // The journal is already scoped to one profile and account. Use the
    // persisted spelling, even when another overlapping source is first.
    let mut hash = Sha256::new();
    for field in [source, relative] {
        hash.update((field.len() as u64).to_le_bytes());
        hash.update(field);
    }
    let mut key = [0; 88];
    key[..32].copy_from_slice(&hash.finalize());
    key
}

fn key(
    source: &str,
    relative: &str,
    asset: &str,
    size: u64,
    modified: UtcTicks,
    completed: UtcTicks,
) -> Key {
    let mut key = path_key(source, relative);
    let mut hash = Sha256::new();
    hash.update(asset);
    hash.update(size.to_le_bytes());
    hash.update(modified.ticks().to_le_bytes());
    hash.update(completed.ticks().to_le_bytes());
    key[56..].copy_from_slice(&hash.finalize());
    key
}

pub(super) fn previous(journal: Option<&History>, target: &Target) -> Option<(Key, Token)> {
    let journal = journal.filter(|journal| journal.count > 0)?;
    let row = target.existing.as_ref()?;
    if row.direction != TransferDirection::Upload || row.status != EntryStatus::Synchronized {
        return None;
    }
    let key = key(
        &row.source_path,
        &row.relative_path,
        row.asset_id.as_deref()?,
        row.file_size,
        row.last_write_time_utc,
        row.last_synchronized_at_utc,
    );
    journal
        .chunks
        .get(&bucket(&key))?
        .entries
        .get(&key)
        .map(|token| (key, *token))
}

pub(super) fn token(verified_digest: &str) -> Token {
    Sha256::digest(verified_digest.as_bytes()).into()
}

pub(super) fn prepare(
    history: &mut History,
    prior: Option<(Key, Token)>,
    row: &ValidatedEntry,
    token: Token,
) -> io::Result<Key> {
    let asset = row
        .asset_id()
        .ok_or_else(|| io::Error::other("missing verified upload identity"))?;
    let key = key(
        row.source_path(),
        row.relative_path(),
        asset,
        row.file_size().try_into().map_err(io::Error::other)?,
        row.last_write_time_utc(),
        row.last_synchronized_at_utc(),
    );
    // A crash between the private write and SQLite commit can leave an
    // unused key. Keep the prior mapping's digest until that commit succeeds.
    let id = bucket(&key);
    history.prune(key, prior.map(|(old, _)| old), Some(key));
    let fresh = !history.chunk(id)?.entries.contains_key(&key);
    if fresh && !has_capacity(history.count, prior.is_some()) {
        return Err(io::Error::other("upload cleanup history is full"));
    }
    // Persist reclaimed space in other buckets before spending it. Otherwise
    // a crash could leave more entries on disk than the reader accepts.
    if fresh && history.count + history.unsaved_removals >= MAX_STORED {
        history.save()?;
    }
    history.chunk(id)?.remember(key, token)?;
    history.count += usize::from(fresh);
    history.chunk(id)?.save()?;
    Ok(key)
}

pub(super) fn compare(
    parent: &Directory,
    relative: &Path,
    fingerprint: super::Fingerprint,
    expected: Token,
) -> io::Result<Option<safe_fs::VerifiedFile>> {
    use std::io::Seek;
    let name = relative
        .file_name()
        .ok_or_else(|| io::Error::other("missing upload filename"))?;
    let mut file = parent.open_file(name)?;
    let before = file.change_stamp()?;
    let actual = super::layout_receipt::content_digest(&mut file, fingerprint.size)?;
    if !file.is_current_entry()?
        || file.change_stamp()? != before
        || super::Fingerprint::read(&file)? != fingerprint
    {
        return Err(io::Error::other(
            "the original changed during upload comparison",
        ));
    }
    if token(&actual) == expected {
        return Ok(None);
    }
    file.rewind()?;
    Ok(Some(file))
}

#[test]
fn reserve_last_slot_for_replacement_until_commit() {
    assert!(has_capacity(MAX_ENTRIES - 1, false));
    assert!(!has_capacity(MAX_ENTRIES, false));
    assert!(has_capacity(MAX_ENTRIES, true));
    assert!(!has_capacity(MAX_STORED, true));
}
