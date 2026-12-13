//! Exercise the real SQLite pager in a separate process. Keep a single parent
//! test here so that forking cannot briefly inherit other tests' profile locks.
#![cfg(target_os = "linux")]

use ifw_persistence::{
    SourceRebind, config_file::PrivateProfileWriter, pre_migration::create_fresh_database,
};
use rusqlite::{Connection, OpenFlags};
use std::{
    fs,
    os::unix::fs::DirBuilderExt,
    path::PathBuf,
    process::{Command, Stdio},
};

const CHILD: &str = "IFW_TEST_SOURCE_REBIND_CHILD";
const MAIN: &str = "sync-state.db";
const JOURNAL: &str = "sync-state.db-journal";
const OLD: &str = "/run/user/1000/doc/1234/photos";
const NEW: &str = "/test/photos";
const SCOPE: &str = "one";

struct Profile(PathBuf);

impl Drop for Profile {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

impl Profile {
    fn new() -> Self {
        let path =
            std::env::temp_dir().join(format!("ifw-interrupted-rebind-{}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&path).unwrap();
        let p = Self(path);
        create_fresh_database(&p.owner(), &p.0).unwrap();
        p.db()
            .execute(
                "INSERT INTO sync_entries VALUES
            ('one',?1,?1,'A.jpg','A.jpg','first','Album',12,?2,0,0,?2,NULL),
            ('one',?1,?1,'a.jpg','a.jpg','second','Album',3,?2,1,0,?2,NULL),
            ('two',?1,?1,'A.jpg','A.jpg','other','',1,?2,0,0,?2,NULL)",
                [OLD, "2025-01-21T11:14:32.1234567+00:00"],
            )
            .unwrap();
        p
    }

    fn db(&self) -> Connection {
        Connection::open_with_flags(
            self.0.join(MAIN),
            OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
        )
        .unwrap()
    }

    fn owner(&self) -> PrivateProfileWriter {
        PrivateProfileWriter::acquire(&self.0).unwrap()
    }

    fn plan(&self) -> SourceRebind {
        self.owner()
            .plan_source_rebind(SCOPE, OLD, NEW)
            .unwrap()
            .unwrap()
    }

    fn interrupt(&self, flush: bool) {
        let plan = self.plan();
        let mut child = Command::new(std::env::current_exe().unwrap())
            .args(["--exact", "exit_with_open_source_change", "--nocapture"])
            .env(CHILD, &self.0)
            .env("IFW_TEST_REBIND_FLUSH", if flush { "yes" } else { "no" })
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .spawn()
            .unwrap();
        serde_json::to_writer(child.stdin.take().unwrap(), &plan).unwrap();
        assert_eq!(child.wait().unwrap().code(), Some(42));
    }

    fn assert_refused(&self, plan: &SourceRebind) {
        let db = fs::read(self.0.join(MAIN)).unwrap();
        let journal = fs::read(self.0.join(JOURNAL)).unwrap();
        let writer = self.owner();
        assert!(writer.plan_source_rebind(SCOPE, OLD, NEW).is_err());
        assert!(writer.apply_source_rebind(SCOPE, OLD, NEW, plan).is_err());
        assert_eq!(fs::read(self.0.join(MAIN)).unwrap(), db);
        assert_eq!(fs::read(self.0.join(JOURNAL)).unwrap(), journal);
    }
}

#[test]
fn exit_with_open_source_change() {
    let Some(path) = std::env::var_os(CHILD) else {
        return;
    };
    // The parent exclusively owns this disposable profile and its cleanup.
    let p = std::mem::ManuallyDrop::new(Profile(PathBuf::from(path)));
    assert_eq!(p.0.parent().unwrap(), std::env::temp_dir());
    assert!(
        p.0.file_name()
            .unwrap()
            .as_encoded_bytes()
            .starts_with(b"ifw-interrupted-rebind-")
    );
    let plan: SourceRebind = serde_json::from_reader(std::io::stdin()).unwrap();
    let owner = p.owner();
    assert_eq!(
        owner.plan_source_rebind(SCOPE, OLD, NEW).unwrap().unwrap(),
        plan
    );
    let db = p.db();
    db.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL; BEGIN IMMEDIATE")
        .unwrap();
    assert_eq!(
        db.execute(
            "UPDATE sync_entries SET source_path=?3,source_key=?3
          WHERE account_scope=?1 AND source_path=?2 AND source_key=?2",
            [SCOPE, OLD, NEW]
        )
        .unwrap(),
        2
    );
    if std::env::var("IFW_TEST_REBIND_FLUSH").unwrap() == "yes" {
        db.cache_flush().unwrap();
    }
    // Exit without allowing SQLite to roll back the transaction on close.
    std::process::exit(42);
}

#[test]
fn authenticate_rebind_before_and_after_a_native_rollback_journal_spill() {
    for flushed in [false, true] {
        let p = Profile::new();
        let plan = p.plan();
        let original = fs::read(p.0.join(MAIN)).unwrap();
        p.interrupt(flushed);
        let dirty = fs::read(p.0.join(MAIN)).unwrap();
        let journal = fs::read(p.0.join(JOURNAL)).unwrap();
        assert_eq!(original != dirty, flushed);
        assert_eq!(journal[..8] != [0; 8], flushed);
        let mut wrong = plan.clone();
        wrong["rows"] = 99.into();
        p.assert_refused(&wrong);
        p.owner()
            .apply_source_rebind(SCOPE, OLD, NEW, &plan)
            .unwrap();
        assert!(!p.0.join(JOURNAL).exists());
        assert_ne!(fs::read(p.0.join(MAIN)).unwrap(), original);
        p.owner()
            .apply_source_rebind(SCOPE, OLD, NEW, &plan)
            .unwrap();
        assert_eq!(p.db().query_one("SELECT count(*) FROM sync_entries WHERE source_path=?1 AND source_key=?1 AND rowid IN (1,2)",[NEW],|r|r.get::<_,i64>(0)).unwrap(),2);
        assert!(!fs::read_dir(&p.0).unwrap().any(|e| {
            e.unwrap()
                .file_name()
                .as_encoded_bytes()
                .starts_with(b".ifw-rebind-")
        }));
    }

    for case in ["replaced", "unrelated", "checksum"] {
        let p = Profile::new();
        let plan = p.plan();
        let db = p.0.join(MAIN);
        let journal = p.0.join(JOURNAL);
        if case == "unrelated" {
            p.db()
                .execute_batch("UPDATE sync_entries SET file_size=888 WHERE account_scope='two'")
                .unwrap();
        }
        p.interrupt(true);
        if case == "replaced" {
            let other = p.0.join("other");
            fs::copy(&db, &other).unwrap();
            fs::rename(&other, &db).unwrap();
        }
        if case == "checksum" {
            let mut log = fs::read(&journal).unwrap();
            let sector = u32::from_be_bytes(log[20..24].try_into().unwrap()) as usize;
            let size = u32::from_be_bytes(log[24..28].try_into().unwrap()) as usize;
            log[sector + 4 + size] ^= 1;
            fs::write(&journal, &log).unwrap();
        }
        p.assert_refused(&plan);
    }
}
