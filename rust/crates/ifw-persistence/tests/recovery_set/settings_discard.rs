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
    path::PathBuf,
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
