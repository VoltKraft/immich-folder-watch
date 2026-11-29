use ifw_immich::access::{
    CheckState, PermissionRequirements,
    connection::{
        AccessFailure, AccessRequest, AccessResponse, AccessTarget, AccessTransport, ConnectionStep,
    },
};
use ifw_persistence::config_yaml::{LegacyTextProfile, RuntimeConfig, decode_with_profile};
use immich_folder_watch::{ApplyCheckError, check_apply_connection};
use std::{
    collections::VecDeque,
    future::Future,
    path::Path,
    pin::pin,
    task::{Context, Poll, Waker},
};

fn profile() -> &'static Path {
    if cfg!(windows) {
        Path::new(r"C:\ifw-synthetic\connection")
    } else {
        Path::new("/ifw-synthetic/connection")
    }
}

fn draft(yaml: &str) -> RuntimeConfig {
    decode_with_profile(yaml.as_bytes(), LegacyTextProfile::IcuUnicode15_1)
        .unwrap()
        .into_desktop_draft()
        .unwrap()
        .runtime_settings(profile())
        .unwrap()
}

fn exists(path: &Path) -> bool {
    path == profile().join("Média") || path == profile().join("second")
}

fn ready<F: Future>(future: F) -> F::Output {
    let mut future = pin!(future);
    match future
        .as_mut()
        .poll(&mut Context::from_waker(Waker::noop()))
    {
        Poll::Ready(output) => output,
        Poll::Pending => panic!("the scripted transport returns immediately"),
    }
}

#[derive(Default)]
struct Transport {
    calls: Vec<(AccessRequest, String, String, bool)>,
    replies: VecDeque<Result<u16, AccessFailure>>,
}

impl AccessTransport for Transport {
    async fn send(
        &mut self,
        target: AccessTarget<'_>,
        route: AccessRequest,
    ) -> Result<AccessResponse, AccessFailure> {
        self.calls.push((
            route,
            target.server_api_url().to_owned(),
            target.expose_api_key().to_owned(),
            target.allow_insecure_http(),
        ));
        self.replies
            .pop_front()
            .expect("unexpected access request")
            .map(|status| AccessResponse {
                status,
                body: String::new(),
            })
    }
}

#[test]
fn invalid_local_settings_reject_before_the_first_get() {
    let invalid = draft(
        r#"
immich: {serverApiUrl: 'http://example.invalid/api', apiKey: '  '}
watch:
  extensions: [jpg]
  sources: [{path: missing}]
retry: {maxAttempts: 0}
logging: {level: ' '}
"#,
    );
    let mut transport = Transport::default();
    let Err(ApplyCheckError::LocalSettings(errors)) =
        ready(check_apply_connection(&invalid, exists, &mut transport))
    else {
        panic!("expected local diagnostics");
    };
    let observed: Vec<_> = errors.iter().map(ToString::to_string).collect();
    assert_eq!(observed, [
        "immich.serverApiUrl must use HTTPS. To explicitly accept unencrypted API keys and media, set immich.allowInsecureHttp: true in config.yaml.".to_owned(),
        "immich.apiKey is required.".to_owned(),
        format!("watch.sources[0].path does not exist: {}", profile().join("missing").display()),
        "retry.maxAttempts must be greater than zero.".to_owned(),
        "logging.level is required.".to_owned(),
    ]);
    assert!(transport.calls.is_empty());
}

#[test]
fn a_fresh_check_uses_its_normalized_draft_and_keeps_the_earlier_result_bound() {
    let a = draft(
        r#"
immich: {serverApiUrl: ' https://first.invalid/base/api ', apiKey: ' synthetic-first '}
watch:
  extensions: [JPG]
  sources: [{path: 'Média', albumName: '　 ', syncMode: unknown}, {path: second, syncMode: '  '}]
"#,
    );
    let b = draft(
        r#"
immich: {serverApiUrl: ' http://second.invalid/api ', apiKey: ' synthetic-second ', allowInsecureHttp: true}
watch:
  extensions: [png]
  sources: [{path: 'Média', albumName: '  album  ', syncMode: UPLOADALL}, {path: second, syncMode: ' SYNC '}]
"#,
    );
    let mut transport = Transport {
        replies: [Ok(200), Ok(403), Ok(200), Ok(204)].into(),
        ..Default::default()
    };
    let prior = ready(check_apply_connection(&a, exists, &mut transport)).unwrap();
    let next = ready(check_apply_connection(&b, exists, &mut transport)).unwrap();

    assert!(std::ptr::eq(prior.draft(), &a));
    assert!(std::ptr::eq(next.draft(), &b));
    for (index, (binding, url, key, http, album, sync)) in [
        (
            &prior,
            "https://first.invalid/base/api",
            "synthetic-first",
            false,
            false,
            false,
        ),
        (
            &next,
            "http://second.invalid/api",
            "synthetic-second",
            true,
            true,
            true,
        ),
    ]
    .into_iter()
    .enumerate()
    {
        assert_eq!(
            binding.requirements(),
            PermissionRequirements::new(album, sync)
        );
        let target = binding.connection().target();
        assert_eq!(target.server_api_url(), url);
        assert_eq!(target.expose_api_key(), key);
        assert_eq!(target.allow_insecure_http(), http);
        assert_eq!(
            binding.connection().next(),
            ConnectionStep::PermissionChecksRequired
        );
        assert_eq!(binding.connection().api_key().state, CheckState::Passed);
        assert!(binding.failure_result().is_none());
        for (call, route) in transport.calls[index * 2..index * 2 + 2]
            .iter()
            .zip([AccessRequest::ServerPing, AccessRequest::Albums])
        {
            assert_eq!(
                (call.0, call.1.as_str(), call.2.as_str(), call.3),
                (route, url, key, http)
            );
        }
    }
    assert_eq!(transport.calls.len(), 4);
}

#[test]
fn album_and_sync_requirements_are_independent_on_a_terminal_key_failure() {
    for (album, mode, album_required, sync_required) in [
        ("  Album  ", "uploadAll", true, false),
        ("  ", "sYnC", false, true),
    ] {
        let document = draft(&format!(
            "immich: {{serverApiUrl: 'https://example.invalid/api', apiKey: synthetic}}\n\
            watch: {{extensions: [jpg], sources: [{{path: second}}, {{path: Média, albumName: '{album}', syncMode: '{mode}'}}]}}\n"
        ));
        let mut transport = Transport {
            replies: [Ok(401), Ok(401)].into(),
            ..Default::default()
        };
        let checked = ready(check_apply_connection(&document, exists, &mut transport)).unwrap();
        assert_eq!(
            checked.requirements(),
            PermissionRequirements::new(album_required, sync_required)
        );
        assert_eq!(checked.connection().next(), ConnectionStep::KeyRejected);
        let failure = checked
            .failure_result()
            .expect("a rejected key is terminal");
        assert_eq!(
            failure.blocking_errors().collect::<Vec<_>>(),
            ["Immich rejected the API key."]
        );
        assert_eq!(failure.permissions_summary.state, CheckState::NotChecked);
        let rows: Vec<_> = failure
            .permission_results
            .iter()
            .map(|row| (row.blocks_config_verification, row.outcome.state))
            .collect();
        let required = [
            true,
            album_required,
            album_required,
            album_required,
            sync_required,
            sync_required,
            sync_required,
            sync_required,
            sync_required,
            sync_required,
        ];
        assert_eq!(
            rows,
            required.map(|required| (required, CheckState::NotChecked))
        );
    }
}

#[test]
fn inconclusive_key_and_caller_cancellation_never_finish_checking_permissions() {
    let d = draft(
        "immich: {serverApiUrl: 'https://example.invalid/api', apiKey: synthetic}\n\
                   watch: {extensions: [jpg], sources: [{path: second}]}",
    );
    let mut transport = Transport {
        replies: [Ok(200), Ok(404), Ok(200), Err(AccessFailure::Cancelled)].into(),
        ..Default::default()
    };
    let pending = ready(check_apply_connection(&d, exists, &mut transport)).unwrap();
    assert_eq!(
        pending.connection().next(),
        ConnectionStep::PermissionChecksRequired
    );
    assert_eq!(pending.connection().api_key().state, CheckState::Passed);
    assert!(pending.failure_result().is_none());
    assert!(matches!(
        ready(check_apply_connection(&d, exists, &mut transport)),
        Err(ApplyCheckError::Cancelled(_))
    ));
    assert_eq!(transport.calls.len(), 4);
}
