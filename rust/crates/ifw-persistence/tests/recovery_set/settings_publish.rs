use super::{CONFIG, ID, OTHER_ID, Profile, settings_worker};
use ifw_persistence::{
    config_file::{ConfigFileError, PrivateProfileWriter},
    recovery::{CheckpointError, RecoveryError, resume_settings_publication, verify_generation},
};
use safe_fs::Directory;
use std::{
    ffi::OsStr,
    fs::{self, File},
    io::{Read, Seek},
    os::unix::fs::MetadataExt,
};

const PENDING: &str = "settings-transactions";
const HISTORY: &str = "ifw-applied-0000000000000002";
const EXCHANGE: &str = "exchange.yaml";

// Last-close observations need a process without concurrent forks from the
// wider SQLite suite, which could retain a writer descriptor until exec.
fn run_in_own_process(case: &str) -> bool {
    const CHILD: &str = "IFW_PUBLICATION_CASE";
    if std::env::var(CHILD).as_deref() == Ok(case) {
        return false;
    }
    let name = format!("settings_publish::{case}");
    let result = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", &name])
        .env(CHILD, case)
        .output()
        .unwrap();
    assert!(
        result.status.success() && String::from_utf8_lossy(&result.stdout).contains("1 passed"),
        "{}",
        String::from_utf8_lossy(&result.stdout)
    );
    true
}

#[test]
fn a_published_edit_retires_the_original_inode_and_leaves_its_rollback_generation_intact() {
    let p = Profile::new();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let generation = worker.backup(2).unwrap();
    let mut old = File::open(p.config()).unwrap();
    worker
        .reserve_settings_publication(&generation, &save)
        .unwrap();
    let candidate = fs::metadata(p.profile().join(PENDING).join(EXCHANGE)).unwrap();
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    assert!(matches!(
        PrivateProfileWriter::acquire(&p.profile()),
        Err(ConfigFileError::SettingsTransactionReservationPresent)
    ));
    let receipt = worker
        .complete_settings_publication(2, save.proposed_sha256())
        .unwrap();
    assert_eq!(receipt.generation, generation);
    assert_eq!(fs::read(p.config()).unwrap(), save.yaml());
    assert_eq!(fs::metadata(p.config()).unwrap().ino(), candidate.ino());
    let archived = p.profile().join(HISTORY).join(EXCHANGE);
    assert_eq!(
        fs::metadata(archived).unwrap().ino(),
        old.metadata().unwrap().ino()
    );
    let mut original = Vec::new();
    old.rewind().unwrap();
    old.read_to_end(&mut original).unwrap();
    assert_eq!(original, CONFIG);
    assert!(!p.profile().join(PENDING).exists());
    assert!(worker.backup(3).is_err());
    assert_eq!(verify_generation(&p.backups(), 2, ID).unwrap(), generation);
}

#[test]
fn restart_after_reservation_or_an_unacknowledged_exchange_finishes_exactly_the_approved_edit() {
    if run_in_own_process(stringify!(
        restart_after_reservation_or_an_unacknowledged_exchange_finishes_exactly_the_approved_edit
    )) {
        return;
    }
    for after_exchange in [false, true] {
        let p = Profile::new();
        let (mut worker, save) = settings_worker(&p, &p.backups());
        let generation = worker.backup(2).unwrap();
        worker
            .reserve_settings_publication(&generation, &save)
            .unwrap();
        if after_exchange {
            let profile = Directory::open_root(&p.profile()).unwrap();
            let pending = profile.open_directory(OsStr::new(PENDING)).unwrap();
            let original = profile
                .open_single_link_file(OsStr::new("config.yaml"))
                .unwrap();
            let candidate = pending.open_single_link_file(OsStr::new(EXCHANGE)).unwrap();
            original.exchange_private_entry(&candidate).unwrap();
        }
        assert!(matches!(
            resume_settings_publication(&p.profile(), &p.backups(), 2, ID, save.proposed_sha256()),
            Err(CheckpointError::Profile(ConfigFileError::Io(
                std::io::ErrorKind::WouldBlock
            )))
        ));
        drop(worker);
        let before = fs::read(p.config()).unwrap();
        for (seq, id, sha) in [
            (1, ID, save.proposed_sha256()),
            (2, OTHER_ID, save.proposed_sha256()),
            (2, ID, [0; 32]),
        ] {
            assert!(resume_settings_publication(&p.profile(), &p.backups(), seq, id, sha).is_err());
            assert_eq!(fs::read(p.config()).unwrap(), before);
            assert!(p.profile().join(PENDING).exists());
        }
        let result =
            resume_settings_publication(&p.profile(), &p.backups(), 2, ID, save.proposed_sha256())
                .unwrap();
        assert_eq!(result.generation, generation);
        assert_eq!(fs::read(p.config()).unwrap(), save.yaml());
        assert_eq!(
            fs::read(p.profile().join(HISTORY).join(EXCHANGE)).unwrap(),
            CONFIG
        );
        assert_eq!(result.config.sha256, save.proposed_sha256());
        assert_eq!(
            resume_settings_publication(&p.profile(), &p.backups(), 2, ID, save.proposed_sha256())
                .unwrap(),
            result
        );
    }
}

#[test]
fn recovery_preserves_a_foreign_same_byte_file_replaced_lock_or_colliding_history() {
    if run_in_own_process(stringify!(
        recovery_preserves_a_foreign_same_byte_file_replaced_lock_or_colliding_history
    )) {
        return;
    }
    for change in [
        "original",
        "candidate",
        "lock",
        "history",
        "extra",
        "manifest",
        "database",
        "different-profile",
        "different-backups",
        "missing-lock",
        "alias",
    ] {
        let p = Profile::new();
        let (mut worker, save) = settings_worker(&p, &p.backups());
        let generation = worker.backup(2).unwrap();
        worker
            .reserve_settings_publication(&generation, &save)
            .unwrap();
        drop(worker);
        let work = p.profile().join(PENDING);
        let candidate = work.join(EXCHANGE);
        match change {
            "original" | "candidate" | "lock" => {
                let path = match change {
                    "original" => p.config(),
                    "candidate" => candidate.clone(),
                    _ => p.profile().join("writer.lock"),
                };
                let prior = fs::read(&path).unwrap();
                fs::rename(&path, p.profile().join("held-other")).unwrap();
                fs::write(path, prior).unwrap();
            }
            "different-profile" | "different-backups" => {
                // Preserve all member identities and bytes while replacing the root directory.
                let root = if change == "different-profile" {
                    p.profile()
                } else {
                    p.backups()
                };
                let moved = root.with_extension("original-root");
                fs::rename(&root, &moved).unwrap();
                super::private_directory(&root).unwrap();
                for entry in fs::read_dir(&moved).unwrap() {
                    let entry = entry.unwrap();
                    fs::rename(entry.path(), root.join(entry.file_name())).unwrap();
                }
            }
            "missing-lock" => fs::rename(
                p.profile().join("writer.lock"),
                p.profile().join("original-lock"),
            )
            .unwrap(),
            "database" => {
                fs::rename(p.database(), p.profile().join("old-db")).unwrap();
                fs::copy(p.profile().join("old-db"), p.database()).unwrap();
            }
            "history" => fs::create_dir(p.profile().join(HISTORY)).unwrap(),
            "extra" => fs::write(work.join("extra"), b"preserve").unwrap(),
            "manifest" => {
                let path = work.join("apply.manifest");
                let mut raw = fs::read(&path).unwrap();
                raw[0] ^= 1;
                fs::write(path, raw).unwrap();
            }
            _ => fs::hard_link(&candidate, p.profile().join("alias")).unwrap(),
        }
        let original = fs::metadata(p.config()).unwrap().ino();
        let replacement = fs::metadata(&candidate).unwrap().ino();
        assert!(
            resume_settings_publication(&p.profile(), &p.backups(), 2, ID, save.proposed_sha256())
                .is_err(),
            "{change}"
        );
        if change == "missing-lock" {
            assert!(!p.profile().join("writer.lock").exists());
        }
        assert_eq!(fs::metadata(p.config()).unwrap().ino(), original);
        assert_eq!(fs::metadata(&candidate).unwrap().ino(), replacement);
        assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
        assert_eq!(fs::read(candidate).unwrap(), save.yaml());
    }
}

#[test]
fn an_unresolved_proposal_prevents_another_edit_from_reserving_the_live_name() {
    let p = Profile::new();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let first = worker.backup(2).unwrap();
    worker.stage_settings(&first, &save).unwrap();
    let next = worker.backup(3).unwrap();
    assert_eq!(
        worker.reserve_settings_publication(&next, &save),
        Err(CheckpointError::Recovery(RecoveryError::IncompleteSet))
    );
    assert!(!p.profile().join(PENDING).exists());
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    worker.begin_discard(2).unwrap();
    worker.reserve_settings_publication(&next, &save).unwrap();
    assert_eq!(
        worker
            .complete_settings_publication(3, save.proposed_sha256())
            .unwrap()
            .generation,
        next
    );
}

#[test]
fn withdrawal_can_release_only_an_unexchanged_profile_and_keeps_the_checked_proposal_private() {
    if run_in_own_process(stringify!(
        withdrawal_can_release_only_an_unexchanged_profile_and_keeps_the_checked_proposal_private
    )) {
        return;
    }
    use ifw_persistence::recovery::withdraw_settings_publication;
    for publish in [false, true] {
        let p = Profile::new();
        let (mut worker, save) = settings_worker(&p, &p.backups());
        let generation = worker.backup(2).unwrap();
        worker
            .reserve_settings_publication(&generation, &save)
            .unwrap();
        if publish {
            worker
                .complete_settings_publication(2, save.proposed_sha256())
                .unwrap();
        }
        drop(worker);
        let withdraw = || {
            withdraw_settings_publication(&p.profile(), &p.backups(), 2, ID, save.proposed_sha256())
        };
        if publish {
            assert!(withdraw().is_err());
            assert_eq!(fs::read(p.config()).unwrap(), save.yaml());
        } else {
            assert!(
                withdraw_settings_publication(&p.profile(), &p.backups(), 2, ID, [0; 32]).is_err()
            );
            assert_eq!(withdraw().unwrap(), generation);
            assert_eq!(withdraw().unwrap(), generation);
            assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
            assert_eq!(
                fs::read(
                    p.profile()
                        .join("ifw-withdrawn-0000000000000002")
                        .join(EXCHANGE)
                )
                .unwrap(),
                save.yaml()
            );
            assert!(
                resume_settings_publication(
                    &p.profile(),
                    &p.backups(),
                    2,
                    ID,
                    save.proposed_sha256()
                )
                .is_err()
            );
        }
        drop(PrivateProfileWriter::acquire(&p.profile()).unwrap());
    }
}

#[test]
fn reservation_refuses_a_different_database_at_the_admitted_path() {
    let p = Profile::new();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let generation = worker.backup(2).unwrap();
    fs::rename(p.database(), p.profile().join("original-db")).unwrap();
    fs::copy(p.profile().join("original-db"), p.database()).unwrap();
    assert_eq!(
        worker.reserve_settings_publication(&generation, &save),
        Err(CheckpointError::Recovery(RecoveryError::InvalidFile))
    );
    assert!(!p.profile().join(PENDING).exists());
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
}
