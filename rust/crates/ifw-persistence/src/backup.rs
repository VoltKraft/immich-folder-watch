//! Capture a known SQLite v1 database from one pinned read transaction.
use crate::{SnapshotError, schema, validate_input};
use rusqlite::{
    Connection, ErrorCode, OpenFlags,
    backup::{Backup, StepResult},
};
use std::fmt;
use std::fs::{self, File, OpenOptions};
use std::io;
use std::path::{Path, PathBuf};
use std::time::Duration;

#[derive(Debug, PartialEq, Eq)]
pub enum BackupError {
    Source(SnapshotError),
    UnsupportedPath,
    UnsafeJournal,
    PrivateRootRequired,
    Collision,
    Busy,
    Database,
    Io,
    CleanupIncomplete,
    PublicationUncertain,
}

impl fmt::Display for BackupError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Source(error) => error.fmt(f),
            Self::UnsupportedPath => f.write_str("expected an ordinary absolute database path"),
            Self::UnsafeJournal => f.write_str("the database journal requires inspection"),
            Self::PrivateRootRequired => f.write_str("expected a stable private backup directory"),
            Self::Collision => f.write_str("backup destination already exists"),
            Self::Busy => f.write_str("SQLite backup was busy"),
            Self::Database => f.write_str("SQLite backup failed"),
            Self::Io => f.write_str("could not access backup files"),
            Self::CleanupIncomplete => f.write_str("private backup staging requires inspection"),
            Self::PublicationUncertain => f.write_str("backup publication requires inspection"),
        }
    }
}

impl std::error::Error for BackupError {}

impl From<SnapshotError> for BackupError {
    fn from(e: SnapshotError) -> Self {
        Self::Source(e)
    }
}

impl From<rusqlite::Error> for BackupError {
    fn from(e: rusqlite::Error) -> Self {
        match e.sqlite_error_code() {
            Some(ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked) => Self::Busy,
            _ => Self::Database,
        }
    }
}

impl From<io::Error> for BackupError {
    fn from(_: io::Error) -> Self {
        Self::Io
    }
}

const READER_FLAGS: OpenFlags = OpenFlags::SQLITE_OPEN_READ_ONLY
    .union(OpenFlags::SQLITE_OPEN_NOFOLLOW)
    .union(OpenFlags::SQLITE_OPEN_PRIVATE_CACHE);

pub(super) fn ordinary_path(path: &Path) -> Result<&Path, BackupError> {
    if !path.is_absolute() {
        return Err(BackupError::UnsupportedPath);
    }
    #[cfg(windows)]
    {
        use std::path::{Component, Prefix};
        if !matches!(path.components().next(), Some(Component::Prefix(prefix)) if matches!(prefix.kind(), Prefix::Disk(_) | Prefix::UNC(_, _)))
        {
            return Err(BackupError::UnsupportedPath);
        }
        for component in path.components() {
            if let Component::Normal(name) = component {
                let text = name.to_str().ok_or(BackupError::UnsupportedPath)?;
                if text.contains(':') || text.ends_with(['.', ' ']) {
                    return Err(BackupError::UnsupportedPath);
                }
            }
        }
    }
    Ok(path)
}

fn regular(meta: &fs::Metadata) -> bool {
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if meta.nlink() != 1 {
            return false;
        }
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if meta.file_attributes() & 0x400 != 0 {
            return false;
        }
    }
    meta.is_file()
}

pub(super) fn generation_name(sequence: u64) -> String {
    format!("ifw-backup-{sequence:016x}")
}

pub(super) fn reserve_directory(path: &Path) -> io::Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new().mode(0o700).create(path)
    }
    #[cfg(windows)]
    {
        fs::create_dir(path)
    }
}

pub(super) fn sidecar(path: &Path, suffix: &str) -> PathBuf {
    let mut name = path.as_os_str().to_owned();
    name.push(suffix);
    name.into()
}

fn vacant(path: &Path) -> Result<(), BackupError> {
    match fs::symlink_metadata(path) {
        Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(()),
        // The operation already owns a reservation. Unexpected content or
        // failure to inspect it requires reconciliation without deleting it.
        _ => Err(BackupError::CleanupIncomplete),
    }
}

pub(super) fn source_companions(path: &Path) -> Result<[bool; 3], BackupError> {
    ordinary_path(path)?;
    let meta = fs::symlink_metadata(path).map_err(|_| SnapshotError::Unavailable)?;
    if !regular(&meta) {
        return Err(SnapshotError::NotRegularFile.into());
    }
    // Raw open/read/close on the main database would release other SQLite
    // connections' POSIX byte-range locks in this process. Inspect names only.
    let mut companions = [false; 3];
    for (present, suffix) in companions.iter_mut().zip(["-wal", "-shm", "-journal"]) {
        match fs::symlink_metadata(sidecar(path, suffix)) {
            Ok(meta) if !regular(&meta) => return Err(SnapshotError::NotRegularFile.into()),
            Ok(_) => *present = true,
            Err(e) if e.kind() == io::ErrorKind::NotFound => (),
            Err(e) => return Err(e.into()),
        }
    }
    Ok(companions)
}

pub(super) fn check_source_files(path: &Path, need_wal: bool) -> Result<(), BackupError> {
    let [wal, shm, _] = source_companions(path)?;
    if wal != need_wal || shm != need_wal {
        return Err(SnapshotError::Unavailable.into());
    }
    Ok(())
}

/// A private-cache, read-only view of a v1 database. The caller admits the
/// source profile and keeps its directory, database names and current journal
/// mode stable. Writers may commit through their own connections. Keep this
/// lease short: an open WAL reader delays reclamation of older frames.
pub struct PinnedBackup {
    source: Connection,
}

impl PinnedBackup {
    /// Pin a live WAL source with its ordinary WAL and SHM already present.
    /// The issuing profile owns the database names, including their aliases.
    /// Windows admission must establish single-link provenance of these files.
    pub fn open(source: &Path) -> Result<Self, BackupError> {
        Self::pin(source, true)
    }

    /// Pin a database whose live owner has established rollback-journal mode.
    /// Do not select this mode from the absence of WAL companions alone: a
    /// stopped WAL database can lack both files and requires separate admission.
    pub fn open_rollback(source: &Path) -> Result<Self, BackupError> {
        Self::pin(source, false)
    }

    pub(super) fn read_view(
        source: &Path,
        need_wal: bool,
    ) -> Result<(Connection, i64), BackupError> {
        check_source_files(source, need_wal)?;
        let source = Connection::open_with_flags(source, READER_FLAGS)?;
        source.busy_timeout(Duration::from_millis(100))?;
        source.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON; BEGIN DEFERRED")?;
        // The first actual read fixes the snapshot, including committed WAL frames.
        let version = source.query_one("PRAGMA main.user_version", [], |r| r.get::<_, i64>(0))?;
        schema::check_sqlite_build(&source)?;
        let mode: String = source.query_one("PRAGMA main.journal_mode", [], |r| r.get(0))?;
        if (mode == "wal") != need_wal {
            return Err(SnapshotError::Unavailable.into());
        }
        Ok((source, version))
    }

    pub(super) fn from_read_view(source: Connection) -> Self {
        Self { source }
    }

    fn pin(source: &Path, need_wal: bool) -> Result<Self, BackupError> {
        let (source, version) = Self::read_view(source, need_wal)?;
        if version != 1 {
            return Err(SnapshotError::UnsupportedVersion(version).into());
        }
        schema::check_history_tables(&source)?;
        schema::check_owned_albums(&source)?;
        schema::check_timestamp_repairs(&source)?;
        Ok(Self { source })
    }

    /// Reserve a new sequence in an existing, caller-controlled backup root.
    /// The caller keeps its path and ancestors stable and grants no other writer
    /// access to the reserved directory. Windows requires an owner-protected
    /// inherited ACL. A volume must support same-directory hard links.
    ///
    /// A successful return names the closed, standalone backup. File contents
    /// are flushed before publication; Linux also flushes both directories.
    /// An interrupted reservation remains occupied for separate inspection.
    /// A partial file beside the final name can be a second link to the same
    /// database; a recovery reader must reconcile it before using the backup.
    pub fn save(self, private_backup_root: &Path, sequence: u64) -> Result<PathBuf, BackupError> {
        Self::save_view(self.source, private_backup_root, sequence)
    }

    /// Copy a source whose read transaction already fixed the committed view.
    pub(super) fn save_view(
        source: impl std::borrow::Borrow<Connection>,
        private_backup_root: &Path,
        sequence: u64,
    ) -> Result<PathBuf, BackupError> {
        let root = ordinary_path(private_backup_root)?;
        let meta = fs::symlink_metadata(root)?;
        if !meta.is_dir() {
            return Err(BackupError::PrivateRootRequired);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if meta.permissions().mode() & 0o077 != 0 {
                return Err(BackupError::PrivateRootRequired);
            }
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if meta.file_attributes() & 0x400 != 0 {
                return Err(BackupError::PrivateRootRequired);
            }
        }
        let dir = root.join(generation_name(sequence));
        reserve_directory(&dir).map_err(|e| {
            if e.kind() == io::ErrorKind::AlreadyExists {
                BackupError::Collision
            } else {
                e.into()
            }
        })?;
        let staged = dir.join("snapshot.partial");
        let final_path = dir.join("snapshot.db");
        for name in [&staged, &final_path] {
            for suffix in ["-journal", "-wal", "-shm"] {
                vacant(&sidecar(name, suffix))?;
            }
            vacant(name)?;
        }
        let mut opts = OpenOptions::new();
        opts.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let held = match opts.open(&staged) {
            Ok(file) => file,
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {
                return Err(BackupError::CleanupIncomplete);
            }
            Err(e) => {
                fs::remove_dir(&dir).map_err(|_| BackupError::CleanupIncomplete)?;
                return Err(e.into());
            }
        };
        if let Err(error) = Self::copy(source, &staged, held) {
            discard(&dir, &staged).map_err(|_| BackupError::CleanupIncomplete)?;
            return Err(error);
        }

        // Publish without replacing any later arrival. From submission onward,
        // ambiguous I/O and cleanup outcomes leave the reservation for inspection.
        for suffix in ["-journal", "-wal", "-shm"] {
            vacant(&sidecar(&final_path, suffix))?;
        }
        fs::hard_link(&staged, &final_path).map_err(|error| {
            if error.kind() == io::ErrorKind::AlreadyExists {
                BackupError::CleanupIncomplete
            } else {
                BackupError::PublicationUncertain
            }
        })?;
        fs::remove_file(&staged).map_err(|_| BackupError::PublicationUncertain)?;
        #[cfg(unix)]
        for directory in [dir.as_path(), root] {
            File::open(directory)
                .and_then(|f| f.sync_all())
                .map_err(|_| BackupError::PublicationUncertain)?;
        }
        Ok(final_path)
    }

    fn copy(
        source: impl std::borrow::Borrow<Connection>,
        staged: &Path,
        held: File,
    ) -> Result<(), BackupError> {
        let flags = OpenFlags::SQLITE_OPEN_READ_WRITE
            | OpenFlags::SQLITE_OPEN_NOFOLLOW
            | OpenFlags::SQLITE_OPEN_PRIVATE_CACHE;
        let mut dest = Connection::open_with_flags(staged, flags)?;
        dest.busy_timeout(Duration::ZERO)?;
        dest.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL")?;
        {
            let copying = Backup::new(source.borrow(), &mut dest)?;
            // Other writers use independent connections; the source snapshot
            // is fixed. Bound lock retries instead of holding the read lease indefinitely.
            let mut retries = 0;
            loop {
                match copying.step(128)? {
                    StepResult::Done => break,
                    StepResult::More => (),
                    StepResult::Busy | StepResult::Locked if retries < 5 => {
                        retries += 1;
                        std::thread::sleep(Duration::from_millis(10));
                    }
                    StepResult::Busy | StepResult::Locked => return Err(BackupError::Busy),
                    _ => return Err(BackupError::Database),
                }
            }
        }
        drop(source);
        let mode: String = dest.query_one("PRAGMA main.journal_mode=DELETE", [], |r| r.get(0))?;
        let integrity: String = dest.query_one("PRAGMA main.integrity_check", [], |r| r.get(0))?;
        if mode != "delete" || integrity != "ok" {
            return Err(BackupError::Database);
        }
        dest.close().map_err(|(_, e)| e)?;
        validate_input(staged)?;
        held.sync_all()?;
        Ok(())
    }
}

fn discard(dir: &Path, staged: &Path) -> io::Result<()> {
    // Only the reservation and its own SQLite staging names belong to this operation.
    for path in [
        sidecar(staged, "-journal"),
        sidecar(staged, "-shm"),
        sidecar(staged, "-wal"),
        staged.to_owned(),
    ] {
        match fs::remove_file(path) {
            Ok(()) => (),
            Err(e) if e.kind() == io::ErrorKind::NotFound => (),
            Err(e) => return Err(e),
        }
    }
    fs::remove_dir(dir)
}
