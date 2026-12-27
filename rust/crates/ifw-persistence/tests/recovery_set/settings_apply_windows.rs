use super::{
    ActiveConfigFile, CONFIG, ID, LegacyTextProfile, PrivateProfileWriter, Profile, SourceJournal,
    settings_worker,
};
use ifw_persistence::recovery::{resume_settings_publication, withdraw_settings_publication};
use safe_fs::{Directory, FileIdentity};
use std::{ffi::OsStr, fs, io::Read, path::Path};

const ACTIVE: &str = "config.yaml";
const GUARD: &str = "settings-transactions";
const CANDIDATE: &str = "ifw-apply-0000000000000002.candidate.yaml";
const ROLLBACK: &str = "ifw-apply-0000000000000002.rollback.yaml";
const RECEIPT: &str = "ifw-apply-0000000000000002.receipt";
const APPLIED: &str = "ifw-apply-0000000000000002.applied";
const WITHDRAWN: &str = "ifw-apply-0000000000000002.withdrawn";

fn identity(path: &Path) -> [u8; 24] {
    FileIdentity::from_file(&fs::File::open(path).unwrap())
        .unwrap()
        .to_bytes()
}

#[test]
fn a_blocked_guard_rename_reports_the_already_replaced_configuration_for_recovery() {
    use ifw_persistence::recovery::{CheckpointError, RecoveryError};
    use std::os::windows::fs::OpenOptionsExt;

    let p = Profile::new();
    let profile = p.profile();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let generation = worker.backup(2).unwrap();
    worker
        .prepare_settings_publication(&generation, &save)
        .unwrap();
    let original = identity(&p.config());
    let candidate = identity(&profile.join(CANDIDATE));
    let guard = fs::File::options()
        .read(true)
        .share_mode(3) // FILE_SHARE_READ | FILE_SHARE_WRITE
        .open(profile.join(GUARD))
        .unwrap();
    let approved = save.proposed_sha256();
    assert!(matches!(
        worker.complete_settings_publication(2, approved),
        Err(CheckpointError::Recovery(
            RecoveryError::PublicationUncertain
        ))
    ));
    drop(worker);
    assert_eq!(identity(&p.config()), candidate);
    assert_eq!(identity(&profile.join(ROLLBACK)), original);
    assert!(PrivateProfileWriter::acquire(&profile).is_err());
    drop(guard);
    let confirmed = resume_settings_publication(&profile, &p.backups(), 2, ID, approved).unwrap();
    assert_eq!(confirmed.generation, generation);
    assert_eq!(identity(&p.config()), candidate);
    assert_eq!(fs::read(profile.join(ROLLBACK)).unwrap(), CONFIG);
}

#[test]
fn a_fresh_owner_finishes_the_witness_or_the_unacknowledged_ntfs_replacement() {
    for already_replaced in [false, true] {
        let p = Profile::new();
        let profile = p.profile();
        let (mut worker, save) = settings_worker(&p, &p.backups());
        let generation = worker.backup(2).unwrap();
        let approved = save.proposed_sha256();
        let mut old_reader = fs::File::open(p.config()).unwrap();
        worker
            .prepare_settings_publication(&generation, &save)
            .unwrap();
        let original_id = identity(&p.config());
        let candidate_id = identity(&profile.join(CANDIDATE));
        let receipt_id = identity(&profile.join(GUARD));
        drop(worker);
        let dir = Directory::open_root(&profile).unwrap();
        if already_replaced {
            dir.replace_witnessed_original(
                OsStr::new(CANDIDATE),
                OsStr::new(ACTIVE),
                OsStr::new(ROLLBACK),
                64,
                candidate_id,
                original_id,
            )
            .unwrap();
            assert!(
                withdraw_settings_publication(&profile, &p.backups(), 2, ID, approved).is_err()
            );
        } else {
            // Recreate the crash boundary immediately after publishing the guard.
            dir.withdraw_linked_witness(OsStr::new(ACTIVE), OsStr::new(ROLLBACK), 64, original_id)
                .unwrap();
        }
        drop(dir);
        assert!(PrivateProfileWriter::acquire(&profile).is_err());
        assert!(resume_settings_publication(&profile, &p.backups(), 2, ID, [0; 32]).is_err());
        assert_eq!(identity(&profile.join(GUARD)), receipt_id);
        let result = resume_settings_publication(&profile, &p.backups(), 2, ID, approved).unwrap();
        assert_eq!(result.generation, generation);
        assert_eq!(result.config.sha256, approved);
        assert_eq!(
            resume_settings_publication(&profile, &p.backups(), 2, ID, approved).unwrap(),
            result
        );
        let mut held = Vec::new();
        old_reader.read_to_end(&mut held).unwrap();
        assert_eq!(held, CONFIG);
        drop(old_reader);
        assert_eq!(identity(&p.config()), candidate_id);
        assert_eq!(identity(&profile.join(ROLLBACK)), original_id);
        assert_eq!(fs::read(profile.join(ROLLBACK)).unwrap(), CONFIG);
        assert_eq!(fs::read(p.config()).unwrap(), save.yaml());
        assert!(!profile.join(CANDIDATE).try_exists().unwrap());
        assert!(!profile.join(GUARD).try_exists().unwrap());
        assert_eq!(identity(&profile.join(APPLIED)), receipt_id);
        assert_eq!(identity(&profile.join(RECEIPT)), receipt_id);
        assert!(withdraw_settings_publication(&profile, &p.backups(), 2, ID, approved).is_err());
        assert!(PrivateProfileWriter::acquire(&profile).is_ok());
    }
}

#[test]
fn a_recorded_withdrawal_never_authorizes_replacement_after_interruption() {
    for witness_removed in [false, true] {
        let p = Profile::new();
        let profile = p.profile();
        let (mut worker, save) = settings_worker(&p, &p.backups());
        let generation = worker.backup(2).unwrap();
        let approved = save.proposed_sha256();
        let original_id = identity(&p.config());
        worker
            .prepare_settings_publication(&generation, &save)
            .unwrap();
        let receipt_id = identity(&profile.join(GUARD));
        drop(worker);
        let dir = Directory::open_root(&profile).unwrap();
        dir.rename_link_noreplace(
            OsStr::new(RECEIPT),
            OsStr::new(GUARD),
            OsStr::new(WITHDRAWN),
            64,
            receipt_id,
        )
        .unwrap();
        if witness_removed {
            dir.withdraw_linked_witness(OsStr::new(ACTIVE), OsStr::new(ROLLBACK), 64, original_id)
                .unwrap();
        }
        drop(dir);
        assert!(resume_settings_publication(&profile, &p.backups(), 2, ID, approved).is_err());
        assert_eq!(identity(&profile.join(GUARD)), receipt_id);
        for _ in 0..2 {
            assert_eq!(
                withdraw_settings_publication(&profile, &p.backups(), 2, ID, approved).unwrap(),
                generation
            );
        }
        assert_eq!(identity(&p.config()), original_id);
        assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
        assert_eq!(fs::read(profile.join(CANDIDATE)).unwrap(), save.yaml());
        assert_eq!(identity(&profile.join(WITHDRAWN)), receipt_id);
        assert!(!profile.join(GUARD).try_exists().unwrap());
        assert!(!profile.join(ROLLBACK).try_exists().unwrap());
        assert!(resume_settings_publication(&profile, &p.backups(), 2, ID, approved).is_err());
    }
}

#[test]
fn a_same_byte_substitute_keeps_the_original_and_guard_until_the_bound_candidate_returns() {
    let p = Profile::new();
    let profile = p.profile();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let generation = worker.backup(2).unwrap();
    worker
        .prepare_settings_publication(&generation, &save)
        .unwrap();
    drop(worker);
    let path = profile.join(CANDIDATE);
    let moved = profile.join("held-candidate");
    fs::rename(&path, &moved).unwrap();
    fs::write(&path, save.yaml()).unwrap();
    assert_ne!(identity(&path), identity(&moved));
    let guard_id = identity(&profile.join(GUARD));
    assert!(
        resume_settings_publication(&profile, &p.backups(), 2, ID, save.proposed_sha256()).is_err()
    );
    assert!(
        withdraw_settings_publication(&profile, &p.backups(), 2, ID, save.proposed_sha256())
            .is_err()
    );
    assert_eq!(identity(&profile.join(GUARD)), guard_id);
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    assert_eq!(identity(&p.config()), identity(&profile.join(ROLLBACK)));
    fs::remove_file(&path).unwrap();
    fs::rename(&moved, &path).unwrap();
    assert_eq!(
        withdraw_settings_publication(&profile, &p.backups(), 2, ID, save.proposed_sha256())
            .unwrap(),
        generation
    );
}

#[test]
fn two_approved_edits_with_identical_yaml_require_their_own_ntfs_file_ids() {
    let p = Profile::new();
    let profile = p.profile();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let first = worker.backup(2).unwrap();
    let approved = save.proposed_sha256();
    worker.prepare_settings_publication(&first, &save).unwrap();
    worker.complete_settings_publication(2, approved).unwrap();
    drop(worker);
    let installed = identity(&p.config());
    let writer = PrivateProfileWriter::acquire(&profile).unwrap();
    let (original, decoded) =
        ActiveConfigFile::open(writer.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    let repeated = decoded.into_editable().unwrap().prepare_save().unwrap();
    assert_eq!(repeated.yaml(), save.yaml());
    let (_, storage) = writer
        .initialize_storage(&original, SourceJournal::Rollback, &p.backups(), 3, ID)
        .unwrap();
    let mut worker = storage.start().unwrap().quiesce().unwrap();
    let second = worker.backup(4).unwrap();
    worker
        .prepare_settings_publication(&second, &repeated)
        .unwrap();
    drop(original);
    drop(worker);
    let candidate = identity(&profile.join("ifw-apply-0000000000000004.candidate.yaml"));
    let guard = identity(&profile.join(GUARD));
    assert_ne!(candidate, installed);
    assert!(resume_settings_publication(&profile, &p.backups(), 2, ID, approved).is_err());
    assert!(withdraw_settings_publication(&profile, &p.backups(), 2, ID, approved).is_err());
    assert_eq!(identity(&profile.join(GUARD)), guard);
    let result = resume_settings_publication(&profile, &p.backups(), 4, ID, approved).unwrap();
    assert_eq!(result.generation, second);
    assert_eq!(result.config, second.config);
    assert_eq!(identity(&p.config()), candidate);
    assert_eq!(
        identity(&profile.join("ifw-apply-0000000000000004.rollback.yaml")),
        installed
    );
    assert!(resume_settings_publication(&profile, &p.backups(), 2, ID, approved).is_err());
}

/// Run only on the disposable guest after its encrypted loopback share is confirmed.
#[test]
#[ignore = "requires the per-user encrypted SMB fixture"]
fn network_profile_refuses_before_staging_either_settings_operation() {
    use ifw_persistence::recovery::{CheckpointError, RecoveryError, verify_generation};
    use std::{collections::BTreeSet, path::PathBuf};

    let id = std::env::var("IFW_RUST_SMB_FIXTURE").expect("disposable SMB fixture ID");
    assert!(id.len() == 32 && id.bytes().all(|byte| byte.is_ascii_hexdigit()));
    let share = PathBuf::from(format!(r"\\localhost\IfwRustQa{id}$"));
    let p = Profile::new_in(&share);
    let local = Profile::reserve(&std::env::temp_dir());
    let backup = local.0.clone();
    let (mut worker, save) = settings_worker(&p, &backup);
    let sealed = worker.backup(2).unwrap();
    assert_eq!(verify_generation(&backup, 2, ID).unwrap(), sealed);
    let entries = |root: &Path| -> BTreeSet<_> {
        fs::read_dir(root)
            .unwrap()
            .map(|entry| entry.unwrap().file_name())
            .collect()
    };
    let live_names = entries(&p.profile());
    let backup_names = entries(&backup);
    let original = identity(&p.config());
    let db = identity(&p.database());
    let db_bytes = fs::read(p.database()).unwrap();
    for result in [
        worker.reserve_settings_publication(&sealed, &save),
        worker.prepare_settings_publication(&sealed, &save),
    ] {
        assert!(matches!(
            result,
            Err(CheckpointError::Recovery(RecoveryError::Io))
        ));
    }
    assert_eq!(entries(&p.profile()), live_names);
    assert_eq!(entries(&backup), backup_names);
    assert!(!p.profile().join(GUARD).try_exists().unwrap());
    assert!(
        !backup
            .join("ifw-settings-0000000000000002")
            .try_exists()
            .unwrap()
    );
    assert_eq!(identity(&p.config()), original);
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    assert_eq!(identity(&p.database()), db);
    assert_eq!(fs::read(p.database()).unwrap(), db_bytes);
    println!("smb_settings_preparation_refused_before_staging=true");
}

/// Build a V1 record using the file IDs the old writer stored on the two
/// volumes. Keep the original proposal and backup in the private SMB share.
#[test]
#[ignore = "requires the per-user encrypted SMB fixture"]
fn legacy_remote_backup_reconciles_only_the_observed_local_replacement() {
    use ifw_persistence::recovery::{
        CheckpointError, RecoveryError, reconcile_legacy_settings_replacement, verify_generation,
    };
    use std::{io::Write, path::PathBuf};

    let id = std::env::var("IFW_RUST_SMB_FIXTURE").expect("disposable SMB fixture ID");
    assert!(id.len() == 32 && id.bytes().all(|byte| byte.is_ascii_hexdigit()));
    let share = PathBuf::from(format!(r"\\localhost\IfwRustQa{id}$"));
    let remote = Profile::reserve(&share);
    let backup = &remote.0;
    let p = Profile::new();
    let profile = p.profile();
    let (mut worker, save) = settings_worker(&p, backup);
    let sealed = worker.backup(2).unwrap();
    assert!(worker.prepare_settings_publication(&sealed, &save).is_err());
    let stage = worker.stage_settings(&sealed, &save).unwrap();
    drop(worker);

    let dir = Directory::open_root(&profile).unwrap();
    let archived = Directory::open_root(backup).unwrap();
    assert!(!archived.is_local_ntfs().unwrap());
    let candidate = profile.join(CANDIDATE);
    let receipt_name = profile.join(RECEIPT);
    fs::File::create_new(&candidate)
        .unwrap()
        .write_all(save.yaml())
        .unwrap();
    let mut receipt = fs::File::create_new(&receipt_name).unwrap();
    let original_id = identity(&p.config());
    let candidate_id = identity(&candidate);
    let generation = backup.join("ifw-backup-0000000000000002/recovery.manifest");
    let mut record = b"IFWAPW01".to_vec();
    record.extend(fs::read(generation).unwrap());
    record.extend(stage.proposed.bytes.to_be_bytes());
    record.extend(stage.proposed.sha256);
    for id in [
        dir.directory_identity().unwrap().to_bytes(),
        archived.directory_identity().unwrap().to_bytes(),
        identity(&profile.join("writer.lock")),
        identity(&p.database()),
        identity(&backup.join("ifw-settings-0000000000000002/proposed.yaml")),
        FileIdentity::from_file(&receipt).unwrap().to_bytes(),
        original_id,
        candidate_id,
    ] {
        record.extend(id);
    }
    receipt.write_all(&record).unwrap();
    receipt.sync_all().unwrap();
    drop(receipt);
    fs::write(backup.join("ifw-apply-0000000000000002.manifest"), record).unwrap();
    fs::hard_link(receipt_name, profile.join(GUARD)).unwrap();
    fs::hard_link(p.config(), profile.join(ROLLBACK)).unwrap();

    let approved = save.proposed_sha256();
    let reconcile = |digest| reconcile_legacy_settings_replacement(&profile, backup, 2, ID, digest);
    assert!(reconcile(approved).is_err());
    assert_eq!(identity(&p.config()), original_id);
    assert!(profile.join(GUARD).exists());
    dir.replace_witnessed_original(
        OsStr::new(CANDIDATE),
        OsStr::new(ACTIVE),
        OsStr::new(ROLLBACK),
        64,
        candidate_id,
        original_id,
    )
    .unwrap();
    assert!(matches!(
        resume_settings_publication(&profile, backup, 2, ID, approved),
        Err(CheckpointError::Recovery(
            RecoveryError::LegacyBackupRecoveryRequired
        ))
    ));
    assert!(reconcile([0; 32]).is_err());
    assert!(profile.join(GUARD).exists());
    let result = reconcile(approved).unwrap();
    assert_eq!(reconcile(approved).unwrap(), result);
    assert_eq!(result.observed_backup, sealed);
    assert_eq!(result.active, stage.proposed);
    assert_eq!(verify_generation(backup, 2, ID).unwrap(), sealed);
    assert_eq!(fs::read(p.config()).unwrap(), save.yaml());
    assert_eq!(fs::read(profile.join(ROLLBACK)).unwrap(), CONFIG);
    assert_eq!(identity(&p.config()), candidate_id);
    assert_eq!(identity(&profile.join(ROLLBACK)), original_id);
    assert!(!profile.join(GUARD).exists());
    println!("smb_legacy_backup_reconciled=true");
}

#[test]
#[ignore = "requires a marked private root on a separate local NTFS volume"]
fn application_keeps_rollback_on_the_profile_volume() {
    use ifw_persistence::recovery::{verify_generation, verify_settings_stage};
    use std::path::PathBuf;

    const MARKER: &[u8] = b"ifw-recovery-profile-v1";
    let root = PathBuf::from(
        std::env::var_os("IFW_RUST_TEST_NTFS_BACKUP_ROOT")
            .expect("marked secondary NTFS test root"),
    );
    assert!(root.is_absolute());
    let held_root = Directory::open_root(&root).unwrap();
    held_root.require_local_ntfs().unwrap();
    let mut marker = held_root
        .open_single_link_file(OsStr::new("qa.marker"))
        .unwrap();
    assert_eq!(marker.metadata().unwrap().len(), MARKER.len() as u64);
    let mut bytes = vec![0; MARKER.len()];
    marker.read_exact(&mut bytes).unwrap();
    assert_eq!(bytes, MARKER);
    let marker_id = marker.identity();
    let p = Profile::new();
    let profile = p.profile();
    let src = Directory::open_root(&profile).unwrap();
    src.require_local_ntfs().unwrap();
    let live_id = src.directory_identity().unwrap().to_bytes();
    let backup_id = held_root.directory_identity().unwrap().to_bytes();
    assert_ne!(live_id[..8], backup_id[..8]);
    let private = Profile::reserve(&root);
    let backup = &private.0;
    let (mut worker, save) = settings_worker(&p, backup);
    let generation = worker.backup(2).unwrap();
    worker
        .prepare_settings_publication(&generation, &save)
        .unwrap();
    let original = identity(&p.config());
    let candidate = identity(&profile.join(CANDIDATE));
    let stage_file = backup
        .join("ifw-settings-0000000000000002")
        .join("proposed.yaml");
    let staged = identity(&stage_file);
    assert_eq!(original[..8], live_id[..8]);
    assert_eq!(candidate[..8], live_id[..8]);
    assert_eq!(staged[..8], backup_id[..8]);
    let applied = worker
        .complete_settings_publication(2, save.proposed_sha256())
        .unwrap();
    drop(worker);
    assert_eq!(
        resume_settings_publication(&profile, backup, 2, ID, save.proposed_sha256()).unwrap(),
        applied
    );
    assert_eq!(identity(&p.config()), candidate);
    assert_eq!(fs::read(p.config()).unwrap(), save.yaml());
    assert_eq!(identity(&profile.join(ROLLBACK)), original);
    assert_eq!(fs::read(profile.join(ROLLBACK)).unwrap(), CONFIG);
    assert_eq!(identity(&stage_file), staged);
    assert_eq!(fs::read(stage_file).unwrap(), save.yaml());
    let sealed = backup.join("ifw-backup-0000000000000002").join(ACTIVE);
    assert_eq!(identity(&sealed)[..8], backup_id[..8]);
    assert_eq!(fs::read(sealed).unwrap(), CONFIG);
    assert_eq!(verify_generation(backup, 2, ID).unwrap(), generation);
    assert_eq!(
        verify_settings_stage(backup, 2, ID).unwrap().proposed,
        applied.config
    );
    let owned_path = backup.clone();
    drop(private);
    assert!(!owned_path.try_exists().unwrap());
    assert!(marker.is_current_single_link().unwrap());
    assert_eq!(identity(&root.join("qa.marker")), marker_id.to_bytes());
    assert_eq!(fs::read(root.join("qa.marker")).unwrap(), MARKER);
    println!("ntfs_settings_distinct_volumes=true");
}
