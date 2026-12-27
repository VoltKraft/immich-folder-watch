//! Keep a detected separation distinct from a normally checkpointed database.
//! This record is private to the Rust writer. It cannot detect files removed
//! after a successful shutdown or compensate for a failed filesystem write.
use super::{
    PinnedDatabase, PrivateProfileWriter, SHM_NAME, WAL_NAME, WalSelection, committed_wal,
};
use crate::backup::BackupError;
use safe_fs::Directory;
use std::io::{self, Read, Write};

const MARKER: &str = "interrupted-wal.v1";
const RESTORE: &str =
    "Before restarting, restore the original SQLite files or recover a sealed backup.";
const LENGTH: usize = 3 * (24 + 32);

impl Drop for PrivateProfileWriter {
    fn drop(&mut self) {
        // This is the last reference, including abandoned startup and a
        // worker closing its own connection while unwinding. The original
        // directory and writer lock are still held.
        if self.check_directory(self.profile().logical_path()).is_ok() {
            let _ = self.check_selected_wal();
        }
    }
}

impl PrivateProfileWriter {
    pub(super) fn check_selected_wal(&self) -> Result<(), BackupError> {
        if let Some(selected) = self
            .selected_wal
            .lock()
            .map_err(|_| BackupError::UnsafeJournal)?
            .as_ref()
        {
            selected
                .original
                .check(self)
                .map_err(|_| BackupError::UnsafeJournal)?;
        }
        Ok(())
    }

    /// Keep the first observations under the writer lock. Reopening the
    /// names after the backup could silently adopt a replacement pair.
    pub(super) fn select_wal(&self) -> Result<WalSelection, BackupError> {
        let mut stored = self
            .selected_wal
            .lock()
            .map_err(|_| BackupError::UnsafeJournal)?;
        if let Some(selected) = stored.as_ref() {
            selected
                .original
                .check(self)
                .map_err(|_| BackupError::UnsafeJournal)?;
            return Ok(selected.clone());
        }
        let selected =
            WalSelection::observe(self.directory()).map_err(|_| BackupError::UnsafeJournal)?;
        *stored = Some(selected.clone());
        Ok(selected)
    }

    pub(super) fn release_checkpointed_wal(&self) {
        self.selected_wal
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .take();
    }
}

impl PinnedDatabase {
    pub(super) fn observe_wal(directory: &Directory) -> io::Result<Self> {
        Ok(Self {
            main: directory.observe_child_file("sync-state.db".as_ref())?,
            wal_pair: Some([
                directory.observe_child_file(WAL_NAME.as_ref())?,
                directory.observe_child_file(SHM_NAME.as_ref())?,
            ]),
        })
    }

    fn witness(&self) -> io::Result<Vec<u8>> {
        let Some([wal, shm]) = &self.wal_pair else {
            return Err(io::Error::other(RESTORE));
        };
        let mut bytes = Vec::with_capacity(LENGTH);
        for file in [&self.main, wal, shm] {
            bytes.extend(file.identity().to_bytes());
            bytes.extend(
                file.recorded_generation()?
                    .ok_or_else(|| io::Error::other(RESTORE))?,
            );
        }
        Ok(bytes)
    }

    pub(super) fn record_separation(&self, directory: &Directory) -> io::Result<()> {
        // Reserve first. An incomplete record or unavailable inode generation
        // requires explicit recovery instead of trusting a recycled inode.
        let mut file = directory.create_private_file_noreplace(MARKER.as_ref())?;
        directory.sync_entries()?;
        file.write_all(&self.witness()?)?;
        file.sync_all()
    }
}

fn checked_marker(
    directory: &Directory,
    files: &PinnedDatabase,
) -> io::Result<safe_fs::VerifiedFile> {
    let marker = directory.open_private_file(MARKER.as_ref())?;
    let mut receipt = Vec::new();
    marker
        .reader()
        .take(LENGTH as u64 + 1)
        .read_to_end(&mut receipt)?;
    if files.witness()? != receipt {
        return Err(io::Error::other(RESTORE));
    }
    Ok(marker)
}

impl PrivateProfileWriter {
    fn restored_wal(&self) -> io::Result<Option<safe_fs::VerifiedFile>> {
        let directory = self.directory();
        if !directory.entry_present(MARKER.as_ref())? {
            return Ok(None);
        }
        let verify = || -> io::Result<_> {
            self.check_current().map_err(io::Error::other)?;
            let files = PinnedDatabase::observe_wal(directory)?;
            let marker = checked_marker(directory, &files)?;
            committed_wal::verify(directory).map_err(io::Error::other)?;
            self.check_current().map_err(io::Error::other)?;
            files.check(self).map_err(io::Error::other)?;
            Ok(Some(marker))
        };
        verify().map_err(|_| io::Error::other(RESTORE))
    }

    /// Passive clock reads must not consume the writer's recovery record.
    pub(crate) fn check_displaced_wal(&self) -> io::Result<()> {
        self.restored_wal().map(|_| ())
    }

    /// Verify under the original lock, before opening any SQLite connections.
    pub fn reconcile_displaced_wal(&self) -> io::Result<()> {
        if let Some(marker) = self.restored_wal()? {
            marker.delete_current()?;
            self.directory().sync_entries()?;
        }
        Ok(())
    }
}

impl PinnedDatabase {
    /// A failed discard can be retried on the very same SQLite connection.
    /// The caller has just rechecked the live handles. Never open and close a
    /// second WAL descriptor here, as that can release POSIX locks.
    pub(super) fn resume_if_restored(&self, directory: &Directory) -> io::Result<()> {
        if directory.entry_present(MARKER.as_ref())? {
            checked_marker(directory, self)?.delete_current()?;
            directory.sync_entries()?;
        }
        Ok(())
    }
}

impl super::ConfigDirectory {
    /// Avoid taking the lock during ordinary reads by a running editor.
    pub fn check_displaced_wal(&self) -> io::Result<()> {
        if self.directory().entry_present(MARKER.as_ref())? {
            PrivateProfileWriter::acquire_selected(self)
                .map_err(io::Error::other)?
                .check_displaced_wal()?;
        }
        Ok(())
    }
}
