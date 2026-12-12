use ifw_persistence::{
    Snapshot, SnapshotError,
    backup::{BackupError, PinnedBackup},
};
use rusqlite::{Connection, OpenFlags, types::Value};
use std::fs;
use std::io::{Read, Seek};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

#[cfg(unix)]
const FIXTURE: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
#[cfg(windows)]
const FIXTURE: &str = include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql");

struct Private(PathBuf);
impl Private {
    fn new() -> Self {
        static COUNTER: AtomicUsize = AtomicUsize::new(0);
        loop {
            let path = std::env::temp_dir().join(format!(
                "ifw-pinned-backup-{}-{}",
                std::process::id(),
                COUNTER.fetch_add(1, Ordering::Relaxed)
            ));
            #[cfg(unix)]
            let reservation = {
                use std::os::unix::fs::DirBuilderExt;
                fs::DirBuilder::new().mode(0o700).create(&path)
            };
            #[cfg(windows)]
            let reservation = fs::create_dir(&path);
            match reservation {
                Ok(()) => return Self(path),
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => (),
                Err(e) => panic!("could not reserve private directory: {e}"),
            }
        }
    }
    fn source(&self) -> PathBuf {
        self.0.join("active.db")
    }
    fn db(&self) -> Connection {
        let db = Connection::open(self.source()).unwrap();
        db.execute_batch(FIXTURE).unwrap();
        db
    }
    fn destination(&self, sequence: u64) -> PathBuf {
        self.0.join(format!("ifw-backup-{sequence:016x}"))
    }
}
impl Drop for Private {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}
fn bytes(file: &mut fs::File) -> Vec<u8> {
    file.rewind().unwrap();
    let mut result = Vec::new();
    file.read_to_end(&mut result).unwrap();
    result
}
fn sidecar(path: &Path, suffix: &str) -> PathBuf {
    let mut name = path.as_os_str().to_owned();
    name.push(suffix);
    name.into()
}

fn state(db: &Connection) -> Vec<Vec<Vec<Value>>> {
    [
        "sync_entries",
        "sync_account_status",
        "owned_albums",
        "sync_timestamp_repairs",
    ]
    .into_iter()
    .map(|table| {
        let mut query = db
            .prepare(&format!("SELECT _rowid_,* FROM {table} ORDER BY _rowid_"))
            .unwrap();
        let count = query.column_count();
        query
            .query_map([], |row| (0..count).map(|i| row.get(i)).collect())
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap()
    })
    .collect()
}
fn wal(writer: &Connection) {
    assert_eq!(
        writer
            .query_one("PRAGMA journal_mode=WAL", [], |r| r.get::<_, String>(0))
            .unwrap(),
        "wal"
    );
    writer
        .execute_batch("PRAGMA wal_autocheckpoint=0; PRAGMA synchronous=FULL;")
        .unwrap();
}
fn stored(db: &Path) -> Vec<Vec<Vec<Value>>> {
    let reader = Connection::open_with_flags(db, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    state(&reader)
}

#[test]
fn concurrent_wal_commits_leave_each_pinned_generation_coherent() {
    let files = Private::new();
    let path = files.source();
    let writer = files.db();
    wal(&writer);
    let mut main_file = fs::File::open(&path).unwrap();
    let before_wal = bytes(&mut main_file);
    writer
        .execute_batch(
            "BEGIN IMMEDIATE;
        UPDATE owned_albums SET rowid=-15,album_id='first' WHERE album_id='album-exact-id';
        UPDATE sync_entries SET rowid=-3, file_size=9007199254740993 WHERE asset_id='asset-upload';
        UPDATE sync_timestamp_repairs SET rowid=29, repair_json=char(10)||repair_json;
        UPDATE sync_account_status SET last_successful_sync_utc='2024-02-29T06:04:05.1234568+00:00';
        COMMIT",
        )
        .unwrap();
    assert_eq!(bytes(&mut main_file), before_wal);
    let first = state(&writer);
    let pinned = PinnedBackup::open(&path).unwrap();
    // The caller holds a real WAL snapshot while a separate writer commits updates
    // in all four tables and then starts another transaction which never commits.
    std::thread::scope(|scope| {
        let (started, ready) = std::sync::mpsc::sync_channel(0);
        let (release, wait) = std::sync::mpsc::sync_channel(0);
        let writer_thread = scope.spawn(move || {
            writer
                .execute_batch(
                    "BEGIN IMMEDIATE;
        UPDATE owned_albums SET album_id='second' WHERE rowid=-15;
        UPDATE sync_entries SET file_size=9007199254740995 WHERE rowid=-3;
        DELETE FROM sync_timestamp_repairs WHERE rowid=29;
        UPDATE sync_account_status SET last_successful_sync_utc='2024-02-29T06:04:05.1234569+00:00';
        COMMIT",
                )
                .unwrap();
            let second = state(&writer);
            writer
                .execute_batch(
                    "BEGIN IMMEDIATE; DELETE FROM owned_albums; DELETE FROM sync_entries;",
                )
                .unwrap();
            started.send(second).unwrap();
            // An early test failure also releases this transaction.
            let _ = wait.recv();
            writer.execute_batch("ROLLBACK").unwrap();
            state(&writer)
        });
        let second = ready.recv().unwrap();
        assert!(first.iter().zip(&second).all(|(a, b)| a != b));
        let next = PinnedBackup::open(&path).unwrap();
        let producer_wal = fs::read(sidecar(&path, "-wal")).unwrap();
        assert!(producer_wal.len() > 32);
        for (n, pin, expected) in [(1, pinned, &first), (2, next, &second)] {
            let file = pin.save(&files.0, n).unwrap();
            assert_eq!(file, files.destination(n).join("snapshot.db"));
            let found: Vec<_> = fs::read_dir(files.destination(n))
                .unwrap()
                .map(|e| e.unwrap().file_name())
                .collect();
            assert_eq!(found, [std::ffi::OsString::from("snapshot.db")]);
            Snapshot::open(&file).unwrap();
            assert_eq!(&stored(&file), expected);
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                assert_eq!(file.metadata().unwrap().permissions().mode() & 0o077, 0);
                assert_eq!(
                    files
                        .destination(n)
                        .metadata()
                        .unwrap()
                        .permissions()
                        .mode()
                        & 0o077,
                    0
                );
            }
        }
        assert_eq!(bytes(&mut main_file), before_wal);
        assert_eq!(fs::read(sidecar(&path, "-wal")).unwrap(), producer_wal);
        release.send(()).unwrap();
        assert_eq!(writer_thread.join().unwrap(), second);
    });
    // The final writer close may checkpoint WAL here.
    drop(main_file);
}

#[test]
fn refuses_existing_reservations_preserving_destinations_and_companions() {
    let files = Private::new();
    let db = files.db();
    let path = files.source();
    let existing = files.destination(7);
    fs::create_dir(&existing).unwrap();
    let target = existing.join("snapshot.db");
    let sentinel = files.0.join("sentinel.db");
    fs::write(&sentinel, b"original destination").unwrap();
    fs::hard_link(&sentinel, &target).unwrap();
    for suffix in ["-wal", "-shm", "-journal"] {
        fs::write(sidecar(&target, suffix), format!("preserve{suffix}")).unwrap();
    }
    let before = fs::read(&path).unwrap();
    assert_eq!(
        PinnedBackup::open_rollback(&path)
            .unwrap()
            .save(&files.0, 7),
        Err(BackupError::Collision)
    );
    assert_eq!(fs::read(&target).unwrap(), b"original destination");
    assert_eq!(fs::read(&sentinel).unwrap(), b"original destination");
    assert_eq!(fs::read(&path).unwrap(), before);
    for s in ["-wal", "-shm", "-journal"] {
        assert_eq!(
            fs::read(sidecar(&target, s)).unwrap(),
            format!("preserve{s}").as_bytes()
        );
    }
    assert_eq!(state(&db), stored(&path));
    fs::write(files.destination(8), b"occupied").unwrap();
    assert_eq!(
        PinnedBackup::open_rollback(&path)
            .unwrap()
            .save(&files.0, 8),
        Err(BackupError::Collision)
    );
    assert_eq!(fs::read(files.destination(8)).unwrap(), b"occupied");
}

#[test]
fn version_committed_only_in_wal_is_refused_without_changing_source() {
    let files = Private::new();
    let writer = files.db();
    let path = files.source();
    wal(&writer);
    let header = fs::read(&path).unwrap();
    assert_eq!(&header[60..64], &1i32.to_be_bytes());
    writer.execute_batch("PRAGMA user_version=99").unwrap();
    let frames = fs::read(sidecar(&path, "-wal")).unwrap();
    assert!(frames.len() > 32);
    assert!(matches!(
        PinnedBackup::open(&path),
        Err(BackupError::Source(SnapshotError::UnsupportedVersion(99)))
    ));
    assert_eq!(fs::read(&path).unwrap(), header);
    assert_eq!(fs::read(sidecar(&path, "-wal")).unwrap(), frames);
    assert!(!files.destination(1).exists());
}

#[test]
fn rollback_journal_writer_lock_returns_busy_then_backup_can_retry() {
    let files = Private::new();
    let writer = files.db();
    let path = files.source();
    writer
        .execute_batch("PRAGMA journal_mode=DELETE; BEGIN EXCLUSIVE; DELETE FROM owned_albums")
        .unwrap();
    let start = std::time::Instant::now();
    assert!(matches!(
        PinnedBackup::open_rollback(&path),
        Err(BackupError::Busy)
    ));
    assert!(start.elapsed() < Duration::from_secs(15));
    writer.execute_batch("ROLLBACK").unwrap();
    let result = PinnedBackup::open_rollback(&path)
        .unwrap()
        .save(&files.0, 18)
        .unwrap();
    assert_eq!(stored(&result), state(&writer));
}

#[cfg(unix)]
#[test]
fn rejects_symlink_sources_companions_and_unprotected_backup_roots() {
    use std::os::unix::fs::{PermissionsExt, symlink};
    let files = Private::new();
    let _writer = files.db();
    let path = files.source();
    let link = files.0.join("alias");
    symlink(&path, &link).unwrap();
    assert!(matches!(
        PinnedBackup::open_rollback(&link),
        Err(BackupError::Source(SnapshotError::NotRegularFile))
    ));
    let wal = sidecar(&path, "-wal");
    symlink(&path, &wal).unwrap();
    assert!(matches!(
        PinnedBackup::open_rollback(&path),
        Err(BackupError::Source(SnapshotError::NotRegularFile))
    ));
    fs::remove_file(wal).unwrap();
    let open = files.0.join("public");
    fs::create_dir(&open).unwrap();
    fs::set_permissions(&open, fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(
        PinnedBackup::open_rollback(&path).unwrap().save(&open, 1),
        Err(BackupError::PrivateRootRequired)
    );
    assert_eq!(fs::read_dir(open).unwrap().count(), 0);
}

#[test]
fn incomplete_stopped_wal_set_is_left_as_received() {
    let files = Private::new();
    let writer = files.db();
    wal(&writer);
    writer
        .execute_batch("UPDATE sync_entries SET file_size=file_size+1")
        .unwrap();
    // The fixture writer has finished its commit and stays open without further writes.
    // Retain only its main and WAL as a separate stopped backup-recovery input.
    let stopped = files.0.join("stopped.db");
    fs::copy(files.source(), &stopped).unwrap();
    let wal_path = sidecar(&stopped, "-wal");
    fs::copy(sidecar(&files.source(), "-wal"), &wal_path).unwrap();
    let original = fs::read(&stopped).unwrap();
    let frames = fs::read(&wal_path).unwrap();
    assert!(matches!(
        PinnedBackup::open(&stopped),
        Err(BackupError::Source(SnapshotError::Unavailable))
    ));
    assert_eq!(fs::read(&stopped).unwrap(), original);
    assert_eq!(fs::read(wal_path).unwrap(), frames);
    assert!(!sidecar(&stopped, "-shm").exists());
}

#[test]
fn failed_destination_integrity_check_releases_the_unpublished_reservation() {
    let files = Private::new();
    let writer = files.db();
    let path = files.source();
    writer
        .execute_batch(
            "PRAGMA ignore_check_constraints=ON;
        UPDATE sync_entries SET file_size=-1 WHERE asset_id='asset-upload';
        PRAGMA ignore_check_constraints=OFF",
        )
        .unwrap();
    let original = fs::read(&path).unwrap();
    let result = PinnedBackup::open_rollback(&path)
        .unwrap()
        .save(&files.0, 2);
    assert_eq!(result, Err(BackupError::Database));
    assert!(!files.destination(2).exists());
    assert_eq!(fs::read(&path).unwrap(), original);
    writer
        .execute_batch("UPDATE sync_entries SET file_size=9 WHERE asset_id='asset-upload'")
        .unwrap();
    let completed = PinnedBackup::open_rollback(&path)
        .unwrap()
        .save(&files.0, 2)
        .unwrap();
    assert_eq!(stored(&completed), state(&writer));
}

#[test]
fn simultaneous_reservations_for_one_sequence_publish_one_complete_file() {
    use std::sync::Barrier;
    let files = Private::new();
    let writer = files.db();
    let path = files.source();
    let barrier = Barrier::new(2);
    let results = std::thread::scope(|s| {
        let save = || {
            let pin = PinnedBackup::open_rollback(&path).unwrap();
            barrier.wait();
            pin.save(&files.0, 4)
        };
        let other = s.spawn(save);
        [save(), other.join().unwrap()]
    });
    assert_eq!(
        results
            .iter()
            .filter(|r| **r == Err(BackupError::Collision))
            .count(),
        1
    );
    let target = results.into_iter().find_map(Result::ok).unwrap();
    assert_eq!(stored(&target), state(&writer));
}

#[cfg(unix)]
#[test]
fn hardlink_aliases_of_main_and_companions_are_refused() {
    let files = Private::new();
    let writer = files.db();
    let path = files.source();
    wal(&writer);
    writer
        .execute_batch("UPDATE sync_entries SET file_size=file_size+1")
        .unwrap();
    for source in [path.clone(), sidecar(&path, "-wal"), sidecar(&path, "-shm")] {
        let alias = files.0.join("alias");
        fs::hard_link(&source, &alias).unwrap();
        assert!(matches!(
            PinnedBackup::open(&path),
            Err(BackupError::Source(SnapshotError::NotRegularFile))
        ));
        if source == path {
            assert!(matches!(
                PinnedBackup::open_rollback(&alias),
                Err(BackupError::Source(SnapshotError::NotRegularFile))
            ));
        }
        fs::remove_file(alias).unwrap();
    }
    let safety = PinnedBackup::open(&path)
        .unwrap()
        .save(&files.0, 0)
        .unwrap();
    assert_eq!(stored(&safety), state(&writer));
}

#[cfg(unix)]
#[test]
fn pin_preserves_other_sqlite_connections_posix_locks_against_an_external_writer() {
    const CHILD: &str = "IFW_BACKUP_TEST_READ_LOCK";
    if std::env::var_os(CHILD).as_deref() == Some(std::ffi::OsStr::new("child")) {
        assert_eq!(
            fs::read("lock-test.marker").unwrap(),
            b"ifw-synthetic-lock-test"
        );
        let db =
            Connection::open_with_flags("active.db", OpenFlags::SQLITE_OPEN_READ_WRITE).unwrap();
        db.busy_timeout(Duration::ZERO).unwrap();
        let error = db.execute_batch("BEGIN IMMEDIATE").unwrap_err();
        assert_eq!(
            error.sqlite_error_code(),
            Some(rusqlite::ErrorCode::DatabaseBusy)
        );
        return;
    }
    let files = Private::new();
    fs::write(files.0.join("lock-test.marker"), b"ifw-synthetic-lock-test").unwrap();
    let writer = files.db();
    writer.execute_batch("BEGIN IMMEDIATE").unwrap();
    let pinned = PinnedBackup::open_rollback(&files.source()).unwrap();
    let child = std::process::Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "pin_preserves_other_sqlite_connections_posix_locks_against_an_external_writer",
        ])
        .env(CHILD, "child")
        .current_dir(&files.0)
        .output()
        .unwrap();
    assert!(
        child.status.success(),
        "child output: {}",
        String::from_utf8_lossy(&child.stdout)
    );
    drop(pinned);
    writer.execute_batch("ROLLBACK").unwrap();
}

#[cfg(windows)]
#[test]
fn windows_rejects_device_paths_streams_and_ambiguous_trailing_characters() {
    for path in [
        r"\\.\PhysicalDrive0",
        r"\\?\C:\data\state.db",
        r"C:\data\state.db:stream",
        r"C:\data\state.db.",
        r"C:\data\state.db ",
    ] {
        assert!(matches!(
            PinnedBackup::open(Path::new(path)),
            Err(BackupError::UnsupportedPath)
        ));
    }
}
