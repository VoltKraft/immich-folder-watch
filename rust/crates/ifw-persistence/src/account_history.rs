//! Per-account completion times and read-only previews before profile initialization.
use crate::{
    SnapshotError,
    config_file::{ConfigDirectory, PrivateProfileWriter},
    pre_migration::v1_catalog,
    schema,
};
use ifw_legacy::timestamp::UtcTicks;
use rusqlite::{Connection, ErrorCode, Transaction, TransactionBehavior};
use std::fmt;

/// Errors omit account identifiers, stored values and filesystem paths.
#[derive(Debug, PartialEq, Eq)]
pub enum HistoryError {
    InvalidAccount,
    Album(crate::album_store::AlbumError),
    AlbumSession,
    Source(SnapshotError),
    InvalidTimestamp,
    RepairDecode(crate::repair_json::DecodeError),
    RepairModel(crate::repair_model::ModelError),
    RepairWrite(crate::repair_store::RepairError),
    UnresolvedMappingKey,
    MovePublication,
    AlbumOriginalMove(std::io::ErrorKind),
    AlbumOriginalMoveUncertain(std::io::ErrorKind),
    MappingReadLimit,
    MappingViewChanged,
    Busy,
    UnsafeJournal,
    UnsafeIsolation,
    TransactionActive,
    RollbackRequired,
    ReadOnly,
    Database,
}

impl fmt::Display for HistoryError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Album(error) => error.fmt(out),
            Self::AlbumSession => {
                out.write_str("album request requires its current ownership session")
            }
            Self::InvalidAccount => out.write_str("expected a nonblank account scope"),
            Self::Source(error) => error.fmt(out),
            Self::InvalidTimestamp => out.write_str("invalid stored account completion time"),
            Self::RepairDecode(error) => error.fmt(out),
            Self::RepairModel(error) => error.fmt(out),
            Self::RepairWrite(error) => error.fmt(out),
            Self::MappingReadLimit => out.write_str("mapping read exceeds its resource limit"),
            Self::MappingViewChanged => out.write_str("stored mappings changed during the scan"),
            Self::UnresolvedMappingKey => {
                out.write_str("could not establish the original file key")
            }
            Self::MovePublication => {
                out.write_str("could not verify or publish the album directory move")
            }
            Self::AlbumOriginalMove(kind) => write!(
                out,
                "could not verify or move the local album original ({kind})"
            ),
            Self::AlbumOriginalMoveUncertain(kind) => write!(
                out,
                "inspect the original name and its album recovery folder after the move ({kind})"
            ),
            Self::Busy => out.write_str("the SQLite database is busy"),
            Self::UnsafeJournal => out.write_str("sync history requires a durable file journal"),
            Self::UnsafeIsolation => out.write_str("sync history requires committed reads"),
            Self::TransactionActive => out.write_str("the connection already has a transaction"),
            Self::RollbackRequired => out.write_str("the account history needs SQLite rollback"),
            Self::ReadOnly => out.write_str("sync history is read-only"),
            Self::Database => out.write_str("SQLite sync history operation failed"),
        }
    }
}
impl std::error::Error for HistoryError {}

impl From<rusqlite::Error> for HistoryError {
    fn from(error: rusqlite::Error) -> Self {
        if error.sqlite_extended_error_code() == Some(rusqlite::ffi::SQLITE_READONLY_ROLLBACK) {
            return Self::RollbackRequired;
        }
        match error.sqlite_error_code() {
            Some(ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked) => Self::Busy,
            Some(ErrorCode::ReadOnly) => Self::ReadOnly,
            _ => Self::Database,
        }
    }
}

fn begin_view(
    db: &mut Connection,
    behavior: TransactionBehavior,
) -> Result<(Transaction<'_>, i64), HistoryError> {
    if !db.is_autocommit() {
        return Err(HistoryError::TransactionActive);
    }
    if db.query_one("PRAGMA read_uncommitted", [], |row| row.get::<_, bool>(0))? {
        return Err(HistoryError::UnsafeIsolation);
    }
    let tx = db.transaction_with_behavior(behavior)?;
    let version: i64 = tx.query_one("PRAGMA main.user_version", [], |row| row.get(0))?;
    schema::check_sqlite_build(&tx).map_err(HistoryError::Source)?;
    Ok((tx, version))
}

pub(crate) fn begin_history(
    db: &mut Connection,
    behavior: TransactionBehavior,
) -> Result<Transaction<'_>, HistoryError> {
    let (tx, version) = begin_view(db, behavior)?;
    if version != 1 {
        return Err(HistoryError::Source(SnapshotError::UnsupportedVersion(
            version,
        )));
    }
    Ok(tx)
}

fn begin<'db>(
    db: &'db mut Connection,
    account_scope: &str,
    behavior: TransactionBehavior,
) -> Result<Transaction<'db>, HistoryError> {
    if account_scope.chars().all(char::is_whitespace) {
        return Err(HistoryError::InvalidAccount);
    }
    let tx = begin_history(db, behavior)?;
    check_clock_table(&tx)?;
    Ok(tx)
}

pub(super) fn check_clock_table(tx: &Transaction<'_>) -> Result<(), HistoryError> {
    // The shipping definition gives account_scope and the clock BINARY collation.
    // Additional triggers or indexes could change other rows or reject a completion.
    let qualified: bool = tx.query_one(
        "SELECT EXISTS (
            SELECT 1 FROM main.sqlite_schema WHERE type='table' AND name='sync_account_status'
                AND replace(sql, char(13)||char(10), char(10)) || ';' = ?1
         ) AND NOT EXISTS (
            SELECT 1 FROM main.sqlite_schema WHERE tbl_name='sync_account_status' COLLATE NOCASE
                AND (type='trigger' OR (type='index' AND sql IS NOT NULL))
         ) AND NOT EXISTS (
            SELECT 1 FROM temp.sqlite_schema WHERE type='trigger' AND tbl_name='sync_account_status' COLLATE NOCASE
         )",
        [v1_catalog::ACCOUNT_STATUS],
        |row| row.get(0),
    )?;
    let application: i64 = tx.query_one("PRAGMA main.application_id", [], |row| row.get(0))?;
    if application != 0
        || !qualified
        || !schema::check_history_tables(tx).map_err(HistoryError::Source)?
    {
        return Err(HistoryError::Source(SnapshotError::UnsupportedSchema));
    }
    Ok(())
}

fn current(tx: &Transaction<'_>, scope: &str) -> Result<Option<UtcTicks>, HistoryError> {
    read_clock(
        tx,
        scope,
        "SELECT CASE WHEN typeof(last_successful_sync_utc)='text'
              AND octet_length(last_successful_sync_utc) IN (33,66)
              THEN last_successful_sync_utc END
         FROM main.sync_account_status WHERE account_scope=?1",
    )
}

fn read_clock(
    tx: &Transaction<'_>,
    scope: &str,
    query: &str,
) -> Result<Option<UtcTicks>, HistoryError> {
    let mut stmt = tx.prepare(query)?;
    let mut rows = stmt.query([scope])?;
    let Some(row) = rows.next()? else {
        return Ok(None);
    };
    let text = row
        .get_ref(0)?
        .as_str()
        .map_err(|_| HistoryError::InvalidTimestamp)?;
    UtcTicks::parse_sql(text)
        .map(Some)
        .map_err(|_| HistoryError::InvalidTimestamp)
}

// Describe runs before the watcher can back up and initialize an import.
// Save must validate the entire catalog even when there is no account.
fn editor_clock(
    db: &mut Connection,
    scope: Option<&str>,
    saving: bool,
) -> Result<Option<UtcTicks>, HistoryError> {
    if scope.is_some_and(|s| s.chars().all(char::is_whitespace)) {
        return Err(HistoryError::InvalidAccount);
    }
    let (tx, version) = begin_view(db, TransactionBehavior::Deferred)?;
    let has_clock =
        if !saving && version == 1 && tx.table_exists(Some("main"), "sync_account_status")? {
            // A passive read of an initialized clock permits unrelated tables.
            true
        } else {
            crate::pre_migration::inspect_catalog(&tx, version)
                .map_err(HistoryError::Source)?
                .has_account_status
        };
    let clock = match scope {
        None => None,
        Some(scope) if has_clock => {
            check_clock_table(&tx)?;
            current(&tx, scope)?
        }
        // Mirror the one-time initialization backfill. Exclude tombstones
        // and never infer a missing row if the account table already exists.
        Some(scope) => read_clock(
            &tx,
            scope,
            "SELECT CASE WHEN typeof(stamp)='text' AND octet_length(stamp) IN (33,66)
                         THEN stamp END
             FROM (SELECT MAX(last_synchronized_at_utc) AS stamp
                   FROM main.sync_entries WHERE account_scope=?1 AND status=0
                   GROUP BY account_scope)",
        )?,
    };
    tx.commit()?;
    Ok(clock)
}

/// Read the last completed transfer from one committed view. An account without
/// a completion returns `None`. A missing history table requires initialization.
/// The caller supplies an idle, admitted connection and its lock-wait policy.
pub fn get_last_successful_sync(
    db: &mut Connection,
    account_scope: &str,
) -> Result<Option<UtcTicks>, HistoryError> {
    let tx = begin(db, account_scope, TransactionBehavior::Deferred)?;
    let value = current(&tx, account_scope)?;
    tx.commit()?;
    Ok(value)
}

/// Read the account clock while a separate process may own the prototype worker.
/// The caller controls the private directory and has no other SQLite connection
/// to this file in this process. A closed WAL is read under the writer lease
/// without creating sidecars. An active owner can temporarily delay that read.
/// For an admitted older layout, preview the clock that initialization will produce.
pub fn read_profile_clock(
    profile: &ConfigDirectory,
    scope: &str,
) -> Result<Option<UtcTicks>, Box<dyn std::error::Error>> {
    with_profile_reader(profile, None, |db| editor_clock(db, Some(scope), false))
}

impl PrivateProfileWriter {
    /// Read the saved account clock before returning an editor response under
    /// this writer lease. The editor has closed all its SQLite connections.
    pub fn read_profile_clock(
        &self,
        scope: &str,
    ) -> Result<Option<UtcTicks>, Box<dyn std::error::Error>> {
        self.check_current()?;
        with_profile_reader(self.profile(), Some(self), |db| {
            editor_clock(db, Some(scope), false)
        })
    }

    /// Validate the complete catalog and read the proposed account's clock in
    /// one committed view before replacing settings. Keep this writer lease
    /// through publication. Preview missing history without initializing
    /// the database. A draft without an account still needs a known catalog.
    pub fn settings_save_clock(
        &self,
        scope: Option<&str>,
    ) -> Result<Option<UtcTicks>, Box<dyn std::error::Error>> {
        self.check_current()?;
        let clock = with_profile_reader(self.profile(), Some(self), |db| {
            editor_clock(db, scope, true)
        })?;
        self.check_current()?;
        Ok(clock)
    }
}

fn with_profile_reader(
    profile: &ConfigDirectory,
    owner: Option<&PrivateProfileWriter>,
    read: impl FnOnce(&mut Connection) -> Result<Option<UtcTicks>, HistoryError>,
) -> Result<Option<UtcTicks>, Box<dyn std::error::Error>> {
    use crate::initialization::{SourceJournal, stopped_wal};
    use rusqlite::OpenFlags;
    let path = profile.logical_path().join("sync-state.db");
    let journal = SourceJournal::observe_files(&path)?;
    if journal == SourceJournal::QuiescentWal {
        let acquired;
        let owner = match owner {
            Some(owner) => owner,
            None => {
                acquired = PrivateProfileWriter::acquire_selected(profile)?;
                &acquired
            }
        };
        // The stopping writer may have recorded a separation just before
        // releasing the lock. Recheck under the lease. open_immutable also
        // verifies that neither companion has appeared since observation.
        #[cfg(target_os = "linux")]
        owner.check_displaced_wal()?;
        let mut reader = stopped_wal::open_immutable(&path)?;
        let clock = read(&mut reader)?;
        owner.check_current()?;
        return Ok(clock);
    }
    #[cfg(target_os = "linux")]
    match owner {
        Some(writer) => writer.check_displaced_wal()?,
        None => profile.check_displaced_wal()?,
    }
    if journal == SourceJournal::Wal {
        crate::initialization::committed_wal::verify(profile.directory())?;
    }
    let mut reader = Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_ONLY
            | OpenFlags::SQLITE_OPEN_PRIVATE_CACHE
            | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    reader.busy_timeout(std::time::Duration::from_millis(750))?;
    reader.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON")?;
    let clock = read(&mut reader)?;
    #[cfg(target_os = "linux")]
    if owner.is_none() && journal == SourceJournal::Wal {
        drop(reader);
        profile.check_displaced_wal()?;
    }
    Ok(clock)
}

/// Record a completed transfer using the exact account scope and 100 ns UTC clock.
/// The caller supplies an initialized, admitted file-backed connection with FULL
/// or stronger synchronous mode and its chosen lock-wait policy. A malformed
/// prior timestamp prevents the write. Equal, earlier and retried completions
/// preserve the maximum and the existing physical row ID.
pub fn record_successful_sync(
    db: &mut Connection,
    account_scope: &str,
    completed: UtcTicks,
) -> Result<(), HistoryError> {
    let tx = begin(db, account_scope, TransactionBehavior::Immediate)?;
    require_durable_journal(&tx)?;
    write_completion(&tx, account_scope, completed)?;
    tx.commit()?;
    Ok(())
}

/// Update the clock in a durable writer transaction that checked the account table.
pub(super) fn write_completion(
    tx: &Transaction<'_>,
    account_scope: &str,
    completed: UtcTicks,
) -> Result<(), HistoryError> {
    // Validate even an older completion under the same writer reservation. SQL
    // MAX orders canonical UTC text chronologically and preserves row identity.
    current(tx, account_scope)?;
    tx.execute(
        "INSERT INTO main.sync_account_status(account_scope,last_successful_sync_utc) VALUES (?1,?2)
         ON CONFLICT(account_scope) DO UPDATE SET last_successful_sync_utc =
             MAX(sync_account_status.last_successful_sync_utc, excluded.last_successful_sync_utc)",
        [account_scope, &completed.format_sql()],
    )?;
    Ok(())
}

pub(crate) fn require_durable_journal(tx: &Transaction<'_>) -> Result<(), HistoryError> {
    let mode: String = tx.query_one("PRAGMA main.journal_mode", [], |r| r.get(0))?;
    let sync: i64 = tx.query_one("PRAGMA main.synchronous", [], |r| r.get(0))?;
    let file_backed: bool = tx.query_one(
        "SELECT file <> '' FROM pragma_database_list WHERE name='main'",
        [],
        |r| r.get(0),
    )?;
    if !file_backed
        || !matches!(mode.as_str(), "delete" | "truncate" | "persist" | "wal")
        || sync < 2
    {
        return Err(HistoryError::UnsafeJournal);
    }
    Ok(())
}
