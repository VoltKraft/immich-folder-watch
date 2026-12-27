//! A cleanly closed WAL profile can have only its main file. Seal that view
//! before giving SQLite permission to create the next WAL and shared index.
use super::{
    ConfigDirectory, Initialization, InitializationError, InitializationFailure, InitializedWriter,
    SourceJournal, SourceOutcome, abort, before, commit_layout, open_writer,
    require_finalized_journal, source_failure,
};
use crate::{
    backup::{self, BackupError, PinnedBackup},
    pre_migration::{ExistingLayout, inspect_catalog, inspect_existing},
    recovery::{self, RecoveryError},
    schema,
};
use rusqlite::{Connection, OpenFlags, TransactionBehavior};
use std::{fmt::Write, io::Read, path::Path};

impl SourceJournal {
    /// Classify the original database in a caller-controlled profile before
    /// opening SQLite. The caller owns the names and knows that an absent WAL
    /// was not lost or separated from its database. With no WAL pair, all
    /// SQLite connections in this process must already be closed: closing a
    /// raw main-file descriptor can release their POSIX record locks.
    pub fn detect(source: &Path) -> Result<Self, BackupError> {
        let journal = Self::observe_files(source)?;
        require_finalized_journal(source)?;
        Ok(journal)
    }

    // A separate process may be committing a rollback transaction when the
    // editor reads the clock. Let SQLite coordinate that ordinary read.
    pub(crate) fn observe_files(source: &Path) -> Result<Self, BackupError> {
        let [wal, shm, _] = backup::source_companions(source)?;
        match (wal, shm) {
            (true, true) => return Ok(Self::Wal),
            (false, false) => {}
            _ => return Err(BackupError::UnsafeJournal),
        }
        let parent = source.parent().ok_or(BackupError::UnsupportedPath)?;
        let name = source.file_name().ok_or(BackupError::UnsupportedPath)?;
        let directory = safe_fs::Directory::open_root(parent)?;
        let mut original = directory.open_single_link_file(name)?;
        let mut header = [0; 20];
        original.read_exact(&mut header)?;
        if &header[..16] != b"SQLite format 3\0" || !original.is_current_single_link()? {
            return Err(BackupError::UnsafeJournal);
        }
        match header[18..20] {
            [1, 1] => Ok(Self::Rollback),
            [2, 2] => Ok(Self::QuiescentWal),
            _ => Err(BackupError::UnsafeJournal),
        }
    }
}

pub(crate) fn open_immutable(source: &Path) -> Result<Connection, BackupError> {
    if SourceJournal::detect(source)? != SourceJournal::QuiescentWal {
        return Err(BackupError::UnsafeJournal);
    }
    // Escape the whole native filename, including URI punctuation, before
    // appending the fixed SQLite options. Windows' VFS consumes UTF-8.
    // Unix filenames can contain arbitrary non-NUL bytes.
    #[cfg(windows)]
    let filename = source
        .to_str()
        .ok_or(BackupError::UnsupportedPath)?
        .as_bytes();
    #[cfg(unix)]
    let filename = std::os::unix::ffi::OsStrExt::as_bytes(source.as_os_str());
    let mut uri = String::from("file:");
    for byte in filename {
        if *byte == 0 {
            return Err(BackupError::UnsupportedPath);
        }
        write!(uri, "%{byte:02X}").expect("writing a String");
    }
    uri.push_str("?mode=ro&immutable=1");
    let db = Connection::open_with_flags(
        uri,
        OpenFlags::SQLITE_OPEN_URI
            | OpenFlags::SQLITE_OPEN_READ_ONLY
            | OpenFlags::SQLITE_OPEN_NOFOLLOW
            | OpenFlags::SQLITE_OPEN_PRIVATE_CACHE,
    )?;
    db.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON")?;
    schema::check_sqlite_build(&db)?;
    Ok(db)
}

/// The backup had to precede the write reservation. Compare the committed
/// rows and row IDs again under that reservation before extending the schema.
pub(super) fn verify_reserved_view(
    writer: &Connection,
    saved: &Connection,
    previous: ExistingLayout,
) -> Result<(), InitializationFailure> {
    let version = writer.query_one("PRAGMA main.user_version", [], |r| r.get(0))?;
    if inspect_catalog(writer, version).map_err(InitializationFailure::Source)? != previous {
        return Err(InitializationFailure::SourceChanged);
    }
    verify_table_rows(
        writer,
        saved,
        "SELECT _rowid_, * FROM main.sync_entries ORDER BY _rowid_",
    )?;
    if previous.has_account_status {
        verify_table_rows(
            writer,
            saved,
            "SELECT _rowid_, * FROM main.sync_account_status ORDER BY _rowid_",
        )?;
    }
    if previous.has_owned_albums {
        verify_table_rows(
            writer,
            saved,
            "SELECT _rowid_, * FROM main.owned_albums ORDER BY _rowid_",
        )?;
    }
    if previous.has_timestamp_repairs {
        verify_table_rows(
            writer,
            saved,
            "SELECT _rowid_, * FROM main.sync_timestamp_repairs ORDER BY _rowid_",
        )?;
    }
    Ok(())
}

fn verify_table_rows(
    writer: &Connection,
    saved: &Connection,
    select: &'static str,
) -> Result<(), InitializationFailure> {
    let mut actual = writer.prepare(select)?;
    let mut copy = saved.prepare(select)?;
    let cols = actual.column_count();
    if cols != copy.column_count() {
        return Err(InitializationFailure::SourceChanged);
    }
    let mut actual = actual.query([])?;
    let mut copy = copy.query([])?;
    loop {
        match (actual.next()?, copy.next()?) {
            (Some(row), Some(saved_row)) => {
                for index in 0..cols {
                    if row.get_ref(index)? != saved_row.get_ref(index)? {
                        return Err(InitializationFailure::SourceChanged);
                    }
                }
            }
            (None, None) => return Ok(()),
            _ => return Err(InitializationFailure::SourceChanged),
        }
    }
}

pub(super) fn initialize(
    profile: &ConfigDirectory,
    source: &Path,
    backup_root: &Path,
    sequence: u64,
    seal: impl FnOnce(&Initialization) -> Result<(), RecoveryError>,
) -> Result<(Initialization, InitializedWriter), InitializationError> {
    let name = source
        .file_name()
        .ok_or_else(|| before(InitializationFailure::UnsafeJournal))?;
    let observe = || {
        profile
            .directory()
            .observe_child_file(name)
            .map_err(BackupError::from)
            .map_err(source_failure)
    };
    let original = observe().map_err(before)?;
    let check_identity = || {
        if observe()?.identity() != original.identity() {
            return Err(InitializationFailure::SourceChanged);
        }
        Ok(())
    };
    let db = open_immutable(source)
        .map_err(source_failure)
        .map_err(before)?;
    db.execute_batch("BEGIN DEFERRED")
        .map_err(InitializationFailure::from)
        .map_err(before)?;
    let version = db
        .query_one("PRAGMA main.user_version", [], |r| r.get(0))
        .map_err(InitializationFailure::from)
        .map_err(before)?;
    let previous = inspect_existing(&db, version)
        .map_err(InitializationFailure::Source)
        .map_err(before)?;
    let backup_path = PinnedBackup::save_view(db, backup_root, sequence)
        .map_err(InitializationFailure::Backup)
        .map_err(before)?;
    let result = Initialization {
        previous,
        backup_path,
    };
    let saved_error = |cause| InitializationError {
        cause,
        backup_path: Some(result.backup_path.clone()),
        outcome: SourceOutcome::Unchanged,
    };
    seal(&result)
        .map_err(InitializationFailure::Recovery)
        .map_err(saved_error)?;
    recovery::require_current_settings_profile(profile)
        .map_err(InitializationFailure::Profile)
        .map_err(saved_error)?;
    check_identity().map_err(saved_error)?;
    if SourceJournal::detect(source)
        .map_err(source_failure)
        .map_err(saved_error)?
        != SourceJournal::QuiescentWal
    {
        return Err(saved_error(InitializationFailure::SourceChanged));
    }
    let (saved, version) = PinnedBackup::read_view(&result.backup_path, false)
        .map_err(source_failure)
        .map_err(saved_error)?;
    if version != previous.user_version {
        return Err(saved_error(InitializationFailure::SourceChanged));
    }
    let mut writer = open_writer(source, SourceJournal::QuiescentWal).map_err(saved_error)?;
    let tx = writer
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(InitializationFailure::from)
        .map_err(saved_error)?;
    let verified = recovery::require_current_settings_profile(profile)
        .map_err(InitializationFailure::Profile)
        .and_then(|()| check_identity())
        .and_then(|()| verify_reserved_view(&tx, &saved, previous));
    if let Err(cause) = verified {
        return Err(abort(tx, cause, Some(result.backup_path)));
    }
    commit_layout(tx, &result)?;
    Ok((result, InitializedWriter::new(writer)))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture_pair() -> (Connection, Connection) {
        let fixture = include_str!("../../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
        let active = Connection::open_in_memory().unwrap();
        let saved = Connection::open_in_memory().unwrap();
        for database in [&active, &saved] {
            database.execute_batch(fixture).unwrap();
        }
        (active, saved)
    }

    #[test]
    fn detects_changes_to_each_table_after_the_original_was_saved() {
        let (mut active, saved) = fixture_pair();
        let previous = inspect_catalog(&saved, 1).unwrap();
        verify_reserved_view(&active, &saved, previous).unwrap();
        for edit in [
            "UPDATE sync_entries SET _rowid_=-_rowid_",
            "UPDATE sync_entries SET album_name=CAST(album_name AS BLOB) WHERE _rowid_=2",
            "UPDATE owned_albums SET album_id=album_id || '-changed'",
            "DELETE FROM sync_timestamp_repairs",
            "INSERT INTO owned_albums VALUES ('another-account','source','directory','another-id')",
            "UPDATE sync_account_status SET last_successful_sync_utc='2000-01-01T00:00:00.0000000+00:00'",
        ] {
            let tx = active
                .transaction_with_behavior(TransactionBehavior::Immediate)
                .unwrap();
            assert!(tx.execute(edit, []).unwrap() > 0);
            assert_eq!(
                verify_reserved_view(&tx, &saved, previous),
                Err(InitializationFailure::SourceChanged)
            );
            tx.rollback().unwrap();
        }
    }

    #[test]
    fn compares_a_version_zero_profile_with_missing_optional_tables() {
        let (active, saved) = fixture_pair();
        for change in [
            "PRAGMA main.user_version=0",
            "DROP TABLE sync_account_status",
            "DROP TABLE owned_albums",
            "DROP TABLE sync_timestamp_repairs",
        ] {
            for database in [&active, &saved] {
                database.execute_batch(change).unwrap();
            }
            let previous = inspect_catalog(&saved, 0).unwrap();
            verify_reserved_view(&active, &saved, previous).unwrap();
        }
        let previous = inspect_catalog(&saved, 0).unwrap();
        active
            .execute("DELETE FROM sync_entries WHERE _rowid_=4", [])
            .unwrap();
        assert_eq!(
            verify_reserved_view(&active, &saved, previous),
            Err(InitializationFailure::SourceChanged)
        );
    }

    #[test]
    fn rejects_a_saved_table_with_an_extra_column_even_if_matching_rows_are_empty() {
        let (active, saved) = fixture_pair();
        let previous = inspect_catalog(&saved, 1).unwrap();
        for database in [&active, &saved] {
            database.execute("DELETE FROM owned_albums", []).unwrap();
        }
        saved
            .execute("ALTER TABLE owned_albums ADD COLUMN extra TEXT", [])
            .unwrap();
        assert_eq!(
            verify_reserved_view(&active, &saved, previous),
            Err(InitializationFailure::SourceChanged)
        );
    }
}
