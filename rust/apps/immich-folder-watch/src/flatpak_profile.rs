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

pub(crate) fn validate(
    source: &Directory,
    marker: &Directory,
    record: &Value,
    yaml_name: &str,
) -> io::Result<()> {
    let digest = |v: &Value| {
        v.as_str().is_some_and(|s| {
            s.len() == 64
                && s.bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        })
    };
    if record["format"] != "ifw-flatpak-profile-v1"
        || !digest(&record["successor"])
        || !digest(&record["workerSha256"])
        || !digest(&record["predecessor"])
        || !digest(&record["generation"])
        || record["directory"] != json!(source.directory_identity()?.to_bytes())
        || record["marker"] != json!(marker.directory_identity()?.to_bytes())
        || record.get("database") != Some(&database_identity(source)?)
        || record["yaml"] != yaml_fingerprint(source, yaml_name)?
    {
        return Err(invalid());
    }
    Ok(())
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
    if marker.entry_present(OsStr::new(RETURNING))? || !marker.entry_present(OsStr::new(READY))? {
        return Ok(false);
    }
    if read_receipt(&marker, READY)? != record {
        return Err(invalid());
    }
    Ok(true)
}

pub(crate) struct Guard {
    marker: Directory,
    _lease: File,
    approved: Value,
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
        let guard = Self {
            marker,
            _lease: lease,
            approved,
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
            || self.marker.entry_present(OsStr::new(RETURNING))?
            || read_receipt(&self.marker, PREPARED)? != self.approved
            || read_receipt(&self.marker, READY)? != self.approved
        {
            return Err(invalid());
        }
        validate(source, &self.marker, &self.approved, PARKED_CONFIG)
    }

    pub(crate) fn verify_successor(&self, commit: &str, digest: &str) -> io::Result<()> {
        if self.approved["successor"] != commit || self.approved["workerSha256"] != digest {
            return Err(io::Error::other(
                "The installed Flatpak worker is not the approved successor.",
            ));
        }
        Ok(())
    }
}
