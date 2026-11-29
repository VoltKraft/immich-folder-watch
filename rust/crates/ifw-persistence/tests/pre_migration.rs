use ifw_persistence::{
    SnapshotError,
    backup::{BackupError, PinnedBackup},
    pre_migration::{ExistingLayout, PreMigrationBackup},
};
use rusqlite::{Connection, OpenFlags, types::Value};
use std::{
    collections::BTreeMap,
    fs,
    io::ErrorKind,
    path::{Path, PathBuf},
    sync::atomic::{AtomicUsize, Ordering},
};

const CORPORA: [(&str, &str, &str); 4] = [
    (
        "linux-sensitive",
        include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql"),
        include_str!(
            "../../../tests/fixtures/legacy/linux/sqlite/sensitive.legacy-schema-cases.json"
        ),
    ),
    (
        "linux-insensitive",
        include_str!("../../../tests/fixtures/legacy/linux/sqlite/insensitive.sql"),
        include_str!(
            "../../../tests/fixtures/legacy/linux/sqlite/insensitive.legacy-schema-cases.json"
        ),
    ),
    (
        "windows-sensitive",
        include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql"),
        include_str!(
            "../../../tests/fixtures/legacy/windows/sqlite/sensitive.legacy-schema-cases.json"
        ),
    ),
    (
        "windows-insensitive",
        include_str!("../../../tests/fixtures/legacy/windows/sqlite/insensitive.sql"),
        include_str!(
            "../../../tests/fixtures/legacy/windows/sqlite/insensitive.legacy-schema-cases.json"
        ),
    ),
];
const TABLES: [&str; 4] = [
    "sync_entries",
    "sync_account_status",
    "owned_albums",
    "sync_timestamp_repairs",
];

struct Private(PathBuf);
impl Private {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        loop {
            let path = std::env::temp_dir().join(format!(
                "ifw-pre-migration-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            #[cfg(unix)]
            let create = {
                use std::os::unix::fs::DirBuilderExt;
                fs::DirBuilder::new().mode(0o700).create(&path)
            };
            #[cfg(windows)]
            let create = fs::create_dir(&path);
            match create {
                Ok(()) => return Self(path),
                Err(e) if e.kind() == ErrorKind::AlreadyExists => continue,
                Err(e) => panic!("could not create fixture: {e}"),
            }
        }
    }
    fn path(&self) -> PathBuf {
        self.0.join("source.db")
    }
    fn initialize(&self, sql: &str) -> Connection {
        let db = Connection::open(self.path()).unwrap();
        db.execute_batch(sql).unwrap();
        db
    }
}
impl Drop for Private {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

fn read(db: &Connection, sql: &str) -> Vec<Vec<Value>> {
    let mut statement = db.prepare(sql).unwrap();
    let count = statement.column_count();
    statement
        .query_map([], |row| (0..count).map(|n| row.get(n)).collect())
        .unwrap()
        .collect::<Result<_, _>>()
        .unwrap()
}
#[derive(PartialEq, Debug)]
struct State {
    version: i64,
    catalog: Vec<Vec<Value>>,
    tables: BTreeMap<String, Vec<Vec<Value>>>,
}
impl State {
    fn read(db: &Connection) -> Self {
        let mut tables = BTreeMap::new();
        for table in TABLES {
            if db
                .query_one(
                    "SELECT count(*) FROM main.sqlite_schema WHERE type='table' AND name=?1",
                    [table],
                    |r| r.get::<_, i64>(0),
                )
                .unwrap()
                == 1
            {
                tables.insert(
                    table.into(),
                    read(
                        db,
                        &format!("SELECT _rowid_,* FROM main.{table} ORDER BY _rowid_"),
                    ),
                );
            }
        }
        Self {
            version: db
                .query_one("PRAGMA main.user_version", [], |r| r.get(0))
                .unwrap(),
            catalog: read(
                db,
                "SELECT type,name,tbl_name,sql FROM main.sqlite_schema ORDER BY name",
            ),
            tables,
        }
    }
    fn backup(path: &Path) -> Self {
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        Self::read(&db)
    }
}

#[test]
fn preserves_each_native_oracle_version_and_optional_table_combination() {
    for (label, sql, specs) in CORPORA {
        let matrix: Vec<serde_json::Value> = serde_json::from_str(specs).unwrap();
        assert_eq!(matrix.len(), 16);
        for case in matrix {
            let private = Private::new();
            let source = private.initialize(sql);
            let version = case["UserVersion"].as_i64().unwrap();
            let removed: Vec<_> = case["RemovedTables"]
                .as_array()
                .unwrap()
                .iter()
                .map(|s| s.as_str().unwrap())
                .collect();
            for table in &removed {
                assert!(TABLES[1..].contains(table));
                source
                    .execute_batch(&format!("DROP TABLE main.{table}"))
                    .unwrap();
            }
            source.pragma_update(None, "user_version", version).unwrap();
            let expected = State::read(&source);
            drop(source);
            let original = fs::read(private.path()).unwrap();
            if version == 0 {
                assert!(matches!(
                    PinnedBackup::open_rollback(&private.path()),
                    Err(BackupError::Source(SnapshotError::UnsupportedVersion(0)))
                ));
            }
            let pin = PreMigrationBackup::open_rollback(&private.path()).unwrap();
            assert_eq!(
                pin.layout(),
                ExistingLayout {
                    user_version: version,
                    has_account_status: !removed.contains(&"sync_account_status"),
                    has_owned_albums: !removed.contains(&"owned_albums"),
                    has_timestamp_repairs: !removed.contains(&"sync_timestamp_repairs")
                }
            );
            let output = pin.save(&private.0, 1).unwrap();
            assert_eq!(State::backup(&output), expected, "{label}/{}", case["Name"]);
            assert_eq!(fs::read(private.path()).unwrap(), original);
            assert_eq!(fs::read_dir(output.parent().unwrap()).unwrap().count(), 1);
        }
    }
}

#[test]
fn rejects_unknown_or_damaged_database_before_reserving_any_output() {
    for (mutation, expected) in [
        (
            "PRAGMA user_version=2",
            SnapshotError::UnsupportedVersion(2),
        ),
        (
            "PRAGMA user_version=-1",
            SnapshotError::UnsupportedVersion(-1),
        ),
        (
            "PRAGMA application_id=119",
            SnapshotError::UnsupportedSchema,
        ),
        ("DROP TABLE sync_entries", SnapshotError::UnsupportedSchema),
        (
            "CREATE TABLE legacy_marker(value TEXT)",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "CREATE TRIGGER observe_update AFTER UPDATE ON sync_entries BEGIN SELECT 1; END",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "DROP INDEX ix_sync_entries_asset_id",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "DROP INDEX ix_sync_entries_asset_id; CREATE INDEX ix_sync_entries_asset_id ON sync_entries(account_scope)",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "DROP TABLE owned_albums; CREATE TABLE owned_albums(account_scope TEXT NOT NULL,source_key TEXT NOT NULL,directory_key TEXT NOT NULL,album_id TEXT NOT NULL,PRIMARY KEY(account_scope,source_key,directory_key))",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "DROP TABLE sync_account_status; CREATE VIEW sync_account_status AS SELECT * FROM sync_entries",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET file_size=-5; PRAGMA ignore_check_constraints=OFF",
            SnapshotError::InvalidValue("SQLite integrity"),
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET direction=8; PRAGMA ignore_check_constraints=OFF",
            SnapshotError::InvalidValue("SQLite integrity"),
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET status=5; PRAGMA ignore_check_constraints=OFF",
            SnapshotError::InvalidValue("SQLite integrity"),
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET tombstone_expires_at_utc='2024-01-02T03:04:05.0000000+00:00' WHERE status=0; PRAGMA ignore_check_constraints=OFF",
            SnapshotError::InvalidValue("SQLite integrity"),
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET tombstone_expires_at_utc=NULL WHERE status=1; PRAGMA ignore_check_constraints=OFF",
            SnapshotError::InvalidValue("SQLite integrity"),
        ),
    ] {
        let private = Private::new();
        let source = private.initialize(CORPORA[0].1);
        source.execute_batch("PRAGMA user_version=0").unwrap();
        source.execute_batch(mutation).unwrap();
        drop(source);
        let original = fs::read(private.path()).unwrap();
        let result = PreMigrationBackup::open_rollback(&private.path())
            .and_then(|pin| pin.save(&private.0, 1));
        assert_eq!(result, Err(BackupError::Source(expected)), "{mutation}");
        assert_eq!(fs::read(private.path()).unwrap(), original);
        assert_eq!(fs::read_dir(&private.0).unwrap().count(), 1);
    }
    let private = Private::new();
    drop(private.initialize("CREATE TABLE legacy_marker(value TEXT); PRAGMA user_version=0"));
    assert!(matches!(
        PreMigrationBackup::open_rollback(&private.path()),
        Err(BackupError::Source(SnapshotError::UnsupportedSchema))
    ));
}

#[test]
fn wal_only_version_and_later_ddl_do_not_change_a_pinned_backup() {
    let private = Private::new();
    let writer = private.initialize(CORPORA[1].1);
    let mode: String = writer
        .query_one("PRAGMA journal_mode=WAL", [], |r| r.get(0))
        .unwrap();
    assert_eq!(mode, "wal");
    writer.execute_batch("PRAGMA wal_autocheckpoint=0; BEGIN IMMEDIATE; PRAGMA user_version=0; DROP TABLE owned_albums;
        UPDATE sync_entries SET _rowid_=-90 WHERE asset_id='asset-upload'; UPDATE sync_timestamp_repairs SET _rowid_=87; COMMIT").unwrap();
    let expected = State::read(&writer);
    let pin = PreMigrationBackup::open(&private.path()).unwrap();
    assert_eq!(pin.layout().user_version, 0);
    assert!(!pin.layout().has_owned_albums);
    writer
        .execute_batch(
            "BEGIN IMMEDIATE; PRAGMA user_version=99; DROP TABLE sync_timestamp_repairs;
        UPDATE sync_entries SET file_size=file_size+1; COMMIT",
        )
        .unwrap();
    let result = PreMigrationBackup::open(&private.path()).and_then(|pin| pin.save(&private.0, 99));
    assert_eq!(
        result,
        Err(BackupError::Source(SnapshotError::UnsupportedVersion(99)))
    );
    assert!(!private.0.join("ifw-backup-0000000000000063").exists());
    let output = pin.save(&private.0, 2).unwrap();
    assert_eq!(State::backup(&output), expected);
    assert_eq!(State::read(&writer).version, 99);
}

#[test]
fn checks_catalog_field_sizes_in_the_database_encoding() {
    for encoding in ["UTF-8", "UTF-16le", "UTF-16be"] {
        let private = Private::new();
        let db = private.initialize(&format!("PRAGMA encoding='{encoding}'"));
        db.execute_batch(&CORPORA[0].1.replace('\n', "\r\n"))
            .unwrap();
        assert!(PreMigrationBackup::open_rollback(&private.path()).is_ok());
        db.execute_batch(&format!(
            "DROP INDEX ix_sync_entries_asset_id;
             CREATE INDEX ix_sync_entries_asset_id ON sync_entries
             (account_scope, asset_id /* {} */) WHERE asset_id IS NOT NULL",
            "x".repeat(8192),
        ))
        .unwrap();
        drop(db);
        let original = fs::read(private.path()).unwrap();
        assert!(matches!(
            PreMigrationBackup::open_rollback(&private.path()),
            Err(BackupError::Source(SnapshotError::UnsupportedSchema))
        ));
        assert_eq!(fs::read(private.path()).unwrap(), original);
    }
}

#[test]
fn admits_csharp_crlf_definitions_and_preserves_the_original_catalog_text() {
    let private = Private::new();
    let sql = CORPORA[2].1.replace("\r\n", "\n").replace('\n', "\r\n");
    let source = private.initialize(&sql);
    let definition: String = source
        .query_one(
            "SELECT sql FROM sqlite_schema WHERE name='sync_entries'",
            [],
            |row| row.get(0),
        )
        .unwrap();
    assert!(definition.contains("\r\n"));
    let before = State::read(&source);
    drop(source);
    let backup = PreMigrationBackup::open_rollback(&private.path())
        .unwrap()
        .save(&private.0, 3)
        .unwrap();
    assert_eq!(State::backup(&backup), before);
}
