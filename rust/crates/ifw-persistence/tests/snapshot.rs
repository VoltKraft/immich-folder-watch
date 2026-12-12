use ifw_legacy::{EntryStatus, TransferDirection};
use ifw_persistence::{Snapshot, SnapshotError};
use rusqlite::Connection;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};

const FIXTURE: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        loop {
            let name = format!(
                "ifw-snapshot-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            );
            let dir = std::env::temp_dir().join(name);
            match fs::create_dir(&dir) {
                Ok(()) => {
                    let fixture = Self(dir);
                    fixture.sql(FIXTURE);
                    return fixture;
                }
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => continue,
                Err(e) => panic!("could not create a private fixture directory: {e}"),
            }
        }
    }

    fn path(&self) -> PathBuf {
        self.0.join("synth.db")
    }

    fn sql(&self, sql: &str) {
        Connection::open(self.path())
            .unwrap()
            .execute_batch(sql)
            .unwrap();
    }

    fn open(&self) -> Result<Snapshot, SnapshotError> {
        Snapshot::open(&self.path())
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn preserves_persisted_keys_nulls_rowids_and_every_tick() {
    let fixture = Fixture::new();
    fixture.sql(
        "UPDATE sync_entries SET rowid = -17, relative_path_key = 'OLD KEY',
                    source_key = 'Old Root' WHERE status = 1;
                 UPDATE sync_entries SET asset_id = '' WHERE relative_path = 'download.bin';
                 UPDATE sync_account_status SET rowid = 80 WHERE rowid = 1;",
    );
    let original = fs::read(fixture.path()).unwrap();
    let snapshot = fixture.open().unwrap();
    let mut ids = Vec::new();
    let mut empty = false;
    snapshot
        .visit_entries(|entry| {
            ids.push(entry.rowid);
            if entry.rowid == -17 {
                assert_eq!(entry.status, EntryStatus::Tombstone);
                assert_eq!(entry.direction, TransferDirection::Upload);
                assert_eq!(entry.relative_path, "removed.jpg");
                assert_eq!(entry.relative_path_key, "OLD KEY");
                assert_eq!(entry.source_path, "/ifw-synthetic/Média");
                assert_eq!(entry.source_key, "Old Root");
                assert!(entry.asset_id.is_none());
                assert_eq!(entry.file_size, 9_007_199_254_740_993);
                let expiry = entry.tombstone_expires_at_utc.unwrap();
                assert_eq!(expiry.format_sql(), "2024-02-29T03:06:05.1234567+00:00");
                assert_eq!(expiry.ticks() % 10_000_000, 1_234_567);
            }
            if entry.relative_path == "download.bin" {
                empty = entry.asset_id.as_deref() == Some("");
                assert_eq!(entry.direction, TransferDirection::Download);
            }
            Ok::<_, SnapshotError>(())
        })
        .unwrap();
    assert_eq!(ids, [-17, 1, 2, 3]);
    assert!(empty);
    assert!(snapshot.has_account_status_table());
    let mut accounts = Vec::new();
    snapshot
        .visit_account_status(|account| {
            accounts.push((account.rowid, account.last_successful_sync_utc.ticks()));
            Ok::<_, SnapshotError>(())
        })
        .unwrap();
    assert_eq!(accounts[0].0, 2);
    assert_eq!(accounts[1].0, 80);
    assert_eq!(accounts[0].1 - accounts[1].1, 36_000_000_000);
    drop(snapshot);
    assert_eq!(original, fs::read(fixture.path()).unwrap());
    assert_eq!(fs::read_dir(&fixture.0).unwrap().count(), 1);
}

#[test]
fn distinguishes_absent_account_table_from_empty_without_backfill() {
    let fixture = Fixture::new();
    fixture.sql("DELETE FROM sync_account_status;");
    assert!(fixture.open().unwrap().has_account_status_table());
    fixture.sql("DROP TABLE sync_account_status;");
    let before = fs::read(fixture.path()).unwrap();
    let snapshot = fixture.open().unwrap();
    assert!(!snapshot.has_account_status_table());
    snapshot
        .visit_account_status::<SnapshotError>(|_| panic!("unexpected summary"))
        .unwrap();
    drop(snapshot);
    assert_eq!(before, fs::read(fixture.path()).unwrap());
}

#[test]
fn preserves_album_identity_and_raw_repair_text_in_signed_rowid_order() {
    let fixture = Fixture::new();
    let album_id = " Album-ß\0X ";
    let repair_json = "{\n \"\u{03c3}\": \"\\u00e9\", \"n\": 1.00 }\n";
    {
        let db = Connection::open(fixture.path()).unwrap();
        db.execute(
            "UPDATE owned_albums SET rowid = -11, account_scope = 'Acct', source_key = 'Raw Root',
                        directory_key = 'Ordİnal', album_id = ?1 WHERE rowid = 2",
            [album_id],
        )
        .unwrap();
        db.execute(
            "INSERT INTO sync_timestamp_repairs
                        (_rowid_, account_scope, source_key, relative_path_key, repair_json)
                    VALUES (-50, 'Acct', 'raw:Key', 'Rel\\Name', ?1)",
            [repair_json],
        )
        .unwrap();
    }
    let before = fs::read(fixture.path()).unwrap();
    let snapshot = fixture.open().unwrap();
    let tables = snapshot.album_and_repair_tables().unwrap();
    let mut albums = Vec::new();
    tables
        .visit_owned_albums(|row| {
            if row.rowid == -11 {
                assert_eq!(row.account_scope, "Acct");
                assert_eq!(row.source_key, "Raw Root");
                assert_eq!(row.directory_key, "Ordİnal");
                assert_eq!(row.album_id, album_id);
            }
            albums.push(row.rowid);
            Ok::<_, SnapshotError>(())
        })
        .unwrap();
    assert_eq!(albums, [-11, 1]);
    let mut repairs = Vec::new();
    tables
        .visit_timestamp_repairs(|row| {
            if row.rowid == -50 {
                assert_eq!(row.account_scope, "Acct");
                assert_eq!(row.source_key, "raw:Key");
                assert_eq!(row.relative_path_key, "Rel\\Name");
                assert_eq!(row.repair_json, repair_json);
            }
            repairs.push(row.rowid);
            Ok::<_, SnapshotError>(())
        })
        .unwrap();
    assert_eq!(repairs, [-50, 1]);
    drop(snapshot);
    assert_eq!(before, fs::read(fixture.path()).unwrap());
}

#[test]
fn historical_album_and_repair_tables_can_be_independently_absent_or_empty() {
    for has_albums in [false, true] {
        for has_repairs in [false, true] {
            let fixture = Fixture::new();
            fixture.sql(if has_albums {
                "DELETE FROM owned_albums"
            } else {
                "DROP TABLE owned_albums"
            });
            fixture.sql(if has_repairs {
                "DELETE FROM sync_timestamp_repairs"
            } else {
                "DROP TABLE sync_timestamp_repairs"
            });
            let before = fs::read(fixture.path()).unwrap();
            let snapshot = fixture.open().unwrap();
            let tables = snapshot.album_and_repair_tables().unwrap();
            assert_eq!(tables.has_owned_albums_table(), has_albums);
            assert_eq!(tables.has_timestamp_repairs_table(), has_repairs);
            tables
                .visit_owned_albums::<SnapshotError>(|_| panic!("unexpected album"))
                .unwrap();
            tables
                .visit_timestamp_repairs::<SnapshotError>(|_| panic!("unexpected repair"))
                .unwrap();
            drop(snapshot);
            assert_eq!(before, fs::read(fixture.path()).unwrap());
        }
    }
}

#[test]
fn malformed_additional_layouts_refuse_the_full_reader_but_leave_history_readable() {
    for change in [
        "ALTER TABLE owned_albums RENAME COLUMN directory_key TO directory;",
        "DROP TABLE sync_timestamp_repairs; CREATE VIEW sync_timestamp_repairs AS SELECT 1;",
    ] {
        let fixture = Fixture::new();
        fixture.sql(change);
        let snapshot = fixture.open().unwrap();
        let mut count = 0;
        snapshot
            .visit_entries(|_| {
                count += 1;
                Ok::<_, SnapshotError>(())
            })
            .unwrap();
        assert_eq!(count, 4);
        assert_eq!(
            snapshot.album_and_repair_tables().err(),
            Some(SnapshotError::UnsupportedSchema)
        );
    }
}

#[test]
fn opaque_repair_text_is_retained_and_nontext_refused() {
    let fixture = Fixture::new();
    fixture.sql("UPDATE sync_timestamp_repairs SET repair_json = 'unknown persisted format';");
    {
        let snapshot = fixture.open().unwrap();
        let tables = snapshot.album_and_repair_tables().unwrap();
        let mut raw = Vec::new();
        tables
            .visit_timestamp_repairs(|row| {
                raw.push(row.repair_json);
                Ok::<_, SnapshotError>(())
            })
            .unwrap();
        assert_eq!(raw, ["unknown persisted format"]);
    }
    fixture.sql("UPDATE sync_timestamp_repairs SET repair_json = x'ff';");
    let snapshot = fixture.open().unwrap();
    let tables = snapshot.album_and_repair_tables().unwrap();
    assert_eq!(
        tables.visit_timestamp_repairs::<SnapshotError>(|_| panic!("unexpected decoded repair")),
        Err(SnapshotError::Database)
    );
}

#[test]
fn refuses_unsupported_versions_and_substituted_table_layouts() {
    let fixture = Fixture::new();
    fixture.sql("PRAGMA user_version = 99;");
    assert_eq!(
        fixture.open().err(),
        Some(SnapshotError::UnsupportedVersion(99))
    );
    fixture.sql(
        "PRAGMA user_version = 1; DROP TABLE sync_account_status;
                 CREATE VIEW sync_account_status AS SELECT 1;",
    );
    assert_eq!(fixture.open().err(), Some(SnapshotError::UnsupportedSchema));
    fixture.sql(
        "DROP VIEW sync_account_status; ALTER TABLE sync_entries ADD COLUMN new_field INTEGER;",
    );
    assert_eq!(fixture.open().err(), Some(SnapshotError::UnsupportedSchema));
}

#[test]
fn refuses_malformed_stored_scalars_without_echoing_the_value() {
    for (assignment, expected) in [
        ("direction = -1", "direction"),
        ("status = 2", "status"),
        (
            "tombstone_expires_at_utc = last_write_time_utc",
            "tombstone_expires_at_utc",
        ),
        (
            "last_write_time_utc = 'sensitive-value'",
            "last_write_time_utc",
        ),
        ("file_size = -1", "file_size"),
    ] {
        let fixture = Fixture::new();
        fixture.sql(&format!(
            "PRAGMA ignore_check_constraints=ON;
            UPDATE sync_entries SET {assignment} WHERE rowid = 1;"
        ));
        let snapshot = fixture.open().unwrap();
        let result = snapshot.visit_entries(|_| Ok::<_, SnapshotError>(()));
        assert_eq!(result, Err(SnapshotError::InvalidValue(expected)));
    }
}

#[test]
fn refuses_sidecars_and_a_wal_header_even_without_sidecars() {
    let fixture = Fixture::new();
    for suffix in ["-wal", "-shm", "-journal"] {
        let sibling = fixture.0.join(format!("synth.db{suffix}"));
        fs::write(&sibling, b"retained").unwrap();
        assert_eq!(fixture.open().err(), Some(SnapshotError::NotStandalone));
        assert_eq!(fs::read(&sibling).unwrap(), b"retained");
        fs::remove_file(sibling).unwrap();
    }
    fixture.sql("PRAGMA journal_mode = WAL;");
    let before = fs::read(fixture.path()).unwrap();
    assert_eq!(&before[18..20], [2, 2]);
    assert_eq!(fs::read_dir(&fixture.0).unwrap().count(), 1);
    assert_eq!(fixture.open().err(), Some(SnapshotError::NotStandalone));
    assert_eq!(before, fs::read(fixture.path()).unwrap());
    assert_eq!(fs::read_dir(&fixture.0).unwrap().count(), 1);
}

#[cfg(unix)]
#[test]
fn refuses_a_symlink_to_the_main_file_and_dangling_sidecars() {
    let fixture = Fixture::new();
    let alias = fixture.0.join("alias.db");
    std::os::unix::fs::symlink(fixture.path(), &alias).unwrap();
    assert_eq!(
        Snapshot::open(&alias).err(),
        Some(SnapshotError::NotRegularFile)
    );
    std::os::unix::fs::symlink(fixture.0.join("missing"), fixture.0.join("synth.db-wal")).unwrap();
    assert_eq!(fixture.open().err(), Some(SnapshotError::NotStandalone));
}
