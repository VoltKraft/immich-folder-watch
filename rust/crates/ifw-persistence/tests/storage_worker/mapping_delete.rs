use super::{
    BUDGET, Database, HistoryError, MappingPathMode, NEW, OLD, ReceiptError, StorageWorker, add,
    base, source, state_rows,
};
use rusqlite::{Connection, params, types::Value};

fn tables(db: &Connection) -> [Vec<Vec<Value>>; 4] {
    [
        "sync_entries",
        "sync_account_status",
        "sync_timestamp_repairs",
        "owned_albums",
    ]
    .map(|table| state_rows(db, table))
}

#[test]
fn delete_removes_only_the_selected_mapping_even_with_an_attached_repair() {
    for (sql, mode) in [
        (native_fixture!("sensitive.sql"), MappingPathMode::Sensitive),
        (
            native_fixture!("insensitive.sql"),
            MappingPathMode::Insensitive,
        ),
    ] {
        for journal in ["WAL", "DELETE"] {
            let fixture = Database::with_sql(sql);
            let db = fixture.open();
            db.pragma_update(None, "journal_mode", journal).unwrap();
            let (ac, path, name): (String, String, String) = db
                .query_one(
                    "SELECT account_scope,source_path,relative_path FROM sync_entries
                JOIN sync_timestamp_repairs USING(account_scope,source_key,relative_path_key)",
                    [],
                    |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
                )
                .unwrap();
            db.execute(
                "UPDATE sync_entries SET _rowid_=-11 WHERE account_scope=?1 AND relative_path=?2",
                params![ac, name],
            )
            .unwrap();
            // Both foreign account and other source contain the exact requested filename.
            let other = base().join("outside");
            let other = other.to_str().unwrap();
            let other_key = if mode == MappingPathMode::Sensitive {
                other.to_string()
            } else {
                other.to_ascii_uppercase()
            };
            let (key, name_key): (String, String) = db
                .query_one(
                    "SELECT source_key,relative_path_key FROM sync_entries WHERE _rowid_=-11",
                    [],
                    |r| Ok((r.get(0)?, r.get(1)?)),
                )
                .unwrap();
            add(&db, "foreign", &path, &key, &name, &name_key);
            add(&db, &ac, other, &other_key, &name, &name_key);
            let mut expected = tables(&db);
            let worker = StorageWorker::start_with_path_mode(fixture.open(), mode).unwrap();
            let h = worker.handle();
            let delete = |rel| {
                h.try_delete_mapping(source(&ac, &path, OLD).file(rel).unwrap())
                    .unwrap()
                    .wait()
                    .unwrap()
            };
            assert!(delete(&name));
            expected[0].retain(|r| r[0] != Value::Integer(-11));
            assert_eq!(tables(&db), expected);
            assert!(!delete(&name));
            let (id, tomb): (i64, String) = db.query_one(
                "SELECT _rowid_,relative_path FROM sync_entries WHERE account_scope=?1 AND status=1",
                [&ac], |r| Ok((r.get(0)?, r.get(1)?)),
            ).unwrap();
            assert!(delete(&tomb));
            assert!(!delete(&tomb));
            expected[0].retain(|r| r[0] != Value::Integer(id));
            assert_eq!(tables(&db), expected);
            let drained = worker.shutdown().unwrap();
            assert_eq!(drained.failed_writes, 0);
            assert!(drained.connection.is_autocommit());
        }
    }
}

#[test]
fn delete_refuses_historical_alias_after_another_connection_commits() {
    let fixture = Database::new();
    let db = fixture.open();
    let watch = base().join("watch");
    let src = watch.to_str().unwrap();
    let key = src.to_ascii_uppercase();
    add(&db, "A", src, &key, "first", "FIRST");
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let h = worker.handle();
    let delete = |rel, profile| {
        h.try_delete_mapping(source("A", src, profile).file(rel).unwrap())
            .unwrap()
            .wait()
    };
    assert!(!delete("missing", NEW).unwrap());
    add(&db, "A", src, &key, "ƛ", "ƛ");
    let single = tables(&db);
    assert!(matches!(
        delete("Ƛ", NEW),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    ));
    assert_eq!(tables(&db), single);
    add(&db, "A", src, &key, "Ƛ", "Ƛ");
    let both = tables(&db);
    assert!(matches!(
        delete("Ƛ", NEW),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    ));
    assert_eq!(tables(&db), both);
    assert!(delete("first", OLD).unwrap());
    assert!(!delete("first", OLD).unwrap());
    assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
}

#[test]
fn delete_reports_failure_at_commit_and_permits_a_durable_retry() {
    let fixture = Database::new();
    let observer = fixture.open();
    observer
        .pragma_update(None, "journal_mode", "DELETE")
        .unwrap();
    let path = base().to_str().unwrap();
    add(&observer, "locked", path, path, "file", "file");
    let db = fixture.open();
    db.busy_timeout(std::time::Duration::ZERO).unwrap();
    let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
    let h = worker.handle();
    let delete = || {
        h.try_delete_mapping(source("locked", path, OLD).file("file").unwrap())
            .unwrap()
            .wait()
    };
    observer.execute_batch("BEGIN").unwrap();
    let before = tables(&observer);
    assert!(matches!(
        delete(),
        Err(ReceiptError::History(HistoryError::Busy))
    ));
    observer.execute_batch("ROLLBACK").unwrap();
    assert_eq!(tables(&observer), before);
    assert!(delete().unwrap());
    assert!(!delete().unwrap());
    let drained = worker.shutdown().unwrap();
    assert_eq!(drained.failed_writes, 1);
    assert!(drained.connection.is_autocommit());
    let mut expected = before;
    expected[0].retain(|r| r[1] != Value::Text("locked".into()));
    assert_eq!(tables(&fixture.open()), expected);
}

#[test]
fn delete_checks_the_indexes_it_maintains_and_accepts_unreadable_nonkey_metadata() {
    let fixture = Database::new();
    let db = fixture.open();
    let src = base().to_str().unwrap();
    for name in ["null", "indexed", "wide"] {
        add(&db, "A", src, src, name, name);
    }
    db.execute(
        "UPDATE sync_entries SET asset_id=? WHERE relative_path='wide'",
        ["a".repeat(128 * 1024 + 1)],
    )
    .unwrap();
    db.execute("UPDATE sync_entries SET asset_id='ordinary-id',last_synchronized_at_utc='invalid-date' WHERE relative_path='indexed'",[]).unwrap();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let h = worker.handle();
    let delete = |name| {
        h.try_delete_mapping(source("A", src, OLD).file(name).unwrap())
            .unwrap()
            .wait()
    };
    let read = || {
        h.try_get_mapping(source("A", src, OLD).file("indexed").unwrap(), BUDGET)
            .unwrap()
            .wait()
    };
    assert!(matches!(
        read(),
        Err(ReceiptError::History(HistoryError::Source(_)))
    ));
    let before = tables(&db);
    assert!(matches!(
        delete("indexed"),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    ));
    assert_eq!(tables(&db), before);
    assert!(delete("null").unwrap());
    assert!(!delete("missing").unwrap());
    db.execute(
        "UPDATE sync_entries SET asset_id='short-id' WHERE relative_path='wide'",
        [],
    )
    .unwrap();
    assert!(delete("indexed").unwrap());
    assert!(!delete("indexed").unwrap());
    assert_eq!(worker.shutdown().unwrap().failed_writes, 1);
}
