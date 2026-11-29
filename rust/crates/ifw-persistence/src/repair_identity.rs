use crate::repair_json::decode_repair;
use crate::repair_model::{PathMode, ValidatedEntry, ValidatedRepair, normalized_paths};
use crate::repair_store::RepairError;
use ifw_legacy::timestamp::LocalClockTicks;
use rusqlite::Connection;
use std::path::Path;

pub(super) type FileKey = (String, String);

pub(super) struct Lookup {
    pub key: Option<FileKey>,
    pub has_mapping: bool,
    /// Every inspected display spelling reproduces its stored key in every mode.
    pub all_concordant: bool,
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
            self.all_concordant &= original == stored;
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
    scan(
        db,
        expected,
        modes,
        cwd,
        local_offset,
        &[
            "SELECT source_key,relative_path_key,source_path,relative_path FROM main.sync_entries
         WHERE account_scope=?1 COLLATE BINARY",
            "SELECT source_key,relative_path_key,repair_json FROM main.sync_timestamp_repairs
         WHERE account_scope=?1 COLLATE BINARY",
        ],
    )
}

// More than one maximum-length native file name, including its UTF-16 representation.
// The journal budget also allows escaped paths and the other serialized fields.
pub(super) const MAX_IDENTITY_BYTES: usize = 128 * 1024;
pub(super) const MAX_REPAIR_BYTES: usize = 2 * 1024 * 1024;

/// Profile inspection must not materialize a corrupt multi-megabyte index record
/// to discover its account. Read table records directly and test lengths in the
/// stored encoding before projecting any caller-controlled field into the VM.
pub(super) fn lookup_mapping(
    db: &Connection,
    expected: &ValidatedEntry,
    modes: &[PathMode<'_>],
) -> Result<Lookup, RepairError> {
    static QUERIES: std::sync::LazyLock<[(String, String); 2]> = std::sync::LazyLock::new(|| {
        [
            ("sync_entries", &["source_key","relative_path_key","source_path","relative_path"][..]),
            ("sync_timestamp_repairs", &["source_key","relative_path_key","repair_json"][..]),
        ].map(|(table, fields)| {
            // Account scope is the first physical column in both shipping tables.
            let from = format!("FROM main.{table} NOT INDEXED WHERE CASE WHEN typeof(account_scope)='text'
                AND octet_length(account_scope)<={MAX_IDENTITY_BYTES} THEN account_scope END=?1 COLLATE BINARY");
            let invalid = fields.iter().map(|field| {
                let limit = if *field == "repair_json" {MAX_REPAIR_BYTES} else {MAX_IDENTITY_BYTES};
                format!("typeof({field})<>'text' OR octet_length({field})>{limit}")
            }).collect::<Vec<_>>().join(" OR ");
            (format!("SELECT EXISTS(SELECT 1 {from} AND ({invalid}))"),
             format!("SELECT {} {from}",fields.join(",")))
        })
    });
    // Asking SQLite for a small column after a giant overflow field can also
    // materialize the preceding bytes. Check all lengths before selecting any
    // key, display path or journal. The same write transaction covers both reads.
    for (check, _) in &*QUERIES {
        if db.query_one(check, [expected.account_scope()], |r| r.get::<_, bool>(0))? {
            return Err(RepairError::InvalidStoredValue);
        }
    }
    // Ordinary shipping journals contain absolute source paths and UTC dates.
    // An unresolved working directory or local time zone cannot prove identity.
    scan(
        db,
        expected,
        modes,
        Path::new(""),
        &|_| None,
        &[&QUERIES[0].1, &QUERIES[1].1],
    )
}

fn scan(
    db: &Connection,
    expected: &ValidatedEntry,
    modes: &[PathMode<'_>],
    cwd: &Path,
    local_offset: &impl Fn(LocalClockTicks) -> Option<i16>,
    sql: &[&str; 2],
) -> Result<Lookup, RepairError> {
    let queries: Vec<_> = modes.iter().map(|m| expected.path_keys(*m)).collect();
    let mut found = Lookup {
        key: None,
        has_mapping: false,
        all_concordant: true,
        pending: None,
    };
    let mut entries = db.prepare(sql[0])?;
    let mut rows = entries.query([expected.account_scope()])?;
    while let Some(row) = rows.next()? {
        let paths = normalized_paths(text(row, 2)?, text(row, 3)?, cwd)?;
        found.has_mapping |= found.observe(
            (text(row, 0)?.to_owned(), text(row, 1)?.to_owned()),
            (&paths.0, &paths.1),
            modes,
            &queries,
        )?;
    }
    let mut journals = db.prepare(sql[1])?;
    let mut rows = journals.query([expected.account_scope()])?;
    while let Some(row) = rows.next()? {
        let repair = ValidatedRepair::from_raw(decode_repair(text(row, 2)?, local_offset)?, cwd)?;
        let entry = repair.original_entry();
        if entry.account_scope() != expected.account_scope() {
            return Err(RepairError::UnresolvedKey);
        }
        if found.observe(
            (text(row, 0)?.to_owned(), text(row, 1)?.to_owned()),
            (entry.source_path(), entry.relative_path()),
            modes,
            &queries,
        )? {
            found.pending = Some(repair);
        }
    }
    Ok(found)
}

fn text<'r>(row: &'r rusqlite::Row<'_>, field: usize) -> Result<&'r str, RepairError> {
    row.get_ref(field)?
        .as_str()
        .map_err(|_| RepairError::InvalidStoredValue)
}
