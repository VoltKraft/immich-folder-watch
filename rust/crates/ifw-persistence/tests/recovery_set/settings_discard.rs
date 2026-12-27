use super::{
    CONFIG, CheckpointError, ConfigFileError, ID, OTHER_ID, PrivateProfileWriter, Profile,
    RecoveryError, SourceJournal, initialize_profile_session, settings_worker, verify_generation,
    verify_settings_stage,
};
use ifw_persistence::{
    initialization::ProfileStorage,
    recovery::{SettingsDiscard, VerifiedSettingsStage},
    worker::StorageShutdown,
};
use safe_fs::FileIdentity;
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File},
    io::{Read, Seek},
    path::{Path, PathBuf},
};

// This lexical source label is independent of the filesystem spelling of the
// test profile, which can include an unresolved short name on Windows.
const SOURCE_ROOT: &str = if cfg!(windows) {
    r"C:\IFW-SYNTHETIC"
} else {
    "/IFW-SYNTHETIC"
};

fn staged() -> (
    Profile,
    ProfileStorage<StorageShutdown>,
    PathBuf,
    VerifiedSettingsStage,
) {
    let p = Profile::new();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let generation = worker.backup(2).unwrap();
    let expected = worker.stage_settings(&generation, &save).unwrap();
    let area = p.backups().join("ifw-settings-0000000000000002");
    (p, worker, area, expected)
}

#[test]
fn begin_clears_only_the_witnessed_copy_and_resume_confirms_the_same_object_after_restart() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "settings_discard::begin_clears_only_the_witnessed_copy_and_resume_confirms_the_same_object_after_restart",
    ) {
        return;
    }
    let (p, worker, area, stage) = staged();
    let proposed = area.join("proposed.yaml");
    let witness = area.join("proposed.witness");
    let discarded = area.join("discarding.yaml");
    let receipt = area.join("settings.manifest");
    let mut reader = File::open(&proposed).unwrap();
    let original_id = FileIdentity::from_file(&reader).unwrap();
    let manifest = fs::read(&receipt).unwrap();
    let manifest_id = FileIdentity::from_file(&File::open(&receipt).unwrap()).unwrap();
    let mut bytes = Vec::new();
    reader.read_to_end(&mut bytes).unwrap();
    assert_eq!(stage.proposed.sha256[..], Sha256::digest(&bytes)[..]);
    assert!(matches!(worker.resume_discard(2).unwrap(),SettingsDiscard::NotStarted(s) if s==stage));
    assert_eq!(fs::read(&proposed).unwrap(), bytes);
    assert!(matches!(worker.begin_discard(2).unwrap(),SettingsDiscard::Discarded(s) if s==stage));
    assert_eq!(
        worker.begin_discard(2),
        Err(CheckpointError::Recovery(RecoveryError::DiscardInProgress))
    );
    drop(worker);
    let new_owner = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    assert!(
        matches!(new_owner.resume_discard(&p.backups(),2,ID).unwrap(),SettingsDiscard::Discarded(s) if s==stage)
    );
    reader.rewind().unwrap();
    assert_eq!(reader.read(&mut [0; 1]).unwrap(), 0);
    for path in [witness, discarded] {
        let file = File::open(path).unwrap();
        assert_eq!(FileIdentity::from_file(&file).unwrap(), original_id);
        assert_eq!(file.metadata().unwrap().len(), 0);
    }
    assert_eq!(
        FileIdentity::from_file(&File::open(&receipt).unwrap()).unwrap(),
        manifest_id
    );
    assert_eq!(fs::read(receipt).unwrap(), manifest);
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    assert!(!proposed.exists());
    assert!(!p.profile().join("settings-transactions").exists());
    assert_eq!(
        verify_settings_stage(&p.backups(), 2, ID),
        Err(RecoveryError::IncompleteSet)
    );
    assert_eq!(
        verify_generation(&p.backups(), 2, ID).unwrap(),
        stage.generation
    );
}

#[test]
fn a_restarted_owner_requires_the_exact_source_and_generation_before_resuming_a_recorded_discard() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "settings_discard::a_restarted_owner_requires_the_exact_source_and_generation_before_resuming_a_recorded_discard",
    ) {
        return;
    }
    let (p, worker, area, stage) = staged();
    let original = area.join("proposed.yaml");
    let pending = area.join("discarding.yaml");
    let witness = area.join("proposed.witness");
    let bytes = fs::read(&original).unwrap();
    // An acknowledged rename before the first truncate is an allowed restart state.
    fs::rename(&original, &pending).unwrap();
    let saved = p.0.join("held-original.yaml");
    fs::rename(p.config(), &saved).unwrap();
    fs::write(p.config(), CONFIG).unwrap();
    assert_eq!(
        worker.resume_discard(2),
        Err(CheckpointError::Profile(ConfigFileError::DifferentOriginal))
    );
    drop(worker);
    let owner = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    assert_eq!(
        owner.resume_discard(&p.backups(), 2, OTHER_ID),
        Err(CheckpointError::Recovery(RecoveryError::WrongGeneration))
    );
    let reservation = p.profile().join("settings-transactions");
    fs::write(&reservation, b"pending").unwrap();
    assert_eq!(
        owner.resume_discard(&p.backups(), 2, ID),
        Err(CheckpointError::Profile(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    );
    fs::remove_file(&reservation).unwrap();
    fs::write(p.config(), b"changed configuration").unwrap();
    assert_eq!(
        owner.resume_discard(&p.backups(), 2, ID),
        Err(CheckpointError::Recovery(RecoveryError::ContentMismatch))
    );
    assert_eq!(fs::read(&pending).unwrap(), bytes);
    assert_eq!(fs::read(&witness).unwrap(), bytes);
    fs::write(p.config(), CONFIG).unwrap();
    assert!(
        matches!(owner.resume_discard(&p.backups(),2,ID).unwrap(),SettingsDiscard::Discarded(s) if s==stage)
    );
}

#[test]
fn discard_refuses_unrecognized_content_inventory_and_foreign_files_even_with_equal_bytes() {
    let (p, worker, area, stage) = staged();
    let proposed = area.join("proposed.yaml");
    let pending = area.join("discarding.yaml");
    let witness = area.join("proposed.witness");
    let bytes = fs::read(&proposed).unwrap();
    fs::write(&pending, &bytes).unwrap();
    assert_eq!(
        worker.begin_discard(2),
        Err(CheckpointError::Recovery(RecoveryError::IncompleteSet))
    );
    assert_eq!(fs::read(&pending).unwrap(), bytes);
    fs::remove_file(&pending).unwrap();
    fs::rename(&proposed, &pending).unwrap();
    let original = p.0.join("original-payload");
    fs::rename(&pending, &original).unwrap();
    fs::copy(&witness, &pending).unwrap();
    assert_eq!(
        worker.resume_discard(2),
        Err(CheckpointError::Recovery(RecoveryError::InvalidFile))
    );
    assert_eq!(fs::read(&pending).unwrap(), bytes);
    let original_witness = p.0.join("original-witness");
    fs::rename(&witness, &original_witness).unwrap();
    fs::hard_link(&pending, &witness).unwrap();
    assert_eq!(
        worker.resume_discard(2),
        Err(CheckpointError::Recovery(RecoveryError::InvalidFile))
    );
    fs::remove_file(&pending).unwrap();
    fs::remove_file(&witness).unwrap();
    fs::rename(original, &pending).unwrap();
    fs::rename(original_witness, &witness).unwrap();
    let mut changed = bytes.clone();
    changed[0] ^= 1;
    fs::write(&witness, &changed).unwrap();
    assert_eq!(
        worker.resume_discard(2),
        Err(CheckpointError::Recovery(RecoveryError::ContentMismatch))
    );
    assert_eq!(fs::read(&pending).unwrap(), changed);
    assert_eq!(
        verify_generation(&p.backups(), 2, ID).unwrap(),
        stage.generation
    );
    drop(worker);
    let (_, external) = initialize_profile_session(
        &p.profile(),
        SourceJournal::Rollback,
        &p.backups(),
        3,
        ID,
        Sha256::digest(CONFIG).into(),
    )
    .unwrap();
    let external = external.start().unwrap().quiesce().unwrap();
    assert_eq!(
        external.begin_discard(2),
        Err(CheckpointError::WriterLeaseRequired)
    );
    assert_eq!(
        external.resume_discard(2),
        Err(CheckpointError::WriterLeaseRequired)
    );
}

#[test]
fn continuation_checks_all_stages_and_retains_its_owner_after_refusal() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "settings_discard::continuation_checks_all_stages_and_retains_its_owner_after_refusal",
    ) {
        return;
    }
    use ifw_persistence::initialization::ContinueError;
    let (p, mut worker, first, _) = staged();
    let directory = super::ConfigDirectory::open(&p.profile()).unwrap();
    let (_, decoded) = super::ActiveConfigFile::open(
        directory.directory(),
        super::LegacyTextProfile::IcuUnicode15_1,
    )
    .unwrap();
    let mut draft = decoded.into_editable().unwrap();
    draft.set_retry_max_attempts(17);
    let save = draft.prepare_save().unwrap();
    let generation = worker.backup(3).unwrap();
    worker.stage_settings(&generation, &save).unwrap();
    worker.begin_discard(3).unwrap();
    let held = match worker.continue_after_discard(3) {
        Err(f) => f,
        _ => panic!("another proposal is still prepared"),
    };
    assert_eq!(
        held.cause,
        ContinueError::Verify(CheckpointError::Recovery(RecoveryError::IncompleteSet))
    );
    assert!(PrivateProfileWriter::acquire(&p.profile()).is_err());
    let worker = held.drained;
    std::fs::rename(first.join("proposed.yaml"), first.join("discarding.yaml")).unwrap();
    let worker = worker.continue_after_discard(2).err().unwrap().drained;
    assert!(
        std::fs::metadata(first.join("discarding.yaml"))
            .unwrap()
            .len()
            > 0
    );
    worker.resume_discard(2).unwrap();
    let worker = worker.continue_after_discard(4).err().unwrap().drained;
    let active = first.join("discarding.yaml");
    let held = first.with_extension("original");
    std::fs::rename(&active, &held).unwrap();
    std::fs::write(&active, []).unwrap();
    let worker = worker.continue_after_discard(3).err().unwrap().drained;
    assert_eq!(std::fs::metadata(&active).unwrap().len(), 0);
    std::fs::remove_file(&active).unwrap();
    std::fs::rename(held, active).unwrap();
    std::fs::write(p.config(), b"another config").unwrap();
    let worker = worker.continue_after_discard(3).err().unwrap().drained;
    std::fs::write(p.config(), CONFIG).unwrap();
    // A replacement with the original content must also refuse admission.
    let held = p.0.join("original-config");
    std::fs::rename(p.config(), &held).unwrap();
    std::fs::write(p.config(), CONFIG).unwrap();
    let worker = worker.continue_after_discard(3).err().unwrap().drained;
    std::fs::remove_file(p.config()).unwrap();
    std::fs::rename(held, p.config()).unwrap();
    let resumed = worker.continue_after_discard(3).unwrap();
    assert!(PrivateProfileWriter::acquire(&p.profile()).is_err());
    let next = resumed.quiesce().unwrap();
    let refused = next.continue_after_discard(3).err().unwrap();
    assert_eq!(
        refused.cause,
        ContinueError::Verify(CheckpointError::Recovery(RecoveryError::WrongGeneration))
    );
    drop(refused);
    PrivateProfileWriter::acquire(&p.profile()).unwrap();
}

#[test]
fn continued_queue_keeps_album_authority_clock_and_failed_write_count() {
    use ifw_persistence::worker::{MappingSource, SubmitError, UtcTicks};
    let p = Profile::new();
    let profile = super::LegacyTextProfile::IcuUnicode15_1;
    let lease = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    let (original, decoded) = super::ActiveConfigFile::open(lease.directory(), profile).unwrap();
    let (_, owner) = lease
        .initialize_storage(&original, SourceJournal::Rollback, &p.backups(), 1, ID)
        .unwrap();
    let worker = owner.start().unwrap();
    let old = worker.handle();
    let account = "fixture-account";
    let source = MappingSource::new(account, "media", Path::new(SOURCE_ROOT), profile).unwrap();
    let album = old
        .try_begin_album_session(account.into(), profile)
        .unwrap()
        .wait()
        .unwrap();
    old.try_save_owned_album(&album, source.clone(), "one".into(), "id-one".into())
        .unwrap()
        .wait()
        .unwrap();
    let clock = UtcTicks::from_ticks(639_976_142_459_999_999).unwrap();
    let accepted = old
        .try_record_successful_sync(account.into(), clock)
        .unwrap();
    let failed = old
        .try_record_successful_sync(String::new(), clock)
        .unwrap();
    let mut worker = worker.quiesce().unwrap();
    accepted.wait().unwrap();
    assert!(failed.wait().is_err());
    let mut edit = decoded.into_editable().unwrap();
    edit.set_retry_max_attempts(12);
    let generation = worker.backup(2).unwrap();
    worker
        .stage_settings(&generation, &edit.prepare_save().unwrap())
        .unwrap();
    worker.begin_discard(2).unwrap();
    let live = worker.continue_after_discard(2).unwrap();
    assert!(matches!(
        old.try_get_last_successful_sync(account.into()),
        Err(SubmitError::Stopped)
    ));
    let fresh = live.handle();
    assert_eq!(
        fresh
            .try_get_last_successful_sync(account.into())
            .unwrap()
            .wait()
            .unwrap(),
        Some(clock)
    );
    assert_eq!(
        fresh
            .try_get_owned_album(&album, source.clone(), "one".into())
            .unwrap()
            .wait()
            .unwrap()
            .as_deref(),
        Some("id-one")
    );
    fresh
        .try_move_owned_album(
            &album,
            source.clone(),
            "one".into(),
            "two".into(),
            "id-one".into(),
        )
        .unwrap()
        .wait()
        .unwrap();
    assert_eq!(
        fresh
            .try_get_owned_album(&album, source, "two".into())
            .unwrap()
            .wait()
            .unwrap()
            .as_deref(),
        Some("id-one")
    );
    assert_eq!(live.quiesce().unwrap().failed_writes(), 1);
}

fn storage_with_local_repair(
    p: &Profile,
    continued: bool,
    journal: SourceJournal,
) -> (
    ProfileStorage<ifw_persistence::worker::StorageWorker>,
    ifw_persistence::worker::MappingSource,
) {
    use ifw_persistence::worker::MappingSource;
    let profile = super::LegacyTextProfile::IcuUnicode15_1;
    let path = SOURCE_ROOT;
    let json = serde_json::json!({
        "OriginalEntry": {"AccountScope":"callback", "SourcePath":path, "RelativePath":"A.JPG",
            "AlbumName":"", "FileSize":1, "LastWriteTimeUtc":"2024-02-29T00:00:00Z",
            "LastSynchronizedAtUtc":"2024-02-29T00:00:00Z"},
        "CreationTimeUtc":"2024-02-29T00:00:00", "LastWriteTimeUtc":"2024-02-29T00:00:00Z",
        "ContentSha256":"ab".repeat(32),
    });
    super::Connection::open(p.database())
        .unwrap()
        .execute(
            "INSERT INTO sync_timestamp_repairs VALUES ('callback',?1,'A.JPG',?2)",
            rusqlite::params![path, json.to_string()],
        )
        .unwrap();
    let lease = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    let (original, decoded) = super::ActiveConfigFile::open(lease.directory(), profile).unwrap();
    let (_, writer) = lease
        .initialize_storage(&original, journal, &p.backups(), 1, ID)
        .unwrap();
    let mut worker = writer.start().unwrap();
    if continued {
        let mut drained = worker.quiesce().unwrap();
        let mut edit = decoded.into_editable().unwrap();
        edit.set_retry_max_attempts(12);
        let generation = drained.backup(2).unwrap();
        drained
            .stage_settings(&generation, &edit.prepare_save().unwrap())
            .unwrap();
        drained.begin_discard(2).unwrap();
        worker = drained.continue_after_discard(2).unwrap();
    }
    (
        worker,
        MappingSource::new("callback", path, &p.profile(), profile).unwrap(),
    )
}

const REPAIR_BUDGET: ifw_persistence::worker::MappingReadBudget =
    ifw_persistence::worker::MappingReadBudget {
        max_rows: 1,
        max_bytes: 32 * 1024,
    };
const CALLBACK_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(10);

#[test]
fn a_repair_callback_can_close_its_own_session_and_the_connection_keeps_the_lease() {
    check_callback_close(false);
}

#[cfg(target_os = "linux")]
#[test]
fn detached_callback_retains_the_wal_guard_through_the_last_accepted_write() {
    check_callback_close(true);
}

fn check_callback_close(displace: bool) {
    use ifw_persistence::worker::{ReceiptError, ShutdownError, SubmitError, UtcTicks};
    use std::sync::{Mutex, mpsc};
    #[derive(Clone, Copy)]
    enum Close {
        Drop,
        Quiesce,
        DropThenPanic,
    }
    for (continued, close) in [
        (false, Close::Drop),
        (true, Close::Quiesce),
        (true, Close::DropThenPanic),
    ] {
        let p = Profile::new();
        let journal = if displace {
            super::Connection::open(p.database())
                .unwrap()
                .pragma_update(None, "journal_mode", "WAL")
                .unwrap();
            SourceJournal::QuiescentWal
        } else {
            SourceJournal::Rollback
        };
        let (worker, source) = storage_with_local_repair(&p, continued, journal);
        let handle = worker.handle();
        let owner = Mutex::new(Some(worker));
        let (advance, step) = mpsc::channel();
        let (reached, confirm) = mpsc::channel();
        let read = handle
            .try_get_timestamp_repairs(source, REPAIR_BUDGET, None, move |_| {
                if let Some(worker) = owner.lock().unwrap().take() {
                    reached.send(()).unwrap();
                    step.recv_timeout(CALLBACK_TIMEOUT).unwrap();
                    match close {
                        Close::Quiesce => assert!(matches!(
                            worker.quiesce(),
                            Err(ShutdownError::CalledFromWorker)
                        )),
                        Close::Drop | Close::DropThenPanic => drop(worker),
                    }
                    reached.send(()).unwrap();
                    step.recv_timeout(CALLBACK_TIMEOUT).unwrap();
                    if matches!(close, Close::DropThenPanic) {
                        panic!("synthetic offset callback failure");
                    }
                }
                Some(0)
            })
            .unwrap();
        confirm.recv_timeout(CALLBACK_TIMEOUT).unwrap();
        let clock = UtcTicks::from_ticks(639_976_142_459_999_999).unwrap();
        let write = handle
            .try_record_successful_sync("last-accepted".into(), clock)
            .unwrap();
        advance.send(()).unwrap();
        confirm.recv_timeout(CALLBACK_TIMEOUT).unwrap();
        assert!(matches!(
            PrivateProfileWriter::acquire(&p.profile()),
            Err(ConfigFileError::Io(std::io::ErrorKind::WouldBlock))
        ));
        assert!(matches!(
            handle.try_get_last_successful_sync("closed".into()),
            Err(SubmitError::Stopped)
        ));
        let pair = ["sync-state.db-wal", "sync-state.db-shm"];
        if displace {
            // The public worker is gone but its callback is still running.
            for name in pair {
                std::fs::rename(p.profile().join(name), p.0.join(name)).unwrap();
            }
        }
        advance.send(()).unwrap();
        let panicked = matches!(close, Close::DropThenPanic);
        if panicked {
            assert!(matches!(read.wait(), Err(ReceiptError::WorkerStopped)));
            assert_eq!(write.wait(), Err(ReceiptError::WorkerStopped));
        } else {
            assert_eq!(read.wait().unwrap().len(), 1);
            write.wait().unwrap();
        }
        let deadline = std::time::Instant::now() + CALLBACK_TIMEOUT;
        let _next_owner = loop {
            match PrivateProfileWriter::acquire(&p.profile()) {
                Ok(lease) => break lease,
                Err(ConfigFileError::Io(std::io::ErrorKind::WouldBlock))
                    if std::time::Instant::now() < deadline =>
                {
                    std::thread::sleep(std::time::Duration::from_millis(1));
                }
                _ => panic!("the detached worker did not release its lease"),
            }
        };
        if displace {
            assert!(p.profile().join("interrupted-wal.v1").is_file());
            for name in pair {
                std::fs::rename(p.0.join(name), p.profile().join(name)).unwrap();
            }
            #[cfg(target_os = "linux")]
            _next_owner.reconcile_displaced_wal().unwrap();
        }
        let db = super::Connection::open(p.database()).unwrap();
        assert_eq!(
            db.query_one(
                "SELECT count(*) FROM sync_account_status WHERE account_scope='last-accepted'",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            i64::from(!panicked)
        );
    }
}

#[test]
fn rejecting_a_callback_that_owns_the_worker_releases_admission_before_its_drop() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "settings_discard::rejecting_a_callback_that_owns_the_worker_releases_admission_before_its_drop",
    ) {
        return;
    }
    use ifw_persistence::worker::{QUEUE_CAPACITY, SubmitError};
    use std::sync::mpsc;
    struct Dropping(mpsc::Sender<()>);
    impl Drop for Dropping {
        fn drop(&mut self) {
            self.0.send(()).unwrap();
        }
    }
    let p = Profile::new();
    let (worker, source) = storage_with_local_repair(&p, false, SourceJournal::Rollback);
    let handle = worker.handle();
    let (entered, started) = mpsc::channel();
    let (release, proceed) = mpsc::channel();
    let running = handle
        .try_get_timestamp_repairs(source.clone(), REPAIR_BUDGET, None, move |_| {
            entered.send(()).unwrap();
            proceed.recv_timeout(CALLBACK_TIMEOUT).unwrap();
            Some(0)
        })
        .unwrap();
    started.recv_timeout(CALLBACK_TIMEOUT).unwrap();
    let queued: Vec<_> = (0..QUEUE_CAPACITY)
        .map(|_| {
            handle
                .try_get_last_successful_sync("queued".into())
                .unwrap()
        })
        .collect();
    let (dropping, wait_drop) = mpsc::channel();
    let (finished, done) = mpsc::channel();
    let submitter = std::thread::spawn(move || {
        // The sentinel is destroyed immediately before the last owner. On a full
        // queue, both are dropped by the submitting thread before it can return.
        let owned = (Dropping(dropping), worker);
        let result = handle.try_get_timestamp_repairs(source, REPAIR_BUDGET, None, move |_| {
            let _held = &owned;
            unreachable!("a full queue cannot accept this callback")
        });
        finished
            .send(matches!(result, Err(SubmitError::Busy)))
            .unwrap();
    });
    wait_drop.recv_timeout(CALLBACK_TIMEOUT).unwrap();
    release.send(()).unwrap();
    assert!(done.recv_timeout(CALLBACK_TIMEOUT).unwrap());
    submitter.join().unwrap();
    running.wait().unwrap();
    for read in queued {
        assert_eq!(read.wait().unwrap(), None);
    }
    PrivateProfileWriter::acquire(&p.profile()).unwrap();
}
