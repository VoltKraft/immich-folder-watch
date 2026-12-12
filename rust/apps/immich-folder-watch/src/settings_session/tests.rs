use super::*;
use crate::check_apply_access;
use ifw_immich::access::{
    CheckState,
    connection::{AccessFailure, AccessRequest, AccessResponse, AccessTarget, AccessTransport},
};
use std::{
    fs, io,
    path::PathBuf,
    sync::atomic::{AtomicU64, Ordering},
};

static NEXT: AtomicU64 = AtomicU64::new(0);
const ORIGINAL: &[u8] = b"immich: {serverApiUrl: 'https://first.invalid/api', apiKey: synthetic-one}\nwatch: {extensions: [jpg], sources: [{path: media}]}\n";

struct Profile {
    root: PathBuf,
    path: PathBuf,
}

impl Profile {
    fn new(bytes: &[u8]) -> Self {
        loop {
            let directory = std::env::temp_dir().join(format!(
                "ifw-prepare-apply-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            #[cfg(unix)]
            let created = {
                use std::os::unix::fs::DirBuilderExt;
                fs::DirBuilder::new().mode(0o700).create(&directory)
            };
            #[cfg(windows)]
            let created = fs::create_dir(&directory);
            match created {
                Ok(()) => {
                    let path = directory.join("profile");
                    fs::create_dir(&path).unwrap();
                    fs::write(path.join("config.yaml"), bytes).unwrap();
                    return Self {
                        root: directory,
                        path,
                    };
                }
                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => continue,
                Err(error) => panic!("cannot create the synthetic settings profile: {error}"),
            }
        }
    }

    fn open(&self) -> SettingsSession {
        SettingsSession::open(
            ConfigDirectory::open(&self.path).unwrap(),
            LegacyTextProfile::IcuUnicode15_1,
        )
        .unwrap()
    }
}

impl Drop for Profile {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.root).unwrap();
    }
}

struct Access(Option<AccessRequest>);

impl AccessTransport for Access {
    async fn send(
        &mut self,
        _: AccessTarget<'_>,
        request: AccessRequest,
    ) -> Result<AccessResponse, AccessFailure> {
        Ok(AccessResponse {
            status: match self.0 {
                Some(AccessRequest::Albums) if request == AccessRequest::Albums => 401,
                Some(denied) if denied == request => 403,
                _ => 200,
            },
            body: String::new(),
        })
    }
}

async fn check(snapshot: &RuntimeConfig, deny: Option<AccessRequest>) -> DraftAccess<'_> {
    check_apply_access(snapshot, |_| true, &mut Access(deny))
        .await
        .unwrap()
}

#[tokio::test(flavor = "current_thread")]
async fn reservation_blocks_editor_admission_and_consumes_a_checked_preparation() {
    use ifw_persistence::config_file::SETTINGS_TRANSACTION_RESERVATION;

    let profile = Profile::new(ORIGINAL);
    let mut editor = profile.open();
    let snapshot = editor.begin_apply().unwrap();
    let prepared = editor.prepare_apply(check(&snapshot, None).await).unwrap();
    let reservation = profile.path.join(SETTINGS_TRANSACTION_RESERVATION);
    fs::create_dir(&reservation).unwrap();

    assert!(matches!(
        SettingsSession::open(
            ConfigDirectory::open(&profile.path).unwrap(),
            LegacyTextProfile::IcuUnicode15_1,
        ),
        Err(SettingsError::Source(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    ));
    assert!(matches!(
        prepared.recheck_source(),
        Err(ConfigFileError::SettingsTransactionReservationPresent)
    ));
    assert!(matches!(
        editor.begin_apply(),
        Err(SettingsError::Source(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    ));
    fs::remove_dir(reservation).unwrap();
    assert!(matches!(
        editor.prepare_apply(check(&snapshot, None).await),
        Err(PrepareApplyError::Superseded)
    ));
    let fresh = editor.begin_apply().unwrap();
    assert!(editor.prepare_apply(check(&fresh, None).await).is_ok());
    assert_eq!(
        fs::read(profile.path.join("config.yaml")).unwrap(),
        ORIGINAL
    );
}

#[tokio::test(flavor = "current_thread")]
async fn preparation_uses_checked_normalized_bytes_and_only_required_failures_block() {
    let profile = Profile::new(ORIGINAL);
    let mut session = profile.open();
    session
        .set_immich_connection(" https://edited.invalid/api ", " synthetic-two ")
        .unwrap();
    for denied in [AccessRequest::Albums, AccessRequest::EmptyAssetUpload] {
        let snapshot = session.begin_apply().unwrap();
        let result = check(&snapshot, Some(denied)).await;
        let expected = result
            .result()
            .blocking_errors()
            .map(|message| message.into_owned())
            .collect::<Vec<_>>();
        assert_eq!(expected.len(), 1);
        assert!(
            matches!(session.prepare_apply(result), Err(PrepareApplyError::Blocked(messages)) if messages == expected)
        );
        assert!(matches!(
            session.prepare_apply(check(&snapshot, None).await),
            Err(PrepareApplyError::Superseded)
        ));
    }

    let snapshot = session.begin_apply().unwrap();
    let result = check(&snapshot, Some(AccessRequest::CreateAlbum)).await;
    assert!(
        result
            .result()
            .permission_results
            .iter()
            .any(|row| !row.blocks_config_verification && row.outcome.state == CheckState::Failed)
    );
    let old_digest = session.document().original_sha256();
    let expected = snapshot.prepare_save().unwrap();
    {
        let prepared = session.prepare_apply(result).unwrap();
        assert!(prepared.save.yaml() == expected.yaml());
        assert!(prepared.save.yaml() != ORIGINAL);
        assert_eq!(prepared.yaml_byte_length(), expected.yaml().len());
        assert_eq!(prepared.original_sha256(), old_digest);
        drop(prepared.recheck_source().unwrap());
    }
    assert!(matches!(
        session.prepare_apply(check(&snapshot, None).await),
        Err(PrepareApplyError::Superseded)
    ));
    assert_eq!(
        fs::read(profile.path.join("config.yaml")).unwrap(),
        ORIGINAL
    );
    assert_eq!(fs::read_dir(&profile.path).unwrap().count(), 1);
}

#[tokio::test(flavor = "current_thread")]
async fn foreign_unchanged_and_superseded_results_cannot_prepare_a_save() {
    let profile = Profile::new(ORIGINAL);
    let mut first = profile.open();
    let mut second = profile.open();
    let a = first.begin_apply().unwrap();
    let b = second.begin_apply().unwrap();
    let detached = first.runtime_settings().unwrap();
    for foreign in [&*b, &detached] {
        assert!(matches!(
            first.prepare_apply(check(foreign, None).await),
            Err(PrepareApplyError::Superseded)
        ));
    }
    let approved = check(&a, None).await;
    first
        .set_immich_connection("https://second.invalid/api", "synthetic-two")
        .unwrap();
    first
        .set_immich_connection("https://first.invalid/api", "synthetic-one")
        .unwrap();
    assert!(matches!(
        first.prepare_apply(approved),
        Err(PrepareApplyError::Superseded)
    ));
    let current = first.begin_apply().unwrap();
    let latest = first.begin_apply().unwrap();
    assert!(matches!(
        first.prepare_apply(check(&current, None).await),
        Err(PrepareApplyError::Superseded)
    ));
    assert!(first.prepare_apply(check(&latest, None).await).is_ok());
    assert!(second.prepare_apply(check(&b, None).await).is_ok());
}

#[tokio::test(flavor = "current_thread")]
async fn cancel_after_access_refuses_the_finished_report_and_preserves_a_new_attempt() {
    let profile = Profile::new(ORIGINAL);
    let mut editor = profile.open();
    let draft = editor.begin_apply().unwrap();
    let finished = check(&draft, None).await;
    assert_eq!(finished.result().blocking_errors().count(), 0);
    assert!(editor.cancel_apply(&draft));
    assert!(!editor.cancel_apply(&draft));
    assert!(matches!(
        editor.prepare_apply(finished),
        Err(PrepareApplyError::Superseded)
    ));
    let next = editor.begin_apply().unwrap();
    let foreign = profile.open().begin_apply().unwrap();
    assert!(!editor.cancel_apply(&draft));
    assert!(!editor.cancel_apply(&foreign));
    assert!(editor.prepare_apply(check(&next, None).await).is_ok());
    assert_eq!(
        fs::read(profile.path.join("config.yaml")).unwrap(),
        ORIGINAL
    );
}

#[tokio::test(flavor = "current_thread")]
async fn preparation_checks_original_bytes_and_identical_replacement_before_handoff() {
    let profile = Profile::new(ORIGINAL);
    let path = profile.path.join("config.yaml");
    let mut session = profile.open();
    let snapshot = session.begin_apply().unwrap();
    let result = check(&snapshot, None).await;
    fs::write(&path, b"# new original\n").unwrap();
    assert!(matches!(
        session.prepare_apply(result),
        Err(PrepareApplyError::Source(ConfigFileError::ContentsChanged))
    ));

    fs::write(&path, ORIGINAL).unwrap();
    let snapshot = session.begin_apply().unwrap();
    let prepared = session.prepare_apply(check(&snapshot, None).await).unwrap();
    fs::rename(&path, profile.path.join("original.yaml")).unwrap();
    fs::write(&path, ORIGINAL).unwrap();
    assert!(matches!(
        prepared.recheck_source(),
        Err(ConfigFileError::EntryChanged)
    ));
    let snapshot = session.begin_apply().unwrap();
    assert!(matches!(
        session.prepare_apply(check(&snapshot, None).await),
        Err(PrepareApplyError::Source(ConfigFileError::EntryChanged))
    ));
}

#[test]
fn a_lossy_file_cannot_begin_an_apply_attempt() {
    let mut bytes = Vec::from(b"#\xff\n".as_slice());
    bytes.extend_from_slice(ORIGINAL);
    let profile = Profile::new(&bytes);
    let mut session = profile.open();
    assert!(matches!(
        session.begin_apply(),
        Err(SettingsError::ReadOnly(_))
    ));
    assert_eq!(fs::read(profile.path.join("config.yaml")).unwrap(), bytes);
}

#[cfg(target_os = "linux")]
#[tokio::test(flavor = "current_thread")]
async fn rebinding_a_profile_directory_cannot_prepare_its_held_entry_for_save() {
    let profile = Profile::new(ORIGINAL);
    let mut session = profile.open();
    let snapshot = session.begin_apply().unwrap();
    let result = check(&snapshot, None).await;
    let moved = profile.root.join("moved");
    fs::rename(&profile.path, &moved).unwrap();
    fs::create_dir(&profile.path).unwrap();
    fs::write(profile.path.join("config.yaml"), ORIGINAL).unwrap();
    assert!(matches!(
        session.prepare_apply(result),
        Err(PrepareApplyError::Source(ConfigFileError::DirectoryChanged))
    ));
    assert_eq!(fs::read(moved.join("config.yaml")).unwrap(), ORIGINAL);
}
