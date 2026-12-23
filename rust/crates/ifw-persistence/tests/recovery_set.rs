#[path = "recovery_set/hot_journal.rs"]
mod hot_journal;

#[path = "recovery_set/unfinished_journal.rs"]
mod unfinished_journal;

#[path = "recovery_set/album_mapping.rs"]
mod album_mapping;

#[cfg(target_os = "linux")]
#[path = "recovery_set/settings_publish.rs"]
mod settings_publish;

#[cfg(windows)]
#[path = "recovery_set/settings_original_windows.rs"]
mod settings_original_windows;

#[cfg(windows)]
#[path = "recovery_set/settings_apply_windows.rs"]
mod settings_apply_windows;

#[path = "recovery_set/settings_discard.rs"]
mod settings_discard;

use ifw_persistence::{
    config_file::{ActiveConfigFile, ConfigDirectory, ConfigFileError, PrivateProfileWriter},
    config_yaml::{LegacyTextProfile, PreparedConfigSave},
    initialization::{
        Initialization, InitializationError, InitializationFailure, ProfileStorage, SourceJournal,
        SourceOutcome, initialize_existing, initialize_profile, initialize_profile_session,
        initialize_profile_writer,
    },
    pre_migration::ExistingLayout,
    recovery::{
        CheckpointError, RecoveryError, restore_profile_copy, verify_generation,
        verify_settings_stage,
    },
    worker::StorageShutdown,
};
use rusqlite::{Connection, OpenFlags, types::Value};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fs,
    io::{self, ErrorKind},
    path::{Path, PathBuf},
    sync::atomic::{AtomicUsize, Ordering},
};

#[cfg(unix)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
#[cfg(windows)]
const SQL: &str = include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql");
const ID: [u8; 32] = [0xa7; 32];
const OTHER_ID: [u8; 32] = [0xa8; 32];
const CONFIG: &[u8] =
    b"\xef\xbb\xbf# synthetic original\r\nunknown:\r\n  exact: '\xce\xa3'  # keep\r\npaths: []";
const FILES: [&str; 3] = ["config.yaml", "snapshot.db", "recovery.manifest"];
const TABLES: [&str; 4] = [
    "sync_account_status",
    "owned_albums",
    "sync_timestamp_repairs",
    "sync_entries",
];

fn private_directory(path: &Path) -> io::Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new().mode(0o700).create(path)
    }
    #[cfg(windows)]
    {
        fs::create_dir(path)
    }
}

struct Profile(PathBuf);
impl Profile {
    fn new() -> Self {
        Self::new_in(&std::env::temp_dir())
    }

    fn reserve(parent: &Path) -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        loop {
            let path = parent.join(format!(
                "ifw-recovery-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            match private_directory(&path) {
                Ok(()) => return Self(path),
                Err(error) if error.kind() == ErrorKind::AlreadyExists => continue,
                Err(error) => panic!("private recovery fixture: {error}"),
            }
        }
    }
    fn new_in(parent: &Path) -> Self {
        let p = Self::reserve(parent);
        private_directory(&p.profile()).unwrap();
        private_directory(&p.backups()).unwrap();
        fs::write(p.config(), CONFIG).unwrap();
        Connection::open(p.database())
            .unwrap()
            .execute_batch(SQL)
            .unwrap();
        p
    }
    fn profile(&self) -> PathBuf {
        self.0.join("profile")
    }
    fn backups(&self) -> PathBuf {
        self.0.join("backups")
    }
    fn config(&self) -> PathBuf {
        self.profile().join("config.yaml")
    }
    fn database(&self) -> PathBuf {
        self.profile().join("sync-state.db")
    }
    fn generation(&self, sequence: u64) -> PathBuf {
        self.backups().join(format!("ifw-backup-{sequence:016x}"))
    }
    fn initialize(
        &self,
        journal: SourceJournal,
        seq: u64,
        id: [u8; 32],
    ) -> Result<Initialization, InitializationError> {
        self.initialize_for_digest(journal, seq, id, Sha256::digest(CONFIG).into())
    }
    fn initialize_for_digest(
        &self,
        journal: SourceJournal,
        seq: u64,
        id: [u8; 32],
        expected_config_sha256: [u8; 32],
    ) -> Result<Initialization, InitializationError> {
        initialize_profile(
            &self.profile(),
            journal,
            &self.backups(),
            seq,
            id,
            expected_config_sha256,
        )
    }
}

impl Drop for Profile {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[cfg(windows)]
#[test]
fn an_unflushable_ntfs_backup_directory_does_not_consume_the_sequence() {
    use std::os::windows::fs::OpenOptionsExt;

    let fixture = Profile::new();
    let original = fs::read(fixture.database()).unwrap();
    let blocker = fs::File::options()
        .read(true)
        .share_mode(5) // FILE_SHARE_READ | FILE_SHARE_DELETE
        .custom_flags(0x02000000) // FILE_FLAG_BACKUP_SEMANTICS opens the directory itself.
        .open(fixture.backups())
        .unwrap();
    let refused = fixture
        .initialize(SourceJournal::Rollback, 1, ID)
        .unwrap_err();
    assert_eq!(refused.outcome, SourceOutcome::Unchanged);
    assert_eq!(fs::read(fixture.database()).unwrap(), original);
    assert_eq!(fs::read_dir(fixture.backups()).unwrap().count(), 0);
    drop(blocker);
    fixture.initialize(SourceJournal::Rollback, 1, ID).unwrap();
    verify_generation(&fixture.backups(), 1, ID).unwrap();
}

fn settings_worker(
    p: &Profile,
    backups: &Path,
) -> (ProfileStorage<StorageShutdown>, PreparedConfigSave) {
    let lease = PrivateProfileWriter::acquire(&p.profile()).unwrap();
    let (original, decoded) =
        ActiveConfigFile::open(lease.directory(), LegacyTextProfile::IcuUnicode15_1).unwrap();
    let mut edit = decoded.into_editable().unwrap();
    edit.set_retry_max_attempts(12);
    let (_, worker) = lease
        .initialize_storage(&original, SourceJournal::Rollback, backups, 1, ID)
        .unwrap();
    (
        worker.start().unwrap().quiesce().unwrap(),
        edit.prepare_save().unwrap(),
    )
}

#[test]
fn terminal_checkpoint_preserves_rollback_mode_and_checks_ownership() {
    let p = Profile::new();
    let (drained, _) = settings_worker(&p, &p.backups());
    let sealed = drained.final_checkpoint(2).unwrap();
    assert_eq!(verify_generation(&p.backups(), 2, ID).unwrap(), sealed);
    assert_eq!(
        SourceJournal::detect(&p.database()).unwrap(),
        SourceJournal::Rollback
    );

    let (_, storage) = initialize_profile_session(
        &p.profile(),
        SourceJournal::Rollback,
        &p.backups(),
        3,
        ID,
        Sha256::digest(CONFIG).into(),
    )
    .unwrap();
    let external = storage.start().unwrap().quiesce().unwrap();
    assert_eq!(
        external.final_checkpoint(4),
        Err(CheckpointError::WriterLeaseRequired)
    );
    assert!(!p.generation(4).exists());
}

#[test]
fn settings_stage_requires_the_current_drained_checkpoint_lease_and_separate_backup_root() {
    let p = Profile::new();
    let backups = p.backups();
    let (mut worker, save) = settings_worker(&p, &backups);
    let startup = verify_generation(&backups, 1, ID).unwrap();
    let first = worker.backup(2).unwrap();
    let last = worker.backup(3).unwrap();
    for previous in [&startup, &first] {
        assert_eq!(
            worker.stage_settings(previous, &save),
            Err(CheckpointError::Recovery(RecoveryError::WrongGeneration))
        );
    }
    let verified = worker.stage_settings(&last, &save).unwrap();
    assert_eq!(verified.generation, last);
    assert_eq!(verified.proposed.bytes, save.yaml().len() as u64);
    assert_eq!(
        verified.proposed.sha256[..],
        Sha256::digest(save.yaml())[..]
    );
    assert_eq!(
        worker.stage_settings(&last, &save),
        Err(CheckpointError::Recovery(RecoveryError::Collision))
    );
    drop(worker);
    assert_eq!(verify_settings_stage(&backups, 3, ID), Ok(verified));
    assert_eq!(
        verify_settings_stage(&backups, 3, OTHER_ID),
        Err(RecoveryError::WrongGeneration)
    );
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    assert!(!p.profile().join("settings-transactions").exists());

    let (_, external) = initialize_profile_session(
        &p.profile(),
        SourceJournal::Rollback,
        &backups,
        4,
        ID,
        Sha256::digest(CONFIG).into(),
    )
    .unwrap();
    let mut drained = external.start().unwrap().quiesce().unwrap();
    let generation = drained.backup(5).unwrap();
    assert_eq!(
        drained.stage_settings(&generation, &save),
        Err(CheckpointError::WriterLeaseRequired)
    );
    assert!(!backups.join("ifw-settings-0000000000000005").exists());

    let nested = Profile::new();
    let inside = nested.profile().join("nested-backups");
    private_directory(&inside).unwrap();
    let (mut worker, save) = settings_worker(&nested, &inside);
    let generation = worker.backup(2).unwrap();
    assert_eq!(
        worker.stage_settings(&generation, &save),
        Err(CheckpointError::Recovery(RecoveryError::InvalidDirectory))
    );
    assert!(!inside.join("ifw-settings-0000000000000002").exists());
}

#[test]
fn settings_stage_checks_both_witnessed_names_and_the_private_receipt_without_repairing_them() {
    let p = Profile::new();
    let backups = p.backups();
    let (mut worker, save) = settings_worker(&p, &backups);
    let generation = worker.backup(2).unwrap();
    worker.stage_settings(&generation, &save).unwrap();
    drop(worker);
    let stage = backups.join("ifw-settings-0000000000000002");
    let proposed = stage.join("proposed.yaml");
    let witness = stage.join("proposed.witness");
    let receipt = stage.join("settings.manifest");
    let verify = || verify_settings_stage(&backups, 2, ID);
    let record = fs::read(&receipt).unwrap();
    assert_eq!(record.len(), 204);
    assert_eq!(&record[..8], b"IFWSTG01");
    assert_eq!(
        record[8..140],
        fs::read(p.generation(2).join("recovery.manifest")).unwrap()
    );
    fs::write(&receipt, &record[..203]).unwrap();
    assert_eq!(verify(), Err(RecoveryError::InvalidManifest));
    assert_eq!(fs::read(&receipt).unwrap(), &record[..203]);
    fs::write(&receipt, &record).unwrap();
    // A good, complete stage at the far end of a link still has the wrong directory.
    let moved = backups.join("original-stage");
    fs::rename(&stage, &moved).unwrap();
    #[cfg(unix)]
    std::os::unix::fs::symlink("original-stage", &stage).unwrap();
    #[cfg(windows)]
    {
        assert!(
            std::process::Command::new("cmd.exe")
                .args([
                    "/d",
                    "/c",
                    "mklink",
                    "/j",
                    "ifw-settings-0000000000000002",
                    "original-stage"
                ])
                .current_dir(&backups)
                .output()
                .unwrap()
                .status
                .success()
        );
    }
    assert!(verify().is_err());
    assert_eq!(fs::read(moved.join("settings.manifest")).unwrap(), record);
    #[cfg(unix)]
    fs::remove_file(&stage).unwrap();
    #[cfg(windows)]
    fs::remove_dir(&stage).unwrap();
    fs::rename(moved, &stage).unwrap();
    let mut changed = save.yaml().to_vec();
    changed[0] ^= 1;
    fs::write(&proposed, &changed).unwrap();
    assert_eq!(verify(), Err(RecoveryError::ContentMismatch));
    assert_eq!(fs::read(&witness).unwrap(), changed);
    fs::write(&proposed, save.yaml()).unwrap();
    let extra = stage.join("unrecognized");
    fs::write(&extra, b"preserve").unwrap();
    assert_eq!(verify(), Err(RecoveryError::IncompleteSet));
    assert_eq!(fs::read(&extra).unwrap(), b"preserve");
    fs::remove_file(&extra).unwrap();
    fs::hard_link(&proposed, &extra).unwrap();
    fs::rename(&extra, p.0.join("additional-link")).unwrap();
    assert_eq!(verify(), Err(RecoveryError::InvalidFile));
    fs::remove_file(p.0.join("additional-link")).unwrap();
    fs::rename(&proposed, p.0.join("old-proposed")).unwrap();
    assert_eq!(verify(), Err(RecoveryError::IncompleteSet));
    fs::copy(&witness, &proposed).unwrap();
    assert_eq!(verify(), Err(RecoveryError::InvalidFile));
    fs::rename(&witness, p.0.join("old-witness")).unwrap();
    fs::hard_link(&proposed, &witness).unwrap();
    assert_eq!(verify(), Err(RecoveryError::InvalidFile));
    for name in [&proposed, &witness] {
        assert_eq!(fs::read(name).unwrap(), save.yaml());
    }
    assert_eq!(fs::read(receipt).unwrap(), record);
    assert_eq!(verify_generation(&backups, 2, ID), Ok(generation));
}

type Rows = Vec<Vec<Value>>;

fn query(db: &Connection, sql: &str) -> Rows {
    let mut st = db.prepare(sql).unwrap();
    let n = st.column_count();
    st.query_map([], |r| (0..n).map(|i| r.get(i)).collect())
        .unwrap()
        .collect::<rusqlite::Result<_>>()
        .unwrap()
}

#[derive(Debug, PartialEq)]
struct State {
    version: i64,
    catalog: Rows,
    tables: BTreeMap<String, Rows>,
}

impl State {
    fn read(db: &Connection) -> Self {
        let catalog = query(
            db,
            "SELECT type,name,tbl_name,sql FROM main.sqlite_schema ORDER BY name",
        );
        let mut tables = BTreeMap::new();
        for name in TABLES {
            if catalog
                .iter()
                .any(|r| r[0] == Value::Text("table".into()) && r[1] == Value::Text(name.into()))
            {
                tables.insert(
                    name.into(),
                    query(
                        db,
                        &format!("SELECT rowid,* FROM main.{name} ORDER BY rowid"),
                    ),
                );
            }
        }
        Self {
            version: db
                .query_one("PRAGMA main.user_version", [], |r| r.get(0))
                .unwrap(),
            catalog,
            tables,
        }
    }
    fn standalone(path: &Path) -> Self {
        let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        assert_eq!(
            query(&db, "PRAGMA integrity_check"),
            [vec![Value::Text("ok".into())]]
        );
        Self::read(&db)
    }
    fn layout(&self) -> ExistingLayout {
        ExistingLayout {
            user_version: self.version,
            has_account_status: self.tables.contains_key("sync_account_status"),
            has_owned_albums: self.tables.contains_key("owned_albums"),
            has_timestamp_repairs: self.tables.contains_key("sync_timestamp_repairs"),
        }
    }
}

fn manifest(
    layout: ExistingLayout,
    seq: u64,
    id: [u8; 32],
    config: &[u8],
    snapshot: &[u8],
) -> Vec<u8> {
    let mut bytes = b"IFWREC01".to_vec();
    bytes.extend(seq.to_be_bytes());
    bytes.extend(id);
    let mask = u8::from(layout.has_account_status)
        | (u8::from(layout.has_owned_albums) << 1)
        | (u8::from(layout.has_timestamp_repairs) << 2);
    bytes.extend([u8::try_from(layout.user_version).unwrap(), mask, 0, 0]);
    for input in [config, snapshot] {
        bytes.extend((input.len() as u64).to_be_bytes());
        bytes.extend(Sha256::digest(input));
    }
    assert_eq!(bytes.len(), 132);
    bytes
}

fn check_generation(p: &Profile, seq: u64, id: [u8; 32], expected: &State, config: &[u8]) {
    let dir = p.generation(seq);
    assert_eq!(fs::read_dir(&dir).unwrap().count(), FILES.len());
    let snapshot = fs::read(dir.join("snapshot.db")).unwrap();
    assert_eq!(&snapshot[18..20], &[1, 1]);
    assert_eq!(&State::standalone(&dir.join("snapshot.db")), expected);
    assert_eq!(fs::read(dir.join("config.yaml")).unwrap(), config);
    assert_eq!(
        fs::read(dir.join("recovery.manifest")).unwrap(),
        manifest(expected.layout(), seq, id, config, &snapshot)
    );
    let verified = verify_generation(&p.backups(), seq, id).unwrap();
    assert_eq!(verified.layout, expected.layout());
    assert_eq!((verified.sequence, verified.profile_id), (seq, id));
    for (actual, content) in [(&verified.config, config), (&verified.snapshot, &snapshot)] {
        let digest: [u8; 32] = Sha256::digest(content).into();
        assert_eq!(actual.bytes, content.len() as u64);
        assert_eq!(actual.sha256, digest);
    }
}

#[test]
fn a_settings_transaction_blocks_both_initializers_before_the_journal_or_backup() {
    let p = Profile::new();
    let reservation = p.profile().join("settings-transactions");
    let journal = p.profile().join("sync-state.db-journal");
    let database = fs::read(p.database()).unwrap();
    fs::write(&reservation, b"pending").unwrap();
    fs::write(&journal, b"unadmitted journal").unwrap();
    for result in [
        p.initialize(SourceJournal::Rollback, 19, ID),
        initialize_existing(&p.database(), SourceJournal::Rollback, &p.backups(), 19),
    ] {
        let error = result.unwrap_err();
        assert_eq!(
            error.cause,
            InitializationFailure::Profile(ConfigFileError::SettingsTransactionReservationPresent)
        );
        assert_eq!(error.outcome, SourceOutcome::Unchanged);
        assert!(error.backup_path.is_none());
    }
    assert_eq!(fs::read(&journal).unwrap(), b"unadmitted journal");
    assert_eq!(fs::read(&reservation).unwrap(), b"pending");
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
    assert_eq!(fs::read(p.database()).unwrap(), database);
    assert_eq!(fs::read_dir(p.profile()).unwrap().count(), 4);
    assert_eq!(fs::read_dir(p.backups()).unwrap().count(), 0);
}

// Last-close observations need a process without concurrent forks from the
// wider SQLite suite, which could retain a writer descriptor until exec.
fn run_in_own_process(name: &str) -> bool {
    const CHILD: &str = "IFW_RECOVERY_CASE";
    if std::env::var(CHILD).as_deref() == Ok(name) {
        return false;
    }
    let result = std::process::Command::new(std::env::current_exe().unwrap())
        .args(["--exact", name])
        .env(CHILD, name)
        .output()
        .unwrap();
    assert!(
        result.status.success() && String::from_utf8_lossy(&result.stdout).contains("1 passed;"),
        "isolated writer trial failed: {}{}",
        String::from_utf8_lossy(&result.stdout),
        String::from_utf8_lossy(&result.stderr),
    );
    true
}

#[test]
fn leased_startup_refuses_identical_bytes_from_a_different_file() {
    if run_in_own_process(stringify!(
        leased_startup_refuses_identical_bytes_from_a_different_file
    )) {
        return;
    }
    let selected = Profile::new();
    let foreign = Profile::new();
    let lease = PrivateProfileWriter::acquire(&selected.profile()).unwrap();
    let foreign_directory = ConfigDirectory::open(&foreign.profile()).unwrap();
    let text = LegacyTextProfile::IcuUnicode15_1;
    let (other_file, _) = ActiveConfigFile::open(foreign_directory.directory(), text).unwrap();
    let error = lease
        .initialize_storage(
            &other_file,
            SourceJournal::Rollback,
            &selected.backups(),
            23,
            ID,
        )
        .err()
        .expect("the lease must identify the original account configuration");
    assert_eq!(
        error.cause,
        InitializationFailure::Profile(ConfigFileError::EntryChanged)
    );
    assert_eq!(error.outcome, SourceOutcome::Unchanged);
    assert!(error.backup_path.is_none());
    assert!(!selected.generation(23).exists());
    let lease = PrivateProfileWriter::acquire(&selected.profile()).unwrap();
    let (original, _) = ActiveConfigFile::open(lease.directory(), text).unwrap();
    let (_receipt, storage) = lease
        .initialize_storage(
            &original,
            SourceJournal::Rollback,
            &selected.backups(),
            23,
            ID,
        )
        .unwrap();
    let assert_locked = || {
        assert!(matches!(
            PrivateProfileWriter::acquire(&selected.profile()),
            Err(ConfigFileError::Io(ErrorKind::WouldBlock))
        ))
    };
    assert_locked();
    let running = storage.start().unwrap();
    assert_locked();
    let drained = running.quiesce().unwrap();
    assert_locked();
    assert!(drained.matches_editor(&original));
    drop(drained);
    drop(PrivateProfileWriter::acquire(&selected.profile()).unwrap());
}

#[test]
fn the_drained_connection_checks_the_original_profile_before_reserving_a_sequence() {
    let p = Profile::new();
    let unrelated = p.backups().join("settings-transactions");
    fs::write(&unrelated, b"backup root").unwrap();
    let (_, storage) = initialize_profile_session(
        &p.profile(),
        SourceJournal::Rollback,
        &p.backups(),
        1,
        ID,
        Sha256::digest(CONFIG).into(),
    )
    .unwrap();
    let mut drained = storage.start().unwrap().quiesce().unwrap();
    let reservation = p.profile().join("settings-transactions");
    fs::create_dir(&reservation).unwrap();
    assert_eq!(
        drained.backup(2),
        Err(CheckpointError::Profile(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    );
    assert!(!p.generation(2).exists());
    assert_eq!(fs::read_dir(&reservation).unwrap().count(), 0);
    fs::remove_dir(reservation).unwrap();
    #[cfg(target_os = "linux")]
    {
        let moved = p.0.join("moved");
        fs::rename(p.profile(), &moved).unwrap();
        private_directory(&p.profile()).unwrap();
        assert_eq!(
            drained.backup(2),
            Err(CheckpointError::Profile(ConfigFileError::DirectoryChanged))
        );
        fs::write(moved.join("settings-transactions"), b"pending").unwrap();
        assert_eq!(
            drained.backup(2),
            Err(CheckpointError::Profile(
                ConfigFileError::SettingsTransactionReservationPresent
            ))
        );
        assert!(!p.generation(2).exists());
        assert_eq!(fs::read_dir(p.profile()).unwrap().count(), 0);
        fs::remove_file(moved.join("settings-transactions")).unwrap();
        fs::remove_dir(p.profile()).unwrap();
        fs::rename(moved, p.profile()).unwrap();
    }
    let generation = drained.backup(2).unwrap();
    assert_eq!(verify_generation(&p.backups(), 2, ID).unwrap(), generation);
    assert_eq!(fs::read(&unrelated).unwrap(), b"backup root");
}

#[test]
fn startup_uses_the_connection_that_committed_the_backfill_and_retains_the_paired_backup() {
    use ifw_persistence::worker::UtcTicks;
    const SCOPE: &str = "29975cc6cf48f8943e4321a7c8cf9e3db160d3f68c7331bda0c2b3650c9beb13";
    for journal in [SourceJournal::Wal, SourceJournal::Rollback] {
        let p = Profile::new();
        let observer = Connection::open(p.database()).unwrap();
        if journal == SourceJournal::Wal {
            observer.pragma_update(None, "journal_mode", "WAL").unwrap();
        }
        observer
            .execute_batch("DROP TABLE sync_account_status; PRAGMA user_version=0")
            .unwrap();
        let before = State::read(&observer);
        let (recovery, writer) = initialize_profile_writer(
            &p.profile(),
            journal,
            &p.backups(),
            17,
            ID,
            Sha256::digest(CONFIG).into(),
        )
        .unwrap();
        assert_eq!(recovery.previous, before.layout());
        assert_eq!(recovery.backup_path, p.generation(17).join("snapshot.db"));
        let worker = writer.start().unwrap();
        let client = worker.handle();
        assert_eq!(
            client
                .try_revoke_album_ownership(SCOPE.into())
                .unwrap()
                .wait(),
            Ok(1)
        );
        let read = client
            .try_get_last_successful_sync(SCOPE.into())
            .unwrap()
            .wait()
            .unwrap();
        assert_eq!(
            read,
            Some(UtcTicks::parse_sql("2024-02-29T05:04:05.1234567+00:00").unwrap())
        );
        let expiry = UtcTicks::parse_sql("2024-02-29T03:06:05.1234567+00:00").unwrap();
        assert_eq!(
            client.try_delete_expired_tombstones(expiry).unwrap().wait(),
            Ok(1)
        );
        let shutdown = worker.shutdown().unwrap();
        // Two backfilled accounts, one revoked album, one expired row. A reopened
        // connection would have counted only the last two changes.
        assert_eq!(shutdown.connection.total_changes(), 4);
        assert_eq!(shutdown.failed_writes, 0);
        assert!(shutdown.connection.is_autocommit());
        let after = State::read(&observer);
        assert_eq!(after.version, 1);
        assert_eq!(after.tables["sync_account_status"].len(), 2);
        assert_eq!(after.tables["owned_albums"].len(), 1);
        assert_eq!(
            after.tables["owned_albums"][0],
            before.tables["owned_albums"][0]
        );
        assert_eq!(
            after.tables["sync_timestamp_repairs"],
            before.tables["sync_timestamp_repairs"]
        );
        check_generation(&p, 17, ID, &before, CONFIG);
    }
}

#[test]
fn preserves_original_config_bytes_and_reserved_sqlite_rows_for_v0_and_v1_in_wal_and_rollback() {
    for version in [0, 1] {
        for mode in [SourceJournal::Rollback, SourceJournal::Wal] {
            let p = Profile::new();
            let mut config = CONFIG.to_vec();
            if version == 1 && mode == SourceJournal::Wal {
                config.extend_from_slice(b"\r\n# ");
                config.extend(std::iter::repeat_n(b'k', 131_073));
                fs::write(p.config(), &config).unwrap();
            }
            let db = Connection::open(p.database()).unwrap();
            if mode == SourceJournal::Wal {
                let selected: String = db
                    .pragma_update_and_check(None, "journal_mode", "wal", |r| r.get(0))
                    .unwrap();
                assert_eq!(selected, "wal");
                db.execute_batch("PRAGMA wal_autocheckpoint=0; PRAGMA wal_checkpoint(TRUNCATE)")
                    .unwrap();
            }
            db.execute_batch(
                "UPDATE sync_entries SET rowid=-91 WHERE status=1;
                              UPDATE sync_timestamp_repairs SET rowid=-29;
                              DROP TABLE sync_account_status; DROP TABLE owned_albums",
            )
            .unwrap();
            db.pragma_update(None, "user_version", version).unwrap();
            if mode == SourceJournal::Wal {
                assert!(
                    fs::metadata(p.profile().join("sync-state.db-wal"))
                        .unwrap()
                        .len()
                        > 32
                );
            }
            let original = State::read(&db);
            let result = p
                .initialize_for_digest(mode, 0x107, ID, Sha256::digest(&config).into())
                .unwrap();
            assert_eq!(result.previous, original.layout());
            assert_eq!(result.backup_path, p.generation(0x107).join("snapshot.db"));
            check_generation(&p, 0x107, ID, &original, &config);
            let restore_root = p.0.join("restored-profiles");
            private_directory(&restore_root).unwrap();
            let copy = restore_profile_copy(&p.backups(), 0x107, ID, &restore_root).unwrap();
            assert_eq!(copy, restore_root.join("ifw-restored-0000000000000107"));
            assert_eq!(fs::read_dir(&copy).unwrap().count(), 2);
            let restored_db = copy.join("sync-state.db");
            assert_eq!(fs::read(copy.join("config.yaml")).unwrap(), config);
            assert_eq!(
                fs::read(&restored_db).unwrap(),
                fs::read(&result.backup_path).unwrap()
            );
            assert_eq!(State::standalone(&restored_db), original);
            // The restored store can change without touching either its donor or the live profile.
            fs::write(copy.join("config.yaml"), b"restore-only: true").unwrap();
            let changed = Connection::open(&restored_db)
                .unwrap()
                .execute(
                    "UPDATE sync_entries SET album_name='restored copy' WHERE rowid=-91",
                    [],
                )
                .unwrap();
            assert_eq!(changed, 1);
            check_generation(&p, 0x107, ID, &original, &config);
            let after = State::read(&db);
            assert_eq!(after.version, 1);
            assert_eq!(after.tables.len(), 4);
            assert_eq!(
                after.tables["sync_entries"],
                original.tables["sync_entries"]
            );
            assert_eq!(
                after.tables["sync_timestamp_repairs"],
                original.tables["sync_timestamp_repairs"]
            );
            assert!(after.tables["owned_albums"].is_empty());
            assert_eq!(
                query(
                    &db,
                    "SELECT rowid,asset_id FROM sync_entries WHERE status=1"
                ),
                [vec![Value::Integer(-91), Value::Null]]
            );
            assert_eq!(
                query(&db, "SELECT rowid FROM sync_timestamp_repairs"),
                [vec![Value::Integer(-29)]]
            );
            assert_eq!(
                query(
                    &db,
                    "SELECT rowid,last_successful_sync_utc FROM sync_account_status ORDER BY rowid"
                ),
                [
                    vec![
                        Value::Integer(1),
                        Value::Text("2024-02-29T05:04:05.1234567+00:00".into())
                    ],
                    vec![
                        Value::Integer(2),
                        Value::Text("2024-02-29T05:04:05.1234567+00:00".into())
                    ]
                ]
            );
            assert_eq!(fs::read(p.config()).unwrap(), config);
        }
    }
}

#[test]
fn rejects_plausible_members_of_another_valid_generation_and_checks_external_identity() {
    let p = Profile::new();
    let db = Connection::open(p.database()).unwrap();
    let original = State::read(&db);
    p.initialize(SourceJournal::Rollback, 1, ID).unwrap();
    let mut changed = CONFIG.to_vec();
    *changed.last_mut().unwrap() = b' ';
    // Distinct, equally long valid YAML documents.
    changed[CONFIG.len() - 2] = b'~';
    fs::write(p.config(), &changed).unwrap();
    db.execute(
        "UPDATE sync_entries SET album_name='next' WHERE album_name='null'",
        [],
    )
    .unwrap();
    let next = State::read(&db);
    assert_ne!(original, next);
    p.initialize_for_digest(
        SourceJournal::Rollback,
        2,
        OTHER_ID,
        Sha256::digest(&changed).into(),
    )
    .unwrap();
    check_generation(&p, 1, ID, &original, CONFIG);
    check_generation(&p, 2, OTHER_ID, &next, &changed);
    assert_eq!(
        verify_generation(&p.backups(), 1, OTHER_ID),
        Err(RecoveryError::WrongGeneration)
    );

    let a = p.generation(1);
    let b = p.generation(2);
    for member in FILES {
        let before = fs::read(a.join(member)).unwrap();
        let other = fs::read(b.join(member)).unwrap();
        assert_ne!(before, other);
        assert_eq!(before.len(), other.len());
        fs::write(a.join(member), other).unwrap();
        let expected = if member == "recovery.manifest" {
            RecoveryError::WrongGeneration
        } else {
            RecoveryError::ContentMismatch
        };
        assert_eq!(
            verify_generation(&p.backups(), 1, ID),
            Err(expected),
            "swapped {member}"
        );
        fs::write(a.join(member), before).unwrap();
    }
    let misplaced = p.generation(3);
    private_directory(&misplaced).unwrap();
    for file in FILES {
        fs::copy(a.join(file), misplaced.join(file)).unwrap();
    }
    assert_eq!(
        verify_generation(&p.backups(), 3, ID),
        Err(RecoveryError::WrongGeneration)
    );
    check_generation(&p, 1, ID, &original, CONFIG);
    check_generation(&p, 2, OTHER_ID, &next, &changed);
}

#[test]
fn rejects_missing_linked_non_regular_and_partial_members_without_consuming_them() {
    let p = Profile::new();
    p.initialize(SourceJournal::Rollback, 1, ID).unwrap();
    let dir = p.generation(1);
    for member in FILES {
        let name = dir.join(member);
        let original = fs::read(&name).unwrap();
        let alias = p.0.join("other-link");
        fs::hard_link(&name, &alias).unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted hard-linked {member}"
        );
        assert_eq!(fs::read(&alias).unwrap(), original);
        fs::remove_file(&alias).unwrap();
        fs::rename(&name, &alias).unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted missing {member}"
        );
        fs::create_dir(&name).unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted directory {member}"
        );
        fs::remove_dir(&name).unwrap();
        #[cfg(unix)]
        {
            std::os::unix::fs::symlink(&alias, &name).unwrap();
            assert!(
                verify_generation(&p.backups(), 1, ID).is_err(),
                "accepted linked {member}"
            );
            fs::remove_file(&name).unwrap();
        }
        fs::rename(&alias, &name).unwrap();
    }
    for extra in [
        "snapshot.db-journal",
        "snapshot.db-wal",
        "snapshot.db-shm",
        "snapshot.partial",
        "config.partial",
        "recovery.partial",
        "unrelated",
    ] {
        let file = dir.join(extra);
        fs::write(&file, b"unexpected original").unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted extra {extra}"
        );
        assert_eq!(fs::read(&file).unwrap(), b"unexpected original");
        fs::remove_file(file).unwrap();
    }
    verify_generation(&p.backups(), 1, ID).unwrap();
}

#[test]
fn rejects_damaged_or_truncated_manifest_config_and_snapshot() {
    let p = Profile::new();
    p.initialize(SourceJournal::Rollback, 1, ID).unwrap();
    let dir = p.generation(1);
    for name in FILES {
        let path = dir.join(name);
        let original = fs::read(&path).unwrap();
        let mut damaged = original.clone();
        let tail = damaged.len() - 1;
        damaged[tail] ^= 1;
        fs::write(&path, &damaged).unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted damaged {name}"
        );
        fs::write(&path, &original[..tail]).unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted short {name}"
        );
        let mut extended = original.clone();
        extended.push(0);
        fs::write(&path, extended).unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted overlong {name}"
        );
        fs::write(&path, original).unwrap();
    }
    let marker = dir.join("recovery.manifest");
    let original = fs::read(&marker).unwrap();
    for (offset, bit) in [
        (0, 1),
        (48, 1),
        (49, 1),
        (49, 0x80),
        (51, 1),
        (59, 1),
        (99, 1),
    ] {
        let mut bad = original.clone();
        bad[offset] ^= bit;
        fs::write(&marker, bad).unwrap();
        assert!(
            verify_generation(&p.backups(), 1, ID).is_err(),
            "accepted modified manifest byte {offset}"
        );
    }
    fs::write(marker, original).unwrap();
    verify_generation(&p.backups(), 1, ID).unwrap();
}

#[test]
fn rejects_stale_raw_config_approval_before_backup_and_allows_retry_with_new_approval() {
    let approved = concat!(
        "\u{feff}immich:\r\n  serverApiUrl: 'https://immich.example.invalid/api'\r\n",
        "  apiKey: 'SYNTHETIC-TEST'\r\nwatch:\r\n  sources:\r\n    - path: '.'\r\n",
        "retry:\r\n  maxAttempts: 3\r\nfutureProperty: one\r\n# note A\r\n"
    );
    for (from, to) in [
        ("maxAttempts: 3", "maxAttempts: 4"),
        ("futureProperty: one", "futureProperty: two"),
        ("# note A", "# note B"),
    ] {
        let p = Profile::new();
        Connection::open(p.database())
            .unwrap()
            .execute_batch("DROP TABLE sync_account_status; PRAGMA user_version=0")
            .unwrap();
        let original = State::standalone(&p.database());
        let original_bytes = fs::read(p.database()).unwrap();
        assert_eq!(original.version, 0);
        assert!(!original.layout().has_account_status);

        fs::write(p.config(), approved).unwrap();
        let approval = Sha256::digest(approved.as_bytes()).into();
        let replacement = approved.replace(from, to);
        assert_ne!(approved, replacement);
        assert_eq!(approved.len(), replacement.len());
        fs::write(p.config(), &replacement).unwrap();

        let err = p
            .initialize_for_digest(SourceJournal::Rollback, 1, ID, approval)
            .unwrap_err();
        assert_eq!(
            err.cause,
            InitializationFailure::Recovery(RecoveryError::ConfigApprovalMismatch)
        );
        assert_eq!(err.outcome, SourceOutcome::Unchanged);
        assert!(err.backup_path.is_none());
        assert!(fs::read_dir(p.backups()).unwrap().next().is_none());
        assert_eq!(fs::read(p.config()).unwrap(), replacement.as_bytes());
        assert_eq!(fs::read(p.database()).unwrap(), original_bytes);
        assert_eq!(State::standalone(&p.database()), original);

        let new_approval = Sha256::digest(replacement.as_bytes()).into();
        let initialized = p
            .initialize_for_digest(SourceJournal::Rollback, 1, ID, new_approval)
            .unwrap();
        assert_eq!(initialized.previous, original.layout());
        check_generation(&p, 1, ID, &original, replacement.as_bytes());
        let migrated = State::standalone(&p.database());
        assert_eq!(migrated.version, 1);
        assert!(migrated.layout().has_account_status);
    }
}

#[test]
fn source_journal_configuration_and_destination_failures_do_not_advance_the_schema() {
    let p = Profile::new();
    let db = Connection::open(p.database()).unwrap();
    db.execute_batch("DROP TABLE sync_account_status; PRAGMA user_version=0")
        .unwrap();
    let original = State::read(&db);
    fs::remove_file(p.config()).unwrap();
    let missing = p.initialize(SourceJournal::Rollback, 1, ID).unwrap_err();
    assert!(missing.backup_path.is_none());
    assert!(verify_generation(&p.backups(), 1, ID).is_err());
    assert_eq!(State::read(&db), original);
    private_directory(&p.config()).unwrap();
    assert!(p.initialize(SourceJournal::Rollback, 2, ID).is_err());
    assert!(verify_generation(&p.backups(), 2, ID).is_err());
    fs::remove_dir(p.config()).unwrap();
    fs::write(p.config(), CONFIG).unwrap();
    let alias = p.0.join("other-config");
    fs::hard_link(p.config(), &alias).unwrap();
    assert!(p.initialize(SourceJournal::Rollback, 3, ID).is_err());
    assert!(verify_generation(&p.backups(), 3, ID).is_err());
    assert_eq!(State::read(&db), original);
    assert_eq!(fs::read(&alias).unwrap(), CONFIG);
    fs::remove_file(alias).unwrap();

    let collision = p.generation(4);
    private_directory(&collision).unwrap();
    fs::write(collision.join("snapshot.partial"), b"reserved").unwrap();
    assert!(p.initialize(SourceJournal::Rollback, 4, ID).is_err());
    assert!(verify_generation(&p.backups(), 4, ID).is_err());
    assert_eq!(State::read(&db), original);
    assert_eq!(
        fs::read(collision.join("snapshot.partial")).unwrap(),
        b"reserved"
    );
    assert_eq!(fs::read_dir(&collision).unwrap().count(), 1);

    let mismatched_mode = p.initialize(SourceJournal::Wal, 5, ID).unwrap_err();
    assert!(mismatched_mode.backup_path.is_none());
    assert!(verify_generation(&p.backups(), 5, ID).is_err());
    assert_eq!(State::read(&db), original);
    p.initialize(SourceJournal::Rollback, 6, ID).unwrap();
    check_generation(&p, 6, ID, &original, CONFIG);
}

#[test]
fn busy_commit_preserves_the_complete_original_generation_and_retry_uses_a_fresh_sequence() {
    let p = Profile::new();
    let reader = Connection::open(p.database()).unwrap();
    reader
        .execute_batch("DROP TABLE sync_account_status; PRAGMA user_version=0; BEGIN")
        .unwrap();
    let original = State::read(&reader);
    let err = p.initialize(SourceJournal::Rollback, 1, ID).unwrap_err();
    assert_eq!(err.cause, InitializationFailure::Busy);
    assert_eq!(err.outcome, SourceOutcome::RolledBack);
    assert_eq!(err.backup_path, Some(p.generation(1).join("snapshot.db")));
    reader.execute_batch("ROLLBACK").unwrap();
    assert_eq!(State::read(&reader), original);
    check_generation(&p, 1, ID, &original, CONFIG);
    assert!(p.initialize(SourceJournal::Rollback, 1, ID).is_err());
    assert_eq!(State::read(&reader), original);
    let retry_config = b"after: rollback\n";
    fs::write(p.config(), retry_config).unwrap();
    p.initialize_for_digest(
        SourceJournal::Rollback,
        2,
        ID,
        Sha256::digest(retry_config).into(),
    )
    .unwrap();
    check_generation(&p, 1, ID, &original, CONFIG);
    check_generation(&p, 2, ID, &original, retry_config);
    assert_eq!(State::read(&reader).version, 1);
    assert_eq!(State::read(&reader).tables.len(), 4);
}

#[test]
fn verification_reopens_the_snapshot_and_compares_its_actual_schema_with_the_manifest() {
    let p = Profile::new();
    let original = State::standalone(&p.database());
    p.initialize(SourceJournal::Rollback, 1, ID).unwrap();
    let dir = p.generation(1);
    let path = dir.join("snapshot.db");
    // Replace the historical backup with an intact SQLite file of another known layout.
    // A matching byte count and digest alone cannot confirm the layout recorded in the set.
    {
        let db = Connection::open(&path).unwrap();
        db.execute_batch("DROP TABLE owned_albums").unwrap();
    }
    let alternate = State::standalone(&path);
    assert_ne!(original.layout(), alternate.layout());
    let bytes = fs::read(&path).unwrap();
    fs::write(
        dir.join("recovery.manifest"),
        manifest(original.layout(), 1, ID, CONFIG, &bytes),
    )
    .unwrap();
    assert_eq!(
        verify_generation(&p.backups(), 1, ID),
        Err(RecoveryError::ContentMismatch)
    );
    let mut invalid = bytes;
    invalid[..16].fill(0);
    fs::write(path, &invalid).unwrap();
    fs::write(
        dir.join("recovery.manifest"),
        manifest(alternate.layout(), 1, ID, CONFIG, &invalid),
    )
    .unwrap();
    assert_eq!(
        verify_generation(&p.backups(), 1, ID),
        Err(RecoveryError::InvalidSnapshot)
    );
    assert_eq!(State::standalone(&p.database()), original);
}

#[cfg(unix)]
#[test]
fn refusal_of_a_linked_config_preserves_the_existing_sqlite_writer_reservation() {
    use rusqlite::ErrorCode;
    use std::{process::Command, time::Duration};

    const SUBJECT: &str = "IFW_RECOVERY_TEST_LOCK_PROFILE";
    const EXPECT: &str = "IFW_RECOVERY_TEST_LOCK_EXPECT";
    const MARKER: &[u8] = b"ifw-test-recovery-reservation-v1";
    const OBSERVED: &str = "observed independent SQLite writer";
    if let Some(subject) = std::env::var_os(SUBJECT) {
        let root = PathBuf::from(subject);
        assert_eq!(fs::read(root.join("lock-test.marker")).unwrap(), MARKER);
        let db = Connection::open_with_flags(
            root.join("profile/sync-state.db"),
            OpenFlags::SQLITE_OPEN_READ_WRITE,
        )
        .unwrap();
        db.busy_timeout(Duration::ZERO).unwrap();
        let reservation = db.execute_batch("BEGIN IMMEDIATE");
        match std::env::var(EXPECT).unwrap().as_str() {
            "busy" => assert_eq!(
                reservation.unwrap_err().sqlite_error_code(),
                Some(ErrorCode::DatabaseBusy)
            ),
            "available" => {
                reservation.unwrap();
                db.execute_batch("ROLLBACK").unwrap();
            }
            _ => panic!("invalid reservation expectation"),
        }
        // Single-threaded libtest prints the test name without a newline.
        println!("\n{OBSERVED}");
        return;
    }
    let p = Profile::new();
    fs::write(p.0.join("lock-test.marker"), MARKER).unwrap();
    let probe = |expect: &str| {
        // A separate process observes the actual lock through SQLite's normal writer API.
        let output = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                stringify!(
                    refusal_of_a_linked_config_preserves_the_existing_sqlite_writer_reservation
                ),
                "--nocapture",
            ])
            .env(SUBJECT, &p.0)
            .env(EXPECT, expect)
            .output()
            .unwrap();
        assert!(
            output.status.success(),
            "SQLite observer: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert!(
            String::from_utf8_lossy(&output.stdout)
                .lines()
                .any(|line| line == OBSERVED)
        );
    };
    let db = Connection::open(p.database()).unwrap();
    db.execute_batch("BEGIN IMMEDIATE").unwrap();
    probe("busy");
    fs::remove_file(p.config()).unwrap();
    fs::hard_link(p.database(), p.config()).unwrap();
    let refused = p.initialize(SourceJournal::Rollback, 1, ID).unwrap_err();
    assert_eq!(
        refused.cause,
        InitializationFailure::Recovery(RecoveryError::InvalidFile)
    );
    assert_eq!(refused.outcome, SourceOutcome::Unchanged);
    assert!(refused.backup_path.is_none());
    assert!(fs::read_dir(p.backups()).unwrap().next().is_none());
    probe("busy");
    db.execute_batch("ROLLBACK").unwrap();
    probe("available");

    // Prepare a real settings copy, then substitute an alias of the live DB.
    // Inspecting (even briefly opening and closing) it with a data descriptor
    // would release the unrelated POSIX writer reservation in this process.
    fs::remove_file(p.config()).unwrap();
    fs::write(p.config(), CONFIG).unwrap();
    let (mut worker, save) = settings_worker(&p, &p.backups());
    let checkpoint = worker.backup(2).unwrap();
    db.execute_batch("BEGIN IMMEDIATE").unwrap();
    worker.stage_settings(&checkpoint, &save).unwrap();
    probe("busy");
    let proposed = p
        .backups()
        .join("ifw-settings-0000000000000002/proposed.yaml");
    fs::rename(&proposed, p.0.join("private-original")).unwrap();
    fs::hard_link(p.database(), &proposed).unwrap();
    assert_eq!(
        verify_settings_stage(&p.backups(), 2, ID),
        Err(RecoveryError::InvalidFile)
    );
    assert_eq!(
        worker.resume_discard(2),
        Err(CheckpointError::Recovery(RecoveryError::InvalidFile))
    );
    probe("busy");
    db.execute_batch("ROLLBACK").unwrap();
    probe("available");
}

#[test]
fn restore_refuses_corruption_before_reserving_a_profile_and_preserves_colliding_destinations() {
    let p = Profile::new();
    let original = State::standalone(&p.database());
    p.initialize(SourceJournal::Rollback, 3, ID).unwrap();
    let root = p.0.join("restore");
    private_directory(&root).unwrap();
    let restore = |id| restore_profile_copy(&p.backups(), 3, id, &root);
    for overlapping_root in [p.backups(), p.generation(3)] {
        assert_eq!(
            restore_profile_copy(&p.backups(), 3, ID, &overlapping_root),
            Err(RecoveryError::InvalidDirectory)
        );
        assert!(
            !overlapping_root
                .join("ifw-restored-0000000000000003")
                .exists()
        );
    }
    check_generation(&p, 3, ID, &original, CONFIG);
    assert_eq!(restore(OTHER_ID), Err(RecoveryError::WrongGeneration));
    let config = p.generation(3).join("config.yaml");
    let mut bad = CONFIG.to_vec();
    bad[9] ^= 1;
    fs::write(&config, &bad).unwrap();
    assert_eq!(restore(ID), Err(RecoveryError::ContentMismatch));
    assert!(fs::read_dir(&root).unwrap().next().is_none());
    assert_eq!(fs::read(&config).unwrap(), bad);
    fs::write(&config, CONFIG).unwrap();
    let collision = root.join("ifw-restored-0000000000000003");
    fs::write(&collision, b"reserved original").unwrap();
    assert_eq!(restore(ID), Err(RecoveryError::Collision));
    assert_eq!(fs::read(&collision).unwrap(), b"reserved original");
    fs::remove_file(&collision).unwrap();
    private_directory(&collision).unwrap();
    fs::write(collision.join("config.yaml"), b"do not overwrite").unwrap();
    assert_eq!(restore(ID), Err(RecoveryError::Collision));
    assert_eq!(
        fs::read(collision.join("config.yaml")).unwrap(),
        b"do not overwrite"
    );
    assert_eq!(fs::read_dir(collision).unwrap().count(), 1);
    check_generation(&p, 3, ID, &original, CONFIG);
    assert_eq!(State::standalone(&p.database()), original);
    assert_eq!(fs::read(p.config()).unwrap(), CONFIG);
}
