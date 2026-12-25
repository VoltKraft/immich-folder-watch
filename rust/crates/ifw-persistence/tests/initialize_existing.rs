use ifw_persistence::{
    SnapshotError,
    backup::BackupError,
    initialization::{
        Initialization, InitializationError, InitializationFailure, SourceJournal, SourceOutcome,
        initialize_existing,
    },
    pre_migration::ExistingLayout,
};
use rusqlite::{Connection, OpenFlags, types::Value};
use std::{
    collections::BTreeMap,
    fs,
    io::ErrorKind,
    path::{Path, PathBuf},
    sync::atomic::{AtomicUsize, Ordering},
};

const TABLES: [&str; 4] = [
    "sync_entries",
    "owned_albums",
    "sync_timestamp_repairs",
    "sync_account_status",
];
macro_rules! corpus {
    ($platform:literal, $mode:literal) => {
        (
            concat!($platform, "-", $mode),
            include_str!(concat!(
                "../../../tests/fixtures/legacy/",
                $platform,
                "/sqlite/",
                $mode,
                ".sql"
            )),
            include_str!(concat!(
                "../../../tests/fixtures/legacy/",
                $platform,
                "/sqlite/",
                $mode,
                ".legacy-schema-cases.json"
            )),
        )
    };
}
const CORPORA: [(&str, &str, &str); 4] = [
    corpus!("linux", "sensitive"),
    corpus!("linux", "insensitive"),
    corpus!("windows", "sensitive"),
    corpus!("windows", "insensitive"),
];

struct Profile(PathBuf);

impl Profile {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        loop {
            let dir = std::env::temp_dir().join(format!(
                "ifw-initialize-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            #[cfg(unix)]
            let reserved = {
                use std::os::unix::fs::DirBuilderExt;
                fs::DirBuilder::new().mode(0o700).create(&dir)
            };
            #[cfg(windows)]
            let reserved = fs::create_dir(&dir);
            match reserved {
                Ok(()) => return Self(dir),
                Err(error) if error.kind() == ErrorKind::AlreadyExists => continue,
                Err(error) => panic!("private fixture directory: {error}"),
            }
        }
    }

    fn path(&self) -> PathBuf {
        self.0.join("state.db")
    }

    fn open(&self, journal: SourceJournal, sql: &str) -> Connection {
        let db = Connection::open(self.path()).unwrap();
        db.execute_batch(sql).unwrap();
        if matches!(journal, SourceJournal::Wal) {
            let mode: String = db
                .query_one("PRAGMA journal_mode=WAL", [], |r| r.get(0))
                .unwrap();
            assert_eq!(mode, "wal");
            db.execute_batch("PRAGMA wal_autocheckpoint=0; PRAGMA wal_checkpoint(TRUNCATE)")
                .unwrap();
        }
        db
    }

    fn initialize(
        &self,
        journal: SourceJournal,
        sequence: u64,
    ) -> Result<Initialization, InitializationError> {
        initialize_existing(&self.path(), journal, &self.0, sequence)
    }
}

impl Drop for Profile {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

type Rows = Vec<Vec<Value>>;

fn query(db: &Connection, sql: &str) -> Rows {
    let mut stmt = db.prepare(sql).unwrap();
    let n = stmt.column_count();
    stmt.query_map([], |r| (0..n).map(|i| r.get(i)).collect())
        .unwrap()
        .collect::<Result<_, _>>()
        .unwrap()
}

#[derive(Debug, PartialEq)]
struct State {
    version: i64,
    catalog: Vec<(String, String, Option<String>)>,
    tables: BTreeMap<String, Rows>,
}

impl State {
    fn read(db: &Connection) -> Self {
        let mut stmt = db
            .prepare("SELECT type,name,sql FROM main.sqlite_schema ORDER BY type,name")
            .unwrap();
        let catalog: Vec<(String, String, Option<String>)> = stmt
            .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap();
        let mut tables = BTreeMap::new();
        for name in TABLES {
            if catalog
                .iter()
                .any(|(kind, table, _)| kind == "table" && table == name)
            {
                tables.insert(
                    name.to_owned(),
                    query(
                        db,
                        &format!("SELECT _rowid_,* FROM main.{name} ORDER BY _rowid_"),
                    ),
                );
            }
        }
        Self {
            version: db
                .query_one("PRAGMA main.user_version", [], |r| r.get(0))
                .unwrap(),
            catalog,
            tables,
        }
    }

    fn standalone(path: &Path) -> Self {
        assert_eq!(&fs::read(path).unwrap()[18..20], &[1, 1]);
        assert_eq!(fs::read_dir(path.parent().unwrap()).unwrap().count(), 1);
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(
            query(&db, "PRAGMA main.integrity_check"),
            [vec![Value::Text("ok".into())]]
        );
        Self::read(&db)
    }
}

fn matrix_case(label: &str, sql: &str, case: &serde_json::Value, journal: SourceJournal) {
    let profile = Profile::new();
    let db = profile.open(journal, sql);
    let mut expected = State::read(&db);
    let mut layout = ExistingLayout {
        user_version: case["UserVersion"].as_i64().unwrap(),
        has_account_status: true,
        has_owned_albums: true,
        has_timestamp_repairs: true,
    };
    let clock = case["ExpectedLastSuccessfulSyncUtc"].as_str().unwrap();
    for name in case["RemovedTables"].as_array().unwrap() {
        let name = name.as_str().unwrap();
        match name {
            "owned_albums" => layout.has_owned_albums = false,
            "sync_timestamp_repairs" => layout.has_timestamp_repairs = false,
            "sync_account_status" => layout.has_account_status = false,
            _ => panic!("unknown C# fixture table: {name}"),
        }
        db.execute_batch(&format!("DROP TABLE main.{name}"))
            .unwrap();
        if name == "sync_account_status" {
            // The C# store inserts the control account at rowid 1 and the primary
            // at rowid 2. Only the primary clock differs when it backfills history.
            let clocks = expected.tables.get_mut(name).unwrap();
            assert_eq!(clocks.len(), 2);
            assert_eq!(clocks[0][0], Value::Integer(1));
            assert_eq!(clocks[1][0], Value::Integer(2));
            clocks[1][2] = Value::Text(clock.into());
        } else {
            expected.tables.get_mut(name).unwrap().clear();
        }
    }
    assert_eq!(
        expected.tables["sync_account_status"][1][2],
        Value::Text(clock.into())
    );
    db.pragma_update(None, "user_version", layout.user_version)
        .unwrap();
    let original = State::read(&db);
    let first = profile.initialize(journal, 1).unwrap();
    assert_eq!(first.previous, layout);
    assert_eq!(
        State::standalone(&first.backup_path),
        original,
        "{label}/{}",
        case["Name"]
    );
    let sealed = fs::read(&first.backup_path).unwrap();
    let actual = State::read(&db);
    assert_eq!(
        actual.version,
        case["ExpectedAfterInitializationVersion"].as_i64().unwrap()
    );
    assert_eq!(actual, expected, "{label}/{}", case["Name"]);

    assert_eq!(case["ReopeningDoesNotBackfillAgain"].as_bool(), Some(true));
    let changed = db
        .execute(
            "UPDATE sync_entries SET last_synchronized_at_utc='2025-02-28T03:04:05.1234567+00:00'
        WHERE relative_path='download.bin'",
            [],
        )
        .unwrap();
    assert_eq!(changed, 1);
    let reopened = State::read(&db);
    assert_eq!(
        reopened.tables["sync_account_status"],
        expected.tables["sync_account_status"]
    );
    let second = profile.initialize(journal, 2).unwrap();
    assert_eq!(
        second.previous,
        ExistingLayout {
            user_version: 1,
            has_account_status: true,
            has_owned_albums: true,
            has_timestamp_repairs: true,
        }
    );
    assert_eq!(State::standalone(&second.backup_path), reopened);
    assert_eq!(State::read(&db), reopened);
    assert_eq!(fs::read(first.backup_path).unwrap(), sealed);
}

#[test]
fn initializes_all_64_csharp_layouts_in_rollback_and_wal_without_replaying_history() {
    for (label, input, cases) in CORPORA {
        let sql = input.replace("\r\n", "\n");
        let sql = if label.starts_with("windows") {
            sql.replace('\n', "\r\n")
        } else {
            sql
        };
        let matrix: Vec<serde_json::Value> = serde_json::from_str(cases).unwrap();
        assert_eq!(matrix.len(), 16);
        for case in &matrix {
            for mode in [SourceJournal::Rollback, SourceJournal::Wal] {
                matrix_case(label, &sql, case, mode);
            }
        }
    }
}

#[test]
fn preserves_negative_rowids_nulls_and_existing_empty_history() {
    let profile = Profile::new();
    let db = profile.open(SourceJournal::Rollback, CORPORA[0].1);
    db.execute_batch(
        "UPDATE sync_entries SET _rowid_ = -17 WHERE status=1;
        UPDATE sync_timestamp_repairs SET _rowid_=-43;
        DELETE FROM sync_account_status; PRAGMA user_version=0",
    )
    .unwrap();
    let before = State::read(&db);
    assert_eq!(
        query(
            &db,
            "SELECT _rowid_,asset_id FROM sync_entries WHERE status=1"
        ),
        [vec![Value::Integer(-17), Value::Null]]
    );
    assert_eq!(
        query(&db, "SELECT _rowid_ FROM sync_timestamp_repairs"),
        [vec![Value::Integer(-43)]]
    );
    let init = profile.initialize(SourceJournal::Rollback, 1).unwrap();
    assert_eq!(State::standalone(&init.backup_path), before);
    assert_eq!(State::read(&db).tables, before.tables);

    db.execute_batch(
        "DROP TABLE sync_account_status;
        UPDATE sync_entries SET account_scope='only-tombstones' WHERE status=1",
    )
    .unwrap();
    let before_backfill = State::read(&db);
    let init = profile.initialize(SourceJournal::Rollback, 2).unwrap();
    assert_eq!(State::standalone(&init.backup_path), before_backfill);
    assert_eq!(
        query(&db, "SELECT count(*) FROM sync_account_status"),
        [vec![Value::Integer(2)]]
    );
    assert!(
        query(
            &db,
            "SELECT * FROM sync_account_status WHERE account_scope='only-tombstones'"
        )
        .is_empty()
    );
}

#[test]
fn competing_writer_blocks_backup_and_initialization_until_retry() {
    for mode in [SourceJournal::Rollback, SourceJournal::Wal] {
        let profile = Profile::new();
        let competing = profile.open(mode, CORPORA[0].1);
        competing
            .execute_batch("DROP TABLE sync_account_status; PRAGMA user_version=0; BEGIN IMMEDIATE")
            .unwrap();
        let before = State::read(&competing);
        let err = profile.initialize(mode, 1).unwrap_err();
        assert_eq!(err.cause, InitializationFailure::Busy);
        assert_eq!(err.outcome, SourceOutcome::Unchanged);
        assert!(err.backup_path.is_none());
        assert!(!profile.0.join("ifw-backup-0000000000000001").exists());
        assert_eq!(State::read(&competing), before);
        competing.execute_batch("ROLLBACK").unwrap();
        let saved = profile.initialize(mode, 1).unwrap();
        assert_eq!(State::standalone(&saved.backup_path), before);
    }
}

#[test]
fn shared_reader_blocks_commit_after_backup_and_rollback_restores_every_table() {
    let profile = Profile::new();
    let reader = profile.open(SourceJournal::Rollback, CORPORA[0].1);
    reader
        .execute_batch(
            "DROP TABLE owned_albums; DROP TABLE sync_account_status;
        DROP TABLE sync_timestamp_repairs; PRAGMA user_version=0; BEGIN DEFERRED",
        )
        .unwrap();
    let before = State::read(&reader);
    let failure = profile.initialize(SourceJournal::Rollback, 1).unwrap_err();
    assert_eq!(failure.cause, InitializationFailure::Busy);
    assert_eq!(failure.outcome, SourceOutcome::RolledBack);
    reader.execute_batch("ROLLBACK").unwrap();
    assert_eq!(State::read(&reader), before);
    let saved = failure
        .backup_path
        .expect("the original generation was sealed before COMMIT");
    assert_eq!(State::standalone(&saved), before);
    let original = fs::read(&saved).unwrap();
    let retry = profile.initialize(SourceJournal::Rollback, 2).unwrap();
    assert_eq!(State::standalone(&retry.backup_path), before);
    assert_eq!(State::read(&reader).tables.len(), 4);
    assert_eq!(fs::read(saved).unwrap(), original);
}

#[test]
fn unsupported_versions_and_backup_collisions_preserve_original_state_and_generation() {
    for mode in [SourceJournal::Rollback, SourceJournal::Wal] {
        let profile = Profile::new();
        let db = profile.open(mode, CORPORA[0].1);
        db.execute_batch("PRAGMA user_version=99").unwrap();
        if matches!(mode, SourceJournal::Wal) {
            assert!(fs::metadata(profile.0.join("state.db-wal")).unwrap().len() > 32);
        }
        let future = State::read(&db);
        let err = profile.initialize(mode, 1).unwrap_err();
        assert_eq!(
            err.cause,
            InitializationFailure::Source(SnapshotError::UnsupportedVersion(99))
        );
        assert_eq!(err.outcome, SourceOutcome::Unchanged);
        assert!(err.backup_path.is_none());
        assert_eq!(State::read(&db), future);
        assert!(!profile.0.join("ifw-backup-0000000000000001").exists());

        db.execute_batch("PRAGMA user_version=0; DROP TABLE sync_account_status")
            .unwrap();
        let original = State::read(&db);
        let occupied = profile.0.join("ifw-backup-0000000000000001");
        fs::create_dir(&occupied).unwrap();
        let marker = occupied.join("snapshot.db");
        fs::write(&marker, b"already reserved").unwrap();
        let err = profile.initialize(mode, 1).unwrap_err();
        assert_eq!(
            err.cause,
            InitializationFailure::Backup(BackupError::Collision)
        );
        assert_eq!(err.outcome, SourceOutcome::RolledBack);
        assert!(err.backup_path.is_none());
        assert_eq!(State::read(&db), original);
        assert_eq!(fs::read(marker).unwrap(), b"already reserved");
    }
}

#[test]
fn unadmitted_rollback_journal_and_missing_source_are_left_untouched() {
    let profile = Profile::new();
    let missing = profile.initialize(SourceJournal::Rollback, 1).unwrap_err();
    assert_eq!(missing.outcome, SourceOutcome::Unchanged);
    assert!(missing.backup_path.is_none());
    assert!(fs::read_dir(&profile.0).unwrap().next().is_none());

    let db = profile.open(SourceJournal::Rollback, CORPORA[0].1);
    db.execute_batch("DROP TABLE sync_account_status; PRAGMA user_version=0")
        .unwrap();
    drop(db);
    let database = fs::read(profile.path()).unwrap();
    let journal = profile.0.join("state.db-journal");
    fs::write(&journal, b"unadmitted rollback journal").unwrap();
    let err = profile.initialize(SourceJournal::Rollback, 2).unwrap_err();
    assert_eq!(err.cause, InitializationFailure::UnsafeJournal);
    assert_eq!(err.outcome, SourceOutcome::Unchanged);
    assert!(err.backup_path.is_none());
    assert_eq!(fs::read(profile.path()).unwrap(), database);
    assert_eq!(fs::read(journal).unwrap(), b"unadmitted rollback journal");
    assert_eq!(fs::read_dir(&profile.0).unwrap().count(), 2);
}
