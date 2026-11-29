//! Durable timestamp-repair intents on an admitted, initialized v1 writer.
use crate::repair_identity::{FileKey, lookup};
use crate::repair_json::DecodeError;
use crate::repair_model::{ModelError, PathMode, ValidatedEntry, ValidatedRepair};
use crate::{SnapshotError, read_entry, schema};
use ifw_legacy::{casing::ReferenceCaseMap, timestamp::LocalClockTicks};
use rusqlite::{Connection, ErrorCode, Transaction, TransactionBehavior, params};
use std::{fmt, path::Path};

/// Supply the possible original casing tables from profile qualification.
pub enum RepairPaths<'a> {
    Sensitive,
    Insensitive(&'a [&'a ReferenceCaseMap]),
}

#[derive(Debug)]
pub enum RepairError {
    Schema(SnapshotError),
    Decode(DecodeError),
    Model(ModelError),
    UnresolvedKey,
    JournalConflict,
    MappingChanged,
    WrongIdentity,
    InvalidStoredValue,
    UnsafeJournal,
    Busy,
    Database,
}

impl fmt::Display for RepairError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Schema(e) => e.fmt(out),
            Self::Decode(e) => e.fmt(out),
            Self::Model(e) => e.fmt(out),
            Self::UnresolvedKey => out.write_str("could not establish the original file key"),
            Self::JournalConflict => out.write_str("a different timestamp repair is pending"),
            Self::MappingChanged => out.write_str("the original synchronization mapping changed"),
            Self::WrongIdentity => out.write_str("the updated mapping identifies a different file"),
            Self::InvalidStoredValue => out.write_str("invalid stored repair value"),
            Self::UnsafeJournal => {
                out.write_str("SQLite journal settings cannot protect the repair transaction")
            }
            Self::Busy => out.write_str("the SQLite writer is busy"),
            Self::Database => out.write_str("SQLite repair transaction failed"),
        }
    }
}

impl std::error::Error for RepairError {}
impl From<SnapshotError> for RepairError {
    fn from(value: SnapshotError) -> Self {
        Self::Schema(value)
    }
}
impl From<DecodeError> for RepairError {
    fn from(value: DecodeError) -> Self {
        Self::Decode(value)
    }
}
impl From<ModelError> for RepairError {
    fn from(value: ModelError) -> Self {
        Self::Model(value)
    }
}
impl From<rusqlite::Error> for RepairError {
    fn from(value: rusqlite::Error) -> Self {
        match value.sqlite_error_code() {
            Some(ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked) => Self::Busy,
            _ => Self::Database,
        }
    }
}

/// The caller owns profile admission and the base directory used by the source
/// application for relative paths. Each operation owns an IMMEDIATE transaction
/// through commit or rollback. A callback resolves offset-free stored dates for
/// the original host time zone and must be stable for the operation.
pub struct RepairStore<'a> {
    db: &'a mut Connection,
    modes: Vec<PathMode<'a>>,
    cwd: &'a Path,
}

impl<'a> RepairStore<'a> {
    pub fn new(
        db: &'a mut Connection,
        cwd: &'a Path,
        paths: RepairPaths<'a>,
    ) -> Result<Self, RepairError> {
        let modes = match paths {
            RepairPaths::Sensitive => vec![PathMode::Sensitive],
            RepairPaths::Insensitive([]) => return Err(RepairError::UnresolvedKey),
            RepairPaths::Insensitive(maps) => {
                maps.iter().map(|m| PathMode::Insensitive(m)).collect()
            }
        };
        if !cwd.is_absolute() {
            return Err(RepairError::UnresolvedKey);
        }
        Ok(Self { db, modes, cwd })
    }

    /// Persist an intent once. A retry matching the complete normalized repair
    /// leaves the original journal text and rowid intact.
    pub fn save(
        &mut self,
        repair: &ValidatedRepair,
        local_offset: impl Fn(LocalClockTicks) -> Option<i16>,
    ) -> Result<(), RepairError> {
        let tx = begin(self.db)?;
        let entry = repair.original_entry();
        let found = lookup(&tx, entry, &self.modes, self.cwd, &local_offset)?;
        match (found.key, found.pending) {
            (Some(key), Some(pending)) => check_pending(&pending, repair, &key, &self.modes)?,
            (key, None) => {
                let (source, relative) = match key {
                    Some(stored) => stored,
                    None => {
                        let key = entry.path_keys(self.modes[0]);
                        if self
                            .modes
                            .iter()
                            .skip(1)
                            .any(|mode| entry.path_keys(*mode) != key)
                        {
                            return Err(RepairError::UnresolvedKey);
                        }
                        key
                    }
                };
                if tx.execute(
                    "INSERT OR ABORT INTO main.sync_timestamp_repairs
                    (account_scope,source_key,relative_path_key,repair_json) VALUES (?1,?2,?3,?4)",
                    params![
                        entry.account_scope(),
                        source,
                        relative,
                        repair.encode_json()
                    ],
                )? != 1
                {
                    return Err(RepairError::Database);
                }
            }
            (None, Some(_)) => return Err(RepairError::UnresolvedKey),
        }
        tx.commit()?;
        Ok(())
    }

    /// Remove the matching intent. With an updated mapping, require all eleven
    /// fields of the original and write both changes together. With no update,
    /// leave the current mapping untouched. A missing intent is idempotent.
    pub fn complete(
        &mut self,
        repair: &ValidatedRepair,
        updated: Option<&ValidatedEntry>,
        local_offset: impl Fn(LocalClockTicks) -> Option<i16>,
    ) -> Result<(), RepairError> {
        let original = repair.original_entry();
        if updated
            .is_some_and(|other| !self.modes.iter().any(|m| original.same_identity(other, *m)))
        {
            return Err(RepairError::WrongIdentity);
        }
        let tx = begin(self.db)?;
        let found = lookup(&tx, original, &self.modes, self.cwd, &local_offset)?;
        if let Some(updated) = updated {
            // A different spelling must still identify the same file under
            // every possible origin of its stored key.
            let agrees = self.modes.iter().all(|m| {
                found
                    .key
                    .as_ref()
                    .is_some_and(|key| original.path_keys(*m) != *key)
                    || original.same_identity(updated, *m)
            });
            if !agrees {
                return Err(RepairError::WrongIdentity);
            }
        }
        if let Some(pending) = found.pending {
            let key = found.key.ok_or(RepairError::UnresolvedKey)?;
            check_pending(&pending, repair, &key, &self.modes)?;
            if let Some(updated) = updated {
                let current = {
                    let mut select = tx.prepare(
                        "SELECT _rowid_,* FROM main.sync_entries WHERE account_scope=?1 COLLATE BINARY
                         AND source_key=?2 COLLATE BINARY AND relative_path_key=?3 COLLATE BINARY",
                    )?;
                    let mut rows = select.query(params![original.account_scope(), key.0, key.1])?;
                    read_entry(rows.next()?.ok_or(RepairError::MappingChanged)?)?
                };
                let current = ValidatedEntry::from_stored(&current, self.cwd)?;
                if !self
                    .modes
                    .iter()
                    .any(|m| current.path_keys(*m) == key && current.equivalent(original, *m))
                {
                    return Err(RepairError::MappingChanged);
                }
                update_mapping(&tx, updated, &key)?;
            }
            if tx.execute(
                "DELETE FROM main.sync_timestamp_repairs WHERE account_scope=?1 COLLATE BINARY
                 AND source_key=?2 COLLATE BINARY AND relative_path_key=?3 COLLATE BINARY",
                params![original.account_scope(), key.0, key.1],
            )? != 1
            {
                return Err(RepairError::JournalConflict);
            }
        }
        tx.commit()?;
        Ok(())
    }
}

fn check_pending(
    stored: &ValidatedRepair,
    wanted: &ValidatedRepair,
    key: &FileKey,
    modes: &[PathMode<'_>],
) -> Result<(), RepairError> {
    if modes
        .iter()
        .any(|m| stored.original_entry().path_keys(*m) == *key && stored.equivalent(wanted, *m))
    {
        Ok(())
    } else {
        Err(RepairError::JournalConflict)
    }
}

fn update_mapping(
    tx: &Transaction<'_>,
    entry: &ValidatedEntry,
    key: &FileKey,
) -> Result<(), RepairError> {
    if tx.execute(
        "UPDATE OR ABORT main.sync_entries SET source_path=?4,relative_path=?5,asset_id=?6,
         album_name=?7,file_size=?8,last_write_time_utc=?9,direction=?10,status=?11,
         last_synchronized_at_utc=?12,tombstone_expires_at_utc=?13
         WHERE account_scope=?1 COLLATE BINARY AND source_key=?2 COLLATE BINARY
           AND relative_path_key=?3 COLLATE BINARY",
        params![
            entry.account_scope(),
            key.0,
            key.1,
            entry.source_path(),
            entry.relative_path(),
            entry.asset_id(),
            entry.album_name(),
            entry.file_size(),
            entry.last_write_time_utc().format_sql(),
            entry.direction() as i64,
            entry.status() as i64,
            entry.last_synchronized_at_utc().format_sql(),
            entry
                .tombstone_expires_at_utc()
                .map(|date| date.format_sql())
        ],
    )? != 1
    {
        return Err(RepairError::MappingChanged);
    }
    Ok(())
}

fn begin(db: &mut Connection) -> Result<Transaction<'_>, RepairError> {
    let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
    schema::check_sqlite_build(&tx)?;
    // Persist the intent before a caller acts on a file. A file-backed
    // database needs a durable commit as well as statement rollback.
    let mode: String = tx.query_one("PRAGMA main.journal_mode", [], |r| r.get(0))?;
    let safe = match mode.as_str() {
        "delete" | "truncate" | "persist" | "wal" => {
            let sync: i64 = tx.query_one("PRAGMA main.synchronous", [], |r| r.get(0))?;
            sync >= 2
        }
        "memory" => tx.query_one(
            "SELECT file='' FROM pragma_database_list WHERE name='main'",
            [],
            |r| r.get(0),
        )?,
        _ => false,
    };
    if !safe {
        return Err(RepairError::UnsafeJournal);
    }
    let version = tx.query_one("PRAGMA main.user_version", [], |r| r.get::<_, i64>(0))?;
    if version != 1 {
        return Err(SnapshotError::UnsupportedVersion(version).into());
    }
    schema::check_history_tables(&tx)?;
    if !schema::check_timestamp_repairs(&tx)? || !schema::has_repair_constraints(&tx)? {
        return Err(SnapshotError::UnsupportedSchema.into());
    }
    Ok(tx)
}
