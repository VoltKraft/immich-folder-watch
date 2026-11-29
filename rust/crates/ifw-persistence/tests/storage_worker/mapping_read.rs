use super::{Database, state_rows};
use ifw_persistence::{
    SyncEntry,
    account_history::HistoryError,
    config_yaml::LegacyTextProfile,
    worker::{MappingPathMode, MappingReadBudget, MappingSource, ReceiptError, StorageWorker},
};
use rusqlite::{Connection, params};
use std::{mem::size_of, path::Path};

const BUDGET: MappingReadBudget = MappingReadBudget {
    max_rows: 100,
    max_bytes: 2 * 1024 * 1024,
};
const OLD: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;
const NEW: LegacyTextProfile = LegacyTextProfile::IcuUnicode17_0;

// These are database labels. No fixture opens the named source.
fn base() -> &'static Path {
    if cfg!(windows) {
        Path::new(r"C:\ifw-read-fixture")
    } else {
        Path::new("/ifw-read-fixture")
    }
}

fn source(ac: &str, path: &str, profile: LegacyTextProfile) -> MappingSource {
    MappingSource::new(ac, path, base(), profile).unwrap()
}

fn add(db: &Connection, ac: &str, source: &str, source_key: &str, rel: &str, rel_key: &str) {
    db.execute("INSERT INTO sync_entries(account_scope,source_path,source_key,relative_path,relative_path_key,asset_id,album_name,file_size,last_write_time_utc,direction,status,last_synchronized_at_utc,tombstone_expires_at_utc)
       VALUES(?1,?2,?3,?4,?5,NULL,'',2,'2024-01-02T03:04:05.1234567+00:00',1,0,'2024-01-02T03:04:06.1234567+00:00',NULL)",params![ac,source,source_key,rel,rel_key]).unwrap();
}

#[test]
fn result_budgets_and_decode_failures_never_publish_partial_state() {
    let fixture = Database::new();
    let db = fixture.open();
    let base = base().join("watch");
    let src = base.to_str().unwrap();
    add(&db, "A", src, src, "second", "second");
    add(&db, "A", src, src, "first", "first");
    add(&db, "a", src, src, "first", "first");
    let state = || {
        [
            "sync_entries",
            "sync_account_status",
            "sync_timestamp_repairs",
            "owned_albums",
        ]
        .map(|t| state_rows(&db, t))
    };
    let initial = state();
    let storage =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let handle = storage.handle();
    let list = |budget| {
        handle
            .try_get_source_entries(source("A", src, OLD), budget)
            .unwrap()
            .wait()
    };
    let get = |name, budget| {
        handle
            .try_get_mapping(source("A", src, OLD).file(name).unwrap(), budget)
            .unwrap()
            .wait()
    };
    let chunk = |rel: &str| size_of::<SyncEntry>() + 1 + 2 * src.len() + 2 * rel.len() + 2 * 33;
    let exact = MappingReadBudget {
        max_rows: 2,
        max_bytes: chunk("first") + chunk("second"),
    };
    assert_eq!(
        list(exact)
            .unwrap()
            .iter()
            .map(|r| r.relative_path.as_str())
            .collect::<Vec<_>>(),
        ["first", "second"]
    );
    for insufficient in [
        MappingReadBudget {
            max_rows: 1,
            ..exact
        },
        MappingReadBudget {
            max_bytes: exact.max_bytes - 1,
            ..exact
        },
    ] {
        assert!(matches!(
            list(insufficient),
            Err(ReceiptError::History(HistoryError::MappingReadLimit))
        ));
    }
    assert!(matches!(
        get(
            "first",
            MappingReadBudget {
                max_rows: 1,
                max_bytes: chunk("first") - 1
            }
        ),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    ));
    let zero = MappingReadBudget {
        max_rows: 0,
        max_bytes: 0,
    };
    assert!(get("missing", zero).unwrap().is_none());
    assert!(
        handle
            .try_get_source_entries(source("other", src, OLD), zero)
            .unwrap()
            .wait()
            .unwrap()
            .is_empty()
    );
    assert_eq!(state(), initial);
    db.execute("UPDATE sync_entries SET last_synchronized_at_utc='2001-01-02T99:04:05.1234567+00:00' WHERE relative_path='second'",[]).unwrap();
    let damaged = state();
    assert!(matches!(
        list(BUDGET),
        Err(ReceiptError::History(HistoryError::Source(_)))
    ));
    assert!(get("first", BUDGET).unwrap().is_some());
    assert!(matches!(
        get("second", BUDGET),
        Err(ReceiptError::History(HistoryError::Source(_)))
    ));
    assert_eq!(state(), damaged);
    let drained = storage.shutdown().unwrap();
    assert_eq!(drained.failed_writes, 0);
    assert_eq!(drained.connection.total_changes(), 0);
}

#[test]
fn mixed_historical_source_and_file_keys_cannot_hide_behind_an_unchanged_uppercase_query() {
    let fixture = Database::new();
    let db = fixture.open();
    let old = base().join("ƛ");
    let new = base().join("Ƛ");
    let old = old.to_str().unwrap();
    let new = new.to_str().unwrap();
    let base = base().to_str().unwrap().to_ascii_uppercase();
    let old_key = Path::new(&base).join("ƛ");
    let old_key = old_key.to_str().unwrap();
    let new_key = Path::new(&base).join("Ƛ");
    let new_key = new_key.to_str().unwrap();
    add(&db, "A", old, old_key, "visible", "VISIBLE");
    add(&db, "B", new, new_key, "ƛ", "ƛ");
    let storage =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let handle = storage.handle();
    let list = |ac, name, profile| {
        handle
            .try_get_source_entries(source(ac, name, profile), BUDGET)
            .unwrap()
            .wait()
    };
    let one = |ac, name, rel, profile| {
        handle
            .try_get_mapping(source(ac, name, profile).file(rel).unwrap(), BUDGET)
            .unwrap()
            .wait()
    };
    let unresolved = |e| {
        matches!(
            e,
            Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        )
    };
    assert!(unresolved(list("A", new, NEW).err()));
    assert!(unresolved(one("A", new, "visible", NEW).err()));
    assert_eq!(list("A", old, OLD).unwrap().len(), 1);
    assert!(unresolved(one("B", new, "Ƛ", NEW).err()));
    assert!(unresolved(list("B", new, NEW).err()));
    assert!(one("B", new, "ƛ", OLD).unwrap().is_some());
    add(&db, "A", new, new_key, "added", "ADDED");
    add(&db, "B", new, new_key, "Ƛ", "Ƛ");
    assert!(unresolved(list("A", new, NEW).err()));
    assert!(unresolved(one("B", new, "Ƛ", NEW).err()));
    assert!(one("outside", new, "Ƛ", NEW).unwrap().is_none());
    assert_eq!(storage.shutdown().unwrap().failed_writes, 0);
}

#[test]
fn unexplained_keys_cannot_establish_absence_or_authorize_a_delete() {
    let fixture = Database::new();
    let db = fixture.open();
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let handle = worker.handle();
    let folder = base().join("ƛ");
    let folder = folder.to_str().unwrap();
    let upper = base().to_str().unwrap().to_ascii_uppercase();
    let old_key = Path::new(&upper).join("ƛ");
    let old_key = old_key.to_str().unwrap();
    add(&db, "control", folder, old_key, "ok", "OK");

    let target = source("account", folder, OLD);
    let absent = || target.clone().file("missing").unwrap();
    assert!(
        handle
            .try_get_mapping(absent(), BUDGET)
            .unwrap()
            .wait()
            .unwrap()
            .is_none()
    );
    add(&db, "account", folder, "unexplained source key", "ok", "OK");
    let refuses = |error| error == Some(ReceiptError::History(HistoryError::UnresolvedMappingKey));
    for (source_key, relative_key) in [
        ("unexplained source key", "OK"),
        (old_key, "unexplained file key"),
        // The older table explains the source and only the newer table explains the file.
        (old_key, "Ƛ"),
    ] {
        db.execute("UPDATE sync_entries SET source_key=?1,relative_path='ƛ',relative_path_key=?2 WHERE account_scope='account'",
            params![source_key, relative_key]).unwrap();
        let before = state_rows(&db, "sync_entries");
        let unrelated = handle
            .try_get_source_entries(source("account", "separate-folder", OLD), BUDGET)
            .unwrap()
            .wait();
        if source_key == "unexplained source key" {
            assert!(refuses(unrelated.err()));
        } else {
            assert!(unrelated.unwrap().is_empty());
        }
        assert!(refuses(
            handle
                .try_get_source_entries(target.clone(), BUDGET)
                .unwrap()
                .wait()
                .err()
        ));
        assert!(refuses(
            handle
                .try_get_mapping(absent(), BUDGET)
                .unwrap()
                .wait()
                .err()
        ));
        assert!(refuses(
            handle.try_delete_mapping(absent()).unwrap().wait().err()
        ));
        assert_eq!(before, state_rows(&db, "sync_entries"));
        assert!(
            handle
                .try_get_mapping(source("control", folder, OLD).file("ok").unwrap(), BUDGET)
                .unwrap()
                .wait()
                .unwrap()
                .is_some()
        );
    }
    assert_eq!(worker.shutdown().unwrap().failed_writes, 3);
}

#[test]
fn point_queries_use_the_writer_modes_that_can_explain_the_same_source() {
    let fixture = Database::new();
    let db = fixture.open();
    let origin = base().join("ƛ");
    let origin = origin.to_str().unwrap();
    let key = Path::new(&base().to_str().unwrap().to_ascii_uppercase()).join("Ƛ");
    add(&db, "A", origin, key.to_str().unwrap(), "Ƛ", "Ƛ");
    let older = Path::new(&base().to_str().unwrap().to_ascii_uppercase()).join("ƛ");
    add(&db, "C", origin, older.to_str().unwrap(), "Ƛ", "Ƛ");
    let plain = base().to_str().unwrap();
    add(&db, "B", plain, &plain.to_ascii_uppercase(), "Ƛ", "Ƛ");
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive).unwrap();
    let handle = worker.handle();
    let narrowed = source("A", origin, NEW);
    for _ in 0..2 {
        assert_eq!(
            handle
                .try_get_mapping(narrowed.clone().file("ƛ").unwrap(), BUDGET)
                .unwrap()
                .wait()
                .unwrap()
                .unwrap()
                .relative_path,
            "Ƛ"
        );
        assert_eq!(
            handle
                .try_get_mapping(source("B", plain, NEW).file("ƛ").unwrap(), BUDGET)
                .unwrap()
                .wait()
                .err(),
            Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        );
    }
    assert!(
        handle
            .try_delete_mapping(narrowed.file("ƛ").unwrap())
            .unwrap()
            .wait()
            .unwrap()
    );
    let possible_alias = source("C", origin, OLD).file("ƛ").unwrap();
    assert_eq!(
        handle
            .try_delete_mapping(possible_alias)
            .unwrap()
            .wait()
            .err(),
        Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    assert_eq!(worker.shutdown().unwrap().failed_writes, 1);
}

#[test]
fn oversized_metadata_is_bounded_before_sqlite_projects_a_later_field() {
    const GUARD: &str = "IFW_MAPPING_READ_HEAP_TEST";
    if std::env::var_os(GUARD).is_none() {
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "mapping_read::oversized_metadata_is_bounded_before_sqlite_projects_a_later_field",
                "--nocapture",
            ])
            .env(GUARD, "1")
            .output()
            .unwrap();
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert!(String::from_utf8_lossy(&output.stdout).contains("guarded reads passed"));
        return;
    }
    let fixture = Database::new();
    let db = fixture.open();
    let s = base().join("watch");
    let src = s.to_str().unwrap();
    let o = base().join("other");
    let other = o.to_str().unwrap();
    add(&db, "budget", src, src, "good", "good");
    add(&db, "budget", other, other, "wide", "wide");
    db.execute("UPDATE sync_entries SET asset_id=CAST(zeroblob(4194304) AS TEXT) WHERE relative_path='wide'",[]).unwrap();
    let blob_dir = base().join("blob");
    let blob = blob_dir.to_str().unwrap();
    add(&db, "budget", blob, blob, "bad-blob", "bad-blob");
    db.execute(
        "UPDATE sync_entries SET album_name=zeroblob(4194304) WHERE relative_path='bad-blob'",
        [],
    )
    .unwrap();
    drop(db);
    let db = fixture.open();
    let active: i64 = db
        .query_one("PRAGMA hard_heap_limit=2097152", [], |r| r.get(0))
        .unwrap();
    assert_eq!(active, 2 * 1024 * 1024);
    let direct = db
        .query_one(
            "SELECT asset_id FROM sync_entries NOT INDEXED WHERE relative_path='wide'",
            [],
            |r| r.get::<_, String>(0),
        )
        .unwrap_err();
    assert_eq!(
        direct.sqlite_error_code(),
        Some(rusqlite::ErrorCode::OutOfMemory)
    );
    let storage = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
    let h = storage.handle();
    let list = |s| {
        h.try_get_source_entries(source("budget", s, OLD), BUDGET)
            .unwrap()
            .wait()
    };
    assert!(matches!(
        list(other),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    ));
    assert_eq!(list(src).unwrap().len(), 1);
    assert!(matches!(
        list(blob),
        Err(ReceiptError::History(HistoryError::Source(_)))
    ));
    assert_eq!(list(src).unwrap().len(), 1);
    assert_eq!(storage.shutdown().unwrap().failed_writes, 0);
    println!("guarded reads passed");
}

#[test]
fn unchanged_and_changed_committed_views_keep_indexed_queries_in_scope() {
    use ifw_persistence::{repair_json::RawEntry, repair_model::ValidatedEntry};
    for journal in ["WAL", "DELETE"] {
        let fixture = Database::new();
        let db = fixture.open();
        db.pragma_update(None, "journal_mode", journal).unwrap();
        let case = base().join("media");
        let path = case.to_str().unwrap();
        let key = path.to_ascii_uppercase();
        add(&db, "account", path, &key, "first", "FIRST");
        let storage =
            StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Insensitive)
                .unwrap();
        let h = storage.handle();
        let query = |rel| {
            h.try_get_mapping(source("account", path, NEW).file(rel).unwrap(), BUDGET)
                .unwrap()
                .wait()
        };
        assert_eq!(
            h.try_get_source_entries(source("account", path, NEW), BUDGET)
                .unwrap()
                .wait()
                .unwrap()
                .len(),
            1
        );
        assert!(query("missing").unwrap().is_none());
        let now = super::tick(3);
        for scope in ["another", "account"] {
            let change = RawEntry {
                account_scope: Some(scope.into()),
                source_path: Some(path.into()),
                relative_path: Some("new.jpg".into()),
                asset_id: None,
                album_name: Some("album".into()),
                file_size: 1,
                last_write_time_utc: now,
                direction: 0,
                status: 0,
                last_synchronized_at_utc: now,
                tombstone_expires_at_utc: None,
            };
            h.try_upsert_mapping(ValidatedEntry::from_raw(change, &fixture.0).unwrap())
                .unwrap()
                .wait()
                .unwrap();
            assert_eq!(query("NEW.jpg").unwrap().is_some(), scope == "account");
        }
        db.execute_batch("BEGIN IMMEDIATE").unwrap();
        add(&db, "account", path, &key, "ƛ", "ƛ");
        assert!(query("Ƛ").unwrap().is_none());
        db.execute_batch("COMMIT").unwrap();
        assert!(matches!(
            query("Ƛ"),
            Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        ));
        assert!(matches!(
            h.try_get_source_entries(source("account", path, NEW), BUDGET)
                .unwrap()
                .wait(),
            Err(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        ));
        assert!(query("NEW.jpg").unwrap().is_some());
        assert_eq!(storage.shutdown().unwrap().failed_writes, 0);
    }
}

#[test]
fn sqlite_orders_complete_results_in_the_original_database_encoding() {
    for (encoding, expected) in [
        ("UTF-8", ["A", "Ā", "\u{e000}", "𐐀"]),
        ("UTF-16le", ["Ā", "\u{e000}", "𐐀", "A"]),
        ("UTF-16be", ["A", "Ā", "𐐀", "\u{e000}"]),
    ] {
        let fixture = Database::with_sql(&format!(
            "PRAGMA encoding='{encoding}';\n{}",
            native_fixture!("sensitive.sql")
        ));
        let db = fixture.open();
        let root = base().to_str().unwrap();
        for name in ["𐐀", "Ā", "A", "\u{e000}"] {
            add(&db, "order", root, root, name, name);
        }
        let storage = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
        let entries = storage
            .handle()
            .try_get_source_entries(source("order", root, OLD), BUDGET)
            .unwrap()
            .wait()
            .unwrap();
        assert_eq!(
            entries
                .iter()
                .map(|e| e.relative_path.as_str())
                .collect::<Vec<_>>(),
            expected
        );
        assert_eq!(storage.shutdown().unwrap().failed_writes, 0);
    }
}

#[path = "mapping_delete.rs"]
mod delete;
