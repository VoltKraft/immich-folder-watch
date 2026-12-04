use super::{Database, HistoryError, ReceiptError, StorageWorker, Value, state_rows, tick};
use ifw_persistence::{
    SnapshotError,
    repair_json::RawEntry,
    repair_model::{ModelError, ValidatedEntry},
    worker::{MappingPathMode, MappingWrite},
};
use rusqlite::{Connection, params};
use std::{path::Path, time::Duration};

fn base() -> &'static Path {
    if cfg!(windows) {
        Path::new(r"C:\ifw-synthetic")
    } else {
        Path::new("/ifw-synthetic")
    }
}

fn mapping(account: &str, relative: &str) -> RawEntry {
    RawEntry {
        account_scope: Some(account.into()),
        source_path: Some("tmp/../Média/".into()),
        relative_path: Some(relative.into()),
        asset_id: Some("asset replacement".into()),
        album_name: Some("  ß  ".into()),
        file_size: i64::MAX,
        last_write_time_utc: tick(1),
        direction: 0,
        status: 0,
        last_synchronized_at_utc: tick(2),
        tombstone_expires_at_utc: None,
    }
}

fn encode(raw: RawEntry) -> ValidatedEntry {
    ValidatedEntry::from_raw(raw, base()).unwrap()
}

fn controls(db: &Connection) -> [Vec<Vec<Value>>; 3] {
    [
        "sync_account_status",
        "owned_albums",
        "sync_timestamp_repairs",
    ]
    .map(|t| state_rows(db, t))
}

#[test]
fn guarded_tombstone_refuses_a_replaced_mapping_and_preserves_the_clock() {
    use ifw_persistence::{
        config_yaml::LegacyTextProfile,
        worker::{MappingReadBudget, MappingSource},
    };
    let fixture = Database::new();
    let observer = fixture.open();
    let worker = StorageWorker::start(fixture.open()).unwrap();
    let storage = worker.handle();
    let account = "offline named album";
    let original = encode(mapping(account, "old.jpg"));
    let path = MappingSource::new(
        account,
        original.source_path(),
        base(),
        LegacyTextProfile::IcuUnicode15_1,
    )
    .unwrap()
    .file(original.relative_path())
    .unwrap();
    storage
        .try_write_mapping(MappingWrite::CompletedTransfer(original))
        .unwrap()
        .wait()
        .unwrap();
    let read = || {
        storage
            .try_get_mapping(
                path.clone(),
                MappingReadBudget {
                    max_rows: 1,
                    max_bytes: 4096,
                },
            )
            .unwrap()
            .wait()
            .unwrap()
            .unwrap()
    };
    let before = read();
    let controls_before = controls(&observer);
    observer
        .execute(
            "UPDATE sync_entries SET asset_id='other' WHERE _rowid_=?1",
            [before.rowid],
        )
        .unwrap();
    let replacement = read();
    let mut raw = mapping(account, "old.jpg");
    raw.asset_id = Some("other".into());
    raw.status = 1;
    raw.last_synchronized_at_utc = tick(3);
    raw.tombstone_expires_at_utc = Some(tick(4));
    let marked = encode(raw);
    assert_eq!(
        storage
            .try_replace_mapping(before, marked.clone())
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    for (error, expected) in [
        (
            safe_fs::PublishError::BeforeRename(std::io::Error::other("occupied recovery path")),
            HistoryError::AlbumOriginalMove(std::io::ErrorKind::Other),
        ),
        (
            safe_fs::PublishError::RenameOutcomeUnknown(std::io::Error::other("reply lost")),
            HistoryError::AlbumOriginalMoveUncertain(std::io::ErrorKind::Other),
        ),
        (
            safe_fs::PublishError::AfterRename(std::io::Error::other("flush failed")),
            HistoryError::AlbumOriginalMoveUncertain(std::io::ErrorKind::Other),
        ),
    ] {
        assert_eq!(
            storage
                .try_replace_mapping_with_move(replacement.clone(), marked.clone(), move || Err(
                    error
                ))
                .unwrap()
                .wait(),
            Err(ReceiptError::History(expected))
        );
        assert_eq!(read(), replacement);
    }
    let mut stale = replacement.clone();
    stale.last_synchronized_at_utc = tick(15);
    assert_eq!(
        storage
            .try_replace_mapping_with_move(stale, marked.clone(), || panic!(
                "a stale mapping cannot authorize a filesystem change"
            ))
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert_eq!(read(), replacement);
    storage
        .try_replace_mapping(replacement.clone(), marked)
        .unwrap()
        .wait()
        .unwrap();
    let after = read();
    assert_eq!(after.status, ifw_legacy::EntryStatus::Tombstone);
    assert_eq!(after.rowid, replacement.rowid);
    assert_eq!(after.asset_id, replacement.asset_id);
    assert_eq!(controls(&observer), controls_before);
    // The two stale SQL preconditions and both uncertain moves require inspection.
    assert_eq!(worker.shutdown().unwrap().failed_writes, 4);
}

#[test]
fn completed_mapping_rolls_back_on_invalid_history_and_keeps_the_latest_time() {
    let fixture = Database::new();
    let observer = fixture.open();
    let worker = StorageWorker::start(fixture.open()).unwrap();
    let handle = worker.handle();
    let initial = state_rows(&observer, "sync_entries");
    let account = "transferred media";
    observer
        .execute(
            "INSERT INTO sync_account_status VALUES (?1, 'invalid')",
            [account],
        )
        .unwrap();
    let save = |time| {
        let mut row = mapping(account, "photo.jpg");
        row.last_synchronized_at_utc = tick(time);
        handle
            .try_write_mapping(MappingWrite::CompletedTransfer(encode(row)))
            .unwrap()
            .wait()
    };
    assert_eq!(
        save(5),
        Err(ReceiptError::History(HistoryError::InvalidTimestamp))
    );
    assert_eq!(state_rows(&observer, "sync_entries"), initial);
    assert_eq!(super::stored(&observer, account), "invalid");

    observer
        .execute(
            "DELETE FROM sync_account_status WHERE account_scope=?1",
            [account],
        )
        .unwrap();
    save(5).unwrap();
    save(3).unwrap();
    assert_eq!(super::stored(&observer, account), tick(5).format_sql());
    let time: String = observer
        .query_one(
            "SELECT last_synchronized_at_utc FROM sync_entries WHERE account_scope=?1",
            [account],
            |r| r.get(0),
        )
        .unwrap();
    assert_eq!(time, tick(3).format_sql());
    worker.shutdown().unwrap();
}

#[test]
fn older_overlapping_upload_rows_advance_together_or_keep_both_generations() {
    use ifw_persistence::{
        config_yaml::LegacyTextProfile,
        worker::{MappingReadBudget, MappingSource},
    };
    const ACCOUNT: &str = "two observed upload sources";
    for (mode, schema) in [
        (MappingPathMode::Sensitive, native_fixture!("sensitive.sql")),
        (
            MappingPathMode::Insensitive,
            native_fixture!("insensitive.sql"),
        ),
    ] {
        let fixture = Database::with_sql(schema);
        let db = fixture.open();
        db.pragma_update(None, "journal_mode", "DELETE").unwrap();
        db.busy_timeout(Duration::ZERO).unwrap();
        let reader = fixture.open();
        let controls_before = controls(&reader);
        let worker = StorageWorker::start_with_path_mode(db, mode).unwrap();
        let handle = worker.handle();
        let raw_entry = |child, updated| {
            let mut raw = mapping(
                ACCOUNT,
                if child {
                    "media.jpg"
                } else {
                    "Camera/media.jpg"
                },
            );
            let source = if child {
                base().join("Camera")
            } else {
                base().into()
            };
            raw.source_path = Some(source.to_str().unwrap().into());
            raw.album_name = Some(if child { "Child" } else { "Parent" }.into());
            raw.file_size = if updated { 37 } else { 23 };
            raw.asset_id = Some(if updated { "replacement" } else { "original" }.into());
            raw.last_write_time_utc = tick(if updated { 3 } else { 1 });
            raw.last_synchronized_at_utc = tick(if updated { 4 } else { 2 });
            encode(raw)
        };
        let originals = [raw_entry(false, false), raw_entry(true, false)];
        for entry in &originals {
            handle
                .try_upsert_mapping(entry.clone())
                .unwrap()
                .wait()
                .unwrap();
        }
        let read = || {
            originals
                .iter()
                .map(|entry| {
                    let file = MappingSource::new(
                        ACCOUNT,
                        entry.source_path(),
                        base(),
                        LegacyTextProfile::IcuUnicode15_1,
                    )
                    .unwrap()
                    .file(entry.relative_path())
                    .unwrap();
                    handle
                        .try_get_mapping(
                            file,
                            MappingReadBudget {
                                max_rows: 1,
                                max_bytes: 4096,
                            },
                        )
                        .unwrap()
                        .wait()
                        .unwrap()
                        .unwrap()
                })
                .collect::<Vec<_>>()
        };
        let update = |expected| {
            handle
                .try_update_shared_upload(
                    expected,
                    Vec::new(),
                    raw_entry(false, true),
                    LegacyTextProfile::IcuUnicode15_1,
                )
                .unwrap()
                .wait()
        };
        let original = read();
        let mut stale = original.clone();
        stale[1].album_name = "no longer current".into();
        assert!(update(stale).is_err());
        assert_eq!(read(), original);
        reader
            .execute_batch("BEGIN; SELECT COUNT(*) FROM sync_entries;")
            .unwrap();
        assert!(update(original.clone()).is_err());
        reader.execute_batch("ROLLBACK").unwrap();
        assert_eq!(read(), original);
        update(original.clone()).unwrap();
        let mut expected = original.clone();
        for row in &mut expected {
            row.asset_id = Some("replacement".into());
            row.file_size = 37;
            row.last_write_time_utc = tick(3);
            row.last_synchronized_at_utc = tick(4);
        }
        assert_eq!(read(), expected);
        let mut edited = expected[0].clone();
        edited.album_name = "New album".into();
        edited.last_synchronized_at_utc = tick(7);
        let album_change = ValidatedEntry::from_stored(&edited, base()).unwrap();
        handle
            .try_update_shared_upload(
                expected.clone(),
                Vec::new(),
                album_change,
                LegacyTextProfile::IcuUnicode15_1,
            )
            .unwrap()
            .wait()
            .unwrap();
        expected[0] = edited;
        assert_eq!(read(), expected);
        assert!(update(original).is_err());
        assert_eq!(read(), expected);
        assert_eq!(controls(&reader), controls_before);
        assert_eq!(worker.shutdown().unwrap().failed_writes, 3);
    }
}

#[test]
fn move_mapping_rolls_back_busy_commit_and_rejects_stale_or_occupied_targets() {
    for (mode, schema) in [
        (MappingPathMode::Sensitive, native_fixture!("sensitive.sql")),
        (
            MappingPathMode::Insensitive,
            native_fixture!("insensitive.sql"),
        ),
    ] {
        let fixture = Database::with_sql(schema);
        let db = fixture.open();
        db.pragma_update(None, "journal_mode", "DELETE").unwrap();
        db.busy_timeout(Duration::ZERO).unwrap();
        let reader = fixture.open();
        let worker = StorageWorker::start_with_path_mode(db, mode).unwrap();
        let handle = worker.handle();
        let original = || encode(mapping("move test account", "original.jpg"));
        let target = |name| {
            let mut raw = mapping("move test account", name);
            raw.album_name = Some("destination".into());
            raw.last_synchronized_at_utc = tick(4);
            encode(raw)
        };
        let attempt = |from, to| handle.try_move_mapping(from, to).unwrap().wait();
        handle
            .try_upsert_mapping(original())
            .unwrap()
            .wait()
            .unwrap();
        handle
            .try_upsert_mapping(target("occupied.jpg"))
            .unwrap()
            .wait()
            .unwrap();
        let old_rows = state_rows(&reader, "sync_entries");
        let other_tables = controls(&reader);
        let rowid = |name| {
            reader
                .query_one(
                    "SELECT rowid FROM sync_entries WHERE account_scope='move test account'
            AND relative_path=?",
                    [name],
                    |r| r.get::<_, i64>(0),
                )
                .unwrap()
        };
        let original_id = rowid("original.jpg");
        reader.execute_batch("BEGIN").unwrap();
        assert_eq!(state_rows(&reader, "sync_entries"), old_rows);
        assert_eq!(
            attempt(original(), target("new.jpg")),
            Err(ReceiptError::History(HistoryError::Busy))
        );
        reader.execute_batch("ROLLBACK").unwrap();
        assert_eq!(state_rows(&reader, "sync_entries"), old_rows);
        assert!(attempt(original(), target("occupied.jpg")).is_err());
        let mut stale = mapping("move test account", "original.jpg");
        stale.last_synchronized_at_utc = tick(3);
        assert!(attempt(encode(stale), target("new.jpg")).is_err());
        assert_eq!(state_rows(&reader, "sync_entries"), old_rows);
        attempt(original(), target("new.jpg")).unwrap();
        assert_eq!(rowid("new.jpg"), original_id);
        assert_eq!(controls(&reader), other_tables);
        assert_eq!(worker.shutdown().unwrap().failed_writes, 3);
    }
}

#[test]
fn folder_rekey_preserves_rows_and_rolls_back_the_entire_batch() {
    let fixture = Database::with_sql(native_fixture!("sensitive.sql"));
    let db = fixture.open();
    db.pragma_update(None, "journal_mode", "DELETE").unwrap();
    db.busy_timeout(Duration::ZERO).unwrap();
    let reader = fixture.open();
    let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let entry = |name| encode(mapping("an earlier album", name));
    let pairs = || {
        vec![
            (entry("old/a.jpg"), entry("new/a.jpg")),
            (entry("old/b.jpg"), entry("new/b.jpg")),
        ]
    };
    for (before, _) in pairs() {
        handle.try_upsert_mapping(before).unwrap().wait().unwrap();
    }
    let original = state_rows(&reader, "sync_entries");
    let unrelated = controls(&reader);
    let apply = |batch| handle.try_move_mappings(batch).unwrap().wait();
    let mut stale = pairs();
    stale[1].0 = entry("old/missing.jpg");
    assert!(apply(stale).is_err());
    // Both destinations look vacant in the preflight. The second update
    // fails on the unique index and must roll back the first update.
    let mut duplicate_target = pairs();
    duplicate_target[1].1 = duplicate_target[0].1.clone();
    assert!(apply(duplicate_target).is_err());
    assert_eq!(state_rows(&reader, "sync_entries"), original);
    reader.execute_batch("BEGIN").unwrap();
    assert_eq!(state_rows(&reader, "sync_entries"), original);
    assert_eq!(
        apply(pairs()),
        Err(ReceiptError::History(HistoryError::Busy))
    );
    assert_eq!(
        handle
            .try_move_mappings_guarded(pairs(), || panic!("published before reserving SQLite"))
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::Busy))
    );
    reader.execute_batch("ROLLBACK").unwrap();
    assert_eq!(
        handle
            .try_move_mappings_guarded(pairs(), || Err(std::io::Error::other("changed folder")))
            .unwrap()
            .wait(),
        Err(ReceiptError::History(HistoryError::MovePublication))
    );
    assert_eq!(state_rows(&reader, "sync_entries"), original);
    handle
        .try_move_mappings_guarded(pairs(), || Ok(()))
        .unwrap()
        .wait()
        .unwrap();
    let final_rows = state_rows(&reader, "sync_entries");
    assert_eq!(final_rows.len(), original.len());
    for (mut before, after) in original.into_iter().zip(final_rows) {
        // The helper returns ROWID followed by the shipping table columns.
        if before[1] == Value::Text("an earlier album".into()) {
            for index in [4, 5] {
                let Value::Text(text) = &mut before[index] else {
                    panic!("expected path text")
                };
                *text = text.replacen("old", "new", 1);
            }
        }
        assert_eq!(before, after);
    }
    assert_eq!(controls(&reader), unrelated);
    assert_eq!(worker.shutdown().unwrap().failed_writes, 5);
}

#[test]
fn folder_rekey_refuses_an_orphan_repair_at_a_later_destination() {
    let fixture = Database::with_sql(native_fixture!("sensitive.sql"));
    let reader = fixture.open();
    let (account, source, reserved): (String, String, String) = reader
        .query_one(
            "SELECT account_scope,source_key,relative_path_key FROM sync_timestamp_repairs",
            [],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
        )
        .unwrap();
    reader.execute("DELETE FROM sync_entries WHERE account_scope=?1 AND source_key=?2 AND relative_path_key=?3",
        params![account, source, reserved]).unwrap();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let entry = |name| {
        let mut raw = mapping(&account, name);
        raw.source_path = Some(source.clone());
        encode(raw)
    };
    let moves = vec![
        (entry("old-a.jpg"), entry("new-a.jpg")),
        (entry("old-b.jpg"), entry(&reserved)),
    ];
    for (before, _) in &moves {
        handle
            .try_upsert_mapping(before.clone())
            .unwrap()
            .wait()
            .unwrap();
    }
    let rows = state_rows(&reader, "sync_entries");
    let other = controls(&reader);
    assert_eq!(
        handle.try_move_mappings(moves).unwrap().wait(),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert_eq!(state_rows(&reader, "sync_entries"), rows);
    assert_eq!(controls(&reader), other);
    assert_eq!(worker.shutdown().unwrap().failed_writes, 1);
}

#[test]
fn upserts_preserve_physical_identity_and_keep_transfer_clocks_and_pending_journals() {
    for (mode, schema) in [
        (MappingPathMode::Sensitive, native_fixture!("sensitive.sql")),
        (
            MappingPathMode::Insensitive,
            native_fixture!("insensitive.sql"),
        ),
    ] {
        let profile = Database::with_sql(schema);
        let db = profile.open();
        let original = state_rows(&db, "sync_entries");
        let others = controls(&db);
        let (rowid, account, spelling): (i64, String, String) = db.query_one(
            "SELECT rowid,account_scope,relative_path FROM sync_entries WHERE asset_id='asset-upload'",
            [], |r| Ok((r.get(0)?,r.get(1)?,r.get(2)?))).unwrap();
        let untouched: Vec<_> = original
            .into_iter()
            .filter(|r| r[0] != Value::Integer(rowid))
            .collect();
        let worker = StorageWorker::start_with_path_mode(profile.open(), mode).unwrap();
        let client = worker.handle();
        let spelling = if mode == MappingPathMode::Insensitive {
            spelling.replace("Straße", "sTraße")
        } else {
            spelling
        };
        let mut edit = mapping(&account, &spelling);
        for (status, asset, expiry) in [
            (1, None, Some(tick(3))),
            (0, Some(""), None),
            (0, Some(""), None),
        ] {
            edit.status = status;
            edit.asset_id = asset.map(str::to_owned);
            edit.tombstone_expires_at_utc = expiry;
            assert_eq!(
                client
                    .try_upsert_mapping(encode(edit.clone()))
                    .unwrap()
                    .wait(),
                Ok(())
            );
            let result = state_rows(&db, "sync_entries");
            assert_eq!(
                result
                    .iter()
                    .filter(|r| r[0] != Value::Integer(rowid))
                    .cloned()
                    .collect::<Vec<_>>(),
                untouched
            );
            let row = result
                .iter()
                .find(|r| r[0] == Value::Integer(rowid))
                .unwrap();
            assert_eq!(
                row[2],
                Value::Text(base().join("Média").to_str().unwrap().into())
            );
            assert_eq!(row[4], Value::Text(spelling.clone()));
            assert_eq!(row[6], asset.map_or(Value::Null, |s| Value::Text(s.into())));
            assert_eq!(row[7], Value::Text("  ß  ".into()));
            assert_eq!(row[8], Value::Integer(i64::MAX));
            assert_eq!(row[9], Value::Text(tick(1).format_sql()));
            assert_eq!(row[10], Value::Integer(0));
            assert_eq!(row[11], Value::Integer(i64::from(status)));
            assert_eq!(row[12], Value::Text(tick(2).format_sql()));
            assert_eq!(
                row[13],
                expiry.map_or(Value::Null, |d| Value::Text(d.format_sql()))
            );
            assert_eq!(controls(&db), others);
        }
        // A new scoped identity keeps the relative interior dot segments and NUL.
        let other = " Account ";
        let display = "Nested/../A\0ß.png";
        let fresh = encode(mapping(other, display));
        let expected = fresh.relative_path().to_string();
        assert_eq!(
            client.try_upsert_mapping(fresh.clone()).unwrap().wait(),
            Ok(())
        );
        let once = state_rows(&db, "sync_entries");
        assert_eq!(client.try_upsert_mapping(fresh).unwrap().wait(), Ok(()));
        assert_eq!(state_rows(&db, "sync_entries"), once);
        let (relative, relative_key): (String, String) = db
            .query_one(
                "SELECT relative_path,relative_path_key FROM sync_entries WHERE account_scope=?",
                [other],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )
            .unwrap();
        assert_eq!(relative, expected);
        assert_eq!(
            relative_key,
            if mode == MappingPathMode::Insensitive {
                expected.to_ascii_uppercase()
            } else {
                expected
            }
        );
        assert_eq!(controls(&db), others);
        assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
    }
}

#[test]
fn a_new_mapping_requires_concordance_even_when_a_standalone_journal_matches() {
    let profile = Database::with_sql(native_fixture!("insensitive.sql"));
    let db = profile.open();
    let (scope, source, mut journal): (String, String, serde_json::Value) = {
        let (scope, source, raw): (String, String, String) = db
            .query_one(
                "SELECT account_scope,source_key,repair_json FROM sync_timestamp_repairs",
                [],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
            )
            .unwrap();
        (scope, source, serde_json::from_str(&raw).unwrap())
    };
    journal["OriginalEntry"]["RelativePath"] = "ƛ.png".into();
    db.execute(
        "UPDATE sync_timestamp_repairs SET relative_path_key=?1,repair_json=?2",
        params!["ƛ.PNG", journal.to_string()],
    )
    .unwrap();
    let worker =
        StorageWorker::start_with_path_mode(profile.open(), MappingPathMode::Insensitive).unwrap();
    let handle = worker.handle();
    let new_name = |file| {
        handle
            .try_upsert_mapping(encode(mapping("concordant", file)))
            .unwrap()
            .wait()
    };
    assert_eq!(new_name("new.png"), Ok(()));
    assert_eq!(new_name("NEW.png"), Ok(()));
    assert_eq!(
        new_name("ƛ.png"),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    let before = state_rows(&db, "sync_entries");
    let pending = controls(&db);
    let submit = |s: &str| {
        handle
            .try_upsert_mapping(encode(mapping(&scope, s)))
            .unwrap()
            .wait()
    };
    for name in ["ƛ.png", "ꟓ-new.png"] {
        assert_eq!(
            submit(name),
            Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        );
        assert_eq!(state_rows(&db, "sync_entries"), before);
        assert_eq!(controls(&db), pending);
    }
    // Only the older uppercase table can explain this original mapping.
    db.execute("INSERT INTO sync_entries SELECT account_scope,source_path,source_key,'ƛ.png','ƛ.PNG',
        asset_id,album_name,file_size,last_write_time_utc,direction,status,last_synchronized_at_utc,
        tombstone_expires_at_utc FROM sync_entries WHERE account_scope=? AND source_key=? AND relative_path='download.bin'",
        params![scope,source]).unwrap();
    let physical: i64 = db
        .query_one(
            "SELECT rowid FROM sync_entries WHERE relative_path='ƛ.png'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    assert_eq!(submit("ƛ.png"), Ok(()));
    assert_eq!(db.query_one("SELECT rowid FROM sync_entries WHERE asset_id='asset replacement' AND relative_path_key='ƛ.PNG'",[],|r|r.get::<_,i64>(0)).unwrap(),physical);
    assert_eq!(controls(&db), pending);
    db.execute("INSERT INTO sync_entries SELECT account_scope,source_path,source_key,relative_path,'Ƛ.PNG',
        asset_id,album_name,file_size,last_write_time_utc,direction,status,last_synchronized_at_utc,
        tombstone_expires_at_utc FROM sync_entries WHERE rowid=?",[physical]).unwrap();
    let ambiguous = state_rows(&db, "sync_entries");
    assert_eq!(
        submit("ƛ.png"),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert_eq!(state_rows(&db, "sync_entries"), ambiguous);
    assert_eq!(worker.shutdown().unwrap().failed_writes, 4);
}

#[test]
fn busy_mapping_commit_rolls_back_and_nonshipping_schema_prevents_retry() {
    let profile = Database::new();
    let db = profile.open();
    db.busy_timeout(Duration::ZERO).unwrap();
    let observer = profile.open();
    observer
        .execute_batch("PRAGMA journal_mode=DELETE; BEGIN")
        .unwrap();
    let initial = state_rows(&observer, "sync_entries");
    let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
    let handle = worker.handle();
    let change = encode(mapping("worker", "photo.jpeg"));
    let write = || handle.try_upsert_mapping(change.clone()).unwrap().wait();
    assert_eq!(write(), Err(ReceiptError::History(HistoryError::Busy)));
    observer.execute_batch("ROLLBACK").unwrap();
    assert_eq!(state_rows(&observer, "sync_entries"), initial);
    observer
        .execute_batch(
            "CREATE TRIGGER extra AFTER INSERT ON sync_entries BEGIN DELETE FROM owned_albums; END",
        )
        .unwrap();
    assert_eq!(
        write(),
        Err(ReceiptError::History(HistoryError::Source(
            SnapshotError::UnsupportedSchema
        )))
    );
    assert_eq!(state_rows(&observer, "sync_entries"), initial);
    observer.execute_batch("DROP TRIGGER extra").unwrap();
    assert_eq!(write(), Ok(()));
    assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
}

#[test]
fn malformed_input_cannot_be_submitted_as_a_validated_mapping() {
    let mut raw = mapping(" ", "file");
    raw.status = 10;
    assert_eq!(
        ValidatedEntry::from_raw(raw, base()).err(),
        Some(ModelError::InvalidField("AccountScope"))
    );
    let mut raw = mapping("worker", " ");
    raw.album_name = None;
    assert_eq!(
        ValidatedEntry::from_raw(raw.clone(), base()).err(),
        Some(ModelError::InvalidField("RelativePath"))
    );
    raw.source_path = Some(" ".into());
    assert_eq!(
        ValidatedEntry::from_raw(raw, base()).err(),
        Some(ModelError::InvalidField("SourcePath"))
    );
    let mut raw = mapping("worker", "file");
    raw.status = 1;
    assert_eq!(
        ValidatedEntry::from_raw(raw, base()).err(),
        Some(ModelError::InvalidField("TombstoneExpiresAtUtc"))
    );
    assert_eq!(
        ValidatedEntry::from_raw(mapping("worker", "/rooted"), base()).err(),
        Some(ModelError::InvalidField("RelativePath"))
    );
}

#[test]
fn external_commits_invalidate_the_account_proof_before_an_indexed_upsert() {
    for (mode, schema) in [
        (MappingPathMode::Sensitive, native_fixture!("sensitive.sql")),
        (
            MappingPathMode::Insensitive,
            native_fixture!("insensitive.sql"),
        ),
    ] {
        for journal in ["WAL", "DELETE"] {
            let profile = Database::with_sql(schema);
            let observer = profile.open();
            observer
                .pragma_update(None, "journal_mode", journal)
                .unwrap();
            let worker = StorageWorker::start_with_path_mode(profile.open(), mode).unwrap();
            let client = worker.handle();
            let submit = |scope: &str, file: &str| {
                client
                    .try_upsert_mapping(encode(mapping(scope, file)))
                    .unwrap()
                    .wait()
            };
            assert_eq!(submit("Account A", "first.png"), Ok(()));
            assert_eq!(
                client
                    .try_record_successful_sync("Account A".into(), tick(4))
                    .unwrap()
                    .wait(),
                Ok(())
            );
            assert_eq!(submit("Account A", "second.png"), Ok(()));
            let original = state_rows(&observer, "sync_entries");
            observer
                .execute_batch(
                    "BEGIN IMMEDIATE; UPDATE sync_entries SET relative_path_key='unexplained'
                WHERE account_scope='Account A' AND relative_path='first.png'; ROLLBACK",
                )
                .unwrap();
            assert_eq!(submit("Account A", "second.png"), Ok(()));
            assert_eq!(state_rows(&observer, "sync_entries"), original);

            observer
                .execute(
                    "UPDATE sync_entries SET relative_path_key='unexplained'
                WHERE account_scope='Account A' AND relative_path='first.png'",
                    [],
                )
                .unwrap();
            let damaged = state_rows(&observer, "sync_entries");
            assert_eq!(
                submit("Account A", "third.png"),
                Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
            );
            assert_eq!(state_rows(&observer, "sync_entries"), damaged);
            assert_eq!(submit("Account B", "third.png"), Ok(()));
            assert_eq!(
                submit("Account A", "third.png"),
                Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
            );
            observer
                .execute(
                    "UPDATE sync_entries SET relative_path_key=? WHERE account_scope='Account A'
                AND relative_path='first.png'",
                    [if mode == MappingPathMode::Sensitive {
                        "first.png"
                    } else {
                        "FIRST.PNG"
                    }],
                )
                .unwrap();
            assert_eq!(submit("Account A", "third.png"), Ok(()));
            assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
        }
    }
}

#[test]
fn oversized_mapping_and_journal_values_are_refused_before_sqlite_materializes_them() {
    const CHILD: &str = "IFW_MAPPING_HEAP_TEST_CHILD";
    if std::env::var_os(CHILD).is_none() {
        let result = std::process::Command::new(std::env::current_exe().unwrap())
            .args(["--exact", "mapping::oversized_mapping_and_journal_values_are_refused_before_sqlite_materializes_them",
                "--nocapture"]).env(CHILD, "1").output().unwrap();
        assert!(
            result.status.success(),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
        assert!(
            String::from_utf8_lossy(&result.stdout).contains("bounded identity and journal reads")
        );
        return;
    }
    let mut cases = Vec::new();
    for (table, fields) in [
        (
            "sync_entries",
            &[
                "source_path",
                "relative_path",
                "source_key",
                "relative_path_key",
            ][..],
        ),
        (
            "sync_timestamp_repairs",
            &["source_key", "relative_path_key", "repair_json"][..],
        ),
    ] {
        for field in fields {
            let profile = Database::with_sql(native_fixture!("sensitive.sql"));
            let db = profile.open();
            let (id, scope): (i64, String) = db
                .query_one(
                    &format!("SELECT rowid,account_scope FROM {table} LIMIT 1"),
                    [],
                    |r| Ok((r.get(0)?, r.get(1)?)),
                )
                .unwrap();
            // Includes index keys and a repair unrelated to the mapping requested below.
            db.execute(
                &format!(
                    "UPDATE {table} SET {field}=CAST(zeroblob(4194304) AS TEXT) WHERE rowid=?"
                ),
                [id],
            )
            .unwrap();
            drop(db);
            cases.push((profile, table, *field, id, scope));
        }
    }
    for (profile, table, field, id, scope) in cases {
        let db = profile.open();
        let limit: i64 = db
            .query_one("PRAGMA hard_heap_limit=2097152", [], |r| r.get(0))
            .unwrap();
        assert_eq!(limit, 2 * 1024 * 1024);
        let direct = db
            .query_one(
                &format!("SELECT {field} FROM {table} WHERE rowid=?"),
                [id],
                |r| r.get::<_, Value>(0),
            )
            .unwrap_err();
        assert_eq!(
            direct.sqlite_error_code(),
            Some(rusqlite::ErrorCode::OutOfMemory)
        );
        let state = profile.0.join("state.db");
        let before = std::fs::read(&state).unwrap();
        let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
        let result = worker
            .handle()
            .try_upsert_mapping(encode(mapping(&scope, "fresh.jpg")))
            .unwrap()
            .wait();
        assert_eq!(
            result,
            Err(ReceiptError::History(HistoryError::UnresolvedMappingKey)),
            "{table}.{field}"
        );
        let outcome = worker.shutdown().unwrap();
        assert_eq!(outcome.failed_writes, 1);
        assert_eq!(outcome.connection.total_changes(), 0);
        assert!(outcome.connection.is_autocommit());
        assert!(std::fs::read(state).unwrap() == before);
    }
    println!("bounded identity and journal reads");
}

#[test]
fn utf16_profile_keys_include_the_canonical_byte_boundary_and_refuse_larger_input() {
    for encoding in ["UTF-8", "UTF-16le", "UTF-16be"] {
        let profile = Database::with_sql(&format!(
            "PRAGMA encoding='{encoding}';\n{}",
            native_fixture!("sensitive.sql")
        ));
        let worker =
            StorageWorker::start_with_path_mode(profile.open(), MappingPathMode::Sensitive)
                .unwrap();
        let handle = worker.handle();
        let scope = "limits";
        let exact = "é".repeat(65_536);
        let submit = |path: &str| {
            handle
                .try_upsert_mapping(encode(mapping(scope, path)))
                .unwrap()
                .wait()
        };
        assert_eq!(submit(&exact), Ok(()));
        assert_eq!(
            submit(&(exact.clone() + "a")),
            Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        );
        // Re-admit from the actual UTF-8/UTF-16 database after discarding the first proof.
        assert_eq!(submit(&exact), Ok(()));
        let outcome = worker.shutdown().unwrap();
        assert_eq!(outcome.failed_writes, 1);
        assert_eq!(outcome.connection.query_one("SELECT count(*),octet_length(relative_path) FROM sync_entries WHERE account_scope=?",
            [scope],|r|Ok((r.get::<_,i64>(0)?,r.get::<_,i64>(1)?))).unwrap(),(1,131072));
    }
}

#[test]
fn rename_keeps_standalone_repair_and_rechecks_external_commits_before_the_next_insert() {
    use ifw_persistence::{config_yaml::LegacyTextProfile, worker::MappingSource};

    for journal in ["DELETE", "WAL"] {
        let fixture = Database::with_sql(native_fixture!("insensitive.sql"));
        let other = fixture.open();
        other.pragma_update(None, "journal_mode", journal).unwrap();
        let db = fixture.open();
        db.busy_timeout(Duration::ZERO).unwrap();
        let (scope, origin, previous): (String, String, String) = other.query_one(
            "SELECT account_scope,source_path,relative_path FROM sync_entries JOIN sync_timestamp_repairs USING(account_scope,source_key,relative_path_key)",
            [], |r| Ok((r.get(0)?,r.get(1)?,r.get(2)?))).unwrap();
        let source =
            MappingSource::new(&scope, &origin, base(), LegacyTextProfile::IcuUnicode17_0).unwrap();
        let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Insensitive).unwrap();
        let h = worker.handle();
        let put = |name| {
            h.try_upsert_mapping(encode(mapping(&scope, name)))
                .unwrap()
                .wait()
        };
        let remove = |name| {
            h.try_delete_mapping(source.clone().file(name).unwrap())
                .unwrap()
                .wait()
        };
        let preserved = controls(&other);
        assert_eq!(put("before.jpg"), Ok(()));
        assert_eq!(remove(&previous), Ok(true));
        let remaining = state_rows(&other, "sync_entries");
        assert_eq!(controls(&other), preserved);

        if journal == "DELETE" {
            other.execute_batch("BEGIN").unwrap();
            assert_eq!(state_rows(&other, "sync_entries"), remaining);
        } else {
            other.execute_batch("BEGIN IMMEDIATE").unwrap();
        }
        assert_eq!(
            put("renamed.jpg"),
            Err(ReceiptError::History(HistoryError::Busy))
        );
        other.execute_batch("ROLLBACK").unwrap();
        assert_eq!(state_rows(&other, "sync_entries"), remaining);
        assert_eq!(put("renamed.jpg"), Ok(()));
        assert_eq!(remove("before.jpg"), Ok(true));

        let original_json: String = other
            .query_one("SELECT repair_json FROM sync_timestamp_repairs", [], |r| {
                r.get(0)
            })
            .unwrap();
        other
            .execute(
                "UPDATE sync_timestamp_repairs SET repair_json='unreadable'",
                [],
            )
            .unwrap();
        let before = state_rows(&other, "sync_entries");
        assert_eq!(
            put("next.jpg"),
            Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        );
        assert_eq!(state_rows(&other, "sync_entries"), before);
        other
            .execute(
                "UPDATE sync_timestamp_repairs SET repair_json=?1",
                [&original_json],
            )
            .unwrap();
        assert_eq!(put("next.jpg"), Ok(()));
        assert_eq!(controls(&other), preserved);
        assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
    }
}

#[test]
fn a_committed_upsert_rechecks_the_global_asset_index_and_other_source_aliases() {
    use ifw_persistence::{
        config_yaml::LegacyTextProfile,
        worker::{MappingReadBudget, MappingSource},
    };
    let fixture = Database::new();
    let db = fixture.open();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let h = worker.handle();
    let source = |account, path| {
        MappingSource::new(account, path, base(), LegacyTextProfile::IcuUnicode15_1).unwrap()
    };
    let put = |account, path: &str, name, asset: String| {
        let mut entry = mapping(account, name);
        entry.source_path = Some(path.to_owned());
        entry.asset_id = Some(asset);
        h.try_upsert_mapping(encode(entry)).unwrap().wait()
    };
    let remove = |file: &str| {
        h.try_delete_mapping(source("A", "Média").file(file).unwrap())
            .unwrap()
            .wait()
    };

    assert_eq!(put("A", "Média", "first", "short".into()), Ok(()));
    assert_eq!(put("A", "Média", "second", "short".into()), Ok(()));
    assert_eq!(remove("first"), Ok(true));
    assert_eq!(put("B", "Other", "large", "x".repeat(131_073)), Ok(()));
    let before = state_rows(&db, "sync_entries");
    assert_eq!(
        remove("second"),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    );
    assert_eq!(state_rows(&db, "sync_entries"), before);
    assert_eq!(put("B", "Other", "large", "short".into()), Ok(()));
    assert_eq!(remove("second"), Ok(true));

    let query = |account| {
        h.try_get_mapping(
            source(account, "ƛ").file("name").unwrap(),
            MappingReadBudget {
                max_rows: 1,
                max_bytes: 65536,
            },
        )
        .unwrap()
        .wait()
    };
    assert!(query("A").unwrap().is_none());
    assert_eq!(put("A", "Ƛ", "name", "short".into()), Ok(()));
    assert_eq!(
        query("A").err(),
        Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert!(query("B").unwrap().is_none());
    assert_eq!(worker.shutdown().unwrap().failed_writes, 1);
}
