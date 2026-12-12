use super::*;
use ifw_persistence::backup::BackupError;

// Capture the journal that the bundled pager actually writes during this
// update, then return the independently controlled fixture to its old state.
fn unpublished_profile() -> (Profile, Vec<u8>) {
    let profile = Profile::new();
    let db = Connection::open(profile.database()).unwrap();
    db.execute_batch("PRAGMA synchronous=FULL; BEGIN IMMEDIATE; UPDATE sync_entries SET album_name='pending'; DELETE FROM sync_timestamp_repairs").unwrap();
    let path = profile.profile().join("sync-state.db-journal");
    let journal = fs::read(&path).unwrap();
    assert_eq!(journal[..12], [0; 12]);
    db.execute_batch("ROLLBACK").unwrap();
    drop(db);
    fs::write(&path, &journal).unwrap();
    (profile, journal)
}

fn open_storage(
    profile: &Profile,
    writer: PrivateProfileWriter,
    journal: SourceJournal,
    sequence: u64,
) -> Result<(), InitializationError> {
    let (original, _) =
        ActiveConfigFile::open(writer.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    writer.initialize_storage(&original, journal, &profile.backups(), sequence, ID)?;
    Ok(())
}

#[test]
fn leased_restart_seals_every_original_row_with_an_unpublished_journal() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "unfinished_journal::leased_restart_seals_every_original_row_with_an_unpublished_journal",
    ) {
        return;
    }
    let (profile, journal) = unpublished_profile();
    let state = State::standalone(&profile.database());
    let log = profile.profile().join("sync-state.db-journal");
    for (index, cut) in [0, 4, 17].into_iter().enumerate() {
        // The NTFS stop had a complete final page but no checksum. A stop
        // earlier in the page is also harmless if the recorded bytes agree.
        fs::write(&log, &journal[..journal.len() - cut]).unwrap();
        let sequence = 10 + index as u64;
        let mut writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
        assert!(SourceJournal::detect(&profile.database()).is_err());
        let mode = writer.detect_storage_journal().unwrap();
        assert_eq!(mode, SourceJournal::Rollback);
        open_storage(&profile, writer, mode, sequence).unwrap();
        check_generation(&profile, sequence, ID, &state, CONFIG);
        assert_eq!(State::standalone(&profile.database()), state);
    }
}

#[test]
fn refusal_preserves_the_original_pair_and_backup_sequence() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "unfinished_journal::refusal_preserves_the_original_pair_and_backup_sequence",
    ) {
        return;
    }
    let (profile, journal) = unpublished_profile();
    let db = fs::read(profile.database()).unwrap();
    let log = profile.profile().join("sync-state.db-journal");
    // External initialization and callers that never selected the original
    // pair under their lease retain their strict original contract.
    assert!(profile.initialize(SourceJournal::Rollback, 2, ID).is_err());
    let writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
    assert!(open_storage(&profile, writer, SourceJournal::Rollback, 2).is_err());
    for len in 13..28 {
        let mut partial = journal[..len].to_vec();
        partial[12] = 1;
        fs::write(&log, &partial).unwrap();
        let mut writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
        assert_eq!(
            writer.detect_storage_journal(),
            Err(BackupError::UnsafeJournal)
        );
        assert_eq!(fs::read(&log).unwrap(), partial);
    }
    let sector = u32::from_be_bytes(journal[20..24].try_into().unwrap()) as usize;
    for offset in [0, 8, 19, sector + 4, journal.len() - 1] {
        let mut changed = journal.clone();
        changed[offset] ^= 1;
        fs::write(&log, &changed).unwrap();
        let mut writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
        assert_eq!(
            writer.detect_storage_journal(),
            Err(BackupError::UnsafeJournal)
        );
        assert_eq!(fs::read(&log).unwrap(), changed);
        assert_eq!(fs::read(profile.database()).unwrap(), db);
    }
    fs::write(&log, &journal).unwrap();
    let mut writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
    let mode = writer.detect_storage_journal().unwrap();
    fs::rename(&log, profile.profile().join("retained")).unwrap();
    fs::write(&log, &journal).unwrap();
    assert!(open_storage(&profile, writer, mode, 2).is_err());
    assert_eq!(fs::read(log).unwrap(), journal);
    assert_eq!(fs::read(profile.database()).unwrap(), db);
    assert_eq!(fs::read_dir(profile.backups()).unwrap().count(), 0);
}

#[test]
fn a_competing_sqlite_reservation_leaves_the_journal_and_backup_for_retry() {
    #[cfg(unix)]
    if super::run_in_own_process(
        "unfinished_journal::a_competing_sqlite_reservation_leaves_the_journal_and_backup_for_retry",
    ) {
        return;
    }
    let (profile, journal) = unpublished_profile();
    let original_db = fs::read(profile.database()).unwrap();
    let mut writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
    let mode = writer.detect_storage_journal().unwrap();
    let busy = Connection::open(profile.database()).unwrap();
    busy.execute_batch("BEGIN IMMEDIATE").unwrap();
    let refused = open_storage(&profile, writer, mode, 20).unwrap_err();
    assert_eq!(refused.cause, InitializationFailure::Busy);
    assert_eq!(refused.outcome, SourceOutcome::Unchanged);
    assert!(!busy.is_autocommit());
    busy.execute_batch("ROLLBACK").unwrap();
    drop(busy);
    assert_eq!(fs::read(profile.database()).unwrap(), original_db);
    assert_eq!(
        fs::read(profile.profile().join("sync-state.db-journal")).unwrap(),
        journal
    );
    assert_eq!(fs::read_dir(profile.backups()).unwrap().count(), 0);
    let mut writer = PrivateProfileWriter::acquire(&profile.profile()).unwrap();
    let mode = writer.detect_storage_journal().unwrap();
    open_storage(&profile, writer, mode, 20).unwrap();
    verify_generation(&profile.backups(), 20, ID).unwrap();
}
