use super::*;
use crate::{
    mapping_read::{bound_repair_entry, require_bounded_indexes, require_bounded_journal_index},
    repair_identity::MAX_REPAIR_BYTES,
};
use ifw_legacy::EntryStatus;
use rusqlite::OptionalExtension;
use std::{collections::HashSet, path::Path};

pub(crate) type MovePublication = Box<dyn FnOnce() -> std::io::Result<()> + Send>;

/// Rekey the exact observed rows. Guarded publication runs only after every
/// database update succeeds and the commit no longer needs to exclude readers.
pub(crate) fn relocate(
    db: &mut Connection,
    entries: &[(ValidatedEntry, ValidatedEntry)],
    mode: MappingPathMode,
    publish: Option<MovePublication>,
) -> Result<(), HistoryError> {
    let Some((first, _)) = entries.first() else {
        return Err(HistoryError::UnresolvedMappingKey);
    };
    let insensitive;
    let modes: &[PathMode<'_>] = match mode {
        MappingPathMode::Sensitive => &[PathMode::Sensitive],
        MappingPathMode::Insensitive => {
            insensitive = UPPERCASE.each_ref().map(PathMode::Insensitive);
            &insensitive
        }
    };
    let tx = begin_write_with(
        db,
        if publish.is_some() {
            TransactionBehavior::Exclusive
        } else {
            TransactionBehavior::Immediate
        },
    )?;
    let batch = entries.len() > 1;
    if batch {
        require_bounded_indexes(&tx)?;
        require_bounded_journal_index(&tx)?;
    }
    let mut concordant = false;
    let mut rows = HashSet::new();
    let mut updates = Vec::with_capacity(entries.len());
    let mut query = tx.prepare("SELECT _rowid_,* FROM main.sync_entries WHERE _rowid_=?")?;
    for (original, target) in entries {
        if original.account_scope() != first.account_scope()
            || original.source_path() != first.source_path()
        {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        let key = target_key(original, target, modes)?;
        let rowid = selected_row(&tx, original, modes, batch, &mut concordant)?
            .ok_or(HistoryError::UnresolvedMappingKey)?;
        if !rows.insert(rowid)
            || selected_row(&tx, target, modes, batch, &mut concordant)?
                .is_some_and(|id| id != rowid)
        {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        bound_repair_entry(&tx, rowid, MAX_REPAIR_BYTES)?;
        let stored = {
            let mut rows = query.query([rowid])?;
            crate::read_entry(rows.next()?.ok_or(HistoryError::Database)?)
                .map_err(HistoryError::Source)?
        };
        let current = ValidatedEntry::from_stored_with(
            &stored,
            Path::new(original.source_path()),
            &original.spellings,
        )
        .map_err(HistoryError::RepairModel)?;
        if !current.equivalent(original, PathMode::Sensitive) {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        updates.push((rowid, key.1));
    }
    drop(query);
    for ((original, target), (rowid, relative_key)) in entries.iter().zip(updates) {
        // Leave the shipping timestamp bytes intact when only the path changes.
        let timestamp = (original.last_synchronized_at_utc() != target.last_synchronized_at_utc())
            .then(|| target.last_synchronized_at_utc().format_sql());
        if tx.execute(
            "UPDATE OR ABORT main.sync_entries SET relative_path=?1,relative_path_key=?2,
             album_name=?3,last_synchronized_at_utc=COALESCE(?4,last_synchronized_at_utc) WHERE _rowid_=?5",
            params![target.relative_path(), relative_key, target.album_name(), timestamp, rowid],
        )? != 1 {
            return Err(HistoryError::Database);
        }
    }
    if let Some(publish) = publish {
        publish().map_err(|_| HistoryError::MovePublication)?;
    }
    tx.commit()?;
    Ok(())
}

// A complete lookup checks the display and physical keys of every mapping
// and journal in the account. Within this transaction, subsequent concordant
// keys can be sought directly without rescanning all of the account's photos.
fn selected_row(
    tx: &Transaction<'_>,
    entry: &ValidatedEntry,
    modes: &[PathMode<'_>],
    batch: bool,
    concordant: &mut bool,
) -> Result<Option<i64>, HistoryError> {
    let key = entry.path_keys(modes[0]);
    if batch && *concordant && modes[1..].iter().all(|m| entry.path_keys(*m) == key) {
        let pending: bool = tx.query_one(
            "SELECT EXISTS(SELECT 1 FROM main.sync_timestamp_repairs
             WHERE account_scope=?1 AND source_key=?2 AND relative_path_key=?3)",
            params![entry.account_scope(), key.0, key.1],
            |r| r.get(0),
        )?;
        if pending {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        return Ok(tx
            .query_row(
                "SELECT _rowid_ FROM main.sync_entries
             WHERE account_scope=?1 AND source_key=?2 AND relative_path_key=?3",
                params![entry.account_scope(), key.0, key.1],
                |r| r.get(0),
            )
            .optional()?);
    }
    let found = lookup_mapping(tx, entry, modes).map_err(|error| match error {
        RepairError::Busy => HistoryError::Busy,
        RepairError::Database => HistoryError::Database,
        RepairError::Schema(error) => HistoryError::Source(error),
        _ => HistoryError::UnresolvedMappingKey,
    })?;
    if found.pending.is_some() || found.key.is_some_and(|k| k.0 != key.0) {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    *concordant = found.all_concordant;
    Ok(found.mapping_rowid)
}

fn target_key(
    original: &ValidatedEntry,
    target: &ValidatedEntry,
    modes: &[PathMode<'_>],
) -> Result<FileKey, HistoryError> {
    if original.account_scope() != target.account_scope()
        || original.source_path() != target.source_path()
        || original.asset_id().is_none()
        || original.asset_id() != target.asset_id()
        || original.file_size() != target.file_size()
        || original.last_write_time_utc() != target.last_write_time_utc()
        || original.direction() != target.direction()
        || original.status() != EntryStatus::Synchronized
        || target.status() != EntryStatus::Synchronized
        || ![
            original.account_scope(),
            original.source_path(),
            original.relative_path(),
            target.relative_path(),
        ]
        .into_iter()
        .all(identity_fits)
        || target.album_name().len() > MAX_REPAIR_BYTES
    {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    let key = target.path_keys(modes[0]);
    if !identity_fits(&key.0)
        || !identity_fits(&key.1)
        || modes[1..].iter().any(|mode| target.path_keys(*mode) != key)
    {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    Ok(key)
}
