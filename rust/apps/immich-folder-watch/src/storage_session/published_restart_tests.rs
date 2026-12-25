use super::*;
use ifw_persistence::{
    config_yaml::decode_with_profile,
    recovery::{AppliedSettings, RecoveryError, verify_generation},
};
use std::{
    cell::Cell,
    fs,
    path::{Path, PathBuf},
    process::Command,
    sync::atomic::{AtomicU64, Ordering},
};

#[cfg(target_os = "linux")]
const SQL: &str = include_str!("../../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
#[cfg(windows)]
const SQL: &str = include_str!("../../../../tests/fixtures/legacy/windows/sqlite/insensitive.sql");
const ORIGINAL: &[u8] =
    b"immich: {serverApiUrl: 'https://original.invalid/api', apiKey: first-synthetic}\n";
const TEXT: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;
const PROFILE_ID: [u8; 32] = [77; 32];
#[cfg(target_os = "linux")]
const SOURCE: &str = "/ifw-published-restart/media";

#[cfg(windows)]
const SOURCE: &str = r"C:\IFW-PUBLISHED-RESTART\MEDIA";

fn create_private_directory(path: &Path) -> io::Result<()> {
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

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        loop {
            let p = std::env::temp_dir().join(format!(
                "ifw-published-restart-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            match create_private_directory(&p) {
                Ok(()) => return Self(p),
                Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
                Err(e) => panic!("private test directory: {e}"),
            }
        }
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

struct Publication {
    fixture: Fixture,
    saved: Vec<u8>,
    old_queue: StorageHandle,
    old_token: AlbumSession,
    account: String,
    drained: QuiescedStorage,
    applied: AppliedSettings,
}

fn published(journal: SourceJournal, observe_writer: impl Fn(&Path)) -> Publication {
    let fixture = Fixture::new();
    for child in ["profile", "backups"] {
        create_private_directory(&fixture.0.join(child)).unwrap();
    }
    let profile = fixture.0.join("profile");
    let backups = fixture.0.join("backups");
    fs::write(profile.join("config.yaml"), ORIGINAL).unwrap();
    let decoded = decode_with_profile(ORIGINAL, TEXT).unwrap();
    let approved = decoded.original_sha256();
    let mut edit = decoded.into_editable().unwrap();
    edit.set_immich_connection("https://next.invalid/api", "second-synthetic");
    let save = edit.prepare_save().unwrap();
    let account = decode_with_profile(save.yaml(), TEXT)
        .unwrap()
        .sync_account_scope()
        .unwrap();
    // Populate the same four-table shipping fixture used by the persistence oracle.
    let python = if cfg!(windows) { "python" } else { "python3" };
    let mode = match journal {
        SourceJournal::Rollback => "delete",
        SourceJournal::QuiescentWal => "wal",
        SourceJournal::Wal => panic!("the fixture closes its only SQLite connection"),
    };
    let setup = Command::new(python).args(["-I", "-c", r#"
import sqlite3, sys
with sqlite3.connect(sys.argv[1]) as db:
    assert db.execute("PRAGMA journal_mode=" + sys.argv[5]).fetchone() == (sys.argv[5],)
    db.executescript(sys.argv[2])
    db.execute("INSERT INTO owned_albums VALUES (?, ?, ?, ?)", (sys.argv[3], sys.argv[4], "prior", "prior-id"))
db.close()
"#]).arg(profile.join("sync-state.db")).arg(SQL).arg(&account).arg(SOURCE).arg(mode).status().unwrap();
    assert!(setup.success());
    let lease = PrivateProfileWriter::acquire(&profile).unwrap();
    assert_eq!(
        SourceJournal::detect(&profile.join("sync-state.db")).unwrap(),
        journal
    );
    assert!(!profile.join("sync-state.db-wal").try_exists().unwrap());
    assert!(!profile.join("sync-state.db-shm").try_exists().unwrap());
    observe_writer(&profile);
    let session = StorageSession::start_with_writer(
        StartupProfile {
            directory: &profile,
            backup_root: &backups,
            journal,
            sequence: 1,
            profile_id: PROFILE_ID,
            approved_config_sha256: approved,
            text_profile: TEXT,
        },
        lease,
        |_| observe_writer(&profile),
        || UtcTicks::from_ticks(1).unwrap(),
    )
    .unwrap();
    let old_token = session.albums().clone();
    let old_queue = session.handle();
    old_queue
        .try_record_successful_sync(account.clone(), UtcTicks::from_ticks(123).unwrap())
        .unwrap()
        .wait()
        .unwrap();
    let mut drained = session.quiesce().unwrap();
    observe_writer(&profile);
    let generation = drained.backup(2).unwrap();
    let applied = drained.publish_settings(&generation, &save).unwrap();
    observe_writer(&profile);
    Publication {
        fixture,
        saved: save.yaml().to_vec(),
        old_queue,
        old_token,
        account,
        drained,
        applied,
    }
}

const PEER_DIRECTORY: &str = "IFW_TEST_PUBLISHED_RESTART_PEER";

fn peer_observes(directory: &Path, expected: &str) {
    let output = Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "storage_session::published_restart_tests::published_restart_keeps_the_writer_and_runs_startup_for_the_saved_account",
            "--nocapture",
        ])
        .env(PEER_DIRECTORY, directory)
        .output()
        .unwrap();
    assert!(
        output.status.success()
            && String::from_utf8_lossy(&output.stderr)
                .lines()
                .any(|s| s == expected),
        "writer peer failed: {}{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
}

#[cfg(target_os = "linux")]
fn assert_restart_handles(path: &Path, running: bool, wal: bool) {
    use std::os::unix::fs::MetadataExt;
    const O_PATH: u32 = 0x200000;
    let file = fs::metadata(path).unwrap();
    let mut metadata_handles = 0;
    let mut data_handles = 0;
    for entry in fs::read_dir("/proc/self/fd").unwrap() {
        let entry = entry.unwrap();
        // Other tests may close an unrelated descriptor during enumeration.
        if entry
            .path()
            .metadata()
            .is_ok_and(|m| (m.dev(), m.ino()) == (file.dev(), file.ino()))
        {
            let info =
                fs::read_to_string(Path::new("/proc/self/fdinfo").join(entry.file_name())).unwrap();
            let flags = info
                .lines()
                .find_map(|line| line.strip_prefix("flags:"))
                .unwrap();
            if u32::from_str_radix(flags.trim(), 8).unwrap() & O_PATH == 0 {
                data_handles += 1;
            } else {
                metadata_handles += 1;
            }
        }
    }
    // Only a metadata pin bridges the close. SQLite must reopen the data
    // handle. A running WAL writer retains exactly one fresh metadata pin
    // per file so it can identify a displaced sidecar on a later shutdown.
    // SQLite may defer more than one close while it holds POSIX locks.
    assert_eq!(data_handles > 0, running, "SQLite {path:?}");
    assert_eq!(
        metadata_handles,
        usize::from(!running || wal),
        "metadata {path:?}"
    );
}

#[test]
fn published_restart_keeps_the_writer_and_runs_startup_for_the_saved_account() {
    if let Some(directory) = std::env::var_os(PEER_DIRECTORY) {
        // Check only an already existing lock in the parent test's synthetic profile.
        let directory = PathBuf::from(directory);
        assert_eq!(directory.file_name().unwrap(), "profile");
        assert_eq!(
            directory.parent().unwrap().parent().unwrap(),
            std::env::temp_dir()
        );
        assert!(
            directory
                .parent()
                .unwrap()
                .file_name()
                .unwrap()
                .to_string_lossy()
                .starts_with("ifw-published-restart-")
        );
        let selected = ConfigDirectory::open(&directory).unwrap();
        match PrivateProfileWriter::acquire_selected(&selected) {
            Ok(_) => eprintln!("writer available"),
            Err(ConfigFileError::Io(io::ErrorKind::WouldBlock)) => eprintln!("writer busy"),
            Err(error) => panic!("unexpected peer result: {error}"),
        }
        return;
    }
    let Publication {
        fixture,
        saved,
        old_queue,
        old_token,
        account,
        drained,
        applied,
    } = published(SourceJournal::Rollback, |directory| {
        peer_observes(directory, "writer busy")
    });
    let profile = fixture.0.join("profile");
    let mut status = Vec::new();
    let clock = Cell::new(0);
    let session = drained
        .restart_after_publication(
            &applied,
            3,
            |time| {
                peer_observes(&profile, "writer busy");
                #[cfg(target_os = "linux")]
                assert_restart_handles(&profile.join("sync-state.db"), time.is_some(), false);
                status.push(time);
            },
            || {
                peer_observes(&profile, "writer busy");
                clock.set(clock.get() + 1);
                UtcTicks::from_ticks(639_999_999_999_999_999).unwrap()
            },
        )
        .unwrap();
    assert_eq!(status, [None, Some(UtcTicks::from_ticks(123).unwrap())]);
    assert_eq!(clock.get(), 1);
    assert_eq!(session.revoked_albums(), 1);
    assert!(session.expired_tombstones() > 0);
    assert_eq!(session.session.account_scope, account);
    assert!(matches!(
        old_queue.try_get_last_successful_sync(account),
        Err(SubmitError::Stopped)
    ));
    let source = session.mapping_source(SOURCE).unwrap();
    let current = session.handle();
    assert!(
        current
            .try_get_owned_album(&old_token, source.clone(), "prior".into())
            .unwrap()
            .wait()
            .is_err()
    );
    assert_eq!(
        current
            .try_get_owned_album(session.albums(), source, "prior".into())
            .unwrap()
            .wait()
            .unwrap(),
        None
    );
    assert_eq!(fs::read(profile.join("config.yaml")).unwrap(), saved);
    let backups = fixture.0.join("backups");
    assert_eq!(
        verify_generation(&backups, 2, PROFILE_ID).unwrap(),
        applied.generation
    );
    assert_eq!(
        verify_generation(&backups, 3, PROFILE_ID).unwrap().config,
        applied.config
    );
    session.shutdown().unwrap();
    peer_observes(&profile, "writer available");
}

#[test]
fn published_settings_restart_a_closed_wal_profile_with_its_new_account_clock() {
    let Publication {
        fixture,
        saved,
        account,
        drained,
        applied,
        ..
    } = published(SourceJournal::QuiescentWal, |_| {});
    let profile = fixture.0.join("profile");
    assert_eq!(fs::read(profile.join("config.yaml")).unwrap(), saved);
    assert!(
        fs::metadata(profile.join("sync-state.db-wal"))
            .unwrap()
            .len()
            > 32
    );
    assert!(profile.join("sync-state.db-shm").is_file());
    let expected_clock = UtcTicks::from_ticks(123).unwrap();
    let mut clocks = Vec::new();
    let next = drained
        .restart_after_publication(
            &applied,
            3,
            |time| {
                #[cfg(target_os = "linux")]
                for name in ["sync-state.db", "sync-state.db-wal", "sync-state.db-shm"] {
                    assert_restart_handles(&profile.join(name), time.is_some(), true);
                }
                clocks.push(time);
            },
            || UtcTicks::from_ticks(124).unwrap(),
        )
        .unwrap();
    assert_eq!(clocks, [None, Some(expected_clock)]);
    assert_eq!(next.account_scope(), account);
    assert_eq!(
        next.handle()
            .try_get_last_successful_sync(account)
            .unwrap()
            .wait()
            .unwrap(),
        Some(expected_clock)
    );
    let backups = fixture.0.join("backups");
    assert_eq!(
        verify_generation(&backups, 2, PROFILE_ID).unwrap(),
        applied.generation
    );
    assert_eq!(
        verify_generation(&backups, 3, PROFILE_ID).unwrap().config,
        applied.config
    );
    next.shutdown().unwrap();
}

#[test]
fn published_restart_refuses_a_lost_or_replaced_wal_after_close() {
    use ifw_persistence::initialization::InitializationFailure;

    for replace in [false, true] {
        let Publication {
            fixture,
            saved,
            account,
            drained,
            applied,
            ..
        } = published(SourceJournal::QuiescentWal, |_| {});
        let profile = fixture.0.join("profile");
        let backups = fixture.0.join("backups");
        let mut status = Vec::new();
        let result = drained.restart_after_publication(
            &applied,
            3,
            |time| {
                status.push(time);
                if status.len() == 1 {
                    // The old connection is closed, but its latest clock is still in the WAL.
                    for name in ["sync-state.db-wal", "sync-state.db-shm"] {
                        let source = profile.join(name);
                        let held = fixture.0.join(name);
                        fs::rename(&source, &held).unwrap();
                        if replace {
                            fs::copy(held, source).unwrap();
                        }
                    }
                }
            },
            || UtcTicks::from_ticks(124).unwrap(),
        );
        assert!(
            matches!(
                result,
                Err(RestartSettingsError::Startup(
                    StorageStartError::Initialize(InitializationError {
                        cause: InitializationFailure::UnsafeJournal,
                        backup_path: None,
                        ..
                    })
                ))
            ),
            "replacement: {replace}, observed clocks: {status:?}"
        );
        assert_eq!(status, [None]);
        assert_eq!(fs::read(profile.join("config.yaml")).unwrap(), saved);
        assert_eq!(
            verify_generation(&backups, 2, PROFILE_ID).unwrap(),
            applied.generation
        );
        assert!(verify_generation(&backups, 3, PROFILE_ID).is_err());
        for name in ["sync-state.db-wal", "sync-state.db-shm"] {
            if replace {
                assert_eq!(
                    fs::read(profile.join(name)).unwrap(),
                    fs::read(fixture.0.join(name)).unwrap()
                );
                fs::rename(profile.join(name), fixture.0.join(format!("copy-{name}"))).unwrap();
            } else {
                assert!(!profile.join(name).exists());
            }
            fs::rename(fixture.0.join(name), profile.join(name)).unwrap();
        }
        let owner = PrivateProfileWriter::acquire(&profile).unwrap();
        assert_eq!(
            owner.read_profile_clock(&account).unwrap(),
            Some(UtcTicks::from_ticks(123).unwrap())
        );
    }
}

#[cfg(target_os = "linux")]
#[test]
fn abandoned_restart_records_a_displaced_pair_when_settings_are_reserved() {
    let Publication {
        fixture,
        saved,
        account,
        drained,
        applied,
        ..
    } = published(SourceJournal::QuiescentWal, |_| {});
    let profile = fixture.0.join("profile");
    let reservation = profile.join("settings-transactions");
    let names = ["sync-state.db-wal", "sync-state.db-shm"];
    let result = drained.restart_after_publication(
        &applied,
        3,
        |time| {
            assert!(time.is_none());
            for name in names {
                fs::rename(profile.join(name), fixture.0.join(name)).unwrap();
            }
            fs::create_dir(&reservation).unwrap();
        },
        || panic!("a new worker must not reach expiry"),
    );
    assert!(matches!(
        result,
        Err(RestartSettingsError::Startup(StorageStartError::Profile(
            ConfigFileError::SettingsTransactionReservationPresent
        )))
    ));
    fs::remove_dir(reservation).unwrap();
    assert_eq!(fs::read(profile.join("config.yaml")).unwrap(), saved);
    assert!(verify_generation(&fixture.0.join("backups"), 3, PROFILE_ID).is_err());
    let owner = PrivateProfileWriter::acquire(&profile).unwrap();
    let clock = owner.read_profile_clock(&account);
    assert!(clock.is_err(), "accepted clock with missing WAL: {clock:?}");
    assert!(profile.join("interrupted-wal.v1").is_file());
    for name in names {
        fs::rename(fixture.0.join(name), profile.join(name)).unwrap();
    }
    assert_eq!(
        owner.read_profile_clock(&account).unwrap(),
        Some(UtcTicks::from_ticks(123).unwrap())
    );
}

fn assert_start_refuses(
    directory: &Path,
    backup_root: &Path,
    lease: PrivateProfileWriter,
    expected: ConfigFileError,
) {
    let profile = StartupProfile {
        directory,
        backup_root,
        journal: SourceJournal::Rollback,
        sequence: 1,
        profile_id: PROFILE_ID,
        approved_config_sha256: decode_with_profile(ORIGINAL, TEXT)
            .unwrap()
            .original_sha256(),
        text_profile: TEXT,
    };
    let failure = StorageSession::start_with_writer(
        profile,
        lease,
        |_| panic!("rejected handover reached a status callback"),
        || panic!("rejected handover reached tombstone expiry"),
    );
    assert!(matches!(failure, Err(StorageStartError::Profile(error)) if error == expected));
    assert_eq!(fs::read_dir(backup_root).unwrap().count(), 0);
}

#[test]
fn held_writer_rejects_another_profile_with_identical_yaml() {
    let fixture = Fixture::new();
    let original = fixture.0.join("profile");
    let other = fixture.0.join("other");
    let backups = fixture.0.join("backups");
    create_private_directory(&backups).unwrap();
    for directory in [&original, &other] {
        create_private_directory(directory).unwrap();
        fs::write(directory.join("config.yaml"), ORIGINAL).unwrap();
    }
    let lease = PrivateProfileWriter::acquire(&original).unwrap();
    assert_start_refuses(&other, &backups, lease, ConfigFileError::DirectoryChanged);
    for directory in [&original, &other] {
        assert_eq!(fs::read(directory.join("config.yaml")).unwrap(), ORIGINAL);
        assert!(!directory.join("sync-state.db").exists());
    }
    assert!(!other.join("writer.lock").exists());
    peer_observes(&original, "writer available");
}

#[test]
fn held_writer_rejects_a_settings_reservation_created_after_acquisition() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let backups = fixture.0.join("backups");
    create_private_directory(&profile).unwrap();
    create_private_directory(&backups).unwrap();
    fs::write(profile.join("config.yaml"), ORIGINAL).unwrap();
    let lease = PrivateProfileWriter::acquire(&profile).unwrap();
    let reservation = profile.join("settings-transactions");
    fs::write(&reservation, b"pending inspection").unwrap();
    assert_start_refuses(
        &profile,
        &backups,
        lease,
        ConfigFileError::SettingsTransactionReservationPresent,
    );
    assert_eq!(fs::read(&reservation).unwrap(), b"pending inspection");
    assert_eq!(fs::read(profile.join("config.yaml")).unwrap(), ORIGINAL);
    assert!(!profile.join("sync-state.db").exists());
    fs::remove_file(reservation).unwrap();
    peer_observes(&profile, "writer available");
}

#[test]
fn failed_publication_restart_preserves_the_saved_configuration_and_original_backup() {
    let Publication {
        fixture,
        saved,
        drained,
        applied,
        ..
    } = published(SourceJournal::Rollback, |_| {});
    let mut status = Vec::new();
    // The pre-save generation occupies this sequence. The new startup must fail
    // before revocation and must never start the old account.
    let failure = drained.restart_after_publication(
        &applied,
        2,
        |time| status.push(time),
        || panic!("an unsuccessful initialization must not expire tombstones"),
    );
    assert!(matches!(
        failure,
        Err(RestartSettingsError::Startup(
            StorageStartError::Initialize(_)
        ))
    ));
    assert_eq!(status, [None]);
    let profile = fixture.0.join("profile");
    peer_observes(&profile, "writer available");
    assert_eq!(fs::read(profile.join("config.yaml")).unwrap(), saved);
    assert_eq!(
        verify_generation(&fixture.0.join("backups"), 2, PROFILE_ID).unwrap(),
        applied.generation
    );
}

#[test]
fn a_forged_receipt_cannot_restart_another_drain() {
    let Publication {
        fixture,
        saved,
        drained,
        mut applied,
        ..
    } = published(SourceJournal::Rollback, |_| {});
    applied.config.bytes += 1;
    let failure = drained.restart_after_publication(
        &applied,
        3,
        |_| panic!("a foreign receipt must stop before startup"),
        || unreachable!(),
    );
    assert!(matches!(
        failure,
        Err(RestartSettingsError::Publication(
            CheckpointError::Recovery(RecoveryError::WrongGeneration)
        ))
    ));
    assert_eq!(
        fs::read(fixture.0.join("profile/config.yaml")).unwrap(),
        saved
    );
    assert!(verify_generation(&fixture.0.join("backups"), 3, PROFILE_ID).is_err());
}
