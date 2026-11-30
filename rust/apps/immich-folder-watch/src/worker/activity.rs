//! Structured activity and bounded, single-line diagnostics for a selected profile.
use desktop_platform_log::{Level, Record};
use ifw_legacy::timestamp::UtcTicks;
use safe_fs::{Directory, EntryKind, FileIdentity, VerifiedFile};
use std::ffi::OsStr;
use std::fs::OpenOptions;
use std::io::{self, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

const HEADER: &[u8] = b"Immich Folder Watch prototype activity v1\n";
const LOG_DIR: &str = "activity";
const MAX_LINES: usize = 120;
const TAIL_BYTES: u64 = 64 * 1024;

pub enum Event {
    SettingsSaved,
    ConnectionChecked {
        passed: bool,
    },
    WatchStarted,
    WatchStopped,
    Realtime {
        connected: bool,
    },
    Scan {
        uploaded: usize,
        downloaded: usize,
        unchanged: usize,
        pending: usize,
        failed: usize,
    },
    OperationFailed,
    FileFailed(String),
}

impl Event {
    fn fields(self) -> (i32, Level, String) {
        match self {
            Self::SettingsSaved => (1, Level::Information, "Settings saved.".into()),
            Self::ConnectionChecked { passed: true } => {
                (2, Level::Information, "Connection check passed.".into())
            }
            Self::ConnectionChecked { passed: false } => {
                (2, Level::Warning, "Connection check failed.".into())
            }
            Self::WatchStarted => (3, Level::Information, "Folder monitoring started.".into()),
            Self::WatchStopped => (4, Level::Information, "Folder monitoring stopped.".into()),
            Self::Realtime { connected: true } => {
                (7, Level::Debug, "Realtime connection established.".into())
            }
            Self::Realtime { connected: false } => (
                7,
                Level::Information,
                "Realtime connection unavailable. Periodic synchronization remains active.".into(),
            ),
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
        }
    }
}

pub fn diagnostic(text: &str, api_key: &str) -> String {
    let redacted = if api_key.is_empty() {
        std::borrow::Cow::Borrowed(text)
    } else {
        std::borrow::Cow::Owned(text.replace(api_key, "[redacted]"))
    };
    redacted
        .chars()
        .take(8192)
        .map(|c| {
            if c.is_control() || matches!(c, '\u{2028}' | '\u{2029}') {
                ' '
            } else {
                c
            }
        })
        .collect()
}

fn enabled(level: Level, minimum: &str) -> bool {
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
        const SOURCE: &str = "Immich Folder Watch";
        return desktop_platform_log::EventLog::open(SOURCE, SOURCE)?.write(1, record);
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

fn select_file(dir: &Directory, name: &OsStr) -> io::Result<VerifiedFile> {
    if !dir.entry_present(name)? {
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

fn append_line(directory: &Directory, path: &Path, name: &str, line: &[u8]) -> io::Result<()> {
    let held = select_file(directory, OsStr::new(name))?;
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

fn open_log_directory(path: &Path) -> io::Result<Directory> {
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
    for name in missing.into_iter().rev() {
        dir = dir.ensure_directory(name)?;
    }
    Ok(dir)
}

/// Keep a bounded readback in the profile, independently of the selected log destination.
pub fn record(
    live: &Path,
    target: &str,
    minimum_level: &str,
    log_path: &str,
    event: Event,
) -> io::Result<()> {
    let (event_id, level, mut message) = event.fields();
    if !enabled(level, minimum_level) {
        return Ok(());
    }
    let time = now()?;
    let directory = Directory::open_root(live)?.ensure_directory(OsStr::new(LOG_DIR))?;
    let name = format!("immich-folder-watch-{}.log", time[..10].replace('-', ""));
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
            let sink = open_log_directory(&path)?;
            if !sink.same_directory(&directory)? {
                let mut line = Vec::new();
                record.write_file(&mut line, &time)?;
                append_line(&sink, &path, &name, &line)?;
            }
            Ok(())
        };
        if write().is_err() {
            message.push_str(" Configured log directory unavailable. Saved in this profile.");
        }
    } else if system_record(target, &record).is_err() {
        message.push_str(" System log unavailable. Saved in this profile.");
    }
    let mut line = Vec::new();
    Record {
        level,
        category,
        event_id,
        message: &message,
    }
    .write_file(&mut line, &time)?;
    append_line(&directory, &live.join(LOG_DIR), &name, &line)
}

fn date_file(name: &str) -> bool {
    name.strip_prefix("immich-folder-watch-")
        .and_then(|s| s.strip_suffix(".log"))
        .is_some_and(|s| s.len() == 8 && s.bytes().all(|c| c.is_ascii_digit()))
}

/// Read the newest 120 complete activity lines in chronological order, including
/// prior UTC days. Scope and bounded reads are independent of any GUI cache.
pub fn recent(live: &Path) -> io::Result<Vec<String>> {
    let profile = Directory::open_root(live)?;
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
    for name in days.into_iter().rev() {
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
        let rows = std::str::from_utf8(bytes)
            .map_err(io::Error::other)?
            .split_inclusive('\n');
        lines.extend(
            rows.rev()
                .filter(|s| s.ends_with('\n'))
                .take(MAX_LINES - lines.len())
                .map(|s| s.trim_end_matches(['\r', '\n']).to_owned()),
        );
        if lines.len() == MAX_LINES {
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

    struct Private(std::path::PathBuf);
    impl Private {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            let path = std::env::temp_dir().join(format!(
                "ifw-activity-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            let mut create = std::fs::DirBuilder::new();
            #[cfg(unix)]
            std::os::unix::fs::DirBuilderExt::mode(&mut create, 0o700);
            create.create(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for Private {
        fn drop(&mut self) {
            std::fs::remove_dir_all(&self.0).unwrap();
        }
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
