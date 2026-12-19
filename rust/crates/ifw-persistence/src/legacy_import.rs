//! Copy a selected shipping profile without opening its original files with SQLite.
//! The caller reserves a private destination and excludes the shipping application
//! during the switch. Partial destination files are never an admitted profile.
use crate::{
    Snapshot, SnapshotError,
    config_file::{ConfigDirectory, PrivateProfileWriter, require_settings_transaction_absent},
    config_yaml::{
        DecodedConfig, LegacyTextProfile, MAX_FILE_BYTES, RuntimeConfig, decode_with_profile,
    },
    mapping::UPPERCASE,
    pre_migration::{create_fresh_database, inspect_existing},
    repair_identity::{MAX_IDENTITY_BYTES, MAX_REPAIR_BYTES},
    repair_json::decode_repair,
    repair_model::ValidatedRepair,
    schema,
};
use rusqlite::{Connection, OpenFlags};
use safe_fs::{Directory, FileIdentity, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    ffi::OsStr,
    io::{self, Read, Seek, Write},
    path::Path,
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const CONFIG: &str = "config.yaml";
/// Name of the original YAML after the per-user Flatpak host handover.
#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
pub const PARKED_FLATPAK_CONFIG: &str = "ifw-retired-config-v1";
const DATABASE: &str = "sync-state.db";
const WAL: &str = "sync-state.db-wal";
const SHM: &str = "sync-state.db-shm";
const JOURNAL: &str = "sync-state.db-journal";
const MEMBERS: [&str; 5] = [CONFIG, DATABASE, WAL, SHM, JOURNAL];
const CHANGED: &str = "The selected .NET profile changed. Quit the old application and retry.";
const UNCERTAIN_WAL: &str = "The .NET database and its journal disagree. Reopen and quit the old application before importing.";

fn check_member_names(dir: &Directory, has_database: bool) -> Result<()> {
    for entry in dir.entries(100_000)? {
        let name = entry.name.to_string_lossy();
        let lower = name.to_ascii_lowercase();
        if !has_database && lower.starts_with("sync-state.db.corrupt-") {
            return Err(
                "The original database was quarantined. Recover it before importing.".into(),
            );
        }
        if (MEMBERS.contains(&lower.as_str()) || lower.starts_with("sync-state.db-"))
            && !MEMBERS.contains(&name.as_ref())
        {
            return Err(
                "The selected profile contains an unrecognized SQLite or settings filename.".into(),
            );
        }
    }
    Ok(())
}

/// The old Windows service kept only YAML. A database, an unfinished settings
/// transaction or an unidentified SQLite companion requires a full profile recovery.
pub fn require_yaml_only_service_directory(dir: &Directory) -> Result<()> {
    require_settings_transaction_absent(dir)?;
    check_member_names(dir, false)?;
    for name in [DATABASE, WAL, SHM, JOURNAL] {
        if dir.entry_present(OsStr::new(name))? {
            return Err("The service migration requires a YAML-only configuration. Restore or import the complete database family instead.".into());
        }
    }
    Ok(())
}

/// Read the original YAML even when this process already excludes the shipping
/// reader. Admission locks the same file before publishing or starting transfers.
#[cfg(target_os = "linux")]
pub fn open_retired_config(dir: &Directory) -> io::Result<VerifiedFile> {
    dir.open_unlocked_single_link_file(OsStr::new(CONFIG))
}

struct Member {
    file: VerifiedFile,
    stamp: [u8; 16],
    size: u64,
    digest: Option<[u8; 32]>,
}

impl Member {
    fn open(dir: &Directory, name: &str) -> Result<Self> {
        #[cfg(target_os = "linux")]
        let file = if name == CONFIG {
            open_retired_config(dir)?
        } else {
            dir.open_single_link_file(OsStr::new(name))?
        };
        #[cfg(windows)]
        let file = dir.open_single_link_file(OsStr::new(name))?;
        Ok(Self {
            stamp: file.change_stamp()?,
            size: file.metadata()?.len(),
            file,
            digest: None,
        })
    }

    fn check(&self) -> Result<()> {
        if self.file.change_stamp()? != self.stamp
            || self.file.metadata()?.len() != self.size
            || !self.file.is_current_single_link()?
        {
            return Err(CHANGED.into());
        }
        Ok(())
    }

    fn transfer(&mut self, to: &mut impl Write) -> Result<()> {
        self.check()?;
        self.file.rewind()?;
        let mut reader = (&mut self.file).take(self.size);
        let mut hash = Sha256::new();
        let mut buffer = [0; 32 * 1024];
        while reader.limit() != 0 {
            let count = reader.read(&mut buffer)?;
            if count == 0 {
                return Err(CHANGED.into());
            }
            hash.update(&buffer[..count]);
            to.write_all(&buffer[..count])?;
        }
        let digest: [u8; 32] = hash.finalize().into();
        if self.digest.is_some_and(|prior| prior != digest) {
            return Err(CHANGED.into());
        }
        self.check()?;
        self.digest = Some(digest);
        Ok(())
    }

    fn prefix<const N: usize>(&mut self) -> Result<[u8; N]> {
        self.check()?;
        self.file.rewind()?;
        let mut bytes = [0; N];
        let count = self.size.min(N as u64) as usize;
        self.file.read_exact(&mut bytes[..count])?;
        self.check()?;
        Ok(bytes)
    }
}

/// A source held across the copy and final destination admission. Read handles
/// and rechecks detect replacement or concurrent writes. They do not prevent
/// the old application from reopening independently.
pub struct LegacyImport<'a> {
    source: &'a ConfigDirectory,
    config_name: &'static str,
    members: std::collections::BTreeMap<&'static str, Member>,
    yaml: Vec<u8>,
    document: DecodedConfig,
    text_profile: LegacyTextProfile,
}

impl<'a> LegacyImport<'a> {
    /// Select the exact profile members and require a losslessly decodable YAML.
    pub fn open(source: &'a ConfigDirectory, text_profile: LegacyTextProfile) -> Result<Self> {
        Self::open_named(source, text_profile, CONFIG)
    }

    /// Read the original YAML under its reserved sibling name. The caller
    /// validates the Flatpak handover and holds its guard throughout a write.
    #[cfg(all(target_os = "linux", target_arch = "x86_64"))]
    pub fn open_parked_flatpak(
        source: &'a ConfigDirectory,
        text_profile: LegacyTextProfile,
    ) -> Result<Self> {
        Self::open_named(source, text_profile, PARKED_FLATPAK_CONFIG)
    }

    fn open_named(
        source: &'a ConfigDirectory,
        text_profile: LegacyTextProfile,
        config_name: &'static str,
    ) -> Result<Self> {
        let dir = source.directory();
        require_settings_transaction_absent(dir)?;
        let mut members = std::collections::BTreeMap::new();
        for name in MEMBERS {
            let physical = if name == CONFIG { config_name } else { name };
            if dir.entry_present(OsStr::new(physical))? {
                members.insert(name, Member::open(dir, physical)?);
            }
        }
        let config = members
            .get_mut(CONFIG)
            .ok_or("The .NET profile has no config.yaml.")?;
        if config.size > MAX_FILE_BYTES as u64 {
            return Err("The .NET config.yaml exceeds the supported size.".into());
        }
        let mut yaml = Vec::new();
        config.transfer(&mut yaml)?;
        let document = decode_with_profile(&yaml, text_profile)?;
        if document.had_decoding_errors() {
            return Err("The .NET config.yaml contains invalid text.".into());
        }
        if members.contains_key(WAL) != members.contains_key(SHM)
            || (!members.contains_key(DATABASE) && members.len() != 1)
        {
            return Err(UNCERTAIN_WAL.into());
        }
        if let Some(journal) = members.get_mut(JOURNAL)
            && journal.prefix::<28>()? != [0; 28]
        {
            return Err(
                "Recover the pending SQLite rollback journal with the old application first."
                    .into(),
            );
        }
        let selected = Self {
            source,
            config_name,
            members,
            yaml,
            document,
            text_profile,
        };
        selected.check_names()?;
        Ok(selected)
    }

    /// The decoded configuration, retaining its original encoding and digest.
    pub fn settings(&self) -> &DecodedConfig {
        &self.document
    }

    /// Resolve a separate editing copy against the proposed profile location.
    pub fn runtime_at(&self, path: &Path) -> Result<RuntimeConfig> {
        Ok(decode_with_profile(&self.yaml, self.text_profile)?
            .into_editable()?
            .runtime_settings(path)?)
    }

    fn check_names(&self) -> Result<()> {
        let dir = self.source.directory();
        require_settings_transaction_absent(dir)?;
        if !dir.same_directory(&Directory::open_root(self.source.logical_path())?)? {
            return Err(CHANGED.into());
        }
        check_member_names(dir, self.members.contains_key(DATABASE))?;
        for name in MEMBERS {
            let physical = if name == CONFIG {
                self.config_name
            } else {
                name
            };
            if dir.entry_present(OsStr::new(physical))? != self.members.contains_key(name) {
                return Err(CHANGED.into());
            }
        }
        for file in self.members.values() {
            file.check()?;
        }
        Ok(())
    }

    /// Identify the retained donor without scanning its entire database at every desktop start.
    /// File identity and native change time catch replacement and writes even when mtime is restored.
    /// SQLite reader marks in the SHM do not identify a committed database generation.
    pub fn source_generation(&self) -> Result<[u8; 32]> {
        self.check_names()?;
        let mut hash = Sha256::new();
        hash.update(b"IFW installed profile generation v1");
        hash.update(self.source.directory().directory_identity()?.to_bytes());
        for name in [CONFIG, DATABASE, WAL, JOURNAL] {
            match self.members.get(name) {
                Some(member) => {
                    hash.update([1]);
                    hash.update(member.file.identity().to_bytes());
                    hash.update(member.size.to_le_bytes());
                    hash.update(member.stamp);
                }
                None => hash.update([0]),
            }
        }
        Ok(hash.finalize().into())
    }

    /// Identify the original bytes for an older unpublished copy without a recorded
    /// SQLite digest. Checkpointing a journal or creating a fresh database can change
    /// the copy, so neither case admits a comparison with the original main file.
    pub fn standalone_database(&mut self) -> Result<Option<(FileIdentity, [u8; 32])>> {
        self.check_names()?;
        if self.members.len() != 2 {
            return Ok(None);
        }
        let Some(database) = self.members.get_mut(DATABASE) else {
            return Ok(None);
        };
        database.transfer(&mut io::sink())?;
        let evidence = database.digest.map(|sha| (database.file.identity(), sha));
        self.check_names()?;
        Ok(evidence)
    }

    /// Recheck the selected names, original generations and exact copied bytes.
    pub fn recheck(&mut self) -> Result<()> {
        self.check_names()?;
        for member in self
            .members
            .values_mut()
            .filter(|file| file.digest.is_some())
        {
            member.transfer(&mut io::sink())?;
        }
        self.check_names()
    }

    /// Populate a newly reserved, privately held active directory. SQLite only
    /// opens the copied files. Its own WAL recovery rebuilds a private SHM and
    /// the committed end must agree with the original SHM before checkpoint.
    pub fn copy_to(&mut self, writer: &PrivateProfileWriter, active: &Path) -> Result<()> {
        writer.check_directory(active)?;
        writer.check_current()?;
        let target = writer.directory();
        if self.source.directory().same_directory(target)?
            || target
                .entries(2)?
                .iter()
                .any(|entry| entry.name != OsStr::new("writer.lock"))
        {
            return Err("Select an empty private destination for the imported profile.".into());
        }
        self.check_names()?;
        for name in [CONFIG, DATABASE, WAL] {
            if let Some(member) = self.members.get_mut(name) {
                let mut copy = target.create_private_file_noreplace(OsStr::new(name))?;
                member.transfer(&mut copy)?;
                copy.sync_all()?;
            }
        }
        writer.check_current()?;
        if self.members.contains_key(DATABASE) {
            // The first 96 bytes hold two copies of the shipping SQLite WAL-index
            // header. No shared locks, hash tables or reader marks are copied.
            let index = self
                .members
                .get_mut(SHM)
                .map(Member::prefix::<96>)
                .transpose()?;
            validate_database(writer, active, self.source.logical_path(), index.as_ref())?;
        } else {
            create_fresh_database(writer, active)?;
        }
        writer.check_current()?;
        self.recheck()
    }
}

fn validate_database(
    writer: &PrivateProfileWriter,
    active: &Path,
    old_path: &Path,
    original_index: Option<&[u8; 96]>,
) -> Result<()> {
    let path = active.join(DATABASE);
    let mut db = Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_WRITE
            | OpenFlags::SQLITE_OPEN_NOFOLLOW
            | OpenFlags::SQLITE_OPEN_PRIVATE_CACHE,
    )?;
    schema::check_sqlite_build(&db)?;
    db.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL; BEGIN DEFERRED")?;
    let version = db.query_one("PRAGMA main.user_version", [], |row| row.get(0))?;
    let layout = inspect_existing(&db, version)?;
    if let Some(original) = original_index {
        let mode: String = db.query_one("PRAGMA main.journal_mode", [], |r| r.get(0))?;
        if mode != "wal" {
            return Err(UNCERTAIN_WAL.into());
        }
        let mut rebuilt = writer.directory().open_single_link_file(OsStr::new(SHM))?;
        let mut header = [0; 96];
        rebuilt.read_exact(&mut header)?;
        compare_wal_index(original, &header)?;
    }
    let snapshot = Snapshot {
        database: db,
        has_account_status: layout.has_account_status,
    };
    validate_rows(&snapshot, layout, old_path)?;
    db = snapshot.database;
    db.execute_batch("COMMIT")?;
    if original_index.is_some() {
        let result: (i64, i64, i64) =
            db.query_one("PRAGMA main.wal_checkpoint(TRUNCATE)", [], |r| {
                Ok((r.get(0)?, r.get(1)?, r.get(2)?))
            })?;
        if result != (0, 0, 0) {
            return Err(UNCERTAIN_WAL.into());
        }
    }
    db.close().map_err(|(_, e)| e)?;
    Ok(())
}

fn compare_wal_index(original: &[u8; 96], rebuilt: &[u8; 96]) -> Result<()> {
    const VERSION: [u8; 4] = 3_007_000_u32.to_ne_bytes();
    if original[..48] != original[48..]
        || rebuilt[..48] != rebuilt[48..]
        || original[..4] != VERSION
        || rebuilt[..4] != VERSION
        || original[12] != 1
        || rebuilt[12] != 1
        || original[16..20] != rebuilt[16..20]
    {
        return Err(UNCERTAIN_WAL.into());
    }
    // A truncated WAL has no committed frame. Its unused fields can retain
    // values from an earlier generation until the next writer starts.
    if original[16..20] != [0; 4] && original[12..40] != rebuilt[12..40] {
        return Err(UNCERTAIN_WAL.into());
    }
    Ok(())
}

fn nonblank(value: &str, field: &'static str) -> std::result::Result<(), SnapshotError> {
    if value.trim().is_empty() {
        return Err(SnapshotError::InvalidValue(field));
    }
    Ok(())
}

// The shipping writer stores both normalized display paths and derives both
// keys under one casing rule. A donor can span multiple writer versions.
// Check each pair without rewriting labels or resolving them on this host.
fn validate_path_keys(
    source: &str,
    relative: &str,
    source_key: &str,
    relative_key: &str,
) -> std::result::Result<(), SnapshotError> {
    nonblank(source, "source_path")?;
    nonblank(relative, "relative_path")?;
    if (source == source_key && relative == relative_key)
        || UPPERCASE.iter().any(|map| {
            map.uppercase(source) == source_key && map.uppercase(relative) == relative_key
        })
    {
        Ok(())
    } else {
        Err(SnapshotError::InvalidValue(
            "source_key or relative_path_key",
        ))
    }
}

fn validate_rows(
    snapshot: &Snapshot,
    layout: crate::pre_migration::ExistingLayout,
    old_path: &Path,
) -> Result<()> {
    // Limit individual rows before the typed reader materializes their strings.
    // These are the same storage budgets applied by the production worker.
    const OVERSIZED_ENTRY: &str =
        "SELECT EXISTS(SELECT 1 FROM main.sync_entries NOT INDEXED WHERE max(
            octet_length(account_scope), octet_length(source_path), octet_length(source_key),
            octet_length(relative_path), octet_length(relative_path_key), coalesce(octet_length(asset_id),0),
            octet_length(album_name), octet_length(last_write_time_utc), octet_length(last_synchronized_at_utc),
            coalesce(octet_length(tombstone_expires_at_utc),0)) > ?1)";
    const OVERSIZED_STATUS: &str =
        "SELECT EXISTS(SELECT 1 FROM main.sync_account_status NOT INDEXED
            WHERE max(octet_length(account_scope),octet_length(last_successful_sync_utc)) > ?1)";
    const OVERSIZED_ALBUM: &str = "SELECT EXISTS(SELECT 1 FROM main.owned_albums NOT INDEXED
            WHERE max(octet_length(account_scope),octet_length(source_key),octet_length(directory_key),octet_length(album_id)) > ?1)";
    let exceeds_limit = |sql: &str| {
        snapshot
            .database
            .query_one(sql, [MAX_IDENTITY_BYTES as i64], |row| {
                row.get::<_, bool>(0)
            })
    };
    if exceeds_limit(OVERSIZED_ENTRY)?
        || (layout.has_account_status && exceeds_limit(OVERSIZED_STATUS)?)
        || (layout.has_owned_albums && exceeds_limit(OVERSIZED_ALBUM)?)
    {
        return Err("A .NET database field exceeds the worker's supported size.".into());
    }
    if layout.has_timestamp_repairs && snapshot.database.query_one(
        "SELECT EXISTS(SELECT 1 FROM main.sync_timestamp_repairs NOT INDEXED WHERE
        max(octet_length(account_scope),octet_length(source_key),octet_length(relative_path_key)) > ?1
        OR octet_length(repair_json) > ?2)", [MAX_IDENTITY_BYTES as i64, MAX_REPAIR_BYTES as i64], |r| r.get::<_, bool>(0))? {
        return Err("A .NET repair record exceeds the worker's supported size.".into());
    }
    snapshot.visit_entries::<SnapshotError>(|row| {
        nonblank(&row.account_scope, "sync_entries.account_scope")?;
        validate_path_keys(
            &row.source_path,
            &row.relative_path,
            &row.source_key,
            &row.relative_path_key,
        )
    })?;
    snapshot.visit_account_status::<SnapshotError>(|row| {
        nonblank(&row.account_scope, "sync_account_status.account_scope")
    })?;
    let tables = snapshot.album_and_repair_tables()?;
    tables.visit_owned_albums::<SnapshotError>(|row| {
        nonblank(&row.account_scope, "owned_albums.account_scope")?;
        nonblank(&row.source_key, "owned_albums.source_key")?;
        nonblank(&row.directory_key, "owned_albums.directory_key")?;
        nonblank(&row.album_id, "owned_albums.album_id")
    })?;
    tables.visit_timestamp_repairs::<Box<dyn Error>>(|row| {
        let raw = decode_repair(&row.repair_json, |_| None)?;
        let repair = ValidatedRepair::from_raw(raw, old_path)?;
        let entry = repair.original_entry();
        if entry.account_scope() != row.account_scope {
            return Err(SnapshotError::InvalidValue("sync_timestamp_repairs.account_scope").into());
        }
        validate_path_keys(
            entry.source_path(),
            entry.relative_path(),
            &row.source_key,
            &row.relative_path_key,
        )?;
        Ok(())
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        path::PathBuf,
        sync::atomic::{AtomicU64, Ordering},
    };
    #[cfg(unix)]
    const SQL: &str = include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
    #[cfg(windows)]
    const SQL: &str = include_str!("../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql");
    #[cfg(unix)]
    const INSENSITIVE: &str =
        include_str!("../../../tests/fixtures/legacy/linux/sqlite/insensitive.sql");
    #[cfg(windows)]
    const INSENSITIVE: &str =
        include_str!("../../../tests/fixtures/legacy/windows/sqlite/insensitive.sql");
    const TEXT: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            let area = std::env::temp_dir();
            let temp = Directory::open_root(&area).unwrap();
            let name = format!(
                "ifw-profile-import-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            );
            let private = temp
                .create_private_directory_new(OsStr::new(&name))
                .unwrap();
            for member in ["source", "active"] {
                private
                    .create_private_directory_new(OsStr::new(member))
                    .unwrap();
            }
            let root = area.join(name);
            let raw: Vec<u8> = [0xff, 0xfe]
                .into_iter()
                .chain(
                    "# preserve original encoding\r\nretry: {maxAttempts: 6}\r\n"
                        .encode_utf16()
                        .flat_map(u16::to_le_bytes),
                )
                .collect();
            fs::write(root.join("source").join(CONFIG), raw).unwrap();
            Self(root)
        }
        fn source(&self) -> PathBuf {
            self.0.join("source")
        }
        fn active(&self) -> PathBuf {
            self.0.join("active")
        }
        fn copy(&self) -> Result<()> {
            let selection = ConfigDirectory::open(&self.source())?;
            let mut donor = LegacyImport::open(&selection, TEXT)?;
            let writer = PrivateProfileWriter::acquire(&self.active())?;
            donor.copy_to(&writer, &self.active())
        }
        fn file_state(&self) -> Vec<(String, Vec<u8>, safe_fs::FileIdentity)> {
            let dir = Directory::open_root(&self.source()).unwrap();
            MEMBERS
                .into_iter()
                .filter(|name| self.source().join(name).exists())
                .map(|name| {
                    (
                        name.to_owned(),
                        fs::read(self.source().join(name)).unwrap(),
                        dir.single_link_identity(OsStr::new(name)).unwrap(),
                    )
                })
                .collect()
        }
        fn seed_db(&self) -> Connection {
            let conn = Connection::open(self.source().join(DATABASE)).unwrap();
            conn.execute_batch(SQL).unwrap();
            conn
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn imports_complete_wal_commit_without_touching_original_family() {
        let f = Fixture::new();
        let db = f.seed_db();
        db.set_db_config(
            rusqlite::config::DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE,
            true,
        )
        .unwrap();
        db.execute_batch("PRAGMA journal_mode=WAL; UPDATE sync_account_status SET last_successful_sync_utc='2025-01-21T11:14:32.1234567+00:00'").unwrap();
        db.close().unwrap();
        assert!(fs::metadata(f.source().join(WAL)).unwrap().len() > 32);
        let before = f.file_state();
        f.copy().unwrap();
        assert_eq!(f.file_state(), before);
        assert_eq!(
            fs::read(f.active().join(CONFIG)).unwrap(),
            fs::read(f.source().join(CONFIG)).unwrap()
        );
        let target = Connection::open(f.active().join(DATABASE)).unwrap();
        assert_eq!(target.query_one("SELECT count(*) FROM sync_account_status WHERE last_successful_sync_utc='2025-01-21T11:14:32.1234567+00:00'", [], |r| r.get::<_, i64>(0)).unwrap(), 2);
        assert_eq!(
            target
                .query_one("SELECT count(*) FROM sync_entries", [], |r| r
                    .get::<_, i64>(0))
                .unwrap(),
            4
        );
    }

    #[test]
    fn refuses_a_damaged_commit_instead_of_importing_an_older_main_database() {
        let f = Fixture::new();
        let db = f.seed_db();
        db.set_db_config(
            rusqlite::config::DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE,
            true,
        )
        .unwrap();
        db.execute_batch("PRAGMA journal_mode=WAL; DELETE FROM sync_account_status")
            .unwrap();
        db.close().unwrap();
        let wal = f.source().join(WAL);
        let mut bytes = fs::read(&wal).unwrap();
        *bytes.last_mut().unwrap() ^= 1;
        fs::write(wal, bytes).unwrap();
        let before = f.file_state();
        assert!(f.copy().is_err());
        assert_eq!(f.file_state(), before);
    }

    #[test]
    fn accepts_settings_only_and_refuses_a_later_yaml_change() {
        let f = Fixture::new();
        let before = f.file_state();
        f.copy().unwrap();
        assert_eq!(f.file_state(), before);
        let selection = ConfigDirectory::open(&f.source()).unwrap();
        let mut donor = LegacyImport::open(&selection, TEXT).unwrap();
        fs::write(f.source().join(CONFIG), b"retry: {maxAttempts: 3}").unwrap();
        assert!(donor.recheck().is_err());
    }

    #[cfg(all(target_os = "linux", target_arch = "x86_64"))]
    #[test]
    fn parked_flatpak_settings_copy_to_config_and_reject_a_replaced_original() {
        let fixture = Fixture::new();
        let source = ConfigDirectory::open(&fixture.source()).unwrap();
        let original = fixture.source().join(CONFIG);
        let parked = fixture.source().join(PARKED_FLATPAK_CONFIG);
        let yaml = fs::read(&original).unwrap();
        fs::rename(&original, &parked).unwrap();
        fs::create_dir(&original).unwrap();
        assert!(LegacyImport::open(&source, TEXT).is_err());
        let mut donor = LegacyImport::open_parked_flatpak(&source, TEXT).unwrap();
        let writer = PrivateProfileWriter::acquire(&fixture.active()).unwrap();
        donor.copy_to(&writer, &fixture.active()).unwrap();
        assert_eq!(fs::read(fixture.active().join(CONFIG)).unwrap(), yaml);
        fs::rename(&parked, fixture.source().join("original")).unwrap();
        fs::write(&parked, yaml).unwrap();
        assert!(donor.recheck().is_err());
    }

    #[test]
    fn rejects_incomplete_journals_and_undecodable_rows() {
        let f = Fixture::new();
        fs::write(f.source().join(WAL), b"orphaned").unwrap();
        assert!(f.copy().is_err());
        fs::remove_file(f.source().join(WAL)).unwrap();
        let db = f.seed_db();
        db.execute(
            "UPDATE sync_account_status SET last_successful_sync_utc='yesterday'",
            [],
        )
        .unwrap();
        db.close().unwrap();
        let before = f.file_state();
        assert!(f.copy().is_err());
        assert_eq!(f.file_state(), before);
    }

    #[test]
    fn refuses_misfiled_mappings_and_repairs_even_if_only_in_the_wal() {
        for edit in [
            "UPDATE sync_entries SET account_scope=' ' WHERE rowid=1",
            "UPDATE sync_entries SET source_path='',source_key='' WHERE rowid=1",
            "UPDATE sync_entries SET relative_path=' ',relative_path_key=' ' WHERE rowid=1",
            "UPDATE sync_account_status SET account_scope=' ' WHERE rowid=1",
            "UPDATE owned_albums SET account_scope='' WHERE rowid=1",
            "UPDATE owned_albums SET source_key=' ' WHERE rowid=1",
            "UPDATE owned_albums SET directory_key='' WHERE rowid=1",
            "UPDATE owned_albums SET album_id=' ' WHERE rowid=1",
            "UPDATE sync_entries SET source_key='another-source' WHERE rowid=1",
            "UPDATE sync_entries SET relative_path_key='another.jpg' WHERE rowid=1",
            "UPDATE sync_timestamp_repairs SET account_scope='another-account'",
            "UPDATE sync_timestamp_repairs SET source_key='another-source'",
            "UPDATE sync_timestamp_repairs SET relative_path_key='another.jpg'",
            // Both labels are possible individually, but no writer used
            // insensitive source keys and sensitive relative keys together.
            "UPDATE sync_timestamp_repairs SET source_key=upper(replace(source_key,'é','É'))",
        ] {
            let f = Fixture::new();
            let db = f.seed_db();
            db.set_db_config(
                rusqlite::config::DbConfig::SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE,
                true,
            )
            .unwrap();
            db.execute_batch("PRAGMA journal_mode=WAL").unwrap();
            assert_eq!(db.execute(edit, []).unwrap(), 1);
            db.close().unwrap();
            let before = f.file_state();
            let error = f.copy().unwrap_err();
            assert!(
                matches!(
                    error.downcast_ref::<SnapshotError>(),
                    Some(SnapshotError::InvalidValue(_))
                ),
                "{edit}: {error}"
            );
            assert_eq!(f.file_state(), before);
        }
    }

    #[test]
    fn preserves_an_insensitive_repair_after_removal_of_the_original_mapping() {
        let f = Fixture::new();
        let db = Connection::open(f.source().join(DATABASE)).unwrap();
        db.execute_batch(INSENSITIVE).unwrap();
        assert_eq!(
            db.execute("DELETE FROM sync_entries WHERE asset_id='asset-upload'", [])
                .unwrap(),
            1
        );
        db.close().unwrap();
        let before = f.file_state();
        f.copy().unwrap();
        assert_eq!(f.file_state(), before);
        assert_eq!(
            fs::read(f.active().join(DATABASE)).unwrap(),
            fs::read(f.source().join(DATABASE)).unwrap()
        );
    }

    #[test]
    fn refuses_unsupported_schema_and_invalid_repair_before_admission() {
        for edit in [
            "PRAGMA user_version=99",
            "CREATE TABLE another_application(x)",
            "UPDATE sync_timestamp_repairs SET repair_json='{}'",
        ] {
            let f = Fixture::new();
            let db = f.seed_db();
            db.execute_batch(edit).unwrap();
            db.close().unwrap();
            let before = f.file_state();
            assert!(f.copy().is_err());
            assert_eq!(f.file_state(), before);
        }
    }
}
