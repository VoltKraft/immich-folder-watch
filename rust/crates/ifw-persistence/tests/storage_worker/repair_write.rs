use super::{Database, logical_cwd, state_rows};
use ifw_persistence::{
    account_history::HistoryError,
    config_yaml::LegacyTextProfile,
    repair_json::decode_repair,
    repair_model::ValidatedRepair,
    repair_store::RepairError,
    worker::{MappingPathMode, MappingReadBudget, MappingSource, ReceiptError, StorageWorker},
};
use rusqlite::{Connection, params};
use std::{path::Path, time::Duration};

const OLD: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;
const NEW: LegacyTextProfile = LegacyTextProfile::IcuUnicode17_0;
const BUDGET: MappingReadBudget = MappingReadBudget {
    max_rows: 64,
    max_bytes: 1_048_576,
};

fn original(db: &Connection, cwd: &Path) -> ValidatedRepair {
    let json: String = db
        .query_one("SELECT repair_json FROM sync_timestamp_repairs", [], |r| {
            r.get(0)
        })
        .unwrap();
    ValidatedRepair::from_raw(decode_repair(&json, |_| None).unwrap(), cwd).unwrap()
}

fn scope(repair: &ValidatedRepair, cwd: &Path) -> MappingSource {
    let entry = repair.original_entry();
    MappingSource::new(entry.account_scope(), entry.source_path(), cwd, NEW).unwrap()
}

#[test]
fn queued_save_repeat_and_clear_preserve_the_original_mapping_and_standalone_journal() {
    let fixture = Database::new();
    let db = fixture.open();
    let repair = original(&db, logical_cwd());
    let entry = repair.original_entry();
    let scope = || scope(&repair, logical_cwd());
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let list = || {
        handle
            .try_get_timestamp_repairs(scope(), BUDGET, None, |_| None)
            .unwrap()
            .wait()
            .unwrap()
    };
    let clear = || {
        handle
            .try_complete_timestamp_repair(scope(), repair.clone(), None, None, |_| None)
            .unwrap()
    };
    let save = || {
        handle
            .try_save_timestamp_repair(scope(), repair.clone(), None, |_| None)
            .unwrap()
    };
    let rows = state_rows(&db, "sync_entries");
    clear().wait().unwrap();
    let first = save();
    let repeat = save();
    first.wait().unwrap();
    repeat.wait().unwrap();
    let pending = state_rows(&db, "sync_timestamp_repairs");
    save().wait().unwrap();
    assert_eq!(state_rows(&db, "sync_timestamp_repairs"), pending);
    assert_eq!(state_rows(&db, "sync_entries"), rows);
    assert_eq!(list().len(), 1);
    let file = || scope().file(entry.relative_path()).unwrap();
    assert!(handle.try_delete_mapping(file()).unwrap().wait().unwrap());
    assert!(
        handle
            .try_get_mapping(file(), BUDGET)
            .unwrap()
            .wait()
            .unwrap()
            .is_none()
    );
    assert_eq!(list().len(), 1);
    let failure = handle
        .try_complete_timestamp_repair(scope(), repair.clone(), Some(entry.clone()), None, |_| None)
        .unwrap()
        .wait();
    assert_eq!(
        failure,
        Err(ReceiptError::History(HistoryError::RepairWrite(
            RepairError::MappingChanged
        )))
    );
    assert_eq!(state_rows(&db, "sync_timestamp_repairs"), pending);
    clear().wait().unwrap();
    clear().wait().unwrap();
    assert!(list().is_empty());
    save().wait().unwrap();
    assert_eq!(list().len(), 1);
    assert_eq!(worker.shutdown().unwrap().failed_writes, 1);
}

#[test]
fn external_update_and_busy_commit_preserve_the_entire_pending_transaction() {
    let fixture = Database::new();
    let db = fixture.open();
    let repair = original(&db, logical_cwd());
    let entry = repair.original_entry();
    let updated = entry.with_last_write_time_utc(repair.last_write_time_utc());
    let scope = || scope(&repair, logical_cwd());
    let writer = fixture.open();
    writer.busy_timeout(Duration::ZERO).unwrap();
    let worker = StorageWorker::start_with_path_mode(writer, MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let point = || {
        handle
            .try_get_mapping(scope().file(entry.relative_path()).unwrap(), BUDGET)
            .unwrap()
            .wait()
            .unwrap()
            .unwrap()
    };
    let finish = || {
        handle
            .try_complete_timestamp_repair(
                scope(),
                repair.clone(),
                Some(updated.clone()),
                None,
                |_| None,
            )
            .unwrap()
            .wait()
    };
    let entries = state_rows(&db, "sync_entries");
    let journals = state_rows(&db, "sync_timestamp_repairs");
    let initial = point();
    db.execute(
        "UPDATE sync_entries SET file_size=file_size+1 WHERE _rowid_=?",
        [initial.rowid],
    )
    .unwrap();
    assert_eq!(
        finish(),
        Err(ReceiptError::History(HistoryError::RepairWrite(
            RepairError::MappingChanged
        )))
    );
    assert_eq!(point().file_size, initial.file_size + 1);
    db.execute(
        "UPDATE sync_entries SET file_size=file_size-1 WHERE _rowid_=?",
        [initial.rowid],
    )
    .unwrap();
    db.execute_batch("BEGIN").unwrap();
    assert_eq!(state_rows(&db, "sync_entries"), entries);
    assert_eq!(finish(), Err(ReceiptError::History(HistoryError::Busy)));
    db.execute_batch("ROLLBACK").unwrap();
    assert_eq!(state_rows(&db, "sync_entries"), entries);
    assert_eq!(state_rows(&db, "sync_timestamp_repairs"), journals);
    finish().unwrap();
    finish().unwrap();
    assert_eq!(point().rowid, initial.rowid);
    assert_eq!(point().last_write_time_utc, updated.last_write_time_utc());
    assert!(state_rows(&db, "sync_timestamp_repairs").is_empty());
    assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
}

#[test]
fn writes_require_the_same_scoped_source_and_filename_under_the_active_reader() {
    let fixture = Database::new();
    let db = fixture.open();
    let donor = original(&db, logical_cwd());
    db.execute_batch("DELETE FROM sync_timestamp_repairs; DELETE FROM sync_entries")
        .unwrap();
    let mut raw = decode_repair(&donor.encode_json(), |_| None).unwrap();
    let source_dir = Path::new(if cfg!(windows) { r"C:\IFW" } else { "/IFW" }).join("album");
    let path = source_dir.to_str().unwrap();
    let entry = raw.original_entry.as_mut().unwrap();
    entry.source_path = Some(path.to_owned());
    entry.relative_path = Some("ƛ".to_owned());
    let stored = ValidatedRepair::from_raw(raw.clone(), logical_cwd()).unwrap();
    raw.original_entry.as_mut().unwrap().relative_path = Some("Ƛ".to_owned());
    let alias = ValidatedRepair::from_raw(raw.clone(), logical_cwd()).unwrap();
    let account = stored.original_entry().account_scope();
    db.execute(
        "INSERT INTO sync_timestamp_repairs VALUES(?1,?2,?3,?4)",
        params![
            account,
            path.to_ascii_uppercase(),
            "Ƛ",
            stored.encode_json()
        ],
    )
    .unwrap();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let handle = worker.handle();
    let source = |profile| MappingSource::new(account, path, logical_cwd(), profile).unwrap();
    let clear = |repair: &ValidatedRepair, selected| {
        handle
            .try_complete_timestamp_repair(selected, repair.clone(), None, None, |_| None)
            .unwrap()
            .wait()
    };
    let initial = state_rows(&db, "sync_timestamp_repairs");
    assert_eq!(
        clear(&alias, source(OLD)),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert!(
        handle
            .try_save_timestamp_repair(source(OLD), alias.clone(), None, |_| None)
            .unwrap()
            .wait()
            .is_err()
    );
    let wrong = MappingSource::new(account, "other-source", logical_cwd(), NEW).unwrap();
    assert_eq!(
        clear(&alias, wrong),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert_eq!(state_rows(&db, "sync_timestamp_repairs"), initial);
    clear(&alias, source(NEW)).unwrap();
    // An older writer produced the unchanged relative key. Listing and then
    // clearing the exact original spelling is legitimate on the newer reader.
    db.execute(
        "INSERT INTO sync_timestamp_repairs VALUES(?1,?2,?3,?4)",
        params![
            account,
            path.to_ascii_uppercase(),
            "ƛ",
            stored.encode_json()
        ],
    )
    .unwrap();
    let records = handle
        .try_get_timestamp_repairs(source(NEW), BUDGET, None, |_| None)
        .unwrap()
        .wait()
        .unwrap();
    assert_eq!(records.len(), 1);
    clear(&records[0], source(NEW)).unwrap();
    assert!(state_rows(&db, "sync_timestamp_repairs").is_empty());
    assert_eq!(worker.shutdown().unwrap().failed_writes, 3);
}

#[test]
fn historical_writer_must_agree_on_the_callers_original_source_spelling() {
    let fixture = Database::new();
    let db = fixture.open();
    let mut raw = decode_repair(&original(&db, logical_cwd()).encode_json(), |_| None).unwrap();
    let root = Path::new(if cfg!(windows) { r"C:\IFW" } else { "/IFW" });
    let selected = root.join("ƛ");
    let physical = root.join("Ƛ");
    let entry = raw.original_entry.as_mut().unwrap();
    entry.source_path = Some(physical.to_str().unwrap().into());
    entry.relative_path = Some("file".into());
    let repair = ValidatedRepair::from_raw(raw.clone(), root).unwrap();
    let account = repair.original_entry().account_scope();
    let scope = || MappingSource::new(account, selected.to_str().unwrap(), root, NEW).unwrap();
    db.execute_batch("DELETE FROM sync_entries; DELETE FROM sync_timestamp_repairs")
        .unwrap();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let handle = worker.handle();
    let save = || {
        handle
            .try_save_timestamp_repair(scope(), repair.clone(), None, |_| None)
            .unwrap()
            .wait()
    };
    let clear = |r: &ValidatedRepair| {
        handle
            .try_complete_timestamp_repair(scope(), r.clone(), None, None, |_| None)
            .unwrap()
            .wait()
    };
    // The payload key alone would let an older writer treat the requested
    // directory as a different source. Refuse both a fresh and an existing row.
    assert_eq!(
        save(),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    db.execute(
        "INSERT INTO sync_timestamp_repairs VALUES(?1,?2,'FILE',?3)",
        params![account, physical.to_str(), repair.encode_json()],
    )
    .unwrap();
    let before = state_rows(&db, "sync_timestamp_repairs");
    assert_eq!(
        save(),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert_eq!(
        clear(&repair),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert_eq!(state_rows(&db, "sync_timestamp_repairs"), before);
    // This relative key excludes the older writer, so every writer of the
    // physical pair did identify the caller's configured source.
    raw.original_entry.as_mut().unwrap().relative_path = Some("ƛ".into());
    let proven = ValidatedRepair::from_raw(raw, root).unwrap();
    db.execute(
        "UPDATE sync_timestamp_repairs SET relative_path_key='Ƛ',repair_json=?",
        [proven.encode_json()],
    )
    .unwrap();
    clear(&proven).unwrap();
    assert_eq!(worker.shutdown().unwrap().failed_writes, 3);
}

#[test]
fn journal_context_and_bounded_values_are_checked_before_any_write() {
    let fixture = Database::new();
    let db = fixture.open();
    let donor = original(&db, logical_cwd());
    let mut raw = decode_repair(&donor.encode_json(), |_| None).unwrap();
    raw.original_entry.as_mut().unwrap().source_path = Some("offline".into());
    let repair = ValidatedRepair::from_raw(raw.clone(), logical_cwd()).unwrap();
    let account = repair.original_entry().account_scope();
    let mut json = serde_json::from_str::<serde_json::Value>(&repair.encode_json()).unwrap();
    json["OriginalEntry"]["SourcePath"] = "offline".into();
    db.execute_batch("DELETE FROM sync_entries; DELETE FROM sync_timestamp_repairs")
        .unwrap();
    db.execute(
        "INSERT INTO sync_timestamp_repairs VALUES(?1,?2,?3,?4)",
        params![
            account,
            repair.original_entry().source_path(),
            repair.original_entry().relative_path(),
            json.to_string()
        ],
    )
    .unwrap();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let clear = |cwd| {
        handle
            .try_complete_timestamp_repair(
                scope(&repair, logical_cwd()),
                repair.clone(),
                None,
                cwd,
                |_| None,
            )
            .unwrap()
    };
    let rows = state_rows(&db, "sync_timestamp_repairs");
    assert!(matches!(
        clear(None).wait(),
        Err(ReceiptError::History(HistoryError::RepairModel(_)))
    ));
    assert_eq!(state_rows(&db, "sync_timestamp_repairs"), rows);
    clear(Some(logical_cwd().to_owned())).wait().unwrap();
    assert!(state_rows(&db, "sync_timestamp_repairs").is_empty());
    raw.original_entry.as_mut().unwrap().album_name = Some(" ".repeat(2 * 1024 * 1024 + 1) + "A");
    let large = ValidatedRepair::from_raw(raw, logical_cwd()).unwrap();
    let rejected = || {
        handle
            .try_save_timestamp_repair(scope(&large, logical_cwd()), large.clone(), None, |_| None)
            .unwrap()
    };
    assert_eq!(
        rejected().wait(),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    );
    drop(rejected());
    assert_eq!(worker.shutdown().unwrap().failed_writes, 3);
    assert!(state_rows(&db, "sync_timestamp_repairs").is_empty());
}

#[test]
fn disjoint_physical_journals_are_skipped_before_their_payloads_are_read() {
    let fixture = Database::new();
    let db = fixture.open();
    let repair = original(&db, logical_cwd());
    let entry = repair.original_entry();
    let source = entry.source_path();
    let relative = entry.relative_path();
    let account = entry.account_scope();
    db.execute("DELETE FROM sync_timestamp_repairs", [])
        .unwrap();
    let other_source = logical_cwd().join("different");
    let mut local = serde_json::from_str::<serde_json::Value>(&repair.encode_json()).unwrap();
    local["CreationTimeUtc"] = "2024-02-29T12:00:00".into();
    for (s, r, json) in [
        (other_source.to_str().unwrap(), relative, "{".to_owned()),
        (source, "other-file", local.to_string()),
        (source, "large-file", "X".repeat(4 * 1024 * 1024)),
    ] {
        db.execute(
            "INSERT INTO sync_timestamp_repairs VALUES(?1,?2,?3,?4)",
            params![account, s, r, json],
        )
        .unwrap();
    }
    let before = state_rows(&db, "sync_timestamp_repairs");
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let save = || {
        handle
            .try_save_timestamp_repair(scope(&repair, logical_cwd()), repair.clone(), None, |_| {
                panic!("unrelated offset callback")
            })
            .unwrap()
            .wait()
    };
    let clear = || {
        handle
            .try_complete_timestamp_repair(
                scope(&repair, logical_cwd()),
                repair.clone(),
                None,
                None,
                |_| panic!("unrelated offset callback"),
            )
            .unwrap()
            .wait()
    };
    save().unwrap();
    save().unwrap();
    clear().unwrap();
    clear().unwrap();
    assert_eq!(state_rows(&db, "sync_timestamp_repairs"), before);
    db.execute(
        "INSERT INTO sync_timestamp_repairs VALUES(?1,?2,?3,'{')",
        params![account, source, relative],
    )
    .unwrap();
    assert!(matches!(
        clear(),
        Err(ReceiptError::History(HistoryError::RepairDecode(_)))
    ));
    db.execute("UPDATE sync_timestamp_repairs SET repair_json=CAST(zeroblob(4194304) AS TEXT) WHERE account_scope=?1 AND source_key=?2 AND relative_path_key=?3",params![account,source,relative]).unwrap();
    assert_eq!(
        save(),
        Err(ReceiptError::History(HistoryError::RepairWrite(
            RepairError::InvalidStoredValue
        )))
    );
    assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
}

#[test]
fn absent_repair_accepts_the_active_file_identity_and_keeps_other_mappings() {
    let fixture = Database::new();
    let db = fixture.open();
    let mut raw = decode_repair(&original(&db, logical_cwd()).encode_json(), |_| None).unwrap();
    db.execute("DELETE FROM sync_timestamp_repairs", [])
        .unwrap();
    raw.original_entry.as_mut().unwrap().relative_path = Some("ƛ".into());
    let repair = ValidatedRepair::from_raw(raw.clone(), logical_cwd()).unwrap();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let handle = worker.handle();
    let finish = |name: &str| {
        let mut update = raw.clone();
        update.original_entry.as_mut().unwrap().relative_path = Some(name.into());
        let updated = ValidatedRepair::from_raw(update, logical_cwd()).unwrap();
        handle
            .try_complete_timestamp_repair(
                scope(&repair, logical_cwd()),
                repair.clone(),
                Some(updated.original_entry().clone()),
                None,
                |_| None,
            )
            .unwrap()
            .wait()
    };
    let before = state_rows(&db, "sync_entries");
    finish("Ƛ").unwrap();
    assert_eq!(
        finish(&"x".repeat(131_073)),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    );

    assert_eq!(
        finish("different"),
        Err(ReceiptError::History(HistoryError::RepairWrite(
            RepairError::WrongIdentity
        )))
    );
    assert_eq!(state_rows(&db, "sync_entries"), before);
    assert!(state_rows(&db, "sync_timestamp_repairs").is_empty());
    assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
}

#[test]
fn conflicting_journal_precedes_mapping_payload_and_write_index_budgets() {
    let fixture = Database::new();
    let db = fixture.open();
    let repair = original(&db, logical_cwd());
    let entry = repair.original_entry();
    let mut raw = decode_repair(&repair.encode_json(), |_| None).unwrap();
    raw.content_sha256 = Some("5A".repeat(32));
    let conflict = ValidatedRepair::from_raw(raw, logical_cwd()).unwrap();
    db.execute(
        "UPDATE sync_entries SET album_name=CAST(zeroblob(4194304) AS TEXT)
                WHERE account_scope=?1 AND source_path=?2 AND relative_path=?3",
        params![
            entry.account_scope(),
            entry.source_path(),
            entry.relative_path()
        ],
    )
    .unwrap();
    db.execute("INSERT INTO sync_timestamp_repairs VALUES('different','source',CAST(zeroblob(262144) AS TEXT),'{}')",[]).unwrap();
    let before = state_rows(&db, "sync_timestamp_repairs");
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let complete = |r: &ValidatedRepair, update| {
        handle
            .try_complete_timestamp_repair(scope(r, logical_cwd()), r.clone(), update, None, |_| {
                None
            })
            .unwrap()
            .wait()
    };
    for update in [None, Some(entry.clone())] {
        assert_eq!(
            complete(&conflict, update),
            Err(ReceiptError::History(HistoryError::RepairWrite(
                RepairError::JournalConflict
            )))
        );
    }
    let mut big = decode_repair(&repair.encode_json(), |_| None).unwrap();
    big.original_entry.as_mut().unwrap().album_name = Some("x".repeat(2 * 1_048_576 + 1));
    let update = ValidatedRepair::from_raw(big, logical_cwd()).unwrap();
    assert_eq!(
        complete(&conflict, Some(update.original_entry().clone())),
        Err(ReceiptError::History(HistoryError::RepairWrite(
            RepairError::JournalConflict
        )))
    );
    // A matching clear would actually delete from the oversized index.
    assert_eq!(
        complete(&repair, None),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    );
    assert_eq!(before, state_rows(&db, "sync_timestamp_repairs"));
    assert_eq!(worker.shutdown().unwrap().failed_writes, 4);
}

#[test]
#[cfg(windows)]
fn short_shaped_literal_reopens_its_mapping_and_pending_repair_only_with_native_evidence() {
    use ifw_persistence::{
        repair_json::{RawEntry, RawRepair},
        repair_model::{SourceSpellings, ValidatedEntry},
    };
    let fixture = Database::new();
    let leaf = fixture.0.join("TEST~7");
    std::fs::create_dir(&leaf).unwrap();
    let path = safe_fs::existing_legacy_long_path(&leaf).unwrap();
    let display = path.to_str().unwrap();
    let raw = RawEntry {
        account_scope: Some("literal camera".into()),
        source_path: Some(display.into()),
        relative_path: Some("photo.jpg".into()),
        album_name: Some("Camera".into()),
        asset_id: Some("id".into()),
        ..RawEntry::default()
    };
    assert!(ValidatedEntry::from_raw(raw.clone(), &path).is_err());
    let source = || {
        let names = SourceSpellings::capture([display].into_iter());
        MappingSource::with_spellings("literal camera", display, &path, OLD, &names).unwrap()
    };
    let original = source().validate_entry(raw.clone()).unwrap();
    let raw_repair = RawRepair {
        original_entry: Some(raw),
        content_sha256: Some("ab".repeat(32)),
        ..RawRepair::default()
    };
    let repair = source().validate_repair(raw_repair.clone()).unwrap();
    let worker = StorageWorker::start(fixture.open()).unwrap();
    let handle = worker.handle();
    handle.try_upsert_mapping(original).unwrap().wait().unwrap();
    handle
        .try_save_timestamp_repair(source(), repair, None, |_| None)
        .unwrap()
        .wait()
        .unwrap();
    assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
    let worker = StorageWorker::start(fixture.open()).unwrap();
    let handle = worker.handle();
    let listed = handle
        .try_get_timestamp_repairs(source(), BUDGET, None, |_| None)
        .unwrap()
        .wait()
        .unwrap();
    assert_eq!(listed.len(), 1);
    assert_eq!(listed[0].original_entry().source_path(), display);
    assert!(ValidatedRepair::from_raw(raw_repair, &path).is_err());
    let read = || {
        handle
            .try_get_mapping(source().file("photo.jpg").unwrap(), BUDGET)
            .unwrap()
            .wait()
            .unwrap()
            .unwrap()
    };
    let before = read();
    let updated = listed[0]
        .original_entry()
        .with_last_write_time_utc(super::tick(500));
    handle
        .try_complete_timestamp_repair(source(), listed[0].clone(), Some(updated), None, |_| None)
        .unwrap()
        .wait()
        .unwrap();
    let after = read();
    assert_eq!(after.rowid, before.rowid);
    assert_eq!(after.source_key, before.source_key);
    assert_eq!(after.last_write_time_utc, super::tick(500));
    assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
}
