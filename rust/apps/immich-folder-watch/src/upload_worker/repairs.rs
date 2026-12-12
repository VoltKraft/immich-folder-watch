//! Journal and resume metadata-only changes without advancing transfer history.
use super::*;
use ifw_http::RemoteAsset;
use ifw_persistence::{
    SyncEntry,
    repair_json::RawRepair,
    repair_model::{PathMode, ValidatedRepair},
};
use sha2::{Digest, Sha256};
use std::io::{Read, Seek, Write};

fn matches_time(actual: UtcTicks, desired: UtcTicks) -> bool {
    desired
        .ticks()
        .checked_sub(actual.ticks())
        .is_some_and(|delta| delta < 20_000_000)
}

#[derive(Default)]
pub(super) struct MediaDigest(Sha256);

impl Write for MediaDigest {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0.update(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

impl MediaDigest {
    pub(super) fn finish(self) -> String {
        use std::fmt::Write;
        let mut text = String::with_capacity(64);
        for byte in self.0.finalize() {
            write!(text, "{byte:02X}").expect("writing to String");
        }
        text
    }
}

pub(super) fn digest(file: &mut (impl Read + Seek)) -> io::Result<String> {
    file.rewind()?;
    let mut sha = MediaDigest::default();
    let mut buffer = [0; 64 * 1024];
    loop {
        match file.read(&mut buffer) {
            Ok(0) => break,
            Ok(n) => sha.write_all(&buffer[..n])?,
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e),
        }
    }
    Ok(sha.finish())
}

pub(super) fn raw(row: &SyncEntry) -> io::Result<RawEntry> {
    Ok(RawEntry {
        account_scope: Some(row.account_scope.clone()),
        source_path: Some(row.source_path.clone()),
        relative_path: Some(row.relative_path.clone()),
        asset_id: row.asset_id.clone(),
        album_name: Some(row.album_name.clone()),
        file_size: i64::try_from(row.file_size).map_err(io::Error::other)?,
        last_write_time_utc: row.last_write_time_utc,
        direction: row.direction as i32,
        status: row.status as i32,
        last_synchronized_at_utc: row.last_synchronized_at_utc,
        tombstone_expires_at_utc: row.tombstone_expires_at_utc,
    })
}

impl Source {
    pub(super) fn recover_times(&self, storage: &StorageHandle) -> io::Result<()> {
        let repairs = committed(storage.try_get_timestamp_repairs(
            self.mapping()?.clone(),
            MappingReadBudget {
                max_rows: SCAN_LIMIT,
                max_bytes: 64 << 20,
            },
            None,
            |_| None,
        ))?;
        for repair in repairs {
            let entry = repair.original_entry();
            if self.selects_sync_mapping(Path::new(entry.relative_path()), entry.album_name()) {
                self.finish_time_repair(storage, repair)?;
            }
        }
        Ok(())
    }

    pub(super) fn correct_times(
        &self,
        storage: &StorageHandle,
        remote: &RemoteAsset,
        row: &SyncEntry,
        held: &mut VerifiedFile,
    ) -> io::Result<()> {
        let Some(created) = remote.created else {
            return Ok(());
        };
        if row.direction != TransferDirection::Download {
            return Ok(());
        }
        let modified = if cfg!(windows) {
            remote.modified.unwrap_or(created)
        } else {
            created
        };
        let initial = Fingerprint::read(held)?;
        #[cfg(windows)]
        let creation_matches = matches_time(utc(held.metadata()?.created()?)?, created);
        #[cfg(not(windows))]
        let creation_matches = true;
        if (creation_matches && matches_time(initial.modified, modified))
            || initial.size != row.file_size
            || initial.modified != row.last_write_time_utc
        {
            return Ok(());
        }
        let sha = digest(held)?;
        if !held.is_current_single_link()? || Fingerprint::read(held)? != initial {
            return Err(io::Error::other(
                "file changed before preparing a timestamp repair",
            ));
        }
        let repair = self
            .mapping()?
            .validate_repair(RawRepair {
                original_entry: Some(raw(row)?),
                creation_time_utc: created,
                last_write_time_utc: modified,
                content_sha256: Some(sha),
            })
            .map_err(io::Error::other)?;
        committed(storage.try_save_timestamp_repair(
            self.mapping()?.clone(),
            repair.clone(),
            None,
            |_| None,
        ))?;
        self.finish_time_repair(storage, repair)
    }

    fn finish_time_repair(
        &self,
        storage: &StorageHandle,
        repair: ValidatedRepair,
    ) -> io::Result<()> {
        let old = repair.original_entry();
        let path = Path::new(old.relative_path());
        let key = self
            .mapping()?
            .clone()
            .file(old.relative_path())
            .map_err(io::Error::other)?;
        let current = committed(storage.try_get_mapping(key, READ_ONE))?;
        let mapping = self.mapping()?;
        let current = current
            .as_ref()
            .map(|r| mapping.validate_stored(r))
            .transpose()
            .map_err(io::Error::other)?;
        let root = self
            .root
            .as_ref()
            .ok_or_else(|| io::Error::other("watch root closed"))?;
        let finish = |updated| {
            committed(storage.try_complete_timestamp_repair(
                self.mapping()?.clone(),
                repair.clone(),
                updated,
                None,
                |_| None,
            ))
        };
        if old.direction() != TransferDirection::Download
            || old.status() != EntryStatus::Synchronized
        {
            return Err(io::Error::other(
                "unexpected timestamp repair for a non-download mapping",
            ));
        }
        if !current
            .as_ref()
            .is_some_and(|entry| entry.equivalent(old, PathMode::Sensitive))
            || !entry_present(root, path)?
        {
            return finish(None);
        }
        let parent = self.parent(path)?;
        let name = path
            .file_name()
            .ok_or_else(|| io::Error::other("timestamp repair has no filename"))?;
        let mut selected = parent.open_for_time_repair(name)?;
        let before = Fingerprint::read(selected.media())?;
        if i64::try_from(before.size).ok() != Some(old.file_size())
            || (before.modified != old.last_write_time_utc()
                && !matches_time(before.modified, repair.last_write_time_utc()))
        {
            return finish(None);
        }
        if digest(selected.media())? != repair.content_sha256() {
            if before.modified != old.last_write_time_utc() {
                return finish(None);
            }
            return Err(io::Error::other(
                "timestamp recovery found changed content with the original fingerprint",
            ));
        }
        if before != Fingerprint::read(selected.media())?
            || !root.same_directory(&Directory::open_root(&self.path)?)?
            || !parent.same_directory(&self.parent(path)?)?
        {
            return Err(io::Error::other("timestamp repair selection changed"));
        }
        selected.set_times(
            reconcile::system_time(repair.creation_time_utc())?,
            reconcile::system_time(repair.last_write_time_utc())?,
        )?;
        let after = Fingerprint::read(selected.media())?;
        if after.size != before.size
            || digest(selected.media())? != repair.content_sha256()
            || !selected.media().is_current_single_link()?
            || !parent.same_directory(&self.parent(path)?)?
            || !root.same_directory(&Directory::open_root(&self.path)?)?
        {
            return Err(io::Error::other(
                "file changed during timestamp recovery; journal retained",
            ));
        }
        finish(Some(old.with_last_write_time_utc(after.modified)))
    }
}
