use super::*;
use crate::{mapping_read::bound_repair_entry, repair_identity::MAX_REPAIR_BYTES};
use ifw_legacy::EntryStatus;
use std::path::Path;

/// Rekey the selected SQLite row without publishing an intermediate pair of
/// mappings. The caller already observed the filesystem move. This transaction
/// cannot confer permission to change the media file or its server memberships.
pub(crate) fn relocate(
    db: &mut Connection,
    original: &ValidatedEntry,
    target: &ValidatedEntry,
    mode: MappingPathMode,
) -> Result<(), HistoryError> {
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
    let insensitive;
    let modes: &[PathMode<'_>] = match mode {
        MappingPathMode::Sensitive => &[PathMode::Sensitive],
        MappingPathMode::Insensitive => {
            insensitive = UPPERCASE.each_ref().map(PathMode::Insensitive);
            &insensitive
        }
    };
    let key = target.path_keys(modes[0]);
    if !identity_fits(&key.0)
        || !identity_fits(&key.1)
        || modes[1..].iter().any(|mode| target.path_keys(*mode) != key)
    {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    let tx = begin_write(db)?;
    let select = |entry| {
        lookup_mapping(&tx, entry, modes).map_err(|error| match error {
            RepairError::Busy => HistoryError::Busy,
            RepairError::Database => HistoryError::Database,
            RepairError::Schema(error) => HistoryError::Source(error),
            _ => HistoryError::UnresolvedMappingKey,
        })
    };
    let before = select(original)?;
    let dest = select(target)?;
    let rowid = before
        .mapping_rowid
        .ok_or(HistoryError::UnresolvedMappingKey)?;
    if before.pending.is_some()
        || dest.pending.is_some()
        || dest.mapping_rowid.is_some_and(|id| id != rowid)
        || before.key.as_ref().is_none_or(|old| old.0 != key.0)
    {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    bound_repair_entry(&tx, rowid, MAX_REPAIR_BYTES)?;
    let stored = {
        let mut query = tx.prepare("SELECT _rowid_,* FROM main.sync_entries WHERE _rowid_=?")?;
        let mut rows = query.query([rowid])?;
        crate::read_entry(rows.next()?.ok_or(HistoryError::Database)?)
            .map_err(HistoryError::Source)?
    };
    let current = ValidatedEntry::from_stored(&stored, Path::new(original.source_path()))
        .map_err(HistoryError::RepairModel)?;
    if !current.equivalent(original, PathMode::Sensitive) {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    if tx.execute(
        "UPDATE OR ABORT main.sync_entries SET relative_path=?1,relative_path_key=?2,
            album_name=?3,last_synchronized_at_utc=?4 WHERE _rowid_=?5",
        params![
            target.relative_path(),
            key.1,
            target.album_name(),
            target.last_synchronized_at_utc().format_sql(),
            rowid
        ],
    )? != 1
    {
        return Err(HistoryError::Database);
    }
    tx.commit()?;
    Ok(())
}
