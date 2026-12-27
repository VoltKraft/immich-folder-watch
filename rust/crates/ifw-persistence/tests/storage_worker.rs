use ifw_legacy::timestamp::UtcTicks;
use ifw_persistence::{
    SnapshotError,
    account_history::HistoryError,
    worker::{QUEUE_CAPACITY, ReceiptError, StorageWorker, SubmitError},
};
use rusqlite::Connection;
use rusqlite::types::Value;
use std::{
    fs,
    io::ErrorKind,
    path::{Path, PathBuf},
    sync::{
        OnceLock,
        atomic::{AtomicUsize, Ordering},
        mpsc,
    },
    thread,
    time::{Duration, Instant},
};

macro_rules! native_fixture {
    ($file:literal) => {{
        #[cfg(unix)]
        const DATA: &str = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../tests/fixtures/legacy/linux/sqlite/",
            $file
        ));
        #[cfg(windows)]
        const DATA: &str = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../tests/fixtures/legacy/windows/sqlite/",
            $file
        ));
        DATA
    }};
}

// Logical media labels may outlive the native test database directory.
fn logical_cwd() -> &'static Path {
    if cfg!(windows) {
        Path::new(r"C:\ifw-journal")
    } else {
        Path::new("/ifw-journal")
    }
}

struct Database(PathBuf);

impl Database {
    fn new() -> Self {
        Self::with_sql(native_fixture!("sensitive.sql"))
    }

    fn with_sql(sql: &str) -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        loop {
            let path = std::env::temp_dir().join(format!(
                "ifw-worker-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            #[cfg(unix)]
            let created = {
                use std::os::unix::fs::DirBuilderExt;
                fs::DirBuilder::new().mode(0o700).create(&path)
            };
            #[cfg(windows)]
            let created = fs::create_dir(&path);
            match created {
                Ok(()) => {
                    let db = Self(path);
                    db.open().execute_batch(sql).unwrap();
                    return db;
                }
                Err(error) if error.kind() == ErrorKind::AlreadyExists => continue,
                Err(error) => panic!("cannot reserve test database: {error}"),
            }
        }
    }

    fn open(&self) -> Connection {
        let db = Connection::open(self.0.join("state.db")).unwrap();
        db.execute_batch("PRAGMA main.synchronous=FULL").unwrap();
        db
    }
}

impl Drop for Database {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

fn tick(n: u64) -> UtcTicks {
    UtcTicks::from_ticks(n).unwrap()
}

fn stored(db: &Connection, scope: &str) -> String {
    db.query_one(
        "SELECT last_successful_sync_utc FROM sync_account_status WHERE account_scope=?",
        [scope],
        |r| r.get(0),
    )
    .unwrap()
}

fn state_rows(db: &Connection, table: &str) -> Vec<Vec<Value>> {
    let mut query = db
        .prepare(&format!("SELECT rowid,* FROM main.{table} ORDER BY rowid"))
        .unwrap();
    let columns = query.column_count();
    query
        .query_map([], |row| (0..columns).map(|index| row.get(index)).collect())
        .unwrap()
        .collect::<Result<_, _>>()
        .unwrap()
}

fn fixture_expiry() -> UtcTicks {
    UtcTicks::parse_sql("2024-02-29T03:06:05.1234567+00:00").unwrap()
}

#[test]
fn guarded_expiry_keeps_only_the_selected_named_removal() {
    let fixture = Database::new();
    let db = fixture.open();
    let cutoff = fixture_expiry();
    let started = tick(cutoff.ticks() - 120 * 10_000_000);
    db.execute(
        "UPDATE sync_entries SET asset_id='photo', last_synchronized_at_utc=?1
        WHERE relative_path='removed.jpg'",
        [started.format_sql()],
    )
    .unwrap();
    let worker = StorageWorker::start(db).unwrap();
    let handle = worker.handle();
    let expire = |keep| {
        handle
            .try_expire_for_watcher(
                cutoff,
                Box::new(move |row| {
                    assert_eq!(row.asset_id.as_deref(), Some("photo"));
                    assert_eq!(row.relative_path, "removed.jpg");
                    keep
                }),
            )
            .unwrap()
            .wait()
    };
    assert_eq!(expire(true), Ok(0));
    assert_eq!(expire(false), Ok(1));
    worker.shutdown().unwrap();
}

#[test]
fn native_shipping_fixtures_match_worker_expiry_at_the_100ns_boundary() {
    for (sql, observations) in [
        (
            native_fixture!("sensitive.sql"),
            native_fixture!("sensitive.operations.json"),
        ),
        (
            native_fixture!("insensitive.sql"),
            native_fixture!("insensitive.operations.json"),
        ),
    ] {
        let cases: Vec<serde_json::Value> = serde_json::from_str(observations).unwrap();
        let case = cases
            .iter()
            .find(|entry| entry["Case"] == "tombstone-boundary")
            .unwrap();
        let profile = Database::with_sql(sql);
        let observer = profile.open();
        let before = state_rows(&observer, "sync_entries");
        let target: i64 = observer
            .query_one(
                "SELECT rowid FROM sync_entries WHERE relative_path='removed.jpg' AND status=1
             AND tombstone_expires_at_utc=?1",
                [fixture_expiry().format_sql()],
                |row| row.get(0),
            )
            .unwrap();
        let worker = StorageWorker::start(profile.open()).unwrap();
        let client = worker.handle();
        let expire = |now| {
            client
                .try_delete_expired_tombstones(now)
                .unwrap()
                .wait()
                .unwrap() as u64
        };
        assert_eq!(
            expire(tick(fixture_expiry().ticks() - 1)),
            case["BeforeExpiry"].as_u64().unwrap()
        );
        assert_eq!(state_rows(&observer, "sync_entries"), before);
        assert_eq!(expire(fixture_expiry()), case["AtExpiry"].as_u64().unwrap());
        let expected: Vec<_> = before
            .into_iter()
            .filter(|row| row[0] != Value::Integer(target))
            .collect();
        assert_eq!(state_rows(&observer, "sync_entries"), expected);
        assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
    }
}

#[test]
fn startup_expiry_is_inclusive_across_sources_and_preserves_other_state() {
    let cutoff = fixture_expiry();
    for journal_mode in ["DELETE", "WAL"] {
        let profile = Database::new();
        let db = profile.open();
        db.pragma_update(None, "journal_mode", journal_mode)
            .unwrap();
        for (rowid, account, source, expiry) in [
            (-17, "other account", "source A", cutoff.ticks() - 1),
            (19, "other account", "source B", cutoff.ticks() + 1),
        ] {
            db.execute("INSERT INTO main.sync_entries SELECT ?1, ?2, ?2, 'file', 'file', asset_id,
                       album_name, file_size, last_write_time_utc, direction, status,
                       last_synchronized_at_utc, ?3 FROM main.sync_entries WHERE relative_path='removed.jpg'",
                       rusqlite::params![account, source, tick(expiry).format_sql()]).unwrap();
            db.execute(
                "UPDATE main.sync_entries SET rowid=? WHERE rowid=last_insert_rowid()",
                [rowid],
            )
            .unwrap();
        }
        let mut entries = state_rows(&db, "sync_entries");
        let control_tables = [
            "sync_account_status",
            "sync_timestamp_repairs",
            "owned_albums",
        ];
        let controls = control_tables.map(|table| state_rows(&db, table));
        let observer = profile.open();
        let worker = StorageWorker::start(db).unwrap();
        let client = worker.handle();
        for (now, removed) in [
            (cutoff.ticks() - 2, 0),
            (cutoff.ticks() - 1, 1),
            (cutoff.ticks(), 1),
            (cutoff.ticks(), 0),
            (cutoff.ticks() + 1, 1),
        ] {
            let now = tick(now);
            assert_eq!(
                client.try_delete_expired_tombstones(now).unwrap().wait(),
                Ok(removed)
            );
            entries.retain(|row| match row.last().unwrap() {
                Value::Text(expiry) => UtcTicks::parse_sql(expiry).unwrap() > now,
                Value::Null => true,
                unexpected => panic!("unexpected fixture expiry {unexpected:?}"),
            });
            assert_eq!(state_rows(&observer, "sync_entries"), entries);
            assert_eq!(
                control_tables.map(|table| state_rows(&observer, table)),
                controls
            );
        }
        assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
        assert_eq!(
            client.try_delete_expired_tombstones(cutoff).err(),
            Some(SubmitError::Stopped)
        );
    }
}

#[test]
fn busy_expiry_commit_rolls_back_and_its_retry_can_complete() {
    let profile = Database::new();
    let db = profile.open();
    db.busy_timeout(Duration::ZERO).unwrap();
    let before_changes = db.total_changes();
    let reader = profile.open();
    reader
        .execute_batch("PRAGMA main.journal_mode=DELETE; BEGIN")
        .unwrap();
    let entries = state_rows(&reader, "sync_entries");
    let worker = StorageWorker::start(db).unwrap();
    let client = worker.handle();
    assert_eq!(
        client
            .try_delete_expired_tombstones(fixture_expiry())
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::Busy))
    );
    let after_failure = worker.shutdown().unwrap();
    assert_eq!(after_failure.failed_writes, 1);
    // A busy BEGIN would precede the DELETE and leave SQLite's change count alone.
    assert_eq!(after_failure.connection.total_changes() - before_changes, 1);
    assert!(after_failure.connection.is_autocommit());
    assert_eq!(
        state_rows(&after_failure.connection, "sync_entries"),
        entries
    );
    reader.execute_batch("ROLLBACK").unwrap();
    let retry = StorageWorker::start(after_failure.connection).unwrap();
    assert_eq!(
        retry
            .handle()
            .try_delete_expired_tombstones(fixture_expiry())
            .unwrap()
            .wait(),
        Ok(1)
    );
    assert_eq!(retry.shutdown().unwrap().failed_writes, 0);
}

#[test]
fn competing_writer_can_extend_expiry_before_retry_on_the_same_worker() {
    let profile = Database::new();
    let writer = profile.open();
    let db = profile.open();
    db.busy_timeout(Duration::ZERO).unwrap();
    let worker = StorageWorker::start(db).unwrap();
    let client = worker.handle();
    let cutoff = fixture_expiry();
    let extended = tick(cutoff.ticks() + 1);
    writer.execute_batch("BEGIN IMMEDIATE").unwrap();
    assert_eq!(writer.execute(
        "UPDATE sync_entries SET tombstone_expires_at_utc=?1 WHERE relative_path='removed.jpg'",
        [extended.format_sql()],
    ).unwrap(), 1);
    let expire = |now| client.try_delete_expired_tombstones(now).unwrap().wait();
    assert_eq!(
        expire(cutoff),
        Err(ReceiptError::History(HistoryError::Busy))
    );
    writer.execute_batch("COMMIT").unwrap();
    let after_extension = state_rows(&writer, "sync_entries");
    assert_eq!(expire(cutoff), Ok(0));
    assert_eq!(state_rows(&writer, "sync_entries"), after_extension);
    writer.pragma_update(None, "user_version", 2).unwrap();
    assert_eq!(
        expire(extended),
        Err(ReceiptError::History(HistoryError::Source(
            SnapshotError::UnsupportedVersion(2)
        )))
    );
    assert_eq!(state_rows(&writer, "sync_entries"), after_extension);
    writer.pragma_update(None, "user_version", 1).unwrap();
    assert_eq!(expire(extended), Ok(1));
    assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
    assert_eq!(
        client.try_delete_expired_tombstones(extended).err(),
        Some(SubmitError::Stopped)
    );
}

#[test]
fn expiry_refuses_unrecognized_or_malformed_inputs_before_removing_valid_rows() {
    const UNSUPPORTED: HistoryError = HistoryError::Source(SnapshotError::UnsupportedSchema);
    const INVALID_EXPIRY: HistoryError =
        HistoryError::Source(SnapshotError::InvalidValue("tombstone_expires_at_utc"));
    for (change, expected) in [
        (
            "PRAGMA main.user_version=99",
            HistoryError::Source(SnapshotError::UnsupportedVersion(99)),
        ),
        ("PRAGMA main.application_id=7", UNSUPPORTED),
        ("DROP TABLE sync_timestamp_repairs", UNSUPPORTED),
        (
            "CREATE TRIGGER remove_album AFTER DELETE ON sync_entries BEGIN DELETE FROM owned_albums; END",
            UNSUPPORTED,
        ),
        (
            "CREATE TEMP TRIGGER temp_remove_album AFTER DELETE ON main.sync_entries BEGIN DELETE FROM owned_albums; END",
            UNSUPPORTED,
        ),
        (
            "CREATE TABLE extra(k TEXT REFERENCES sync_entries ON DELETE CASCADE)",
            UNSUPPORTED,
        ),
        ("PRAGMA read_uncommitted=ON", HistoryError::UnsafeIsolation),
        ("PRAGMA synchronous=OFF", HistoryError::UnsafeJournal),
        ("PRAGMA query_only=ON", HistoryError::ReadOnly),
        ("BEGIN", HistoryError::TransactionActive),
        (
            "UPDATE sync_entries SET status=1, tombstone_expires_at_utc='0000' WHERE relative_path='download.bin'",
            INVALID_EXPIRY,
        ),
        (
            "UPDATE sync_entries SET status=1, tombstone_expires_at_utc=x'FF' WHERE relative_path='download.bin'",
            INVALID_EXPIRY,
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET status=2
             WHERE relative_path='download.bin'; PRAGMA ignore_check_constraints=OFF",
            HistoryError::Source(SnapshotError::InvalidValue("status")),
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET tombstone_expires_at_utc=NULL
             WHERE relative_path='removed.jpg'; PRAGMA ignore_check_constraints=OFF",
            INVALID_EXPIRY,
        ),
        (
            "PRAGMA ignore_check_constraints=ON; UPDATE sync_entries SET tombstone_expires_at_utc=last_write_time_utc
             WHERE relative_path='download.bin'; PRAGMA ignore_check_constraints=OFF",
            INVALID_EXPIRY,
        ),
    ] {
        let profile = Database::new();
        let db = profile.open();
        db.execute_batch(change).unwrap();
        let entries = state_rows(&db, "sync_entries");
        let albums = state_rows(&db, "owned_albums");
        let before_changes = db.total_changes();
        let worker = StorageWorker::start(db).unwrap();
        let actual = worker
            .handle()
            .try_delete_expired_tombstones(fixture_expiry())
            .unwrap()
            .wait();
        assert_eq!(actual, Err(ReceiptError::History(expected)), "{change}");
        let shutdown = worker.shutdown().unwrap();
        assert_eq!(shutdown.failed_writes, 1);
        assert_eq!(shutdown.connection.is_autocommit(), change != "BEGIN");
        assert_eq!(shutdown.connection.total_changes(), before_changes);
        assert_eq!(state_rows(&shutdown.connection, "sync_entries"), entries);
        assert_eq!(state_rows(&shutdown.connection, "owned_albums"), albums);
    }
}

#[test]
fn expiry_checks_oversized_stored_values_under_a_bounded_sqlite_heap() {
    const CHILD: &str = "IFW_EXPIRY_HEAP_TEST_CHILD";
    if std::env::var_os(CHILD).is_none() {
        // SQLite's hard heap limit applies to the whole process and can only be lowered.
        let child = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                stringify!(expiry_checks_oversized_stored_values_under_a_bounded_sqlite_heap),
                "--nocapture",
            ])
            .env(CHILD, "1")
            .output()
            .unwrap();
        assert!(
            child.status.success(),
            "{}",
            String::from_utf8_lossy(&child.stderr)
        );
        assert!(String::from_utf8_lossy(&child.stdout).contains("3 oversized fields preserved"));
        return;
    }

    const FIELD_BYTES: usize = 4 * 1024 * 1024;
    let profiles = [
        Value::Text("x".repeat(FIELD_BYTES)),
        Value::Blob(vec![0x58; FIELD_BYTES]),
    ]
    .map(|value| {
        let profile = Database::new();
        profile
            .open()
            .execute(
                "UPDATE sync_entries SET status=1, tombstone_expires_at_utc=?1
                 WHERE relative_path='download.bin'",
                [value],
            )
            .unwrap();
        profile
    });
    let damaged_status = Database::new();
    {
        let db = damaged_status.open();
        db.pragma_update(None, "ignore_check_constraints", true)
            .unwrap();
        db.execute(
            "UPDATE sync_entries SET status=zeroblob(?1) WHERE relative_path='download.bin'",
            [i64::try_from(FIELD_BYTES).unwrap()],
        )
        .unwrap();
    }
    let cases = profiles.map(|p| (p, "tombstone_expires_at_utc"));
    for (profile, field) in cases.into_iter().chain([(damaged_status, "status")]) {
        let db = profile.open();
        let limit: i64 = db
            .query_one("PRAGMA hard_heap_limit=2097152", [], |row| row.get(0))
            .unwrap();
        assert_eq!(limit, 2 * 1024 * 1024);
        // Reading the field directly exceeds the same connection's heap limit.
        let direct = db
            .query_one(
                &format!("SELECT {field} FROM sync_entries WHERE relative_path='download.bin'"),
                [],
                |row| row.get::<_, Value>(0),
            )
            .unwrap_err();
        assert_eq!(
            direct.sqlite_error_code(),
            Some(rusqlite::ErrorCode::OutOfMemory)
        );
        let state = profile.0.join("state.db");
        let before = fs::read(&state).unwrap();
        let worker = StorageWorker::start(db).unwrap();
        let result = worker
            .handle()
            .try_delete_expired_tombstones(fixture_expiry())
            .unwrap()
            .wait();
        assert_eq!(
            result,
            Err(ReceiptError::History(HistoryError::Source(
                SnapshotError::InvalidValue(field),
            )))
        );
        let shutdown = worker.shutdown().unwrap();
        assert_eq!(shutdown.failed_writes, 1);
        assert!(shutdown.connection.is_autocommit());
        assert_eq!(shutdown.connection.total_changes(), 0);
        assert!(fs::read(state).unwrap() == before);
    }
    println!("3 oversized fields preserved");
}

#[test]
fn expiry_accepts_canonical_timestamps_in_each_sqlite_text_encoding() {
    for (encoding, size) in [("UTF-8", 33), ("UTF-16le", 66), ("UTF-16be", 66)] {
        let profile = Database::with_sql(&format!(
            "PRAGMA encoding='{encoding}';\n{}",
            native_fixture!("sensitive.sql")
        ));
        let db = profile.open();
        assert_eq!(
            db.query_one("PRAGMA main.encoding", [], |row| row.get::<_, String>(0))
                .unwrap(),
            encoding
        );
        let stored_bytes: i64 = db
            .query_one(
                "SELECT octet_length(tombstone_expires_at_utc) FROM sync_entries
                 WHERE relative_path='removed.jpg'",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(stored_bytes, size);
        let worker = StorageWorker::start(db).unwrap();
        let handle = worker.handle();
        let cutoff = fixture_expiry();
        for (now, deleted) in [(tick(cutoff.ticks() - 1), 0), (cutoff, 1), (cutoff, 0)] {
            assert_eq!(
                handle.try_delete_expired_tombstones(now).unwrap().wait(),
                Ok(deleted)
            );
        }
        assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
    }
}

#[test]
fn accepted_requests_are_fifo_and_shutdown_returns_the_original_connection() {
    let profile = Database::new();
    let db = profile.open();
    db.execute_batch(
        "CREATE TEMP TABLE worker_connection(value); INSERT INTO worker_connection VALUES(239)",
    )
    .unwrap();
    let worker = StorageWorker::start(db).unwrap();
    let handle = worker.handle();
    let clone = handle.clone();
    let absent = handle
        .try_get_last_successful_sync("worker".into())
        .unwrap();
    let recorded = clone
        .try_record_successful_sync("worker".into(), tick(7))
        .unwrap();
    let before = clone.try_get_last_successful_sync("worker".into()).unwrap();
    drop(
        handle
            .try_record_successful_sync("worker".into(), tick(8))
            .unwrap(),
    );
    let after = handle
        .try_get_last_successful_sync("worker".into())
        .unwrap();
    let shutdown = worker.shutdown().unwrap();
    assert_eq!(shutdown.failed_writes, 0);
    let db = shutdown.connection;
    assert_eq!(after.wait(), Ok(Some(tick(8))));
    assert_eq!(before.wait(), Ok(Some(tick(7))));
    assert_eq!(recorded.wait(), Ok(()));
    assert_eq!(absent.wait(), Ok(None));
    assert_eq!(stored(&db, "worker"), "0001-01-01T00:00:00.0000008+00:00");
    assert_eq!(
        db.query_one("SELECT value FROM temp.worker_connection", [], |r| r
            .get::<_, i64>(0))
            .unwrap(),
        239
    );
    assert_eq!(
        handle.try_get_last_successful_sync("worker".into()).err(),
        Some(SubmitError::Stopped)
    );
    assert_eq!(
        clone
            .try_record_successful_sync("worker".into(), tick(99))
            .err(),
        Some(SubmitError::Stopped)
    );
}

#[test]
fn failed_and_abandoned_calls_do_not_stop_later_commands_or_drop_drain() {
    let profile = Database::new();
    let db = profile.open();
    db.busy_timeout(Duration::ZERO).unwrap();
    let worker = StorageWorker::start(db).unwrap();
    let client = worker.handle();
    let blocker = profile.open();
    blocker.execute_batch("BEGIN IMMEDIATE").unwrap();
    let busy = client
        .try_record_successful_sync("future".into(), tick(11))
        .unwrap();
    assert_eq!(busy.wait(), Err(ReceiptError::History(HistoryError::Busy)));
    assert_eq!(
        client
            .try_get_last_successful_sync("future".into())
            .unwrap()
            .wait(),
        Ok(None)
    );
    blocker.execute_batch("ROLLBACK").unwrap();
    assert_eq!(
        client
            .try_get_last_successful_sync(" ".into())
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::InvalidAccount))
    );
    drop(
        client
            .try_record_successful_sync("future".into(), tick(12))
            .unwrap(),
    );
    drop(worker);
    assert_eq!(
        client.try_get_last_successful_sync("future".into()).err(),
        Some(SubmitError::Stopped)
    );
    assert_eq!(
        stored(&blocker, "future"),
        "0001-01-01T00:00:00.0000012+00:00"
    );
}

#[test]
fn a_busy_sqlite_writer_bounds_the_queue_and_shutdown_drains_every_accepted_request() {
    // SQLite invokes this callback after attempting the real write lock on the worker thread.
    // The first notification proves one request has already left the bounded queue.
    static BUSY: OnceLock<mpsc::Sender<()>> = OnceLock::new();
    fn wait_for_other_writer(previous: i32) -> bool {
        if previous == 0 {
            let _ = BUSY.get().unwrap().send(());
        }
        thread::sleep(Duration::from_millis(2));
        previous < 5000
    }
    let (notice, entered) = mpsc::channel();
    BUSY.set(notice).unwrap();
    let profile = Database::new();
    let mut db = profile.open();
    db.busy_handler(Some(wait_for_other_writer)).unwrap();
    let worker = StorageWorker::start(db).unwrap();
    let client = worker.handle();
    let clone = client.clone();
    let blocker = profile.open();
    blocker.execute_batch("BEGIN IMMEDIATE").unwrap();
    let running = client
        .try_record_successful_sync("running".into(), tick(1))
        .unwrap();
    entered.recv_timeout(Duration::from_secs(5)).unwrap();

    let mut accepted = Vec::new();
    for i in 0..QUEUE_CAPACITY {
        accepted.push(
            clone
                .try_record_successful_sync(format!("waiting-{i}"), tick(20))
                .unwrap(),
        );
    }
    assert_eq!(
        client
            .try_record_successful_sync("overflow".into(), tick(10))
            .err(),
        Some(SubmitError::Busy)
    );
    let join = thread::spawn(move || worker.shutdown());
    let start = Instant::now();
    let stopped = loop {
        match clone.try_get_last_successful_sync("running".into()) {
            Err(SubmitError::Stopped) => break true,
            Err(SubmitError::Busy) if start.elapsed() < Duration::from_secs(5) => {
                thread::sleep(Duration::from_millis(1))
            }
            _ => break false,
        }
    };
    // Release the actual SQLite reservation before joining the worker.
    blocker.execute_batch("ROLLBACK").unwrap();
    let shutdown = join.join().unwrap().unwrap();
    assert_eq!(shutdown.failed_writes, 0);
    let db = shutdown.connection;
    assert!(
        stopped,
        "shutdown must close admission before the in-flight writer succeeds"
    );
    assert_eq!(running.wait(), Ok(()));
    for (i, receipt) in accepted.into_iter().enumerate() {
        assert_eq!(receipt.wait(), Ok(()));
        assert_eq!(
            stored(&db, &format!("waiting-{i}")),
            "0001-01-01T00:00:00.0000020+00:00"
        );
    }
    assert_eq!(stored(&db, "running"), "0001-01-01T00:00:00.0000001+00:00");
    let count: i64 = db
        .query_one("SELECT COUNT(*) FROM sync_account_status", [], |r| r.get(0))
        .unwrap();
    assert_eq!(count as usize, 2 + 1 + QUEUE_CAPACITY);
    let overflow: i64 = db
        .query_one(
            "SELECT COUNT(*) FROM sync_account_status WHERE account_scope='overflow'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    assert_eq!(overflow, 0);
}

#[test]
fn shutdown_reports_each_failed_write_including_an_abandoned_receipt_and_successful_retry() {
    let profile = Database::new();
    let db = profile.open();
    db.busy_timeout(Duration::ZERO).unwrap();
    let worker = StorageWorker::start(db).unwrap();
    let handle = worker.handle();
    let blocker = profile.open();
    blocker.execute_batch("BEGIN IMMEDIATE").unwrap();
    drop(
        handle
            .try_record_successful_sync("retry".into(), tick(2))
            .unwrap(),
    );
    let second = handle
        .try_record_successful_sync("retry".into(), tick(3))
        .unwrap();
    assert_eq!(
        second.wait(),
        Err(ReceiptError::History(HistoryError::Busy))
    );
    blocker.execute_batch("ROLLBACK").unwrap();
    assert_eq!(
        handle
            .try_get_last_successful_sync("retry".into())
            .unwrap()
            .wait(),
        Ok(None)
    );
    assert_eq!(
        handle
            .try_get_last_successful_sync("".into())
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::InvalidAccount))
    );
    assert_eq!(
        handle
            .try_record_successful_sync("retry".into(), tick(3))
            .unwrap()
            .wait(),
        Ok(())
    );
    let shutdown = worker.shutdown().unwrap();
    assert_eq!(shutdown.failed_writes, 2);
    assert_eq!(
        stored(&shutdown.connection, "retry"),
        "0001-01-01T00:00:00.0000003+00:00"
    );
}

#[path = "storage_worker/mapping.rs"]
mod mapping;

#[test]
fn startup_failures_preserve_the_committed_album_revocation_and_existing_clock() {
    for clock_fails in [true, false] {
        let profile = Database::new();
        let observer = profile.open();
        let owner: String = observer
            .query_one(
                "SELECT account_scope FROM owned_albums WHERE album_id='album-exact-id'",
                [],
                |r| r.get(0),
            )
            .unwrap();
        if clock_fails {
            observer.execute("UPDATE sync_account_status SET last_successful_sync_utc='invalid' WHERE account_scope=?1",[&owner]).unwrap();
        } else {
            observer
                .execute(
                    "UPDATE sync_entries SET tombstone_expires_at_utc='invalid' WHERE status=1",
                    [],
                )
                .unwrap();
        }
        let clocks = state_rows(&observer, "sync_account_status");
        let entries = state_rows(&observer, "sync_entries");
        let repairs = state_rows(&observer, "sync_timestamp_repairs");
        let worker = StorageWorker::start(profile.open()).unwrap();
        let handle = worker.handle();
        let revoke = || {
            handle
                .try_revoke_album_ownership(owner.clone())
                .unwrap()
                .wait()
        };
        assert_eq!(revoke(), Ok(1));
        let read = handle.try_get_last_successful_sync(owner).unwrap().wait();
        if clock_fails {
            assert_eq!(
                read,
                Err(ReceiptError::History(HistoryError::InvalidTimestamp))
            );
        } else {
            assert_eq!(
                read,
                Ok(Some(
                    UtcTicks::parse_sql("2024-02-29T06:04:05.1234567+00:00").unwrap()
                ))
            );
            assert_eq!(
                handle
                    .try_delete_expired_tombstones(fixture_expiry())
                    .unwrap()
                    .wait(),
                Err(ReceiptError::History(HistoryError::Source(
                    ifw_persistence::SnapshotError::InvalidValue("tombstone_expires_at_utc")
                )))
            );
        }
        assert_eq!(
            worker.shutdown().unwrap().failed_writes,
            u64::from(!clock_fails)
        );
        assert_eq!(state_rows(&observer, "sync_account_status"), clocks);
        assert_eq!(state_rows(&observer, "sync_entries"), entries);
        assert_eq!(state_rows(&observer, "sync_timestamp_repairs"), repairs);
        assert_eq!(
            observer
                .query_one("SELECT count(*),album_id FROM owned_albums", [], |r| Ok((
                    r.get::<_, i64>(0)?,
                    r.get::<_, String>(1)?
                )))
                .unwrap(),
            (1, "album-other".into())
        );
    }
}

#[test]
fn revoke_refuses_invalid_accounts_busy_commit_and_collateral_temp_trigger() {
    let profile = Database::new();
    let observer = profile.open();
    let scope: String = observer
        .query_one(
            "SELECT account_scope FROM owned_albums WHERE album_id='album-exact-id'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    let albums = state_rows(&observer, "owned_albums");
    let entries = state_rows(&observer, "sync_entries");
    let db = profile.open();
    db.busy_timeout(Duration::ZERO).unwrap();
    let worker = StorageWorker::start(db).unwrap();
    let client = worker.handle();
    let revoke = |s: &str| {
        client
            .try_revoke_album_ownership(s.to_owned())
            .unwrap()
            .wait()
    };
    assert_eq!(
        revoke(" "),
        Err(ReceiptError::History(HistoryError::InvalidAccount))
    );
    observer.execute_batch("BEGIN").unwrap();
    assert_eq!(state_rows(&observer, "owned_albums"), albums);
    assert_eq!(
        revoke(&scope),
        Err(ReceiptError::History(HistoryError::Busy))
    );
    observer.execute_batch("ROLLBACK").unwrap();
    assert_eq!(state_rows(&observer, "owned_albums"), albums);
    let shutdown = worker.shutdown().unwrap();
    assert_eq!(shutdown.failed_writes, 2);
    assert!(shutdown.connection.is_autocommit());
    shutdown.connection.execute_batch("CREATE TEMP TRIGGER collateral AFTER DELETE ON main.owned_albums BEGIN DELETE FROM sync_entries; END").unwrap();
    let worker = StorageWorker::start(shutdown.connection).unwrap();
    assert_eq!(
        worker
            .handle()
            .try_revoke_album_ownership(scope.clone())
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::Source(
            SnapshotError::UnsupportedSchema
        )))
    );
    assert_eq!(state_rows(&observer, "owned_albums"), albums);
    assert_eq!(state_rows(&observer, "sync_entries"), entries);
    let shutdown = worker.shutdown().unwrap();
    assert_eq!(shutdown.failed_writes, 1);
    shutdown
        .connection
        .execute_batch("DROP TRIGGER temp.collateral")
        .unwrap();
    let worker = StorageWorker::start(shutdown.connection).unwrap();
    let client = worker.handle();
    for removed in [1, 0] {
        assert_eq!(
            client
                .try_revoke_album_ownership(scope.clone())
                .unwrap()
                .wait(),
            Ok(removed)
        );
    }
    assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
}

#[path = "storage_worker/mapping_read.rs"]
mod mapping_read;

#[path = "storage_worker/repair_read.rs"]
mod repair_read;

#[path = "storage_worker/repair_write.rs"]
mod repair_write;

#[path = "storage_worker/albums.rs"]
mod albums;
