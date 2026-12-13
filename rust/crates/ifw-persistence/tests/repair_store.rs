use ifw_legacy::casing::ReferenceCaseMap;
use ifw_legacy::timestamp::LocalClockTicks;
use ifw_persistence::SnapshotError;
use ifw_persistence::repair_json::{RawRepair, decode_repair};
use ifw_persistence::repair_model::ValidatedRepair;
use ifw_persistence::repair_store::{RepairError, RepairPaths, RepairStore};
use rusqlite::{Connection, OpenFlags, params, types::Value};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

#[cfg(windows)]
const FIXTURE: &str = include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql");
#[cfg(unix)]
const FIXTURE: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");

fn offset(_: LocalClockTicks) -> Option<i16> {
    panic!("fixture timestamps already have an explicit offset")
}

fn fixture() -> Connection {
    let db = Connection::open_in_memory().unwrap();
    db.execute_batch(FIXTURE).unwrap();
    db
}

fn raw_repair(db: &Connection) -> RawRepair {
    let text: String = db
        .query_one(
            "SELECT repair_json FROM main.sync_timestamp_repairs",
            [],
            |row| row.get(0),
        )
        .unwrap();
    decode_repair(&text, offset).unwrap()
}

type Rows = Vec<Vec<Value>>;

#[derive(Debug, PartialEq, Clone)]
struct SavedState {
    entries: Rows,
    pending: Rows,
    albums: Rows,
    accounts: Rows,
}

impl SavedState {
    fn read(db: &Connection) -> Self {
        fn rows(db: &Connection, table: &str) -> Rows {
            let mut select = db
                .prepare(&format!(
                    "SELECT _rowid_,* FROM main.{table} ORDER BY _rowid_"
                ))
                .unwrap();
            let count = select.column_count();
            select
                .query_map([], |row| (0..count).map(|i| row.get(i)).collect())
                .unwrap()
                .collect::<rusqlite::Result<_>>()
                .unwrap()
        }
        Self {
            entries: rows(db, "sync_entries"),
            pending: rows(db, "sync_timestamp_repairs"),
            albums: rows(db, "owned_albums"),
            accounts: rows(db, "sync_account_status"),
        }
    }
}

struct PrivateDatabase(PathBuf);

impl PrivateDatabase {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        loop {
            let path = std::env::temp_dir().join(format!(
                "ifw-repair-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            match fs::create_dir(&path) {
                Ok(()) => return Self(path),
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => continue,
                Err(e) => panic!("could not create private fixture: {e}"),
            }
        }
    }

    fn connect(&self, flags: OpenFlags) -> Connection {
        Connection::open_with_flags(self.0.join("fixture.db"), flags).unwrap()
    }
}

impl Drop for PrivateDatabase {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn busy_at_commit_rolls_back_mapping_and_journal_then_retry_commits_both() {
    let private = PrivateDatabase::new();
    let mut writer =
        private.connect(OpenFlags::SQLITE_OPEN_CREATE | OpenFlags::SQLITE_OPEN_READ_WRITE);
    let mode: String = writer
        .query_one("PRAGMA journal_mode=DELETE", [], |row| row.get(0))
        .unwrap();
    assert_eq!(mode, "delete");
    writer.busy_timeout(Duration::ZERO).unwrap();
    writer.execute_batch(FIXTURE).unwrap();
    writer
        .execute_batch(
            "UPDATE sync_entries SET rowid=-17 WHERE asset_id='asset-upload';
        UPDATE sync_timestamp_repairs SET rowid=27, repair_json=char(10) || repair_json || ' ';",
        )
        .unwrap();
    let repair = ValidatedRepair::from_raw(raw_repair(&writer), &private.0).unwrap();
    let updated = repair
        .original_entry()
        .with_last_write_time_utc(repair.last_write_time_utc());

    let reader = private.connect(OpenFlags::SQLITE_OPEN_READ_ONLY);
    reader.execute_batch("BEGIN").unwrap();
    let before = SavedState::read(&reader);
    assert_eq!(before.entries[0][0], Value::Integer(-17));
    assert_eq!(before.pending[0][0], Value::Integer(27));
    let changes = writer.total_changes();
    let result = RepairStore::new(&mut writer, &private.0, RepairPaths::Sensitive)
        .unwrap()
        .complete(&repair, Some(&updated), offset);
    assert!(matches!(result, Err(RepairError::Busy)), "{result:?}");
    // total_changes counts the successful UPDATE and DELETE even when COMMIT
    // fails and the transaction is rolled back. A busy BEGIN would change zero.
    assert_eq!(writer.total_changes() - changes, 2);
    assert!(writer.is_autocommit());
    assert_eq!(SavedState::read(&writer), before);
    assert_eq!(SavedState::read(&reader), before);
    reader.execute_batch("COMMIT").unwrap();

    let mut expected = before;
    expected.entries[0][9] = Value::Text(repair.last_write_time_utc().format_sql());
    expected.pending.clear();
    let mut store = RepairStore::new(&mut writer, &private.0, RepairPaths::Sensitive).unwrap();
    store.complete(&repair, Some(&updated), offset).unwrap();
    store.complete(&repair, Some(&updated), offset).unwrap();
    assert_eq!(writer.total_changes() - changes, 4);
    assert_eq!(SavedState::read(&reader), expected);
}

#[test]
fn wal_reader_keeps_its_original_repair_and_mapping_until_both_writes_commit() {
    let private = PrivateDatabase::new();
    let mut writer =
        private.connect(OpenFlags::SQLITE_OPEN_CREATE | OpenFlags::SQLITE_OPEN_READ_WRITE);
    let mode: String = writer
        .query_one("PRAGMA journal_mode=WAL", [], |row| row.get(0))
        .unwrap();
    assert_eq!(mode, "wal");
    writer
        .execute_batch("PRAGMA main.synchronous=FULL")
        .unwrap();
    writer.busy_timeout(Duration::ZERO).unwrap();
    writer.execute_batch(FIXTURE).unwrap();
    let repair = ValidatedRepair::from_raw(raw_repair(&writer), &private.0).unwrap();
    let updated = repair
        .original_entry()
        .with_last_write_time_utc(repair.last_write_time_utc());

    let reader = private.connect(OpenFlags::SQLITE_OPEN_READ_ONLY);
    reader.execute_batch("BEGIN").unwrap();
    let before = SavedState::read(&reader);
    RepairStore::new(&mut writer, &private.0, RepairPaths::Sensitive)
        .unwrap()
        .complete(&repair, Some(&updated), offset)
        .unwrap();
    assert_eq!(SavedState::read(&reader), before);

    let mut after = before;
    let original = after
        .entries
        .iter_mut()
        .find(|row| row[6] == Value::Text("asset-upload".into()))
        .unwrap();
    original[9] = Value::Text(updated.last_write_time_utc().format_sql());
    after.pending.clear();
    assert_eq!(SavedState::read(&writer), after);
    reader.execute_batch("COMMIT").unwrap();
    assert_eq!(SavedState::read(&reader), after);
}

#[test]
fn file_backed_repairs_require_a_durable_journal_and_write_barriers() {
    for (journal, sync, level) in [
        ("off", "FULL", 2),
        ("memory", "FULL", 2),
        ("delete", "OFF", 0),
        ("wal", "NORMAL", 1),
    ] {
        let private = PrivateDatabase::new();
        let mut db =
            private.connect(OpenFlags::SQLITE_OPEN_CREATE | OpenFlags::SQLITE_OPEN_READ_WRITE);
        db.execute_batch(FIXTURE).unwrap();
        let repair = ValidatedRepair::from_raw(raw_repair(&db), &private.0).unwrap();
        let defensive = rusqlite::config::DbConfig::SQLITE_DBCONFIG_DEFENSIVE;
        assert!(db.db_config(defensive).unwrap());
        if journal == "off" {
            // The product build refuses OFF. Also exercise the store against
            // an already-disabled journal on this synthetic connection.
            assert_eq!(
                db.query_one("PRAGMA main.journal_mode=OFF", [], |r| r
                    .get::<_, String>(0))
                    .unwrap(),
                "delete"
            );
            assert!(!db.set_db_config(defensive, false).unwrap());
        }
        let selected: String = db
            .query_one(&format!("PRAGMA main.journal_mode={journal}"), [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(selected, journal);
        if journal == "off" {
            assert!(db.set_db_config(defensive, true).unwrap());
            assert_eq!(
                db.query_one("PRAGMA main.journal_mode", [], |r| r.get::<_, String>(0))
                    .unwrap(),
                "off"
            );
        }
        db.execute_batch(&format!("PRAGMA main.synchronous={sync}"))
            .unwrap();
        assert_eq!(
            db.query_one("PRAGMA main.synchronous", [], |row| row.get::<_, i32>(0))
                .unwrap(),
            level
        );
        let before = SavedState::read(&db);
        let changes = db.total_changes();
        let mut store = RepairStore::new(&mut db, &private.0, RepairPaths::Sensitive).unwrap();
        let result = store.complete(&repair, Some(repair.original_entry()), offset);
        assert!(
            matches!(result, Err(RepairError::UnsafeJournal)),
            "{journal}/{sync}: {result:?}"
        );
        let result = store.save(&repair, offset);
        assert!(
            matches!(result, Err(RepairError::UnsafeJournal)),
            "{journal}/{sync}: {result:?}"
        );
        assert_eq!(db.total_changes(), changes);
        assert!(db.is_autocommit());
        assert_eq!(SavedState::read(&db), before);
    }
}

#[test]
fn unsupported_write_schema_leaves_every_original_row_untouched() {
    let cwd = std::env::temp_dir();
    for (ddl, expected) in [
        (
            "CREATE TRIGGER observe_deletion AFTER DELETE ON sync_timestamp_repairs BEGIN SELECT 1; END",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "CREATE TEMP TRIGGER observe_mapping AFTER UPDATE ON main.sync_entries BEGIN SELECT 1; END",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "CREATE UNIQUE INDEX extra_identity ON sync_entries(account_scope,relative_path,source_path)",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "CREATE TABLE repair_dependent(scope,source,relative, FOREIGN KEY(scope,source,relative) REFERENCES sync_timestamp_repairs(account_scope,source_key,relative_path_key) ON DELETE CASCADE)",
            SnapshotError::UnsupportedSchema,
        ),
        (
            "PRAGMA user_version=99",
            SnapshotError::UnsupportedVersion(99),
        ),
    ] {
        let mut db = fixture();
        let repair = ValidatedRepair::from_raw(raw_repair(&db), &cwd).unwrap();
        db.execute_batch(ddl).unwrap();
        let before = SavedState::read(&db);
        let changes = db.total_changes();
        let mut store = RepairStore::new(&mut db, &cwd, RepairPaths::Sensitive).unwrap();
        let result = store.complete(&repair, Some(repair.original_entry()), offset);
        assert!(
            matches!(&result, Err(RepairError::Schema(actual)) if *actual == expected),
            "{ddl}: {result:?}"
        );
        let result = store.save(&repair, offset);
        assert!(
            matches!(&result, Err(RepairError::Schema(actual)) if *actual == expected),
            "{ddl}: {result:?}"
        );
        assert!(db.is_autocommit());
        assert_eq!(db.total_changes(), changes);
        assert_eq!(SavedState::read(&db), before);
    }
}

fn add_mapping(db: &Connection, repair: &ValidatedRepair, rowid: i64, relative_key: &str) {
    let entry = repair.original_entry();
    db.execute("INSERT INTO main.sync_entries
        (_rowid_,account_scope,source_path,source_key,relative_path,relative_path_key,asset_id,album_name,
         file_size,last_write_time_utc,direction,status,last_synchronized_at_utc,tombstone_expires_at_utc)
        VALUES(?1,?2,?3,?3,?4,?5,?6,?7,?8,?9,?10,?11,?12,NULL)",
        params![rowid, entry.account_scope(), entry.source_path(), entry.relative_path(), relative_key, entry.asset_id(),
        entry.album_name(), entry.file_size(), entry.last_write_time_utc().format_sql(),
        entry.direction() as i64, entry.status() as i64, entry.last_synchronized_at_utc().format_sql()]).unwrap();
}

#[test]
fn reuse_one_proven_physical_key_and_refuse_conflicting_origins() {
    let mut db = fixture();
    let mut raw = raw_repair(&db);
    raw.original_entry.as_mut().unwrap().relative_path = Some("ſ.jpg".to_owned());
    let cwd = Path::new(if cfg!(windows) {
        r"C:\ifw-synthetic"
    } else {
        "/ifw-synthetic"
    });
    let repair = ValidatedRepair::from_raw(raw, cwd).unwrap();
    let unchanged = ReferenceCaseMap::from_reference_pairs(vec![]).unwrap();
    let uppercase = ReferenceCaseMap::from_reference_pairs(vec![('ſ', 'S')]).unwrap();
    let origins = [&unchanged, &uppercase];
    db.execute_batch("DELETE FROM sync_entries; DELETE FROM sync_timestamp_repairs;")
        .unwrap();
    let empty = SavedState::read(&db);
    let result = RepairStore::new(&mut db, cwd, RepairPaths::Insensitive(&origins))
        .unwrap()
        .save(&repair, offset);
    assert!(
        matches!(result, Err(RepairError::UnresolvedKey)),
        "{result:?}"
    );
    assert_eq!(SavedState::read(&db), empty);

    add_mapping(&db, &repair, -7, "S.jpg");
    RepairStore::new(&mut db, cwd, RepairPaths::Insensitive(&origins))
        .unwrap()
        .save(&repair, offset)
        .unwrap();
    let pending = SavedState::read(&db).pending;
    assert_eq!(pending.len(), 1);
    assert_eq!(pending[0][3], Value::Text("S.jpg".to_owned()));

    add_mapping(&db, &repair, 9, "ſ.jpg");
    let ambiguous = SavedState::read(&db);
    let mut store = RepairStore::new(&mut db, cwd, RepairPaths::Insensitive(&origins)).unwrap();
    for updated in [Some(repair.original_entry()), None] {
        let result = store.complete(&repair, updated, offset);
        assert!(
            matches!(result, Err(RepairError::UnresolvedKey)),
            "{result:?}"
        );
    }
    let result = store.save(&repair, offset);
    assert!(
        matches!(result, Err(RepairError::UnresolvedKey)),
        "{result:?}"
    );
    assert_eq!(SavedState::read(&db), ambiguous);
}
