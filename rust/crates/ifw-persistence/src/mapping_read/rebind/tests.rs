use super::*;
use crate::pre_migration::create_fresh_database;
use std::{
    fs,
    os::unix::fs::DirBuilderExt,
    path::PathBuf,
    sync::atomic::{AtomicU64, Ordering},
};

const SCOPE: &str = "one";
const OLD: &str = "/run/user/1000/doc/1234/photos";
const NEW: &str = "/test/Photos";
const TIME: &str = "2025-01-21T11:14:32.1234567+00:00";

struct Profile(PathBuf);

impl Profile {
    fn new() -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let path = std::env::temp_dir().join(format!(
            "ifw-rebind-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::DirBuilder::new().mode(0o700).create(&path).unwrap();
        Self(path)
    }

    fn owner(&self) -> PrivateProfileWriter {
        PrivateProfileWriter::acquire(&self.0).unwrap()
    }

    fn db(&self) -> Connection {
        Connection::open(self.0.join(MAIN)).unwrap()
    }

    fn seeded() -> Self {
        let p = Self::new();
        create_fresh_database(&p.owner(), &p.0).unwrap();
        let db = p.db();
        db.execute(
            "INSERT INTO sync_entries VALUES
            (?1,?2,?2,'A.jpg','A.jpg','photo','Album',12,?3,0,0,?3,NULL),
            (?1,?2,?2,'a.jpg','a.jpg',NULL,'',0,?3,1,1,?3,?3),
            ('two',?2,?2,'A.jpg','A.jpg','other','',1,?3,0,0,?3,NULL),
            (?1,'/test/photos','/test/photos','A.jpg','A.jpg','different','',7,?3,1,0,?3,NULL)",
            params![SCOPE, OLD, TIME],
        )
        .unwrap();
        db.execute(
            "INSERT INTO sync_account_status VALUES (?1,?2)",
            [SCOPE, TIME],
        )
        .unwrap();
        p
    }

    fn plan(&self) -> SourceRebind {
        self.owner()
            .plan_source_rebind(SCOPE, OLD, NEW)
            .unwrap()
            .unwrap()
    }

    fn apply(&self, plan: &SourceRebind) -> Result<()> {
        self.owner().apply_source_rebind(SCOPE, OLD, NEW, plan)
    }

    fn assert_unchanged(&self, plan: &SourceRebind) {
        let before = fs::read(self.0.join(MAIN)).unwrap();
        assert!(self.apply(plan).is_err());
        assert_eq!(fs::read(self.0.join(MAIN)).unwrap(), before);
    }
}

impl Drop for Profile {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn no_database_or_history_creates_nothing_and_orphan_journal_is_refused() {
    let p = Profile::new();
    let writer = p.owner();
    assert_eq!(writer.plan_source_rebind(SCOPE, OLD, NEW).unwrap(), None);
    assert!(
        writer
            .apply_source_rebind(SCOPE, OLD, NEW, &serde_json::Value::Null)
            .is_err()
    );
    assert!(!p.0.join(MAIN).exists());
    let journal = p.0.join("sync-state.db-journal");
    fs::write(&journal, b"old").unwrap();
    assert!(writer.plan_source_rebind(SCOPE, OLD, NEW).is_err());
    fs::remove_file(journal).unwrap();
    create_fresh_database(&writer, &p.0).unwrap();
    let bytes = fs::read(p.0.join(MAIN)).unwrap();
    assert_eq!(writer.plan_source_rebind(SCOPE, OLD, NEW).unwrap(), None);
    assert_eq!(fs::read(p.0.join(MAIN)).unwrap(), bytes);
}

#[test]
fn replay_after_commit_preserves_rowids_other_accounts_tombstone_and_clock() {
    for wal in [false, true] {
        let p = Profile::seeded();
        if wal {
            p.db().execute_batch("PRAGMA journal_mode=WAL").unwrap();
        }
        let bytes = fs::read(p.0.join(MAIN)).unwrap();
        let saved = serde_json::to_vec(&p.plan()).unwrap();
        assert_eq!(fs::read(p.0.join(MAIN)).unwrap(), bytes);
        assert!(!p.0.join("sync-state.db-wal").exists());
        let plan = serde_json::from_slice(&saved).unwrap();
        p.apply(&plan).unwrap();
        // Simulate process loss with the original settings receipt still present.
        p.apply(&plan).unwrap();
        let db = p.db();
        let mut stmt = db
            .prepare("SELECT rowid,* FROM sync_entries ORDER BY rowid")
            .unwrap();
        let mut rows = stmt.query([]).unwrap();
        for (i, (scope, source, file, asset, album, size, direction, status)) in [
            (SCOPE, NEW, "A.jpg", Some("photo"), "Album", 12, 0, 0),
            (SCOPE, NEW, "a.jpg", None, "", 0, 1, 1),
            ("two", OLD, "A.jpg", Some("other"), "", 1, 0, 0),
            (
                SCOPE,
                "/test/photos",
                "A.jpg",
                Some("different"),
                "",
                7,
                1,
                0,
            ),
        ]
        .into_iter()
        .enumerate()
        {
            let r = rows.next().unwrap().unwrap();
            assert_eq!(r.get::<_, i64>(0).unwrap(), i as i64 + 1);
            for (col, expected) in [
                (1, scope),
                (2, source),
                (3, source),
                (4, file),
                (5, file),
                (7, album),
                (9, TIME),
                (12, TIME),
            ] {
                assert_eq!(r.get::<_, String>(col).unwrap(), expected);
            }
            for (col, expected) in [(8, size), (10, direction), (11, status)] {
                assert_eq!(r.get::<_, i64>(col).unwrap(), expected);
            }
            assert_eq!(r.get::<_, Option<String>>(6).unwrap().as_deref(), asset);
            assert_eq!(
                r.get::<_, Option<String>>(13).unwrap().as_deref(),
                (status == 1).then_some(TIME)
            );
        }
        assert!(rows.next().unwrap().is_none());
        assert!(db.query_one("SELECT rowid=1 AND last_successful_sync_utc=?2 FROM sync_account_status WHERE account_scope=?1", [SCOPE,TIME], |r|r.get::<_,bool>(0)).unwrap());
    }
}

#[test]
fn conflicts_journals_and_divergent_display_or_physical_keys_prevent_the_change() {
    for sql in [
        "UPDATE sync_entries SET source_path=?1,source_key=?1 WHERE rowid=4",
        "UPDATE sync_entries SET source_path=?1 WHERE rowid=1",
        "UPDATE sync_entries SET source_key=?1 WHERE rowid=1",
        "UPDATE sync_entries SET relative_path_key=?1 WHERE rowid=1",
        "INSERT INTO owned_albums VALUES ('one',?1,'folder','id')",
        "INSERT INTO sync_timestamp_repairs VALUES ('one',?1,'a.jpg','{}')",
        "INSERT INTO owned_albums SELECT account_scope,source_key,?1,'id' FROM sync_entries WHERE rowid=1",
        "INSERT INTO sync_timestamp_repairs SELECT account_scope,source_key,?1,'{}' FROM sync_entries WHERE rowid=1",
    ] {
        let p = Profile::seeded();
        let plan = p.plan();
        p.db().execute(sql, [NEW]).unwrap();
        assert!(
            p.owner().plan_source_rebind(SCOPE, OLD, NEW).is_err(),
            "{sql}"
        );
        p.assert_unchanged(&plan);
    }
}

#[test]
fn replacement_database_or_changed_rows_are_refused_even_on_replay() {
    for applied in [false, true] {
        for sql in [
            "UPDATE sync_entries SET rowid=25 WHERE rowid=1",
            "UPDATE sync_entries SET asset_id='edit' WHERE rowid=1",
            "DELETE FROM sync_entries WHERE rowid=2",
        ] {
            let p = Profile::seeded();
            let plan = p.plan();
            if applied {
                p.apply(&plan).unwrap();
            }
            p.db().execute_batch(sql).unwrap();
            p.assert_unchanged(&plan);
        }
        let p = Profile::seeded();
        let plan = p.plan();
        if applied {
            p.apply(&plan).unwrap();
        }
        let db = p.0.join(MAIN);
        let other = p.0.join("copy");
        fs::copy(&db, &other).unwrap();
        fs::rename(&other, &db).unwrap();
        p.assert_unchanged(&plan);
    }
}

#[test]
fn wrong_receipt_paths_owner_or_unfinished_journal_fail_closed() {
    let p = Profile::seeded();
    let plan = p.plan();
    let writer = p.owner();
    assert!(writer.apply_source_rebind("two", OLD, NEW, &plan).is_err());
    assert!(
        writer
            .apply_source_rebind(SCOPE, OLD, "/different", &plan)
            .is_err()
    );
    assert!(writer.apply_source_rebind(SCOPE, NEW, OLD, &plan).is_err());
    for path in ["relative", "/./Photos", "/test/Photos/", OLD] {
        assert!(writer.plan_source_rebind(SCOPE, OLD, path).is_err());
    }
    let journal = p.0.join("sync-state.db-journal");
    fs::write(&journal, b"interrupted").unwrap();
    assert!(writer.plan_source_rebind(SCOPE, OLD, NEW).is_err());
    assert!(writer.apply_source_rebind(SCOPE, OLD, NEW, &plan).is_err());
    assert_eq!(fs::read(&journal).unwrap(), b"interrupted");
    fs::remove_file(journal).unwrap();
    assert_eq!(
        writer.plan_source_rebind(SCOPE, OLD, NEW).unwrap().unwrap(),
        plan
    );
    fs::rename(p.0.join("writer.lock"), p.0.join("previous.lock")).unwrap();
    assert!(writer.apply_source_rebind(SCOPE, OLD, NEW, &plan).is_err());
}

#[test]
fn post_write_check_rolls_back_a_partial_move_or_a_changed_payload() {
    for sql in [
        "UPDATE sync_entries SET source_path=?1,source_key=?1 WHERE rowid=1",
        "UPDATE sync_entries SET source_path=?1,source_key=?1,file_size=99 WHERE rowid IN (1,2)",
    ] {
        let p = Profile::seeded();
        let plan = p.plan();
        let writer = p.owner();
        let change = Change::open(&writer, SCOPE, OLD, NEW, None)
            .unwrap()
            .unwrap();
        let mut db = open_writer(&p.0.join(MAIN), change.journal).unwrap();
        let tx = begin_write(&mut db).unwrap();
        assert!(!change.verified_state(&tx, &plan).unwrap());
        tx.execute(sql, [NEW]).unwrap();
        assert!(change.commit_change(&writer, tx, &plan).is_err());
        assert!(db.is_autocommit());
        assert!(
            !change
                .verified_state(&db.transaction().unwrap(), &plan)
                .unwrap()
        );
        drop(db);
        writer.apply_source_rebind(SCOPE, OLD, NEW, &plan).unwrap();
    }
}

#[test]
fn refused_stopped_wal_does_not_create_journal_files() {
    let p = Profile::seeded();
    p.db().execute_batch("PRAGMA journal_mode=WAL").unwrap();
    let mut plan = p.plan();
    plan["rows"] = 1.into();
    p.assert_unchanged(&plan);
    assert!(!p.0.join("sync-state.db-wal").exists());
    assert!(!p.0.join("sync-state.db-shm").exists());
}
