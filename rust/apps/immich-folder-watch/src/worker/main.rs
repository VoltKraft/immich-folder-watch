//! Local process entry point shared by the native desktop and terminal.
#![deny(unsafe_code)]
mod activity;
mod editor;
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
#[allow(unsafe_code)]
#[path = "../flatpak_profile.rs"]
mod flatpak_profile;
mod legacy_import;
mod legacy_inspection;
mod profile;
mod recovery;
mod selection;
#[cfg(all(windows, target_arch = "x86_64"))]
#[path = "../service_default.rs"]
mod service_default;

use ifw_http::AccessHttp;
use ifw_immich::access::{CheckState, connection::AccessTarget};
use immich_folder_watch::{
    inspect_connection_http,
    storage_session::{StartupProfile, StorageSession, UtcTicks},
    upload_worker::{
        ALBUM_POLL_INTERVAL, ActiveTransfer, TransferCounts, TransferObserver, UploadWorker,
        WatchSources,
    },
};
use profile::Profile;
use serde_json::{Value, json};
use std::{
    env,
    error::Error,
    ffi::OsString,
    io::{self, BufRead, Write},
    path::{Path, PathBuf},
    sync::atomic::{AtomicBool, Ordering},
    time::{Duration, SystemTime},
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const USAGE: &str = "immich-folder-watch-worker [--profile DIRECTORY] select-profile|describe|logs|save|apply|check|check-draft|inspect-connection|scan|watch|updates|export-for-dotnet|restore-copy SEQUENCE\nimmich-folder-watch-worker inspect-legacy DIRECTORY\nimmich-folder-watch-worker --profile NEW_DIRECTORY import-legacy SHIPPING_DIRECTORY\nimmich-folder-watch-worker --profile RESERVED_DIRECTORY preserve-interrupted-import SHIPPING_DIRECTORY --expect-offer TOKEN\nimmich-folder-watch-worker --profile DIRECTORY --expect-profile TOKEN retired-login-profile [--hold]\nUse inspect-legacy to read the selected .NET settings and list occupied database names. Use describe to open a private prototype profile. Use logs to inspect its saved log target and activity, or logs --open to open the selected external viewer. Use logs --follow to follow saved activity until input or EOF. Save accepts its edited JSON on stdin.\nUse scan --progress or watch --progress for live file events. Add --checkpoint to seal a recovery copy after the storage worker drains. Use restore-copy SEQUENCE to recover a selected generation to a separate directory. Add --connection-status to watch to receive server reachability. Add --connection-details with --connection-status for the local check time and final probe result. Use export-for-dotnet for a final scan and a verified .NET profile copy. Add --expect-revision HASH to check, scan, watch or export-for-dotnet to require the selected settings. Watch stops on a line containing stop or when stdin closes.";

#[derive(Default)]
struct Options {
    open_logs: bool,
    follow_logs: bool,
    progress: bool,
    connection_status: bool,
    connection_details: bool,
    expected_revision: Option<String>,
    checkpoint: bool,
}

#[cfg(any(test, all(windows, target_arch = "x86_64")))]
enum ServiceMigration {
    Import { unused_default: Option<PathBuf> },
    RepairOnly,
}

#[cfg(any(test, all(windows, target_arch = "x86_64")))]
impl ServiceMigration {
    fn parse(mut args: impl Iterator<Item = OsString>) -> Result<Self> {
        let mode = match args.next() {
            None => Self::Import {
                unused_default: None,
            },
            Some(arg) if arg == "--repair-only" => Self::RepairOnly,
            Some(arg) if arg == "--unused-default" => Self::Import {
                unused_default: Some(args.next().filter(|s| !s.is_empty()).ok_or(USAGE)?.into()),
            },
            _ => return Err(USAGE.into()),
        };
        if args.next().is_some() {
            return Err(USAGE.into());
        }
        Ok(mode)
    }

    fn unused_default_for_import(&self) -> Result<Option<&Path>> {
        match self {
            Self::Import { unused_default } => Ok(unused_default.as_deref()),
            Self::RepairOnly => Err("The independent Rust profile is in use. Quit the editor before migrating the service settings.".into()),
        }
    }
}

impl Options {
    fn parse(verb: &str, mut args: impl Iterator<Item = OsString>) -> Result<Self> {
        let mut options = Self::default();
        let scan_or_watch = matches!(verb, "scan" | "watch");
        while let Some(arg) = args.next() {
            match arg.to_str() {
                Some("--open" | "--follow")
                    if verb == "logs" && !options.open_logs && !options.follow_logs =>
                {
                    options.open_logs = arg == "--open";
                    options.follow_logs = !options.open_logs;
                }
                Some("--progress") if scan_or_watch && !options.progress => options.progress = true,
                Some("--checkpoint") if scan_or_watch && !options.checkpoint => {
                    options.checkpoint = true
                }
                Some("--connection-status") if verb == "watch" && !options.connection_status => {
                    options.connection_status = true
                }
                Some("--connection-details") if verb == "watch" && !options.connection_details => {
                    options.connection_details = true
                }
                Some("--expect-revision")
                    if (scan_or_watch || matches!(verb, "check" | "export-for-dotnet"))
                        && options.expected_revision.is_none() =>
                {
                    options.expected_revision = Some(
                        args.next()
                            .and_then(|v| v.into_string().ok())
                            .ok_or(USAGE)?,
                    );
                }
                _ => return Err(USAGE.into()),
            }
        }
        if options.connection_details && !options.connection_status {
            return Err(USAGE.into());
        }
        Ok(options)
    }
}

fn restore_sequence(mut args: impl Iterator<Item = OsString>) -> Result<u64> {
    let value = args
        .next()
        .and_then(|v| v.into_string().ok())
        .ok_or(USAGE)?;
    let sequence = value.parse::<u64>().map_err(|_| USAGE)?;
    if sequence == 0 || sequence.to_string() != value || args.next().is_some() {
        return Err(USAGE.into());
    }
    Ok(sequence)
}

fn checkpoint_sequence(startup: u64, current: u64) -> Result<u64> {
    // A clock tick can repeat or move backwards while the writer owns the profile.
    Ok(current.max(
        startup
            .checked_add(1)
            .ok_or("checkpoint sequence exhausted")?,
    ))
}

/// The writer lease serializes cooperating callers. A repeated or earlier
/// clock tick can point to an existing startup *or* post-transfer backup.
/// The actual publisher still claims the selected name without replacement.
fn free_checkpoint(backups: &safe_fs::Directory, mut sequence: u64) -> Result<u64> {
    for _ in 0..=32768 {
        if !backups.entry_present(std::ffi::OsStr::new(&format!("ifw-backup-{sequence:016x}")))? {
            return Ok(sequence);
        }
        sequence = checkpoint_sequence(sequence, 0)?;
    }
    Err("Too many occupied backup generations to select a free checkpoint.".into())
}

fn emit(value: Value) -> Result<()> {
    let mut stdout = io::stdout().lock();
    writeln!(stdout, "{value}")?;
    stdout.flush()?;
    Ok(())
}

fn lost_watch_reader(error: &(dyn Error + 'static)) -> bool {
    error
        .downcast_ref::<io::Error>()
        .is_some_and(|e| e.kind() == io::ErrorKind::BrokenPipe)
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

async fn inspect_connection(
    draft: &ifw_persistence::config_yaml::RuntimeConfig,
) -> Result<(bool, Value)> {
    let result = inspect_connection_http(draft, env!("CARGO_PKG_VERSION"))
        .await
        .map_err(access_error)?;
    Ok(format_access(&result))
}

fn access_error(error: immich_folder_watch::ApplyCheckError<'_>) -> String {
    match error {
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
    }
}

fn format_access(result: &ifw_immich::access::AccessCheckResult) -> (bool, Value) {
    let ok = result.url.state == CheckState::Passed
        && result.api_key.state == CheckState::Passed
        && result.blocking_errors().next().is_none();
    // The shipping desktop surfaces optional failures even when Apply is allowed.
    let permission_state = match result.permissions_summary.state {
        CheckState::Passed if result.permission_results.is_empty() => CheckState::NotChecked,
        CheckState::Passed
            if result
                .permission_results
                .iter()
                .any(|row| row.outcome.state != CheckState::Passed) =>
        {
            CheckState::Warning
        }
        state => state,
    };
    let permission_message = match permission_state {
        CheckState::Passed => "All checked permissions are available.",
        CheckState::Warning
            if result.permission_results.iter().any(|row| {
                row.blocks_config_verification && row.outcome.state != CheckState::Passed
            }) =>
        {
            "These settings can be applied. Immich could not verify every required permission."
        }
        CheckState::Warning => {
            "These settings can be applied. Some optional permissions are missing or could not be verified."
        }
        CheckState::Failed => {
            "A required permission is missing or could not be verified. These settings cannot be applied."
        }
        _ => &result.permissions_summary.message,
    };
    let permissions: Vec<_> = result
        .permission_results
        .iter()
        .map(|row| {
            json!({
                "name": row.permission_name,
                "state": format!("{:?}", row.outcome.state),
                "required": row.blocks_config_verification,
                "message": row.outcome.message,
            })
        })
        .collect();
    (
        ok,
        json!({
            "ok": ok,
            "url": format!("{:?}", result.url.state),
            "urlMessage": result.url.message,
            "apiKeyState": format!("{:?}", result.api_key.state),
            "apiKeyMessage": result.api_key.message,
            "permissionsState": format!("{permission_state:?}"),
            "permissionsMessage": permission_message,
            "permissions": permissions,
        }),
    )
}

fn record(
    profile: &Profile,
    settings: ifw_persistence::config_yaml::ConfigView<'_>,
    event: activity::Event,
) {
    if profile
        .active_directory()
        .and_then(|directory| {
            Ok(activity::record_into(
                directory.directory(),
                &profile.live,
                settings.worker_log_target(),
                settings.logging.level(),
                &settings.logging.log_directory,
                event,
                Some(profile),
            )?)
        })
        .is_err()
    {
        // A disappearing editor can also take the diagnostic pipe with it.
        // Reporting a log failure must never interrupt the transfer drain.
        let _ = writeln!(
            io::stderr().lock(),
            "The private activity log could not be updated."
        );
    }
}

fn server_check(
    route: ifw_immich::access::connection::AccessRequest,
    result: std::result::Result<u16, ifw_http::Error>,
    local_time: Option<String>,
) -> Value {
    use ifw_http::Error;
    let mut detail = json!({"route": route.relative_path(), "checkedAtLocal": local_time});
    match result {
        Ok(status) | Err(Error::Status(status)) => detail["httpStatus"] = json!(status),
        Err(error) => {
            let class = match error {
                Error::Timeout => "timeout",
                Error::TlsProvider => "tls",
                Error::Protocol => "invalidResponse",
                Error::Limit => "limit",
                #[cfg(windows)]
                Error::AutomaticProxy | Error::SystemProxy => "proxy",
                _ => "transport",
            };
            detail["error"] = json!(class);
        }
    }
    detail
}

async fn monitor_connection(
    http: &AccessHttp<'_>,
    profile: &Profile,
    settings: ifw_persistence::config_yaml::ConfigView<'_>,
    details: bool,
) {
    use ifw_immich::access::connection::AccessRequest;
    let mut timer = tokio::time::interval(Duration::from_secs(30));
    timer.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
    loop {
        timer.tick().await;
        let mut timed_out_ping = None;
        let mut last_probe = None;
        let reachable = http
            .observe_reachability(|route, result| {
                last_probe = Some((route, result));
                if route != AccessRequest::ServerInfo && result == Err(ifw_http::Error::Timeout) {
                    timed_out_ping = Some(route);
                } else {
                    record(
                        profile,
                        settings,
                        activity::Event::Reachability { route, result },
                    );
                }
            })
            .await;
        if !reachable {
            record(
                profile,
                settings,
                activity::Event::ServerPingFailed { timed_out_ping },
            );
        }
        let mut event = json!({"serverReachable": reachable});
        if details && let Some((route, result)) = last_probe {
            let checked = now().ok().and_then(ifw_http::local_time_of_day);
            event["serverCheck"] = server_check(route, result, checked);
        }
        if emit(event).is_err() {
            break;
        }
    }
}

async fn command(profile: &Profile, verb: &str, options: Options) -> Result<()> {
    if matches!(verb, "check-draft" | "inspect-connection") {
        return editor::check_draft(profile, verb == "inspect-connection").await;
    }
    if matches!(verb, "save" | "apply") {
        return emit(editor::save(profile, verb == "apply").await?);
    }
    let (config, doc) = profile.configuration()?;
    let export = verb == "export-for-dotnet";
    let one_shot = verb == "scan" || export;
    let export_config = export.then_some(config);
    if verb == "describe" {
        return emit(editor::describe(profile, &doc)?);
    }
    let digest = doc.original_sha256();
    let removal_account = doc.sync_account_scope();
    if options
        .expected_revision
        .is_some_and(|revision| revision != editor::hex(digest))
    {
        return Err(match verb {
            "check" => "Saved settings changed before the connection check. Reload the profile.",
            "scan" => "Saved settings changed before the scan could start. Reload the profile.",
            "export-for-dotnet" => "Saved settings changed before the export. Reload the profile.",
            _ => "Saved settings changed before monitoring could start. Reload the profile.",
        }
        .into());
    }
    let draft = doc
        .into_editable()?
        .runtime_settings(&profile.config_base)?;
    if verb == "check" {
        profile.check_log_destination(&draft)?;
        let (ok, report) = inspect_connection(&draft).await?;
        let _claim = (profile.config_base != profile.live)
            .then(|| legacy_import::guard_activity(&profile.root_directory))
            .transpose()?;
        record(
            profile,
            draft.settings(),
            if ok && report["permissionsState"] == "Warning" {
                activity::Event::ConnectionWarning
            } else {
                activity::Event::ConnectionChecked { passed: ok }
            },
        );
        emit(report)?;
        if !ok {
            return Err(
                "Immich connection, key or required permissions failed verification".into(),
            );
        }
        return Ok(());
    }
    profile.check_sources(&draft)?;
    // Expiry runs before the first scan. Both must see the same directories
    // as local validation, even if a mount changes during the initial backup.
    let mut startup_roots = Vec::new();
    let rejected = draft
        .local_errors(|path| {
            let Ok(root) = safe_fs::Directory::open_root(path) else {
                return false;
            };
            startup_roots.push((path.to_owned(), root));
            true
        })
        .map_err(|_| "server URL could not be validated")?;
    if let Some(first) = rejected.first() {
        return Err(first.to_string().into());
    }
    let mut settings = draft.settings();
    let mut export_logging;
    if export && settings.worker_log_target() == "file" {
        // The shipping reader may still own the configured log directory.
        // Keep this scan's activity in Rust without editing the returned YAML.
        export_logging = settings.logging.clone();
        export_logging.log_directory = profile
            .live
            .join(activity::LOG_DIR)
            .to_str()
            .ok_or("The profile path is not valid Unicode.")?
            .to_owned();
        settings.logging = &export_logging;
    }
    let target = AccessTarget::new(
        settings.immich.server_api_url(),
        settings.immich.expose_api_key(),
        settings.immich.allow_insecure_http(),
    );
    let http = AccessHttp::for_system(target, env!("CARGO_PKG_VERSION"))
        .map_err(|e| format!("HTTP setup failed: {e}"))?;
    let _transfers = profile.guard_transfers()?;
    let mut lease = profile.acquire_writer()?;
    let utc = now()?;
    let checkpoint = legacy_import::initial_mapping_checkpoint(profile, utc.ticks())?;
    let profile_root = profile
        .live
        .parent()
        .ok_or("missing private profile root")?;
    let removal_history = immich_folder_watch::upload_worker::AlbumRemovalHistory::new(
        profile.root_directory.clone(),
        profile_root,
        &profile.backups,
        profile.id,
        checkpoint.imported,
    );
    let mut last = None;
    let session = StorageSession::start_for_watcher(
        StartupProfile {
            directory: &profile.live,
            backup_root: &profile.backups,
            journal: lease.detect_storage_journal()?,
            sequence: checkpoint.startup,
            profile_id: profile.id,
            approved_config_sha256: digest,
            text_profile: profile::TEXT,
        },
        lease,
        Some(UploadWorker::retain_interrupted_removals(
            &draft,
            removal_account?,
            removal_history.clone(),
            profile::TEXT,
            &startup_roots,
        )?),
        |v| last = v,
        || utc,
    )?;
    let mut worker = UploadWorker::new(&draft, session.account_scope(), &session)?;
    worker.remember_startup_roots(startup_roots)?;
    if one_shot {
        worker.disable_cleanup_sweeps();
    }
    worker.resume_uploads(profile.root_directory.clone(), profile_root, &profile.id)?;
    worker.use_album_checkpoints(removal_history);
    let (stop, mut stopped) = tokio::sync::oneshot::channel::<()>();
    let (stop_monitor, monitor_stopped) = tokio::sync::oneshot::channel::<()>();
    let stop_requested = worker.stop_signal();
    if verb == "watch" {
        worker.enable_upload_batching(Duration::from_secs(
            settings.watch.batch_interval_seconds as u64,
        ));
        record(profile, settings, activity::Event::WatchStarted);
        let stop_requested = stop_requested.clone();
        std::thread::spawn(move || {
            for line in io::stdin().lock().lines() {
                if !matches!(line, Ok(ref command) if command.trim() != "stop") {
                    break;
                }
            }
            stop_requested.store(true, Ordering::Release);
            let _ = stop_monitor.send(());
            let _ = stop.send(());
        });
    }
    let use_realtime = verb == "watch"
        && settings
            .watch
            .sources
            .iter()
            .any(|s| s.sync_mode() == "sync");
    let (remote_wake, mut remote_hints) = tokio::sync::mpsc::channel(1);
    let (end_realtime, realtime_ended) = tokio::sync::oneshot::channel::<()>();
    let (end_status, status_ended) = tokio::sync::oneshot::channel::<()>();
    let monitor = async {
        if options.connection_status {
            // Cancelling the ping must not wait for an in-flight upload to drain.
            tokio::select! {
                biased;
                _ = monitor_stopped => {},
                _ = status_ended => {},
                () = monitor_connection(&http, profile, settings, options.connection_details) => {},
            }
        }
    };
    let subscription = async {
        if use_realtime {
            let log = activity::RealtimeLog::default();
            ifw_http::realtime::supervise_immich(
                http.realtime_transport(),
                &remote_wake,
                async {
                    let _ = realtime_ended.await;
                },
                &|event| {
                    if let Some(entry) = log.observe(event) {
                        record(profile, settings, entry);
                    }
                },
            )
            .await;
        }
    };
    let mut report_error = None;
    let scans = async {
        let _end_realtime = end_realtime;
        let _end_status = end_status;
        let (local_wake, mut local_hints) = tokio::sync::mpsc::channel(1);
        let mut watches = (verb == "watch").then(|| WatchSources::new(&worker, local_wake));
        let mut full_scan = true;
        let mut next_local_scan = tokio::time::Instant::now();
        let mut uploaded = 0;
        let mut downloaded = 0;
        let mut one_shot_failure = false;
        let mut last_file_errors = std::collections::BTreeSet::new();
        let mut last_upload_errors = std::collections::BTreeSet::new();
        let ready_timeout = Duration::from_secs(settings.watch.file_ready_timeout_seconds as u64);
        let mut deadline = None;
        let transfer_visible = AtomicBool::new(false);
        let progress = |active: Option<ActiveTransfer<'_>>| {
            // The transfer-end callback runs before the mapping commit. Once
            // Stop is known, even this small write can block the final inventory.
            if options.progress && !stop_requested.load(Ordering::Acquire) {
                transfer_visible.store(active.is_some(), Ordering::Relaxed);
                report_transfer(active, settings.immich.expose_api_key());
            }
        };
        let log_transfers = activity::enabled(
            desktop_platform_log::Level::Information,
            settings.logging.level(),
        );
        let observer = TransferObserver {
            progress: &progress,
            completed: &|transfer| {
                if log_transfers {
                    record(
                        profile,
                        settings,
                        activity::Event::completed(transfer, settings.immich.expose_api_key()),
                    );
                }
            },
        };
        let mut conflict = None;
        let mut final_summary = None;
        loop {
            let started = tokio::time::Instant::now();
            // An independent profile may have claimed a destination while
            // this watcher was asleep or waiting for the server.
            #[cfg(windows)]
            let checked = if verb == "watch" {
                worker.check_watch_sources(|paths| profile.check_selected_sources(&draft, paths))
            } else {
                profile.check_sources(&draft)
            };
            #[cfg(not(windows))]
            let checked = profile.check_sources(&draft);
            if let Err(error) = checked {
                profile.forget_log();
                // Preserve pending arrivals in independent uploadNew folders
                // through the normal, local-only drain before reporting failure.
                conflict = Some(error);
                break;
            }
            let report = if full_scan {
                let inventories = watches.as_mut().map(|w| w.begin_scan(&mut worker));
                let report = worker.scan_observed(&http, observer).await?;
                for inventory in inventories.into_iter().flatten() {
                    inventory.finish(report.failed == 0);
                }
                report
            } else {
                worker.poll_albums_observed(&http, observer).await
            };
            // A large initial inventory can take longer than the file readiness
            // timeout. Give its newly observed files time for a second observation.
            let deadline =
                deadline.get_or_insert_with(|| tokio::time::Instant::now() + ready_timeout);
            if let Some(file_deadline) = report.readiness_deadline {
                *deadline = (*deadline).max(tokio::time::Instant::from_std(file_deadline));
            }
            let (album_errors, upload_errors) = report.album_and_upload_errors();
            let diagnostic =
                |error: &String| activity::diagnostic(error, settings.immich.expose_api_key());
            if full_scan {
                last_upload_errors = upload_errors.iter().map(diagnostic).collect();
            }
            let mut file_errors = last_upload_errors.clone();
            file_errors.extend(album_errors.iter().map(diagnostic));
            for message in file_errors.difference(&last_file_errors) {
                record(
                    profile,
                    settings,
                    activity::Event::FileFailed(message.clone()),
                );
            }
            last_file_errors = file_errors;
            if report.uploaded + report.downloaded + report.failed > 0
                || one_shot && report.pending == 0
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
                *deadline = (*deadline).max(tokio::time::Instant::now() + ready_timeout);
                last = session
                    .handle()
                    .try_get_last_successful_sync(session.account_scope().to_owned())?
                    .wait()?;
            }
            let done =
                one_shot && (report.pending == 0 || tokio::time::Instant::now() >= *deadline);
            if verb == "watch" || done && !export {
                let mut summary = json!({"uploaded": if done {uploaded} else {report.uploaded}, "downloaded":if done {downloaded} else {report.downloaded}, "unchanged":report.unchanged,
                "pending":report.pending, "failed":report.failed, "errors":report.errors.iter().map(diagnostic).collect::<Vec<_>>(),
                "lastSuccessfulSync":last.map(|v| v.format_sql())});
                summary["operation"] = report.operation.map(operation_json).into();
                summary["syncError"] = report.sync_error.as_ref().map(diagnostic).into();
                if report.unchecked_upload_failures != 0 {
                    summary["uncheckedUploadFailures"] = report.unchecked_upload_failures.into();
                }
                if let Some(watches) = &watches {
                    let (active, periodic_only) = watches.coverage();
                    summary["nativeWatchSources"] = active.into();
                    summary["periodicOnlySources"] = periodic_only.into();
                    summary["nativeWatchRegistrations"] = watches.registrations().into();
                    summary["nativeWatchWarnings"] = watches.warnings().collect::<Vec<_>>().into();
                }
                // A slow reader can block this write after the transfer has committed.
                // Finish the local inventory first when Stop arrived during the scan.
                if verb == "watch" && stop_requested.load(Ordering::Acquire) {
                    final_summary = Some(summary);
                    break;
                }
                if let Err(error) = emit(summary) {
                    if verb != "watch" {
                        return Err(error);
                    }
                    // The editor can close both pipes while an upload finishes.
                    // Take the same final inventory as stdin EOF, or a late
                    // uploadNew arrival becomes baseline on the next launch.
                    if !lost_watch_reader(error.as_ref()) {
                        report_error = Some(error);
                    }
                    break;
                }
            }
            if done {
                one_shot_failure = report.failed != 0 || report.pending != 0;
                break;
            }
            let awaiting_readiness = report.pending > report.waiting_for_upload_batch;
            let periodic_sources = watches.as_ref().is_some_and(|w| w.coverage().1 != 0);
            let delay = if awaiting_readiness || (periodic_sources && report.pending != 0) {
                Duration::from_millis(750)
            } else {
                Duration::from_secs(settings.watch.batch_interval_seconds as u64)
            };
            if verb == "watch" {
                let now = tokio::time::Instant::now();
                if full_scan {
                    next_local_scan = now + delay;
                    if let Some(due) = report.cleanup_deadline {
                        next_local_scan = next_local_scan.min(tokio::time::Instant::from_std(due));
                    }
                    if let Some(due) = report.upload_batch_deadline {
                        next_local_scan = next_local_scan.min(tokio::time::Instant::from_std(due));
                    }
                }
                let album_delay = if awaiting_readiness {
                    Duration::from_millis(750)
                } else {
                    ALBUM_POLL_INTERVAL
                };
                let space_check = report
                    .download_space_deadline
                    .map(tokio::time::Instant::from_std);
                let (local, hint) = tokio::select! {
                    biased;
                    _ = &mut stopped => break,
                    _ = tokio::time::sleep_until(next_local_scan) => (true, false),
                    Some(()) = local_hints.recv() => (true, true),
                    Some(()) = remote_hints.recv(), if use_realtime => (false, true),
                    _ = tokio::time::sleep(album_delay), if use_realtime => (false, false),
                    _ = tokio::time::sleep_until(space_check.unwrap_or(next_local_scan)), if space_check.is_some() => (false, false),
                };
                if hint {
                    tokio::select! {
                        biased;
                        _ = &mut stopped => break,
                        _ = tokio::time::sleep_until(started + Duration::from_millis(250)) => {},
                    }
                }
                // A full scan services both channels. A pure album poll never acknowledges local events.
                let also_local = local_hints.try_recv().is_ok();
                let _ = remote_hints.try_recv();
                full_scan = local || also_local || tokio::time::Instant::now() >= next_local_scan;
            } else {
                tokio::time::sleep(delay).await;
            }
        }
        if verb == "watch" || export {
            let drained = watches
                .as_mut()
                .map_or(Ok(()), |w| w.stop_and_drain(&worker));
            worker
                .preserve_uploads_on_stop()
                .and(drained)
                .map_err(|error| {
                    let detail =
                        activity::diagnostic(&error.to_string(), settings.immich.expose_api_key());
                    record(
                        profile,
                        settings,
                        activity::Event::FileFailed(detail.clone()),
                    );
                    detail
                })?;
        }
        if transfer_visible.load(Ordering::Relaxed) {
            report_transfer(None, settings.immich.expose_api_key());
        }
        if let Some(summary) = final_summary
            && let Err(error) = emit(summary)
            && !lost_watch_reader(error.as_ref())
        {
            report_error = Some(error);
        }
        if let Some(error) = conflict {
            return Err(error);
        }
        if export && worker.has_pending_uploads()? {
            one_shot_failure = true;
        }
        Ok::<_, Box<dyn Error>>(one_shot_failure)
    };
    let (result, (), ()) = tokio::join!(scans, subscription, monitor);
    // Stop can win the race with a changed import reservation before the
    // next scan. Recheck the external destination for terminal activity.
    profile.forget_log();
    if verb == "watch" {
        record(profile, settings, activity::Event::WatchStopped);
    }
    if result.is_err() || report_error.is_some() {
        record(profile, settings, activity::Event::OperationFailed);
    }
    let one_shot_failure = result?;
    if export && !one_shot_failure {
        last = session
            .handle()
            .try_get_last_successful_sync(session.account_scope().to_owned())?
            .wait()?;
    }
    let mut drained = session.quiesce()?;
    if drained.failed_writes() != 0 {
        return Err("storage worker reported unsuccessful writes".into());
    }
    if let Some(error) = report_error {
        return Err(error);
    }
    if one_shot_failure {
        return Err("scan ended with pending or failed files".into());
    }
    if let Some(mut config) = export_config {
        let sequence = free_checkpoint(
            &profile.backup_directory,
            checkpoint_sequence(checkpoint.startup, now()?.ticks())?,
        )?;
        let sealed = drained.backup(sequence)?;
        return emit(recovery::export_for_dotnet(
            profile,
            &drained,
            &mut config,
            &sealed,
            last,
        )?);
    }
    if options.checkpoint {
        let sequence = free_checkpoint(
            &profile.backup_directory,
            checkpoint_sequence(checkpoint.startup, now()?.ticks())?,
        )?;
        let sealed = drained.final_checkpoint(sequence)?;
        return emit(json!({"checkpoint": {
            "sequence": sealed.sequence.to_string(),
            "profileId": editor::hex(sealed.profile_id),
            "configSha256": editor::hex(sealed.config.sha256),
            "databaseSha256": editor::hex(sealed.snapshot.sha256)
        }}));
    }
    // On Windows a power cut can discard the memory-mapped WAL index even
    // after a clean process exit. Linux also supports returning a live WAL
    // pair to the shipping application after an ordinary scan.
    #[cfg(windows)]
    drained.close_private()?;
    Ok(())
}

#[tokio::main(flavor = "current_thread")]
async fn main() {
    if let Err(e) = run().await {
        let _ = writeln!(io::stderr().lock(), "{}", json!({"error":e.to_string()}));
        std::process::exit(1);
    }
}

fn operation_json(counts: TransferCounts) -> serde_json::Value {
    json!({"direction": match counts.direction {
        ifw_legacy::TransferDirection::Upload => "upload",
        ifw_legacy::TransferDirection::Download => "download",
    }, "processed": counts.processed, "total": counts.total})
}

fn report_transfer(active: Option<ActiveTransfer<'_>>, api_key: &str) {
    let transfer = active.map(|item| {
        json!({
            "direction": match item.direction {
                ifw_legacy::TransferDirection::Upload => "upload",
                ifw_legacy::TransferDirection::Download => "download",
            },
            "path": activity::transfer_field(&item.path.to_string_lossy(), api_key),
            "position": item.position,
            "candidates": item.candidates,
            "operation": operation_json(item.operation),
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
    #[cfg(all(windows, target_arch = "x86_64"))]
    if args.peek().is_some_and(|arg| arg == "migrate-legacy-user") {
        args.next();
        return legacy_import::service::run(ServiceMigration::parse(args)?);
    }
    if args.peek().is_some_and(|s| s == "inspect-legacy") {
        args.next();
        let directory = PathBuf::from(args.next().filter(|s| !s.is_empty()).ok_or(USAGE)?);
        if args.next().is_some() {
            return Err(USAGE.into());
        }
        return emit(legacy_inspection::inspect(&directory)?);
    }
    let profile = if args.peek().is_some_and(|s| s == "--profile") {
        args.next();
        Some(PathBuf::from(
            args.next()
                .filter(|s| !s.is_empty())
                .ok_or("--profile requires a directory")?,
        ))
    } else {
        None
    };
    let expected = if args.peek().is_some_and(|s| s == "--expect-profile") {
        args.next();
        Some(
            args.next()
                .and_then(|v| v.into_string().ok())
                .filter(|v| !v.is_empty())
                .ok_or(USAGE)?,
        )
    } else {
        None
    };
    let verb = args
        .next()
        .and_then(|v| v.into_string().ok())
        .ok_or(USAGE)?;
    if verb == "retired-login-profile" {
        let hold = match args.next() {
            None => false,
            Some(arg) if arg == "--hold" && args.next().is_none() => true,
            _ => return Err(USAGE.into()),
        };
        let (mut proof, election) = legacy_import::retired_login_profile(
            profile.as_deref().ok_or(USAGE)?,
            expected.as_deref().ok_or(USAGE)?,
        )?;
        if hold {
            proof["held"] = json!(true);
        }
        emit(proof)?;
        // The editor closes the pipe after removing the approved entry. Its
        // process exiting also closes the pipe and releases this election.
        if hold && !io::stdin().lock().fill_buf()?.is_empty() {
            return Err("Close the login confirmation pipe to release the selected import.".into());
        }
        drop(election);
        return Ok(());
    }
    if verb == "import-legacy" || verb == "preserve-interrupted-import" {
        let source = PathBuf::from(args.next().filter(|s| !s.is_empty()).ok_or(USAGE)?);
        let offer = match args.next() {
            None => None,
            Some(arg) if arg == "--expect-offer" => Some(
                args.next()
                    .and_then(|s| s.into_string().ok())
                    .filter(|s| s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit()))
                    .ok_or(USAGE)?,
            ),
            _ => return Err(USAGE.into()),
        };
        if args.next().is_some() {
            return Err(USAGE.into());
        }
        if expected.is_some() {
            return Err(USAGE.into());
        }
        let preserve = verb == "preserve-interrupted-import";
        if preserve && (profile.is_none() || offer.is_none()) {
            return Err(USAGE.into());
        }
        let destination = match profile {
            Some(path) => path,
            None => profile::default_path()?,
        };
        #[cfg(all(windows, target_arch = "x86_64"))]
        let _default_reservation = service_default::share(&destination)?;
        if preserve {
            return emit(legacy_import::preserve_interrupted(
                &source,
                &destination,
                offer.as_deref().ok_or(USAGE)?,
            )?);
        }
        let mut result = legacy_import::import(&source, &destination, offer.as_deref())?;
        if offer.is_some() {
            result["selection"] = json!(selection::import_token(&result["importedProfile"])?);
        }
        return emit(result);
    }
    let select = |scheduled| {
        selection::Selection::resolve(profile.as_deref(), expected.as_deref(), scheduled)
    };
    let open = |existing_only| -> Result<_> {
        #[cfg(all(windows, target_arch = "x86_64"))]
        let (selected, reservation) = service_default::select(
            || select(false),
            selection::Selection::path,
            |path| service_default::share(path).map_err(Into::into),
        )?;
        #[cfg(not(all(windows, target_arch = "x86_64")))]
        let (selected, reservation) = (select(false)?, ());
        Ok((selected.open(existing_only)?, reservation))
    };
    if verb == "editor-key-view" {
        // Only this operation uses the desktop's private response pipe. Keep
        // profile, parser and OS diagnostics out of its result.
        return (|| -> Result<()> {
            let profile_id = args
                .next()
                .and_then(|v| v.into_string().ok())
                .ok_or(USAGE)?;
            let revision = args
                .next()
                .and_then(|v| v.into_string().ok())
                .ok_or(USAGE)?;
            if profile.is_none() || args.next().is_some() {
                return Err(USAGE.into());
            }
            let reply = editor::key_reply_pipe()?;
            let (opened, _reservation) = open(true)?;
            editor::show_saved_key(&opened, &profile_id, &revision, reply)
        })()
        .map_err(|_| {
            "Could not show the saved API key. Reload the saved profile and try again.".into()
        });
    }
    if verb == "select-profile" {
        let (scheduled, offer) = match args.next() {
            None => (false, false),
            Some(arg) if arg == "--background" => (true, false),
            Some(arg) if arg == "--offer-import" && profile.is_none() && expected.is_none() => {
                (false, true)
            }
            _ => return Err(USAGE.into()),
        };
        if args.next().is_some() {
            return Err(USAGE.into());
        }
        if offer {
            match legacy_import::offer::discover() {
                Ok(Some(proposal)) => return emit(proposal),
                Ok(None) => {}
                Err(error) if error.is::<legacy_import::InterruptedCopy>() => return Err(error),
                Err(error) if legacy_import::registered()?.is_none() => {
                    let mut normal = select(false)?.description()?;
                    if normal["selection"] == "default" {
                        normal["importWarning"] = json!(error.to_string());
                    }
                    return emit(normal);
                }
                Err(error) => return Err(error),
            }
        }
        return emit(select(scheduled)?.description()?);
    }
    if verb == "restore-copy" {
        let sequence = restore_sequence(args)?;
        let (opened, _reservation) = open(true)?;
        return emit(recovery::restore_copy(&opened, sequence)?);
    }
    if !matches!(
        verb.as_str(),
        "describe"
            | "logs"
            | "save"
            | "apply"
            | "check"
            | "check-draft"
            | "inspect-connection"
            | "export-for-dotnet"
            | "scan"
            | "watch"
            | "updates"
    ) {
        return Err(USAGE.into());
    }
    let options = Options::parse(&verb, args)?;
    if verb == "logs" {
        let (profile, _reservation) = open(true)?;
        if options.follow_logs {
            return activity::follow(&profile);
        }
        return emit(activity::report(&profile, options.open_logs)?);
    }
    if verb == "updates" {
        // The portable prototype follows the shipping project's release feed.
        // Compare with the .NET release it implements, since its own 0.0.0
        // development version belongs to a separate, unpublished channel.
        const SHIPPING_BASELINE: &str = "3.0.4";
        let current = env!("CARGO_PKG_VERSION");
        let release = ifw_http::releases::latest(current, SHIPPING_BASELINE)
            .await
            .map_err(|e| format!("Could not check the project's latest stable release: {e}"))?;
        return emit(
            json!({"currentVersion": current, "comparedVersion": SHIPPING_BASELINE, "latestVersion": release.version,
                           "releaseUrl": release.url, "available": release.newer}),
        );
    }
    let (profile, _reservation) =
        open(options.expected_revision.is_some() || verb == "export-for-dotnet")?;
    command(&profile, &verb, options).await
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args(values: &[&str]) -> impl Iterator<Item = OsString> {
        values.iter().map(OsString::from)
    }

    #[test]
    fn only_a_broken_watch_pipe_is_an_ordinary_disconnect() {
        #[cfg(windows)]
        for code in [109, 232] {
            assert!(lost_watch_reader(&io::Error::from_raw_os_error(code)));
        }
        assert!(lost_watch_reader(&io::Error::from(
            io::ErrorKind::BrokenPipe
        )));
        assert!(!lost_watch_reader(&io::Error::from(
            io::ErrorKind::WriteZero
        )));
        assert!(!lost_watch_reader(&io::Error::from(
            io::ErrorKind::StorageFull
        )));
    }

    #[test]
    fn service_repair_only_cannot_admit_a_first_import_even_without_a_default_directory() {
        let busy = ServiceMigration::parse(args(&["--repair-only"])).unwrap();
        assert!(
            busy.unused_default_for_import()
                .unwrap_err()
                .to_string()
                .contains("profile is in use")
        );
        assert!(
            ServiceMigration::parse(args(&["--repair-only", "--unused-default", "unused"]))
                .is_err()
        );
        assert!(
            ServiceMigration::parse(args(&["--unused-default", "unused", "--repair-only"]))
                .is_err()
        );
        let fresh = ServiceMigration::parse(args(&[])).unwrap();
        assert_eq!(fresh.unused_default_for_import().unwrap(), None);
        let idle = ServiceMigration::parse(args(&["--unused-default", "unused"])).unwrap();
        assert_eq!(
            idle.unused_default_for_import().unwrap(),
            Some(Path::new("unused"))
        );
    }

    #[test]
    fn background_probe_details_require_opt_in_and_only_include_public_diagnostics() {
        use ifw_immich::access::connection::AccessRequest::{ServerInfo, ServerPing};

        assert!(
            !Options::parse("watch", args(&["--connection-status"]))
                .unwrap()
                .connection_details
        );
        assert!(
            Options::parse(
                "watch",
                args(&["--connection-details", "--connection-status"])
            )
            .unwrap()
            .connection_details
        );
        assert!(Options::parse("watch", args(&["--connection-details"])).is_err());
        assert!(
            Options::parse(
                "watch",
                args(&[
                    "--connection-status",
                    "--connection-details",
                    "--connection-details"
                ])
            )
            .is_err()
        );
        assert!(Options::parse("scan", args(&["--connection-details"])).is_err());
        assert_eq!(
            server_check(ServerInfo, Ok(503), Some("09:05:08".into())),
            json!({"route":"server-info", "httpStatus":503, "checkedAtLocal":"09:05:08"})
        );
        assert_eq!(
            server_check(ServerPing, Err(ifw_http::Error::Timeout), None),
            json!({"route":"server/ping", "error":"timeout", "checkedAtLocal":null})
        );
    }

    #[test]
    fn checkpoint_is_an_explicit_scan_or_watch_option() {
        assert!(!Options::parse("watch", args(&[])).unwrap().checkpoint);
        assert!(
            Options::parse("scan", args(&["--progress", "--checkpoint"]))
                .unwrap()
                .checkpoint
        );
        let options = Options::parse(
            "watch",
            args(&[
                "--checkpoint",
                "--expect-revision",
                "test",
                "--connection-status",
                "--progress",
            ]),
        )
        .unwrap();
        assert!(options.checkpoint && options.progress && options.connection_status);
        assert_eq!(options.expected_revision.as_deref(), Some("test"));
        assert!(Options::parse("save", args(&["--checkpoint"])).is_err());
        assert!(Options::parse("scan", args(&["--checkpoint", "--checkpoint"])).is_err());
        assert!(Options::parse("scan", args(&["--connection-status"])).is_err());
    }

    #[test]
    fn dotnet_export_accepts_only_an_optional_saved_revision() {
        assert!(Options::parse("export-for-dotnet", args(&[])).is_ok());
        let revision = "a".repeat(64);
        let options =
            Options::parse("export-for-dotnet", args(&["--expect-revision", &revision])).unwrap();
        assert_eq!(
            options.expected_revision.as_deref(),
            Some(revision.as_str())
        );
        for flags in [
            &["--checkpoint"][..],
            &["--progress"],
            &["--connection-status"],
            &["--expect-revision"],
            &[
                "--expect-revision",
                &revision,
                "--expect-revision",
                &revision,
            ],
        ] {
            assert!(Options::parse("export-for-dotnet", args(flags)).is_err());
        }
    }

    #[test]
    fn selects_a_newer_generation_even_when_the_clock_repeats_or_moves_back() {
        assert_eq!(checkpoint_sequence(50, 54).unwrap(), 54);
        assert_eq!(checkpoint_sequence(50, 50).unwrap(), 51);
        assert_eq!(checkpoint_sequence(50, 45).unwrap(), 51);
        assert!(checkpoint_sequence(u64::MAX, 0).is_err());
    }

    #[test]
    fn occupied_generations_are_skipped_without_replacing_them() {
        use std::{ffi::OsStr, fs};
        let home = std::env::temp_dir().join(format!("ifw-backup-tick-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let root = safe_fs::Directory::open_root(&home).unwrap();
        for n in [51, 52, 54, u64::MAX] {
            root.create_private_directory_new(OsStr::new(&format!("ifw-backup-{n:016x}")))
                .unwrap();
        }
        let start = free_checkpoint(&root, checkpoint_sequence(50, 45).unwrap()).unwrap();
        assert_eq!(start, 53);
        assert_eq!(
            free_checkpoint(&root, checkpoint_sequence(start, 46).unwrap()).unwrap(),
            55
        );
        assert!(free_checkpoint(&root, u64::MAX).is_err());
        assert_eq!(root.entries(4).unwrap().len(), 4);
        drop(root);
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn restore_selects_exactly_one_canonical_positive_decimal() {
        assert_eq!(
            restore_sequence(args(&["18446744073709551615"])).unwrap(),
            u64::MAX
        );
        for value in [
            "",
            "0",
            "01",
            "+1",
            "-1",
            " 1",
            "1 ",
            "1.0",
            "18446744073709551616",
        ] {
            assert!(restore_sequence(args(&[value])).is_err(), "{value:?}");
        }
        assert!(restore_sequence(args(&[])).is_err());
        assert!(restore_sequence(args(&["1", "2"])).is_err());
    }
}
