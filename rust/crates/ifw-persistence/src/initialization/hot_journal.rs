//! Recover a private, single-database transaction with SQLite's own pager.
//! Foreign profiles and read-only callers do not enter this path.
use super::{
    Initialization, InitializationError, InitializationFailure, InitializedWriter,
    PrivateProfileWriter, SourceJournal, SourceOutcome, abort, before, commit_layout, open_writer,
    source_failure,
    stopped_wal::verify_reserved_view,
    unfinished_journal::{
        Interrupted, JOURNAL, MAIN, page_checksum, valid_size, verify_unpublished_records,
    },
};
use crate::{
    backup::{self, BackupError, PinnedBackup},
    pre_migration::{ExistingLayout, inspect_existing},
    recovery::{self, RecoveryError, RecoveryFile},
};
use rusqlite::{Connection, OpenFlags, TransactionBehavior};
use safe_fs::{Directory, FileIdentity};
use std::{
    collections::HashSet,
    ffi::OsStr,
    io::{self, Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    time::Duration,
};

pub(super) const MAGIC: [u8; 8] = [0xd9, 0xd5, 0x05, 0xf9, 0x20, 0xa1, 0x63, 0xd7];

/// Validate before supplying either family to a writable SQLite connection.
/// The pager can silently stop at a bad checksum. Reject any ambiguous tail
/// or super-journal footer before the pager can consult another filename.
pub(super) fn verify_records(
    db: &mut (impl Read + Seek),
    db_len: u64,
    log: &mut (impl Read + Seek),
    log_len: u64,
) -> Result<(), BackupError> {
    let bad = BackupError::UnsafeJournal;
    let mut tail = [0; 8];
    log.seek(SeekFrom::End(-8))?;
    log.read_exact(&mut tail)?;
    if tail == MAGIC {
        return Err(bad);
    }
    let mut db_header = [0; 20];
    db.read_exact(&mut db_header)?;
    let encoded = u16::from_be_bytes([db_header[16], db_header[17]]);
    let page_size = if encoded == 1 {
        65536
    } else {
        u32::from(encoded)
    };
    if &db_header[..16] != b"SQLite format 3\0"
        || db_header[18..] != [1, 1]
        || !valid_size(page_size)
    {
        return Err(bad);
    }
    let mut page = vec![0; page_size as usize];
    let mut seen = HashSet::new();
    let mut geometry = None;
    let mut offset = 0;
    let full_pages = db_len / u64::from(page_size);
    let mut restored_tail_pages = 0;
    loop {
        log.seek(SeekFrom::Start(offset))?;
        let mut header = [0; 28];
        log.read_exact(&mut header)?;
        let word = |at| u32::from_be_bytes(header[at..at + 4].try_into().unwrap());
        let count = word(8);
        let salt = word(12);
        let pages = word(16);
        let sector = word(20);
        if !valid_size(sector)
            || word(24) != page_size
            || pages == 0
            || geometry.get_or_insert((sector, pages)) != &(sector, pages)
        {
            return Err(bad);
        }
        let start = offset
            .checked_add(u64::from(sector))
            .ok_or(BackupError::UnsafeJournal)?;
        let available = log_len
            .checked_sub(start)
            .ok_or(BackupError::UnsafeJournal)?;
        log.seek(SeekFrom::Start(start))?;
        if offset != 0 && header[..12] == [0; 12] {
            verify_unpublished_records(db, log, available, pages, page_size, salt)?;
            break;
        }
        let records = u64::from(count) * u64::from(page_size + 8);
        if header[..8] != MAGIC
            || count == 0
            || count == u32::MAX
            || count > pages
            || records > available
        {
            return Err(bad);
        }
        for _ in 0..count {
            let mut field = [0; 4];
            log.read_exact(&mut field)?;
            let number = u32::from_be_bytes(field);
            // SQLite reserves the page containing PENDING_BYTE and stops playback at that marker.
            if number == 0
                || number > pages
                || number == 0x4000_0000 / page_size + 1
                || !seen.insert(number)
            {
                return Err(bad);
            }
            if u64::from(number) > full_pages {
                restored_tail_pages += 1;
            }
            log.read_exact(&mut page)?;
            log.read_exact(&mut field)?;
            if u32::from_be_bytes(field) != page_checksum(&page, salt) {
                return Err(bad);
            }
        }
        let end = start + records;
        if end == log_len {
            break;
        }
        offset = end
            .checked_next_multiple_of(u64::from(sector))
            .ok_or(BackupError::UnsafeJournal)?;
        if offset >= log_len {
            return Err(bad);
        }
    }
    let (_, original_pages) = geometry.unwrap();
    if u64::from(original_pages).saturating_sub(full_pages) != restored_tail_pages {
        return Err(bad);
    }
    Ok(())
}

fn require_hot_reader(source: &Path) -> Result<(), InitializationFailure> {
    let flags = OpenFlags::SQLITE_OPEN_READ_ONLY
        | OpenFlags::SQLITE_OPEN_NOFOLLOW
        | OpenFlags::SQLITE_OPEN_PRIVATE_CACHE;
    let db = Connection::open_with_flags(source, flags)?;
    db.busy_timeout(Duration::ZERO)?;
    db.execute_batch("PRAGMA trusted_schema=OFF")?;
    // This first pager read distinguishes a hot journal from a live writer
    // holding RESERVED (read succeeds) or EXCLUSIVE (read is busy).
    match db.query_one("PRAGMA main.user_version", [], |row| row.get::<_, i64>(0)) {
        Err(err)
            if err.sqlite_extended_error_code()
                == Some(rusqlite::ffi::SQLITE_READONLY_ROLLBACK) =>
        {
            Ok(())
        }
        Ok(_) => Err(InitializationFailure::Busy),
        Err(err) => Err(err.into()),
    }
}

const STAGED_MAIN: &str = "snapshot.partial";
const STAGED_JOURNAL: &str = "snapshot.partial-journal";

/// A new directory in the caller-controlled private backup root. Track the
/// identities we create so an ordinary copy failure can release its disk space.
struct Workspace {
    directory: Directory,
    path: PathBuf,
    created: Vec<(&'static str, FileIdentity)>,
}

impl Workspace {
    fn new(parent: &Directory, root: &Path, name: &str) -> Result<Self, InitializationFailure> {
        let directory = parent
            .create_private_directory_new(OsStr::new(name))
            .map_err(|error| {
                if error.kind() == io::ErrorKind::AlreadyExists {
                    InitializationFailure::Backup(BackupError::Collision)
                } else {
                    InitializationFailure::Recovery(RecoveryError::Io)
                }
            })?;
        Ok(Self {
            directory,
            path: root.join(name),
            created: Vec::new(),
        })
    }

    fn copy_member(
        &mut self,
        from: &Directory,
        source: &str,
        destination: &'static str,
    ) -> Result<RecoveryFile, RecoveryError> {
        let mut original = from.open_single_link_file(OsStr::new(source))?;
        let mut output = self
            .directory
            .create_private_file_noreplace(OsStr::new(destination))?;
        let identity = FileIdentity::from_file(&output)?;
        self.created.push((destination, identity));
        let data = recovery::transfer(&mut original, &mut output)?;
        output.sync_all()?;
        drop(output);
        let mut copy = self
            .directory
            .open_single_link_file(OsStr::new(destination))?;
        if copy.identity() != identity || recovery::transfer(&mut copy, io::sink())? != data {
            return Err(RecoveryError::ContentMismatch);
        }
        Ok(data)
    }

    fn remove_members(&self) -> io::Result<()> {
        if !self
            .directory
            .same_directory(&Directory::open_root(&self.path)?)?
        {
            return Err(io::ErrorKind::InvalidData.into());
        }
        for &(name, identity) in &self.created {
            let file = match self.directory.open_single_link_file(OsStr::new(name)) {
                Ok(file) => file,
                Err(err) if err.kind() == io::ErrorKind::NotFound => continue,
                Err(err) => return Err(err),
            };
            if file.identity() != identity {
                return Err(io::ErrorKind::InvalidData.into());
            }
            // These are our own files in a freshly reserved, stable private
            // namespace. Release space even if no blocks remain for a directory.
            #[cfg(target_os = "linux")]
            std::fs::remove_file(self.path.join(name))?;
            #[cfg(windows)]
            file.delete_current()?;
        }
        Ok(())
    }

    fn remove_directory(self) -> io::Result<()> {
        drop(self.directory);
        std::fs::remove_dir(self.path)
    }

    fn discard_unsealed(
        mut self,
        snapshot: safe_fs::VerifiedFile,
        members: Vec<(&'static str, std::fs::File)>,
    ) -> io::Result<()> {
        self.created.clear();
        self.created.push(("snapshot.db", snapshot.identity()));
        for (name, witness) in &members {
            self.created.push((name, FileIdentity::from_file(witness)?));
        }
        // Check the whole inventory before touching even the first file. Any
        // unexpected name, including a manifest, preserves the entire workspace.
        let entries = self.directory.entries(self.created.len())?;
        if entries.len() != self.created.len() {
            return Err(io::ErrorKind::InvalidData.into());
        }
        for (name, identity) in &self.created {
            if !entries.iter().any(|entry| entry.name == OsStr::new(name))
                || self.directory.single_link_identity(OsStr::new(name))? != *identity
            {
                return Err(io::ErrorKind::InvalidData.into());
            }
        }
        self.remove_members()?;
        // NTFS releases the names after the last open witness closes.
        drop((snapshot, members));
        self.remove_directory()
    }

    fn failure(self, cause: InitializationFailure) -> InitializationFailure {
        match self.remove_members().and_then(|()| self.remove_directory()) {
            Ok(()) => cause,
            Err(_) => InitializationFailure::Backup(BackupError::CleanupIncomplete),
        }
    }
}

struct Rehearsal {
    database: RecoveryFile,
    journal: RecoveryFile,
    layout: ExistingLayout,
}

fn rehearse(
    workspace: &mut Workspace,
    original: &Directory,
    files: &Interrupted,
) -> Result<Rehearsal, InitializationFailure> {
    let save_error = InitializationFailure::Recovery;
    let database = workspace
        .copy_member(original, MAIN, STAGED_MAIN)
        .map_err(save_error)?;
    let journal = workspace
        .copy_member(original, JOURNAL, STAGED_JOURNAL)
        .map_err(save_error)?;
    files.check(original).map_err(source_failure)?;
    {
        let open = |name| {
            workspace
                .directory
                .open_single_link_file(OsStr::new(name))
                .map_err(|err| save_error(RecoveryError::from(err)))
        };
        verify_records(
            &mut open(STAGED_MAIN)?,
            database.bytes,
            &mut open(STAGED_JOURNAL)?,
            journal.bytes,
        )
        .map_err(source_failure)?;
    }
    let copy = open_writer(&workspace.path.join(STAGED_MAIN), SourceJournal::Rollback)?;
    let version = copy.query_one("PRAGMA main.user_version", [], |row| row.get(0))?;
    let layout = inspect_existing(&copy, version).map_err(InitializationFailure::Source)?;
    copy.close()
        .map_err(|(_, err)| InitializationFailure::from(err))?;
    Ok(Rehearsal {
        database,
        journal,
        layout,
    })
}

fn sync_directory(dir: &Directory, _path: &Path) -> Result<(), RecoveryError> {
    #[cfg(target_os = "linux")]
    dir.sync_entries()?;
    #[cfg(windows)]
    dir.sync_local_ntfs_at(_path)?;
    Ok(())
}

/// Admit a stopped rollback transaction only during replay of a previously
/// authorized source change. Before opening the original writer, require the
/// previously witnessed database identity and the exact pre-change page image.
/// The caller repeats this comparison under the native write reservation.
#[cfg(target_os = "linux")]
pub(crate) fn admit_rebind(
    owner: &PrivateProfileWriter,
    verify: impl FnOnce(&Connection) -> Result<(), Box<dyn std::error::Error>>,
) -> Result<(), Box<dyn std::error::Error>> {
    owner.check_current()?;
    let original = owner.directory();
    let root = owner.profile().logical_path();
    let source = root.join(MAIN);
    let files = Interrupted::inspect(original)?;
    if files.published {
        require_hot_reader(&source).map_err(|e| e.to_string())?;
        // Never reuse another invocation's directory, even if a process died
        // during rehearsal. Delete only the copies created here.
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)?
            .as_nanos();
        let name = format!(".ifw-rebind-{}-{stamp}", std::process::id());
        let mut work = Workspace::new(original, root, &name).map_err(|e| e.to_string())?;
        let checked = (|| {
            rehearse(&mut work, original, &files).map_err(|e| e.to_string())?;
            let (recovered, _) = PinnedBackup::read_view(&work.path.join(STAGED_MAIN), false)?;
            verify(&recovered)
        })();
        work.remove_members()?;
        work.remove_directory()?;
        checked?;
        require_hot_reader(&source).map_err(|e| e.to_string())?;
    } else {
        // SQLite has not published a journal header yet. The verified preimages
        // still match the main database and a read-only view must succeed.
        let (reader, _) = PinnedBackup::read_view(&source, false)?;
        verify(&reader)?;
    }
    files.check(original)?;
    owner.check_current()?;
    Ok(())
}

pub(super) fn initialize(
    ownership: &PrivateProfileWriter,
    files: Interrupted,
    root: &Path,
    sequence: u64,
    seal: impl FnOnce(&Initialization, &mut recovery::UnpublishedMembers) -> Result<(), RecoveryError>,
) -> Result<(Initialization, InitializedWriter), InitializationError> {
    let profile = ownership.profile();
    let original = profile.directory();
    let source = profile.logical_path().join(MAIN);
    let current = || {
        ownership
            .check_current()
            .map_err(InitializationFailure::Profile)
    };
    let unchanged = || files.check(original).map_err(source_failure);
    current()
        .and_then(|()| unchanged())
        .and_then(|()| require_hot_reader(&source))
        .map_err(before)?;
    let parent = recovery::private_root(root)
        .map_err(InitializationFailure::Recovery)
        .map_err(before)?;
    let mut generation =
        Workspace::new(&parent, root, &backup::generation_name(sequence)).map_err(before)?;
    let prepared = match rehearse(&mut generation, original, &files) {
        Ok(prepared) => prepared,
        Err(cause) => return Err(before(generation.failure(cause))),
    };
    // Publish the verified committed view as the usual three-member generation.
    // Once rename is submitted, preserve an uncertain publication for inspection.
    let snapshot = generation
        .directory
        .open_single_link_file(OsStr::new(STAGED_MAIN))
        .map_err(|err| before(InitializationFailure::Recovery(err.into())))?;
    #[cfg(target_os = "linux")]
    let flushed = snapshot.sync_contents();
    #[cfg(windows)]
    let flushed = snapshot.sync_private_ntfs();
    if let Err(err) = flushed {
        drop(snapshot);
        return Err(before(
            generation.failure(InitializationFailure::Recovery(err.into())),
        ));
    }
    snapshot
        .rename_private_noreplace(OsStr::new("snapshot.db"))
        .map_err(|_| {
            before(InitializationFailure::Recovery(
                RecoveryError::PublicationUncertain,
            ))
        })?;
    let result = Initialization {
        previous: prepared.layout,
        backup_path: generation.path.join("snapshot.db"),
    };
    let saved_error = |cause| InitializationError {
        cause,
        backup_path: Some(result.backup_path.clone()),
        outcome: SourceOutcome::Unchanged,
    };
    let mut unpublished = Some(Vec::new());
    if let Err(error) = seal(&result, &mut unpublished) {
        let cause = InitializationFailure::Recovery(error);
        let Some(members) = unpublished else {
            return Err(saved_error(cause));
        };
        return match generation.discard_unsealed(snapshot, members) {
            Ok(()) => Err(before(cause)),
            Err(_) => Err(saved_error(InitializationFailure::Backup(
                BackupError::CleanupIncomplete,
            ))),
        };
    }
    drop(snapshot);
    // Archive both untouched raw images under inert names. A failed transfer
    // releases the incomplete copies and retains the sealed recovery generation.
    let mut archive = Workspace::new(&parent, root, &format!("ifw-rollback-{sequence:016x}"))
        .map_err(saved_error)?;
    let mut keep_raw = || -> Result<(), RecoveryError> {
        if archive.copy_member(original, MAIN, "original.db")? != prepared.database
            || archive.copy_member(original, JOURNAL, "original.journal")? != prepared.journal
        {
            return Err(RecoveryError::ContentMismatch);
        }
        sync_directory(&archive.directory, &archive.path)?;
        sync_directory(&parent, root)
    };
    if let Err(err) = keep_raw() {
        return Err(saved_error(
            archive.failure(InitializationFailure::Recovery(err)),
        ));
    }
    let (saved, _) = PinnedBackup::read_view(&result.backup_path, false)
        .map_err(source_failure)
        .map_err(saved_error)?;
    current()
        .and_then(|()| unchanged())
        .and_then(|()| require_hot_reader(&source))
        .map_err(saved_error)?;
    // On Windows a held metadata handle can delay deletion of the journal.
    // The private-profile owner keeps paths stable and legacy writers retired.
    // Keep only the main-file identity while SQLite handles its own native locks.
    let database = files.into_database();
    let replay_error = |cause| InitializationError {
        cause,
        backup_path: Some(result.backup_path.clone()),
        outcome: SourceOutcome::Uncertain,
    };
    let mut writer = open_writer(&source, SourceJournal::Rollback).map_err(replay_error)?;
    let tx = writer
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(InitializationFailure::from)
        .map_err(replay_error)?;
    let verified = current().and_then(|()| {
        let now = original
            .single_link_identity(OsStr::new(MAIN))
            .map_err(|_| InitializationFailure::SourceChanged)?;
        if now != database.identity() {
            return Err(InitializationFailure::SourceChanged);
        }
        verify_reserved_view(&tx, &saved, result.previous)
    });
    if let Err(cause) = verified {
        let mut failure = abort(tx, cause, Some(result.backup_path));
        failure.outcome = SourceOutcome::Uncertain;
        return Err(failure);
    }
    // A rollback of the migration transaction cannot undo native journal playback.
    commit_layout(tx, &result).map_err(|mut failure| {
        failure.outcome = SourceOutcome::Uncertain;
        failure
    })?;
    Ok((result, InitializedWriter::new(writer)))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, time::SystemTime};

    #[test]
    fn incomplete_seals_reclaim_only_the_complete_set_of_witnessed_files() {
        let root = std::env::temp_dir();
        let parent = Directory::open_root(&root).unwrap();
        let stamp = SystemTime::now()
            .duration_since(SystemTime::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        for case in [
            "partial-yaml",
            "partial-manifest",
            "published",
            "replacement",
        ] {
            let name = format!("ifw-unsealed-{}-{stamp}-{case}", std::process::id());
            let workspace = Workspace::new(&parent, &root, &name).unwrap();
            let path = workspace.path.clone();
            fs::write(path.join("snapshot.db"), b"verified snapshot").unwrap();
            let snapshot = workspace
                .directory
                .open_single_link_file(OsStr::new("snapshot.db"))
                .unwrap();
            let mut members = Vec::new();
            for member in ["config.yaml", "recovery.partial"] {
                let output = workspace
                    .directory
                    .create_private_file_noreplace(OsStr::new(member))
                    .unwrap();
                members.push((member, output));
                if case == "partial-yaml" {
                    break;
                }
            }
            if case == "published" {
                fs::hard_link(
                    path.join("recovery.partial"),
                    path.join("recovery.manifest"),
                )
                .unwrap();
            }
            if case == "replacement" {
                // Keep the original open through unlink so its identity cannot be reused.
                fs::rename(
                    path.join("config.yaml"),
                    root.join(format!("{name}-retained")),
                )
                .unwrap();
                fs::write(path.join("config.yaml"), b"replacement").unwrap();
            }

            let result = workspace.discard_unsealed(snapshot, members);
            if matches!(case, "partial-yaml" | "partial-manifest") {
                result.unwrap();
                assert!(!path.exists());
            } else {
                assert!(result.is_err());
                assert_eq!(
                    fs::read(path.join("snapshot.db")).unwrap(),
                    b"verified snapshot"
                );
                assert!(path.join("recovery.partial").exists());
                if case == "replacement" {
                    assert_eq!(fs::read(path.join("config.yaml")).unwrap(), b"replacement");
                    fs::remove_file(root.join(format!("{name}-retained"))).unwrap();
                } else {
                    assert!(
                        path.join("recovery.manifest").exists()
                            && path.join("config.yaml").exists()
                    );
                }
                fs::remove_dir_all(path).unwrap();
            }
        }
    }
}
