//! Structured activity and bounded, single-line diagnostics for a selected profile.
use desktop_platform_log::{Level, Record};
use ifw_immich::access::connection::AccessRequest;
use ifw_legacy::timestamp::UtcTicks;
use ifw_persistence::{config_file::ActiveConfigFile, config_yaml::DecodedConfig};
use immich_folder_watch::upload_worker::CompletedTransfer;
use safe_fs::{Directory, EntryKind, FileIdentity, VerifiedFile};
use serde_json::{Value, json};
use std::cell::Cell;
use std::ffi::OsStr;
use std::fs::OpenOptions;
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{SystemTime, UNIX_EPOCH};

const HEADER: &[u8] = b"Immich Folder Watch prototype activity v1\n";
pub(super) const LOG_DIR: &str = "activity";
const MAX_LINES: usize = 120;
const TAIL_BYTES: u64 = 64 * 1024;
// Even the longest JSON escape (six bytes per input byte) leaves room in the 2 MiB response.
const HISTORY_BYTES: usize = 256 * 1024;
const FILE_UNAVAILABLE: &str = " Configured log directory unavailable. Saved in this profile.";
const SYSTEM_UNAVAILABLE: &str = " System log unavailable. Saved in this profile.";
#[cfg(windows)]
const EVENT_LOG: &str = "Immich Folder Watch";

pub enum Event {
    SettingsSaved,
    ConnectionChecked {
        passed: bool,
    },
    ConnectionWarning,
    Reachability {
        route: AccessRequest,
        result: Result<u16, ifw_http::Error>,
    },
    ServerPingFailed {
        timed_out_ping: Option<AccessRequest>,
    },
    WatchStarted,
    WatchStopped,
    RealtimeConnected,
    RealtimeUnavailable,
    RealtimeDisconnected,
    RealtimeChange,
    Scan {
        uploaded: usize,
        downloaded: usize,
        unchanged: usize,
        pending: usize,
        failed: usize,
    },
    OperationFailed,
    FileFailed(String),
    FileTransferred(String),
}

#[derive(Clone, Copy, Default, PartialEq, Eq)]
enum RealtimeState {
    #[default]
    Connecting,
    Connected,
    Disconnected,
    Unavailable,
}

#[derive(Default)]
pub(super) struct RealtimeLog(Cell<RealtimeState>);

impl RealtimeLog {
    pub(super) fn observe(&self, observation: ifw_http::realtime::Observation) -> Option<Event> {
        use ifw_http::realtime::Observation;
        let current = self.0.get();
        let (next, event) = match observation {
            Observation::Attempt if current == RealtimeState::Disconnected => {
                self.0.set(RealtimeState::Connecting);
                return None;
            }
            Observation::Connected => (RealtimeState::Connected, Event::RealtimeConnected),
            Observation::Stopped | Observation::Lost(_) if current == RealtimeState::Connected => {
                (RealtimeState::Disconnected, Event::RealtimeDisconnected)
            }
            Observation::Lost(_) if current == RealtimeState::Disconnected => return None,
            // An explicit close disables reconnect, including when the namespace was just admitted.
            Observation::ServerDisconnected
            | Observation::PeerClosed
            | Observation::NamespaceRejected
            | Observation::Lost(_) => (RealtimeState::Unavailable, Event::RealtimeUnavailable),
            Observation::Event => return Some(Event::RealtimeChange),
            _ => return None,
        };
        (self.0.replace(next) != next).then_some(event)
    }
}

impl Event {
    pub fn completed(transfer: CompletedTransfer<'_>, api_key: &str) -> Self {
        let field = |value: &str| transfer_field(value, api_key);
        let message = match transfer {
            CompletedTransfer::Uploaded {
                path,
                album,
                asset_id,
            } => format!(
                "Upload succeeded for {} (Album: {}, AssetId: {}).",
                field(&path.to_string_lossy()),
                field(album),
                field(asset_id.unwrap_or("n/a")),
            ),
            CompletedTransfer::Downloaded { path, asset_id } => format!(
                "Downloaded asset {} to {}.",
                field(asset_id),
                field(&path.to_string_lossy()),
            ),
        };
        Self::FileTransferred(message)
    }

    fn fields(self) -> (i32, Level, String) {
        match self {
            Self::SettingsSaved => (1, Level::Information, "Settings saved.".into()),
            Self::ConnectionChecked { passed: true } => {
                (2, Level::Information, "Connection check passed.".into())
            }
            Self::ConnectionChecked { passed: false } => {
                (2, Level::Warning, "Connection check failed.".into())
            }
            Self::ConnectionWarning => (
                2,
                Level::Warning,
                "Connection check passed with warnings.".into(),
            ),
            Self::Reachability { route, result } => {
                let fallback = route == AccessRequest::ServerInfo;
                let path = route.relative_path();
                let (level, message) = match result {
                    Ok(200..=299) => {
                        let endpoint = if fallback {
                            "fallback endpoint"
                        } else {
                            "endpoint"
                        };
                        (
                            Level::Information,
                            format!("Immich connectivity verified using {endpoint} {path}."),
                        )
                    }
                    Ok(404) if !fallback => (
                        Level::Debug,
                        format!("Immich ping endpoint {path} was not found."),
                    ),
                    _ => {
                        let (level, operation) = if fallback {
                            (Level::Error, "Immich fallback connectivity check")
                        } else {
                            (Level::Warning, "Ping check")
                        };
                        let detail = match result {
                            Ok(status) => format!("with HTTP {status}"),
                            Err(error) => format!("({error})"),
                        };
                        (
                            level,
                            format!("{operation} failed for endpoint {path} {detail}."),
                        )
                    }
                };
                (10, level, message)
            }
            Self::ServerPingFailed { timed_out_ping } => {
                let mut message = String::from("Immich server ping failed.");
                if let Some(route) = timed_out_ping {
                    message.push_str(&format!(
                        " The request to {} timed out.",
                        route.relative_path()
                    ));
                }
                (10, Level::Debug, message)
            }
            Self::WatchStarted => (3, Level::Information, "Folder monitoring started.".into()),
            Self::WatchStopped => (4, Level::Information, "Folder monitoring stopped.".into()),
            Self::RealtimeConnected => (
                7,
                Level::Information,
                "Realtime connection established.".into(),
            ),
            Self::RealtimeUnavailable => (
                7,
                Level::Warning,
                "Realtime connection unavailable. Periodic synchronization remains active.".into(),
            ),
            Self::RealtimeDisconnected => (
                7,
                Level::Information,
                "Realtime connection disconnected.".into(),
            ),
            Self::RealtimeChange => (7, Level::Debug, "Realtime event received.".into()),
            Self::Scan {
                uploaded,
                downloaded,
                unchanged,
                pending,
                failed,
            } => {
                let level = if failed != 0 {
                    Level::Warning
                } else {
                    Level::Information
                };
                (
                    5,
                    level,
                    format!(
                        "Scan finished. Uploaded {uploaded}, downloaded {downloaded}, unchanged {unchanged}, pending {pending}, failed {failed}."
                    ),
                )
            }
            Self::OperationFailed => (6, Level::Error, "Worker operation failed.".into()),
            Self::FileFailed(detail) => (8, Level::Error, detail),
            Self::FileTransferred(message) => (9, Level::Information, message),
        }
    }
}

fn redact<'a>(text: &'a str, api_key: &str) -> std::borrow::Cow<'a, str> {
    if !api_key.is_empty() && text.contains(api_key) {
        std::borrow::Cow::Owned(text.replace(api_key, "[redacted]"))
    } else {
        std::borrow::Cow::Borrowed(text)
    }
}

fn single_line(c: char) -> char {
    if c.is_control() || matches!(c, '\u{2028}' | '\u{2029}') {
        ' '
    } else {
        c
    }
}

// Bound each field before formatting so the filename and remote ID both survive
// long paths. Three maximum fields fit in one native log record and the profile tail.
pub(super) fn transfer_field(text: &str, api_key: &str) -> String {
    const MAX_BYTES: usize = 8000;
    let value = redact(text, api_key);
    if value.len() <= MAX_BYTES {
        return value.chars().map(single_line).collect();
    }
    let half = (MAX_BYTES - 3) / 2;
    let start = &value[..value.floor_char_boundary(half)];
    let end = &value[value.ceil_char_boundary(value.len() - half)..];
    start
        .chars()
        .chain("...".chars())
        .chain(end.chars())
        .map(single_line)
        .collect()
}

pub fn diagnostic(text: &str, api_key: &str) -> String {
    redact(text, api_key)
        .chars()
        .take(8192)
        .map(single_line)
        .collect()
}

pub(super) fn enabled(level: Level, minimum: &str) -> bool {
    let minimum = match minimum.to_ascii_lowercase().as_str() {
        "trace" => Level::Trace,
        "debug" => Level::Debug,
        "warning" => Level::Warning,
        "error" => Level::Error,
        "critical" => Level::Critical,
        "none" => return false,
        _ => Level::Information,
    };
    level as u8 >= minimum as u8
}

fn now() -> io::Result<String> {
    let epoch = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(io::Error::other)?;
    let ticks = UtcTicks::from_unix_time(
        i64::try_from(epoch.as_secs()).map_err(io::Error::other)?,
        epoch.subsec_nanos() / 100 * 100,
    )
    .map_err(io::Error::other)?;
    let text = ticks.format_sql();
    Ok(format!("{} {} +00:00", &text[..10], &text[11..23]))
}

#[cfg(windows)]
fn open_event_log() -> io::Result<desktop_platform_log::EventLog> {
    match desktop_platform_log::EventLog::open(EVENT_LOG, "Immich Folder Watch Rust") {
        // A portable copy can use the source registered by the shipping WPF installer.
        Err(error) if error.kind() == io::ErrorKind::NotFound => {
            desktop_platform_log::EventLog::open(EVENT_LOG, EVENT_LOG)
        }
        result => result,
    }
}

fn system_record(target: &str, record: &Record<'_>) -> io::Result<()> {
    #[cfg(target_os = "linux")]
    if target.eq_ignore_ascii_case("journald") {
        use std::os::unix::net::UnixStream;
        let mut stream = UnixStream::connect("/run/systemd/journal/stdout")?;
        stream.set_write_timeout(Some(std::time::Duration::from_secs(1)))?;
        // sd_journal_stream_fd prefix: identifier, unit, default priority, level prefixes
        // enabled, then three disabled forwarding switches.
        stream.write_all(b"immich-folder-watch-prototype\n\n6\n1\n0\n0\n0\n")?;
        return record.write_systemd(&mut stream);
    }
    #[cfg(windows)]
    if target.eq_ignore_ascii_case("eventLog") {
        return open_event_log()?.write(1, record);
    }
    Err(io::ErrorKind::Unsupported.into())
}

fn check_header(file: &mut VerifiedFile) -> io::Result<()> {
    let mut signature = [0; HEADER.len()];
    file.read_exact(&mut signature)?;
    if signature != HEADER {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "Unknown activity log format",
        ));
    }
    Ok(())
}

fn select_file(
    dir: &Directory,
    name: &OsStr,
    before_create: impl FnOnce() -> io::Result<()>,
) -> io::Result<VerifiedFile> {
    if !dir.entry_present(name)? {
        before_create()?;
        let mut stage = dir.begin_download(name)?;
        stage.write_all(HEADER)?;
        if let Err(error) = stage.publish()
            && !dir.entry_present(name)?
        {
            return Err(io::Error::other(error));
        }
    }
    let mut file = dir.open_single_link_file(name)?;
    check_header(&mut file)?;
    Ok(file)
}

fn append_line(
    directory: &Directory,
    path: &Path,
    name: &str,
    line: &[u8],
    external: Option<&crate::profile::Profile>,
) -> io::Result<()> {
    let held = select_file(directory, OsStr::new(name), || {
        external.map_or(Ok(()), |profile| profile.admit_log(path, None))
    })?;
    if let Some(profile) = external {
        profile.admit_log(path, Some((directory, OsStr::new(name), &held)))?;
    }
    // The writable open cannot create or truncate. Its identity must equal the regular,
    // single-link entry already admitted through the held directory before any write.
    let mut file = OpenOptions::new()
        .read(true)
        .append(true)
        .open(path.join(name))?;
    if FileIdentity::from_file(&file)? != held.identity() || !held.is_current_single_link()? {
        return Err(io::Error::other("Activity file changed during open"));
    }
    file.write_all(line)?;
    file.flush()
}

fn open_log_directory(
    path: &Path,
    external: Option<&crate::profile::Profile>,
) -> io::Result<Directory> {
    let mut missing = Vec::new();
    let mut current = path;
    let mut dir = loop {
        match Directory::open_root(current) {
            Ok(dir) => break dir,
            Err(e) if e.kind() == io::ErrorKind::NotFound => {
                missing.push(current.file_name().ok_or(e)?);
                current = current.parent().ok_or(io::ErrorKind::NotFound)?;
            }
            Err(e) => return Err(e),
        }
    };
    if let Some(profile) = external
        && !missing.is_empty()
    {
        profile.admit_log(path, None)?;
    }
    for name in missing.into_iter().rev() {
        dir = dir.ensure_directory(name)?;
    }
    Ok(dir)
}

/// Keep a bounded readback in the profile, independently of the selected log destination.
pub fn record_into(
    active: &Directory,
    live: &Path,
    target: &str,
    minimum_level: &str,
    log_path: &str,
    event: Event,
    external: Option<&crate::profile::Profile>,
) -> io::Result<()> {
    let (event_id, level, mut message) = event.fields();
    if !enabled(level, minimum_level) {
        return Ok(());
    }
    let time = now()?;
    let directory = active.ensure_directory(OsStr::new(LOG_DIR))?;
    let day = time[..10].replace('-', "");
    let category = "Worker";
    let record = Record {
        level,
        category,
        event_id,
        message: &message,
    };
    if target.eq_ignore_ascii_case("file") {
        let path = if log_path.is_empty() {
            live.join("logs")
        } else {
            PathBuf::from(log_path)
        };
        let write = || -> io::Result<()> {
            let sink = open_log_directory(&path, external)?;
            if !sink.same_directory(&directory)? {
                let mut line = Vec::new();
                record.write_file(&mut line, &time)?;
                // The shipping .NET logger already owns the unprefixed daily name here.
                let name = format!("immich-folder-watch-rust-{day}.log");
                append_line(&sink, &path, &name, &line, external)?;
            }
            Ok(())
        };
        if write().is_err() {
            message.push_str(FILE_UNAVAILABLE);
        }
    } else if system_record(target, &record).is_err() {
        message.push_str(SYSTEM_UNAVAILABLE);
    }
    let mut line = Vec::new();
    Record {
        level,
        category,
        event_id,
        message: &message,
    }
    .write_file(&mut line, &time)?;
    let name = format!("immich-folder-watch-{day}.log");
    append_line(&directory, &live.join(LOG_DIR), &name, &line, None)
}

fn date_file(name: &str) -> bool {
    name.strip_prefix("immich-folder-watch-")
        .and_then(|s| s.strip_suffix(".log"))
        .is_some_and(|s| s.len() == 8 && s.bytes().all(|c| c.is_ascii_digit()))
}

fn external_viewer(target: Value, command: &mut Command, open: bool) -> Value {
    // The viewer may outlive this query. It must never hold a controller pipe open.
    if open
        && command
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .is_err()
    {
        return json!({"target":"activity", "launchFailed":true});
    }
    target
}

fn select_viewer(doc: DecodedConfig, base: &Path, latest: Option<&str>, open: bool) -> Value {
    let logging = doc.settings().desktop_logging();
    let target = logging.target();
    #[cfg(windows)]
    if target == "eventLog"
        && !latest.is_some_and(|line| line.ends_with(SYSTEM_UNAVAILABLE))
        && open_event_log().is_ok()
    {
        return external_viewer(
            json!({"target":"eventLog"}),
            Command::new("eventvwr.exe").arg("/c:Immich Folder Watch"),
            open,
        );
    }
    if target == "file"
        && !latest.is_some_and(|line| line.ends_with(FILE_UNAVAILABLE))
        && let Ok(editable) = doc.into_editable()
        && let Ok(runtime) = editable.runtime_settings(base)
    {
        let directory = &runtime.settings().logging.log_directory;
        if let Ok(_held) = Directory::open_root(Path::new(directory)) {
            let opener = if cfg!(windows) {
                "explorer.exe"
            } else {
                "xdg-open"
            };
            return external_viewer(
                json!({"target":"file", "directory":directory}),
                Command::new(opener).arg(directory),
                open,
            );
        }
    }
    json!({"target":"activity"})
}

/// Read the saved log selection and bounded profile activity without recovering settings,
/// creating a directory or acquiring the synchronization worker's SQLite writer lease.
pub(super) fn report(profile: &super::profile::Profile, open: bool) -> super::Result<Value> {
    let active = profile.active_directory()?.directory();
    let activity = recent_in(active).ok();
    let latest = activity
        .as_ref()
        .and_then(|lines| lines.last())
        .map(String::as_str);
    let destination = if !super::editor::transaction::pending(active)?
        && let Ok((_, doc)) = ActiveConfigFile::open(active, super::profile::TEXT)
    {
        select_viewer(doc, &profile.config_base, latest, open)
    } else {
        json!({"target":"activity"})
    };
    Ok(json!({"viewer":destination, "activity":activity}))
}

/// Follow the admitted profile without opening a native viewer or a SQLite writer.
/// A closed input pipe also releases this reader if its desktop exits abruptly.
pub(super) fn follow(profile: &super::profile::Profile) -> super::Result<()> {
    let (stop, stopped) = std::sync::mpsc::channel();
    std::thread::spawn(move || {
        let _ = io::stdin().read(&mut [0u8; 1]);
        let _ = stop.send(());
    });
    let mut previous = None;
    loop {
        if profile.config_base != profile.live {
            super::legacy_import::require_current(&profile.root_directory)?;
        }
        let current = profile
            .active_directory()
            .ok()
            .and_then(|active| recent_in(active.directory()).ok());
        if previous.as_ref() != Some(&current) {
            super::emit(json!({"activity": current}))?;
            previous = Some(current);
        }
        if stopped.recv_timeout(std::time::Duration::from_secs(1))
            != Err(std::sync::mpsc::RecvTimeoutError::Timeout)
        {
            return Ok(());
        }
    }
}

/// Read the newest 120 complete activity lines in chronological order, including
/// prior UTC days. Scope and bounded reads are independent of any GUI cache.
#[cfg(test)]
fn recent(live: &Path) -> io::Result<Vec<String>> {
    recent_in(&Directory::open_root(live)?)
}

pub(super) fn recent_in(profile: &Directory) -> io::Result<Vec<String>> {
    let directory = match profile.open_directory(OsStr::new(LOG_DIR)) {
        Ok(dir) => dir,
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(Vec::new()),
        Err(e) => return Err(e),
    };
    let mut days: Vec<_> = directory
        .entries(16_384)?
        .into_iter()
        .filter(|entry| entry.kind == EntryKind::File && entry.name.to_str().is_some_and(date_file))
        .map(|entry| entry.name)
        .collect();
    days.sort_unstable();
    let mut lines = Vec::new();
    let mut remaining = HISTORY_BYTES;
    'days: for name in days.into_iter().rev() {
        let mut file = directory.open_single_link_file(&name)?;
        check_header(&mut file)?;
        let length = file.metadata()?.len();
        if length < HEADER.len() as u64 {
            return Err(io::Error::other("Activity file truncated"));
        }
        let start = length.saturating_sub(TAIL_BYTES).max(HEADER.len() as u64);
        file.seek(SeekFrom::Start(start))?;
        let mut bytes = Vec::new();
        file.take(length - start).read_to_end(&mut bytes)?;
        // The bounded read may begin halfway through a filename's UTF-8 code point.
        let bytes = if start > HEADER.len() as u64 {
            bytes
                .splitn(2, |byte| *byte == b'\n')
                .nth(1)
                .unwrap_or_default()
        } else {
            &bytes
        };
        // A concurrent append can end halfway through a UTF-8 character.
        // Decode only records that have their terminating newline.
        let end = bytes
            .iter()
            .rposition(|byte| *byte == b'\n')
            .map_or(0, |i| i + 1);
        let rows = std::str::from_utf8(&bytes[..end])
            .map_err(io::Error::other)?
            .split_inclusive('\n');
        for row in rows.rev() {
            if row.len() > remaining || lines.len() == MAX_LINES {
                break 'days;
            }
            remaining -= row.len();
            lines.push(row.trim_end_matches(['\r', '\n']).to_owned());
        }
        if lines.len() == MAX_LINES || remaining == 0 {
            break;
        }
    }
    lines.reverse();
    Ok(lines)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    #[test]
    fn realtime_history_distinguishes_a_failed_attempt_from_a_disconnected_session() {
        use ifw_http::{Error, realtime::Observation::*};
        let log = RealtimeLog::default();
        let records = [
            Attempt,
            Lost(Error::Timeout),
            Attempt,
            Lost(Error::Status(403)),
            Connected,
            Event,
            Periodic,
            Lost(Error::Transport),
            Attempt,
            NamespaceRejected,
            Stopped,
        ]
        .into_iter()
        .filter_map(|event| log.observe(event))
        .map(|entry| entry.fields())
        .collect::<Vec<_>>();
        let messages: Vec<_> = records
            .iter()
            .map(|(_, level, text)| (*level, text.as_str()))
            .collect();
        let unavailable = (
            Level::Warning,
            "Realtime connection unavailable. Periodic synchronization remains active.",
        );
        assert_eq!(
            messages,
            [
                unavailable,
                (Level::Information, "Realtime connection established."),
                (Level::Debug, "Realtime event received."),
                (Level::Information, "Realtime connection disconnected."),
                unavailable,
            ]
        );
    }

    #[test]
    fn a_peer_ending_the_subscription_warns_once_while_monitoring_continues() {
        use ifw_http::{Error, realtime::Observation::*};
        for close in [ServerDisconnected, PeerClosed] {
            let log = RealtimeLog::default();
            assert!(log.observe(Connected).is_some());
            assert!(matches!(
                log.observe(close),
                Some(super::Event::RealtimeUnavailable)
            ));
            assert!(log.observe(PeerClosed).is_none());
            assert!(log.observe(Lost(Error::Transport)).is_none());
            assert!(log.observe(Stopped).is_none());
        }
    }

    #[test]
    fn stopping_the_worker_disconnects_only_an_established_subscription() {
        use ifw_http::realtime::Observation::*;
        let log = RealtimeLog::default();
        assert!(log.observe(Attempt).is_none());
        assert!(log.observe(Stopped).is_none());
        assert!(log.observe(Connected).is_some());
        assert!(matches!(
            log.observe(Stopped),
            Some(super::Event::RealtimeDisconnected)
        ));
    }

    struct Private(std::path::PathBuf);
    impl Private {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            let path = std::env::temp_dir().join(format!(
                "ifw-activity-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            crate::profile::private_dir(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for Private {
        fn drop(&mut self) {
            std::fs::remove_dir_all(&self.0).unwrap();
        }
    }

    fn record(
        live: &Path,
        target: &str,
        minimum: &str,
        path: &str,
        event: Event,
    ) -> io::Result<()> {
        record_into(
            &Directory::open_root(live)?,
            live,
            target,
            minimum,
            path,
            event,
            None,
        )
    }

    fn viewer(doc: DecodedConfig, base: &Path, latest: Option<&str>) -> Value {
        select_viewer(doc, base, latest, false)
    }

    fn assert_file_view(view: Value, expected: &Directory) {
        let path = view["directory"].as_str().expect("file viewer directory");
        assert_eq!(view, json!({"target":"file", "directory":path}));
        // Windows may expand an 8.3 ancestor. Open the reported directory
        // without following a final reparse point and compare the live handles.
        let actual = Directory::open_root(Path::new(path)).unwrap();
        assert_eq!(
            actual.directory_identity().unwrap(),
            expected.directory_identity().unwrap(),
            "unexpected log directory: {path}"
        );
    }

    fn config(target: &str, directory: &Path) -> DecodedConfig {
        let settings = json!({"logging":{"target":target, "logDirectory":directory}});
        ifw_persistence::config_yaml::decode_with_profile(
            &serde_json::to_vec(&settings).unwrap(),
            crate::profile::TEXT,
        )
        .unwrap()
    }

    #[test]
    fn file_view_uses_the_workers_base_and_only_opens_an_existing_directory() {
        let live = Private::new();
        let imported_base = Private::new();
        for (base, selection) in [(&live.0, ""), (&imported_base.0, "chosen/../relative-logs")] {
            let view = || viewer(config("file", Path::new(selection)), base, None);
            let path = base.join(if selection.is_empty() {
                "logs"
            } else {
                "relative-logs"
            });
            assert_eq!(view()["target"], "activity");
            assert!(!path.exists());
            std::fs::create_dir(&path).unwrap();
            let expected = Directory::open_root(&path).unwrap();
            assert_file_view(view(), &expected);
            record(
                &live.0,
                "file",
                "Information",
                path.to_str().unwrap(),
                Event::SettingsSaved,
            )
            .unwrap();
            assert_file_view(view(), &expected);
            assert_file_view(viewer(config("file", &path), &live.0, None), &expected);
            // A previously populated destination can cease to accept writes.
            assert_eq!(
                viewer(config("file", &path), base, Some(FILE_UNAVAILABLE))["target"],
                "activity"
            );
        }
    }

    #[test]
    fn file_view_accepts_shipping_logs_without_reading_them_and_rejects_a_file_as_directory() {
        let p = Private::new();
        let file = p.0.join("immich-folder-watch-20000101.log");
        std::fs::write(&file, b"unrelated private text").unwrap();
        let expected = Directory::open_root(&p.0).unwrap();
        assert_file_view(viewer(config("file", &p.0), &p.0, None), &expected);
        assert_eq!(
            viewer(config("file", &file), &p.0, None)["target"],
            "activity"
        );
        assert_eq!(std::fs::read(file).unwrap(), b"unrelated private text");
    }

    #[test]
    fn external_records_coexist_with_the_shipping_daily_file_and_keep_private_history_readable() {
        let p = Private::new();
        let logs = p.0.join("logs");
        std::fs::create_dir(&logs).unwrap();
        let time = now().unwrap();
        let day = time[..10].replace('-', "");
        let name = format!("immich-folder-watch-{day}.log");
        let shipping = logs.join(&name);
        // FileLoggerProvider appends timestamped UTF-8 lines without a format header.
        let original =
            format!("{time} [Information] WorkerService: Folder monitoring started.\r\n");
        std::fs::write(&shipping, &original).unwrap();
        let held = std::fs::File::open(&shipping).unwrap();
        let original_id = FileIdentity::from_file(&held).unwrap();
        for event in [Event::SettingsSaved, Event::WatchStarted] {
            record(&p.0, "file", "Information", logs.to_str().unwrap(), event).unwrap();
        }
        let external = logs.join(format!("immich-folder-watch-rust-{day}.log"));
        let recorded = std::fs::read(external).unwrap();
        assert!(recorded.starts_with(HEADER));
        assert_eq!(
            recorded,
            std::fs::read(p.0.join(LOG_DIR).join(name)).unwrap()
        );
        let history = recent(&p.0).unwrap();
        assert_eq!(history.len(), 2);
        assert!(history[0].ends_with("Settings saved."));
        assert!(history[1].ends_with("Folder monitoring started."));
        assert_eq!(std::fs::read(&shipping).unwrap(), original.as_bytes());
        assert_eq!(
            FileIdentity::from_file(&std::fs::File::open(shipping).unwrap()).unwrap(),
            original_id
        );
    }

    #[test]
    fn occupied_external_rust_name_falls_back_to_private_activity() {
        let p = Private::new();
        let logs = p.0.join("logs");
        std::fs::create_dir(&logs).unwrap();
        let day = now().unwrap()[..10].replace('-', "");
        let name = logs.join(format!("immich-folder-watch-rust-{day}.log"));
        std::fs::write(&name, b"unrelated content").unwrap();
        let save = || {
            record(
                &p.0,
                "file",
                "Information",
                logs.to_str().unwrap(),
                Event::SettingsSaved,
            )
            .unwrap();
            assert!(
                recent(&p.0)
                    .unwrap()
                    .last()
                    .unwrap()
                    .ends_with(FILE_UNAVAILABLE)
            );
        };
        save();
        assert_eq!(std::fs::read(&name).unwrap(), b"unrelated content");
        std::fs::write(&name, HEADER).unwrap();
        let other = p.0.join("other");
        std::fs::hard_link(&name, &other).unwrap();
        save();
        assert_eq!(std::fs::read(&name).unwrap(), HEADER);
        assert_eq!(std::fs::read(other).unwrap(), HEADER);
    }

    #[test]
    fn multi_day_history_keeps_the_newest_complete_rows_within_the_controller_limit() {
        let p = Private::new();
        let dir = p.0.join(LOG_DIR);
        std::fs::create_dir(&dir).unwrap();
        for day in 1..=16 {
            let mut data = HEADER.to_vec();
            data.extend_from_slice(format!("{day} {}\n", "日本".repeat(4096)).as_bytes());
            std::fs::write(
                dir.join(format!("immich-folder-watch-202612{day:02}.log")),
                data,
            )
            .unwrap();
        }
        let lines = recent(&p.0).unwrap();
        assert!(!lines.is_empty() && lines.len() < 16);
        assert!(lines.last().unwrap().starts_with("16 "));
        assert!(lines.iter().map(|line| line.len() + 1).sum::<usize>() <= HISTORY_BYTES);
        assert!(serde_json::to_vec(&lines).unwrap().len() < 2 * 1024 * 1024);
    }

    #[test]
    fn system_view_shows_activity_for_a_failed_or_unsupported_target() {
        let p = Private::new();
        for target in ["journald", "eventLog"] {
            assert_eq!(
                viewer(
                    config(target, Path::new("")),
                    &p.0,
                    Some(SYSTEM_UNAVAILABLE)
                )["target"],
                "activity"
            );
        }
        #[cfg(windows)]
        {
            let registered = open_event_log().is_ok();
            for target in ["journald", "eventLog"] {
                assert_eq!(
                    viewer(config(target, Path::new("")), &p.0, None)["target"],
                    if registered { "eventLog" } else { "activity" }
                );
            }
        }
    }

    #[test]
    fn incomplete_multibyte_record_keeps_the_preceding_complete_line() {
        let p = Private::new();
        let directory = p.0.join(LOG_DIR);
        std::fs::create_dir(&directory).unwrap();
        let file = directory.join("immich-folder-watch-20000101.log");
        let mut bytes = HEADER.to_vec();
        bytes.extend_from_slice(b"previous\nnew \xc3");
        std::fs::write(&file, &bytes).unwrap();
        assert_eq!(recent(&p.0).unwrap(), ["previous"]);
        bytes.extend_from_slice(b"\xa4\n");
        std::fs::write(&file, &bytes).unwrap();
        assert_eq!(recent(&p.0).unwrap(), ["previous", "new ä"]);
    }

    #[test]
    fn reopened_log_discards_a_partial_unicode_prefix_and_redacts_diagnostics() {
        let p = Private::new();
        let path = p.0.join(LOG_DIR);
        std::fs::create_dir(&path).unwrap();
        let mut data = HEADER.to_vec();
        data.extend_from_slice("ä".as_bytes());
        data.extend(std::iter::repeat_n(b'x', TAIL_BYTES as usize - 5));
        data.extend_from_slice(b"\nok\n");
        std::fs::write(path.join("immich-folder-watch-20000101.log"), &data).unwrap();
        assert_eq!(recent(&p.0).unwrap(), ["ok"]);
        let detail = diagnostic("media/a\nÄ secret\u{2028}key", "secret");
        assert_eq!(detail, "media/a Ä [redacted] key");
    }

    #[test]
    fn long_transfer_fields_keep_the_filename_and_asset_in_one_filtered_record() {
        let p = Private::new();
        let path = PathBuf::from(format!("Photos/key/{}file\nÄ.jpg", "曲".repeat(9000)));
        let upload = || {
            Event::completed(
                CompletedTransfer::Uploaded {
                    path: &path,
                    album: "Album\u{2028}key",
                    asset_id: Some("immich-key"),
                },
                "key",
            )
        };
        record(&p.0, "file", "Warning", "", upload()).unwrap();
        assert!(recent(&p.0).unwrap().is_empty());
        record(&p.0, "file", "Information", "", upload()).unwrap();
        let rows = recent(&p.0).unwrap();
        assert_eq!(rows.len(), 1);
        assert!(rows[0].contains("Upload succeeded for Photos/[redacted]/"));
        assert!(rows[0].contains("..."));
        assert!(
            rows[0].ends_with("file Ä.jpg (Album: Album [redacted], AssetId: immich-[redacted]).")
        );
        assert!(!rows[0].contains("key"));
        let (_, _, missing) = Event::completed(
            CompletedTransfer::Uploaded {
                path: Path::new("one.jpg"),
                album: "",
                asset_id: None,
            },
            "",
        )
        .fields();
        assert_eq!(
            missing,
            "Upload succeeded for one.jpg (Album: , AssetId: n/a)."
        );
    }

    #[test]
    fn recent_activity_survives_reopen_filters_and_reports_a_failed_target() {
        let p = Private::new();
        assert!(recent(&p.0).unwrap().is_empty());
        record(&p.0, "file", "Error", "", Event::WatchStarted).unwrap();
        assert!(recent(&p.0).unwrap().is_empty());
        record(&p.0, "file", "Information", "", Event::SettingsSaved).unwrap();
        record(
            &p.0,
            "unavailable",
            "Warning",
            "",
            Event::ConnectionChecked { passed: false },
        )
        .unwrap();
        let lines = recent(&p.0).unwrap();
        assert_eq!(lines.len(), 2);
        assert!(lines[0].contains("[Information] Worker: Settings saved."));
        assert!(
            lines[1].contains("[Warning] Worker: Connection check failed. System log unavailable")
        );
    }

    #[test]
    fn unowned_log_and_linked_log_cannot_be_written_or_displayed() {
        let p = Private::new();
        let dir = p.0.join(LOG_DIR);
        std::fs::create_dir(&dir).unwrap();
        let chosen = dir.join(format!(
            "immich-folder-watch-{}.log",
            now().unwrap()[..10].replace('-', "")
        ));
        let other = p.0.join("other");
        std::fs::write(&other, b"unrelated content").unwrap();
        std::fs::hard_link(&other, &chosen).unwrap();
        assert!(record(&p.0, "file", "Information", "", Event::SettingsSaved).is_err());
        assert!(recent(&p.0).is_err());
        assert_eq!(std::fs::read(&other).unwrap(), b"unrelated content");
        std::fs::remove_file(&chosen).unwrap();
        std::fs::write(&chosen, b"unrecognized format").unwrap();
        assert!(record(&p.0, "file", "Information", "", Event::SettingsSaved).is_err());
        assert_eq!(std::fs::read(&chosen).unwrap(), b"unrecognized format");
    }
}
