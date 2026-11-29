use crate::{
    SnapshotError,
    account_history::{HistoryError, begin_history, require_durable_journal},
    pre_migration::inspect_catalog,
};
use ifw_legacy::timestamp::UtcTicks;
use rusqlite::types::ValueRef;
use rusqlite::{Connection, TransactionBehavior};

pub(super) fn delete_expired_tombstones(
    db: &mut Connection,
    now: UtcTicks,
) -> Result<usize, HistoryError> {
    let tx = begin_history(db, TransactionBehavior::Immediate)?;
    require_durable_journal(&tx)?;
    // An unexpected trigger or foreign key can make a DELETE affect other tables.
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
    // SQLite compares timestamps as text. Reject an unreadable expiry before
    // it could sort ahead of the cutoff and permanently remove its mapping.
    // A canonical expiry occupies 33 UTF-8 or 66 UTF-16 bytes. SQLite can
    // inspect the storage type and byte length without reading an oversized field.
    {
        let mut statement = tx.prepare(
            "WITH entries AS (
                 SELECT CASE WHEN typeof(status)='integer' THEN status END AS checked_status,
                        tombstone_expires_at_utc FROM main.sync_entries
             )
             SELECT checked_status, CASE WHEN typeof(tombstone_expires_at_utc)='text'
                    AND octet_length(tombstone_expires_at_utc) IN (33,66)
                    THEN tombstone_expires_at_utc END
             FROM entries
             WHERE checked_status IS NOT 0 OR tombstone_expires_at_utc IS NOT NULL",
        )?;
        let mut rows = statement.query([])?;
        while let Some(row) = rows.next()? {
            let invalid =
                || HistoryError::Source(SnapshotError::InvalidValue("tombstone_expires_at_utc"));
            match row.get_ref(0)? {
                ValueRef::Integer(1) => {
                    let text = row.get_ref(1)?.as_str().map_err(|_| invalid())?;
                    UtcTicks::parse_sql(text).map_err(|_| invalid())?;
                }
                ValueRef::Integer(0) => return Err(invalid()),
                _ => return Err(HistoryError::Source(SnapshotError::InvalidValue("status"))),
            }
        }
    }
    let removed = tx.execute(
        "DELETE FROM main.sync_entries
         WHERE status=1 AND tombstone_expires_at_utc IS NOT NULL AND tombstone_expires_at_utc <= ?1",
        [now.format_sql()],
    )?;
    tx.commit()?;
    Ok(removed)
}
