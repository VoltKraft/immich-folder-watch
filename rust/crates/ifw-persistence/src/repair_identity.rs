use crate::repair_json::decode_repair;
use crate::repair_model::{
    PathMode, ValidatedEntry, ValidatedRepair, normalized_paths, normalized_relative,
};
use crate::repair_store::RepairError;
use ifw_legacy::timestamp::LocalClockTicks;
use rusqlite::{Connection, params};
use std::path::Path;

pub(super) type FileKey = (String, String);

pub(super) struct Lookup {
    pub key: Option<FileKey>,
    pub mapping_rowid: Option<i64>,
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
        source_keys: Option<&[String]>,
    ) -> Result<bool, RepairError> {
        let mut explained = false;
        let mut possible = false;
        let mut disagrees = false;
        let mut physical = false;
        for (i, (mode, requested)) in modes.iter().zip(requested).enumerate() {
            let selected_source = source_keys.map_or(&requested.0, |keys| &keys[i]);
            let original = (mode.key(display.0), mode.key(display.1));
            possible |= original == *requested
                || original.0 == *selected_source && original.1 == requested.1;
            physical |=
                stored == *requested || stored.0 == *selected_source && stored.1 == requested.1;
            self.all_concordant &= original == stored;
            if original == stored {
                explained = true;
                disagrees |= *requested != stored || *selected_source != stored.0;
            }
        }
        if !explained {
            return Err(RepairError::UnresolvedKey);
        }
        if !possible && !physical {
            return Ok(false);
        }
        // For a queued repair the caller also qualified the active reader. A
        // different historical filename projection is usable only if the
        // active reader still identifies the same display spelling and source.
        if source_keys.is_some()
            && (stored.0 != requested[0].0
                || modes[0].key(display.0) != requested[0].0
                || modes[0].key(display.1) != requested[0].1)
        {
            return Err(RepairError::UnresolvedKey);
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
    let search = Search::new(expected, modes, None);
    let mut found = Lookup::empty();
    search.mappings(
        db,
        &mut found,
        cwd,
        "SELECT source_key,relative_path_key,source_path,relative_path,_rowid_
        FROM main.sync_entries WHERE account_scope=?1 COLLATE BINARY",
    )?;
    search.journals(
        db,
        &mut found,
        cwd,
        local_offset,
        "SELECT source_key,relative_path_key,repair_json
        FROM main.sync_timestamp_repairs WHERE account_scope=?1 COLLATE BINARY",
    )?;
    Ok(found)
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
    let search = Search::new(expected, modes, None);
    let [entries, journals] = bounded_queries();
    let mut found = Lookup::empty();
    for (check, _) in [entries, journals] {
        search.require_valid_widths(db, check)?;
    }
    search.mappings(db, &mut found, Path::new(""), &entries.1)?;
    search.journals(db, &mut found, Path::new(""), &|_| None, &journals.1)?;
    Ok(found)
}

fn bounded_queries() -> &'static [(String, String); 2] {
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
            let id = if table == "sync_entries" { ",_rowid_" } else { "" };
            (format!("SELECT EXISTS(SELECT 1 {from} AND ({invalid}))"),
             format!("SELECT {}{id} {from}",fields.join(",")))
        })
    });
    &QUERIES
}

impl Lookup {
    fn empty() -> Self {
        Self {
            key: None,
            mapping_rowid: None,
            all_concordant: true,
            pending: None,
        }
    }
}

pub(super) struct Search<'a> {
    entry: &'a ValidatedEntry,
    account: &'a str,
    modes: &'a [PathMode<'a>],
    queries: Vec<FileKey>,
    sources: Option<Vec<String>>,
}

impl<'a> Search<'a> {
    pub(super) fn new(
        entry: &'a ValidatedEntry,
        modes: &'a [PathMode<'a>],
        source: Option<&str>,
    ) -> Self {
        Self {
            entry,
            account: entry.account_scope(),
            modes,
            queries: modes.iter().map(|m| entry.path_keys(*m)).collect(),
            sources: source.map(|s| modes.iter().map(|m| m.key(s)).collect()),
        }
    }

    fn require_valid_widths(&self, db: &Connection, check: &str) -> Result<(), RepairError> {
        if db.query_one(check, [self.account], |r| r.get::<_, bool>(0))? {
            return Err(RepairError::InvalidStoredValue);
        }
        Ok(())
    }

    // Exclusion is specific to this request. A physical collision or an
    // unaccounted historical key still makes the mapping ambiguous.
    fn retired_source(&self, display: &str, stored: &str) -> bool {
        self.entry
            .spellings
            .excludes_retired(display, self.entry.source_path())
            && self
                .modes
                .iter()
                .zip(&self.queries)
                .enumerate()
                .all(|(i, (mode, query))| {
                    query.0 != stored
                        && mode.key(stored) != query.0
                        && self
                            .sources
                            .as_ref()
                            .is_none_or(|sources| sources[i] == query.0)
                })
    }

    fn check_retired_keys(
        &self,
        stored: (&str, &str),
        display: (&str, &str),
    ) -> Result<(), RepairError> {
        if self
            .modes
            .iter()
            .any(|mode| mode.key(display.0) == stored.0 && mode.key(display.1) == stored.1)
        {
            Ok(())
        } else {
            Err(RepairError::UnresolvedKey)
        }
    }

    fn mappings(
        &self,
        db: &Connection,
        found: &mut Lookup,
        cwd: &Path,
        sql: &str,
    ) -> Result<(), RepairError> {
        let mut stmt = db.prepare(sql)?;
        let mut rows = stmt.query([self.account])?;
        while let Some(row) = rows.next()? {
            let (origin, stored_source) = (text(row, 2)?, text(row, 0)?);
            if self.retired_source(origin, stored_source) {
                let relative = text(row, 3)?;
                if relative.trim().is_empty() {
                    return Err(RepairError::UnresolvedKey);
                }
                self.check_retired_keys(
                    (stored_source, text(row, 1)?),
                    (origin, &normalized_relative(relative)?),
                )?;
                found.all_concordant = false;
                continue;
            }
            let paths = normalized_paths(origin, text(row, 3)?, cwd, &self.entry.spellings)?;
            if found.observe(
                (text(row, 0)?.to_owned(), text(row, 1)?.to_owned()),
                (&paths.0, &paths.1),
                self.modes,
                &self.queries,
                self.sources.as_deref(),
            )? {
                found.mapping_rowid = Some(row.get(4)?);
            }
        }
        Ok(())
    }

    pub(super) fn bounded_mappings(
        &self,
        db: &Connection,
        found: &mut Lookup,
        cwd: &Path,
    ) -> Result<(), RepairError> {
        let (check, sql) = &bounded_queries()[0];
        self.require_valid_widths(db, check)?;
        self.mappings(db, found, cwd, sql)
    }

    fn journal(
        &self,
        found: &mut Lookup,
        stored: FileKey,
        json: &str,
        cwd: &Path,
        offset: &impl Fn(LocalClockTicks) -> Option<i16>,
    ) -> Result<(), RepairError> {
        let raw = decode_repair(json, offset)?;
        if let Some(origin) = raw
            .original_entry
            .as_ref()
            .and_then(|entry| entry.source_path.as_deref())
            && self.retired_source(origin, &stored.0)
        {
            let origin = origin.to_owned();
            let (account, relative) = ValidatedRepair::retired_identity(raw)?;
            if account != self.account {
                return Err(RepairError::UnresolvedKey);
            }
            self.check_retired_keys((&stored.0, &stored.1), (&origin, &relative))?;
            found.all_concordant = false;
            return Ok(());
        }
        let repair = ValidatedRepair::from_raw_with(raw, cwd, &self.entry.spellings)?;
        let entry = repair.original_entry();
        if entry.account_scope() != self.account {
            return Err(RepairError::UnresolvedKey);
        }
        if found.observe(
            stored,
            (entry.source_path(), entry.relative_path()),
            self.modes,
            &self.queries,
            self.sources.as_deref(),
        )? {
            found.pending = Some(repair);
        }
        Ok(())
    }

    fn journals(
        &self,
        db: &Connection,
        found: &mut Lookup,
        cwd: &Path,
        offset: &impl Fn(LocalClockTicks) -> Option<i16>,
        sql: &str,
    ) -> Result<(), RepairError> {
        let mut stmt = db.prepare(sql)?;
        let mut rows = stmt.query([self.account])?;
        while let Some(row) = rows.next()? {
            self.journal(
                found,
                (text(row, 0)?.to_owned(), text(row, 1)?.to_owned()),
                text(row, 2)?,
                cwd,
                offset,
            )?;
        }
        Ok(())
    }

    /// Inspect the physical identifiers before fetching a journal. The ICU 17
    /// uppercase table unifies the mappings of all qualified insensitive
    /// writers; disjoint projections cannot select the same file. A match
    /// still requires the complete active and historical identity checks.
    pub(super) fn candidate_journals(
        &self,
        db: &Connection,
        cwd: &Path,
        offset: &impl Fn(LocalClockTicks) -> Option<i16>,
    ) -> Result<Lookup, RepairError> {
        let fold = match self.modes[0] {
            PathMode::Sensitive => PathMode::Sensitive,
            PathMode::Insensitive(_) => PathMode::Insensitive(&crate::mapping::UPPERCASE[2]),
        };
        let source = fold.key(&self.queries[0].0);
        let relative = fold.key(&self.queries[0].1);
        let mut payload = db.prepare(
            "SELECT CASE WHEN typeof(repair_json)='text' AND octet_length(repair_json)<=?2
                         THEN repair_json END
               FROM main.sync_timestamp_repairs WHERE _rowid_=?1",
        )?;
        let mut found = Lookup::empty();
        visit_candidate_journals(
            db,
            self.account,
            fold,
            &source,
            &relative,
            |id, source, relative| {
                let mut records = payload.query(params![id, MAX_REPAIR_BYTES as i64])?;
                let record = records.next()?.ok_or(RepairError::Database)?;
                self.journal(
                    &mut found,
                    (source.into(), relative.into()),
                    text(record, 0)?,
                    cwd,
                    offset,
                )
            },
        )?;
        Ok(found)
    }
}

/// Compare only the bounded physical journal keys. A pending repair can outlive
/// its mapping. The caller decides whether it needs to open the repair payload.
pub(super) fn visit_candidate_journals(
    db: &Connection,
    account: &str,
    fold: PathMode<'_>,
    source: &str,
    relative: &str,
    mut visit: impl FnMut(i64, &str, &str) -> Result<(), RepairError>,
) -> Result<(), RepairError> {
    let mut keys = db.prepare(
            "SELECT _rowid_,
                    CASE WHEN typeof(source_key)='text' AND octet_length(source_key)<=?2
                         THEN source_key END,
                    CASE WHEN typeof(relative_path_key)='text' AND octet_length(relative_path_key)<=?2
                         THEN relative_path_key END
               FROM main.sync_timestamp_repairs NOT INDEXED
              WHERE CASE WHEN typeof(account_scope)='text' AND octet_length(account_scope)<=?2
                         THEN account_scope END=?1 COLLATE BINARY",
        )?;
    let mut rows = keys.query(params![account, MAX_IDENTITY_BYTES as i64])?;
    while let Some(row) = rows.next()? {
        let stored_source = row.get_ref(1)?.as_str().ok();
        let stored_relative = row.get_ref(2)?.as_str().ok();
        let disjoint = |key: &str, wanted: &str| key != wanted && fold.key(key) != wanted;
        if stored_source.is_some_and(|k| disjoint(k, source))
            || stored_relative.is_some_and(|k| disjoint(k, relative))
        {
            continue;
        }
        visit(
            row.get(0)?,
            stored_source.ok_or(RepairError::InvalidStoredValue)?,
            stored_relative.ok_or(RepairError::InvalidStoredValue)?,
        )?;
    }
    Ok(())
}

fn text<'r>(row: &'r rusqlite::Row<'_>, field: usize) -> Result<&'r str, RepairError> {
    row.get_ref(field)?
        .as_str()
        .map_err(|_| RepairError::InvalidStoredValue)
}
