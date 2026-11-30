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

fn published() -> Publication {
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
    let setup = Command::new(python).args(["-I", "-c", r#"
import sqlite3, sys
with sqlite3.connect(sys.argv[1]) as db:
    db.executescript(sys.argv[2])
    db.execute("INSERT INTO owned_albums VALUES (?, ?, ?, ?)", (sys.argv[3], sys.argv[4], "prior", "prior-id"))
"#]).arg(profile.join("sync-state.db")).arg(SQL).arg(&account).arg(SOURCE).status().unwrap();
    assert!(setup.success());
    let session = StorageSession::start(
        StartupProfile {
            directory: &profile,
            backup_root: &backups,
            journal: SourceJournal::Rollback,
            sequence: 1,
            profile_id: PROFILE_ID,
            approved_config_sha256: approved,
            text_profile: TEXT,
        },
        |_| {},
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
    let generation = drained.backup(2).unwrap();
    let applied = drained.publish_settings(&generation, &save).unwrap();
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

fn assert_lock_held(directory: &Path) {
    match PrivateProfileWriter::acquire(directory) {
        Err(ConfigFileError::Io(e)) => assert_eq!(e, io::ErrorKind::WouldBlock),
        _ => panic!("a second writer must refuse the occupied lock"),
    }
}

#[cfg(target_os = "linux")]
fn has_open_fd_for(path: &Path) -> bool {
    use std::os::unix::fs::MetadataExt;
    let file = fs::metadata(path).unwrap();
    fs::read_dir("/proc/self/fd").unwrap().any(|entry| {
        // Other tests may close an unrelated descriptor during enumeration.
        entry
            .unwrap()
            .path()
            .metadata()
            .is_ok_and(|m| (m.dev(), m.ino()) == (file.dev(), file.ino()))
    })
}

#[test]
fn published_restart_keeps_the_writer_and_runs_startup_for_the_saved_account() {
    let Publication {
        fixture,
        saved,
        old_queue,
        old_token,
        account,
        drained,
        applied,
    } = published();
    let profile = fixture.0.join("profile");
    let mut status = Vec::new();
    let clock = Cell::new(0);
    let session = drained
        .restart_after_publication(
            &applied,
            3,
            |time| {
                assert_lock_held(&profile);
                #[cfg(target_os = "linux")]
                assert_eq!(
                    has_open_fd_for(&profile.join("sync-state.db")),
                    time.is_some()
                );
                status.push(time);
            },
            || {
                assert_lock_held(&profile);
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
    PrivateProfileWriter::acquire(&profile).unwrap();
}

#[test]
fn failed_publication_restart_preserves_the_saved_configuration_and_original_backup() {
    let Publication {
        fixture,
        saved,
        drained,
        applied,
        ..
    } = published();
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
    PrivateProfileWriter::acquire(&profile).unwrap();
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
    } = published();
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
