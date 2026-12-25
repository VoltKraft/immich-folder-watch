use ifw_persistence::{
    SnapshotError,
    album_store::{AlbumError, AlbumKey, AlbumStore},
};
use rusqlite::Connection;

const SQL: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
const PRIMARY: AlbumKey<'static> = AlbumKey {
    account_scope: "29975cc6cf48f8943e4321a7c8cf9e3db160d3f68c7331bda0c2b3650c9beb13",
    source_key: "/ifw-synthetic/Média",
    directory_key: "Straße",
};

fn fixture() -> Connection {
    let db = Connection::open_in_memory().unwrap();
    db.execute_batch(SQL).unwrap();
    db
}

#[test]
fn respects_exact_keys_conflicts_and_rename_row_identity() {
    let mut db = fixture();
    let mut tx = db.transaction().unwrap();
    let store = AlbumStore::new(&mut tx).unwrap();
    let destination = AlbumKey {
        directory_key: "NEW",
        ..PRIMARY
    };
    assert_eq!(
        store.get(PRIMARY).unwrap().as_deref(),
        Some("album-exact-id")
    );
    assert_eq!(
        store.get(AlbumKey {
            directory_key: "STRAßE",
            ..PRIMARY
        }),
        Ok(None)
    );
    assert_eq!(
        store.save(PRIMARY, "album-replacement"),
        Err(AlbumError::Conflict)
    );
    assert_eq!(
        store.save(PRIMARY, "album-exact-id"),
        Err(AlbumError::Conflict)
    );
    assert_eq!(
        store.save(destination, "album-exact-id"),
        Err(AlbumError::Conflict)
    );
    store.save(destination, "other-id").unwrap();
    assert_eq!(
        store.rename(PRIMARY, "NEW", "album-exact-id"),
        Err(AlbumError::Conflict)
    );
    assert_eq!(store.remove(PRIMARY, "ALBUM-EXACT-ID"), Ok(false));
    assert_eq!(
        store.rename(PRIMARY, "NEW", "ALBUM-EXACT-ID"),
        Err(AlbumError::OwnershipChanged)
    );
    assert_eq!(store.get(destination).unwrap().as_deref(), Some("other-id"));
    assert_eq!(store.remove(destination, "other-id"), Ok(true));
    assert_eq!(store.remove(destination, "other-id"), Ok(false));
    store.rename(PRIMARY, "NEW", "album-exact-id").unwrap();
    store.rename(destination, "NEW", "album-exact-id").unwrap();
    assert_eq!(store.get(PRIMARY), Ok(None));
    assert_eq!(
        store.get(destination).unwrap().as_deref(),
        Some("album-exact-id")
    );
    tx.commit().unwrap();
    let rowid: i64 = db
        .query_one(
            "SELECT rowid FROM owned_albums WHERE album_id='album-exact-id'",
            [],
            |r| r.get(0),
        )
        .unwrap();
    assert_eq!(rowid, 2);
}

#[test]
fn revocation_spans_only_the_exact_account_and_leaves_sync_state_intact() {
    let mut db = fixture();
    let mut tx = db.transaction().unwrap();
    let store = AlbumStore::new(&mut tx).unwrap();
    let second_root = AlbumKey {
        source_key: "/OTHER",
        ..PRIMARY
    };
    store.save(second_root, "album-exact-id").unwrap();
    let other = AlbumKey {
        account_scope: "test control",
        ..PRIMARY
    };
    store.save(other, "album-exact-id").unwrap();
    assert_eq!(store.revoke(PRIMARY.account_scope), Ok(2));
    assert_eq!(store.revoke(PRIMARY.account_scope), Ok(0));
    assert_eq!(store.get(PRIMARY), Ok(None));
    assert_eq!(store.get(second_root), Ok(None));
    assert_eq!(store.get(other).unwrap().as_deref(), Some("album-exact-id"));
    assert_eq!(store.revoke("TEST CONTROL"), Ok(0));
    tx.commit().unwrap();
    let counts: (i64, i64, i64, i64) = db.query_one(
        "SELECT (SELECT count(*) FROM owned_albums), (SELECT count(*) FROM sync_timestamp_repairs),
                (SELECT count(*) FROM sync_entries), (SELECT count(*) FROM sync_account_status)",
        [], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
    ).unwrap();
    assert_eq!(counts, (2, 1, 4, 2));
}

#[test]
fn mutations_follow_the_callers_transaction() {
    let mut db = fixture();
    let mut tx = db.transaction().unwrap();
    let store = AlbumStore::new(&mut tx).unwrap();
    let extra = AlbumKey {
        directory_key: "new",
        ..PRIMARY
    };
    store.save(extra, "noncommitted").unwrap();
    assert_eq!(store.remove(PRIMARY, "album-exact-id"), Ok(true));
    tx.rollback().unwrap();
    let mut tx = db.transaction().unwrap();
    let store = AlbumStore::new(&mut tx).unwrap();
    assert_eq!(
        store.get(PRIMARY).unwrap().as_deref(),
        Some("album-exact-id")
    );
    assert_eq!(store.get(extra), Ok(None));
    for directory in ["", "\u{a0}", ".", "..", "a/b", "a\\b"] {
        assert_eq!(
            store.rename(PRIMARY, directory, "album-exact-id"),
            Err(AlbumError::InvalidValue("directory key"))
        );
    }
    assert_eq!(
        store.save(extra, "\u{2003}"),
        Err(AlbumError::InvalidValue("ID"))
    );
    assert_eq!(
        store.revoke(" "),
        Err(AlbumError::InvalidValue("account scope"))
    );
}

#[test]
fn every_operation_stops_after_sqlite_rolls_back_the_transaction() {
    let db = fixture();
    // Keep a test-only alias to induce a SQLite rollback while the product
    // store still exclusively borrows the transaction.
    let mut tx = db.unchecked_transaction().unwrap();
    let store = AlbumStore::new(&mut tx).unwrap();
    let extra = AlbumKey {
        directory_key: "new",
        ..PRIMARY
    };
    store.save(extra, "temporary").unwrap();
    let failed = db.execute(
        "INSERT OR ROLLBACK INTO owned_albums SELECT * FROM owned_albums",
        [],
    );
    assert!(failed.is_err());
    assert!(db.is_autocommit());
    assert_eq!(store.get(PRIMARY), Err(AlbumError::TransactionEnded));
    assert_eq!(
        store.save(extra, "new-id"),
        Err(AlbumError::TransactionEnded)
    );
    assert_eq!(
        store.remove(PRIMARY, "album-exact-id"),
        Err(AlbumError::TransactionEnded)
    );
    assert_eq!(
        store.rename(PRIMARY, "new", "album-exact-id"),
        Err(AlbumError::TransactionEnded)
    );
    assert_eq!(
        store.revoke(PRIMARY.account_scope),
        Err(AlbumError::TransactionEnded)
    );
    assert_eq!(
        AlbumStore::new(&mut tx).err(),
        Some(AlbumError::TransactionEnded)
    );
    let count: i64 = tx
        .query_one("SELECT count(*) FROM owned_albums", [], |r| r.get(0))
        .unwrap();
    assert_eq!(count, 2);
}

#[test]
fn refuses_future_version_missing_constraints_and_cross_table_effects() {
    let cases = [
        ("PRAGMA user_version=2", SnapshotError::UnsupportedVersion(2)),
        ("DROP TABLE owned_albums", SnapshotError::UnsupportedSchema),
        ("DROP TABLE owned_albums; CREATE TABLE owned_albums(account_scope TEXT NOT NULL,
          source_key TEXT NOT NULL,directory_key TEXT NOT NULL,album_id TEXT NOT NULL,
          PRIMARY KEY(account_scope,source_key,directory_key))", SnapshotError::UnsupportedSchema),
        ("DROP TABLE owned_albums; CREATE TABLE owned_albums(account_scope TEXT NOT NULL,
          source_key TEXT NOT NULL,directory_key TEXT NOT NULL,album_id TEXT NOT NULL,
          PRIMARY KEY(account_scope,source_key,directory_key), UNIQUE(account_scope,source_key,album_id COLLATE NOCASE))",
          SnapshotError::UnsupportedSchema),
        ("CREATE TRIGGER change_history AFTER DELETE ON owned_albums BEGIN DELETE FROM sync_account_status; END",
          SnapshotError::UnsupportedSchema),
        ("CREATE TEMP TRIGGER change_history AFTER DELETE ON main.owned_albums BEGIN DELETE FROM sync_account_status; END",
          SnapshotError::UnsupportedSchema),
        ("CREATE TABLE child(a,b,c, FOREIGN KEY(a,b,c) REFERENCES owned_albums(account_scope,source_key,directory_key) ON DELETE CASCADE)",
          SnapshotError::UnsupportedSchema),
    ];
    for (sql, expected) in cases {
        let mut db = fixture();
        db.execute_batch(sql).unwrap();
        let mut tx = db.transaction().unwrap();
        assert_eq!(
            AlbumStore::new(&mut tx).err(),
            Some(AlbumError::Schema(expected))
        );
    }
}
