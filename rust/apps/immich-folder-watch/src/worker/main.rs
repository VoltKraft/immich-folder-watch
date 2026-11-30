//! Local process entry point shared by the native desktop and terminal.
#![forbid(unsafe_code)]
mod editor;
mod profile;

use ifw_http::AccessHttp;
use ifw_immich::access::{CheckState, connection::AccessTarget};
use ifw_persistence::{config_file::PrivateProfileWriter, initialization::SourceJournal};
use immich_folder_watch::{
    check_apply_access_http,
    storage_session::{StartupProfile, StorageSession, UtcTicks},
    upload_worker::UploadWorker,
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
const USAGE: &str = "immich-folder-watch-worker [--profile DIRECTORY] describe|save|check|scan|watch\nUse describe to open a private prototype profile. Save accepts its edited JSON on stdin.\nWatch stops on a line containing stop or when stdin closes.";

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

async fn command(profile: &Profile, verb: &str) -> Result<()> {
    if verb == "save" {
        return emit(editor::save(profile)?);
    }
    let (_, doc) = profile.configuration()?;
    if verb == "describe" {
        return emit(editor::describe(profile, &doc)?);
    }
    let digest = doc.original_sha256();
    let draft = doc.into_editable()?.runtime_settings(&profile.live)?;
    let rejected = draft
        .local_errors(exists)
        .map_err(|_| "server URL could not be validated")?;
    if let Some(first) = rejected.first() {
        return Err(first.to_string().into());
    }
    if verb == "check" {
        let verified = check_apply_access_http(&draft, exists, env!("CARGO_PKG_VERSION"))
            .await
            .map_err(|_| "could not run the Immich access check")?;
        let result = verified.result();
        let ok = result.url.state == CheckState::Passed
            && result.api_key.state == CheckState::Passed
            && result.blocking_errors().next().is_none();
        let permissions: Vec<_> = result.permission_results.iter().map(|p|
            json!({"name": p.permission_name, "state": format!("{:?}", p.outcome.state), "required": p.blocks_config_verification})).collect();
        emit(
            json!({"ok":ok, "url": format!("{:?}",result.url.state), "apiKeyState": format!("{:?}",result.api_key.state), "permissions":permissions}),
        )?;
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
        .map_err(|e| format!("HTTP setup failed ({e:?})"))?;
    let lease = PrivateProfileWriter::acquire(&profile.live)?;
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
        std::thread::spawn(move || {
            for line in io::stdin().lock().lines() {
                if !matches!(line, Ok(ref command) if command.trim() != "stop") {
                    break;
                }
            }
            let _ = stop.send(());
        });
    }
    let mut uploaded = 0;
    let mut downloaded = 0;
    let mut one_shot_failure = false;
    let deadline = tokio::time::Instant::now()
        + Duration::from_secs(settings.watch.file_ready_timeout_seconds as u64);
    loop {
        let report = worker.scan(&http).await?;
        uploaded += report.uploaded;
        downloaded += report.downloaded;
        if report.uploaded + report.downloaded > 0 {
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
            tokio::select! { _ = &mut stopped => break, _ = tokio::time::sleep(delay) => {} }
        } else {
            tokio::time::sleep(delay).await;
        }
    }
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
    if args.next().is_some()
        || !matches!(
            verb.as_str(),
            "describe" | "save" | "check" | "scan" | "watch"
        )
    {
        return Err(USAGE.into());
    }
    command(&Profile::open(&profile)?, &verb).await
}
