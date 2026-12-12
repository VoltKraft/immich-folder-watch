//! Preserve a known shipping layout before initialization can add tables or backfill history.
use crate::{
    SnapshotError,
    backup::{BackupError, PinnedBackup},
    schema,
};
use rusqlite::Connection;
pub(crate) mod v1_catalog;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

/// Create the shipping v1 schema once in a new, exclusively held private profile.
/// Existing files and sidecars always require the separate admission path.
pub fn create_fresh_database(
    writer: &crate::config_file::PrivateProfileWriter,
    profile: &Path,
) -> Result<(), Box<dyn std::error::Error>> {
    use rusqlite::OpenFlags;
    use std::{ffi::OsStr, fs::OpenOptions};
    writer.check_directory(profile)?;
    writer.check_current()?;
    for leaf in [
        "sync-state.db",
        "sync-state.db-wal",
        "sync-state.db-shm",
        "sync-state.db-journal",
    ] {
        if writer.directory().entry_present(OsStr::new(leaf))? {
            return Err("database name or sidecar already occupied".into());
        }
    }
    let path = profile.join("sync-state.db");
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut options, 0o600);
    let new_file = options.open(&path)?;
    let mut db = Connection::open_with_flags(
        &path,
        OpenFlags::SQLITE_OPEN_READ_WRITE
            | OpenFlags::SQLITE_OPEN_NOFOLLOW
            | OpenFlags::SQLITE_OPEN_PRIVATE_CACHE,
    )?;
    initialize_fresh_catalog(&mut db)?;
    drop(db);
    new_file.sync_all()?;
    writer.check_current()?;
    Ok(())
}

/// Produce the complete empty shipping v1 database before writing any profile
/// data. Fresh-profile recovery can compare an interrupted write with this
/// image without opening the candidate database for mutation.
pub fn fresh_database_image() -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let mut db = Connection::open_in_memory()?;
    initialize_fresh_catalog(&mut db)?;
    Ok(db.serialize("main")?.to_vec())
}

fn initialize_fresh_catalog(db: &mut Connection) -> Result<(), Box<dyn std::error::Error>> {
    schema::check_sqlite_build(db)?;
    db.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA synchronous=FULL")?;
    let tx = db.transaction()?;
    for ddl in v1_catalog::SHIPPING_DDL {
        tx.execute_batch(ddl)?;
    }
    tx.pragma_update(Some("main"), "user_version", 1)?;
    inspect_catalog(&tx, 1)?;
    tx.commit()?;
    Ok(())
}

/// Original metadata from the same read transaction that supplies the backup.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ExistingLayout {
    pub user_version: i64,
    pub has_account_status: bool,
    pub has_owned_albums: bool,
    pub has_timestamp_repairs: bool,
}

/// The caller establishes exclusive ownership for a migration and admits the
/// native source and private destination under the same conditions as PinnedBackup.
/// This handle validates the catalog and SQLite integrity. It does not authorize
/// an upgrade or interpret stored path identities and repair payloads.
pub struct PreMigrationBackup {
    backup: PinnedBackup,
    layout: ExistingLayout,
}

impl PreMigrationBackup {
    /// Inspect an existing WAL database while its WAL and SHM are available.
    pub fn open(source: &Path) -> Result<Self, BackupError> {
        Self::pin(source, true)
    }

    /// Inspect an existing database with independently established rollback-journal mode.
    pub fn open_rollback(source: &Path) -> Result<Self, BackupError> {
        Self::pin(source, false)
    }

    fn pin(source: &Path, need_wal: bool) -> Result<Self, BackupError> {
        let (source, version) = PinnedBackup::read_view(source, need_wal)?;
        let layout = inspect_existing(&source, version)?;
        Ok(Self {
            backup: PinnedBackup::from_read_view(source),
            layout,
        })
    }

    pub fn layout(&self) -> ExistingLayout {
        self.layout
    }

    /// Publish the complete original SQLite view, retaining the original
    /// version, missing optional tables, rowids and data.
    pub fn save(self, private_backup_root: &Path, sequence: u64) -> Result<PathBuf, BackupError> {
        self.backup.save(private_backup_root, sequence)
    }
}

#[derive(Debug, PartialEq, Eq)]
struct CatalogObject {
    kind: String,
    name: String,
    table: String,
    sql: Option<String>,
}

fn catalog(db: &Connection, limit: usize) -> Result<Vec<CatalogObject>, SnapshotError> {
    // All shipping definitions fit in 4 KiB, including CRLF in a UTF-16 database.
    // Check record lengths before fetching SQL text or sorting catalog names.
    let fits: bool = db.query_one(
        "SELECT count(*) <= ?1 AND coalesce(max(width) <= 4096, 1) FROM (
             SELECT max(octet_length(type), octet_length(name), octet_length(tbl_name),
                        coalesce(octet_length(sql), 0)) AS width
             FROM main.sqlite_schema LIMIT (?1 + 1)
         )",
        [limit as i64],
        |row| row.get(0),
    )?;
    if !fits {
        return Err(SnapshotError::UnsupportedSchema);
    }
    let mut statement = db.prepare("SELECT type,name,tbl_name,sql FROM main.sqlite_schema")?;
    let mut rows = statement.query([])?;
    let mut objects = Vec::new();
    while let Some(row) = rows.next()? {
        objects.push(CatalogObject {
            kind: row.get(0)?,
            name: row.get(1)?,
            table: row.get(2)?,
            // Multiline SQL from a Windows C# build contains CRLFs.
            sql: row
                .get::<_, Option<String>>(3)?
                .map(|sql| sql.replace("\r\n", "\n")),
        });
    }
    objects.sort_by(|a, b| a.name.cmp(&b.name));
    Ok(objects)
}

// Only the reference is shared. The caller's actual catalog is checked under
// its current transaction on each admission, including after another writer's DDL.
fn shipping_catalog() -> Result<&'static [CatalogObject], SnapshotError> {
    static CATALOG: OnceLock<Vec<CatalogObject>> = OnceLock::new();
    if let Some(objects) = CATALOG.get() {
        return Ok(objects);
    }
    let reference = Connection::open_in_memory()?;
    for statement in v1_catalog::SHIPPING_DDL {
        reference.execute_batch(statement)?;
    }
    let objects = catalog(&reference, 16)?;
    Ok(CATALOG.get_or_init(|| objects))
}

pub(crate) fn inspect_catalog(
    db: &Connection,
    version: i64,
) -> Result<ExistingLayout, SnapshotError> {
    if !matches!(version, 0 | 1) {
        return Err(SnapshotError::UnsupportedVersion(version));
    }
    // The shipping store has no assigned SQLite application_id. A nonzero
    // marker can identify a different application using similar table names.
    if db.query_one("PRAGMA main.application_id", [], |row| row.get::<_, i64>(0))? != 0 {
        return Err(SnapshotError::UnsupportedSchema);
    }
    let expected = shipping_catalog()?;
    let actual = catalog(db, expected.len())?;
    let layout = ExistingLayout {
        user_version: version,
        has_account_status: schema::check_history_tables(db)?,
        has_owned_albums: schema::check_owned_albums(db)?,
        has_timestamp_repairs: schema::check_timestamp_repairs(db)?,
    };
    let required = expected
        .iter()
        .filter(|object| match object.table.as_str() {
            "sync_account_status" => layout.has_account_status,
            "owned_albums" => layout.has_owned_albums,
            "sync_timestamp_repairs" => layout.has_timestamp_repairs,
            _ => true,
        });
    if !actual.iter().eq(required) {
        return Err(SnapshotError::UnsupportedSchema);
    }
    Ok(layout)
}

pub(super) fn inspect_existing(
    db: &Connection,
    version: i64,
) -> Result<ExistingLayout, SnapshotError> {
    let layout = inspect_catalog(db, version)?;
    let mut integrity = db.prepare("PRAGMA main.integrity_check")?;
    let result = integrity.query_row([], |row| row.get::<_, String>(0))?;
    // SQLite 3.54.1 omits CHECK expressions from its parsed schema on a
    // read-only B-tree. Apply the shipping constraints here before reserving
    // a destination, as well as the pager/index checks above.
    let invalid: bool = db.query_one(
        "SELECT EXISTS (SELECT 1 FROM main.sync_entries WHERE
            file_size < 0 OR direction NOT IN (0,1) OR status NOT IN (0,1)
            OR (status = 0 AND tombstone_expires_at_utc IS NOT NULL)
            OR (status = 1 AND tombstone_expires_at_utc IS NULL))",
        [],
        |row| row.get(0),
    )?;
    if result != "ok" || invalid {
        return Err(SnapshotError::InvalidValue("SQLite integrity"));
    }
    Ok(layout)
}
