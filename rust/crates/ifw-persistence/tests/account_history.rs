use ifw_legacy::timestamp::UtcTicks;
use ifw_persistence::{
    SnapshotError,
    account_history::{HistoryError, get_last_successful_sync, record_successful_sync},
    config_file::PrivateProfileWriter,
};
use rusqlite::{Connection, OpenFlags, types::Value};
use std::{
    fs,
    io::ErrorKind,
    path::PathBuf,
    sync::{
        Barrier,
        atomic::{AtomicUsize, Ordering},
    },
    thread,
    time::Duration,
};

#[cfg(unix)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
#[cfg(windows)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql");
const PRIMARY: &str = "29975cc6cf48f8943e4321a7c8cf9e3db160d3f68c7331bda0c2b3650c9beb13";
const CONTROL: &str = "16be13cf5f92d495cd2fabdb5430837edaf35d6a85482e1660dfd969dc3225b9";
const OLD: &str = "2024-02-29T06:04:05.1234567+00:00";
const NEXT: &str = "2024-02-29T06:04:05.1234568+00:00";
const MAX: &str = "9999-12-31T23:59:59.9999999+00:00";

struct Profile(PathBuf);

impl Profile {
    fn new() -> Self {
        Self::with_encoding("UTF-8")
    }

    fn with_encoding(encoding: &str) -> Self {
        static NEXT_DIR: AtomicUsize = AtomicUsize::new(0);
        loop {
            let dir = std::env::temp_dir().join(format!(
                "ifw-history-{}-{}",
                std::process::id(),
                NEXT_DIR.fetch_add(1, Ordering::Relaxed)
            ));
            #[cfg(unix)]
            let reserved = {
                use std::os::unix::fs::DirBuilderExt;
                fs::DirBuilder::new().mode(0o700).create(&dir)
            };
            #[cfg(windows)]
            let reserved = fs::create_dir(&dir);
            match reserved {
                Ok(()) => {
                    let profile = Self(dir);
                    let db = Connection::open(profile.0.join("state.db")).unwrap();
                    db.pragma_update(None, "encoding", encoding).unwrap();
                    db.execute_batch(SQL).unwrap();
                    return profile;
                }
                Err(e) if e.kind() == ErrorKind::AlreadyExists => continue,
                Err(e) => panic!("synthetic profile: {e}"),
            }
        }
    }

    fn connection(&self) -> Connection {
        let db =
            Connection::open_with_flags(self.0.join("state.db"), OpenFlags::SQLITE_OPEN_READ_WRITE)
                .unwrap();
        db.execute_batch("PRAGMA synchronous=FULL").unwrap();
        db
    }
}

impl Drop for Profile {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

fn ticks(text: &str) -> UtcTicks {
    UtcTicks::parse_sql(text).unwrap()
}

#[test]
fn editor_previews_legacy_history_without_initializing_the_closed_wal() {
    let profile = Profile::new();
    let path = profile.0.join("sync-state.db");
    fs::rename(profile.0.join("state.db"), &path).unwrap();
    let writer = PrivateProfileWriter::acquire(&profile.0).unwrap();
    let projected = "2024-02-29T05:04:05.1234567+00:00";
    for (sql, expected) in [
        ("PRAGMA journal_mode=WAL", Some(OLD)),
        (
            "DROP TABLE sync_timestamp_repairs; DROP TABLE owned_albums",
            Some(OLD),
        ),
        ("PRAGMA user_version=0", Some(OLD)),
        ("DELETE FROM sync_account_status", None),
        ("DROP TABLE sync_account_status", Some(projected)),
        ("PRAGMA user_version=1", Some(projected)),
        ("DELETE FROM sync_entries WHERE status=0", None),
    ] {
        Connection::open(&path).unwrap().execute_batch(sql).unwrap();
        let before = fs::read(&path).unwrap();
        assert_eq!(writer.settings_save_clock(None).unwrap(), None);
        assert_eq!(
            writer.read_profile_clock(PRIMARY).unwrap(),
            expected.map(ticks)
        );
        assert_eq!(
            writer.settings_save_clock(Some(PRIMARY)).unwrap(),
            expected.map(ticks)
        );
        assert_eq!(writer.settings_save_clock(Some("other")).unwrap(), None);
        assert_eq!(fs::read(&path).unwrap(), before);
        for sidecar in ["sync-state.db-wal", "sync-state.db-shm"] {
            assert!(!profile.0.join(sidecar).try_exists().unwrap());
        }
    }
}

#[test]
fn legacy_previews_require_an_admitted_catalog_and_a_valid_projected_clock() {
    for (change, expected) in [
        (
            "CREATE TABLE future_data(x)",
            HistoryError::Source(SnapshotError::UnsupportedSchema),
        ),
        (
            "PRAGMA user_version=99",
            HistoryError::Source(SnapshotError::UnsupportedVersion(99)),
        ),
        (
            "PRAGMA application_id=42",
            HistoryError::Source(SnapshotError::UnsupportedSchema),
        ),
        (
            "UPDATE sync_entries SET last_synchronized_at_utc='invalid' WHERE status=0",
            HistoryError::InvalidTimestamp,
        ),
    ] {
        let profile = Profile::new();
        let path = profile.0.join("sync-state.db");
        fs::rename(profile.0.join("state.db"), &path).unwrap();
        Connection::open(&path)
            .unwrap()
            .execute_batch(&format!(
                "DROP TABLE sync_account_status; PRAGMA user_version=0; {change}"
            ))
            .unwrap();
        let before = fs::read(&path).unwrap();
        let writer = PrivateProfileWriter::acquire(&profile.0).unwrap();
        for error in [
            writer.read_profile_clock(PRIMARY).unwrap_err(),
            writer.settings_save_clock(Some(PRIMARY)).unwrap_err(),
        ] {
            assert_eq!(error.downcast_ref(), Some(&expected));
        }
        assert_eq!(fs::read(path).unwrap(), before);
    }
}

#[test]
fn settings_check_validates_the_selected_account_clock() {
    let profile = Profile::new();
    profile.connection().execute(
        "UPDATE sync_account_status SET last_successful_sync_utc='invalid' WHERE account_scope=?",
        [CONTROL],
    ).unwrap();
    let path = profile.0.join("sync-state.db");
    fs::rename(profile.0.join("state.db"), &path).unwrap();
    let before = fs::read(&path).unwrap();
    let writer = PrivateProfileWriter::acquire(&profile.0).unwrap();
    assert_eq!(
        writer.settings_save_clock(Some(PRIMARY)).unwrap(),
        Some(ticks(OLD))
    );
    let err = writer.settings_save_clock(Some(CONTROL)).unwrap_err();
    assert_eq!(err.downcast_ref(), Some(&HistoryError::InvalidTimestamp));
    assert_eq!(fs::read(path).unwrap(), before);
}

#[test]
fn settings_check_rejects_unknown_objects_even_without_an_account_and_in_committed_wal() {
    for wal in [false, true] {
        let profile = Profile::new();
        let path = profile.0.join("sync-state.db");
        fs::rename(profile.0.join("state.db"), &path).unwrap();
        let db = Connection::open(&path).unwrap();
        if wal {
            db.execute_batch("PRAGMA journal_mode=WAL; PRAGMA wal_autocheckpoint=0")
                .unwrap();
            db.set_db_config(
                rusqlite::config::DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE,
                true,
            )
            .unwrap();
        }
        let main = fs::read(&path).unwrap();
        db.execute_batch("CREATE TABLE future_data(x)").unwrap();
        drop(db);
        let journal = profile.0.join("sync-state.db-wal");
        let before = fs::read(&path).unwrap();
        assert_eq!(main == before, wal);
        let frames = wal.then(|| fs::read(&journal).unwrap());
        let writer = PrivateProfileWriter::acquire(&profile.0).unwrap();
        assert_eq!(
            writer.read_profile_clock(PRIMARY).unwrap(),
            Some(ticks(OLD))
        );
        for scope in [None, Some(PRIMARY)] {
            let err = writer.settings_save_clock(scope).unwrap_err();
            assert_eq!(
                err.downcast_ref(),
                Some(&HistoryError::Source(SnapshotError::UnsupportedSchema))
            );
        }
        assert_eq!(fs::read(&path).unwrap(), before);
        assert_eq!(wal.then(|| fs::read(&journal).unwrap()), frames);
    }
}

fn query(db: &Connection, sql: &str) -> Vec<Vec<Value>> {
    let mut st = db.prepare(sql).unwrap();
    let n = st.column_count();
    st.query_map([], |r| (0..n).map(|i| r.get(i)).collect())
        .unwrap()
        .collect::<rusqlite::Result<_>>()
        .unwrap()
}

fn history(db: &Connection) -> Vec<Vec<Value>> {
    // Hex and storage class also preserve a malformed UTF-8 TEXT value for comparison.
    query(
        db,
        "SELECT rowid,hex(account_scope),typeof(last_successful_sync_utc),
        hex(last_successful_sync_utc) FROM sync_account_status ORDER BY rowid",
    )
}

fn row(db: &Connection, scope: &str) -> (i64, String) {
    db.query_one(
        "SELECT rowid,last_successful_sync_utc FROM main.sync_account_status WHERE account_scope=?",
        [scope],
        |r| Ok((r.get(0)?, r.get(1)?)),
    )
    .unwrap()
}

#[test]
fn exact_account_scopes_and_nonblank_legacy_characters_stay_distinct() {
    let profile = Profile::new();
    let mut db = profile.connection();
    let original = history(&db);
    for blank in ["", " ", "\t\r\n", "\u{85}\u{a0}\u{2003}\u{2028}\u{3000}"] {
        assert_eq!(
            get_last_successful_sync(&mut db, blank),
            Err(HistoryError::InvalidAccount)
        );
        assert_eq!(
            record_successful_sync(&mut db, blank, ticks(NEXT)),
            Err(HistoryError::InvalidAccount)
        );
    }
    assert_eq!(history(&db), original);
    let scopes = [
        "scope", "SCOPE", " scope ", "scope\0x", "scope\0y", "é", "e\u{301}", "\u{200b}",
        "\u{feff}",
    ];
    for (i, scope) in scopes.iter().enumerate() {
        let time = UtcTicks::from_ticks(i as u64).unwrap();
        assert_eq!(get_last_successful_sync(&mut db, scope), Ok(None));
        assert_eq!(record_successful_sync(&mut db, scope, time), Ok(()));
    }
    drop(db);
    let mut db = profile.connection();
    for (i, scope) in scopes.iter().enumerate() {
        let time = UtcTicks::from_ticks(i as u64).unwrap();
        assert_eq!(get_last_successful_sync(&mut db, scope), Ok(Some(time)));
        assert_eq!(
            row(&db, scope).1,
            format!("0001-01-01T00:00:00.{i:07}+00:00")
        );
    }
    assert_eq!(&history(&db)[..original.len()], original);
    assert_eq!(history(&db).len(), original.len() + scopes.len());
}

#[test]
fn older_and_equal_completions_preserve_row_identity_and_single_tick_updates_after_reopen() {
    let profile = Profile::new();
    let mut db = profile.connection();
    db.execute(
        "UPDATE sync_account_status SET rowid=-17 WHERE account_scope=?",
        [PRIMARY],
    )
    .unwrap();
    let control = row(&db, CONTROL);
    assert_eq!(
        get_last_successful_sync(&mut db, PRIMARY),
        Ok(Some(ticks(OLD)))
    );
    for stamp in [NEXT, OLD, NEXT] {
        record_successful_sync(&mut db, PRIMARY, ticks(stamp)).unwrap();
        drop(db);
        db = profile.connection();
        assert_eq!(row(&db, PRIMARY), (-17, NEXT.to_owned()));
        assert_eq!(history(&db).len(), 2);
        assert_eq!(row(&db, CONTROL), control);
    }
    assert_eq!(record_successful_sync(&mut db, PRIMARY, ticks(MAX)), Ok(()));
    db.execute_batch("DELETE FROM sync_entries; DELETE FROM sync_timestamp_repairs")
        .unwrap();
    drop(db);
    let mut db = profile.connection();
    assert_eq!(
        get_last_successful_sync(&mut db, PRIMARY),
        Ok(Some(ticks(MAX)))
    );
    assert_eq!(row(&db, PRIMARY), (-17, MAX.to_owned()));
    assert_eq!(row(&db, CONTROL), control);
}

#[test]
fn concurrent_independent_stores_keep_the_latest_timestamp_in_both_journal_modes() {
    for journal in ["delete", "wal"] {
        let profile = Profile::new();
        let mut observer = profile.connection();
        let selected: String = observer
            .pragma_update_and_check(None, "journal_mode", journal, |r| r.get(0))
            .unwrap();
        assert_eq!(selected, journal);
        let start = Barrier::new(2);
        let first = profile.connection();
        let second = profile.connection();
        thread::scope(|threads| {
            for (mut db, times) in [(first, [NEXT, OLD]), (second, [MAX, NEXT])] {
                let barrier = &start;
                threads.spawn(move || {
                    db.busy_timeout(Duration::from_secs(5)).unwrap();
                    barrier.wait();
                    for time in times {
                        record_successful_sync(&mut db, "new account", ticks(time)).unwrap();
                    }
                });
            }
        });
        assert_eq!(
            get_last_successful_sync(&mut observer, "new account"),
            Ok(Some(ticks(MAX)))
        );
        assert_eq!(history(&observer).len(), 3);
        assert_eq!(row(&observer, "new account").1, MAX);
        assert_eq!(row(&observer, PRIMARY).1, OLD);
    }
}

#[test]
fn busy_commit_rolls_back_the_upsert_and_a_later_write_succeeds() {
    let profile = Profile::new();
    let reader = profile.connection();
    let mut writer = profile.connection();
    writer.busy_timeout(Duration::ZERO).unwrap();
    reader
        .execute_batch("PRAGMA journal_mode=DELETE; BEGIN")
        .unwrap();
    let original = history(&reader);
    let before = writer.total_changes();
    assert_eq!(
        record_successful_sync(&mut writer, PRIMARY, ticks(NEXT)),
        Err(HistoryError::Busy)
    );
    // SQLite counts the UPDATE even when COMMIT fails. A busy BEGIN would never reach it.
    assert_eq!(writer.total_changes() - before, 1);
    assert!(writer.is_autocommit());
    assert_eq!(history(&writer), original);
    reader.execute_batch("ROLLBACK").unwrap();
    record_successful_sync(&mut writer, PRIMARY, ticks(NEXT)).unwrap();
    assert_eq!(row(&reader, PRIMARY), (2, NEXT.to_owned()));
}

#[test]
fn rejected_account_timestamps_remain_physically_unchanged() {
    let profile = Profile::new();
    let mut db = profile.connection();
    for raw in [
        Value::Text("not a timestamp".into()),
        Value::Text("2023-02-29T06:04:05.1234567+00:00".into()),
        Value::Text("2024-02-29T06:04:05.1234567+01:00".into()),
        Value::Text("2024-02-29T06:04:05Z".into()),
        Value::Blob(OLD.as_bytes().to_vec()),
    ] {
        db.execute(
            "UPDATE sync_account_status SET last_successful_sync_utc=? WHERE account_scope=?",
            rusqlite::params![raw, PRIMARY],
        )
        .unwrap();
        malformed(&mut db);
    }
    db.execute("UPDATE sync_account_status SET last_successful_sync_utc=CAST(X'FF' AS TEXT) WHERE account_scope=?",[PRIMARY]).unwrap();
    malformed(&mut db);
}

fn malformed(db: &mut Connection) {
    let before = history(db);
    assert_eq!(
        get_last_successful_sync(db, PRIMARY),
        Err(HistoryError::InvalidTimestamp)
    );
    assert_eq!(
        record_successful_sync(db, PRIMARY, ticks(MAX)),
        Err(HistoryError::InvalidTimestamp)
    );
    assert!(db.is_autocommit());
    assert_eq!(history(db), before);
    assert_eq!(
        get_last_successful_sync(db, CONTROL),
        Ok(Some(ticks("2024-02-29T05:04:05.1234567+00:00")))
    );
}

#[test]
fn unsupported_versions_missing_history_and_incompatible_catalogs_remain_untouched() {
    let cases=[
        ("PRAGMA user_version=0",SnapshotError::UnsupportedVersion(0)),
        ("PRAGMA user_version=42",SnapshotError::UnsupportedVersion(42)),
        ("DROP TABLE sync_account_status",SnapshotError::UnsupportedSchema),
        ("ALTER TABLE sync_account_status RENAME TO old_status;
          CREATE TABLE sync_account_status(account_scope TEXT NOT NULL COLLATE NOCASE PRIMARY KEY,last_successful_sync_utc TEXT NOT NULL);
          INSERT INTO sync_account_status SELECT * FROM old_status; DROP TABLE old_status",SnapshotError::UnsupportedSchema),
        ("CREATE TEMP TRIGGER alter_album AFTER UPDATE ON main.sync_account_status
          BEGIN DELETE FROM owned_albums; END",SnapshotError::UnsupportedSchema),
    ];
    for (change, error) in cases {
        let profile = Profile::new();
        let mut db = profile.connection();
        db.execute_batch(change).unwrap();
        let state = |db: &Connection| {
            let schema = query(
                db,
                "SELECT type,name,sql FROM main.sqlite_schema ORDER BY type,name",
            );
            let accounts = if schema
                .iter()
                .any(|r| r[1] == Value::Text("sync_account_status".into()))
            {
                history(db)
            } else {
                vec![]
            };
            (
                schema,
                accounts,
                query(db, "SELECT rowid,* FROM owned_albums ORDER BY rowid"),
                query(db, "PRAGMA user_version"),
            )
        };
        let before = state(&db);
        let expected = HistoryError::Source(error);
        assert_eq!(
            get_last_successful_sync(&mut db, PRIMARY).unwrap_err(),
            expected
        );
        assert_eq!(
            record_successful_sync(&mut db, PRIMARY, ticks(MAX)).unwrap_err(),
            expected
        );
        assert!(db.is_autocommit());
        assert_eq!(state(&db), before);
    }
}

#[test]
fn honors_read_only_connections_and_leaves_the_callers_active_transaction_intact() {
    let profile = Profile::new();
    let mut db =
        Connection::open_with_flags(profile.0.join("state.db"), OpenFlags::SQLITE_OPEN_READ_ONLY)
            .unwrap();
    assert_eq!(
        get_last_successful_sync(&mut db, PRIMARY),
        Ok(Some(ticks(OLD)))
    );
    assert_eq!(
        record_successful_sync(&mut db, PRIMARY, ticks(NEXT)),
        Err(HistoryError::ReadOnly)
    );
    drop(db);
    let mut db = profile.connection();
    db.execute_batch("BEGIN IMMEDIATE; UPDATE sync_account_status SET rowid=-12 WHERE rowid=2")
        .unwrap();
    assert_eq!(
        get_last_successful_sync(&mut db, PRIMARY),
        Err(HistoryError::TransactionActive)
    );
    assert_eq!(
        record_successful_sync(&mut db, PRIMARY, ticks(NEXT)),
        Err(HistoryError::TransactionActive)
    );
    assert!(!db.is_autocommit());
    assert_eq!(row(&db, PRIMARY), (-12, OLD.to_owned()));
    db.execute_batch("ROLLBACK; PRAGMA read_uncommitted=ON")
        .unwrap();
    assert_eq!(
        get_last_successful_sync(&mut db, PRIMARY),
        Err(HistoryError::UnsafeIsolation)
    );
    assert_eq!(
        record_successful_sync(&mut db, PRIMARY, ticks(NEXT)),
        Err(HistoryError::UnsafeIsolation)
    );
    assert_eq!(row(&db, PRIMARY), (2, OLD.to_owned()));
    db.execute_batch("PRAGMA read_uncommitted=OFF; PRAGMA query_only=ON")
        .unwrap();
    assert_eq!(
        get_last_successful_sync(&mut db, PRIMARY),
        Ok(Some(ticks(OLD)))
    );
    assert_eq!(
        record_successful_sync(&mut db, PRIMARY, ticks(NEXT)),
        Err(HistoryError::ReadOnly)
    );
    db.execute_batch("PRAGMA query_only=OFF; PRAGMA synchronous=OFF")
        .unwrap();
    assert_eq!(
        record_successful_sync(&mut db, PRIMARY, ticks(NEXT)),
        Err(HistoryError::UnsafeJournal)
    );
    assert_eq!(row(&db, PRIMARY), (2, OLD.to_owned()));
}

#[test]
fn oversized_clock_is_refused_before_materialization_during_startup_and_completion() {
    const CHILD: &str = "IFW_CLOCK_HEAP_CHILD";
    if std::env::var_os(CHILD).is_none() {
        // The SQLite heap limit is process-global and can only be lowered.
        let result = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                stringify!(
                    oversized_clock_is_refused_before_materialization_during_startup_and_completion
                ),
                "--nocapture",
            ])
            .env(CHILD, "1")
            .output()
            .unwrap();
        assert!(
            result.status.success(),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        assert!(String::from_utf8_lossy(&result.stdout).contains("oversized clocks preserved"));
        return;
    }
    let cases = ["zeroblob(4194304)", "CAST(zeroblob(4194304) AS TEXT)"].map(|value| {
        let profile=Profile::new();
        profile.connection().execute(&format!("UPDATE sync_account_status SET last_successful_sync_utc={value} WHERE account_scope=?"),[PRIMARY]).unwrap();
        profile
    });
    for profile in cases {
        let path = profile.0.join("state.db");
        let before = fs::read(&path).unwrap();
        let mut db = profile.connection();
        assert_eq!(
            db.query_one("PRAGMA hard_heap_limit=2097152", [], |r| r.get::<_, i64>(0))
                .unwrap(),
            2 * 1024 * 1024
        );
        let direct = db
            .query_one(
                "SELECT last_successful_sync_utc FROM sync_account_status WHERE account_scope=?",
                [PRIMARY],
                |r| r.get::<_, Value>(0),
            )
            .unwrap_err();
        assert_eq!(
            direct.sqlite_error_code(),
            Some(rusqlite::ErrorCode::OutOfMemory)
        );
        assert_eq!(
            get_last_successful_sync(&mut db, PRIMARY),
            Err(HistoryError::InvalidTimestamp)
        );
        assert_eq!(
            record_successful_sync(&mut db, PRIMARY, ticks(NEXT)),
            Err(HistoryError::InvalidTimestamp)
        );
        assert!(db.is_autocommit());
        assert_eq!(db.total_changes(), 0);
        drop(db);
        assert!(fs::read(&path).unwrap() == before);
    }
    println!("oversized clocks preserved");
}

#[test]
fn startup_clocks_accept_canonical_text_in_each_database_encoding() {
    for (encoding, bytes) in [("UTF-8", 33), ("UTF-16le", 66), ("UTF-16be", 66)] {
        let profile = Profile::with_encoding(encoding);
        let mut db = profile.connection();
        let length = |db: &Connection| {
            db.query_one("SELECT octet_length(last_successful_sync_utc) FROM sync_account_status WHERE account_scope=?1",[PRIMARY],|r|r.get::<_,i64>(0)).unwrap()
        };
        assert_eq!(length(&db), bytes);
        assert_eq!(
            get_last_successful_sync(&mut db, PRIMARY),
            Ok(Some(ticks(OLD)))
        );
        record_successful_sync(&mut db, PRIMARY, ticks(NEXT)).unwrap();
        assert_eq!(length(&db), bytes);
        assert_eq!(
            get_last_successful_sync(&mut db, PRIMARY),
            Ok(Some(ticks(NEXT)))
        );
    }
}
