//! Run the normal apply check and the original transport together.
use ifw_immich::access::{PermissionRequirements, connection::ConnectionStep};
use ifw_persistence::{
    config_file::ActiveConfigFile,
    config_yaml::{LegacyTextProfile, RuntimeConfig, decode_with_profile},
};
use immich_folder_watch::{ApplyCheckError, check_apply_connection_http};
use safe_fs::Directory;
use std::{
    fs,
    path::{Path, PathBuf},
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

fn load(root: &Path, name: &str, port: u16, key: &str) -> RuntimeConfig {
    let folder = root.join(name);
    assert_eq!(fs::canonicalize(&folder).unwrap(), folder);
    let marker = folder.join("qa.marker");
    let stat = fs::symlink_metadata(&marker).unwrap();
    assert!(stat.is_file() && stat.len() == MARKER.len() as u64);
    assert!(fs::read(marker).unwrap() == MARKER);
    let dir = Directory::open_root(&folder).unwrap();
    let profile = LegacyTextProfile::IcuUnicode15_1;
    let (mut source, document) = ActiveConfigFile::open(&dir, profile).unwrap();
    let mut draft = document.into_desktop_draft().unwrap();
    if name == "second" {
        let stored = draft.document().settings().immich;
        assert!(stored.server_api_url().ends_with("/previous/api"));
        assert!(stored.expose_api_key() == "synthetic-previous");
        draft.set_immich_connection(
            &format!("  https://127.0.0.1:{port}/{name}/api\u{3000}"),
            &format!("\u{0085}{key}  "),
        );
    }
    let runtime = draft.runtime_settings(&folder).unwrap();
    let view = runtime.settings();
    assert_eq!(view.watch.sources.len(), 1);
    assert_eq!(Path::new(&view.watch.sources[0].path), folder.join("Média"));
    assert!(view.immich.server_api_url() == format!("https://127.0.0.1:{port}/{name}/api"));
    assert!(view.immich.expose_api_key() == key);
    assert_eq!(view.immich.allow_insecure_http(), name == "second");
    let save = runtime.prepare_save().unwrap();
    source.verify_source(&save).unwrap();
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
    runtime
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
    let first = load(&root, "first", one, "synthetic-first");
    let second = load(&root, "second", two, "synthetic-second");
    let invalid = load(&root, "invalid", unused, "synthetic-invalid");
    let prior = check_apply_connection_http(&first, Path::is_dir, "3.0.4")
        .await
        .unwrap();
    let latest = check_apply_connection_http(&second, Path::is_dir, "3.0.4")
        .await
        .unwrap();
    let refused = check_apply_connection_http(&invalid, Path::is_dir, "3.0.4").await;
    let Err(ApplyCheckError::LocalSettings(errors)) = refused else {
        panic!("expected a local rejection")
    };
    assert_eq!(errors.len(), 1);
    assert_eq!(
        errors[0].to_string(),
        "retry.maxAttempts must be greater than zero."
    );
    assert!(std::ptr::eq(prior.draft(), &first));
    assert!(std::ptr::eq(latest.draft(), &second));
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
#[ignore = "requires a private TLS peer with an untrusted issuer"]
async fn ordinary_apply_rejects_an_untrusted_tls_peer() {
    let root = private_root();
    let port: u16 = std::env::var("IFW_APPLY_PORTS").unwrap().parse().unwrap();
    assert_ne!(port, 0);
    let draft = load(&root, "untrusted", port, "synthetic-untrusted");
    let check = check_apply_connection_http(&draft, Path::is_dir, "3.0.4")
        .await
        .unwrap();
    let connection = check.connection();
    assert!(std::ptr::eq(check.draft(), &draft));
    assert_eq!(connection.next(), ConnectionStep::UrlFailed);
    assert_eq!(
        connection.url().state,
        ifw_immich::access::CheckState::Failed
    );
    assert_eq!(
        connection.url().message,
        "URL check failed. URL check failed for 'server-info': The request to the configured Immich server failed."
    );
    assert_eq!(
        connection.api_key().state,
        ifw_immich::access::CheckState::NotChecked
    );
}
