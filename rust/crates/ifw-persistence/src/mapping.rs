//! Single-mapping writes on an admitted, initialized shipping profile.
mod relocate;
mod shared_upload;
use crate::{
    SnapshotError,
    account_history::{HistoryError, begin_history, require_durable_journal},
    config_yaml::LegacyTextProfile,
    pre_migration::inspect_catalog,
    repair_identity::{FileKey, MAX_IDENTITY_BYTES, lookup_mapping},
    repair_model::{PathMode, ValidatedEntry},
    repair_store::RepairError,
};
use ifw_legacy::casing::ReferenceCaseMap;
pub(super) use relocate::{MovePublication, relocate};
use rusqlite::{Connection, Transaction, TransactionBehavior, params};
pub(super) use shared_upload::update_shared_upload;
use std::sync::LazyLock;

/// Native shipping defaults are sensitive on Linux and insensitive on Windows.
/// An explicitly selected profile keeps the same policy for the worker's lifetime.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MappingPathMode {
    Sensitive,
    Insensitive,
}

/// Select whether a mapping write also records a completed media transfer.
pub enum MappingWrite {
    MappingOnly(ValidatedEntry),
    CompletedTransfer(ValidatedEntry),
}

impl MappingWrite {
    fn entry(&self) -> &ValidatedEntry {
        match self {
            Self::MappingOnly(entry) | Self::CompletedTransfer(entry) => entry,
        }
    }

    fn commit(&self, tx: Transaction<'_>) -> Result<(), HistoryError> {
        if let Self::CompletedTransfer(entry) = self {
            if entry.status() != ifw_legacy::EntryStatus::Synchronized {
                return Err(HistoryError::Source(SnapshotError::InvalidValue(
                    "completed transfer status",
                )));
            }
            crate::account_history::check_clock_table(&tx)?;
            crate::account_history::write_completion(
                &tx,
                entry.account_scope(),
                entry.last_synchronized_at_utc(),
            )?;
        }
        tx.commit()?;
        Ok(())
    }
}

pub(super) static UPPERCASE: LazyLock<[ReferenceCaseMap; 3]> = LazyLock::new(|| {
    [
        include_str!("mapping/unicode-15.1.0.tsv"),
        include_str!("mapping/managed-invariant-10.0.12.tsv"),
        include_str!("mapping/unicode-17.0.0.tsv"),
    ]
    .map(|tsv| {
        ReferenceCaseMap::from_reference_tsv(tsv)
            .expect("invalid embedded shipping uppercase table")
    })
});

#[test]
fn ascii_keys_match_the_scalar_utf16_reader_in_every_shipping_table() {
    let ascii: String = (0u8..=127).map(char::from).collect();
    for map in UPPERCASE.iter() {
        for path in [
            ascii.as_str(),
            "family_camera_original_009933.png",
            "Straße/ıƛ𐐨.jpg",
        ] {
            let units = path.encode_utf16().collect::<Vec<_>>();
            assert_eq!(
                map.uppercase(path).encode_utf16().collect::<Vec<_>>(),
                map.uppercase_utf16(&units)
            );
        }
    }
}

pub(super) fn casing_index(profile: LegacyTextProfile) -> usize {
    match profile {
        LegacyTextProfile::IcuUnicode15_1 => 0,
        LegacyTextProfile::ManagedInvariant10_0_12 => 1,
        LegacyTextProfile::IcuUnicode17_0 => 2,
    }
}

pub(super) fn begin_write(db: &mut Connection) -> Result<Transaction<'_>, HistoryError> {
    begin_write_with(db, TransactionBehavior::Immediate)
}

fn begin_write_with(
    db: &mut Connection,
    behavior: TransactionBehavior,
) -> Result<Transaction<'_>, HistoryError> {
    let tx = begin_history(db, behavior)?;
    require_durable_journal(&tx)?;
    // An unexpected trigger or foreign key can change additional rows or tables.
    // Recheck the initialized shipping catalog under the same write reservation.
    let layout = inspect_catalog(&tx, 1).map_err(HistoryError::Source)?;
    let temp_trigger: bool = tx.query_one(
        "SELECT EXISTS(SELECT 1 FROM temp.sqlite_schema
                       WHERE type='trigger' AND tbl_name='sync_entries' COLLATE NOCASE)",
        [],
        |row| row.get(0),
    )?;
    if !layout.has_owned_albums
        || !layout.has_account_status
        || !layout.has_timestamp_repairs
        || temp_trigger
    {
        return Err(HistoryError::Source(SnapshotError::UnsupportedSchema));
    }
    Ok(tx)
}

/// Only the dedicated worker owns this proof. Other connections' commits are
/// detected under the next write reservation. The worker invalidates it on
/// its own identity mutations and can retain it across isolated clock writes.
pub(super) struct AccountProof {
    spellings: crate::repair_model::SourceSpellings,
    account: String,
    version: i64,
}

pub(super) fn identity_fits(text: &str) -> bool {
    text.len() <= MAX_IDENTITY_BYTES && text.encode_utf16().count() <= MAX_IDENTITY_BYTES / 2
}

pub(super) type AlbumPublication = Box<dyn FnOnce() -> Result<(), safe_fs::PublishError> + Send>;

pub(super) fn upsert(
    db: &mut Connection,
    update: &MappingWrite,
    expected: Option<&crate::SyncEntry>,
    publish: Option<AlbumPublication>,
    path_mode: MappingPathMode,
    proof: &mut Option<AccountProof>,
    read_proof: &mut Option<crate::mapping_read::ReadProof>,
) -> Result<(), HistoryError> {
    // Re-publish only after the write has committed. A failed or uncertain
    // operation leaves no reusable proof for a later request.
    let previous = proof.take();
    let previous_read = read_proof.take();
    let entry = update.entry();
    if ![
        entry.account_scope(),
        entry.source_path(),
        entry.relative_path(),
    ]
    .into_iter()
    .all(identity_fits)
    {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    let insensitive;
    let modes: &[PathMode<'_>] = match path_mode {
        MappingPathMode::Sensitive => &[PathMode::Sensitive],
        MappingPathMode::Insensitive => {
            insensitive = UPPERCASE.each_ref().map(PathMode::Insensitive);
            &insensitive
        }
    };
    let key = entry.path_keys(modes[0]);
    let concordant = modes[1..].iter().all(|mode| entry.path_keys(*mode) == key);
    let tx = begin_write_with(
        db,
        if publish.is_some() {
            TransactionBehavior::Exclusive
        } else {
            TransactionBehavior::Immediate
        },
    )?;
    let version = tx.query_one("PRAGMA main.data_version", [], |r| r.get::<_, i64>(0))?;
    let certified = previous.as_ref().is_some_and(|p| {
        p.account == entry.account_scope()
            && p.spellings == entry.spellings
            && p.version == version
            && concordant
    });
    let (key, write, certify) = if certified {
        let exists: bool = tx.query_one(
            "SELECT EXISTS (SELECT 1 FROM main.sync_entries
            WHERE account_scope=?1 AND source_key=?2 AND relative_path_key=?3)",
            params![entry.account_scope(), key.0, key.1],
            |r| r.get(0),
        )?;
        (
            key,
            if exists {
                RowWrite::Update
            } else {
                RowWrite::Insert
            },
            true,
        )
    } else {
        let found = lookup_mapping(&tx, entry, modes).map_err(|error| match error {
            RepairError::Busy => HistoryError::Busy,
            RepairError::Database => HistoryError::Database,
            RepairError::Schema(error) => HistoryError::Source(error),
            _ => HistoryError::UnresolvedMappingKey,
        })?;
        if found.mapping_rowid.is_some() {
            (
                found.key.ok_or(HistoryError::UnresolvedMappingKey)?,
                RowWrite::Update,
                found.all_concordant && concordant,
            )
        } else {
            // A journal can explain a repair key, but a new mapping has to be
            // reproducible by every qualified rollback writer.
            if !concordant || found.key.is_some_and(|stored| stored != key) {
                return Err(HistoryError::UnresolvedMappingKey);
            }
            (key, RowWrite::Insert, found.all_concordant)
        }
    };
    if !identity_fits(&key.0) || !identity_fits(&key.1) {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    if let Some(expected) = expected {
        if entry.account_scope() != expected.account_scope
            || key.0 != expected.source_key
            || key.1 != expected.relative_path_key
            || !matches!(write, RowWrite::Update)
        {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        crate::mapping_read::bound_repair_entry(
            &tx,
            expected.rowid,
            crate::repair_identity::MAX_REPAIR_BYTES,
        )?;
        let mut query = tx.prepare("SELECT _rowid_,* FROM main.sync_entries WHERE _rowid_=?1")?;
        let mut rows = query.query([expected.rowid])?;
        let row = rows.next()?.ok_or(HistoryError::UnresolvedMappingKey)?;
        if crate::read_entry(row).map_err(HistoryError::Source)? != *expected {
            return Err(HistoryError::UnresolvedMappingKey);
        }
    }
    if let Some(publish) = publish
        && let Err(error) = publish()
    {
        // Only a known refusal before the rename and an acknowledged rollback
        // can leave this file error independent of the session checkpoint.
        tx.rollback()?;
        return Err(match error {
            safe_fs::PublishError::BeforeRename(e) => HistoryError::AlbumOriginalMove(e.kind()),
            safe_fs::PublishError::RenameOutcomeUnknown(e)
            | safe_fs::PublishError::AfterRename(e) => {
                HistoryError::AlbumOriginalMoveUncertain(e.kind())
            }
        });
    }
    if write_row(&tx, entry, &key, write)? != 1 {
        return Err(HistoryError::Database);
    }
    update.commit(tx)?;
    *read_proof = previous_read.and_then(|p| p.after_upsert(entry, concordant, version));
    if certify {
        *proof = Some(AccountProof {
            spellings: entry.spellings.clone(),
            account: entry.account_scope().to_owned(),
            version,
        });
    }
    Ok(())
}

/// Delete a single mapping without reading its transfer metadata. The original
/// mapping and the writer's proof remain unpublished until commit succeeds.
pub(super) fn delete(
    db: &mut Connection,
    file: &crate::mapping_read::MappingFile,
    mode: MappingPathMode,
    proof: &mut Option<crate::mapping_read::ReadProof>,
    view: Option<(
        &crate::mapping_read::SynchronizedPathView,
        &std::sync::Arc<()>,
    )>,
) -> Result<bool, HistoryError> {
    let previous = proof.take();
    let tx = begin_write(db)?;
    if let Some((view, generation)) = view {
        let version = tx.query_one("PRAGMA main.data_version", [], |row| row.get(0))?;
        view.check(&file.source, generation, version)?;
    }
    let selected = crate::mapping_read::select_delete(&tx, file, mode, previous)?;
    let removed = if let Some(id) = selected.rowid {
        let sql = if view.is_some() {
            "DELETE FROM main.sync_entries WHERE _rowid_=?1 AND status=0"
        } else {
            "DELETE FROM main.sync_entries WHERE _rowid_=?1"
        };
        let changed = tx.execute(sql, [id])?;
        if changed != 1 && view.is_none() {
            return Err(HistoryError::Database);
        }
        changed == 1
    } else {
        false
    };
    tx.commit()?;
    *proof = selected.proof;
    Ok(removed)
}

pub(super) enum RowWrite {
    Insert,
    Update,
}

pub(super) fn write_row(
    tx: &Transaction<'_>,
    entry: &ValidatedEntry,
    key: &FileKey,
    write: RowWrite,
) -> rusqlite::Result<usize> {
    let sql = match write {
        RowWrite::Insert => "INSERT OR ABORT INTO main.sync_entries (
            account_scope,source_key,relative_path_key,source_path,relative_path,asset_id,album_name,
            file_size,last_write_time_utc,direction,status,last_synchronized_at_utc,tombstone_expires_at_utc)
            VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10,?11,?12,?13)",
        RowWrite::Update => "UPDATE OR ABORT main.sync_entries SET source_path=?4,relative_path=?5,asset_id=?6,
         album_name=?7,file_size=?8,last_write_time_utc=?9,direction=?10,status=?11,
         last_synchronized_at_utc=?12,tombstone_expires_at_utc=?13
         WHERE account_scope=?1 COLLATE BINARY AND source_key=?2 COLLATE BINARY
           AND relative_path_key=?3 COLLATE BINARY",
    };
    tx.execute(
        sql,
        params![
            entry.account_scope(),
            key.0,
            key.1,
            entry.source_path(),
            entry.relative_path(),
            entry.asset_id(),
            entry.album_name(),
            entry.file_size(),
            entry.last_write_time_utc().format_sql(),
            entry.direction() as i64,
            entry.status() as i64,
            entry.last_synchronized_at_utc().format_sql(),
            entry
                .tombstone_expires_at_utc()
                .map(|date| date.format_sql())
        ],
    )
}
