use crate::{SnapshotError, account_history::HistoryError, mapping::begin_write};
use ifw_legacy::timestamp::UtcTicks;
use rusqlite::Connection;
use rusqlite::types::ValueRef;

pub(super) fn delete_expired_tombstones(
    db: &mut Connection,
    now: UtcTicks,
) -> Result<usize, HistoryError> {
    let tx = begin_write(db)?;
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
