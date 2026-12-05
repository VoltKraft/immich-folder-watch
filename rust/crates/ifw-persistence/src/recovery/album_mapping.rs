//! Read a candidate mapping from the exact sealed bytes of an older profile.
use super::{RecoveryError, open_verified_bounded, private_root, single_link};
use crate::{EntryStatus, SyncEntry};
use rusqlite::Connection;
use safe_fs::EntryKind;
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    io::{self, Read, Seek},
    path::{Path, PathBuf},
};

const HISTORY_BYTES: u64 = 128 * 1024 * 1024;
const HISTORY_GENERATIONS: usize = 4;

struct CheckedReader<'a, R> {
    source: &'a mut R,
    digest: Sha256,
}

impl<R: Read> Read for CheckedReader<'_, R> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let count = self.source.read(buf)?;
        self.digest.update(&buf[..count]);
        Ok(count)
    }
}

fn open_checkpoint(
    root: &Path,
    profile_id: [u8; 32],
    sequence: u64,
    remaining: &mut u64,
) -> Result<Option<Connection>, RecoveryError> {
    let Some(mut files) = open_verified_bounded(root, sequence, profile_id, remaining)? else {
        return Ok(None);
    };
    // SQLite consumes the bytes of the held file, including on Windows.
    // Reopening the generation's pathname after hashing could select another file.
    let size =
        usize::try_from(files.record.snapshot.bytes).map_err(|_| RecoveryError::InvalidSnapshot)?;
    files.snapshot.rewind()?;
    let mut image = CheckedReader {
        source: &mut files.snapshot,
        digest: Sha256::new(),
    };
    let invalid = |_| RecoveryError::InvalidSnapshot;
    let mut db = Connection::open_in_memory().map_err(invalid)?;
    db.deserialize_read_exact("main", &mut image, size, true)
        .map_err(invalid)?;
    if <[u8; 32]>::from(image.digest.finalize()) != files.record.snapshot.sha256 {
        return Err(RecoveryError::ContentMismatch);
    }
    single_link(&files.snapshot)?;
    db.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON")
        .map_err(invalid)?;
    Ok(Some(db))
}

fn checkpoint_row(db: &Connection, rowid: i64) -> Result<Option<SyncEntry>, RecoveryError> {
    let invalid = |_| RecoveryError::InvalidSnapshot;
    let exists: bool = db
        .query_one(
            "SELECT EXISTS(SELECT 1 FROM main.sync_entries WHERE _rowid_=?1)",
            [rowid],
            |r| r.get(0),
        )
        .map_err(invalid)?;
    if !exists {
        return Ok(None);
    }
    crate::mapping_read::bound_repair_entry(db, rowid, crate::repair_identity::MAX_REPAIR_BYTES)
        .map_err(|_| RecoveryError::InvalidSnapshot)?;
    let mut query = db
        .prepare("SELECT _rowid_,* FROM main.sync_entries WHERE _rowid_=?1")
        .map_err(invalid)?;
    let mut rows = query.query([rowid]).map_err(invalid)?;
    let row = rows
        .next()
        .map_err(invalid)?
        .ok_or(RecoveryError::InvalidSnapshot)?;
    crate::read_entry(row)
        .map(Some)
        .map_err(|_| RecoveryError::InvalidSnapshot)
}

fn list_generations(root: &Path) -> Result<Vec<u64>, RecoveryError> {
    let directory = private_root(root)?;
    let mut sequences = Vec::new();
    for entry in directory.entries(4096)? {
        if entry.kind == EntryKind::Directory
            && let Some(suffix) = entry
                .name
                .to_str()
                .and_then(|name| name.strip_prefix("ifw-backup-"))
            && suffix.len() == 16
            && let Ok(sequence) = u64::from_str_radix(suffix, 16)
            && entry.name == super::generation_name(sequence).as_str()
        {
            sequences.push(sequence);
        }
    }
    sequences.sort_unstable_by(|a, b| b.cmp(a));
    Ok(sequences)
}

/// Read immutable, verified checkpoint images once for this worker. Multiple
/// album removals can refer to different rows of the same large database.
pub struct AlbumCheckpointHistory {
    root: PathBuf,
    profile_id: [u8; 32],
    sequences: Option<Vec<u64>>,
    images: BTreeMap<u64, Result<Option<Connection>, RecoveryError>>,
    remaining: u64,
}

impl AlbumCheckpointHistory {
    pub fn new(root: PathBuf, profile_id: [u8; 32]) -> Self {
        Self {
            root,
            profile_id,
            sequences: None,
            images: BTreeMap::new(),
            remaining: HISTORY_BYTES,
        }
    }

    fn row(&mut self, sequence: u64, rowid: i64) -> Result<Option<SyncEntry>, RecoveryError> {
        let image = self.images.entry(sequence).or_insert_with(|| {
            open_checkpoint(&self.root, self.profile_id, sequence, &mut self.remaining)
        });
        match image {
            Ok(Some(db)) => checkpoint_row(db, rowid),
            Ok(None) => Ok(None),
            Err(error) => Err(*error),
        }
    }

    /// The caller must independently verify the membership receipt, current
    /// file identity and remote album. Inspect up to four preceding generations.
    pub fn prior_album_mapping(
        &mut self,
        marked: &SyncEntry,
    ) -> Result<Option<SyncEntry>, RecoveryError> {
        if marked.status != EntryStatus::Tombstone
            || marked.album_name.is_empty()
            || marked.asset_id.is_none()
        {
            return Ok(None);
        }
        if self.sequences.is_none() {
            self.sequences = Some(list_generations(&self.root)?);
        }
        let sequences = self
            .sequences
            .iter()
            .flatten()
            .copied()
            .filter(|s| *s <= marked.last_synchronized_at_utc.ticks())
            .take(HISTORY_GENERATIONS)
            .collect::<Vec<_>>();
        for sequence in sequences {
            let Some(row) = self.row(sequence, marked.rowid)? else {
                continue;
            };
            if row.status == EntryStatus::Synchronized
                && row.tombstone_expires_at_utc.is_none()
                && row.last_synchronized_at_utc <= marked.last_synchronized_at_utc
            {
                let mut expected = marked.clone();
                expected.status = EntryStatus::Synchronized;
                expected.tombstone_expires_at_utc = None;
                expected.last_synchronized_at_utc = row.last_synchronized_at_utc;
                if expected == row {
                    return Ok(Some(row));
                }
            }
        }
        Ok(None)
    }

    /// The caller identifies the sealed generation from its registered .NET
    /// import. An arbitrary older checkpoint does not establish that provenance.
    pub fn checkpoint_has_album_tombstone(
        &mut self,
        sequence: u64,
        marked: &SyncEntry,
    ) -> Result<bool, RecoveryError> {
        if marked.status != EntryStatus::Tombstone {
            return Ok(false);
        }
        Ok(self.row(sequence, marked.rowid)?.as_ref() == Some(marked))
    }
}
