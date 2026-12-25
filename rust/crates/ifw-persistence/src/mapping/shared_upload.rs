use super::*;
use crate::{
    SyncEntry,
    mapping_read::{
        MappingFile, MappingSource, bound_repair_entry, require_bounded_indexes,
        require_no_pending_journal, select_delete,
    },
    repair_identity::MAX_REPAIR_BYTES,
};
use ifw_legacy::{EntryStatus, TransferDirection};
use std::{
    collections::HashSet,
    path::{Path, PathBuf},
};

fn native_file(source: &str, relative: &str) -> PathBuf {
    Path::new(source).join(relative).components().collect()
}

/// Earlier prototypes could map one file under both a recursive root and its child.
/// A new upload must advance those rows together so that a restart can identify it.
pub(crate) fn update_shared_upload(
    db: &mut Connection,
    expected: &[SyncEntry],
    absent: &[MappingFile],
    update: &MappingWrite,
    mode: MappingPathMode,
    profile: LegacyTextProfile,
) -> Result<(), HistoryError> {
    let conflict = || HistoryError::UnresolvedMappingKey;
    let transferred = update.entry();
    if transferred.status() != EntryStatus::Synchronized
        || transferred.direction() != TransferDirection::Upload
        || transferred.tombstone_expires_at_utc().is_some()
        || transferred.asset_id().is_some_and(|id| !identity_fits(id))
        || transferred.album_name().len() > MAX_REPAIR_BYTES
        || transferred.asset_id().is_none_or(|id| id.trim().is_empty())
    {
        return Err(conflict());
    }
    let insensitive;
    let modes: &[PathMode<'_>] = match mode {
        MappingPathMode::Sensitive => &[PathMode::Sensitive],
        MappingPathMode::Insensitive => {
            insensitive = UPPERCASE.each_ref().map(PathMode::Insensitive);
            &insensitive
        }
    };
    let owner_file = native_file(transferred.source_path(), transferred.relative_path());
    let owner_file = owner_file.to_str().ok_or_else(conflict)?;
    let tx = begin_write(db)?;
    let mut missing_owner = false;
    for file in absent {
        let peer = native_file(&file.source.path, &file.relative);
        let peer = peer.to_str().ok_or_else(conflict)?;
        if file.source.account != transferred.account_scope()
            || file.source.profile != profile
            || modes
                .iter()
                .any(|mode| mode.key(peer) != mode.key(owner_file))
        {
            return Err(conflict());
        }
        check_selected(&tx, file, None, mode)?;
        missing_owner |= file.source.path == transferred.source_path()
            && file.relative == transferred.relative_path();
    }
    let Some(owner) = expected.first() else {
        let key = transferred.path_keys(modes[0]);
        if !missing_owner
            || !identity_fits(&key.0)
            || !identity_fits(&key.1)
            || modes.iter().any(|mode| transferred.path_keys(*mode) != key)
        {
            return Err(conflict());
        }
        require_bounded_indexes(&tx)?;
        if write_row(&tx, transferred, &key, RowWrite::Insert)? != 1 {
            return Err(HistoryError::Database);
        }
        return update.commit(tx);
    };
    if transferred.account_scope() != owner.account_scope
        || transferred.source_path() != owner.source_path
        || transferred.relative_path() != owner.relative_path
        || owner
            .asset_id
            .as_deref()
            .is_none_or(|id| id.trim().is_empty())
    {
        return Err(conflict());
    }
    let unchanged_original = transferred.asset_id() == owner.asset_id.as_deref()
        && u64::try_from(transferred.file_size()).ok() == Some(owner.file_size)
        && transferred.last_write_time_utc() == owner.last_write_time_utc;
    let mut ids = HashSet::new();
    for row in expected {
        let file = native_file(&row.source_path, &row.relative_path);
        let file = file.to_str().ok_or_else(conflict)?;
        if !ids.insert(row.rowid)
            || row.account_scope != owner.account_scope
            || row.asset_id != owner.asset_id
            || row.file_size != owner.file_size
            || row.last_write_time_utc != owner.last_write_time_utc
            || row.status != EntryStatus::Synchronized
            || row.direction != TransferDirection::Upload
            || row.tombstone_expires_at_utc.is_some()
            || modes
                .iter()
                .any(|mode| mode.key(file) != mode.key(owner_file))
        {
            return Err(conflict());
        }
        let source = MappingSource::with_spellings(
            &row.account_scope,
            &row.source_path,
            Path::new(&row.source_path),
            profile,
            &transferred.spellings,
        )?;
        let file = source.file(&row.relative_path)?;
        check_selected(&tx, &file, Some(row.rowid), mode)?;
        bound_repair_entry(&tx, row.rowid, MAX_REPAIR_BYTES)?;
        let stored = {
            let mut query =
                tx.prepare("SELECT _rowid_,* FROM main.sync_entries WHERE _rowid_=?1")?;
            let mut rows = query.query([row.rowid])?;
            crate::read_entry(rows.next()?.ok_or_else(conflict)?).map_err(HistoryError::Source)?
        };
        if stored != *row {
            return Err(conflict());
        }
        // An album adjustment changes only the owner's label and timestamp.
        // Still check the secondary rows under the same reservation.
        if unchanged_original && row.rowid != owner.rowid {
            continue;
        }
        let album = if row.rowid == owner.rowid {
            transferred.album_name()
        } else {
            &row.album_name
        };
        if tx.execute(
            "UPDATE OR ABORT main.sync_entries SET asset_id=?1, album_name=?2,
             file_size=?3, last_write_time_utc=?4, last_synchronized_at_utc=?5 WHERE _rowid_=?6",
            params![
                transferred.asset_id(),
                album,
                transferred.file_size(),
                transferred.last_write_time_utc().format_sql(),
                transferred.last_synchronized_at_utc().format_sql(),
                row.rowid
            ],
        )? != 1
        {
            return Err(HistoryError::Database);
        }
    }
    update.commit(tx)
}

fn check_selected(
    tx: &Transaction<'_>,
    file: &MappingFile,
    expected: Option<i64>,
    mode: MappingPathMode,
) -> Result<(), HistoryError> {
    require_no_pending_journal(
        tx,
        &file.source.account,
        &file.source.path,
        &file.relative,
        mode,
    )?;
    // Select under the existing reservation with the same physical key and index bounds as deletion.
    if select_delete(tx, file, mode, None)?.rowid != expected {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    Ok(())
}
