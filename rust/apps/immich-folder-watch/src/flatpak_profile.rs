//! Shared view of the host-prepared profile. The shipping desktop expects
//! config.yaml to be a regular file. During the handover its name is a
//! private directory, and the original file is parked beside it.
use safe_fs::Directory;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    fs::File,
    io::{self, Read},
    os::{fd::AsRawFd, unix::fs::MetadataExt},
};

pub(crate) use ifw_persistence::legacy_import::PARKED_FLATPAK_CONFIG as PARKED_CONFIG;
pub(crate) const CONFIG: &str = "config.yaml";
pub(crate) const PREPARED: &str = "prepared.json";
pub(crate) const READY: &str = "ready.json";
pub(crate) const RETURNING: &str = "returning.json";
pub(crate) const WRITER_UPDATE: &str = "ifw-flatpak-writer-update-v2";
const MAX_CONFIG: u64 = 16 * 1024 * 1024;

pub(crate) fn invalid() -> io::Error {
    io::Error::other(
        "The original Flatpak profile or its handover receipt changed. Keep both entries for recovery.",
    )
}

pub(crate) fn read_receipt(marker: &Directory, name: &str) -> io::Result<Value> {
    let mut held = marker.open_private_file(OsStr::new(name))?;
    let mut bytes = Vec::new();
    (&mut held).take(16_385).read_to_end(&mut bytes)?;
    if bytes.len() > 16_384 || !held.is_current_single_link()? {
        return Err(invalid());
    }
    serde_json::from_slice(&bytes).map_err(io::Error::other)
}

pub(crate) fn file_digest(mut reader: impl Read) -> io::Result<String> {
    let mut hash = Sha256::new();
    let mut buffer = [0; 65_536];
    loop {
        let n = reader.read(&mut buffer)?;
        if n == 0 {
            break;
        }
        hash.update(&buffer[..n]);
    }
    Ok(hash.finalize().iter().map(|b| format!("{b:02x}")).collect())
}

pub(crate) fn yaml_fingerprint(source: &Directory, name: &str) -> io::Result<Value> {
    let mut yaml = source.open_single_link_file(OsStr::new(name))?;
    let before = yaml.metadata()?;
    if before.len() > MAX_CONFIG || before.uid() != unsafe { libc::geteuid() } {
        return Err(invalid());
    }
    let stamp = yaml.change_stamp()?;
    let digest = file_digest((&mut yaml).take(MAX_CONFIG + 1))?;
    if yaml.metadata()?.len() != before.len()
        || yaml.change_stamp()? != stamp
        || !yaml.is_current_single_link()?
    {
        return Err(invalid());
    }
    Ok(json!({"identity":yaml.identity().to_bytes(), "sha256":digest}))
}

pub(crate) fn database_identity(source: &Directory) -> io::Result<Value> {
    let name = OsStr::new("sync-state.db");
    match source.single_link_identity(name) {
        Ok(identity) => Ok(json!(identity.to_bytes())),
        Err(e) if e.kind() == io::ErrorKind::NotFound => {
            for companion in [
                "sync-state.db-wal",
                "sync-state.db-shm",
                "sync-state.db-journal",
            ] {
                if source.entry_present(companion.as_ref())? {
                    return Err(invalid());
                }
            }
            Ok(Value::Null)
        }
        Err(e) => Err(e),
    }
}

fn is_digest(value: &Value) -> bool {
    value.as_str().is_some_and(is_hex_digest)
}

fn is_hex_digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

pub(crate) fn validate(
    source: &Directory,
    marker: &Directory,
    record: &Value,
    yaml_name: &str,
) -> io::Result<()> {
    if record["format"] != "ifw-flatpak-profile-v1"
        || !is_digest(&record["successor"])
        || !is_digest(&record["workerSha256"])
        || !is_digest(&record["predecessor"])
        || !is_digest(&record["generation"])
        || record["directory"] != json!(source.directory_identity()?.to_bytes())
        || record["marker"] != json!(marker.directory_identity()?.to_bytes())
        || record.get("database") != Some(&database_identity(source)?)
        || record["yaml"] != yaml_fingerprint(source, yaml_name)?
    {
        return Err(invalid());
    }
    Ok(())
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum WriterState {
    Original,
    Updating,
    Updated,
    Returning,
}

/// Read under the marker lease. The original installed worker refuses any
/// RETURNING entry. Keeping that name occupied prevents it from reopening
/// the same imported profile between package replacement and activation.
pub(crate) fn writer_state(
    marker: &Directory,
    original: &Value,
) -> io::Result<(WriterState, Value)> {
    if !marker.entry_present(RETURNING.as_ref())? {
        return Ok((WriterState::Original, original.clone()));
    }
    let active = read_receipt(marker, RETURNING)?;
    if active == *original {
        return Ok((WriterState::Returning, active));
    }
    if active["format"] != WRITER_UPDATE
        || active.as_object().map(|o| o.len()) != Some(8)
        || !is_digest(&active["generation"])
        || active["generation"] != original["generation"]
        || active["sourcePolicy"] != original["sourcePolicy"]
        || !active["sourcePolicy"]
            .as_str()
            .and_then(|s| s.strip_prefix("origin:"))
            .is_some_and(is_hex_digest)
        || ![
            "fromCommit",
            "fromWorkerSha256",
            "toCommit",
            "toWorkerSha256",
        ]
        .iter()
        .all(|key| is_digest(&active[key]))
        || active["fromCommit"] == active["toCommit"]
    {
        return Err(invalid());
    }
    let state = match active["state"].as_str() {
        Some("updating") => WriterState::Updating,
        Some("ready") => WriterState::Updated,
        _ => return Err(invalid()),
    };
    Ok((state, active))
}

fn pending_update() -> io::Error {
    io::Error::other(
        "The Flatpak update is unfinished. On the host, run immich-folder-watch-flatpak-upgrade --update-imported-profile --from-origin again.",
    )
}

pub(crate) fn locked_marker(
    source: &Directory,
    name: &str,
    exclusive: bool,
) -> io::Result<(Directory, File)> {
    let name = OsStr::new(name);
    let marker = source.open_private_directory(name)?;
    let path_fd = source.observe_child_directory(name)?;
    let fd = File::open(format!("/proc/self/fd/{}", path_fd.as_raw_fd()))?;
    if !marker.matches_observation(&fd)? {
        return Err(invalid());
    }
    let mode = if exclusive {
        libc::LOCK_EX
    } else {
        libc::LOCK_SH
    };
    // SAFETY: this is a live directory descriptor retained by the caller.
    if unsafe { libc::flock(fd.as_raw_fd(), mode | libc::LOCK_NB) } != 0 {
        let e = io::Error::last_os_error();
        return Err(if e.kind() == io::ErrorKind::WouldBlock {
            io::Error::new(
                e.kind(),
                "The Flatpak profile is in use. Close its editor and worker before switching.",
            )
        } else {
            e
        });
    }
    if !marker.same_directory(&source.open_private_directory(name)?)? {
        return Err(invalid());
    }
    Ok((marker, fd))
}

/// No marker at the reserved name means an ordinary shipping or fresh profile.
/// A prepared marker never grants access. Unexpected entries are preserved.
pub(crate) fn ready(source: &Directory) -> io::Result<bool> {
    if !source.entry_present(OsStr::new(PARKED_CONFIG))? {
        if source.open_directory(OsStr::new(CONFIG)).is_ok() {
            return Err(invalid());
        }
        return Ok(false);
    }
    if let Ok(marker) = source.open_private_directory(OsStr::new(PARKED_CONFIG)) {
        let record = read_receipt(&marker, PREPARED)?;
        validate(source, &marker, &record, CONFIG)?;
        return Ok(false);
    }
    let (marker, _lock) = locked_marker(source, CONFIG, false)?;
    let record = read_receipt(&marker, PREPARED)?;
    validate(source, &marker, &record, PARKED_CONFIG)?;
    if !marker.entry_present(OsStr::new(READY))? {
        return Ok(false);
    }
    if read_receipt(&marker, READY)? != record {
        return Err(invalid());
    }
    match writer_state(&marker, &record)?.0 {
        WriterState::Original | WriterState::Updated => Ok(true),
        WriterState::Returning => Ok(false),
        WriterState::Updating => Err(pending_update()),
    }
}

pub(crate) struct Guard {
    marker: Directory,
    _lease: File,
    approved: Value,
    writer: (WriterState, Value),
}

impl Guard {
    pub(crate) fn acquire(source: &Directory) -> io::Result<Self> {
        Self::acquire_with_sync(source, Directory::sync_entries)
    }

    pub(super) fn acquire_with_sync(
        source: &Directory,
        mut sync: impl FnMut(&Directory) -> io::Result<()>,
    ) -> io::Result<Self> {
        let (marker, lease) = locked_marker(source, CONFIG, false)?;
        let approved = read_receipt(&marker, READY)?;
        let writer = writer_state(&marker, &approved)?;
        match writer.0 {
            WriterState::Original | WriterState::Updated => (),
            WriterState::Updating => return Err(pending_update()),
            WriterState::Returning => return Err(invalid()),
        }
        let guard = Self {
            marker,
            _lease: lease,
            approved,
            writer,
        };
        guard.check(source)?;
        // The helper may have exited after publishing READY but before its
        // directory fsync. Make both names durable under this shared lease
        // before any writable import or watcher is admitted.
        sync(&guard.marker)?;
        sync(source)?;
        guard.check(source)?;
        Ok(guard)
    }

    pub(crate) fn check(&self, source: &Directory) -> io::Result<()> {
        if !self
            .marker
            .same_directory(&source.open_private_directory(OsStr::new(CONFIG))?)?
            || read_receipt(&self.marker, PREPARED)? != self.approved
            || read_receipt(&self.marker, READY)? != self.approved
            || writer_state(&self.marker, &self.approved)? != self.writer
        {
            return Err(invalid());
        }
        validate(source, &self.marker, &self.approved, PARKED_CONFIG)
    }

    pub(crate) fn verify_successor(&self, commit: &str, digest: &str) -> io::Result<()> {
        let record = &self.writer.1;
        let matches = match self.writer.0 {
            WriterState::Original => {
                record["successor"] == commit && record["workerSha256"] == digest
            }
            WriterState::Updated => {
                record["toCommit"] == commit && record["toWorkerSha256"] == digest
            }
            _ => false,
        };
        if !matches {
            return Err(io::Error::other(
                "The installed Flatpak worker is not the approved successor.",
            ));
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        os::unix::fs::{DirBuilderExt, OpenOptionsExt},
        time::SystemTime,
    };

    #[test]
    fn a_replacement_worker_requires_a_completed_update_for_the_same_parked_donor() {
        let stamp = SystemTime::now()
            .duration_since(SystemTime::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path =
            std::env::temp_dir().join(format!("ifw-flatpak-writer-{}-{stamp}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&path).unwrap();
        let source = Directory::open_root(&path).unwrap();
        let marker = source
            .create_private_directory_new(CONFIG.as_ref())
            .unwrap();
        fs::write(path.join(PARKED_CONFIG), b"logging: {target: file}\n").unwrap();
        let original = json!({
            "format": "ifw-flatpak-profile-v1", "generation": "1".repeat(64),
            "predecessor": "2".repeat(64), "successor": "3".repeat(64), "workerSha256": "4".repeat(64),
            "sourcePolicy": format!("origin:{}", "5".repeat(64)),
            "directory": source.directory_identity().unwrap().to_bytes(),
            "marker": marker.directory_identity().unwrap().to_bytes(),
            "yaml": yaml_fingerprint(&source, PARKED_CONFIG).unwrap(), "database": null
        });
        let write = |name, value: &Value| {
            let file = fs::OpenOptions::new()
                .create(true)
                .write(true)
                .truncate(true)
                .mode(0o600)
                .open(path.join(CONFIG).join(name))
                .unwrap();
            serde_json::to_writer(file, value).unwrap()
        };
        write(PREPARED, &original);
        write(READY, &original);
        let mut update = json!({
            "format": WRITER_UPDATE, "generation": original["generation"], "sourcePolicy": original["sourcePolicy"],
            "fromCommit": original["successor"], "fromWorkerSha256": original["workerSha256"],
            "toCommit": "6".repeat(64), "toWorkerSha256": "7".repeat(64), "state": "updating"
        });
        write(RETURNING, &update);
        assert!(
            ready(&source)
                .unwrap_err()
                .to_string()
                .contains("--update-imported-profile")
        );
        assert!(Guard::acquire(&source).is_err());
        update["state"] = json!("ready");
        write(RETURNING, &update);
        assert!(ready(&source).unwrap());
        let guard = Guard::acquire(&source).unwrap();
        assert!(
            guard
                .verify_successor(&"3".repeat(64), &"4".repeat(64))
                .is_err()
        );
        assert!(
            guard
                .verify_successor(&"6".repeat(64), &"4".repeat(64))
                .is_err()
        );
        guard
            .verify_successor(&"6".repeat(64), &"7".repeat(64))
            .unwrap();
        assert!(locked_marker(&source, CONFIG, true).is_err());
        for (field, invalid_value) in [
            ("generation", json!("9".repeat(64))),
            ("sourcePolicy", json!(format!("origin:{}", "8".repeat(64)))),
            ("fromCommit", update["toCommit"].clone()),
            ("toWorkerSha256", json!("invalid")),
            ("state", json!("unknown")),
            ("unexpectedField", json!(true)),
        ] {
            let mut changed = update.clone();
            changed[field] = invalid_value;
            write(RETURNING, &changed);
            assert!(guard.check(&source).is_err(), "{field}");
            assert!(Guard::acquire(&source).is_err(), "{field}");
        }
        write(RETURNING, &original);
        assert!(guard.check(&source).is_err());
        assert!(!ready(&source).unwrap());
        assert!(Guard::acquire(&source).is_err());
        drop(guard);
        fs::remove_dir_all(path).unwrap();
    }
}
