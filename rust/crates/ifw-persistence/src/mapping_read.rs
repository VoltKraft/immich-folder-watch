//! Complete, bounded mapping reads on the worker's initialized SQLite connection.
#[cfg(target_os = "linux")]
pub(super) mod rebind;
pub(super) mod repairs;

use crate::{
    SnapshotError, SyncEntry,
    account_history::{HistoryError, begin_history},
    config_yaml::LegacyTextProfile,
    mapping::{MappingPathMode, UPPERCASE, identity_fits},
    pre_migration::inspect_catalog,
    read_entry,
    repair_identity::MAX_IDENTITY_BYTES,
    repair_model::{
        ModelError, PathMode, SourceSpellings, ValidatedEntry, ValidatedRepair, normalized_relative,
    },
};
use rusqlite::{Connection, OptionalExtension, Statement, TransactionBehavior, params};
use std::{mem::size_of, path::Path, sync::Arc};

/// Maximum returned rows and charged bytes for one receipt. The charge includes
/// the returned model per row and its stored text. Repair reads also charge the
/// physical relative key and any supplied journal working directory. UTF-16 text
/// is charged at its maximum UTF-8 width. A zero budget permits an empty result.
/// Verifying identity uses separate, bounded scratch space for one row at a time.
#[derive(Clone, Copy)]
pub struct MappingReadBudget {
    pub max_rows: usize,
    pub max_bytes: usize,
}

/// The exact account and normalized source label for a qualified legacy text
/// profile. These strings identify SQLite rows and grant no filesystem access.
#[derive(Clone, PartialEq, Eq)]
pub struct MappingSource {
    pub(super) account: String,
    pub(super) path: String,
    pub(super) profile: LegacyTextProfile,
    pub(crate) spellings: SourceSpellings,
}

impl MappingSource {
    /// Resolve the source lexically against the caller's explicit native working
    /// directory. Keep the account's case and whitespace.
    pub fn new(
        account_scope: &str,
        source_path: &str,
        cwd: &Path,
        text_profile: LegacyTextProfile,
    ) -> Result<Self, HistoryError> {
        Self::with_spellings(
            account_scope,
            source_path,
            cwd,
            text_profile,
            &SourceSpellings::default(),
        )
    }

    /// Identify a configured source using its session's verified long names.
    pub fn with_spellings(
        account_scope: &str,
        source_path: &str,
        cwd: &Path,
        text_profile: LegacyTextProfile,
        spellings: &SourceSpellings,
    ) -> Result<Self, HistoryError> {
        if account_scope.trim().is_empty() {
            return Err(HistoryError::InvalidAccount);
        }
        if !identity_fits(account_scope)
            || !identity_fits(source_path)
            || cwd.as_os_str().len() > MAX_IDENTITY_BYTES
        {
            return Err(HistoryError::MappingReadLimit);
        }
        if !cwd.is_absolute() || source_path.trim().is_empty() {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        let path = spellings
            .normalized_source(source_path, cwd)
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        if !identity_fits(&path) {
            return Err(HistoryError::MappingReadLimit);
        }
        Ok(Self {
            account: account_scope.into(),
            path,
            profile: text_profile,
            spellings: spellings.clone(),
        })
    }

    pub fn validate_entry(
        &self,
        raw: crate::repair_json::RawEntry,
    ) -> Result<ValidatedEntry, ModelError> {
        ValidatedEntry::from_raw_with(raw, Path::new(&self.path), &self.spellings)
    }

    pub fn validate_stored(&self, row: &SyncEntry) -> Result<ValidatedEntry, ModelError> {
        ValidatedEntry::from_stored_with(row, Path::new(&self.path), &self.spellings)
    }

    pub fn validate_repair(
        &self,
        raw: crate::repair_json::RawRepair,
    ) -> Result<ValidatedRepair, ModelError> {
        ValidatedRepair::from_raw_with(raw, Path::new(&self.path), &self.spellings)
    }

    /// Reference text rules selected for this source when opening the storage session.
    pub fn text_profile(&self) -> LegacyTextProfile {
        self.profile
    }

    pub(super) fn repair_modes(
        &self,
        mode: MappingPathMode,
        entry: &ValidatedEntry,
    ) -> Result<Vec<PathMode<'static>>, HistoryError> {
        let keys = Keys::new(&self.path, mode, self.profile);
        if entry.account_scope() != self.account
            || keys.modes[0].key(entry.source_path()) != keys.requested[0]
        {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        Ok(keys.modes)
    }

    /// Select a file identity using the shipping relative-path spelling rules.
    pub fn file(self, relative_path: &str) -> Result<MappingFile, HistoryError> {
        if !identity_fits(relative_path) {
            return Err(HistoryError::MappingReadLimit);
        }
        if relative_path.trim().is_empty() {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        let relative =
            normalized_relative(relative_path).map_err(|_| HistoryError::UnresolvedMappingKey)?;
        Ok(MappingFile {
            source: self,
            relative,
        })
    }
}

/// A text-only database identity for one file in an explicitly selected source.
#[derive(Clone)]
pub struct MappingFile {
    pub(super) source: MappingSource,
    pub(super) relative: String,
}

struct Keys {
    modes: Vec<PathMode<'static>>,
    requested: Vec<String>,
}

/// When checking a source, the preceding account component already matches
/// exactly. When checking a file, these are the three source comparisons in
/// each qualified writer mode.
#[derive(Clone, Copy)]
struct ParentKey {
    display_is_stored: bool,
    display_is_requested: bool,
    stored_is_requested: bool,
}

const SAME_ACCOUNT: [ParentKey; 3] = [ParentKey {
    display_is_stored: true,
    display_is_requested: true,
    stored_is_requested: true,
}; 3];

impl Keys {
    fn new(path: &str, mode: MappingPathMode, profile: LegacyTextProfile) -> Self {
        let modes = match mode {
            MappingPathMode::Sensitive => vec![PathMode::Sensitive],
            MappingPathMode::Insensitive => {
                let maps = UPPERCASE.each_ref().map(PathMode::Insensitive);
                let preferred = crate::mapping::casing_index(profile);
                let mut modes = maps.to_vec();
                modes.swap(0, preferred);
                modes
            }
        };
        let requested = modes.iter().map(|m| m.key(path)).collect();
        Self { modes, requested }
    }

    /// Either the selected physical key and all plausible historical reads agree
    /// on this row, or this lookup must not report it present or absent.
    fn matches(
        &self,
        display: &str,
        stored: &str,
        parents: &[ParentKey; 3],
    ) -> Result<bool, HistoryError> {
        let selected = self.requested[0] == stored;
        let mut explained = false;
        for (i, (mode, query)) in self.modes.iter().zip(&self.requested).enumerate() {
            let projection = mode.key(display);
            let parent = parents[i];
            let wrote_pair = parent.display_is_stored && projection == stored;
            let requested_pair = parent.stored_is_requested && stored == query;
            let possible_alias = parent.display_is_requested && &projection == query;
            explained |= wrote_pair;
            if i == 0 && selected && !wrote_pair
                || !selected && (possible_alias || requested_pair)
                || selected && wrote_pair && !requested_pair
            {
                return Err(HistoryError::UnresolvedMappingKey);
            }
        }
        if explained {
            Ok(selected)
        } else {
            Err(HistoryError::UnresolvedMappingKey)
        }
    }
}

// Scope is the first physical column. CASE avoids reading a corrupt oversized
// account key (or a later field in an unrelated row) to decide membership.
const ACCOUNT: &str = "CASE WHEN typeof(account_scope)='text' AND octet_length(account_scope)<=?2 THEN account_scope END=?1 COLLATE BINARY";
const SQL_IDENTITY_BYTES: i64 = MAX_IDENTITY_BYTES as i64;
const TABLE: &str = "FROM main.sync_entries NOT INDEXED";

fn require_identity_widths(
    db: &Connection,
    predicate: &str,
    fields: [&str; 2],
    source: &MappingSource,
    key: Option<&str>,
) -> Result<(), HistoryError> {
    let invalid_type = fields.map(|f| format!("typeof({f})<>'text'")).join(" OR ");
    let too_wide = fields.map(|f| format!("octet_length({f})>?2")).join(" OR ");
    let sql = format!(
        "SELECT ({invalid_type}) {TABLE}
        WHERE CASE WHEN {predicate} THEN ({invalid_type} OR {too_wide}) ELSE 0 END LIMIT 1"
    );
    let mut stmt = db.prepare(&sql)?;
    let invalid: Option<bool> = if let Some(key) = key {
        stmt.query_row(params![source.account, SQL_IDENTITY_BYTES, key], |r| {
            r.get(0)
        })
        .optional()?
    } else {
        stmt.query_row(params![source.account, SQL_IDENTITY_BYTES], |r| r.get(0))
            .optional()?
    };
    if let Some(bad_type) = invalid {
        return Err(if bad_type {
            HistoryError::UnresolvedMappingKey
        } else {
            HistoryError::MappingReadLimit
        });
    }

    Ok(())
}

fn verify_source(
    db: &Connection,
    source: &MappingSource,
    keys: &Keys,
) -> Result<bool, HistoryError> {
    require_identity_widths(db, ACCOUNT, ["source_path", "source_key"], source, None)?;
    // Check displayed as well as physical keys. Just applying three casing maps
    // to the request misses old lowercase keys when the request is already uppercase.
    let mut stmt = db.prepare(&format!(
        "SELECT source_path,source_key {TABLE} WHERE {ACCOUNT}"
    ))?;
    let mut rows = stmt.query(params![source.account, SQL_IDENTITY_BYTES])?;
    let mut found = false;
    while let Some(row) = rows.next()? {
        let display = row
            .get_ref(0)?
            .as_str()
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        let stored = row
            .get_ref(1)?
            .as_str()
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        if source.spellings.excludes_retired(display, &source.path)
            && keys
                .modes
                .iter()
                .zip(&keys.requested)
                .all(|(mode, query)| stored != query && mode.key(stored) != *query)
            && !keys.matches(display, stored, &SAME_ACCOUNT)?
        {
            continue;
        }
        let normalized = source
            .spellings
            .normalized_source(display, Path::new(""))
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        found |= keys.matches(&normalized, stored, &SAME_ACCOUNT)?;
    }
    Ok(found)
}

// Read only SQLite metadata in this pass. Asking for even a small trailing
// column can materialize a preceding overflow field when SQLite decodes a row.
const ROW_WIDTH: &str="SELECT
 typeof(account_scope)='text' AND typeof(source_key)='text' AND typeof(relative_path_key)='text'
 AND typeof(source_path)='text' AND typeof(relative_path)='text' AND typeof(album_name)='text'
 AND typeof(asset_id) IN ('null','text') AND typeof(file_size)='integer'
 AND typeof(direction)='integer' AND typeof(status)='integer'
 AND typeof(last_write_time_utc)='text' AND octet_length(last_write_time_utc) IN (33,66)
 AND typeof(last_synchronized_at_utc)='text' AND octet_length(last_synchronized_at_utc) IN (33,66)
 AND (typeof(tombstone_expires_at_utc)='null' OR
      (typeof(tombstone_expires_at_utc)='text' AND octet_length(tombstone_expires_at_utc) IN (33,66))),
 octet_length(account_scope)+octet_length(source_path)+octet_length(source_key)
 +octet_length(relative_path)+octet_length(relative_path_key)+ifnull(octet_length(asset_id),0)
 +octet_length(album_name)+octet_length(last_write_time_utc)+octet_length(last_synchronized_at_utc)
 +ifnull(octet_length(tombstone_expires_at_utc),0)
 FROM main.sync_entries WHERE _rowid_=?";

/// At most one source proof lives on its worker's original connection. The
/// source check considered historical aliases from the whole account. Every
/// file in the source reproduced its physical key across all qualified modes.
/// No file names or rows are cached.
pub(super) struct ReadProof {
    source: MappingSource,
    version: i64,
    // Only needed when a deletion removes an entry from the partial asset index.
    asset_index_bounded: bool,
}

impl ReadProof {
    /// The upsert checked the width of the new primary key and touched one row.
    /// A different account cannot change this source's membership. Within the
    /// account, keep the proof only for a concordant write under the same label.
    pub(super) fn after_upsert(
        mut self,
        entry: &ValidatedEntry,
        concordant: bool,
        version: i64,
    ) -> Option<Self> {
        if self.version != version
            || (self.source.account == entry.account_scope()
                && (self.source.path != entry.source_path() || !concordant))
        {
            return None;
        }
        // The partial asset index spans every account.
        self.asset_index_bounded &= entry.asset_id().is_none_or(identity_fits);
        Some(self)
    }
}

// A lookup may encounter a neighboring B-tree record while seeking to the
// requested key. Only use the primary index if all of its keys are bounded,
// including those in other accounts. A wide key disables this optimization.
const PRIMARY_WIDTH: &str = "typeof(account_scope)<>'text' OR octet_length(account_scope)>?1
    OR typeof(source_key)<>'text' OR octet_length(source_key)>?1
    OR typeof(relative_path_key)<>'text' OR octet_length(relative_path_key)>?1";
const ASSET_WIDTH: &str = "typeof(asset_id) NOT IN ('text','null') OR octet_length(asset_id)>?1";

fn indexes_fit(db: &Connection, conditions: &[&str]) -> Result<bool, HistoryError> {
    let sql = format!(
        "SELECT NOT EXISTS(SELECT 1 {TABLE} WHERE {})",
        conditions.join(" OR ")
    );
    Ok(db.query_one(&sql, [SQL_IDENTITY_BYTES], |r| r.get(0))?)
}

fn charge(
    budget: &mut MappingReadBudget,
    width: &mut Statement<'_>,
    rowid: i64,
    utf16: bool,
) -> Result<(), HistoryError> {
    budget.max_rows = budget
        .max_rows
        .checked_sub(1)
        .ok_or(HistoryError::MappingReadLimit)?;
    let (valid, bytes) = width.query_row([rowid], |r| {
        Ok((r.get::<_, bool>(0)?, r.get::<_, Option<i64>>(1)?))
    })?;
    if !valid {
        return Err(HistoryError::Source(SnapshotError::InvalidValue(
            "sync_entries",
        )));
    }
    // SQLite stores up to two GiB per record, and at most three UTF-8 bytes
    // per UTF-16 code unit. Check before materializing any payload.
    let bytes = bytes.ok_or(HistoryError::Database)?;
    let charged = if utf16 { bytes + bytes / 2 } else { bytes };
    let charged = usize::try_from(charged)
        .ok()
        .and_then(|b| b.checked_add(size_of::<SyncEntry>()))
        .ok_or(HistoryError::MappingReadLimit)?;
    budget.max_bytes = budget
        .max_bytes
        .checked_sub(charged)
        .ok_or(HistoryError::MappingReadLimit)?;
    Ok(())
}

/// Check all stored columns before materializing a repair's original mapping.
pub(super) fn bound_repair_entry(
    db: &Connection,
    rowid: i64,
    max_bytes: usize,
) -> Result<(), HistoryError> {
    let utf16 = db
        .query_one("PRAGMA main.encoding", [], |r| r.get::<_, String>(0))?
        .starts_with("UTF-16");
    charge(
        &mut MappingReadBudget {
            max_rows: 1,
            max_bytes,
        },
        &mut db.prepare(ROW_WIDTH)?,
        rowid,
        utf16,
    )
}

const PAYLOAD: &str = "SELECT _rowid_,* FROM main.sync_entries WHERE _rowid_=?";
fn payload(stmt: &mut Statement<'_>, id: i64) -> Result<SyncEntry, HistoryError> {
    let mut rows = stmt.query([id])?;
    read_entry(rows.next()?.ok_or(HistoryError::Database)?).map_err(HistoryError::Source)
}

fn source_scope() -> String {
    format!("CASE WHEN {ACCOUNT} THEN source_key=?3 COLLATE BINARY ELSE 0 END")
}

/// Check source membership and historical file identity in this same committed
/// view or write reservation. Only matched ROWIDs reach the private visitor.
fn visit_matching(
    db: &Connection,
    source: &MappingSource,
    keys: &Keys,
    relative: Option<&Keys>,
    mut visit: impl FnMut(i64) -> Result<(), HistoryError>,
) -> Result<bool, HistoryError> {
    if !verify_source(db, source, keys)? {
        return Ok(true);
    }
    let scope = source_scope();
    require_identity_widths(
        db,
        &scope,
        ["relative_path", "relative_path_key"],
        source,
        Some(&keys.requested[0]),
    )?;
    let mut concordant = true;
    let mut last_origin: Option<String> = None;
    let mut source_modes = SAME_ACCOUNT;
    let mut stmt = db.prepare(&format!(
        "SELECT _rowid_,relative_path,relative_path_key,source_path {TABLE} WHERE {scope}"
    ))?;
    let mut rows = stmt.query(params![
        source.account,
        SQL_IDENTITY_BYTES,
        keys.requested[0]
    ])?;
    while let Some(row) = rows.next()? {
        let origin = row
            .get_ref(3)?
            .as_str()
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        if last_origin.as_deref() != Some(origin) {
            let normalized = source
                .spellings
                .normalized_source(origin, Path::new(""))
                .map_err(|_| HistoryError::UnresolvedMappingKey)?;
            for (i, mode) in keys.modes.iter().enumerate() {
                let original = mode.key(&normalized);
                source_modes[i] = ParentKey {
                    display_is_stored: original == keys.requested[0],
                    display_is_requested: original == keys.requested[i],
                    stored_is_requested: keys.requested[0] == keys.requested[i],
                };
            }
            last_origin = Some(origin.to_owned());
        }
        let display = row
            .get_ref(1)?
            .as_str()
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        let physical = row
            .get_ref(2)?
            .as_str()
            .map_err(|_| HistoryError::UnresolvedMappingKey)?;
        let display =
            normalized_relative(display).map_err(|_| HistoryError::UnresolvedMappingKey)?;
        if !keys.modes.iter().all(|mode| mode.key(&display) == physical) {
            concordant = false;
            // One shipping writer produced both components of a row's key.
            // Two individually explainable components can still be incompatible.
            if !keys
                .modes
                .iter()
                .zip(source_modes)
                .any(|(mode, parent)| parent.display_is_stored && mode.key(&display) == physical)
            {
                return Err(HistoryError::UnresolvedMappingKey);
            }
        }
        if let Some(query) = relative {
            if !query.matches(&display, physical, &source_modes)? {
                continue;
            }
        } else if keys.modes[0].key(&display) != physical {
            return Err(HistoryError::UnresolvedMappingKey);
        }
        let rowid = row.get::<_, i64>(0)?;
        visit(rowid)?;
    }
    Ok(concordant)
}

fn can_seek(proof: Option<&ReadProof>, source: &MappingSource, version: i64, query: &Keys) -> bool {
    proof.is_some_and(|p| p.source == *source && p.version == version)
        && query.requested.iter().all(|k| k == &query.requested[0])
}

/// A new mapping changes the primary and asset indexes. Check neighboring key
/// widths under the write reservation before letting SQLite maintain them.
pub(super) fn require_bounded_indexes(db: &Connection) -> Result<(), HistoryError> {
    if indexes_fit(db, &[PRIMARY_WIDTH, ASSET_WIDTH])? {
        Ok(())
    } else {
        Err(HistoryError::MappingReadLimit)
    }
}

/// Batch rekeys also seek the journal's primary index. Bound its neighboring
/// keys across all accounts before allowing those seeks in this transaction.
pub(super) fn require_bounded_journal_index(db: &Connection) -> Result<(), HistoryError> {
    let sql = format!(
        "SELECT EXISTS(SELECT 1 FROM main.sync_timestamp_repairs NOT INDEXED WHERE {PRIMARY_WIDTH})"
    );
    if db.query_one(&sql, [SQL_IDENTITY_BYTES], |r| r.get::<_, bool>(0))? {
        return Err(HistoryError::MappingReadLimit);
    }
    Ok(())
}

fn seek_file(
    db: &Connection,
    source: &MappingSource,
    keys: &Keys,
    query: &Keys,
) -> Result<Option<i64>, HistoryError> {
    Ok(db
        .query_row(
            "SELECT _rowid_ FROM main.sync_entries WHERE account_scope=?1 COLLATE BINARY
        AND source_key=?2 COLLATE BINARY AND relative_path_key=?3 COLLATE BINARY",
            params![source.account, keys.requested[0], query.requested[0]],
            |r| r.get(0),
        )
        .optional()?)
}

pub(super) struct DeleteSelection {
    pub rowid: Option<i64>,
    pub proof: Option<ReadProof>,
}

/// The caller owns an IMMEDIATE reservation through identity selection, index
/// maintenance and commit. A successful delete cannot introduce a new alias.
pub(super) fn select_delete(
    db: &rusqlite::Transaction<'_>,
    file: &MappingFile,
    mode: MappingPathMode,
    previous: Option<ReadProof>,
) -> Result<DeleteSelection, HistoryError> {
    let source = &file.source;
    let keys = Keys::new(&source.path, mode, source.profile);
    let relative = Keys::new(&file.relative, mode, source.profile);
    let version = db.query_one("PRAGMA main.data_version", [], |r| r.get(0))?;
    let cached = can_seek(previous.as_ref(), source, version, &relative);
    let (rowid, mut proof) = if cached {
        (seek_file(db, source, &keys, &relative)?, previous)
    } else {
        let mut found = None;
        let concordant = visit_matching(db, source, &keys, Some(&relative), |id| {
            if found.replace(id).is_some() {
                return Err(HistoryError::UnresolvedMappingKey);
            }
            Ok(())
        })?;
        let candidate = concordant.then(|| ReadProof {
            source: source.clone(),
            version,
            asset_index_bounded: false,
        });
        (found, candidate)
    };
    // The partial asset index changes only for a non-NULL asset. Its neighbours
    // also need to fit if this view has not already certified their keys.
    let check_asset = if let Some(id) = rowid
        && !proof.as_ref().is_some_and(|p| p.asset_index_bounded)
    {
        db.query_one(
            "SELECT typeof(asset_id)<>'null' FROM main.sync_entries WHERE _rowid_=?1",
            [id],
            |r| r.get::<_, bool>(0),
        )?
    } else {
        false
    };
    let required: &[&str] = match (cached, check_asset) {
        (false, true) => &[PRIMARY_WIDTH, ASSET_WIDTH],
        (false, false) => &[PRIMARY_WIDTH],
        (true, true) => &[ASSET_WIDTH],
        (true, false) => &[],
    };
    if !required.is_empty() && !indexes_fit(db, required)? {
        if rowid.is_some() {
            return Err(HistoryError::MappingReadLimit);
        }
        // A complete table walk proved absence without seeking the wide index.
        proof = None;
    } else if check_asset && let Some(p) = &mut proof {
        p.asset_index_bounded = true;
    }
    Ok(DeleteSelection { rowid, proof })
}

pub(super) fn source(
    db: &mut Connection,
    source: &MappingSource,
    mode: MappingPathMode,
    budget: MappingReadBudget,
    proof: &mut Option<ReadProof>,
) -> Result<Vec<SyncEntry>, HistoryError> {
    read(db, source, FileSelection::All, mode, budget, proof)
}

/// Continuation of a single source inventory. Unlike a synchronized-path
/// cursor even a checked deletion between receipts invalidates this view.
pub struct SourceCursor {
    view: SynchronizedPathView,
    changes: u64,
    first_rowid: i64,
}

/// In physical row order, including tombstones. Each entry carries the same
/// byte charge as a full source read. Never act on an incomplete inventory.
pub struct SourcePage {
    pub entries: Vec<(SyncEntry, usize)>,
    pub next: Option<SourceCursor>,
}

pub(super) fn source_page(
    db: &mut Connection,
    source: MappingSource,
    mode: MappingPathMode,
    cursor: Option<SourceCursor>,
    generation: &Arc<()>,
    proof: &mut Option<ReadProof>,
) -> Result<SourcePage, HistoryError> {
    const MAX_ROW: usize = 64 << 20;
    let tx = begin_history(db, TransactionBehavior::Deferred)?;
    let version = tx.query_one("PRAGMA main.data_version", [], |r| r.get(0))?;
    let changes = tx.total_changes();
    let keys = Keys::new(&source.path, mode, source.profile);
    let mut certify = false;
    let first = if let Some(cursor) = cursor {
        cursor.view.check(&source, generation, version)?;
        if cursor.changes != changes {
            return Err(HistoryError::MappingViewChanged);
        }
        cursor.first_rowid
    } else {
        require_read_catalog(&tx)?;
        // Validate every key before yielding rows. Decode every value before
        // the caller can finish its inventory, including excluded files.
        certify = visit_matching(&tx, &source, &keys, None, |_| Ok(()))?
            && indexes_fit(&tx, &[PRIMARY_WIDTH])?;
        i64::MIN
    };
    let utf16 = tx
        .query_one("PRAGMA main.encoding", [], |r| r.get::<_, String>(0))?
        .starts_with("UTF-16");
    let mut entries = Vec::new();
    let mut bytes = 0;
    let mut next = None;
    {
        let mut width = tx.prepare(ROW_WIDTH)?;
        let mut data = tx.prepare(PAYLOAD)?;
        let scope = source_scope();
        let mut stmt = tx.prepare(&format!(
            "SELECT _rowid_ {TABLE} WHERE _rowid_>=?4 AND {scope} ORDER BY _rowid_"
        ))?;
        let mut rows = stmt.query(params![
            source.account,
            SQL_IDENTITY_BYTES,
            keys.requested[0],
            first
        ])?;
        while let Some(row) = rows.next()? {
            let id = row.get(0)?;
            let mut budget = MappingReadBudget {
                max_rows: 1,
                max_bytes: MAX_ROW,
            };
            charge(&mut budget, &mut width, id, utf16)?;
            let cost = MAX_ROW - budget.max_bytes;
            if entries.len() == 512 || (!entries.is_empty() && bytes + cost > 1 << 20) {
                next = Some(SourceCursor {
                    view: SynchronizedPathView {
                        source: source.clone(),
                        generation: Arc::clone(generation),
                        version,
                    },
                    changes,
                    first_rowid: id,
                });
                break;
            }
            bytes += cost;
            entries.push((payload(&mut data, id)?, cost));
        }
    }
    tx.commit()?;
    if certify {
        *proof = Some(ReadProof {
            source,
            version,
            asset_index_bounded: false,
        });
    }
    Ok(SourcePage { entries, next })
}

/// Resume a validated upload-source scan on its original worker. Dropping this
/// cursor releases ordinary Rust values and does not leave a transaction open.
pub struct SynchronizedPathCursor {
    view: SynchronizedPathView,
    first_rowid: i64,
}

/// Binds cleanup to the validated source, its original actor and SQLite view.
#[derive(Clone)]
pub struct SynchronizedPathView {
    source: MappingSource,
    generation: Arc<()>,
    version: i64,
}

impl SynchronizedPathView {
    pub(super) fn check(
        &self,
        source: &MappingSource,
        generation: &Arc<()>,
        version: i64,
    ) -> Result<(), HistoryError> {
        if Arc::ptr_eq(generation, &self.generation)
            && self.version == version
            && self.source == *source
        {
            Ok(())
        } else {
            Err(HistoryError::MappingViewChanged)
        }
    }
}

/// One page of synchronized relative paths. `next` contains the first
/// unreturned row when the page fills. Enumeration order conveys no priority.
pub struct SynchronizedPathPage {
    pub paths: Vec<String>,
    pub next: Option<SynchronizedPathCursor>,
    pub view: SynchronizedPathView,
}

fn require_read_catalog(db: &Connection) -> Result<(), HistoryError> {
    let layout = inspect_catalog(db, 1).map_err(HistoryError::Source)?;
    if !layout.has_account_status || !layout.has_timestamp_repairs || !layout.has_owned_albums {
        return Err(HistoryError::Source(SnapshotError::UnsupportedSchema));
    }
    Ok(())
}

pub(super) fn synchronized_paths(
    db: &mut Connection,
    source: MappingSource,
    mode: MappingPathMode,
    cursor: Option<SynchronizedPathCursor>,
    generation: &Arc<()>,
    proof: &mut Option<ReadProof>,
) -> Result<SynchronizedPathPage, HistoryError> {
    const PAGE_ROWS: usize = 512;
    const PAGE_BYTES: usize = 1 << 20;
    let tx = begin_history(db, TransactionBehavior::Deferred)?;
    let version = tx.query_one("PRAGMA main.data_version", [], |r| r.get(0))?;
    let keys = Keys::new(&source.path, mode, source.profile);
    let mut certify = false;
    let first_rowid = if let Some(cursor) = cursor {
        cursor.view.check(&source, generation, version)?;
        cursor.first_rowid
    } else {
        require_read_catalog(&tx)?;
        let utf16 = tx
            .query_one("PRAGMA main.encoding", [], |r| r.get::<_, String>(0))?
            .starts_with("UTF-16");
        let mut width = tx.prepare(ROW_WIDTH)?;
        let mut data = tx.prepare(PAYLOAD)?;
        let concordant = visit_matching(&tx, &source, &keys, None, |id| {
            // The former source read admitted at most 64 MiB total. Keep its
            // maximum individual row and decode even tombstones before publishing
            // the first path, while retaining only one decoded record at a time.
            let mut row_budget = MappingReadBudget {
                max_rows: 1,
                max_bytes: 64 << 20,
            };
            charge(&mut row_budget, &mut width, id, utf16)?;
            payload(&mut data, id)?;
            Ok(())
        })?;
        certify = concordant && indexes_fit(&tx, &[PRIMARY_WIDTH])?;
        i64::MIN
    };

    // Both filters are behind the checked account/source scope. Use the table
    // rowid for the seek so a deleted earlier row cannot shift the next page.
    let mut paths = Vec::new();
    let mut bytes = 0;
    let mut next_rowid = None;
    {
        let scope = source_scope();
        let mut stmt = tx.prepare(&format!(
            "SELECT _rowid_,relative_path {TABLE} WHERE _rowid_>=?4
             AND CASE WHEN {scope} THEN status=?5 ELSE 0 END ORDER BY _rowid_"
        ))?;
        let mut rows = stmt.query(params![
            source.account,
            SQL_IDENTITY_BYTES,
            keys.requested[0],
            first_rowid,
            ifw_legacy::EntryStatus::Synchronized as i64
        ])?;
        while let Some(row) = rows.next()? {
            let path = row
                .get_ref(1)?
                .as_str()
                .map_err(|_| HistoryError::UnresolvedMappingKey)?;
            bytes += size_of::<String>() + path.len();
            if paths.len() == PAGE_ROWS || bytes > PAGE_BYTES {
                next_rowid = Some(row.get(0)?);
                break;
            }
            paths.push(path.to_owned());
        }
    }
    tx.commit()?;
    if certify {
        *proof = Some(ReadProof {
            source: source.clone(),
            version,
            asset_index_bounded: false,
        });
    }
    let view = SynchronizedPathView {
        source,
        generation: Arc::clone(generation),
        version,
    };
    Ok(SynchronizedPathPage {
        paths,
        next: next_rowid.map(|first_rowid| SynchronizedPathCursor {
            view: view.clone(),
            first_rowid,
        }),
        view,
    })
}
pub(super) fn file(
    db: &mut Connection,
    file: &MappingFile,
    mode: MappingPathMode,
    budget: MappingReadBudget,
    require_no_repair: bool,
    proof: &mut Option<ReadProof>,
) -> Result<Option<SyncEntry>, HistoryError> {
    Ok(read(
        db,
        &file.source,
        FileSelection::File(&file.relative, require_no_repair),
        mode,
        budget,
        proof,
    )?
    .pop())
}

/// A timestamp repair can survive deletion of its mapping. Check the physical
/// keys under the reader's snapshot or the writer's existing reservation.
pub(super) fn require_no_pending_journal(
    db: &Connection,
    account: &str,
    source: &str,
    relative: &str,
    mode: MappingPathMode,
) -> Result<(), HistoryError> {
    let fold = match mode {
        MappingPathMode::Sensitive => PathMode::Sensitive,
        MappingPathMode::Insensitive => PathMode::Insensitive(&UPPERCASE[2]),
    };
    crate::repair_identity::visit_candidate_journals(
        db,
        account,
        fold,
        &fold.key(source),
        &fold.key(relative),
        |_, _, _| Err(crate::repair_store::RepairError::UnresolvedKey),
    )
    .map_err(|error| match error {
        crate::repair_store::RepairError::Busy => HistoryError::Busy,
        crate::repair_store::RepairError::Database => HistoryError::Database,
        _ => HistoryError::UnresolvedMappingKey,
    })
}

enum FileSelection<'a> {
    All,
    File(&'a str, bool),
}

fn read(
    db: &mut Connection,
    source: &MappingSource,
    selection: FileSelection<'_>,
    mode: MappingPathMode,
    mut budget: MappingReadBudget,
    proof: &mut Option<ReadProof>,
) -> Result<Vec<SyncEntry>, HistoryError> {
    let tx = begin_history(db, TransactionBehavior::Deferred)?;
    let keys = Keys::new(&source.path, mode, source.profile);
    let relative = match selection {
        FileSelection::All => None,
        FileSelection::File(path, _) => Some(Keys::new(path, mode, source.profile)),
    };
    let utf16 = tx
        .query_one("PRAGMA main.encoding", [], |r| r.get::<_, String>(0))?
        .starts_with("UTF-16");
    let version: i64 = tx.query_one("PRAGMA main.data_version", [], |r| r.get(0))?;
    let cached = relative
        .as_ref()
        .is_some_and(|query| can_seek(proof.as_ref(), source, version, query));
    if !cached {
        require_read_catalog(&tx)?;
    }
    if let FileSelection::File(path, true) = selection {
        require_no_pending_journal(&tx, &source.account, &source.path, path, mode)?;
    }
    if let Some(query) = &relative
        && cached
    {
        let id = seek_file(&tx, source, &keys, query)?;
        let mut result = Vec::new();
        if let Some(id) = id {
            charge(&mut budget, &mut tx.prepare(ROW_WIDTH)?, id, utf16)?;
            result
                .try_reserve_exact(1)
                .map_err(|_| HistoryError::MappingReadLimit)?;
            result.push(payload(&mut tx.prepare(PAYLOAD)?, id)?);
        }
        tx.commit()?;
        return Ok(result);
    }
    let mut count = 0usize;
    let mut last = None;
    let concordant = {
        let mut width = tx.prepare(ROW_WIDTH)?;
        visit_matching(&tx, source, &keys, relative.as_ref(), |id| {
            charge(&mut budget, &mut width, id, utf16)?;
            count += 1;
            last = Some(id);
            Ok(())
        })?
    };
    let mut result = Vec::new();
    result
        .try_reserve_exact(count)
        .map_err(|_| HistoryError::MappingReadLimit)?;
    {
        let mut rows_by_id = tx.prepare(PAYLOAD)?;
        if relative.is_some() {
            if let Some(id) = last {
                result.push(payload(&mut rows_by_id, id)?);
            }
        } else if count != 0 {
            // SQLite orders the bounded keys using the database's original UTF-8,
            // UTF-16LE or UTF-16BE encoding. The sorter carries only rowid and key.
            let scope = source_scope();
            let mut stmt = tx.prepare(&format!(
                "SELECT _rowid_ {TABLE} WHERE {scope} ORDER BY relative_path_key COLLATE BINARY"
            ))?;
            let mut rows = stmt.query(params![
                source.account,
                SQL_IDENTITY_BYTES,
                keys.requested[0]
            ])?;
            while let Some(row) = rows.next()? {
                result.push(payload(&mut rows_by_id, row.get(0)?)?);
            }
        }
    }
    if result.len() != count {
        return Err(HistoryError::UnresolvedMappingKey);
    }
    let certify = concordant && indexes_fit(&tx, &[PRIMARY_WIDTH])?;
    tx.commit()?;
    if certify {
        *proof = Some(ReadProof {
            source: source.clone(),
            version,
            asset_index_bounded: false,
        });
    }
    Ok(result)
}
