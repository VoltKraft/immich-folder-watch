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
    let Some((_, mut files)) = open_verified_bounded(root, sequence, profile_id, remaining)? else {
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

/// A large first import cannot share the bounded cache for speculative older
/// generations. Keep exactly one read transaction, with a bounded pager cache.
/// Drop SQLite first: closing another descriptor can release POSIX locks.
struct ImportedView {
    db: Connection,
    files: super::VerifiedSources,
}

impl ImportedView {
    fn open(root: &Path, profile_id: [u8; 32], sequence: u64) -> Result<Self, RecoveryError> {
        let mut budget = u64::MAX;
        let (db, files) = open_verified_bounded(root, sequence, profile_id, &mut budget)?
            .ok_or(RecoveryError::InvalidSnapshot)?;
        // Use the transaction that validated the catalog. Check the exact
        // bytes SQLite sees against the seal as well as the held file. A
        // separately opened connection cannot supply the subsequent row.
        verify_pages(&db, &files.record.snapshot)?;
        single_link(&files.snapshot)?;
        Ok(Self { db, files })
    }

    fn row(&self, rowid: i64) -> Result<Option<SyncEntry>, RecoveryError> {
        single_link(&self.files.snapshot)?;
        if self.db.is_autocommit() {
            return Err(RecoveryError::InvalidSnapshot);
        }
        let row = checkpoint_row(&self.db, rowid)?;
        single_link(&self.files.snapshot)?;
        Ok(row)
    }
}

fn verify_pages(db: &Connection, expected: &super::RecoveryFile) -> Result<(), RecoveryError> {
    if page_digest(db, Some(expected.bytes))? != expected.sha256 {
        return Err(RecoveryError::ContentMismatch);
    }
    Ok(())
}

/// Stream the exact main database image under the caller's SQLite transaction.
pub(crate) fn page_digest(
    db: &Connection,
    expected_bytes: Option<u64>,
) -> Result<[u8; 32], RecoveryError> {
    let invalid = |_| RecoveryError::InvalidSnapshot;
    let size: u32 = db
        .query_one("PRAGMA main.page_size", [], |r| r.get(0))
        .map_err(invalid)?;
    let count: u32 = db
        .query_one("PRAGMA main.page_count", [], |r| r.get(0))
        .map_err(invalid)?;
    if db.is_autocommit()
        || count == 0
        || !size.is_power_of_two()
        || !(512..=65536).contains(&size)
        || expected_bytes.is_some_and(|bytes| u64::from(count) * u64::from(size) != bytes)
    {
        return Err(RecoveryError::ContentMismatch);
    }
    // DBPAGE walks the pager in page-number order. Reject any gap, repeat
    // or short page. Avoid a sorting step or a database-sized allocation.
    let mut statement = db
        .prepare("SELECT pgno, data FROM sqlite_dbpage('main')")
        .map_err(invalid)?;
    let mut pages = statement.query([]).map_err(invalid)?;
    let mut digest = Sha256::new();
    let mut seen = 0_u32;
    while let Some(row) = pages.next().map_err(invalid)? {
        let number: u32 = row.get(0).map_err(invalid)?;
        let rusqlite::types::ValueRef::Blob(page) = row.get_ref(1).map_err(invalid)? else {
            return Err(RecoveryError::InvalidSnapshot);
        };
        seen = seen.checked_add(1).ok_or(RecoveryError::InvalidSnapshot)?;
        if seen != number || seen > count || page.len() != size as usize {
            return Err(RecoveryError::ContentMismatch);
        }
        digest.update(page);
    }
    if seen != count {
        return Err(RecoveryError::ContentMismatch);
    }
    Ok(digest.finalize().into())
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
    failed_bytes: u64,
    imported: Option<(u64, Result<ImportedView, RecoveryError>)>,
}

impl AlbumCheckpointHistory {
    pub fn new(root: PathBuf, profile_id: [u8; 32]) -> Self {
        Self {
            root,
            profile_id,
            sequences: None,
            images: BTreeMap::new(),
            remaining: HISTORY_BYTES,
            failed_bytes: 0,
            imported: None,
        }
    }

    /// Retry failed opens once per inventory, never once per affected row.
    /// Keep verified images and the transaction that pins a large import.
    pub fn begin_inventory(&mut self) {
        if self
            .imported
            .as_ref()
            .is_some_and(|(_, view)| view.is_err())
        {
            self.imported = None;
        }
        let pinned = self.imported.as_ref().map(|(sequence, _)| *sequence);
        let refund = std::mem::take(&mut self.failed_bytes);
        self.remaining += refund;
        self.images.retain(|sequence, image| match image {
            Err(_) => false,
            Ok(Some(_)) => true,
            // A failed open may have temporarily displaced this generation.
            // Never reopen the file underlying a live SQLite read lock.
            Ok(None) => refund == 0 || Some(*sequence) == pinned,
        });
    }

    fn row(&mut self, sequence: u64, rowid: i64) -> Result<Option<SyncEntry>, RecoveryError> {
        let image = self.images.entry(sequence).or_insert_with(|| {
            let before = self.remaining;
            let opened =
                open_checkpoint(&self.root, self.profile_id, sequence, &mut self.remaining);
            if opened.is_err() {
                self.failed_bytes += before - self.remaining;
            }
            opened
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
        let row = self.row(sequence, marked.rowid)?;
        if !matches!(self.images.get(&sequence), Some(Ok(None))) {
            return Ok(row.as_ref() == Some(marked));
        }

        // Only a cache budget refusal may take this route. An invalid seal,
        // absent row or mismatched row in a verified image remains final.
        if self
            .imported
            .as_ref()
            .is_none_or(|(seq, _)| *seq != sequence)
        {
            self.imported = Some((
                sequence,
                ImportedView::open(&self.root, self.profile_id, sequence),
            ));
        }
        let (_, view) = self
            .imported
            .as_ref()
            .ok_or(RecoveryError::InvalidSnapshot)?;
        let view = view.as_ref().map_err(|e| *e)?;
        Ok(view.row(marked.rowid)?.as_ref() == Some(marked))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::initialization::{SourceJournal, initialize_profile};
    use std::fs;

    fn check_retry(backups: &Path, profile: [u8; 32], marked: &SyncEntry, budget: u64) {
        let config = backups
            .join(super::super::generation_name(1))
            .join("config.yaml");
        let original = fs::read(&config).unwrap();
        let mut history = AlbumCheckpointHistory::new(backups.into(), profile);
        history.remaining = budget;
        fs::write(&config, b"different").unwrap();
        for _ in 0..2 {
            assert_eq!(
                history.checkpoint_has_album_tombstone(1, marked),
                Err(RecoveryError::ContentMismatch)
            );
            history.begin_inventory();
            assert_eq!(history.remaining, budget);
        }
        assert!(history.checkpoint_has_album_tombstone(1, marked).is_err());
        fs::write(&config, original).unwrap();
        // A second row in the same inventory must not reopen the generation.
        assert!(history.checkpoint_has_album_tombstone(1, marked).is_err());
        history.begin_inventory();
        assert!(history.checkpoint_has_album_tombstone(1, marked).unwrap());
        let charged = history.remaining;
        assert!(charged < budget || budget == 0);
        history.begin_inventory();
        assert!(history.checkpoint_has_album_tombstone(1, marked).unwrap());
        assert_eq!(history.remaining, charged);
        assert_eq!(history.imported.is_some(), budget == 0);
    }

    #[test]
    fn registered_import_outside_cache_verifies_the_pinned_view() {
        let home = std::env::temp_dir().join(format!("ifw-paged-import-{}", std::process::id()));
        let live = home.join("active");
        let backups = home.join("backups");
        for path in [&home, &live, &backups] {
            let mut builder = fs::DirBuilder::new();
            builder.recursive(false);
            #[cfg(unix)]
            {
                use std::os::unix::fs::DirBuilderExt;
                builder.mode(0o700);
            }
            builder.create(path).unwrap();
        }
        let config = b"paths: []";
        fs::write(live.join("config.yaml"), config).unwrap();
        let db = Connection::open(live.join("sync-state.db")).unwrap();
        db.execute_batch(include_str!(
            "../../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql"
        ))
        .unwrap();
        db.execute_batch("PRAGMA default_cache_size=65536").unwrap();
        let id = db
            .query_one(
                "SELECT _rowid_ FROM sync_entries WHERE status=1 LIMIT 1",
                [],
                |r| r.get(0),
            )
            .unwrap();
        let mut marked = checkpoint_row(&db, id).unwrap().unwrap();
        drop(db);
        let profile = [3; 32];
        initialize_profile(
            &live,
            SourceJournal::Rollback,
            &backups,
            1,
            profile,
            Sha256::digest(config).into(),
        )
        .unwrap();
        let path = backups
            .join(super::super::generation_name(1))
            .join("snapshot.db");
        let before = fs::read(&path).unwrap();
        check_retry(&backups, profile, &marked, HISTORY_BYTES);
        check_retry(&backups, profile, &marked, 0);
        let mut history = AlbumCheckpointHistory::new(backups.clone(), profile);
        history.remaining = 0;
        assert!(history.checkpoint_has_album_tombstone(1, &marked).unwrap());
        // Simulate another generation exhausting the budget before its
        // verification failed. Only the pinned view must survive the refund.
        history.failed_bytes = HISTORY_BYTES;
        history
            .images
            .insert(2, Err(RecoveryError::ContentMismatch));
        history.images.insert(3, Ok(None));
        history.begin_inventory();
        assert_eq!(history.remaining, HISTORY_BYTES);
        assert_eq!(history.images.len(), 1);
        assert!(matches!(history.images.get(&1), Some(Ok(None))));
        assert!(history.checkpoint_has_album_tombstone(1, &marked).unwrap());
        assert_eq!(history.remaining, HISTORY_BYTES);
        marked.relative_path.push('x');
        assert!(!history.checkpoint_has_album_tombstone(1, &marked).unwrap());
        let view = history.imported.as_ref().unwrap().1.as_ref().unwrap();
        let cache: i64 = view
            .db
            .query_one("PRAGMA main.cache_size", [], |r| r.get(0))
            .unwrap();
        assert_eq!(cache, -2048);
        let wrong = super::super::RecoveryFile {
            bytes: before.len() as u64,
            sha256: [0; 32],
        };
        assert_eq!(
            verify_pages(&view.db, &wrong),
            Err(RecoveryError::ContentMismatch)
        );
        #[cfg(unix)]
        {
            let writer = Connection::open(&path).unwrap();
            writer.busy_timeout(std::time::Duration::ZERO).unwrap();
            assert_eq!(
                writer
                    .execute_batch("BEGIN EXCLUSIVE")
                    .unwrap_err()
                    .sqlite_error_code(),
                Some(rusqlite::ErrorCode::DatabaseBusy)
            );
            drop(history);
            writer.execute_batch("BEGIN EXCLUSIVE; ROLLBACK").unwrap();
        }
        #[cfg(not(unix))]
        drop(history);
        assert_eq!(fs::read(&path).unwrap(), before);
        fs::write(path.with_file_name("config.yaml"), b"different").unwrap();
        let mut reopened = AlbumCheckpointHistory::new(backups, profile);
        reopened.remaining = 0;
        assert_eq!(
            reopened.checkpoint_has_album_tombstone(1, &marked),
            Err(RecoveryError::ContentMismatch)
        );
        fs::remove_dir_all(home).unwrap();
    }
}
