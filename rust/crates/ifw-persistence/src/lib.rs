//! Read detached shipping v1 SQLite snapshots and persist changes on admitted writers.
//! Stored path identities are data. They grant no filesystem access.
#![forbid(unsafe_code)]

pub mod account_history;
mod album_and_repair;
pub mod album_store;
pub mod backup;
pub mod config_file;
pub mod config_validation;
pub mod config_yaml;
pub mod initialization;
pub mod legacy_import;
mod mapping;
mod mapping_read;
pub mod pre_migration;
pub mod recovery;
mod repair_identity;
pub mod repair_json;
pub mod repair_model;
pub mod repair_store;
mod schema;
mod tombstones;
pub mod worker;

pub use album_and_repair::{AlbumAndRepairTables, OwnedAlbum, TimestampRepair};
#[cfg(target_os = "linux")]
pub use mapping_read::rebind::SourceRebind;

use ifw_legacy::{EntryStatus, TransferDirection, timestamp::UtcTicks};
use rusqlite::{Connection, OpenFlags, Row};
use std::fmt;
use std::fs::{self, File};
use std::io::{ErrorKind, Read};
use std::path::Path;

/// A persisted row of `sync_entries`. Display paths and persisted keys can differ.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SyncEntry {
    pub rowid: i64,
    pub account_scope: String,
    pub source_path: String,
    pub source_key: String,
    pub relative_path: String,
    pub relative_path_key: String,
    pub asset_id: Option<String>,
    pub album_name: String,
    pub file_size: u64,
    pub last_write_time_utc: UtcTicks,
    pub direction: TransferDirection,
    pub status: EntryStatus,
    pub last_synchronized_at_utc: UtcTicks,
    pub tombstone_expires_at_utc: Option<UtcTicks>,
}

/// A persisted transfer-success summary, including its original SQLite rowid.
pub struct AccountStatus {
    pub rowid: i64,
    pub account_scope: String,
    pub last_successful_sync_utc: UtcTicks,
}

/// Errors omit filenames, SQL text and stored data.
#[derive(Debug, PartialEq, Eq)]
pub enum SnapshotError {
    Unavailable,
    NotRegularFile,
    NotStandalone,
    UnqualifiedBuild,
    UnsupportedVersion(i64),
    UnsupportedSchema,
    Database,
    InvalidValue(&'static str),
}

impl fmt::Display for SnapshotError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Unavailable => f.write_str("snapshot is unavailable"),
            Self::NotRegularFile => f.write_str("expected a regular snapshot file"),
            Self::NotStandalone => f.write_str("expected a standalone rollback-format snapshot"),
            Self::UnqualifiedBuild => f.write_str("unsupported SQLite build configuration"),
            Self::UnsupportedVersion(version) => {
                write!(f, "unsupported SQLite schema version {version}")
            }
            Self::UnsupportedSchema => f.write_str("unsupported v1 table layout"),
            Self::Database => f.write_str("could not read the SQLite snapshot"),
            Self::InvalidValue(column) => write!(f, "invalid stored value in {column}"),
        }
    }
}

impl std::error::Error for SnapshotError {}

impl From<rusqlite::Error> for SnapshotError {
    fn from(_: rusqlite::Error) -> Self {
        Self::Database
    }
}

/// One read transaction on a caller-owned, quiescent, standalone snapshot.
pub struct Snapshot {
    database: Connection,
    has_account_status: bool,
}

impl Snapshot {
    /// The caller must control the directory and keep the snapshot and its name
    /// stable until this handle is dropped. Supply the output of a finished
    /// backup. Live databases and main files copied out of WAL sets are unsuitable.
    pub fn open(path: &Path) -> Result<Self, SnapshotError> {
        // An absolute OS path also keeps SQLite's special ":memory:" and URI
        // filename spellings from changing how a caller's file is opened.
        let path = std::path::absolute(path).map_err(|_| SnapshotError::Unavailable)?;
        validate_input(&path)?;
        let flags = OpenFlags::SQLITE_OPEN_READ_ONLY
            | OpenFlags::SQLITE_OPEN_NO_MUTEX
            | OpenFlags::SQLITE_OPEN_NOFOLLOW;
        let database = Connection::open_with_flags(path, flags)?;
        schema::check_sqlite_build(&database)?;
        database.execute_batch("PRAGMA trusted_schema = OFF; PRAGMA query_only = ON; BEGIN;")?;
        let version: i64 = database.pragma_query_value(None, "user_version", |row| row.get(0))?;
        if version != 1 {
            return Err(SnapshotError::UnsupportedVersion(version));
        }
        let has_account_status = schema::check_history_tables(&database)?;
        Ok(Self {
            database,
            has_account_status,
        })
    }

    /// Historical v1 databases can predate creation and backfill of this table.
    pub fn has_account_status_table(&self) -> bool {
        self.has_account_status
    }

    /// Stream entries by signed rowid with one decoded row in memory at a time.
    /// A storage or visitor error stops the scan, after any previously visited rows.
    pub fn visit_entries<E: From<SnapshotError>>(
        &self,
        visit: impl FnMut(SyncEntry) -> Result<(), E>,
    ) -> Result<(), E> {
        self.visit(
            "SELECT _rowid_, * FROM main.sync_entries ORDER BY _rowid_",
            read_entry,
            visit,
        )
    }

    /// Stream the actual summary rows in signed rowid order. An absent table
    /// yields no rows. Use `has_account_status_table` to distinguish absence.
    pub fn visit_account_status<E: From<SnapshotError>>(
        &self,
        visit: impl FnMut(AccountStatus) -> Result<(), E>,
    ) -> Result<(), E> {
        if !self.has_account_status {
            return Ok(());
        }
        self.visit(
            "SELECT _rowid_, * FROM main.sync_account_status ORDER BY _rowid_",
            |row| {
                Ok(AccountStatus {
                    rowid: row.get(0)?,
                    account_scope: row.get("account_scope")?,
                    last_successful_sync_utc: timestamp(row, "last_successful_sync_utc")?,
                })
            },
            visit,
        )
    }

    fn visit<T, E: From<SnapshotError>>(
        &self,
        sql: &str,
        decode: fn(&Row<'_>) -> Result<T, SnapshotError>,
        mut visit: impl FnMut(T) -> Result<(), E>,
    ) -> Result<(), E> {
        let mut statement = self.database.prepare(sql).map_err(SnapshotError::from)?;
        let mut rows = statement.query([]).map_err(SnapshotError::from)?;
        while let Some(row) = rows.next().map_err(SnapshotError::from)? {
            visit(decode(row)?)?;
        }
        Ok(())
    }
}

fn validate_input(path: &Path) -> Result<(), SnapshotError> {
    let meta = fs::symlink_metadata(path).map_err(|_| SnapshotError::Unavailable)?;
    if !meta.is_file() {
        return Err(SnapshotError::NotRegularFile);
    }
    for suffix in ["-wal", "-shm", "-journal"] {
        let mut sidecar = path.as_os_str().to_owned();
        sidecar.push(suffix);
        match fs::symlink_metadata(sidecar) {
            Ok(_) => return Err(SnapshotError::NotStandalone),
            Err(error) if error.kind() == ErrorKind::NotFound => (),
            Err(_) => return Err(SnapshotError::Unavailable),
        }
    }
    let mut header = [0; 20];
    File::open(path)
        .map_err(|_| SnapshotError::Unavailable)?
        .read_exact(&mut header)
        .map_err(|_| SnapshotError::NotStandalone)?;
    if &header[..16] != b"SQLite format 3\0" || header[18..20] != [1, 1] {
        return Err(SnapshotError::NotStandalone);
    }
    Ok(())
}

fn timestamp(row: &Row<'_>, column: &'static str) -> Result<UtcTicks, SnapshotError> {
    let value: String = row.get(column)?;
    UtcTicks::parse_sql(&value).map_err(|_| SnapshotError::InvalidValue(column))
}

fn read_entry(row: &Row<'_>) -> Result<SyncEntry, SnapshotError> {
    let direction = TransferDirection::try_from(row.get::<_, i64>("direction")?)
        .map_err(|_| SnapshotError::InvalidValue("direction"))?;
    let status = EntryStatus::try_from(row.get::<_, i64>("status")?)
        .map_err(|_| SnapshotError::InvalidValue("status"))?;
    let expiry = row.get::<_, Option<String>>("tombstone_expires_at_utc")?;
    let tombstone_expires_at_utc = expiry
        .as_deref()
        .map(UtcTicks::parse_sql)
        .transpose()
        .map_err(|_| SnapshotError::InvalidValue("tombstone_expires_at_utc"))?;
    if (status == EntryStatus::Tombstone) != tombstone_expires_at_utc.is_some() {
        return Err(SnapshotError::InvalidValue("tombstone_expires_at_utc"));
    }
    Ok(SyncEntry {
        rowid: row.get(0)?,
        account_scope: row.get("account_scope")?,
        source_path: row.get("source_path")?,
        source_key: row.get("source_key")?,
        relative_path: row.get("relative_path")?,
        relative_path_key: row.get("relative_path_key")?,
        asset_id: row.get("asset_id")?,
        album_name: row.get("album_name")?,
        file_size: u64::try_from(row.get::<_, i64>("file_size")?)
            .map_err(|_| SnapshotError::InvalidValue("file_size"))?,
        last_write_time_utc: timestamp(row, "last_write_time_utc")?,
        direction,
        status,
        last_synchronized_at_utc: timestamp(row, "last_synchronized_at_utc")?,
        tombstone_expires_at_utc,
    })
}
