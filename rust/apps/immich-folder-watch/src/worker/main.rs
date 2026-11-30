//! Local process entry point shared by the native desktop and terminal.
#![forbid(unsafe_code)]
mod activity;
mod editor;
mod profile;

use ifw_http::AccessHttp;
use ifw_immich::access::{CheckState, connection::AccessTarget};
use ifw_persistence::{config_file::PrivateProfileWriter, initialization::SourceJournal};
use immich_folder_watch::{
    check_apply_access_http,
    storage_session::{StartupProfile, StorageSession, UtcTicks},
    upload_worker::{ActiveTransfer, UploadWorker},
};
use profile::Profile;
use serde_json::{Value, json};
use std::{
    env,
    error::Error,
    io::{self, BufRead, Write},
    path::{Path, PathBuf},
    time::{Duration, SystemTime},
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const USAGE: &str = "immich-folder-watch-worker [--profile DIRECTORY] describe|save|apply|check|check-draft|scan|watch|updates\nUse describe to open a private prototype profile. Save accepts its edited JSON on stdin.\nUse scan --progress or watch --progress for live file events. Use watch --expect-revision HASH to require the selected settings. Watch stops on a line containing stop or when stdin closes.";

fn emit(value: Value) -> Result<()> {
    let mut stdout = io::stdout().lock();
    writeln!(stdout, "{value}")?;
    stdout.flush()?;
    Ok(())
}

fn now() -> Result<UtcTicks> {
    let elapsed = SystemTime::now().duration_since(SystemTime::UNIX_EPOCH)?;
    Ok(UtcTicks::from_unix_time(
        elapsed.as_secs().try_into()?,
        elapsed.subsec_nanos() / 100 * 100,
    )?)
}

fn exists(path: &Path) -> bool {
    safe_fs::Directory::open_root(path).is_ok()
}

async fn check_access(
    draft: &ifw_persistence::config_yaml::RuntimeConfig,
) -> Result<(bool, Value)> {
    let verified = check_apply_access_http(draft, exists, env!("CARGO_PKG_VERSION"))
        .await
        .map_err(|error| match error {
            immich_folder_watch::ApplyCheckError::TransportSetup(cause) => cause.to_string(),
            immich_folder_watch::ApplyCheckError::LocalSettings(errors) => errors
                .first()
                .map(ToString::to_string)
                .unwrap_or_else(|| "Invalid settings".into()),
            immich_folder_watch::ApplyCheckError::UnresolvedServer(_) => {
                "Invalid Immich server address".into()
            }
            immich_folder_watch::ApplyCheckError::Cancelled(_) => {
                "Immich access check cancelled".into()
            }
        })?;
    let result = verified.result();
    let ok = result.url.state == CheckState::Passed
        && result.api_key.state == CheckState::Passed
        && result.blocking_errors().next().is_none();
    let permissions: Vec<_> = result.permission_results.iter().map(|p|
            json!({"name": p.permission_name, "state": format!("{:?}", p.outcome.state), "required": p.blocks_config_verification})).collect();
    Ok((
        ok,
        json!({"ok":ok, "url":format!("{:?}",result.url.state),
        "apiKeyState":format!("{:?}",result.api_key.state), "permissions":permissions}),
    ))
}

fn record(
    profile: &Profile,
    settings: ifw_persistence::config_yaml::ConfigView<'_>,
    event: activity::Event,
) {
    if activity::record(
        &profile.live,
        settings.logging.target(),
        settings.logging.level(),
        &settings.logging.log_directory,
        event,
    )
    .is_err()
    {
        eprintln!("The private activity log could not be updated.");
    }
}

async fn command(
    profile: &Profile,
    verb: &str,
    progress: bool,
    expected: Option<&str>,
) -> Result<()> {
    if verb == "check-draft" {
        return emit(editor::check_draft(profile).await?);
    }
    if matches!(verb, "save" | "apply") {
        return emit(editor::save(profile, verb == "apply").await?);
    }
    let (_, doc) = profile.configuration()?;
    if verb == "describe" {
        return emit(editor::describe(profile, &doc)?);
    }
    let digest = doc.original_sha256();
    if expected.is_some_and(|revision| revision != editor::hex(digest)) {
        return Err(
            "Saved settings changed before monitoring could start. Reload the profile.".into(),
        );
    }
    let draft = doc.into_editable()?.runtime_settings(&profile.live)?;
    profile.check_sources(&draft)?;
    let rejected = draft
        .local_errors(exists)
        .map_err(|_| "server URL could not be validated")?;
    if let Some(first) = rejected.first() {
        return Err(first.to_string().into());
    }
    if verb == "check" {
        let (ok, report) = check_access(&draft).await?;
        record(
            profile,
            draft.settings(),
            activity::Event::ConnectionChecked { passed: ok },
        );
        emit(report)?;
        if !ok {
            return Err(
                "Immich connection, key or required permissions failed verification".into(),
            );
        }
        return Ok(());
    }
    let settings = draft.settings();
    let target = AccessTarget::new(
        settings.immich.server_api_url(),
        settings.immich.expose_api_key(),
        settings.immich.allow_insecure_http(),
    );
    let http = AccessHttp::for_system(target, env!("CARGO_PKG_VERSION"))
        .map_err(|e| format!("HTTP setup failed: {e}"))?;
    let lease = PrivateProfileWriter::acquire(&profile.live)?;
    profile.check_writer(&lease)?;
    let utc = now()?;
    let mut last = None;
    let session = StorageSession::start_with_writer(
        StartupProfile {
            directory: &profile.live,
            backup_root: &profile.backups,
            journal: SourceJournal::Rollback,
            sequence: utc.ticks(),
            profile_id: profile.id,
            approved_config_sha256: digest,
            text_profile: profile::TEXT,
        },
        lease,
        |v| last = v,
        || utc,
    )?;
    let mut worker = UploadWorker::new(&draft, session.account_scope(), &session)?;
    let (stop, mut stopped) = tokio::sync::oneshot::channel::<()>();
    if verb == "watch" {
        record(profile, settings, activity::Event::WatchStarted);
        std::thread::spawn(move || {
            for line in io::stdin().lock().lines() {
                if !matches!(line, Ok(ref command) if command.trim() != "stop") {
                    break;
                }
            }
            let _ = stop.send(());
        });
    }
    let use_realtime = verb == "watch"
        && settings
            .watch
            .sources
            .iter()
            .any(|s| s.sync_mode() == "sync");
    let (refresh, mut hints) = tokio::sync::mpsc::channel(1);
    let (end_realtime, realtime_ended) = tokio::sync::oneshot::channel::<()>();
    let subscription = async {
        if use_realtime {
            let available = std::cell::Cell::new(None);
            // Every hint starts the same full, checked reconciliation as a periodic scan.
            ifw_http::realtime::supervise_immich(
                http.realtime_transport(),
                &refresh,
                async {
                    let _ = realtime_ended.await;
                },
                &|event| {
                    use ifw_http::realtime::Observation::*;
                    let connected = match event {
                        Connected => true,
                        NamespaceRejected | ServerDisconnected | PeerClosed | Lost(_) => false,
                        _ => return,
                    };
                    if available.replace(Some(connected)) != Some(connected) {
                        record(profile, settings, activity::Event::Realtime { connected });
                    }
                },
            )
            .await;
        }
    };
    let scans = async {
        let _end_realtime = end_realtime;
        let mut uploaded = 0;
        let mut downloaded = 0;
        let mut one_shot_failure = false;
        let ready_timeout = Duration::from_secs(settings.watch.file_ready_timeout_seconds as u64);
        let mut deadline = tokio::time::Instant::now() + ready_timeout;
        loop {
            let report = if progress {
                worker.scan_with_progress(&http, &report_transfer).await?
            } else {
                worker.scan(&http).await?
            };
            if let Some(file_deadline) = report.readiness_deadline {
                deadline = deadline.max(tokio::time::Instant::from_std(file_deadline));
            }
            if report.uploaded + report.downloaded + report.failed > 0
                || verb == "scan" && report.pending == 0
            {
                record(
                    profile,
                    settings,
                    activity::Event::Scan {
                        uploaded: report.uploaded,
                        downloaded: report.downloaded,
                        unchanged: report.unchanged,
                        pending: report.pending,
                        failed: report.failed,
                    },
                );
            }
            uploaded += report.uploaded;
            downloaded += report.downloaded;
            if report.uploaded + report.downloaded > 0 {
                deadline = deadline.max(tokio::time::Instant::now() + ready_timeout);
                last = session
                    .handle()
                    .try_get_last_successful_sync(session.account_scope().to_owned())?
                    .wait()?;
            }
            let done =
                verb == "scan" && (report.pending == 0 || tokio::time::Instant::now() >= deadline);
            if verb == "watch" || done {
                emit(
                    json!({"uploaded": if done {uploaded} else {report.uploaded}, "downloaded":if done {downloaded} else {report.downloaded}, "unchanged":report.unchanged,
                "pending":report.pending, "failed":report.failed, "errors":report.errors,
                "lastSuccessfulSync":last.map(|v| v.format_sql())}),
                )?;
            }
            if done {
                one_shot_failure = report.failed != 0 || report.pending != 0;
                break;
            }
            let delay = if report.pending != 0 {
                Duration::from_millis(750)
            } else {
                Duration::from_secs(settings.watch.batch_interval_seconds as u64)
            };
            if verb == "watch" {
                tokio::select! {
                    biased;
                    _ = &mut stopped => break,
                    Some(()) = hints.recv(), if use_realtime => {},
                    _ = tokio::time::sleep(delay) => {},
                }
            } else {
                tokio::time::sleep(delay).await;
            }
        }
        Ok::<_, Box<dyn Error>>(one_shot_failure)
    };
    let (result, ()) = tokio::join!(scans, subscription);
    if verb == "watch" {
        record(profile, settings, activity::Event::WatchStopped);
    }
    if result.is_err() {
        record(profile, settings, activity::Event::OperationFailed);
    }
    let one_shot_failure = result?;
    if session.shutdown()? != 0 {
        return Err("storage worker reported unsuccessful writes".into());
    }
    if one_shot_failure {
        return Err("scan ended with pending or failed files".into());
    }
    Ok(())
}

#[tokio::main(flavor = "current_thread")]
async fn main() {
    if let Err(e) = run().await {
        eprintln!("{}", json!({"error":e.to_string()}));
        std::process::exit(1);
    }
}

fn report_transfer(active: Option<ActiveTransfer<'_>>) {
    let transfer = active.map(|item| {
        json!({
            "direction": match item.direction {
                ifw_legacy::TransferDirection::Upload => "upload",
                ifw_legacy::TransferDirection::Download => "download",
            },
            "path": item.path.to_string_lossy(),
            "position": item.position,
            "candidates": item.candidates,
        })
    });
    // A disconnected observer cannot change whether the in-flight request commits.
    let _ = emit(json!({"transfer": transfer}));
}

async fn run() -> Result<()> {
    let mut args = env::args_os().skip(1).peekable();
    if args.peek().is_none() || args.peek().is_some_and(|s| s == "--help" || s == "-h") {
        println!("{USAGE}");
        return Ok(());
    }
    let profile = if args.peek().is_some_and(|s| s == "--profile") {
        args.next();
        PathBuf::from(args.next().ok_or("--profile requires a directory")?)
    } else {
        profile::default_path()?
    };
    let verb = args
        .next()
        .and_then(|v| v.into_string().ok())
        .ok_or(USAGE)?;
    let progress = matches!(verb.as_str(), "scan" | "watch")
        && args.next_if(|value| value == "--progress").is_some();
    let expected = if verb == "watch" && args.next_if(|v| v == "--expect-revision").is_some() {
        Some(
            args.next()
                .and_then(|v| v.into_string().ok())
                .ok_or(USAGE)?,
        )
    } else {
        None
    };
    if args.next().is_some()
        || !matches!(
            verb.as_str(),
            "describe" | "save" | "apply" | "check" | "check-draft" | "scan" | "watch" | "updates"
        )
    {
        return Err(USAGE.into());
    }
    if verb == "updates" {
        let current = env!("CARGO_PKG_VERSION");
        let release = ifw_http::releases::latest(current)
            .await
            .map_err(|e| format!("Could not check the project's latest stable release: {e}"))?;
        return emit(
            json!({"currentVersion": current, "latestVersion": release.version,
                           "releaseUrl": release.url, "available": release.newer}),
        );
    }
    command(
        &Profile::open(&profile)?,
        &verb,
        progress,
        expected.as_deref(),
    )
    .await
}
