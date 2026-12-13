use super::SnapshotError;
use rusqlite::{Connection, OptionalExtension};

// Shipping v1 column name, declared type, NOT NULL flag and primary-key position.
type Column = (&'static str, &'static str, bool, i64);
const ENTRY: &[Column] = &[
    ("account_scope", "TEXT", true, 1),
    ("source_path", "TEXT", true, 0),
    ("source_key", "TEXT", true, 2),
    ("relative_path", "TEXT", true, 0),
    ("relative_path_key", "TEXT", true, 3),
    ("asset_id", "TEXT", false, 0),
    ("album_name", "TEXT", true, 0),
    ("file_size", "INTEGER", true, 0),
    ("last_write_time_utc", "TEXT", true, 0),
    ("direction", "INTEGER", true, 0),
    ("status", "INTEGER", true, 0),
    ("last_synchronized_at_utc", "TEXT", true, 0),
    ("tombstone_expires_at_utc", "TEXT", false, 0),
];
const ACCOUNT: &[Column] = &[
    ("account_scope", "TEXT", true, 1),
    ("last_successful_sync_utc", "TEXT", true, 0),
];
const ALBUM: &[Column] = &[
    ("account_scope", "TEXT", true, 1),
    ("source_key", "TEXT", true, 2),
    ("directory_key", "TEXT", true, 3),
    ("album_id", "TEXT", true, 0),
];
const REPAIR: &[Column] = &[
    ("account_scope", "TEXT", true, 1),
    ("source_key", "TEXT", true, 2),
    ("relative_path_key", "TEXT", true, 3),
    ("repair_json", "TEXT", true, 0),
];

// Pinned by the native storage review in tools/rust-qa/storage/inputs.json.
const SQLITE_SOURCE_ID: &str =
    "2026-10-16 14:45:20 555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76";

pub(super) fn check_sqlite_build(database: &Connection) -> Result<(), SnapshotError> {
    let qualified: bool = database.query_one(
        "SELECT sqlite_source_id() = ?1
            AND sqlite_compileoption_used('OMIT_LOAD_EXTENSION')
            AND sqlite_compileoption_used('ENABLE_DBPAGE_VTAB')
            AND NOT sqlite_compileoption_used('ENABLE_LOAD_EXTENSION')",
        [SQLITE_SOURCE_ID],
        |row| row.get(0),
    )?;
    if !qualified || !database.db_config(rusqlite::config::DbConfig::SQLITE_DBCONFIG_DEFENSIVE)? {
        return Err(SnapshotError::UnqualifiedBuild);
    }
    Ok(())
}

pub(super) fn check_history_tables(database: &Connection) -> Result<bool, SnapshotError> {
    if !check_table(database, "sync_entries", ENTRY)? {
        return Err(SnapshotError::UnsupportedSchema);
    }
    check_table(database, "sync_account_status", ACCOUNT)
}

pub(super) fn check_owned_albums(database: &Connection) -> Result<bool, SnapshotError> {
    check_table(database, "owned_albums", ALBUM)
}

pub(super) fn check_timestamp_repairs(database: &Connection) -> Result<bool, SnapshotError> {
    check_table(database, "sync_timestamp_repairs", REPAIR)
}

pub(super) fn has_repair_constraints(db: &Connection) -> rusqlite::Result<bool> {
    for table in ["sync_entries", "sync_timestamp_repairs"] {
        let valid: bool = db.query_one(
            "WITH keys AS (
                 SELECT i.origin, i.partial, group_concat(x.name, ',' ORDER BY x.seqno) AS cols,
                        min(x.coll='BINARY' AND x.desc=0 AND x.cid>=0) AS binary_columns
                 FROM pragma_index_list(?1,'main') AS i
                 JOIN pragma_index_xinfo(i.name,'main') AS x ON x.key
                 WHERE i.[unique] GROUP BY i.name
             )
             SELECT count(*)=1 AND count(*) FILTER (WHERE origin='pk' AND NOT partial
                        AND binary_columns AND cols='account_scope,source_key,relative_path_key')=1
               AND NOT EXISTS (SELECT 1 FROM main.sqlite_schema WHERE type='trigger' AND tbl_name=?1 COLLATE NOCASE)
               AND NOT EXISTS (SELECT 1 FROM temp.sqlite_schema WHERE type='trigger' AND tbl_name=?1 COLLATE NOCASE)
               AND NOT EXISTS (SELECT 1 FROM pragma_table_list AS t
                               JOIN pragma_foreign_key_list(t.name,'main') AS f
                               WHERE t.schema='main' AND t.type='table'
                                 AND (f.[table]=?1 COLLATE NOCASE OR t.name=?1 COLLATE NOCASE))
             FROM keys",
            [table], |r| r.get(0),
        )?;
        if !valid {
            return Ok(false);
        }
    }
    Ok(true)
}

fn check_table(
    database: &Connection,
    name: &str,
    expected: &[Column],
) -> Result<bool, SnapshotError> {
    let ordinary: Option<bool> = database
        .query_row(
            "SELECT type = 'table' AND wr = 0 FROM pragma_table_list(?1)
         WHERE schema = 'main' AND name = ?1 COLLATE NOCASE",
            [name],
            |row| row.get(0),
        )
        .optional()?;
    match ordinary {
        None => return Ok(false),
        Some(false) => return Err(SnapshotError::UnsupportedSchema),
        Some(true) => (),
    }
    let mut statement = database.prepare(
        "SELECT name, type, [notnull], pk, hidden FROM pragma_table_xinfo(?1, 'main') ORDER BY cid",
    )?;
    let mut rows = statement.query([name])?;
    for &(name, ty, not_null, key) in expected {
        let row = rows.next()?.ok_or(SnapshotError::UnsupportedSchema)?;
        if row.get::<_, String>(0)? != name
            || row.get::<_, String>(1)? != ty
            || row.get::<_, bool>(2)? != not_null
            || row.get::<_, i64>(3)? != key
            || row.get::<_, i64>(4)? != 0
        {
            return Err(SnapshotError::UnsupportedSchema);
        }
    }
    if rows.next()?.is_some() {
        return Err(SnapshotError::UnsupportedSchema);
    }
    Ok(true)
}
