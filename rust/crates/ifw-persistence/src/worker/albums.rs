//! Account ownership after the initialized worker's explicit startup revocation.
use super::{
    MappingPathMode, MappingSource, Receipt, Reply, StorageHandle, SubmitError, write_result,
};
use crate::{
    account_history::{HistoryError, begin_history},
    album_store::{AlbumError, AlbumKey, AlbumStore, validate_directory, validate_id},
    config_yaml::LegacyTextProfile,
    mapping::{UPPERCASE, begin_write, casing_index, identity_fits},
    repair_identity::MAX_IDENTITY_BYTES,
    repair_model::PathMode,
};
use rusqlite::{Connection, TransactionBehavior};
use std::sync::Arc;

/// Identifies one committed revocation on one worker. Starting a new session,
/// stopping this worker, or a commit by another connection ends its authority.
#[derive(Clone, Debug)]
pub struct AlbumSession {
    generation: Arc<()>,
    revoked: usize,
    native_directories: bool,
}

impl AlbumSession {
    pub fn revoked(&self) -> usize {
        self.revoked
    }

    /// Use checked native Linux media-directory components in a case-sensitive
    /// worker. The shipping storage interface keeps its portable key contract.
    pub fn with_native_directories(mut self) -> Self {
        self.native_directories = cfg!(target_os = "linux");
        self
    }

    fn location(&self, source: MappingSource, directory: String) -> Location {
        Location {
            generation: self.generation.clone(),
            source,
            directory,
            native_directories: self.native_directories,
        }
    }
}

pub(super) struct Location {
    generation: Arc<()>,
    source: MappingSource,
    directory: String,
    native_directories: bool,
}

pub(super) enum Job {
    Begin(String, LegacyTextProfile, Reply<AlbumSession>),
    Get(Location, Reply<Option<String>>),
    Save(Location, String, Reply<()>),
    Remove(Location, String, Reply<bool>),
    Move(Location, String, String, Reply<()>),
}

impl StorageHandle {
    /// Start ownership for the approved account and globalization profile by
    /// deleting all its prior bindings in one transaction. Only call this as
    /// part of startup after excluding legacy writers. Never retry it to recover
    /// a stale session while reconciliation is running.
    pub fn try_begin_album_session(
        &self,
        account_scope: String,
        profile: LegacyTextProfile,
    ) -> Result<Receipt<AlbumSession>, SubmitError> {
        self.album_job(|reply| Job::Begin(account_scope, profile, reply))
    }

    /// Look up the exact album ID owned by this run for a first-level directory.
    pub fn try_get_owned_album(
        &self,
        session: &AlbumSession,
        source: MappingSource,
        directory: String,
    ) -> Result<Receipt<Option<String>>, SubmitError> {
        self.album_job(|reply| Job::Get(session.location(source, directory), reply))
    }

    /// Bind a directory to an opaque ID. An identical retry is a conflict.
    pub fn try_save_owned_album(
        &self,
        session: &AlbumSession,
        source: MappingSource,
        directory: String,
        id: String,
    ) -> Result<Receipt<()>, SubmitError> {
        self.album_job(|reply| Job::Save(session.location(source, directory), id, reply))
    }

    /// Remove a binding only if the supplied ID matches exactly. The receipt
    /// reports whether a row was removed.
    pub fn try_remove_owned_album(
        &self,
        session: &AlbumSession,
        source: MappingSource,
        directory: String,
        id: String,
    ) -> Result<Receipt<bool>, SubmitError> {
        self.album_job(|reply| Job::Remove(session.location(source, directory), id, reply))
    }

    /// Move the matching binding in place under the same source, preserving
    /// its row ID. Moving to its own physical key still checks ownership.
    pub fn try_move_owned_album(
        &self,
        session: &AlbumSession,
        source: MappingSource,
        old_directory: String,
        new_directory: String,
        id: String,
    ) -> Result<Receipt<()>, SubmitError> {
        self.album_job(|reply| {
            Job::Move(
                session.location(source, old_directory),
                new_directory,
                id,
                reply,
            )
        })
    }

    fn album_job<T>(&self, job: impl FnOnce(Reply<T>) -> Job) -> Result<Receipt<T>, SubmitError> {
        self.try_submit(|reply| super::Job::Albums(Box::new(job(reply))))
    }
}

// The ownership table stores only physical keys. It cannot establish a
// historical writer's original casing. Clearing the selected account under
// the same reservation as the version sample makes every later binding in
// that account attributable to this worker and its selected casing.
struct Authority {
    generation: Arc<()>,
    account: String,
    profile: LegacyTextProfile,
    version: i64,
    bounded_indexes: bool,
}

#[derive(Default)]
pub(super) struct State(Option<Authority>);

impl State {
    pub(super) fn run(&mut self, job: Job, db: &mut Connection, mode: MappingPathMode) -> bool {
        match job {
            Job::Begin(account, profile, reply) => {
                write_result(reply, self.begin(db, account, profile))
            }
            Job::Get(location, reply) => {
                let result = self.with_session(db, mode, location, |access| {
                    access.transact(false, |store, key| match store {
                        Some(store) => store.get(key).map_err(album_error),
                        None => Ok(None),
                    })
                });
                let _ = reply.try_send(result);
                false
            }
            Job::Save(location, id, reply) => write_result(
                reply,
                self.with_session(db, mode, location, |access| {
                    bounded(&id)?;
                    validate_id(&id).map_err(album_error)?;
                    access.transact(true, |store, key| {
                        let store = store.ok_or(HistoryError::MappingReadLimit)?;
                        store.save(key, &id).map_err(album_error)
                    })
                }),
            ),
            Job::Remove(location, id, reply) => write_result(
                reply,
                self.with_session(db, mode, location, |access| {
                    bounded(&id)?;
                    access.transact(true, |store, key| match store {
                        Some(store) => store.remove(key, &id).map_err(album_error),
                        None => Ok(false),
                    })
                }),
            ),
            Job::Move(location, new, id, reply) => write_result(
                reply,
                self.with_session(db, mode, location, |access| {
                    bounded(&id)?;
                    let new = access.directory_key(&new)?;
                    access.transact(true, |store, key| {
                        let store =
                            store.ok_or(HistoryError::Album(AlbumError::OwnershipChanged))?;
                        store.rename(key, &new, &id).map_err(album_error)
                    })
                }),
            ),
        }
    }

    fn begin(
        &mut self,
        db: &mut Connection,
        account: String,
        profile: LegacyTextProfile,
    ) -> Result<AlbumSession, HistoryError> {
        self.0 = None;
        let revoked = revoke(db, &account)?;
        let generation = Arc::new(());
        self.0 = Some(Authority {
            generation: generation.clone(),
            account,
            profile,
            version: revoked.version,
            bounded_indexes: revoked.bounded_indexes,
        });
        Ok(AlbumSession {
            generation,
            revoked: revoked.removed,
            native_directories: false,
        })
    }

    fn with_session<T>(
        &mut self,
        db: &mut Connection,
        mode: MappingPathMode,
        location: Location,
        operation: impl FnOnce(SessionAccess<'_>) -> Result<T, HistoryError>,
    ) -> Result<T, HistoryError> {
        let authority = self
            .0
            .as_ref()
            .filter(|active| {
                Arc::ptr_eq(&location.generation, &active.generation)
                    && location.source.account == active.account
                    && location.source.profile == active.profile
            })
            .ok_or(HistoryError::AlbumSession)?;
        let mode = match mode {
            MappingPathMode::Sensitive => PathMode::Sensitive,
            MappingPathMode::Insensitive => {
                PathMode::Insensitive(&UPPERCASE[casing_index(authority.profile)])
            }
        };
        let result = operation(SessionAccess {
            db,
            authority,
            location,
            mode,
        });
        // A refused uniqueness check, missed binding or rolled-back busy
        // commit can be retried. Drop authority after an uncertain outcome
        // or a change by an external writer; never revoke automatically.
        if matches!(
            result,
            Err(HistoryError::AlbumSession | HistoryError::Source(_) | HistoryError::Database)
        ) || !db.is_autocommit()
        {
            self.0 = None;
        }
        result
    }
}

struct SessionAccess<'a> {
    db: &'a mut Connection,
    authority: &'a Authority,
    location: Location,
    mode: PathMode<'static>,
}

impl SessionAccess<'_> {
    fn native_linux(&self) -> bool {
        self.location.native_directories && matches!(self.mode, PathMode::Sensitive)
    }

    fn directory_key(&self, name: &str) -> Result<String, HistoryError> {
        bounded(name)?;
        validate_directory(name, self.native_linux()).map_err(album_error)?;
        let key = self.mode.key(name);
        bounded(&key)?;
        Ok(key)
    }

    fn transact<T>(
        self,
        write: bool,
        operation: impl FnOnce(Option<AlbumStore<'_>>, AlbumKey<'_>) -> Result<T, HistoryError>,
    ) -> Result<T, HistoryError> {
        // Resolve logical arguments before a valid request competes for SQLite's writer lock.
        let source = self.mode.key(&self.location.source.path);
        bounded(&source)?;
        let directory = self.directory_key(&self.location.directory)?;
        let native_linux = self.native_linux();
        let key = AlbumKey {
            account_scope: &self.authority.account,
            source_key: &source,
            directory_key: &directory,
        };
        let mut tx = if write {
            begin_write(self.db)?
        } else {
            begin_history(self.db, TransactionBehavior::Deferred)?
        };
        let version: i64 = tx.query_one("PRAGMA main.data_version", [], |r| r.get(0))?;
        if self.authority.version != version {
            return Err(HistoryError::AlbumSession);
        }
        // After our revocation the account was empty. A new binding needs
        // a bounded indexed INSERT. With a wide neighbor in this version
        // the account is therefore still empty. Supply proven absence to
        // reads and guarded no-ops without making an unsafe B-tree seek.
        let store = AlbumStore::new(&mut tx).map_err(album_error)?;
        let result = operation(
            self.authority
                .bounded_indexes
                .then(|| store.projected_keys(native_linux)),
            key,
        )?;
        tx.commit()?;
        Ok(result)
    }
}

pub(super) struct Revocation {
    pub removed: usize,
    version: i64,
    bounded_indexes: bool,
}

pub(super) fn revoke(db: &mut Connection, account: &str) -> Result<Revocation, HistoryError> {
    if account.trim().is_empty() {
        return Err(HistoryError::InvalidAccount);
    }
    bounded(account)?;
    let mut tx = begin_write(db)?;
    let version = tx.query_one("PRAGMA main.data_version", [], |r| r.get(0))?;
    // Both unique indexes span all accounts. An index seek may need to
    // materialize a neighboring record, even on the initial DELETE.
    let bounded_indexes: bool = tx.query_one(
        "SELECT NOT EXISTS(SELECT 1 FROM main.owned_albums NOT INDEXED
         WHERE typeof(account_scope)<>'text' OR octet_length(account_scope)>?1
            OR typeof(source_key)<>'text' OR octet_length(source_key)>?1
            OR typeof(directory_key)<>'text' OR octet_length(directory_key)>?1
            OR typeof(album_id)<>'text' OR octet_length(album_id)>?1)",
        [MAX_IDENTITY_BYTES as i64],
        |r| r.get(0),
    )?;
    if !bounded_indexes {
        // A scope too wide to equal this bounded input is irrelevant. Even
        // checking absence must avoid reading its payload or seeking an index.
        let owns_rows: bool = tx.query_one(
            "SELECT EXISTS(SELECT 1 FROM main.owned_albums NOT INDEXED WHERE CASE
               WHEN typeof(account_scope)='text' AND octet_length(account_scope)<=?2
               THEN account_scope=?1 COLLATE BINARY ELSE 0 END)",
            rusqlite::params![account, MAX_IDENTITY_BYTES as i64],
            |r| r.get(0),
        )?;
        if owns_rows {
            return Err(HistoryError::MappingReadLimit);
        }
    }
    let store = AlbumStore::new(&mut tx).map_err(album_error)?;
    let removed = if bounded_indexes {
        store.revoke(account).map_err(album_error)?
    } else {
        0
    };
    tx.commit()?;
    Ok(Revocation {
        removed,
        version,
        bounded_indexes,
    })
}

fn album_error(error: AlbumError) -> HistoryError {
    match error {
        AlbumError::Busy => HistoryError::Busy,
        AlbumError::Schema(source) => HistoryError::Source(source),
        AlbumError::Database | AlbumError::TransactionEnded => HistoryError::Database,
        other => HistoryError::Album(other),
    }
}

fn bounded(value: &str) -> Result<(), HistoryError> {
    if identity_fits(value) {
        Ok(())
    } else {
        Err(HistoryError::MappingReadLimit)
    }
}
