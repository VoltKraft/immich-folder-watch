use super::{Database, logical_cwd as cwd, state_rows};
use ifw_persistence::{
    account_history::HistoryError,
    config_yaml::LegacyTextProfile,
    repair_json::DecodeError,
    repair_model::{ModelError, ValidatedRepair},
    worker::{MappingPathMode, MappingReadBudget, MappingSource, ReceiptError, StorageWorker},
};
use rusqlite::{Connection, params};
use serde_json::json;
use std::{
    mem::size_of,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
};

const OLD: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;
const NEW: LegacyTextProfile = LegacyTextProfile::IcuUnicode17_0;
const BUDGET: MappingReadBudget = MappingReadBudget {
    max_rows: 100,
    max_bytes: 1024 * 1024,
};

fn source(account: &str, name: &str, profile: LegacyTextProfile) -> MappingSource {
    MappingSource::new(account, name, cwd(), profile).unwrap()
}
fn record(account: &str, source: &str, relative: &str) -> String {
    json!({
       "OriginalEntry":{"AccountScope":account,"SourcePath":source,"RelativePath":relative,
            "AlbumName":"", "FileSize":42, "LastWriteTimeUtc":"2024-02-29T00:00:00.0000001Z",
            "LastSynchronizedAtUtc":"2024-02-29T00:00:00Z"},
        "CreationTimeUtc":"2024-02-29T00:00:00Z","LastWriteTimeUtc":"2024-02-29T00:00:00Z",
        "ContentSha256":"ab".repeat(32),
    })
    .to_string()
}
fn add(db: &Connection, account: &str, source: &str, relative: &str, json: &str) {
    db.execute(
        "INSERT INTO main.sync_timestamp_repairs VALUES(?1,?2,?3,?4)",
        params![account, source, relative, json],
    )
    .unwrap();
}
#[test]
fn shared_upload_refuses_an_orphan_repair_only_at_its_own_key() {
    for mode in [MappingPathMode::Sensitive, MappingPathMode::Insensitive] {
        let fixture = Database::new();
        let db = fixture.open();
        let src = cwd().to_str().unwrap();
        let source_key = if mode == MappingPathMode::Insensitive {
            src.to_uppercase()
        } else {
            src.into()
        };
        let worker = StorageWorker::start_with_path_mode(fixture.open(), mode).unwrap();
        let lookup = |file: &str| {
            worker
                .handle()
                .try_get_shared_upload_mapping(
                    source("repair", src, OLD).file(file).unwrap(),
                    BUDGET,
                )
                .unwrap()
                .wait()
        };
        assert!(lookup("ORPHAN.JPG").unwrap().is_none());
        add(
            &db,
            "repair",
            &source_key,
            "ORPHAN.JPG",
            &record("repair", src, "ORPHAN.JPG"),
        );
        add(&db, "repair", &source_key, "OTHER.JPG", "{");
        assert!(lookup("UNRELATED.JPG").unwrap().is_none());
        assert_eq!(
            lookup("ORPHAN.JPG").err(),
            Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        );
        if mode == MappingPathMode::Insensitive {
            assert_eq!(
                lookup("orphan.jpg").err(),
                Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
            );
        }
        assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
    }
}

#[test]
fn standalone_sources_preserve_database_order_and_do_not_read_adjacent_broken_json() {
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
        let src = cwd().to_str().unwrap();
        for name in ["𐐀", "Ā", "A", "\u{e000}"] {
            add(&db, "repairs", src, name, &record("repairs", src, name));
        }
        add(&db, "Repairs", src, "A", "{");
        add(&db, "repairs", "unrelated", "A", "{");
        let state = state_rows(&db, "sync_timestamp_repairs");
        let worker =
            StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive)
                .unwrap();
        let list = |account, name, budget| {
            worker
                .handle()
                .try_get_timestamp_repairs(source(account, name, NEW), budget, None, |_| None)
                .unwrap()
                .wait()
        };
        let items = list("repairs", src, BUDGET).unwrap();
        assert_eq!(
            items
                .iter()
                .map(|r| r.original_entry().relative_path())
                .collect::<Vec<_>>(),
            expected
        );
        assert_eq!(items[0].content_sha256(), "AB".repeat(32));
        assert!(
            list(
                "absent",
                src,
                MappingReadBudget {
                    max_rows: 0,
                    max_bytes: 0
                }
            )
            .unwrap()
            .is_empty()
        );
        assert_eq!(state_rows(&db, "sync_timestamp_repairs"), state);
        let closed = worker.shutdown().unwrap();
        assert_eq!(
            (closed.failed_writes, closed.connection.total_changes()),
            (0, 0)
        );
    }
}
#[test]
fn whole_budget_precedes_local_clock_and_invalid_late_row_never_returns_a_prefix() {
    let fixture = Database::new();
    let db = fixture.open();
    let src = cwd().to_str().unwrap();
    let first = record("t", src, "a").replace("2024-02-29T00:00:00Z", "2024-02-29T00:00:00");
    let last = record("t", src, "b");
    add(&db, "t", src, "a", &first);
    add(&db, "t", src, "b", &last);
    let worker =
        StorageWorker::start_with_path_mode(fixture.open(), MappingPathMode::Sensitive).unwrap();
    let calls = Arc::new(AtomicUsize::new(0));
    let read = |budget| {
        let calls = Arc::clone(&calls);
        worker
            .handle()
            .try_get_timestamp_repairs(source("t", src, OLD), budget, None, move |_| {
                calls.fetch_add(1, Ordering::SeqCst);
                Some(60)
            })
            .unwrap()
            .wait()
    };
    let exact = MappingReadBudget {
        max_rows: 2,
        max_bytes: first.len() + last.len() + 2 * (size_of::<ValidatedRepair>() + 2),
    };
    for budget in [
        MappingReadBudget {
            max_rows: 1,
            ..exact
        },
        MappingReadBudget {
            max_bytes: exact.max_bytes - 1,
            ..exact
        },
    ] {
        assert_eq!(
            read(budget).err(),
            Some(ReceiptError::History(HistoryError::MappingReadLimit))
        );
    }
    assert_eq!(calls.load(Ordering::SeqCst), 0);
    let all = read(exact).unwrap();
    assert_eq!(
        all[1].creation_time_utc().ticks() - all[0].creation_time_utc().ticks(),
        3600 * 10_000_000
    );
    assert!(calls.load(Ordering::SeqCst) > 0);
    let missing = worker
        .handle()
        .try_get_timestamp_repairs(source("t", src, OLD), exact, None, |_| None)
        .unwrap()
        .wait()
        .err();
    assert!(matches!(
        missing,
        Some(ReceiptError::History(HistoryError::RepairDecode(
            DecodeError::LocalOffsetRequired(_)
        )))
    ));
    db.execute("UPDATE sync_timestamp_repairs SET repair_json='{' WHERE account_scope='t' AND relative_path_key='b'",[]).unwrap();
    assert_eq!(
        read(BUDGET).err(),
        Some(ReceiptError::History(HistoryError::RepairDecode(
            DecodeError::InvalidRecord
        )))
    );
    assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
}
#[test]
fn relative_payloads_require_the_recorded_process_directory_and_never_open_labels() {
    let fixture = Database::new();
    let db = fixture.open();
    let original = cwd().join("store-working-directory");
    let requested = original.join("offline");
    let src = requested.to_str().unwrap();
    let label = "..\0unopened";
    add(&db, "a", src, label, &record("a", "offline", label));
    let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
    let read = |explicit| {
        worker
            .handle()
            .try_get_timestamp_repairs(source("a", src, OLD), BUDGET, explicit, |_| None)
            .unwrap()
            .wait()
    };
    assert_eq!(
        read(None).err(),
        Some(ReceiptError::History(HistoryError::RepairModel(
            ModelError::InvalidWorkingDirectory
        )))
    );
    assert_eq!(
        read(Some(cwd().to_owned())).err(),
        Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
    );
    let list = read(Some(original)).unwrap();
    assert_eq!(list[0].original_entry().relative_path(), label);
    assert_eq!(list[0].original_entry().source_path(), src);
    assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
}
#[test]
fn original_account_and_whole_historical_key_pair_must_explain_membership() {
    let fixture = Database::new();
    let db = fixture.open();
    let stored = cwd().join("ƛ").to_str().unwrap().to_ascii_uppercase();
    let display = cwd().join("ƛ");
    let alias = cwd().join("Ƛ");
    let display = display.to_str().unwrap();
    let alias = alias.to_str().unwrap();
    add(&db, "A", &stored, "FILE", &record("A", display, "file"));
    add(&db, "B", &stored, "Ƛ", &record("B", display, "ƛ"));
    add(&db, "C", &stored, "FILE", &record("c", display, "file"));
    let stable = cwd().to_str().unwrap().to_ascii_uppercase();
    // Listing a whole source has no requested filename. One qualified writer
    // produced both physical keys, even when the reader would uppercase ƛ.
    add(&db, "D", &stable, "ƛ", &record("D", &stable, "ƛ"));
    let newer = alias.to_ascii_uppercase();
    add(&db, "E", &newer, "FILE", &record("E", display, "file"));
    let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Insensitive).unwrap();
    let read = |account, src, profile| {
        worker
            .handle()
            .try_get_timestamp_repairs(source(account, src, profile), BUDGET, None, |_| None)
            .unwrap()
            .wait()
    };
    assert_eq!(read("A", display, OLD).unwrap().len(), 1);
    assert_eq!(read("E", alias, NEW).unwrap().len(), 1);
    assert_eq!(
        read("D", &stable, NEW).unwrap()[0]
            .original_entry()
            .relative_path(),
        "ƛ"
    );
    for (account, name, profile) in [
        ("A", alias, NEW),
        ("A", alias, OLD),
        ("B", display, OLD),
        ("C", display, OLD),
        ("E", alias, OLD),
    ] {
        assert_eq!(
            read(account, name, profile).err(),
            Some(ReceiptError::History(HistoryError::UnresolvedMappingKey))
        );
    }
    assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
}

#[test]
fn oversized_journals_and_index_keys_are_bounded_before_materialization() {
    const GUARD: &str = "IFW_REPAIR_LIST_SQLITE_HEAP";
    if std::env::var_os(GUARD).is_none() {
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "repair_read::oversized_journals_and_index_keys_are_bounded_before_materialization",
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
        assert!(String::from_utf8_lossy(&output.stdout).contains("bounded journal read passed"));
        return;
    }
    let fixture = Database::new();
    let db = fixture.open();
    let src = cwd().to_str().unwrap();
    for scope in ["healthy", "over-json", "over-key", "over-type"] {
        add(&db, scope, src, "file", &record(scope, src, "file"));
    }
    db.execute("UPDATE sync_timestamp_repairs SET repair_json=CAST(zeroblob(4194304) AS TEXT) WHERE account_scope='over-json'",[]).unwrap();
    db.execute("UPDATE sync_timestamp_repairs SET relative_path_key=CAST(zeroblob(4194304) AS TEXT) WHERE account_scope='over-key'",[]).unwrap();
    db.execute("UPDATE sync_timestamp_repairs SET repair_json=zeroblob(4194304) WHERE account_scope='over-type'",[]).unwrap();
    drop(db);
    let db = fixture.open();
    let ceiling: i64 = db
        .query_one("PRAGMA hard_heap_limit=2097152", [], |r| r.get(0))
        .unwrap();
    assert_eq!(ceiling, 2 * 1024 * 1024);
    let direct=db.query_one("SELECT repair_json FROM sync_timestamp_repairs NOT INDEXED WHERE account_scope='over-json'",[],|r|r.get::<_,String>(0)).unwrap_err();
    assert_eq!(
        direct.sqlite_error_code(),
        Some(rusqlite::ErrorCode::OutOfMemory)
    );
    let worker = StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive).unwrap();
    let read = |scope| {
        worker
            .handle()
            .try_get_timestamp_repairs(source(scope, src, NEW), BUDGET, None, |_| None)
            .unwrap()
            .wait()
    };
    for scope in ["over-json", "over-key"] {
        assert_eq!(
            read(scope).err(),
            Some(ReceiptError::History(HistoryError::MappingReadLimit))
        );
    }
    assert!(matches!(
        read("over-type").err(),
        Some(ReceiptError::History(HistoryError::Source(_)))
    ));
    assert_eq!(read("healthy").unwrap().len(), 1);
    assert_eq!(worker.shutdown().unwrap().failed_writes, 0);
    println!("bounded journal read passed");
}
