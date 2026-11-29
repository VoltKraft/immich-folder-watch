use crate::repair_json::decode_repair;
use crate::repair_model::{PathMode, ValidatedEntry, ValidatedRepair, normalized_paths};
use crate::repair_store::RepairError;
use ifw_legacy::timestamp::LocalClockTicks;
use rusqlite::Connection;
use std::path::Path;

pub(super) type FileKey = (String, String);

pub(super) struct Lookup {
    pub key: Option<FileKey>,
    pub pending: Option<ValidatedRepair>,
}

impl Lookup {
    fn observe(
        &mut self,
        stored: FileKey,
        display: (&str, &str),
        modes: &[PathMode<'_>],
        requested: &[FileKey],
    ) -> Result<bool, RepairError> {
        let mut explained = false;
        let mut possible = false;
        let mut disagrees = false;
        for (mode, requested) in modes.iter().zip(requested) {
            let original = (mode.key(display.0), mode.key(display.1));
            possible |= original == *requested;
            if original == stored {
                explained = true;
                disagrees |= *requested != stored;
            }
        }
        if !explained {
            return Err(RepairError::UnresolvedKey);
        }
        if !possible && !requested.contains(&stored) {
            return Ok(false);
        }
        if disagrees || self.key.as_ref().is_some_and(|other| *other != stored) {
            return Err(RepairError::UnresolvedKey);
        }
        self.key = Some(stored);
        Ok(true)
    }
}

/// Inspect both sources of file identity under the same write lock. An older
/// database can contain keys emitted by more than one .NET uppercase table.
pub(super) fn lookup(
    db: &Connection,
    expected: &ValidatedEntry,
    modes: &[PathMode<'_>],
    cwd: &Path,
    local_offset: &impl Fn(LocalClockTicks) -> Option<i16>,
) -> Result<Lookup, RepairError> {
    let queries: Vec<_> = modes.iter().map(|m| expected.path_keys(*m)).collect();
    let mut found = Lookup {
        key: None,
        pending: None,
    };
    let mut entries = db.prepare(
        "SELECT source_key,relative_path_key,source_path,relative_path FROM main.sync_entries
         WHERE account_scope=?1 COLLATE BINARY",
    )?;
    let mut rows = entries.query([expected.account_scope()])?;
    while let Some(row) = rows.next()? {
        let paths = normalized_paths(&row.get::<_, String>(2)?, &row.get::<_, String>(3)?, cwd)?;
        found.observe(
            (row.get(0)?, row.get(1)?),
            (&paths.0, &paths.1),
            modes,
            &queries,
        )?;
    }
    let mut journals = db.prepare(
        "SELECT source_key,relative_path_key,repair_json FROM main.sync_timestamp_repairs
         WHERE account_scope=?1 COLLATE BINARY",
    )?;
    let mut rows = journals.query([expected.account_scope()])?;
    while let Some(row) = rows.next()? {
        let text = row
            .get_ref(2)?
            .as_str()
            .map_err(|_| RepairError::InvalidStoredValue)?;
        let repair = ValidatedRepair::from_raw(decode_repair(text, local_offset)?, cwd)?;
        let entry = repair.original_entry();
        if entry.account_scope() != expected.account_scope() {
            return Err(RepairError::UnresolvedKey);
        }
        if found.observe(
            (row.get(0)?, row.get(1)?),
            (entry.source_path(), entry.relative_path()),
            modes,
            &queries,
        )? {
            found.pending = Some(repair);
        }
    }
    Ok(found)
}
