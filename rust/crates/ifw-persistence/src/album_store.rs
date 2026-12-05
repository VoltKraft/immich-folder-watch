//! Persist v1 album ownership within an existing, caller-controlled transaction.
//!
//! The writer must already own the initialized profile and its connection. This
//! module never opens a profile, admits a writer, migrates a table or commits.

use crate::{SnapshotError, schema};
use rusqlite::{Connection, ErrorCode, OptionalExtension, Transaction, ffi, params};
use std::fmt;
use std::path::{Component, Path};

/// Album identity using the stored keys for the profile's original casing mode.
/// The caller supplies the normalized source key and first-level directory key.
#[derive(Clone, Copy)]
pub struct AlbumKey<'a> {
    pub account_scope: &'a str,
    pub source_key: &'a str,
    pub directory_key: &'a str,
}

/// Errors omit profile paths, remote identifiers and SQLite diagnostic text.
#[derive(Debug, PartialEq, Eq)]
pub enum AlbumError {
    Schema(SnapshotError),
    InvalidValue(&'static str),
    Conflict,
    OwnershipChanged,
    TransactionEnded,
    Busy,
    Database,
}

impl fmt::Display for AlbumError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Schema(err) => err.fmt(f),
            Self::InvalidValue(field) => write!(f, "invalid album binding {field}"),
            Self::Conflict => f.write_str("album directory or ID is already bound"),
            Self::OwnershipChanged => f.write_str("album ownership changed during rename"),
            Self::TransactionEnded => f.write_str("album transaction has already ended"),
            Self::Busy => f.write_str("album database is busy"),
            Self::Database => f.write_str("album storage operation failed"),
        }
    }
}

impl std::error::Error for AlbumError {}

impl From<rusqlite::Error> for AlbumError {
    fn from(error: rusqlite::Error) -> Self {
        match error.sqlite_error() {
            Some(err)
                if matches!(
                    err.extended_code,
                    ffi::SQLITE_CONSTRAINT_PRIMARYKEY | ffi::SQLITE_CONSTRAINT_UNIQUE
                ) =>
            {
                Self::Conflict
            }
            Some(err)
                if matches!(
                    err.code,
                    ErrorCode::DatabaseBusy | ErrorCode::DatabaseLocked
                ) =>
            {
                Self::Busy
            }
            _ => Self::Database,
        }
    }
}

#[derive(Clone, Copy)]
enum DirectoryForm {
    Supplied,
    Projected,
    NativeLinux,
}

/// Holds an exclusive borrow of the admitted writer's transaction.
pub struct AlbumStore<'a> {
    db: &'a Connection,
    directory_form: DirectoryForm,
}

impl<'a> AlbumStore<'a> {
    /// Check the v1 ownership table in this transaction's snapshot. The caller
    /// must keep the schema stable, own the connection and never end or replace
    /// the transaction through another handle while this borrow is active.
    pub fn new(transaction: &'a mut Transaction<'_>) -> Result<Self, AlbumError> {
        let store = Self {
            db: transaction,
            directory_form: DirectoryForm::Supplied,
        };
        store.require_transaction()?;
        schema::check_sqlite_build(transaction).map_err(AlbumError::Schema)?;
        let version: i64 = transaction.query_one("PRAGMA main.user_version", [], |r| r.get(0))?;
        if version != 1 {
            return Err(AlbumError::Schema(SnapshotError::UnsupportedVersion(
                version,
            )));
        }
        if !schema::check_owned_albums(transaction).map_err(AlbumError::Schema)?
            || !has_ownership_constraints(transaction)?
        {
            return Err(AlbumError::Schema(SnapshotError::UnsupportedSchema));
        }
        Ok(store)
    }

    /// The queue has validated the supplied directory names before applying
    /// the active case table. A projected key is an opaque SQLite label.
    pub(crate) fn projected_keys(mut self, native_linux: bool) -> Self {
        self.directory_form = if native_linux {
            DirectoryForm::NativeLinux
        } else {
            DirectoryForm::Projected
        };
        self
    }

    // SQLite can roll back a transaction after a failed statement while its
    // Rust Transaction object is still alive. Never continue in autocommit mode.
    fn require_transaction(&self) -> Result<(), AlbumError> {
        if self.db.is_autocommit() {
            return Err(AlbumError::TransactionEnded);
        }
        Ok(())
    }

    /// Look up the identifier already bound to this exact account and directory.
    pub fn get(&self, key: AlbumKey<'_>) -> Result<Option<String>, AlbumError> {
        self.require_transaction()?;
        validate_key(key, self.directory_form)?;
        Ok(self.db.query_row(
            "SELECT album_id FROM main.owned_albums
             WHERE account_scope=?1 COLLATE BINARY AND source_key=?2 COLLATE BINARY AND directory_key=?3 COLLATE BINARY",
            params![key.account_scope, key.source_key, key.directory_key], |r| r.get(0),
        ).optional()?)
    }

    /// Create a binding. Both a claimed directory and a claimed album ID within
    /// this account and source produce a conflict, including an identical retry.
    pub fn save(&self, key: AlbumKey<'_>, album_id: &str) -> Result<(), AlbumError> {
        self.require_transaction()?;
        validate_key(key, self.directory_form)?;
        validate_id(album_id)?;
        self.db.execute(
            "INSERT OR ABORT INTO main.owned_albums (account_scope,source_key,directory_key,album_id)
             VALUES (?1,?2,?3,?4)",
            params![key.account_scope, key.source_key, key.directory_key, album_id],
        )?;
        Ok(())
    }

    /// An absent binding or mismatched ID leaves the database untouched.
    pub fn remove(&self, key: AlbumKey<'_>, album_id: &str) -> Result<bool, AlbumError> {
        self.require_transaction()?;
        validate_key(key, self.directory_form)?;
        let rows = self.db.execute(
            "DELETE FROM main.owned_albums
             WHERE account_scope=?1 COLLATE BINARY AND source_key=?2 COLLATE BINARY
               AND directory_key=?3 COLLATE BINARY AND album_id=?4 COLLATE BINARY",
            params![
                key.account_scope,
                key.source_key,
                key.directory_key,
                album_id
            ],
        )?;
        Ok(rows == 1)
    }

    /// Rename in place only while the original binding still owns this ID.
    pub fn rename(
        &self,
        old: AlbumKey<'_>,
        new_directory_key: &str,
        album_id: &str,
    ) -> Result<(), AlbumError> {
        self.require_transaction()?;
        validate_key(old, self.directory_form)?;
        self.directory_form.validate(new_directory_key)?;
        let rows = self.db.execute(
            "UPDATE OR ABORT main.owned_albums SET directory_key=?5
             WHERE account_scope=?1 COLLATE BINARY AND source_key=?2 COLLATE BINARY
               AND directory_key=?3 COLLATE BINARY AND album_id=?4 COLLATE BINARY",
            params![
                old.account_scope,
                old.source_key,
                old.directory_key,
                album_id,
                new_directory_key
            ],
        )?;
        if rows != 1 {
            return Err(AlbumError::OwnershipChanged);
        }
        Ok(())
    }

    /// Revoke this account's authority across all sources and return the row count.
    pub fn revoke(&self, account_scope: &str) -> Result<usize, AlbumError> {
        self.require_transaction()?;
        if account_scope.trim().is_empty() {
            return Err(AlbumError::InvalidValue("account scope"));
        }
        Ok(self.db.execute(
            "DELETE FROM main.owned_albums WHERE account_scope=?1 COLLATE BINARY",
            [account_scope],
        )?)
    }
}

fn validate_key(key: AlbumKey<'_>, form: DirectoryForm) -> Result<(), AlbumError> {
    if key.account_scope.trim().is_empty() {
        return Err(AlbumError::InvalidValue("account scope"));
    }
    if key.source_key.trim().is_empty() {
        return Err(AlbumError::InvalidValue("source key"));
    }
    form.validate(key.directory_key)
}

pub(crate) fn validate_id(album_id: &str) -> Result<(), AlbumError> {
    if album_id.trim().is_empty() {
        return Err(AlbumError::InvalidValue("ID"));
    }
    Ok(())
}

pub(crate) fn validate_directory(key: &str, native_linux: bool) -> Result<(), AlbumError> {
    if native_linux {
        DirectoryForm::NativeLinux.validate(key)
    } else {
        DirectoryForm::Supplied.validate(key)
    }
}

impl DirectoryForm {
    fn validate(self, key: &str) -> Result<(), AlbumError> {
        if key.trim().is_empty()
            || matches!(key, "." | "..")
            || key.contains('/')
            || if matches!(self, Self::NativeLinux) {
                safe_fs::validate_child(key.as_ref()).is_err()
            } else {
                key.contains('\\')
            }
            || matches!(self, Self::Supplied)
                && matches!(
                    Path::new(key).components().next(),
                    Some(Component::Prefix(_))
                )
        {
            return Err(AlbumError::InvalidValue("directory key"));
        }
        Ok(())
    }
}

fn has_ownership_constraints(db: &Connection) -> rusqlite::Result<bool> {
    // Both identities must have the shipping byte-exact uniqueness guarantees.
    // Reject triggers and foreign-key actions that could mutate other tables.
    db.query_one(
        "WITH keys AS (
             SELECT i.origin, i.partial, group_concat(x.name, ',' ORDER BY x.seqno) AS cols,
                    min(x.coll='BINARY' AND x.desc=0 AND x.cid>=0) AS binary_columns
             FROM pragma_index_list('owned_albums','main') AS i
             JOIN pragma_index_xinfo(i.name,'main') AS x ON x.key
             WHERE i.[unique] GROUP BY i.name
         )
         SELECT count(*)=2
           AND count(*) FILTER (WHERE origin='pk' AND NOT partial AND binary_columns
                                AND cols='account_scope,source_key,directory_key')=1
           AND count(*) FILTER (WHERE origin='u' AND NOT partial AND binary_columns
                                AND cols='account_scope,source_key,album_id')=1
           AND NOT EXISTS (SELECT 1 FROM main.sqlite_schema WHERE type='trigger' AND tbl_name='owned_albums' COLLATE NOCASE)
           AND NOT EXISTS (SELECT 1 FROM temp.sqlite_schema WHERE type='trigger' AND tbl_name='owned_albums' COLLATE NOCASE)
           AND NOT EXISTS (SELECT 1 FROM pragma_table_list AS t
                           JOIN pragma_foreign_key_list(t.name,'main') AS f
                           WHERE t.schema='main' AND t.type='table'
                             AND (f.[table]='owned_albums' COLLATE NOCASE OR t.name='owned_albums' COLLATE NOCASE))
         FROM keys", [], |r| r.get(0),
    )
}
