use super::*;
use ifw_persistence::backup::BackupError;
use std::{
    io::{BufRead, Write},
    process::{Child, Command, Stdio},
};

const JOURNAL: &str = "sync-state.db-journal";
const CHILD: &str = "IFW_TEST_HOT_ROLLBACK_CHILD";

#[test]
fn leave_a_native_interrupted_mapping_transaction() {
    let Some(dir) = std::env::var_os(CHILD) else {
        return;
    };
    let dir = PathBuf::from(dir);
    assert_eq!(fs::read(dir.join("config.yaml")).unwrap(), CONFIG);
    let db =
        Connection::open_with_flags(dir.join("sync-state.db"), OpenFlags::SQLITE_OPEN_READ_WRITE)
            .unwrap();
    db.execute_batch("PRAGMA synchronous=FULL; BEGIN IMMEDIATE; UPDATE sync_entries SET album_name='interrupted'; DELETE FROM sync_timestamp_repairs").unwrap();
    db.cache_flush().unwrap();
    println!("private transaction flushed");
    std::io::stdout().flush().unwrap();
    if std::env::var_os("IFW_TEST_AWAIT_ROLLBACK").is_some() {
        let mut line = String::new();
        std::io::stdin().read_line(&mut line).unwrap();
        assert_eq!(line, "rollback\n");
        db.execute_batch("ROLLBACK").unwrap();
    }
    // Exit the child without running the live connection's rollback-on-drop.
    std::process::exit(0);
}

fn spill(p: &Profile, hold: bool) -> Child {
    let mut command = Command::new(std::env::current_exe().unwrap());
    command
        .args([
            "--exact",
            "hot_journal::leave_a_native_interrupted_mapping_transaction",
            "--nocapture",
        ])
        .env(CHILD, p.profile())
        .stdin(Stdio::piped())
        .stdout(Stdio::piped());
    if hold {
        command.env("IFW_TEST_AWAIT_ROLLBACK", "1");
    }
    let mut child = command.spawn().unwrap();
    let mut lines = io::BufReader::new(child.stdout.take().unwrap())
        .lines()
        .map(Result::unwrap);
    assert!(lines.any(|s| s.contains("private transaction flushed")));
    child
}

fn private_start(profile: &Profile, seq: u64) -> Result<(), InitializationError> {
    let mut writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
    let mode = writer.detect_storage_journal().unwrap();
    let (config, _) =
        ActiveConfigFile::open(writer.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    writer.initialize_storage(&config, mode, &profile.backups(), seq, ID)?;
    Ok(())
}

#[test]
fn native_pager_recovers_a_hot_mapping_transaction_and_retains_the_original_files() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "hot_journal::native_pager_recovers_a_hot_mapping_transaction_and_retains_the_original_files",
    ) {
        return;
    }
    let p = Profile::new();
    let expected = State::standalone(&p.database());
    let committed = fs::read(p.database()).unwrap();
    assert!(spill(&p, false).wait().unwrap().success());
    let log_path = p.profile().join(JOURNAL);
    let dirty = fs::read(p.database()).unwrap();
    let journal = fs::read(&log_path).unwrap();
    assert_ne!(dirty, committed);
    assert_eq!(
        &journal[..8],
        &[0xd9, 0xd5, 0x05, 0xf9, 0x20, 0xa1, 0x63, 0xd7]
    );
    assert!(SourceJournal::detect(&p.database()).is_err());
    assert!(p.initialize(SourceJournal::Rollback, 2, ID).is_err());
    assert_eq!(fs::read(&log_path).unwrap(), journal);
    private_start(&p, 11).unwrap();
    let archive = p.backups().join("ifw-rollback-000000000000000b");
    assert_eq!(fs::read(archive.join("original.db")).unwrap(), dirty);
    assert_eq!(fs::read(archive.join("original.journal")).unwrap(), journal);
    assert_eq!(fs::read(p.database()).unwrap(), committed);
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    assert_eq!(State::standalone(&p.database()), expected);
    check_generation(&p, 11, ID, &expected, CONFIG);
    private_start(&p, 12).unwrap();
    check_generation(&p, 12, ID, &expected, CONFIG);
    assert!(!log_path.exists());
}

#[test]
fn partial_or_inconsistent_published_records_require_inspection() {
    let p = Profile::new();
    assert!(spill(&p, false).wait().unwrap().success());
    let dirty = fs::read(p.database()).unwrap();
    let log = p.profile().join(JOURNAL);
    let journal = fs::read(&log).unwrap();
    let sector = u32::from_be_bytes(journal[20..24].try_into().unwrap()) as usize;
    let size = u32::from_be_bytes(journal[24..28].try_into().unwrap()) as usize;
    let mut bad_crc = journal.clone();
    bad_crc[sector + 4 + size] ^= 1;
    let mut trailer = journal.clone();
    trailer.extend_from_slice(&journal[..8]);
    let mut bad_page = journal.clone();
    bad_page[sector..sector + 4].copy_from_slice(&0u32.to_be_bytes());
    // Inspect each journal under one lease. A child forked by a sibling
    // test could retain the previous file description until exec.
    let mut writer = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    for bytes in [
        bad_crc,
        trailer,
        bad_page,
        journal[..sector + size].to_vec(),
    ] {
        fs::write(&log, &bytes).unwrap();
        assert_eq!(
            writer.detect_storage_journal(),
            Err(BackupError::UnsafeJournal)
        );
        assert_eq!(fs::read(&log).unwrap(), bytes);
        assert_eq!(fs::read(p.database()).unwrap(), dirty);
    }
    assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 0);
}

#[test]
fn a_live_external_writer_keeps_its_lock_and_can_rollback_after_refusal() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "hot_journal::a_live_external_writer_keeps_its_lock_and_can_rollback_after_refusal",
    ) {
        return;
    }
    let p = Profile::new();
    let original = fs::read(p.database()).unwrap();
    let mut child = spill(&p, true);
    {
        let mut owner = PrivateProfileWriter::acquire(&p.profile()).unwrap();
        // Windows can refuse a raw read while the native writer holds its exclusive range.
        if let Ok(mode) = owner.detect_storage_journal() {
            let (config, _) =
                ActiveConfigFile::open(owner.directory(), LegacyTextProfile::IcuUnicode15_1)
                    .unwrap();
            let failure = owner
                .initialize_storage(&config, mode, &p.backups(), 1, ID)
                .err()
                .unwrap();
            assert_eq!(failure.cause, InitializationFailure::Busy);
            assert_eq!(failure.outcome, SourceOutcome::Unchanged);
        }
    }
    assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 0);
    child
        .stdin
        .take()
        .unwrap()
        .write_all(b"rollback\n")
        .unwrap();
    assert!(child.wait().unwrap().success());
    assert_eq!(fs::read(p.database()).unwrap(), original);
    private_start(&p, 2).unwrap();
}

#[test]
fn an_unrecognized_recovered_layout_releases_the_rehearsal_and_leaves_the_hot_pair() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "hot_journal::an_unrecognized_recovered_layout_releases_the_rehearsal_and_leaves_the_hot_pair",
    ) {
        return;
    }
    let p = Profile::new();
    Connection::open(p.database())
        .unwrap()
        .execute_batch("PRAGMA user_version=9")
        .unwrap();
    assert!(spill(&p, false).wait().unwrap().success());
    let log = p.profile().join(JOURNAL);
    let journal = fs::read(&log).unwrap();
    let dirty = fs::read(p.database()).unwrap();
    for _ in 0..2 {
        let failure = private_start(&p, 40).unwrap_err();
        assert_eq!(
            failure.cause,
            InitializationFailure::Source(ifw_persistence::SnapshotError::UnsupportedVersion(9))
        );
        assert_eq!(failure.outcome, SourceOutcome::Unchanged);
        assert!(failure.backup_path.is_none());
        assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 0);
        assert_eq!(fs::read(p.database()).unwrap(), dirty);
        assert_eq!(fs::read(&log).unwrap(), journal);
        assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    }
}

#[test]
fn an_occupied_raw_archive_retains_the_sealed_backup_and_all_originals() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "hot_journal::an_occupied_raw_archive_retains_the_sealed_backup_and_all_originals",
    ) {
        return;
    }
    let p = Profile::new();
    let expected = State::standalone(&p.database());
    assert!(spill(&p, false).wait().unwrap().success());
    let dirty = fs::read(p.database()).unwrap();
    let log = p.profile().join(JOURNAL);
    let journal = fs::read(&log).unwrap();
    let reserved = p.backups().join("ifw-rollback-000000000000000a");
    private_directory(&reserved).unwrap();
    fs::write(reserved.join("original.db"), b"previous archive").unwrap();
    let failure = private_start(&p, 10).unwrap_err();
    assert_eq!(
        failure.cause,
        InitializationFailure::Backup(BackupError::Collision)
    );
    assert_eq!(failure.outcome, SourceOutcome::Unchanged);
    assert_eq!(
        failure.backup_path,
        Some(p.generation(10).join("snapshot.db"))
    );
    assert_eq!(
        fs::read(reserved.join("original.db")).unwrap(),
        b"previous archive"
    );
    check_generation(&p, 10, ID, &expected, CONFIG);
    assert_eq!(fs::read(p.database()).unwrap(), dirty);
    assert_eq!(fs::read(&log).unwrap(), journal);
    private_start(&p, 11).unwrap();
    assert_eq!(State::standalone(&p.database()), expected);
}
