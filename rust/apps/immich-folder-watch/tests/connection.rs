use ifw_immich::access::{
    CheckState, PermissionRequirements,
    connection::{
        AccessFailure, AccessRequest, AccessResponse, AccessTarget, AccessTransport, ConnectionStep,
    },
};
use ifw_persistence::config_yaml::{LegacyTextProfile, RuntimeConfig, decode_with_profile};
use immich_folder_watch::{ApplyCheckError, check_apply_access, check_apply_connection};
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

#[test]
fn full_apply_checks_optional_rights_and_tries_only_the_fixed_album_shapes() {
    use AccessRequest::*;
    let d = draft(
        "immich: {serverApiUrl: 'https://example.invalid/api', apiKey: synthetic}\nwatch: {extensions: [jpg], sources: [{path: second}]}",
    );
    let checks = [
        (ServerPing, 200),
        (Albums, 200),
        (EmptyAssetUpload, 400),
        (Albums, 403),
        (CreateAlbum, 400),
        (PutAlbumAssets, 404),
        (PostAlbumAssets, 405),
        (PutAlbumsAssets, 404),
        (PostAlbumsAssets, 401),
        (DownloadInvalidAsset, 404),
        (SearchAssets, 422),
        (TrashInvalidAsset, 404),
        (RemoveAlbumAssets, 404),
        (DeleteInvalidAlbum, 404),
        (UpdateInvalidAlbum, 404),
    ];
    let mut transport = Transport {
        replies: checks.iter().map(|(_, status)| Ok(*status)).collect(),
        ..Default::default()
    };
    let checked = ready(check_apply_access(&d, exists, &mut transport)).unwrap();
    let result = checked.result();
    assert_eq!(result.permissions_summary.state, CheckState::Passed);
    assert_eq!(
        result.permissions_summary.message,
        "Album-related permissions are optional until a source uses an album name."
    );
    assert_eq!(result.blocking_errors().count(), 0);
    assert_eq!(result.permission_results.len(), 10);
    assert_eq!(
        result.permission_results[3].outcome.message,
        "Immich rejected the API key."
    );
    assert_eq!(
        result.permission_results[9].outcome.state,
        CheckState::Passed
    );
    assert_eq!(transport.calls.len(), checks.len());
    for (call, (expected, _)) in transport.calls.iter().zip(checks) {
        assert_eq!(call.0, expected);
        assert_eq!(call.1, "https://example.invalid/api");
        assert_eq!(call.2, "synthetic");
        assert!(!call.3);
    }
}

#[test]
fn local_cleanup_requires_only_upload_and_verification_across_the_whole_draft() {
    for mode in ["uploadAll", "uploadNew"] {
        let document = draft(&format!(
            "immich: {{serverApiUrl: 'https://example.invalid/api', apiKey: synthetic}}\n\
             watch: {{extensions: [jpg], sources: [{{path: second}}, {{path: Média, syncMode: {mode}, deleteAfterUpload: true}}]}}"
        ));
        for (index, permission, status, expected) in [
            (6, "asset.download", 403, CheckState::Failed),
            (7, "asset.read", 403, CheckState::Failed),
            (7, "asset.read", 405, CheckState::Warning),
            (8, "asset.delete", 403, CheckState::Warning),
        ] {
            let mut replies = [200, 200, 400, 200, 400, 400, 404, 422, 404, 404, 404, 404];
            replies[index] = status;
            let mut transport = Transport {
                replies: replies.into_iter().map(Ok).collect(),
                ..Default::default()
            };
            let checked = ready(check_apply_access(&document, exists, &mut transport)).unwrap();
            let result = checked.result();
            let required: Vec<_> = result
                .permission_results
                .iter()
                .filter(|row| row.blocks_config_verification)
                .map(|row| row.permission_name.as_str())
                .collect();
            assert_eq!(required, ["asset.upload", "asset.download", "asset.read"]);
            assert_eq!(result.permissions_summary.state, expected);
            assert_eq!(
                result.blocking_errors().count(),
                usize::from(expected == CheckState::Failed)
            );
            assert_eq!(
                result
                    .permission_results
                    .iter()
                    .find(|row| row.outcome.state != CheckState::Passed)
                    .unwrap()
                    .permission_name,
                permission
            );
        }
    }
}

#[test]
fn full_apply_stops_on_cancellation_at_every_request_including_fallbacks() {
    let d = draft(
        "immich: {serverApiUrl: 'https://example.invalid/api', apiKey: synthetic}\nwatch: {extensions: [jpg], sources: [{path: second}]}",
    );
    // Include the key fallback and all four add-to-album routes.
    let statuses = [
        200, 405, 403, 400, 200, 400, 404, 405, 404, 200, 404, 422, 404, 404, 404, 404,
    ];
    for cancelled in 0..statuses.len() {
        let mut transport = Transport {
            replies: statuses[..cancelled]
                .iter()
                .copied()
                .map(Ok)
                .chain([Err(AccessFailure::Cancelled)])
                .collect(),
            ..Default::default()
        };
        assert!(matches!(
            ready(check_apply_access(&d, exists, &mut transport)),
            Err(ApplyCheckError::Cancelled(_))
        ));
        assert_eq!(transport.calls.len(), cancelled + 1);
        assert!(transport.replies.is_empty());
    }
}

#[test]
fn completed_reports_remain_bound_to_the_immutable_drafts_that_sent_the_requests() {
    let earlier = draft(
        "immich: {serverApiUrl: 'https://example.invalid/api', apiKey: first-key}\nwatch: {extensions: [jpg], sources: [{path: second}]}",
    );
    let edited = draft(
        "immich: {serverApiUrl: 'https://other.invalid/api', apiKey: next-key}\nwatch: {extensions: [jpg], sources: [{path: second, albumName: named}]}",
    );
    let mut transport = Transport {
        replies: [Ok(200), Ok(401)].into(),
        ..Default::default()
    };
    let rejected = ready(check_apply_access(&earlier, exists, &mut transport)).unwrap();
    transport.replies = std::iter::repeat_with(|| Ok(200)).take(12).collect();
    let allowed = ready(check_apply_access(&edited, exists, &mut transport)).unwrap();
    assert!(std::ptr::eq(rejected.draft(), &earlier));
    assert!(std::ptr::eq(allowed.draft(), &edited));
    assert_eq!(rejected.result().api_key.state, CheckState::Failed);
    assert_eq!(
        allowed.result().permissions_summary.state,
        CheckState::Passed
    );
    assert!(!rejected.result().permission_results[1].blocks_config_verification);
    assert!(allowed.result().permission_results[1].blocks_config_verification);
    assert!(transport.calls[..2].iter().all(|req| req.2 == "first-key"));
    assert!(transport.calls[2..].iter().all(|req| req.2 == "next-key"));
}
