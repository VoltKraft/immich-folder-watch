//! Run the normal apply check and the original transport together.
use crate::transport::AccessHttp;
use ifw_immich::access::{
    PermissionRequirements,
    connection::{AccessTarget, ConnectionStep},
};
use ifw_persistence::{
    config_file::ActiveConfigFile,
    config_yaml::{LegacyTextProfile, RuntimeConfig},
};
use immich_folder_watch::{ApplyCheckError, check_apply_connection};
use reqwest::Certificate;
use safe_fs::Directory;
use std::{
    fs,
    path::{Path, PathBuf},
};

const MARKER: &[u8] = b"ifw-apply-connection-qa-v1";

fn private_root() -> PathBuf {
    let base = Path::new(env!("IFW_QA_ARTIFACT_ROOT"))
        .canonicalize()
        .unwrap();
    let root = PathBuf::from(std::env::var_os("IFW_APPLY_FIXTURE").unwrap());
    assert!(root.is_absolute() && root.starts_with(&base) && root != base);
    assert_eq!(fs::canonicalize(&root).unwrap(), root);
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
    let (_, document) = ActiveConfigFile::open(&dir, LegacyTextProfile::IcuUnicode15_1).unwrap();
    let runtime = document
        .into_editable()
        .unwrap()
        .runtime_settings(&folder)
        .unwrap();
    let view = runtime.settings();
    assert_eq!(view.watch.sources.len(), 1);
    assert_eq!(Path::new(&view.watch.sources[0].path), folder.join("Média"));
    assert!(view.immich.server_api_url() == format!("https://127.0.0.1:{port}/{name}/api"));
    assert!(view.immich.expose_api_key() == key);
    assert_eq!(view.immich.allow_insecure_http(), name == "second");
    runtime
}

fn http<'a>(draft: &'a RuntimeConfig, certificate: &[u8]) -> AccessHttp<'a> {
    let immich = draft.settings().immich;
    let target = AccessTarget::new(
        immich.server_api_url(),
        immich.expose_api_key(),
        immich.allow_insecure_http(),
    );
    let root = Certificate::from_pem(certificate).unwrap();
    AccessHttp::new(target, "3.0.4", Some(vec![root]), None).unwrap()
}

#[tokio::test(flavor = "current_thread")]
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
    let certificate = root.join("ca.crt");
    let stat = fs::symlink_metadata(&certificate).unwrap();
    assert!(stat.is_file() && (1..=16384).contains(&stat.len()));
    let certificate = fs::read(certificate).unwrap();
    assert!(
        rustls::crypto::ring::default_provider()
            .install_default()
            .is_ok()
    );

    let first = load(&root, "first", one, "synthetic-first");
    let second = load(&root, "second", two, "synthetic-second");
    let invalid = load(&root, "invalid", unused, "synthetic-invalid");
    let prior = check_apply_connection(&first, Path::is_dir, &mut http(&first, &certificate))
        .await
        .unwrap();
    let latest = check_apply_connection(&second, Path::is_dir, &mut http(&second, &certificate))
        .await
        .unwrap();
    let refused =
        check_apply_connection(&invalid, Path::is_dir, &mut http(&invalid, &certificate)).await;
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
        (&latest, true, true, "server-info/ping"),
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
