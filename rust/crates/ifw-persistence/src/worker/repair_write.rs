//! Qualified repair transactions on the storage worker's original connection.
use super::LocalOffset;
use crate::{
    SnapshotError,
    account_history::HistoryError,
    mapping::{MappingPathMode, begin_write, identity_fits},
    mapping_read::{MappingSource, bound_repair_entry},
    repair_identity::{MAX_IDENTITY_BYTES, MAX_REPAIR_BYTES, Search},
    repair_model::{ModelError, ValidatedEntry, ValidatedRepair},
    repair_store::{RepairError, check_pending, complete_pending, save_pending},
};
use rusqlite::Connection;
use std::path::{Path, PathBuf};

pub(super) enum Operation {
    Save,
    Complete(Option<ValidatedEntry>),
}

pub(super) struct Write {
    pub source: MappingSource,
    pub repair: ValidatedRepair,
    pub operation: Operation,
    pub original_cwd: Option<PathBuf>,
    pub local_offset: LocalOffset,
}

fn repair_error(err: RepairError) -> HistoryError {
    match err {
        RepairError::Schema(error) => HistoryError::Source(error),
        RepairError::SizeLimit => HistoryError::MappingReadLimit,
        RepairError::Busy => HistoryError::Busy,
        RepairError::UnsafeJournal => HistoryError::UnsafeJournal,
        RepairError::UnresolvedKey => HistoryError::UnresolvedMappingKey,
        RepairError::Decode(error) => HistoryError::RepairDecode(error),
        RepairError::Model(error) => HistoryError::RepairModel(error),
        other => HistoryError::RepairWrite(other),
    }
}

fn bound_identity(entry: &ValidatedEntry) -> Result<(), HistoryError> {
    let fields = [
        entry.account_scope(),
        entry.source_path(),
        entry.relative_path(),
    ];
    if fields.into_iter().all(identity_fits) {
        Ok(())
    } else {
        Err(HistoryError::MappingReadLimit)
    }
}

fn bound_payload(entry: &ValidatedEntry) -> Result<(), HistoryError> {
    if entry
        .album_name()
        .len()
        .saturating_add(entry.asset_id().map_or(0, str::len))
        > MAX_REPAIR_BYTES
    {
        return Err(HistoryError::MappingReadLimit);
    }
    Ok(())
}

// Even a write by rowid may visit a neighboring key in the affected indexes.
// Bound those keys before allowing SQLite to modify the marked row.
fn bound_indexes(db: &Connection, update_mapping: bool) -> Result<(), RepairError> {
    const KEYS: &str = "typeof(account_scope)<>'text' OR octet_length(account_scope)>?1
        OR typeof(source_key)<>'text' OR octet_length(source_key)>?1
        OR typeof(relative_path_key)<>'text' OR octet_length(relative_path_key)>?1";
    let journal = format!(
        "SELECT EXISTS(SELECT 1 FROM main.sync_timestamp_repairs NOT INDEXED WHERE {KEYS})"
    );
    if db.query_one(&journal, [MAX_IDENTITY_BYTES as i64], |r| {
        r.get::<_, bool>(0)
    })? {
        return Err(RepairError::SizeLimit);
    }
    if update_mapping {
        let mapping = format!(
            "SELECT EXISTS(SELECT 1 FROM main.sync_entries NOT INDEXED WHERE {KEYS}
            OR typeof(asset_id) NOT IN ('null','text') OR octet_length(asset_id)>?1)"
        );
        if db.query_one(&mapping, [MAX_IDENTITY_BYTES as i64], |r| {
            r.get::<_, bool>(0)
        })? {
            return Err(RepairError::SizeLimit);
        }
    }
    Ok(())
}

impl Write {
    pub(super) fn run(
        self,
        db: &mut Connection,
        mode: MappingPathMode,
    ) -> Result<(), HistoryError> {
        let entry = self.repair.original_entry();
        bound_identity(entry)?;
        bound_payload(entry)?;
        let cwd = self.original_cwd.as_deref().unwrap_or(Path::new(""));
        if self.original_cwd.is_some() && !cwd.is_absolute() {
            return Err(HistoryError::RepairModel(
                ModelError::InvalidWorkingDirectory,
            ));
        }
        if cwd.as_os_str().len() > MAX_IDENTITY_BYTES {
            return Err(HistoryError::MappingReadLimit);
        }
        let modes = self.source.repair_modes(mode, entry)?;
        let key = entry.path_keys(modes[0]);
        if !identity_fits(&key.0) || !identity_fits(&key.1) {
            return Err(HistoryError::MappingReadLimit);
        }
        if let Operation::Complete(Some(updated)) = &self.operation {
            bound_identity(updated)?;
            if !entry.same_identity(updated, modes[0]) {
                return Err(HistoryError::RepairWrite(RepairError::WrongIdentity));
            }
        }
        let tx = begin_write(db)?;
        // begin_write already rules out catalog changes and mapping triggers.
        if tx.query_one(
            "SELECT EXISTS(SELECT 1 FROM temp.sqlite_schema WHERE type='trigger'
            AND tbl_name='sync_timestamp_repairs' COLLATE NOCASE)",
            [],
            |r| r.get::<_, bool>(0),
        )? {
            return Err(HistoryError::Source(SnapshotError::UnsupportedSchema));
        }
        let search = Search::new(entry, &modes, Some(&self.source.path));
        let mut found = search
            .candidate_journals(&tx, cwd, &self.local_offset)
            .map_err(repair_error)?;
        if let Some(pending) = &found.pending {
            let key = found
                .key
                .as_ref()
                .ok_or(HistoryError::UnresolvedMappingKey)?;
            check_pending(pending, &self.repair, key, &modes).map_err(repair_error)?;
        } else if matches!(self.operation, Operation::Complete(_)) {
            // The caller's active identity already matched. There is no
            // pending record to constrain its spelling to a historical writer.
            tx.commit()?;
            return Ok(());
        }
        search
            .bounded_mappings(&tx, &mut found, cwd)
            .map_err(repair_error)?;
        match self.operation {
            Operation::Save => {
                // A brand new journal has no historical row to disambiguate
                // different caller and payload spellings of the source.
                if found.key.is_none() && modes.iter().any(|m| m.key(&self.source.path) != key.0) {
                    return Err(HistoryError::UnresolvedMappingKey);
                }
                save_pending(&tx, &self.repair, found, &modes, || {
                    bound_indexes(&tx, false)?;
                    let json = self.repair.encode_json();
                    let utf16 = tx
                        .query_one("PRAGMA main.encoding", [], |r| r.get::<_, String>(0))?
                        .starts_with("UTF-16");
                    let stored = if utf16 {
                        json.encode_utf16().count() * 2
                    } else {
                        json.len()
                    };
                    if stored > MAX_REPAIR_BYTES {
                        return Err(RepairError::SizeLimit);
                    }
                    Ok(json)
                })
                .map_err(repair_error)?;
            }
            Operation::Complete(updated) => {
                if let Some(updated) = &updated {
                    bound_payload(updated)?;
                    if updated.asset_id().is_some_and(|v| !identity_fits(v)) {
                        return Err(HistoryError::MappingReadLimit);
                    }
                    if let Some(id) = found.mapping_rowid {
                        bound_repair_entry(&tx, id, MAX_REPAIR_BYTES)?;
                    }
                }
                complete_pending(
                    &tx,
                    &self.repair,
                    updated.as_ref(),
                    found,
                    &modes,
                    cwd,
                    || bound_indexes(&tx, updated.is_some()),
                )
                .map_err(repair_error)?;
            }
        }
        tx.commit()?;
        Ok(())
    }
}
