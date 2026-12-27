//! Run the normal apply check and the original transport together.
use ifw_immich::access::{PermissionRequirements, connection::ConnectionStep};
use ifw_persistence::config_file::ConfigDirectory;
use ifw_persistence::config_yaml::{LegacyTextProfile, RuntimeConfig, decode_with_profile};
use immich_folder_watch::settings_session::{PrepareApplyError, SettingsSession};
use immich_folder_watch::{ApplyCheckError, check_apply_access_http, check_apply_connection_http};
use std::{
    fs,
    path::{Path, PathBuf},
    sync::Arc,
};

const MARKER: &[u8] = b"ifw-apply-connection-qa-v1";

fn private_root() -> PathBuf {
    // A compiler archive can run in a different checkout on the disposable guest.
    let fixture = PathBuf::from(std::env::var_os("IFW_APPLY_FIXTURE").unwrap());
    assert!(fixture.is_absolute());
    let root = fs::canonicalize(&fixture).unwrap();
    assert_eq!(
        root,
        fs::canonicalize(std::env::current_dir().unwrap()).unwrap()
    );
    let parent = fs::canonicalize(fixture.parent().unwrap()).unwrap();
    assert_eq!(root, parent.join(fixture.file_name().unwrap()));
    let marker = root.join("qa.marker");
    let stat = fs::symlink_metadata(&marker).unwrap();
    assert!(stat.is_file() && stat.len() == MARKER.len() as u64);
    assert!(fs::read(marker).unwrap() == MARKER);
    root
}

fn select_profile(path: &Path) -> ConfigDirectory {
    use std::{ffi::OsStr, io::Read};
    let selected = ConfigDirectory::open(path).unwrap();
    let mut marker = selected
        .directory()
        .open_single_link_file(OsStr::new("qa.marker"))
        .unwrap();
    assert_eq!(marker.metadata().unwrap().len(), MARKER.len() as u64);
    let mut bytes = [0; MARKER.len()];
    marker.read_exact(&mut bytes).unwrap();
    assert_eq!(bytes, MARKER);
    selected
}

fn load(root: &Path, name: &str, port: u16, key: &str) -> (SettingsSession, Arc<RuntimeConfig>) {
    let folder = root.join(name);
    let profile = LegacyTextProfile::IcuUnicode15_1;
    let mut session = SettingsSession::open(select_profile(&folder), profile).unwrap();
    if name == "second" {
        let stored = session.document().settings().immich;
        assert!(stored.server_api_url().ends_with("/previous/api"));
        assert!(stored.expose_api_key() == "synthetic-previous");
        session
            .set_immich_connection(
                &format!("  https://127.0.0.1:{port}/{name}/api\u{3000}"),
                &format!("\u{0085}{key}  "),
            )
            .unwrap();
    }
    let runtime = session.begin_apply().unwrap();
    let view = runtime.settings();
    assert_eq!(view.watch.sources.len(), 1);
    assert_eq!(Path::new(&view.watch.sources[0].path), folder.join("Média"));
    assert!(view.immich.server_api_url() == format!("https://127.0.0.1:{port}/{name}/api"));
    assert!(view.immich.expose_api_key() == key);
    assert_eq!(view.immich.allow_insecure_http(), name == "second");
    let save = runtime.prepare_save().unwrap();
    assert_eq!(save.original_sha256(), session.document().original_sha256());
    let reopened = decode_with_profile(save.yaml(), profile).unwrap();
    assert_eq!(reopened.settings().immich, view.immich);
    assert_eq!(
        reopened.settings().logging.target(),
        if cfg!(windows) {
            "eventLog"
        } else {
            "journald"
        }
    );
    (session, runtime)
}

#[tokio::test(flavor = "current_thread")]
#[ignore = "requires the private TLS peer and disposable profiles"]
async fn two_checked_drafts_and_a_local_refusal() {
    let root = private_root();
    let ports: Vec<u16> = std::env::var("IFW_APPLY_PORTS")
        .unwrap()
        .split(',')
        .map(|port| port.parse().unwrap())
        .collect();
    let [one, two, unused] = ports[..] else {
        panic!("three local peers are required")
    };
    assert!(one != two && two != unused && one != unused && !ports.contains(&0));
    let (mut first_session, first) = load(&root, "first", one, "synthetic-first");
    let (mut second_session, second) = load(&root, "second", two, "synthetic-second");
    let (mut invalid_session, invalid) = load(&root, "invalid", unused, "synthetic-invalid");
    let mut second_check =
        std::pin::pin!(check_apply_connection_http(&second, Path::is_dir, "3.0.4"));
    // Start the actual check before changing the editor again. The private
    // TLS peer requires an asynchronous exchange before it can return a result.
    std::future::poll_fn(|cx| {
        assert!(second_check.as_mut().poll(cx).is_pending());
        std::task::Poll::Ready(())
    })
    .await;
    let next_url = format!("https://127.0.0.1:{unused}/next/api");
    second_session
        .set_immich_connection(&next_url, "synthetic-next")
        .unwrap();
    let prior = check_apply_connection_http(&first, Path::is_dir, "3.0.4")
        .await
        .unwrap();
    let latest = second_check.await.unwrap();
    let refused = check_apply_connection_http(&invalid, Path::is_dir, "3.0.4").await;
    for session in [
        &mut first_session,
        &mut second_session,
        &mut invalid_session,
    ] {
        session.recheck_original().unwrap();
    }
    assert_eq!(
        second_session.document().settings().immich.server_api_url(),
        next_url
    );
    let Err(ApplyCheckError::LocalSettings(errors)) = refused else {
        panic!("expected a local rejection")
    };
    assert_eq!(errors.len(), 1);
    assert_eq!(
        errors[0].to_string(),
        "retry.maxAttempts must be greater than zero."
    );
    assert!(std::ptr::eq(prior.draft(), first.as_ref()));
    assert!(std::ptr::eq(latest.draft(), second.as_ref()));
    for (checked, album, sync, via) in [
        (&prior, false, false, "server/ping"),
        (&latest, true, true, "server-info"),
    ] {
        assert_eq!(
            checked.requirements(),
            PermissionRequirements::new(album, sync)
        );
        let observed = checked.connection();
        assert_eq!(observed.next(), ConnectionStep::PermissionChecksRequired);
        assert_eq!(
            observed.url().message,
            format!("Immich URL reached successfully via '{via}'.")
        );
        assert_eq!(observed.api_key().message, "API key accepted by Immich.");
        assert!(checked.failure_result().is_none());
    }
    assert!(prior.connection().target().expose_api_key() == "synthetic-first");
    assert!(latest.connection().target().expose_api_key() == "synthetic-second");
}

#[tokio::test(flavor = "current_thread")]
#[ignore = "requires the private TLS permission peer and an editable synthetic profile"]
async fn edited_draft_checks_all_permissions_with_the_original_key() {
    use ifw_immich::access::CheckState;

    let root = private_root();
    let port: u16 = std::env::var("IFW_APPLY_PORTS").unwrap().parse().unwrap();
    let (mut session, draft) = load(&root, "second", port, "synthetic-second");
    session
        .set_immich_connection("https://unused.invalid/api", "synthetic-next")
        .unwrap();
    let checked = check_apply_access_http(&draft, Path::is_dir, "3.0.4")
        .await
        .unwrap();
    assert!(std::ptr::eq(checked.draft(), draft.as_ref()));
    let report = checked.result();
    assert_eq!(report.url.state, CheckState::Passed);
    assert_eq!(report.api_key.state, CheckState::Passed);
    assert_eq!(report.permissions_summary.state, CheckState::Failed);
    assert_eq!(report.permission_results.len(), 10);
    for row in &report.permission_results {
        assert!(row.blocks_config_verification);
        let expected = if row.permission_name == "asset.delete" {
            CheckState::Failed
        } else {
            CheckState::Passed
        };
        assert_eq!(row.outcome.state, expected, "{}", row.permission_name);
    }
    assert_eq!(
        report.blocking_errors().collect::<Vec<_>>(),
        ["Asset Delete: Trash assets is not permitted for this API key."]
    );
    assert!(matches!(
        session.prepare_apply(checked),
        Err(PrepareApplyError::Superseded)
    ));
    session.recheck_original().unwrap();
}

#[tokio::test(flavor = "current_thread")]
#[ignore = "requires the private TLS peer and an edited upload-only profile"]
async fn optional_delete_denial_allows_the_checked_upload_profile() {
    use ifw_immich::access::CheckState;
    let root = private_root();
    let port: u16 = std::env::var("IFW_APPLY_PORTS").unwrap().parse().unwrap();
    let (mut session, draft) = load(&root, "second", port, "synthetic-second");
    let checked = check_apply_access_http(&draft, Path::is_dir, "3.0.4")
        .await
        .unwrap();
    let report = checked.result();
    assert_eq!(report.permission_results.len(), 10);
    assert!(
        report
            .permission_results
            .iter()
            .any(|row| row.permission_name == "asset.delete"
                && row.outcome.state == CheckState::Failed
                && !row.blocks_config_verification)
    );
    assert!(report.blocking_errors().next().is_none());
    let prepared = session
        .prepare_apply(checked)
        .unwrap()
        .recheck_source()
        .unwrap();
    let expected = draft.prepare_save().unwrap();
    assert_eq!(prepared.original_sha256(), expected.original_sha256());
    assert_eq!(prepared.yaml_byte_length(), expected.yaml().len());
}

#[tokio::test(flavor = "current_thread")]
#[ignore = "requires a private TLS peer with an untrusted issuer"]
async fn ordinary_apply_rejects_an_untrusted_tls_peer() {
    let root = private_root();
    let port: u16 = std::env::var("IFW_APPLY_PORTS").unwrap().parse().unwrap();
    assert_ne!(port, 0);
    let (mut session, draft) = load(&root, "untrusted", port, "synthetic-untrusted");
    let checked = check_apply_access_http(&draft, Path::is_dir, "3.0.4")
        .await
        .unwrap();
    assert!(std::ptr::eq(checked.draft(), draft.as_ref()));
    let report = checked.result();
    assert_eq!(report.url.state, ifw_immich::access::CheckState::Failed);
    assert_eq!(
        report.url.message,
        "URL check failed. URL check failed for 'server-info': The request to the configured Immich server failed."
    );
    assert_eq!(
        report.api_key.state,
        ifw_immich::access::CheckState::NotChecked
    );
    let errors = report
        .blocking_errors()
        .map(|message| message.into_owned())
        .collect::<Vec<_>>();
    assert!(!errors.is_empty());
    assert!(
        matches!(session.prepare_apply(checked), Err(PrepareApplyError::Blocked(actual)) if actual == errors)
    );
    session.recheck_original().unwrap();
}

/// A private directory for the file-handle checks which run without a server.
struct FileFixture(PathBuf);

impl FileFixture {
    fn new() -> Self {
        use std::io::ErrorKind;
        use std::sync::atomic::{AtomicU64, Ordering};
        static NEXT: AtomicU64 = AtomicU64::new(0);
        loop {
            let root = std::env::temp_dir().join(format!(
                "ifw-settings-session-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            #[cfg(unix)]
            let created = {
                use std::os::unix::fs::DirBuilderExt;
                fs::DirBuilder::new().mode(0o700).create(&root)
            };
            #[cfg(windows)]
            let created = fs::create_dir(&root);
            match created {
                Ok(()) => return Self(root),
                Err(error) if error.kind() == ErrorKind::AlreadyExists => continue,
                Err(error) => panic!("cannot reserve a synthetic settings directory: {error}"),
            }
        }
    }

    fn create_profile(&self, name: &str, bytes: &[u8]) -> PathBuf {
        let path = self.0.join(name);
        fs::create_dir(&path).unwrap();
        fs::write(path.join("config.yaml"), bytes).unwrap();
        fs::write(path.join("qa.marker"), MARKER).unwrap();
        path
    }
}

impl Drop for FileFixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn lossy_profile_stays_inspectable_and_refuses_edits_and_runtime_checks() {
    use ifw_persistence::config_yaml::LossyDecoding;
    use immich_folder_watch::settings_session::SettingsError;

    let original = b"# \xff\nretry: {maxAttempts: 0}\n";
    let fixture = FileFixture::new();
    let profile = fixture.create_profile("profile", original);
    let mut session = SettingsSession::open(
        select_profile(&profile),
        LegacyTextProfile::ManagedInvariant10_0_12,
    )
    .unwrap();
    let document = session.document();
    assert!(document.had_decoding_errors());
    assert_eq!(document.settings().retry.max_attempts, 0);
    assert_eq!(
        session.set_immich_connection("https://fixture.invalid/api", "synthetic"),
        Err(LossyDecoding)
    );
    assert!(matches!(
        session.runtime_settings(),
        Err(SettingsError::ReadOnly(_))
    ));
    session.recheck_original().unwrap();
    assert_eq!(fs::read(profile.join("config.yaml")).unwrap(), original);
}

#[test]
fn session_rejects_rebinding_to_an_identical_replacement() {
    use ifw_persistence::config_file::{ActiveConfigFile, ConfigFileError};

    let original = b"logging: {target: journald}\nwatch: {sources: [{path: media}]}\n";
    let fixture = FileFixture::new();
    let profile = fixture.create_profile("profile", original);
    let media = profile.join("media");
    fs::create_dir(&media).unwrap();
    let text = LegacyTextProfile::IcuUnicode17_0;
    {
        // Recovery continues to see the stored logging selection on both platforms.
        let root = safe_fs::Directory::open_root(&profile).unwrap();
        let (_, document) = ActiveConfigFile::open(&root, text).unwrap();
        assert_eq!(
            document
                .into_editable()
                .unwrap()
                .document()
                .settings()
                .logging
                .target(),
            "journald"
        );
    }
    let mut session = SettingsSession::open(select_profile(&profile), text).unwrap();
    let snapshot = session.runtime_settings().unwrap();
    // TEMP on Windows may name the same directory through an 8.3 alias.
    assert_eq!(
        fs::canonicalize(&snapshot.settings().watch.sources[0].path).unwrap(),
        fs::canonicalize(media).unwrap()
    );
    assert_eq!(
        snapshot.settings().logging.target(),
        if cfg!(windows) {
            "eventLog"
        } else {
            "journald"
        }
    );
    session.recheck_original().unwrap();
    let config = profile.join("config.yaml");
    fs::rename(&config, profile.join("prior.yaml")).unwrap();
    fs::write(&config, original).unwrap();
    assert_eq!(
        session.recheck_original(),
        Err(ConfigFileError::EntryChanged)
    );
    let mut replacement = SettingsSession::open(select_profile(&profile), text).unwrap();
    replacement.recheck_original().unwrap();
    assert_eq!(
        replacement.document().original_sha256(),
        session.document().original_sha256()
    );
    fs::write(
        &config,
        b"logging: {target: eventLog}\nwatch: {sources: [{path: media}]}\n",
    )
    .unwrap();
    assert_eq!(
        replacement.recheck_original(),
        Err(ConfigFileError::ContentsChanged)
    );
}

#[cfg(target_os = "linux")]
#[test]
fn session_opens_the_selected_directory_after_its_name_is_replaced() {
    use ifw_persistence::config_file::ConfigFileError;

    let fixture = FileFixture::new();
    let original = b"immich: {serverApiUrl: 'https://original.invalid/api'}\nwatch: {sources: [{path: media}]}\n";
    let foreign = b"immich: {serverApiUrl: 'https://replacement.invalid/api'}\n";
    let path = fixture.create_profile("profile", original);
    let selected = select_profile(&path);
    let moved = fixture.0.join("original");
    fs::rename(&path, &moved).unwrap();
    assert_eq!(fixture.create_profile("profile", foreign), path);

    let text = LegacyTextProfile::IcuUnicode17_0;
    let mut session = SettingsSession::open(selected, text).unwrap();
    let snapshot = session.runtime_settings().unwrap();
    assert_eq!(
        snapshot.settings().immich.server_api_url(),
        "https://original.invalid/api"
    );
    assert_eq!(
        Path::new(&snapshot.settings().watch.sources[0].path),
        path.join("media")
    );
    session.recheck_original().unwrap();

    let replacement = SettingsSession::open(select_profile(&path), text).unwrap();
    assert_eq!(
        replacement.document().settings().immich.server_api_url(),
        "https://replacement.invalid/api"
    );
    fs::write(path.join("config.yaml"), b"{}").unwrap();
    session.recheck_original().unwrap();
    fs::write(moved.join("config.yaml"), b"{}").unwrap();
    assert_eq!(
        session.recheck_original(),
        Err(ConfigFileError::ContentsChanged)
    );
}
