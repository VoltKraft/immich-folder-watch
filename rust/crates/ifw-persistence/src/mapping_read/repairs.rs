//! Read pending journal records on the initialized worker's committed snapshot.
use super::{ACCOUNT, Keys, MappingReadBudget, MappingSource, SQL_IDENTITY_BYTES, source_scope};
use crate::{
    SnapshotError,
    account_history::{HistoryError, begin_history},
    mapping::{MappingPathMode, UPPERCASE},
    pre_migration::inspect_catalog,
    repair_identity::{MAX_IDENTITY_BYTES, MAX_REPAIR_BYTES},
    repair_json::decode_repair,
    repair_model::{ModelError, ValidatedRepair},
};
use ifw_legacy::timestamp::LocalClockTicks;
use rusqlite::{Connection, TransactionBehavior, params};
use std::{mem::size_of, path::Path};

const TABLE: &str = "FROM main.sync_timestamp_repairs NOT INDEXED";
const WIDTH: &str = "SELECT typeof(relative_path_key)='text' AND typeof(repair_json)='text',
    octet_length(relative_path_key),octet_length(repair_json)
    FROM main.sync_timestamp_repairs WHERE _rowid_=?";

// Inspect table rows directly. An index seek can materialize an unrelated,
// oversized composite key. The first two physical columns are account and source.
fn preflight(
    db: &Connection,
    source: &MappingSource,
    keys: &Keys,
    mode: MappingPathMode,
    mut budget: MappingReadBudget,
    cwd_bytes: usize,
) -> Result<usize, HistoryError> {
    let utf16 = db
        .query_one("PRAGMA main.encoding", [], |r| r.get::<_, String>(0))?
        .starts_with("UTF-16");
    let mut stmt = db.prepare(&format!(
        "SELECT _rowid_,typeof(source_key)='text',
        CASE WHEN typeof(source_key)='text' AND octet_length(source_key)<=?2 THEN source_key END
        {TABLE} WHERE {ACCOUNT}"
    ))?;
    let mut rows = stmt.query(params![source.account, SQL_IDENTITY_BYTES])?;
    let mut widths = db.prepare(WIDTH)?;
    let mut count = 0;
    // ICU 17 unifies every mapping in the three pinned tables, including the
    // managed-only and newer supplementary characters. An unrelated source's
    // malformed JSON cannot invalidate a physically distinct source. Membership
    // uses the journal's physical index labels, as in the shipping query. This
    // cannot diagnose a payload arbitrarily misfiled under a disjoint source.
    let folded =
        (mode == MappingPathMode::Insensitive).then(|| UPPERCASE[2].uppercase(&source.path));
    while let Some(row) = rows.next()? {
        if !row.get::<_, bool>(1)? {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        let key = row.get_ref(2)?;
        if key == rusqlite::types::ValueRef::Null {
            return Err(HistoryError::MappingReadLimit);
        }
        let key = key
            .as_str()
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        if key != keys.requested[0] {
            if folded
                .as_ref()
                .is_some_and(|query| UPPERCASE[2].uppercase(key) == *query)
            {
                return Err(HistoryError::UnresolvedMappingKey);
            }
            continue;
        }
        budget.max_rows = budget
            .max_rows
            .checked_sub(1)
            .ok_or(HistoryError::MappingReadLimit)?;
        let (valid, relative, json) = widths.query_row([row.get::<_, i64>(0)?], |r| {
            Ok((
                r.get::<_, bool>(0)?,
                r.get::<_, Option<i64>>(1)?,
                r.get::<_, Option<i64>>(2)?,
            ))
        })?;
        if !valid {
            return Err(HistoryError::Source(SnapshotError::InvalidValue(
                "sync_timestamp_repairs",
            )));
        }
        let bytes = |width: Option<i64>| {
            width
                .and_then(|n| usize::try_from(n).ok())
                .ok_or(HistoryError::MappingReadLimit)
        };
        let relative = bytes(relative)?;
        let json = bytes(json)?;
        if relative > MAX_IDENTITY_BYTES || json > MAX_REPAIR_BYTES {
            return Err(HistoryError::MappingReadLimit);
        }
        let stored = relative + json;
        // A UTF-16 code unit contributes at most three UTF-8 bytes. Path
        // normalization can prefix a relative source with the supplied cwd.
        let bytes = stored
            + if utf16 { stored / 2 } else { 0 }
            + size_of::<ValidatedRepair>()
            + cwd_bytes
            + 1;
        budget.max_bytes = budget
            .max_bytes
            .checked_sub(bytes)
            .ok_or(HistoryError::MappingReadLimit)?;
        count += 1;
    }
    Ok(count)
}

pub(crate) fn read(
    db: &mut Connection,
    source: &MappingSource,
    mode: MappingPathMode,
    budget: MappingReadBudget,
    journal_cwd: Option<&Path>,
    local_offset: impl Fn(LocalClockTicks) -> Option<i16>,
) -> Result<Vec<ValidatedRepair>, HistoryError> {
    let cwd = journal_cwd.unwrap_or(Path::new(""));
    if journal_cwd.is_some() && !cwd.is_absolute() {
        return Err(HistoryError::RepairModel(
            ModelError::InvalidWorkingDirectory,
        ));
    }
    let cwd_bytes = cwd.as_os_str().len();
    if cwd_bytes > MAX_IDENTITY_BYTES {
        return Err(HistoryError::MappingReadLimit);
    }
    let tx = begin_history(db, TransactionBehavior::Deferred)?;
    let layout = inspect_catalog(&tx, 1).map_err(HistoryError::Source)?;
    if !layout.has_timestamp_repairs || !layout.has_owned_albums || !layout.has_account_status {
        return Err(HistoryError::Source(SnapshotError::UnsupportedSchema));
    }
    let keys = Keys::new(&source.path, mode, source.profile);
    let count = preflight(&tx, source, &keys, mode, budget, cwd_bytes)?;
    let mut result = Vec::new();
    result
        .try_reserve_exact(count)
        .map_err(|_| HistoryError::MappingReadLimit)?;
    if count != 0 {
        // Only bounded relative keys and rowids enter SQLite's sorter. Preserve
        // its BINARY order in the database's original encoding.
        let scope = source_scope();
        let mut order = tx.prepare(&format!(
            "SELECT _rowid_ {TABLE} WHERE {scope}
            ORDER BY relative_path_key COLLATE BINARY"
        ))?;
        let mut rows = order.query(params![
            source.account,
            SQL_IDENTITY_BYTES,
            keys.requested[0]
        ])?;
        let mut payload = tx.prepare(
            "SELECT relative_path_key,repair_json
            FROM main.sync_timestamp_repairs WHERE _rowid_=?",
        )?;
        while let Some(row) = rows.next()? {
            let mut records = payload.query([row.get::<_, i64>(0)?])?;
            let record = records.next()?.ok_or(HistoryError::Database)?;
            let relative = record
                .get_ref(0)?
                .as_str()
                .map_err(|_| HistoryError::UnresolvedMappingKey)?;
            let json = record
                .get_ref(1)?
                .as_str()
                .map_err(|_| HistoryError::Source(SnapshotError::InvalidValue("repair_json")))?;
            let raw = decode_repair(json, &local_offset).map_err(HistoryError::RepairDecode)?;
            let repair = ValidatedRepair::from_raw_with(raw, cwd, &source.spellings)
                .map_err(HistoryError::RepairModel)?;
            let entry = repair.original_entry();
            if keys.modes[0].key(entry.source_path()) != keys.requested[0] {
                return Err(HistoryError::UnresolvedMappingKey);
            }
            // Validate both components under the same writer profile. Every
            // plausible writer that produced this pair must select this source.
            let mut explained = false;
            for (writer, requested) in keys.modes.iter().zip(&keys.requested) {
                if entry.matches_stored_key(&source.account, &keys.requested[0], relative, *writer)
                {
                    if requested != &keys.requested[0] {
                        return Err(HistoryError::UnresolvedMappingKey);
                    }
                    explained = true;
                }
            }
            if !explained {
                return Err(HistoryError::UnresolvedMappingKey);
            }
            result.push(repair);
        }
    }
    if result.len() != count {
        return Err(HistoryError::Database);
    }
    tx.commit()?;
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::UPPERCASE;

    #[test]
    fn disjoint_icu17_sources_are_disjoint_for_every_qualified_writer() {
        let union = &UPPERCASE[2];
        for table in [
            include_str!("../mapping/managed-invariant-10.0.12.tsv"),
            include_str!("../mapping/unicode-15.1.0.tsv"),
            include_str!("../mapping/unicode-17.0.0.tsv"),
        ] {
            // Every unlisted scalar is unchanged by the corresponding writer.
            for line in table.lines().skip(1) {
                let (from, to) = line.split_once('\t').unwrap();
                let scalar = |hex| {
                    char::from_u32(u32::from_str_radix(hex, 16).unwrap())
                        .unwrap()
                        .to_string()
                };
                assert_eq!(union.uppercase(&scalar(from)), union.uppercase(&scalar(to)));
            }
        }
    }
}
