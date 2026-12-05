use crate::{SnapshotError, account_history::HistoryError, mapping::begin_write};
use ifw_legacy::timestamp::UtcTicks;
use rusqlite::Connection;
use rusqlite::types::ValueRef;

pub(super) fn delete_expired_tombstones(
    db: &mut Connection,
    now: UtcTicks,
    retain: Option<crate::worker::RetainTombstone>,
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
    let cutoff = now.format_sql();
    let removed = if let Some(mut retain) = retain {
        // Use the writer's stable rowid order and bounded pages. An oversized
        // or unreadable label cannot grant access to a file or authorize expiry.
        let mut removed = 0;
        let mut cursor = i64::MIN;
        loop {
            let mut query = tx.prepare(
                "SELECT _rowid_, album_name='', asset_id IS NULL
                 FROM main.sync_entries WHERE status=1 AND tombstone_expires_at_utc<=?1
                 AND _rowid_>=?2 ORDER BY _rowid_ LIMIT 128",
            )?;
            let mut rows = query.query(rusqlite::params![cutoff, cursor])?;
            let mut expired = Vec::new();
            let mut last = None;
            while let Some(row) = rows.next()? {
                let id = row.get(0)?;
                last = Some(id);
                let safe = if row.get::<_, bool>(1)? || row.get::<_, bool>(2)? {
                    true
                } else {
                    crate::mapping_read::bound_repair_entry(
                        &tx,
                        id,
                        crate::repair_identity::MAX_REPAIR_BYTES,
                    )?;
                    let mut q =
                        tx.prepare("SELECT _rowid_,* FROM main.sync_entries WHERE _rowid_=?1")?;
                    let mut matching = q.query([id])?;
                    let entry = crate::read_entry(matching.next()?.ok_or(HistoryError::Database)?)
                        .map_err(HistoryError::Source)?;
                    !retain(&entry)
                };
                if safe {
                    expired.push(id);
                }
            }
            drop(rows);
            drop(query);
            for id in expired {
                removed += tx.execute("DELETE FROM main.sync_entries WHERE _rowid_=?1", [id])?;
            }
            let Some(next) = last.and_then(|id: i64| id.checked_add(1)) else {
                break;
            };
            cursor = next;
        }
        removed
    } else {
        tx.execute(
            "DELETE FROM main.sync_entries WHERE status=1 AND tombstone_expires_at_utc <= ?1",
            [cutoff],
        )?
    };
    tx.commit()?;
    Ok(removed)
}
