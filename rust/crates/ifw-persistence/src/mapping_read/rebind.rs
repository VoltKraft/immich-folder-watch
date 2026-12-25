//! Change only a verified Linux source label in an existing, stopped v1 profile.
use super::{
    Keys, LegacyTextProfile, MappingPathMode, MappingReadBudget, MappingSource, PAYLOAD, ROW_WIDTH,
    SQL_IDENTITY_BYTES, TABLE, charge, source_scope, verify_source,
};
use crate::{
    backup::{BackupError, PinnedBackup},
    config_file::PrivateProfileWriter,
    initialization::{SourceJournal, admit_rebind, open_writer, stopped_wal},
    mapping::begin_write,
    pre_migration::inspect_existing,
    read_entry,
    recovery::page_digest,
    repair_identity::MAX_REPAIR_BYTES,
    repair_model::PathMode,
};
use rusqlite::{Connection, Transaction, params, types::ValueRef};
use safe_fs::FileObservation;
use sha2::{Digest, Sha256};
use std::{error::Error, ffi::OsStr, path::Path};

#[cfg(test)]
mod tests;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const MAIN: &str = "sync-state.db";
const CHANGED: &str = "the source mappings no longer match the proposed folder change";

/// Opaque, serializable evidence for the private settings receipt. A caller
/// must protect the receipt and separately authorize both filesystem names.
pub type SourceRebind = serde_json::Value;

struct Change {
    old: MappingSource,
    new: MappingSource,
    database: FileObservation,
    journal: SourceJournal,
}

impl Change {
    fn open(
        owner: &PrivateProfileWriter,
        scope: &str,
        old: &str,
        new: &str,
        replay: Option<&SourceRebind>,
    ) -> Result<Option<Self>> {
        owner.check_current()?;
        let source = |path: &str| -> Result<MappingSource> {
            // Linux uses case-sensitive keys, independent of the ICU version.
            let source = MappingSource::new(
                scope,
                path,
                Path::new("/"),
                LegacyTextProfile::IcuUnicode15_1,
            )?;
            if source.path != path {
                return Err("expected a normalized absolute source path".into());
            }
            Ok(source)
        };
        if scope.contains('\0') || old == new {
            return Err("invalid source change".into());
        }
        let (old, new) = (source(old)?, source(new)?);
        let directory = owner.directory();
        if !directory.entry_present(OsStr::new(MAIN))? {
            for suffix in ["-wal", "-shm", "-journal"] {
                if directory.entry_present(OsStr::new(&format!("{MAIN}{suffix}")))? {
                    return Err("missing database with retained journal files".into());
                }
            }
            return Ok(None);
        }
        let database = directory.observe_child_file(OsStr::new(MAIN))?;
        let path = owner.profile().logical_path().join(MAIN);
        let (journal, interrupted) = match SourceJournal::detect(&path) {
            Ok(mode) => (mode, None),
            Err(BackupError::UnsafeJournal)
                if replay.is_some()
                    && SourceJournal::observe_files(&path)? == SourceJournal::Rollback =>
            {
                (SourceJournal::Rollback, replay)
            }
            Err(error) => return Err(error.into()),
        };
        if journal == SourceJournal::Wal {
            crate::initialization::committed_wal::verify(directory)?;
        }
        let change = Self {
            old,
            new,
            database,
            journal,
        };
        change.check(owner)?;
        if let Some(plan) = interrupted {
            admit_rebind(owner, |recovered| {
                if change.verified_state(recovered, plan)? {
                    return Err(CHANGED.into());
                }
                Ok(())
            })?;
            change.check(owner)?;
        }
        Ok(Some(change))
    }

    fn check(&self, owner: &PrivateProfileWriter) -> Result<()> {
        owner.check_current()?;
        if owner.directory().single_link_identity(OsStr::new(MAIN))? != self.database.identity() {
            return Err(CHANGED.into());
        }
        Ok(())
    }

    fn state(
        &self,
        db: &Connection,
        replay: Option<&SourceRebind>,
    ) -> Result<Option<(bool, SourceRebind)>> {
        let version = db.query_one("PRAGMA main.user_version", [], |row| row.get::<_, i64>(0))?;
        if version != 1 {
            return Err("expected an initialized v1 database".into());
        }
        let layout = inspect_existing(db, version)?;
        if !layout.has_account_status || !layout.has_owned_albums || !layout.has_timestamp_repairs {
            return Err("incomplete v1 database".into());
        }
        // A journal or ownership record can survive its last mapping.
        let blocked: bool = db.query_one(
            "SELECT EXISTS(SELECT 1 FROM main.sync_timestamp_repairs
                          WHERE account_scope=?1 AND (typeof(source_key)<>'text' OR source_key IN (?2,?3)))
                 OR EXISTS(SELECT 1 FROM main.owned_albums
                          WHERE account_scope=?1 AND (typeof(source_key)<>'text' OR source_key IN (?2,?3)))",
            params![self.old.account, self.old.path, self.new.path],
            |r| r.get(0),
        )?;
        if blocked {
            return Err("source has pending timestamp repairs or owned albums".into());
        }
        let has_rows = |s: &MappingSource| {
            verify_source(
                db,
                s,
                &Keys::new(&s.path, MappingPathMode::Sensitive, s.profile),
            )
        };
        let (source, applied) = match (has_rows(&self.old)?, has_rows(&self.new)?) {
            (false, false) => return Ok(None),
            (true, false) => (&self.old, false),
            (false, true) if replay.is_some() => (&self.new, true),
            (_, true) => return Err("destination already has transfer history".into()),
        };
        // A journal can affect unrelated accounts even when every selected
        // mapping matches. Bind all pre-change pages. After commit the pager
        // image necessarily differs, so authenticate the saved digest against
        // the unchanged row values instead of expecting the old pages again.
        let original_pages = match (self.journal, applied) {
            (SourceJournal::Rollback, false) => Some(page_digest(db, None)?),
            (SourceJournal::Rollback, true) => Some(serde_json::from_value(
                replay.ok_or(CHANGED)?["originalPages"].clone(),
            )?),
            _ => None,
        };
        Ok(Some((applied, self.snapshot(db, source, original_pages)?)))
    }

    fn snapshot(
        &self,
        db: &Connection,
        source: &MappingSource,
        original_pages: Option<[u8; 32]>,
    ) -> Result<SourceRebind> {
        let mut digest = Sha256::new();
        digest.update(b"ifw-source-rebind-v1");
        digest.update(self.database.identity().to_bytes());
        digest.update(self.database.recorded_generation()?.unwrap_or_default());
        if let Some(pages) = original_pages {
            digest.update(pages);
        }
        for text in [&source.account, &self.old.path, &self.new.path] {
            hash_text(&mut digest, text.as_bytes());
        }
        // The shipping catalog fixes the column order. Hash the raw SQLite
        // values, including the rowid and exact timestamp spelling. The only
        // permitted difference is *both* source columns moving together from
        // the first label to the second. Require their exact values below.
        let utf16 = db
            .query_one("PRAGMA main.encoding", [], |r| r.get::<_, String>(0))?
            .starts_with("UTF-16");
        let mut width = db.prepare(ROW_WIDTH)?;
        let mut payload = db.prepare(PAYLOAD)?;
        let mut ids = db.prepare(&format!(
            "SELECT _rowid_ {TABLE} WHERE {} ORDER BY _rowid_",
            source_scope()
        ))?;
        let mut rows = ids.query(params![source.account, SQL_IDENTITY_BYTES, source.path])?;
        let mut count = 0usize;
        while let Some(id) = rows.next()? {
            let id: i64 = id.get(0)?;
            charge(
                &mut MappingReadBudget {
                    max_rows: 1,
                    max_bytes: MAX_REPAIR_BYTES,
                },
                &mut width,
                id,
                utf16,
            )?;
            let mut selected = payload.query([id])?;
            let row = selected.next()?.ok_or(CHANGED)?;
            let entry = read_entry(row)?;
            if entry.source_path != source.path
                || entry.source_key != source.path
                || !source.validate_stored(&entry)?.matches_stored_key(
                    &source.account,
                    &source.path,
                    &entry.relative_path_key,
                    PathMode::Sensitive,
                )
            {
                return Err(CHANGED.into());
            }
            for column in 0..row.as_ref().column_count() {
                if matches!(column, 2 | 3) {
                    continue;
                }
                match row.get_ref(column)? {
                    ValueRef::Null => digest.update([0]),
                    ValueRef::Integer(value) => {
                        digest.update([1]);
                        digest.update(value.to_be_bytes());
                    }
                    ValueRef::Text(text) => {
                        digest.update([2]);
                        hash_text(&mut digest, text);
                    }
                    _ => return Err(CHANGED.into()),
                }
            }
            count += 1;
        }
        if count == 0 {
            return Err(CHANGED.into());
        }
        let sha256: [u8; 32] = digest.finalize().into();
        Ok(serde_json::json!({"rows": count, "sha256": sha256, "originalPages": original_pages}))
    }

    fn verified_state(&self, db: &Connection, plan: &SourceRebind) -> Result<bool> {
        let (applied, observed) = self.state(db, Some(plan))?.ok_or(CHANGED)?;
        if &observed != plan {
            return Err(CHANGED.into());
        }
        Ok(applied)
    }

    fn relabel(&self, tx: &Transaction<'_>) -> Result<()> {
        tx.execute(
            "UPDATE main.sync_entries SET source_path=?3,source_key=?3
             WHERE account_scope=?1 AND source_path=?2 AND source_key=?2",
            params![self.old.account, self.old.path, self.new.path],
        )?;
        Ok(())
    }

    fn commit_change(
        &self,
        owner: &PrivateProfileWriter,
        tx: Transaction<'_>,
        plan: &SourceRebind,
    ) -> Result<()> {
        if !self.verified_state(&tx, plan)? {
            return Err(CHANGED.into());
        }
        self.check(owner)?;
        tx.commit()?;
        self.check(owner)
    }
}

fn hash_text(digest: &mut Sha256, text: &[u8]) {
    digest.update((text.len() as u64).to_be_bytes());
    digest.update(text);
}

impl PrivateProfileWriter {
    /// Capture one account's mappings before replacing a verified portal grant
    /// with the direct path to the same folder. Both names must be normalized
    /// absolute paths. The caller excludes other writers, keeps the private
    /// directory stable and closes all SQLite connections first. No database or
    /// no affected history returns None. Conflicting history requires review.
    pub fn plan_source_rebind(
        &self,
        scope: &str,
        old: &str,
        new: &str,
    ) -> Result<Option<SourceRebind>> {
        let Some(change) = Change::open(self, scope, old, new, None)? else {
            return Ok(None);
        };
        let path = self.profile().logical_path().join(MAIN);
        let db = match change.journal {
            SourceJournal::QuiescentWal => stopped_wal::open_immutable(&path)?,
            mode => PinnedBackup::read_view(&path, mode == SourceJournal::Wal)?.0,
        };
        let state = change.state(&db, None)?;
        change.check(self)?;
        Ok(state.map(|(_, plan)| plan))
    }

    /// Apply the saved plan under the same ownership and path requirements as
    /// planning. Retain the receipt on error. Replaying a committed transition
    /// succeeds only if every affected row still matches the expected result.
    pub fn apply_source_rebind(
        &self,
        scope: &str,
        old: &str,
        new: &str,
        plan: &SourceRebind,
    ) -> Result<()> {
        let change = Change::open(self, scope, old, new, Some(plan))?.ok_or(CHANGED)?;
        let path = self.profile().logical_path().join(MAIN);
        if change.journal == SourceJournal::QuiescentWal {
            // Refuse stale evidence before giving SQLite permission to create
            // new sidecars. Repeat the check under the write reservation.
            change.verified_state(&stopped_wal::open_immutable(&path)?, plan)?;
            change.check(self)?;
        }
        let mut db = open_writer(&path, change.journal).map_err(|e| e.to_string())?;
        let tx = begin_write(&mut db)?;
        change.check(self)?;
        if change.verified_state(&tx, plan)? {
            change.check(self)?;
            tx.commit()?;
            return change.check(self);
        }
        change.check(self)?;
        change.relabel(&tx)?;
        change.commit_change(self, tx, plan)
    }
}
