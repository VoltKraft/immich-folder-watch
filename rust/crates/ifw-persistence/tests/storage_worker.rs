use ifw_legacy::timestamp::UtcTicks;
use ifw_persistence::{
    account_history::HistoryError,
    worker::{QUEUE_CAPACITY, ReceiptError, StorageWorker, SubmitError},
};
use rusqlite::Connection;
use std::{
    fs,
    io::ErrorKind,
    path::PathBuf,
    sync::{
        OnceLock,
        atomic::{AtomicUsize, Ordering},
        mpsc,
    },
    thread,
    time::{Duration, Instant},
};

#[cfg(unix)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
#[cfg(windows)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql");

struct Database(PathBuf);

impl Database {
    fn new() -> Self {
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
                    db.open().execute_batch(SQL).unwrap();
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
