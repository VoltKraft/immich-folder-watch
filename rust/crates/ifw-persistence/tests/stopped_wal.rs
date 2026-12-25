//! All source connections are stopped before selection. The test owns the
//! directory and excludes other writers. The Rust lease alone cannot stop a
//! shipping process from restarting or prove an imported file set is complete.
use ifw_persistence::{
    SnapshotError,
    account_history::read_profile_clock,
    backup::BackupError,
    config_file::{ActiveConfigFile, ConfigDirectory, ConfigFileError, PrivateProfileWriter},
    config_yaml::LegacyTextProfile,
    initialization::{
        InitializationError, InitializationFailure, InitializedWriter, ProfileStorage,
        SourceJournal, SourceOutcome,
    },
    recovery::{CheckpointError, verify_generation},
    worker::{StorageWorker, UtcTicks},
};
use rusqlite::{Connection, OpenFlags, config::DbConfig, types::Value};
use std::{
    fs, io,
    path::{Path, PathBuf},
    sync::atomic::{AtomicUsize, Ordering},
};

#[cfg(unix)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
#[cfg(windows)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql");
const CONFIG: &[u8] = b"# synthetic shipping profile\r\npaths: []\r\n";
const PROFILE_ID: [u8; 32] = [0x6f; 32];
const ACCOUNT: &str = "29975cc6cf48f8943e4321a7c8cf9e3db160d3f68c7331bda0c2b3650c9beb13";
const NEW_CLOCK: &str = "2026-04-25T17:16:15.7654321+00:00";
const SIBLINGS: [&str; 5] = [
    "config.yaml",
    "sync-state.db",
    "sync-state.db-wal",
    "sync-state.db-shm",
    "sync-state.db-journal",
];

fn private_directory(path: &Path) -> io::Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new().mode(0o700).create(path)
    }
    #[cfg(windows)]
    {
        fs::create_dir(path)
    }
}

struct Profile(PathBuf);

impl Profile {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        loop {
            let root = std::env::temp_dir().join(format!(
                "ifw-stopped-wal-{}-{}-Média #%25",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            match private_directory(&root) {
                Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
                result => result.unwrap(),
            }
            let p = Self(root);
            private_directory(&p.profile()).unwrap();
            private_directory(&p.backups()).unwrap();
            fs::write(p.profile().join("config.yaml"), CONFIG).unwrap();
            let db = Connection::open(p.database()).unwrap();
            db.execute_batch(SQL).unwrap();
            let mode: String = db
                .query_one("PRAGMA journal_mode=WAL", [], |r| r.get(0))
                .unwrap();
            assert_eq!(mode, "wal");
            drop(db);
            let bytes = fs::read(p.database()).unwrap();
            assert_eq!(&bytes[18..20], &[2, 2]);
            for sibling in &SIBLINGS[2..] {
                assert!(!p.profile().join(sibling).try_exists().unwrap());
            }
            return p;
        }
    }

    fn profile(&self) -> PathBuf {
        self.0.join("shipping-profile")
    }

    fn database(&self) -> PathBuf {
        self.profile().join("sync-state.db")
    }

    fn backups(&self) -> PathBuf {
        self.0.join("backups")
    }

    fn family(&self) -> Vec<Option<Vec<u8>>> {
        SIBLINGS
            .iter()
            .map(|name| match fs::read(self.profile().join(name)) {
                Ok(bytes) => Some(bytes),
                Err(e) if e.kind() == io::ErrorKind::NotFound => None,
                Err(e) => panic!("reading {name}: {e}"),
            })
            .collect()
    }

    fn leave_committed_wal(&self) {
        let db = Connection::open(self.database()).unwrap();
        db.set_db_config(DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE, true)
            .unwrap();
        db.execute_batch("PRAGMA wal_autocheckpoint=0").unwrap();
        assert_eq!(db.execute(
            "UPDATE sync_account_status SET last_successful_sync_utc = ?1 WHERE account_scope = ?2",
            [NEW_CLOCK, ACCOUNT],
        ).unwrap(), 1);
        db.close().unwrap();
        assert!(
            fs::metadata(self.profile().join("sync-state.db-wal"))
                .unwrap()
                .len()
                > 32
        );
        assert!(
            fs::metadata(self.profile().join("sync-state.db-shm"))
                .unwrap()
                .len()
                > 0
        );
    }

    fn copy_state(&self, name: &str, include_wal: bool) -> State {
        let root = self.0.join(name);
        private_directory(&root).unwrap();
        let copy = root.join("sync-state.db");
        fs::copy(self.database(), &copy).unwrap();
        if include_wal {
            for name in &SIBLINGS[2..4] {
                fs::copy(self.profile().join(name), root.join(name)).unwrap();
            }
        }
        State::read(&copy)
    }

    fn admit(&self, selected: SourceJournal) -> Result<PathBuf, InitializationError> {
        let lease = PrivateProfileWriter::acquire(&self.profile()).unwrap();
        let (original, _) =
            ActiveConfigFile::open(lease.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
        let (receipt, storage) =
            lease.initialize_storage(&original, selected, &self.backups(), 17, PROFILE_ID)?;
        assert!(matches!(
            PrivateProfileWriter::acquire(&self.profile()),
            Err(ConfigFileError::Io(io::ErrorKind::WouldBlock))
        ));
        drop(storage);
        Ok(receipt.backup_path)
    }

    fn check_generation(&self, path: &Path, expected: &State) {
        let generation = verify_generation(&self.backups(), 17, PROFILE_ID).unwrap();
        assert_eq!(generation.layout.user_version, 1);
        assert_eq!(
            fs::read(path.with_file_name("config.yaml")).unwrap(),
            CONFIG
        );
        assert_eq!(
            fs::read(self.profile().join("config.yaml")).unwrap(),
            CONFIG
        );
        assert_eq!(&State::read(path), expected);
        assert_eq!(&State::read(&self.database()), expected);
    }
}

impl Drop for Profile {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[derive(Debug, PartialEq)]
struct State {
    clock: String,
    rows: Vec<Vec<Vec<Value>>>,
}

impl State {
    fn read(path: &Path) -> Self {
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        let clock = db
            .query_one(
                "SELECT last_successful_sync_utc FROM sync_account_status WHERE account_scope = ?1",
                [ACCOUNT],
                |r| r.get(0),
            )
            .unwrap();
        let mut rows = Vec::new();
        for name in [
            "sync_account_status",
            "sync_entries",
            "owned_albums",
            "sync_timestamp_repairs",
        ] {
            let mut query = db
                .prepare(&format!("SELECT rowid, * FROM {name} ORDER BY rowid"))
                .unwrap();
            let fields = query.column_count();
            let records = query
                .query_map([], |row| (0..fields).map(|i| row.get(i)).collect())
                .unwrap()
                .collect::<Result<Vec<_>, _>>()
                .unwrap();
            assert!(!records.is_empty());
            rows.push(records);
        }
        Self { clock, rows }
    }
}

#[test]
fn last_shipping_close_seals_the_original_yaml_and_wal_database_then_reopens_its_rows() {
    let p = Profile::new();
    let expected = p.copy_state("independent-reader", false);
    let before = p.family();
    let journal = SourceJournal::detect(&p.database()).unwrap();
    assert_eq!(journal, SourceJournal::QuiescentWal);
    assert_eq!(p.family(), before);
    let snapshot = p.admit(journal).unwrap();
    p.check_generation(&snapshot, &expected);
}

#[test]
fn paired_wal_preserves_a_committed_account_clock_absent_from_the_main_file() {
    let p = Profile::new();
    p.leave_committed_wal();
    let older = p.copy_state("main-only-control", false);
    let latest = p.copy_state("logical-source-control", true);
    assert_ne!(older.clock, NEW_CLOCK);
    assert_eq!(latest.clock, NEW_CLOCK);
    assert_eq!(older.rows[1..], latest.rows[1..]);
    let before = p.family();
    let journal = SourceJournal::detect(&p.database()).unwrap();
    assert_eq!(journal, SourceJournal::Wal);
    assert_eq!(p.family(), before);
    let snapshot = p.admit(journal).unwrap();
    p.check_generation(&snapshot, &latest);
}

fn initialized_wal(p: &Profile, journal: SourceJournal) -> ProfileStorage<InitializedWriter> {
    let lease = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    let (original, _) =
        ActiveConfigFile::open(lease.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    let (_, storage) = lease
        .initialize_storage(&original, journal, &p.backups(), 16, PROFILE_ID)
        .unwrap();
    storage
}

fn running_wal(p: &Profile, journal: SourceJournal) -> ProfileStorage<StorageWorker> {
    initialized_wal(p, journal).start().unwrap()
}

#[cfg(target_os = "linux")]
#[test]
fn private_start_refuses_an_aliased_or_replaced_wal_pair() {
    for (name, alias) in [
        (SIBLINGS[3], true),
        (SIBLINGS[3], false),
        (SIBLINGS[2], false),
    ] {
        let p = Profile::new();
        let storage = initialized_wal(&p, SourceJournal::QuiescentWal);
        let other = p.0.join("original");
        let source = p.profile().join(name);
        if alias {
            fs::hard_link(&source, &other).unwrap();
        } else {
            fs::rename(&source, &other).unwrap();
            fs::copy(&other, &source).unwrap();
        }
        assert!(storage.start().is_err(), "{name}, alias {alias}");
        assert!(other.is_file());
        assert!(p.profile().join("interrupted-wal.v1").is_file());
        PrivateProfileWriter::acquire(&p.profile()).unwrap();
    }
}

#[cfg(windows)]
mod ntfs {
    use super::*;

    #[test]
    fn private_start_requires_write_access_to_both_wal_files_for_flushing() {
        use std::os::windows::fs::OpenOptionsExt;

        for name in &SIBLINGS[2..4] {
            let p = Profile::new();
            let storage = initialized_wal(&p, SourceJournal::QuiescentWal);
            let path = p.profile().join(name);
            // SQLite already has write handles. Deny a new writable reopen
            // without closing SQLite or trying to rename its open files.
            let original = fs::metadata(&path).unwrap().permissions();
            let mut denied = original.clone();
            denied.set_readonly(true);
            fs::set_permissions(&path, denied).unwrap();
            let started = storage.start();
            fs::set_permissions(&path, original).unwrap();
            assert_eq!(started.err().unwrap().raw_os_error(), Some(5), "{name}");
            PrivateProfileWriter::acquire(&p.profile()).unwrap();
            verify_generation(&p.backups(), 16, PROFILE_ID).unwrap();
        }
        let p = Profile::new();
        let storage = initialized_wal(&p, SourceJournal::QuiescentWal);
        let blocker = fs::File::options()
            .read(true)
            .share_mode(5)
            .custom_flags(0x02000000) // FILE_FLAG_BACKUP_SEMANTICS for the directory.
            .open(p.profile())
            .unwrap();
        assert_eq!(storage.start().err().unwrap().raw_os_error(), Some(32));
        drop(blocker);
        PrivateProfileWriter::acquire(&p.profile()).unwrap();
        verify_generation(&p.backups(), 16, PROFILE_ID).unwrap();
    }

    #[test]
    fn flushing_a_live_index_preserves_sqlites_lock_and_the_original_pair() {
        let p = Profile::new();
        let storage = initialized_wal(&p, SourceJournal::QuiescentWal);
        let index = p.profile().join(SIBLINGS[3]);
        let probe = fs::File::options()
            .read(true)
            .write(true)
            .open(&index)
            .unwrap();
        // With the transaction idle SQLite still holds a shared lock on
        // byte 128. A separate NTFS handle cannot lock the whole file.
        let locked = || {
            assert!(matches!(
                probe.try_lock(),
                Err(fs::TryLockError::WouldBlock)
            ))
        };
        locked();
        let worker = storage.start().unwrap();
        locked();
        let stopped = worker.quiesce().unwrap();
        locked();
        for name in &SIBLINGS[2..4] {
            let source = p.profile().join(name);
            let error = fs::rename(&source, p.0.join(name)).unwrap_err();
            assert!(matches!(error.raw_os_error(), Some(5 | 32)), "{error}");
            assert!(source.is_file());
        }
        drop(stopped);
        probe.try_lock().unwrap();
    }

    #[test]
    fn a_full_size_zeroed_index_never_authorizes_a_committed_wal() {
        let p = Profile::new();
        p.leave_committed_wal();
        let index = p.profile().join(SIBLINGS[3]);
        let mut bytes = fs::read(&index).unwrap();
        assert!(bytes.len() >= 96 && bytes[..96].iter().any(|&b| b != 0));
        bytes.fill(0);
        fs::write(index, bytes).unwrap();
        let before = p.family();
        let directory = ConfigDirectory::open(&p.profile()).unwrap();
        let error = read_profile_clock(&directory, ACCOUNT).unwrap_err();
        assert_eq!(error.downcast_ref(), Some(&BackupError::UnsafeJournal));
        let error = p.admit(SourceJournal::Wal).unwrap_err();
        assert_eq!(error.cause, InitializationFailure::UnsafeJournal);
        assert_eq!(error.outcome, SourceOutcome::Unchanged);
        assert!(error.backup_path.is_none());
        assert_eq!(p.family(), before);
    }
}

#[cfg(target_os = "linux")]
fn index_lock_held(p: &Profile) -> bool {
    let path = p.profile().join(SIBLINGS[3]).canonicalize().unwrap();
    fs::read_dir("/proc/self/fd").unwrap().flatten().any(|fd| {
        fs::read_link(fd.path()).as_ref().ok() == Some(&path)
            && fs::read_to_string(Path::new("/proc/self/fdinfo").join(fd.file_name())).is_ok_and(
                |info| {
                    info.lines().any(|line| {
                        line.starts_with("lock:")
                            && line.contains("POSIX")
                            && line.contains("READ")
                            && line.ends_with(" 128 128")
                    })
                },
            )
    })
}

#[cfg(target_os = "linux")]
#[test]
fn flushing_the_index_keeps_sqlites_shared_dead_man_lock_until_close() {
    // Opening and then closing the SHM in this process would itself release
    // SQLite's POSIX locks. Inspect the existing descriptors through procfs.
    let p = Profile::new();
    assert!(!p.profile().join(SIBLINGS[3]).try_exists().unwrap());
    let worker = running_wal(&p, SourceJournal::QuiescentWal);
    assert!(index_lock_held(&p));
    let stopped = worker.quiesce().unwrap();
    assert!(index_lock_held(&p));
    drop(stopped);
    assert!(!index_lock_held(&p));
}

#[test]
fn empty_wal_and_zero_index_headers_still_require_inspection() {
    // Both observed interruption states, before and after extending SHM.
    for size in [3, 32 * 1024] {
        let p = Profile::new();
        fs::write(p.profile().join(SIBLINGS[2]), []).unwrap();
        fs::write(p.profile().join(SIBLINGS[3]), vec![0; size]).unwrap();
        let before = p.family();
        let directory = ConfigDirectory::open(&p.profile()).unwrap();
        let err = read_profile_clock(&directory, ACCOUNT).unwrap_err();
        assert_eq!(err.downcast_ref(), Some(&BackupError::UnsafeJournal));
        let err = p.admit(SourceJournal::Wal).unwrap_err();
        assert_eq!(err.cause, InitializationFailure::UnsafeJournal);
        assert_eq!(err.outcome, SourceOutcome::Unchanged);
        assert_eq!(p.family(), before);
    }
}

#[cfg(target_os = "linux")]
#[derive(Clone, Copy)]
enum Close {
    Checkpoint,
    Truncate,
    Preserve,
}

#[cfg(target_os = "linux")]
fn replaced_sidecar_on_close(name: &str, close: Close, identical: bool) {
    use std::io::Read;

    let p = Profile::new();
    let worker = running_wal(&p, SourceJournal::QuiescentWal);
    worker
        .handle()
        .try_record_successful_sync(ACCOUNT.into(), UtcTicks::parse_sql(NEW_CLOCK).unwrap())
        .unwrap()
        .wait()
        .unwrap();
    let drained = worker.quiesce().unwrap();
    let source = p.profile().join(name);
    let held = p.0.join("original");
    // Keep this descriptor open until SQLite closes to preserve POSIX locks.
    let mut probe = fs::File::open(&source).unwrap();
    let mut original = Vec::new();
    probe.read_to_end(&mut original).unwrap();
    assert!(index_lock_held(&p));
    fs::rename(&source, &held).unwrap();
    let replacement: &[u8] = if identical {
        &original
    } else {
        b"unrelated file"
    };
    fs::write(&source, replacement).unwrap();
    let result = match close {
        Close::Checkpoint => drained.final_checkpoint(17).map(|_| ()),
        Close::Truncate => drained.close_private(),
        Close::Preserve => drained.close_preserving_journal(),
    };
    assert_eq!(
        result,
        Err(CheckpointError::Close(BackupError::UnsafeJournal)),
        "{name}, replacement present: {}",
        source.exists()
    );
    drop(probe);
    assert_eq!(fs::read(&source).unwrap(), replacement);
    assert_eq!(fs::read(&held).unwrap(), original);
    assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 1);
    let directory = ConfigDirectory::open(&p.profile()).unwrap();
    assert!(read_profile_clock(&directory, ACCOUNT).is_err());
    fs::rename(&source, p.0.join("replacement")).unwrap();
    fs::rename(&held, &source).unwrap();
    assert_eq!(p.copy_state("restored", true).clock, NEW_CLOCK);
    assert_eq!(
        read_profile_clock(&directory, ACCOUNT)
            .unwrap()
            .unwrap()
            .format_sql(),
        NEW_CLOCK
    );
    assert!(p.profile().join("interrupted-wal.v1").exists());
}

#[cfg(target_os = "linux")]
#[test]
fn terminal_checkpoint_preserves_a_replaced_wal() {
    for close in [Close::Checkpoint, Close::Truncate] {
        for identical in [true, false] {
            replaced_sidecar_on_close(SIBLINGS[2], close, identical);
        }
    }
}

#[cfg(target_os = "linux")]
#[test]
fn terminal_checkpoint_preserves_a_replaced_shm() {
    for close in [Close::Checkpoint, Close::Truncate] {
        for identical in [true, false] {
            replaced_sidecar_on_close(SIBLINGS[3], close, identical);
        }
    }
}

#[cfg(target_os = "linux")]
#[test]
fn ordinary_close_refuses_replaced_wal_files_without_truncating_them() {
    for name in &SIBLINGS[2..=3] {
        for identical in [true, false] {
            replaced_sidecar_on_close(name, Close::Preserve, identical);
        }
    }
}

#[cfg(target_os = "linux")]
#[test]
fn ordinary_close_leaves_the_committed_wal_for_the_next_reader() {
    let p = Profile::new();
    let worker = running_wal(&p, SourceJournal::QuiescentWal);
    worker
        .handle()
        .try_record_successful_sync(ACCOUNT.into(), UtcTicks::parse_sql(NEW_CLOCK).unwrap())
        .unwrap()
        .wait()
        .unwrap();
    let drained = worker.quiesce().unwrap();
    assert!(index_lock_held(&p));
    drained.close_preserving_journal().unwrap();
    assert!(!index_lock_held(&p));
    assert_eq!(
        SourceJournal::detect(&p.database()).unwrap(),
        SourceJournal::Wal
    );
    assert_ne!(p.copy_state("main-only", false).clock, NEW_CLOCK);
    assert_eq!(p.copy_state("with-wal", true).clock, NEW_CLOCK);
    assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 1);
}

#[cfg(target_os = "linux")]
#[test]
fn settings_handoffs_require_the_original_wal_pair() {
    use ifw_persistence::initialization::ContinueError;

    for publish in [true, false] {
        let p = Profile::new();
        let lease = PrivateProfileWriter::acquire(&p.profile()).unwrap();
        let (original, decoded) =
            ActiveConfigFile::open(lease.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
        let mut edit = decoded.into_editable().unwrap();
        edit.set_retry_max_attempts(12);
        let save = edit.prepare_save().unwrap();
        let (_, writer) = lease
            .initialize_storage(
                &original,
                SourceJournal::QuiescentWal,
                &p.backups(),
                16,
                PROFILE_ID,
            )
            .unwrap();
        let mut drained = writer.start().unwrap().quiesce().unwrap();
        let sealed = drained.backup(17).unwrap();
        let applied = if publish {
            drained
                .prepare_settings_publication(&sealed, &save)
                .unwrap();
            Some(
                drained
                    .complete_settings_publication(17, save.proposed_sha256())
                    .unwrap(),
            )
        } else {
            drained.stage_settings(&sealed, &save).unwrap();
            drained.begin_discard(17).unwrap();
            None
        };
        let source = p.profile().join(SIBLINGS[3]);
        let held = p.0.join("original");
        fs::rename(&source, &held).unwrap();
        fs::write(&source, b"unrelated file").unwrap();
        let expected = CheckpointError::Close(BackupError::UnsafeJournal);
        if let Some(applied) = applied {
            assert_eq!(
                drained.close_for_published_restart(&applied).err(),
                Some(expected)
            );
        } else {
            let failure = drained.continue_after_discard(17).err().unwrap();
            assert_eq!(failure.cause, ContinueError::Verify(expected));
            assert!(PrivateProfileWriter::acquire(&p.profile()).is_err());
            fs::rename(&source, p.0.join("replacement")).unwrap();
            fs::rename(&held, &source).unwrap();
            let resumed = failure.drained.continue_after_discard(17).unwrap();
            assert!(!p.profile().join("interrupted-wal.v1").try_exists().unwrap());
            assert!(index_lock_held(&p));
            resumed.quiesce().unwrap().final_checkpoint(18).unwrap();
            assert_eq!(
                SourceJournal::detect(&p.database()).unwrap(),
                SourceJournal::QuiescentWal
            );
            continue;
        }
        assert_eq!(fs::read(&source).unwrap(), b"unrelated file");
        assert!(held.exists());
    }
}

#[test]
fn terminal_checkpoint_closes_the_wal_before_a_cold_start() {
    let p = Profile::new();
    p.leave_committed_wal();
    let before = p.copy_state("before", true);
    let worker = running_wal(&p, SourceJournal::Wal);
    let updated = UtcTicks::parse_sql("2026-04-25T17:16:15.7654322+00:00").unwrap();
    worker
        .handle()
        .try_record_successful_sync(ACCOUNT.into(), updated)
        .unwrap()
        .wait()
        .unwrap();
    let drained = worker.quiesce().unwrap();
    let saved = drained.final_checkpoint(17).unwrap();
    assert_eq!(
        SourceJournal::detect(&p.database()).unwrap(),
        SourceJournal::QuiescentWal
    );
    for sibling in &SIBLINGS[2..] {
        assert!(!p.profile().join(sibling).try_exists().unwrap());
    }
    let latest = p.copy_state("after-cold-start", false);
    assert_eq!(latest.clock, updated.format_sql());
    assert_eq!(latest.rows[1..], before.rows[1..]);
    assert_eq!(
        State::read(&p.backups().join("ifw-backup-0000000000000011/snapshot.db")),
        latest
    );
    assert_eq!(
        verify_generation(&p.backups(), 17, PROFILE_ID).unwrap(),
        saved
    );
    let selected = ConfigDirectory::open(&p.profile()).unwrap();
    assert_eq!(
        read_profile_clock(&selected, ACCOUNT).unwrap(),
        Some(updated)
    );
    assert_eq!(
        SourceJournal::detect(&p.database()).unwrap(),
        SourceJournal::QuiescentWal
    );
    let owner = PrivateProfileWriter::acquire_selected(&selected).unwrap();
    let (original, _) =
        ActiveConfigFile::open(owner.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    let (_, storage) = owner
        .initialize_storage(
            &original,
            SourceJournal::QuiescentWal,
            &p.backups(),
            18,
            PROFILE_ID,
        )
        .unwrap();
    let worker = storage.start().unwrap();
    assert_eq!(
        worker
            .handle()
            .try_get_last_successful_sync(ACCOUNT.into())
            .unwrap()
            .wait()
            .unwrap(),
        Some(updated)
    );
    worker.quiesce().unwrap().final_checkpoint(19).unwrap();
    assert_eq!(p.copy_state("second-start", false), latest);
    verify_generation(&p.backups(), 19, PROFILE_ID).unwrap();
}

#[test]
fn private_close_keeps_idle_and_changed_profiles_without_an_extra_backup() {
    for changed in [false, true] {
        let p = Profile::new();
        let prior = p.copy_state("prior", false);
        let worker = running_wal(&p, SourceJournal::QuiescentWal);
        if changed {
            worker
                .handle()
                .try_record_successful_sync(ACCOUNT.into(), UtcTicks::parse_sql(NEW_CLOCK).unwrap())
                .unwrap()
                .wait()
                .unwrap();
        }
        worker.quiesce().unwrap().close_private().unwrap();
        assert_eq!(
            SourceJournal::detect(&p.database()).unwrap(),
            SourceJournal::QuiescentWal
        );
        assert_eq!(
            p.copy_state("closed", false).clock,
            if changed { NEW_CLOCK } else { &prior.clock }
        );
        assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 1);
        verify_generation(&p.backups(), 16, PROFILE_ID).unwrap();
    }
}

#[test]
fn terminal_checkpoint_refuses_a_reader_holding_back_the_latest_commit() {
    let p = Profile::new();
    let worker = running_wal(&p, SourceJournal::QuiescentWal);
    let reader =
        Connection::open_with_flags(p.database(), OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    reader
        .execute_batch("BEGIN; SELECT * FROM sync_account_status")
        .unwrap();
    worker
        .handle()
        .try_record_successful_sync(ACCOUNT.into(), UtcTicks::parse_sql(NEW_CLOCK).unwrap())
        .unwrap()
        .wait()
        .unwrap();
    let drained = worker.quiesce().unwrap();
    assert_eq!(
        drained.final_checkpoint(17),
        Err(CheckpointError::Close(BackupError::Busy))
    );
    #[cfg(target_os = "linux")]
    {
        assert!(index_lock_held(&p));
    }
    assert!(!p.profile().join("interrupted-wal.v1").try_exists().unwrap());
    reader.close().unwrap();
    verify_generation(&p.backups(), 17, PROFILE_ID).unwrap();
    let journal = SourceJournal::detect(&p.database()).unwrap();
    assert_eq!(journal, SourceJournal::Wal);
    let owner = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    assert_eq!(
        owner
            .read_profile_clock(ACCOUNT)
            .unwrap()
            .unwrap()
            .format_sql(),
        NEW_CLOCK
    );
}

#[test]
fn terminal_checkpoint_requires_the_last_close_even_after_truncation() {
    let p = Profile::new();
    p.leave_committed_wal();
    let worker = running_wal(&p, SourceJournal::Wal);
    let reader =
        Connection::open_with_flags(p.database(), OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    reader
        .execute_batch("SELECT * FROM sync_account_status")
        .unwrap();
    assert_eq!(
        worker.quiesce().unwrap().final_checkpoint(17),
        Err(CheckpointError::Close(BackupError::UnsafeJournal))
    );
    assert_eq!(
        fs::metadata(p.profile().join(SIBLINGS[2])).unwrap().len(),
        0
    );
    #[cfg(target_os = "linux")]
    {
        assert!(index_lock_held(&p));
    }
    reader.close().unwrap();
    assert_eq!(p.copy_state("checkpointed", false).clock, NEW_CLOCK);
    verify_generation(&p.backups(), 17, PROFILE_ID).unwrap();
}

#[test]
fn terminal_checkpoint_refuses_reserved_settings_before_backup() {
    let p = Profile::new();
    let drained = running_wal(&p, SourceJournal::QuiescentWal)
        .quiesce()
        .unwrap();
    fs::create_dir(p.profile().join("settings-transactions")).unwrap();
    assert_eq!(
        drained.final_checkpoint(17),
        Err(CheckpointError::Profile(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    );
    assert!(!p.backups().join("ifw-backup-0000000000000011").exists());
}

#[test]
fn damaged_committed_wal_never_replaces_the_clock_with_the_main_file() {
    for damage in ["truncate", "page", "header", "index"] {
        let p = Profile::new();
        p.leave_committed_wal();
        let target = p
            .profile()
            .join(SIBLINGS[if damage == "index" { 3 } else { 2 }]);
        let mut bytes = fs::read(&target).unwrap();
        match damage {
            "truncate" => {
                bytes.pop();
            }
            "page" => *bytes.last_mut().unwrap() ^= 1,
            "header" => bytes[24] ^= 1,
            "index" => bytes[40] ^= 1,
            _ => unreachable!(),
        }
        fs::write(target, bytes).unwrap();
        let before = p.family();
        let directory = ConfigDirectory::open(&p.profile()).unwrap();
        for _ in 0..2 {
            // Even a read-only pager could rebuild the index and erase the
            // original committed frame count before startup sees it.
            let err = read_profile_clock(&directory, ACCOUNT).unwrap_err();
            assert_eq!(err.downcast_ref(), Some(&BackupError::UnsafeJournal));
            let owner = PrivateProfileWriter::acquire(&p.profile()).unwrap();
            assert!(owner.read_profile_clock(ACCOUNT).is_err());
            #[cfg(target_os = "linux")]
            {
                let err = owner
                    .plan_source_rebind(ACCOUNT, "/media/old", "/media/new")
                    .unwrap_err();
                assert_eq!(err.downcast_ref(), Some(&BackupError::UnsafeJournal));
            }
            drop(owner);
            let err = p.admit(SourceJournal::Wal).unwrap_err();
            assert_eq!(err.cause, InitializationFailure::UnsafeJournal);
            assert_eq!(err.outcome, SourceOutcome::Unchanged);
            assert!(err.backup_path.is_none());
            assert_eq!(p.family(), before);
            assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 0);
        }
    }
}

#[test]
fn committed_wal_check_accepts_checkpoint_truncation_and_an_uncommitted_tail() {
    for truncate in [true, false] {
        let p = Profile::new();
        p.leave_committed_wal();
        let expected = p.copy_state("latest", true);
        let wal = p.profile().join(SIBLINGS[2]);
        let committed_len = fs::metadata(&wal).unwrap().len();
        let db = Connection::open(p.database()).unwrap();
        db.set_db_config(DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE, true)
            .unwrap();
        if truncate {
            db.execute_batch("PRAGMA wal_checkpoint(TRUNCATE)").unwrap();
            assert_eq!(fs::metadata(&wal).unwrap().len(), 0);
        } else {
            // A second transaction can leave partial bytes beyond mxFrame.
            db.execute_batch("BEGIN IMMEDIATE; DELETE FROM sync_account_status")
                .unwrap();
            db.cache_flush().unwrap();
            db.execute_batch("ROLLBACK").unwrap();
        }
        db.close().unwrap();
        if !truncate {
            let file = fs::OpenOptions::new().write(true).open(&wal).unwrap();
            assert!(file.metadata().unwrap().len() > committed_len);
            file.set_len(file.metadata().unwrap().len() - 1).unwrap();
        }
        let directory = ConfigDirectory::open(&p.profile()).unwrap();
        assert!(read_profile_clock(&directory, ACCOUNT).unwrap().is_some());
        let backup = p.admit(SourceJournal::Wal).unwrap();
        p.check_generation(&backup, &expected);
    }
}

#[test]
fn an_older_closed_wal_database_retains_its_pre_migration_layout_in_the_sealed_pair() {
    let p = Profile::new();
    let previous = p.copy_state("independent-reader", false);
    Connection::open(p.database())
        .unwrap()
        .execute_batch("DROP TABLE sync_account_status; PRAGMA user_version=0")
        .unwrap();
    assert!(p.family()[2..].iter().all(Option::is_none));
    let journal = SourceJournal::detect(&p.database()).unwrap();
    assert_eq!(journal, SourceJournal::QuiescentWal);
    let path = p.admit(journal).unwrap();
    let generation = verify_generation(&p.backups(), 17, PROFILE_ID).unwrap();
    assert_eq!(generation.layout.user_version, 0);
    assert!(!generation.layout.has_account_status);
    assert_eq!(
        fs::read(path.with_file_name("config.yaml")).unwrap(),
        CONFIG
    );
    let saved = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    assert_eq!(
        saved
            .query_one("PRAGMA user_version", [], |r| r.get::<_, i64>(0))
            .unwrap(),
        0
    );
    assert_eq!(
        saved
            .query_one(
                "SELECT count(*) FROM sqlite_schema WHERE name='sync_account_status'",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
        0
    );
    let expected_clock: String = saved.query_one(
        "SELECT max(last_synchronized_at_utc) FROM sync_entries WHERE account_scope=?1 AND status=0",
        [ACCOUNT], |r| r.get(0),
    ).unwrap();
    let current =
        Connection::open_with_flags(p.database(), OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
    assert_eq!(
        current
            .query_one("PRAGMA user_version", [], |r| r.get::<_, i64>(0))
            .unwrap(),
        1
    );
    drop(current);
    let after = State::read(&p.database());
    assert_eq!(after.clock, expected_clock);
    assert_eq!(after.rows[1..], previous.rows[1..]);
}

#[test]
fn refusal_preserves_the_closed_source_and_the_reserved_backup() {
    for (case, expected_cause) in [
        (
            "occupied",
            InitializationFailure::Backup(BackupError::Collision),
        ),
        (
            "unknown-version",
            InitializationFailure::Source(SnapshotError::UnsupportedVersion(99)),
        ),
        (
            "unknown-catalog",
            InitializationFailure::Source(SnapshotError::UnsupportedSchema),
        ),
    ] {
        let p = Profile::new();
        let occupied = p.backups().join("ifw-backup-0000000000000011");
        match case {
            "occupied" => {
                private_directory(&occupied).unwrap();
                fs::write(occupied.join("existing"), b"keep").unwrap();
            }
            "unknown-version" => Connection::open(p.database())
                .unwrap()
                .execute_batch("PRAGMA user_version=99")
                .unwrap(),
            "unknown-catalog" => Connection::open(p.database())
                .unwrap()
                .execute_batch("CREATE TABLE unknown_table(value INTEGER)")
                .unwrap(),
            _ => unreachable!(),
        }
        let before = p.family();
        assert!(before[2..].iter().all(Option::is_none));
        let journal = SourceJournal::detect(&p.database()).unwrap();
        assert_eq!(journal, SourceJournal::QuiescentWal);
        let error = p.admit(journal).unwrap_err();
        assert_eq!(error.cause, expected_cause, "{case}");
        assert_eq!(error.outcome, SourceOutcome::Unchanged, "{case}");
        assert!(error.backup_path.is_none(), "{case}");
        assert_eq!(p.family(), before, "{case}");
        if case == "occupied" {
            assert_eq!(fs::read(occupied.join("existing")).unwrap(), b"keep");
            assert_eq!(fs::read_dir(&occupied).unwrap().count(), 1);
        } else {
            assert!(!occupied.try_exists().unwrap(), "{case}");
        }
    }
}

#[test]
fn incomplete_companions_are_refused_even_if_the_database_was_previously_selected() {
    for missing in ["sync-state.db-wal", "sync-state.db-shm"] {
        let p = Profile::new();
        let closed = SourceJournal::detect(&p.database()).unwrap();
        p.leave_committed_wal();
        fs::remove_file(p.profile().join(missing)).unwrap();
        let before = p.family();
        assert!(SourceJournal::detect(&p.database()).is_err());
        let error = p.admit(closed).unwrap_err();
        assert_eq!(error.outcome, SourceOutcome::Unchanged);
        assert!(error.backup_path.is_none());
        assert_eq!(p.family(), before);
        assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 0);
    }
}

#[cfg(target_os = "linux")]
#[test]
fn separated_pair_cannot_look_like_a_quiescent_database_on_restart() {
    let p = Profile::new();
    let worker = running_wal(&p, SourceJournal::QuiescentWal);
    worker
        .handle()
        .try_record_successful_sync(ACCOUNT.into(), UtcTicks::parse_sql(NEW_CLOCK).unwrap())
        .unwrap()
        .wait()
        .unwrap();
    let drained = worker.quiesce().unwrap();
    for name in &SIBLINGS[1..=3] {
        fs::rename(p.profile().join(name), p.0.join(name)).unwrap();
    }
    assert!(drained.close_preserving_journal().is_err());
    // The operator finds only the main file first. Its header still looks clean.
    fs::rename(p.0.join(SIBLINGS[1]), p.database()).unwrap();
    assert_eq!(
        SourceJournal::detect(&p.database()).unwrap(),
        SourceJournal::QuiescentWal
    );
    let marker = p.profile().join("interrupted-wal.v1");
    let receipt = fs::read(&marker).unwrap();
    let before = p.family();
    let profile = ConfigDirectory::open(&p.profile()).unwrap();
    assert!(read_profile_clock(&profile, ACCOUNT).is_err());
    assert!(p.admit(SourceJournal::QuiescentWal).is_err());
    {
        let mut writer = PrivateProfileWriter::acquire_selected(&profile).unwrap();
        assert!(writer.read_profile_clock(ACCOUNT).is_err());
        assert!(writer.settings_save_clock(None).is_err());
        assert!(writer.detect_storage_journal().is_err());
    }
    assert_eq!(p.family(), before);
    assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 1);
    for name in &SIBLINGS[2..=3] {
        fs::rename(p.0.join(name), p.profile().join(name)).unwrap();
    }
    for bad in [
        vec![],
        receipt[..receipt.len() - 1].to_vec(),
        vec![0; receipt.len() + 1],
    ] {
        fs::write(&marker, &bad).unwrap();
        assert!(read_profile_clock(&profile, ACCOUNT).is_err());
        assert!(p.admit(SourceJournal::Wal).is_err());
        assert_eq!(fs::read(&marker).unwrap(), bad);
    }
    fs::write(&marker, &receipt).unwrap();
    assert_eq!(
        read_profile_clock(&profile, ACCOUNT)
            .unwrap()
            .unwrap()
            .format_sql(),
        NEW_CLOCK
    );
    assert_eq!(fs::read(&marker).unwrap(), receipt);
    let mut writer = PrivateProfileWriter::acquire_selected(&profile).unwrap();
    assert_eq!(writer.detect_storage_journal().unwrap(), SourceJournal::Wal);
    assert!(!marker.try_exists().unwrap());
}

#[cfg(target_os = "linux")]
#[test]
fn a_failed_wal_start_protects_the_prior_commit_from_a_stale_restart() {
    for start in [false, true] {
        let p = Profile::new();
        p.leave_committed_wal();
        let storage = initialized_wal(&p, SourceJournal::Wal);
        for name in &SIBLINGS[2..=3] {
            fs::rename(p.profile().join(name), p.0.join(name)).unwrap();
        }
        if start {
            assert!(storage.start().is_err());
        } else {
            drop(storage);
        }
        let profile = ConfigDirectory::open(&p.profile()).unwrap();
        assert!(read_profile_clock(&profile, ACCOUNT).is_err());
        assert!(p.admit(SourceJournal::QuiescentWal).is_err());
        for name in &SIBLINGS[2..=3] {
            fs::rename(p.0.join(name), p.profile().join(name)).unwrap();
        }
        assert_eq!(
            read_profile_clock(&profile, ACCOUNT)
                .unwrap()
                .unwrap()
                .format_sql(),
            NEW_CLOCK
        );
    }
}

#[cfg(target_os = "linux")]
#[test]
fn abandoned_private_session_marks_a_displaced_pair_before_unlocking() {
    for drained in [false, true] {
        let p = Profile::new();
        let worker = running_wal(&p, SourceJournal::QuiescentWal);
        worker
            .handle()
            .try_record_successful_sync(ACCOUNT.into(), UtcTicks::parse_sql(NEW_CLOCK).unwrap())
            .unwrap()
            .wait()
            .unwrap();
        for name in &SIBLINGS[2..=3] {
            fs::rename(p.profile().join(name), p.0.join(name)).unwrap();
        }
        if drained {
            drop(worker.quiesce().unwrap());
        } else {
            drop(worker);
        }
        assert!(p.profile().join("interrupted-wal.v1").is_file());
        assert!(p.admit(SourceJournal::QuiescentWal).is_err());
        for name in &SIBLINGS[2..=3] {
            fs::rename(p.0.join(name), p.profile().join(name)).unwrap();
        }
        assert_eq!(p.copy_state("with-wal", true).clock, NEW_CLOCK);
        PrivateProfileWriter::acquire(&p.profile()).unwrap();
    }
}

#[cfg(target_os = "linux")]
#[test]
fn private_backup_rejects_missing_wal_before_sealing_an_export() {
    let p = Profile::new();
    let mut drained = running_wal(&p, SourceJournal::QuiescentWal)
        .quiesce()
        .unwrap();
    for name in &SIBLINGS[2..=3] {
        fs::rename(p.profile().join(name), p.0.join(name)).unwrap();
    }
    assert_eq!(
        drained.backup(17),
        Err(CheckpointError::Close(BackupError::UnsafeJournal))
    );
    assert!(p.profile().join("interrupted-wal.v1").is_file());
    assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 1);
}

#[cfg(target_os = "linux")]
#[test]
fn existing_wal_is_protected_between_detection_and_initialization() {
    for case in ["abandon", "initialize", "reselect", "replace"] {
        let p = Profile::new();
        p.leave_committed_wal();
        let profile = ConfigDirectory::open(&p.profile()).unwrap();
        let mut writer = PrivateProfileWriter::acquire(&p.profile()).unwrap();
        let (original, _) =
            ActiveConfigFile::open(writer.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
        let mode = writer.detect_storage_journal().unwrap();
        assert_eq!(mode, SourceJournal::Wal);
        for name in &SIBLINGS[2..=3] {
            fs::rename(p.profile().join(name), p.0.join(name)).unwrap();
            if case == "replace" {
                fs::copy(p.0.join(name), p.profile().join(name)).unwrap();
            }
        }
        match case {
            "abandon" => drop(writer),
            "reselect" => {
                assert!(writer.detect_storage_journal().is_err());
                drop(writer);
            }
            _ => {
                assert!(
                    writer
                        .initialize_storage(&original, mode, &p.backups(), 17, PROFILE_ID)
                        .is_err()
                );
            }
        }
        assert!(read_profile_clock(&profile, ACCOUNT).is_err(), "{case}");
        assert!(p.admit(SourceJournal::QuiescentWal).is_err());
        assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 0);
        for name in &SIBLINGS[2..=3] {
            fs::rename(p.0.join(name), p.profile().join(name)).unwrap();
        }
        assert_eq!(
            read_profile_clock(&profile, ACCOUNT)
                .unwrap()
                .unwrap()
                .format_sql(),
            NEW_CLOCK
        );
        let receipt = p.admit(SourceJournal::Wal).unwrap();
        assert!(receipt.exists());
        assert!(!p.profile().join("interrupted-wal.v1").exists());
    }
}
