use super::{
    ActiveConfigFile, CONFIG, ConfigFileError, ID, LegacyTextProfile, PrivateProfileWriter,
    Profile, SourceJournal, State, check_generation, settings_worker, verify_settings_stage,
};
use ifw_persistence::recovery::{inspect_settings_original, withdraw_settings_publication};
use safe_fs::{Directory, FileIdentity};
use std::{ffi::OsStr, fs, io::Read, path::Path};

fn identity(path: &Path) -> FileIdentity {
    FileIdentity::from_file(&fs::File::open(path).unwrap()).unwrap()
}

#[test]
fn original_witness_survives_close_and_only_the_approved_withdrawal_reopens_the_editor() {
    let p = Profile::new();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let generation = worker.backup(2).unwrap();
    let mut original_reader = fs::File::open(p.config()).unwrap();
    let original_id = FileIdentity::from_file(&original_reader).unwrap();
    let db_id = identity(&p.database());
    let original_db = fs::read(p.database()).unwrap();
    let original_state = State::standalone(&p.database());
    let approved = save.proposed_sha256();
    assert_ne!(approved, generation.config.sha256);
    worker
        .reserve_settings_publication(&generation, &save)
        .unwrap();
    let mut held_bytes = Vec::new();
    original_reader.read_to_end(&mut held_bytes).unwrap();
    assert_eq!(held_bytes, CONFIG);
    let witness = p.profile().join("ifw-rollback.yaml");
    assert_eq!(identity(&witness), original_id);
    drop(original_reader);
    drop(worker);

    let pending = p.profile().join("settings-transactions");
    let local_receipt = p.profile().join("ifw-original-0000000000000002.receipt");
    let local_id = identity(&local_receipt);
    let local_bytes = fs::read(&local_receipt).unwrap();
    assert_ne!(local_id, original_id);
    let receipt = p.backups().join("ifw-original-0000000000000002.manifest");
    let receipt_id = identity(&receipt);
    let receipt_bytes = fs::read(&receipt).unwrap();
    assert!(!receipt_bytes.is_empty());
    let check_pending = || {
        let directory = Directory::open_root(&p.profile()).unwrap();
        let (config, witness) = directory
            .open_linked_pair(
                OsStr::new("config.yaml"),
                OsStr::new("ifw-rollback.yaml"),
                16,
                original_id.to_bytes(),
            )
            .unwrap();
        for mut entry in [config, witness] {
            let mut bytes = Vec::new();
            entry.read_to_end(&mut bytes).unwrap();
            assert_eq!(bytes, CONFIG);
            assert_eq!(entry.identity(), original_id);
        }
        let (receipt, marker) = directory
            .open_linked_pair(
                local_receipt.file_name().unwrap(),
                pending.file_name().unwrap(),
                16,
                local_id.to_bytes(),
            )
            .unwrap();
        for mut entry in [receipt, marker] {
            let mut bytes = Vec::new();
            entry.read_to_end(&mut bytes).unwrap();
            assert_eq!(bytes, local_bytes);
        }
        assert!(matches!(
            PrivateProfileWriter::acquire(&p.profile()),
            Err(ConfigFileError::SettingsTransactionReservationPresent)
        ));
    };
    check_pending();
    let staged = verify_settings_stage(&p.backups(), 2, ID).unwrap();
    assert_eq!(staged.generation, generation);
    assert_eq!(staged.proposed.sha256, approved);
    check_generation(&p, 2, ID, &original_state, CONFIG);
    assert_eq!(
        inspect_settings_original(&p.profile(), &p.backups(), 2, ID, approved).unwrap(),
        generation
    );
    assert!(inspect_settings_original(&p.profile(), &p.backups(), 2, ID, [0; 32]).is_err());
    assert!(withdraw_settings_publication(&p.profile(), &p.backups(), 2, ID, [0; 32]).is_err());
    check_pending();
    assert_eq!(identity(&receipt), receipt_id);
    assert_eq!(fs::read(&receipt).unwrap(), receipt_bytes);
    assert_eq!(
        withdraw_settings_publication(&p.profile(), &p.backups(), 2, ID, approved).unwrap(),
        generation
    );

    assert!(!witness.try_exists().unwrap());
    assert!(!pending.try_exists().unwrap());
    assert_eq!(
        withdraw_settings_publication(&p.profile(), &p.backups(), 2, ID, approved).unwrap(),
        generation
    );
    let owner = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    let original_receipt = owner
        .directory()
        .open_single_link_file(local_receipt.file_name().unwrap())
        .unwrap();
    assert_eq!(original_receipt.identity(), local_id);
    assert_eq!(fs::read(&local_receipt).unwrap(), local_bytes);
    let config = owner
        .directory()
        .open_single_link_file(OsStr::new("config.yaml"))
        .unwrap();
    assert_eq!(config.identity(), original_id);
    let (_, decoded) =
        ActiveConfigFile::open(owner.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    assert_eq!(decoded.original_sha256(), generation.config.sha256);
    assert!(decoded.into_editable().is_ok());
    assert_eq!(identity(&receipt), receipt_id);
    assert_eq!(fs::read(&receipt).unwrap(), receipt_bytes);
    assert_eq!(verify_settings_stage(&p.backups(), 2, ID).unwrap(), staged);
    assert_eq!(identity(&p.database()), db_id);
    assert_eq!(fs::read(p.database()).unwrap(), original_db);
    assert_eq!(State::standalone(&p.database()), original_state);
}

#[test]
fn a_later_reservation_of_the_same_original_requires_its_own_approval() {
    let p = Profile::new();
    let original_id = identity(&p.config());
    let backups = p.backups();
    let (mut worker, first_save) = settings_worker(&p, &backups);
    let first = worker.backup(2).unwrap();
    let first_approval = first_save.proposed_sha256();
    worker
        .reserve_settings_publication(&first, &first_save)
        .unwrap();
    drop(worker);
    let pending = p.profile().join("settings-transactions");
    let first_id = identity(&pending);
    assert_eq!(
        withdraw_settings_publication(&p.profile(), &backups, 2, ID, first_approval).unwrap(),
        first
    );

    let owner = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    let (original, decoded) =
        ActiveConfigFile::open(owner.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    let mut edit = decoded.into_editable().unwrap();
    edit.set_retry_max_attempts(13);
    let second_save = edit.prepare_save().unwrap();
    let second_approval = second_save.proposed_sha256();
    assert_ne!(first_approval, second_approval);
    let (_, storage) = owner
        .initialize_storage(&original, SourceJournal::Rollback, &backups, 3, ID)
        .unwrap();
    let mut worker = storage.start().unwrap().quiesce().unwrap();
    let second = worker.backup(4).unwrap();
    worker
        .reserve_settings_publication(&second, &second_save)
        .unwrap();
    drop(original);
    drop(worker);

    let second_id = identity(&pending);
    assert_ne!(first_id, second_id);
    let witness = p.profile().join("ifw-rollback.yaml");
    assert_eq!(identity(&witness), original_id);
    assert!(inspect_settings_original(&p.profile(), &backups, 2, ID, first_approval).is_err());
    assert!(withdraw_settings_publication(&p.profile(), &backups, 2, ID, first_approval).is_err());
    assert_eq!(identity(&pending), second_id);
    assert_eq!(identity(&witness), original_id);
    assert_eq!(fs::read(&witness).unwrap(), CONFIG);
    assert_eq!(
        inspect_settings_original(&p.profile(), &backups, 4, ID, second_approval).unwrap(),
        second
    );
    // A process can finish removing the rollback name and exit while the
    // receipt guard still owns admission. Reopen that intermediate state.
    {
        let directory = Directory::open_root(&p.profile()).unwrap();
        directory
            .withdraw_linked_witness(
                OsStr::new("config.yaml"),
                OsStr::new("ifw-rollback.yaml"),
                16,
                original_id.to_bytes(),
            )
            .unwrap();
    }
    assert_eq!(identity(&pending), second_id);
    assert!(matches!(
        PrivateProfileWriter::acquire(&p.profile()),
        Err(ConfigFileError::SettingsTransactionReservationPresent)
    ));
    assert!(withdraw_settings_publication(&p.profile(), &backups, 2, ID, first_approval).is_err());
    assert_eq!(
        withdraw_settings_publication(&p.profile(), &backups, 4, ID, second_approval).unwrap(),
        second
    );
    assert_eq!(identity(&p.config()), original_id);
    assert!(!witness.try_exists().unwrap());
    assert!(!pending.try_exists().unwrap());
}
