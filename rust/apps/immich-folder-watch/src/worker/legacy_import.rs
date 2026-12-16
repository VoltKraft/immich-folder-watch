//! Cut over a retired MSI or Flatpak profile to one private writable desktop profile.
#[cfg(target_os = "linux")]
mod linux;
pub(super) mod offer;
#[cfg(all(windows, target_arch = "x86_64"))]
pub(super) mod service;
mod service_copy;
#[cfg(all(windows, target_arch = "x86_64"))]
#[allow(unsafe_code)]
mod service_windows;
mod successor;
pub(crate) use successor::{
    InterruptedCopy, disconnected_import_paths, retained as retained_destinations,
    retired_login_profile,
};
#[cfg(windows)]
#[allow(unsafe_code)]
mod windows;

use super::{
    Result, editor,
    profile::{self, MARKER, shipping},
};
use ifw_persistence::{
    config_file::{ActiveConfigFile, ConfigDirectory, PrivateProfileWriter},
    legacy_import::LegacyImport,
};
use safe_fs::Directory;
use serde_json::{Value, json};
use std::{
    ffi::OsStr,
    io::Read,
    path::{Path, PathBuf},
};

pub(super) const SIGNATURE: &[u8] = b"Immich Folder Watch imported profile v1\n";
const CLAIM: &str = "installed-profile-v1.json";
// An independent copy can veto a second first import if CLAIM is lost.
// It never authorizes selecting, publishing or recovering a profile.
const FIRST_IMPORT: &str = "first-import-v1.json";
// Independent of the short registry election used by Settings and log writers.
// Never remove this empty file. Its contents cannot authorize a selection.
const TRANSFERS: &str = "import-transfers.lock";
const RECEIPT: &str = "legacy-import.json";
const RECORD_LIMIT: usize = 64 * 1024;

/// Hold the platform's installed handover from the first donor snapshot
/// through publication or the end of the writer session.
pub(super) struct Admission {
    #[cfg(windows)]
    guard: windows::Admission,
    #[cfg(target_os = "linux")]
    guard: linux::Admission,
}

impl Admission {
    fn acquire(source: &ConfigDirectory) -> Result<Self> {
        Ok(Self {
            #[cfg(target_os = "linux")]
            guard: linux::Admission::acquire(source)?,
            #[cfg(windows)]
            guard: windows::Admission::acquire(source.logical_path(), source.directory())?,
        })
    }

    fn recheck(&self) -> Result<()> {
        #[cfg(target_os = "linux")]
        self.guard.recheck()?;
        self.check_writer()
    }

    pub(super) fn check_writer(&self) -> Result<()> {
        #[cfg(windows)]
        self.guard.check()?;
        #[cfg(target_os = "linux")]
        self.guard.check()?;
        Ok(())
    }

    #[cfg(target_os = "linux")]
    pub(super) fn protect_transfers(&self, root: &Directory, path: &Path) -> Result<()> {
        #[cfg(target_arch = "x86_64")]
        if self.guard.parked() {
            return self.check_writer();
        }
        self.guard.prevent_reentry()?;
        // Verify the generation again under the lock. The old application
        // could have run between profile selection and transfer admission.
        let source = ConfigDirectory::open(path)?;
        let donor = self.donor(&source)?;
        check_generation(&read_record(root, RECEIPT)?, &donor)?;
        self.check_writer()
    }

    fn donor<'a>(&self, source: &'a ConfigDirectory) -> Result<LegacyImport<'a>> {
        #[cfg(all(target_os = "linux", target_arch = "x86_64"))]
        if self.guard.parked() {
            self.guard.check()?;
            return LegacyImport::open_parked_flatpak(source, profile::TEXT);
        }
        LegacyImport::open(source, profile::TEXT)
    }
}

pub(super) fn registry() -> Result<PathBuf> {
    #[cfg(windows)]
    let base = shipping::installed_package_profile()?
        .parent()
        .ok_or("Missing user data directory.")?
        .to_owned();
    #[cfg(target_os = "linux")]
    let base = if linux::inside_flatpak()? {
        // Flatpak gives each invocation a fresh sandbox home. XDG_DATA_HOME
        // is the application's persistent data directory across those homes.
        profile::default_path()?
            .parent()
            .ok_or("Missing application data directory.")?
            .to_owned()
    } else {
        std::env::home_dir()
            .ok_or("Missing user home directory.")?
            .join(".local/share")
    };
    Ok(base.join("immich-folder-watch-imports"))
}

// A durable claim must remain readable after restart, including when JSON
// escaping or a retained path history expands the serialized record.
fn encode_record(record: &Value) -> Result<Vec<u8>> {
    let bytes = serde_json::to_vec(record)?;
    if bytes.len() > RECORD_LIMIT {
        return Err("The import history is too large. Keep the existing profiles and choose a shorter destination path.".into());
    }
    Ok(bytes)
}

fn read_record(directory: &Directory, name: &str) -> Result<Value> {
    let mut file = directory.open_single_link_file(OsStr::new(name))?;
    let mut bytes = Vec::new();
    (&mut file)
        .take(RECORD_LIMIT as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > RECORD_LIMIT || !file.is_current_single_link()? {
        return Err("The import receipt changed or exceeds its size limit.".into());
    }
    Ok(serde_json::from_slice(&bytes)?)
}

/// Looking up an import never reserves its registry or finishes a staged import.
pub(super) fn registered() -> Result<Option<Value>> {
    Ok(read_registration()?.map(|entry| entry.current))
}

/// Hold across requests and the final storage drain, including for imports
/// from versions that only wrote CLAIM. Recheck admission under this lock.
pub(super) fn guard_transfers(root: &Directory) -> Result<safe_fs::FileLock> {
    let path = registry()?;
    let store = Directory::open_root(&path)?;
    let guard = store.try_lock_file(OsStr::new(TRANSFERS))?;
    require_current(root)?;
    if !store.same_directory(&Directory::open_root(&path)?)? || !guard.is_current()? {
        return Err("The import registry changed before synchronization.".into());
    }
    Ok(guard)
}

fn read_registration() -> Result<Option<successor::Registration>> {
    let path = registry()?;
    match std::fs::symlink_metadata(&path) {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        result => {
            result?;
        }
    }
    let directory = Directory::open_root(&path)?;
    successor::registration(&directory)
}

pub(super) fn require_current(root: &Directory) -> Result<()> {
    let claim = registered()?.ok_or("The installed-profile registration is missing.")?;
    if root.entry_present(OsStr::new(successor::RESERVATION))?
        || claim != read_record(root, RECEIPT)?
        || successor::indexed_exclusion(&claim)?.is_some()
    {
        return Err(
            "The selected directory does not own the current installed-profile handover.".into(),
        );
    }
    Ok(())
}

/// A saved connection check can finish without owning the SQLite writer. Hold the
/// import election while recording its result so an old check cannot append after retirement.
pub(super) fn guard_activity(root: &Directory) -> Result<PrivateProfileWriter> {
    let store = ConfigDirectory::open(&registry()?)?;
    let guard = PrivateProfileWriter::acquire_selected(&store)?;
    require_current(root)?;
    if root
        .open_directory(OsStr::new("active"))?
        .entry_present(OsStr::new(
            ifw_persistence::config_file::SETTINGS_TRANSACTION_RESERVATION,
        ))?
    {
        return Err("The previous Rust profile is reserved for recovery.".into());
    }
    Ok(guard)
}

pub(super) fn open_registered(path: &Path, record: &Value) -> Result<profile::Profile> {
    // A readable claim may reserve its named path against bootstrap. Only a trusted
    // registry may direct a process to open that location.
    #[cfg(target_os = "linux")]
    linux::trusted_directory(&registry()?)?;
    let root = ConfigDirectory::open(path).map_err(|error| {
        format!(
            "Restore the registered import directory at {}. {error}",
            path.display()
        )
    })?;
    profile::Profile::open_existing(&root, Some(record)).map_err(|error| {
        format!("Check the registered import at {}. {error}", path.display()).into()
    })
}

/// A copied or moved profile cannot independently start a second worker on the imported folders.
pub(super) fn check_imported(
    root: &ConfigDirectory,
    expected: Option<&Value>,
) -> Result<(PathBuf, Vec<PathBuf>, Admission, ConfigDirectory)> {
    let registry_path = registry()?;
    #[cfg(target_os = "linux")]
    linux::trusted_directory(&registry_path)?;
    let registry = ConfigDirectory::open(&registry_path)?;
    let registration = successor::registration(registry.directory())?
        .ok_or("The selected directory does not own this installed-profile handover.")?;
    if expected.is_some_and(|record| record != &registration.current) {
        return Err("The selected directory does not own this installed-profile handover.".into());
    }
    let (active, source, parent, admission) = verify_registered(root, &registration.current)?;
    // A previous importer may have exited after the rename and before flushing
    // its parent. The ordinary editor can be the first process to see that name.
    profile::sync_directory(parent.logical_path(), parent.directory())?;
    let mut protected = successor::retained(&registration.current)?;
    if registration.from_service {
        protected.push(service_default_path(&source));
    }
    Ok((source, protected, admission, active))
}

/// A replacement at the original name may lack the retirement reservation.
/// Older receipts bind only the root and remain readable.
fn imported_active(root: &Directory, record: &Value) -> Result<Directory> {
    let active = root.open_directory(OsStr::new("active"))?;
    if let Some(expected) = record.get("activeId")
        && *expected != json!(active.directory_identity()?.to_bytes())
    {
        return Err("Restore the original active directory of the imported profile.".into());
    }
    Ok(active)
}

fn verify_registered(
    root: &ConfigDirectory,
    claimed: &Value,
) -> Result<(ConfigDirectory, PathBuf, ConfigDirectory, Admission)> {
    #[cfg(target_os = "linux")]
    for path in [root.logical_path(), &shipping::installed_package_profile()?] {
        linux::trusted_directory(path)?;
    }
    let record = read_record(root.directory(), RECEIPT)?;
    let destination = Path::new(
        record["destination"]
            .as_str()
            .ok_or("invalid import destination")?,
    );
    let source = shipping::installed_package_profile()?;
    let parent_path = destination.parent().ok_or("Missing import parent.")?;
    let name = destination.file_name().ok_or("Missing import name.")?;
    let parent = ConfigDirectory::open(parent_path)?;
    if root
        .directory()
        .entry_present(OsStr::new(successor::RESERVATION))?
        || claimed != &record
        || successor::indexed_exclusion(claimed)?.is_some()
        || record["version"] != 1
        || record["source"] != json!(source)
        || record["destinationId"] != json!(root.directory().directory_identity()?.to_bytes())
        || !root
            .directory()
            .same_directory(&parent.directory().open_directory(name)?)?
    {
        return Err("The selected directory does not own this installed-profile handover.".into());
    }
    let held = imported_active(root.directory(), &record)?;
    let active = ConfigDirectory::open(&root.logical_path().join("active"))?;
    if !held.same_directory(active.directory())?
        || held.entry_present(OsStr::new(
            ifw_persistence::config_file::SETTINGS_TRANSACTION_RESERVATION,
        ))?
    {
        return Err("Inspect the reserved previous profile before resuming the handover.".into());
    }
    let selected = ConfigDirectory::open(&source)?;
    let admission = Admission::acquire(&selected)?;
    let donor = admission.donor(&selected)?;
    check_generation(&record, &donor)?;
    Ok((active, source, parent, admission))
}

const DONOR_CHANGED: &str = "The .NET profile changed since handover. Reconcile its newer state before resuming the imported profile.";

fn check_generation(record: &Value, donor: &LegacyImport<'_>) -> Result<()> {
    if record["sourceGeneration"] != editor::hex(donor.source_generation()?) {
        return Err(DONOR_CHANGED.into());
    }
    Ok(())
}

// A successor identifies its predecessor. An initial desktop import has no
// such link and must bind both directories. Service conversions have their
// own recovery path. Never reinterpret a partial link as a first import.
fn preservable_import(record: &Value) -> bool {
    match (
        record.get("previousSelection"),
        record.get("previousDestination"),
    ) {
        (Some(selection), Some(destination)) => selection.is_string() && destination.is_string(),
        (None, None) => {
            record["version"] == 1
                && record.get("serviceMigration").is_none()
                && record.get("retainedDestinations").is_none()
                && record["activeId"].is_array()
                && record["destinationId"].is_array()
                && record["stagedDatabase"]["sync-state.db"]["sha256"].is_string()
        }
        _ => false,
    }
}

// A changed donor can never authorize a writer for an old staging generation.
// Only an intact, unpublished copy with a recorded database can be kept
// at its reserved path, under a new confirmation. Normal opens still require
// check_generation, including between this action and the next offer.
fn preserve_only(
    record: &Value,
    source: &ConfigDirectory,
    donor: &LegacyImport<'_>,
) -> Result<bool> {
    if record["sourceGeneration"] == editor::hex(donor.source_generation()?) {
        if !preservable_import(record) || !record["destination"].is_string() {
            return Ok(false);
        }
        let destination = successor::path(record)?;
        let parent =
            Directory::open_root(destination.parent().ok_or("Missing destination parent.")?)?;
        let name = stage_name(record)?;
        if !parent.entry_present(name)?
            || !successor::preserved(
                &imported_active(&parent.open_directory(name)?, record)?,
                record,
            )?
        {
            return Ok(false);
        }
    }
    if preservable_import(record)
        && record["stagedDatabase"]["sync-state.db"]["sha256"].is_string()
        && record["sourceId"] == json!(source.directory().directory_identity()?.to_bytes())
        && record["source"] == json!(source.logical_path())
    {
        return Ok(true);
    }
    Err(DONOR_CHANGED.into())
}

fn check_stage_action(
    record: &Value,
    source: &ConfigDirectory,
    donor: &LegacyImport<'_>,
    preserve: bool,
) -> Result<()> {
    if !preserve {
        return check_generation(record, donor);
    }
    if !preserve_only(record, source, donor)? {
        return Err("The prepared import still matches the original profile.".into());
    }
    Ok(())
}

fn stage_name(record: &Value) -> Result<&OsStr> {
    let stage_name = record["stagingName"]
        .as_str()
        .ok_or("missing import staging name")?;
    if !stage_name
        .strip_prefix("ifw-import-")
        .is_some_and(|s| !s.is_empty() && s.bytes().all(|c| c.is_ascii_digit() || c == b'-'))
    {
        return Err("Invalid import staging name.".into());
    }
    Ok(OsStr::new(stage_name))
}

pub(super) enum ImportUse<'a> {
    Directory(&'a Path),
    Default(&'a Path),
    Successor(&'a Path),
    Media(&'a [&'a Path]),
}

/// The first import takes the registry lock before it creates a private
/// copy. Its directory can survive a crash before the first claim exists.
pub(super) fn check_unregistered_stage(usage: ImportUse<'_>) -> Result<()> {
    if registry()?.try_exists()? {
        successor::check_stages(None, usage)?;
    }
    Ok(())
}

/// Keep independent profiles away from all known imports.
pub(super) fn reserved_media_paths(usage: ImportUse<'_>) -> Result<Vec<PathBuf>> {
    let record = match registered() {
        Ok(Some(record)) => record,
        Ok(None) => {
            check_unregistered_stage(usage)?;
            return Ok(Vec::new());
        }
        Err(_) => return disconnected_import_paths(usage),
    };
    let mut paths = retained_destinations(&record)?;
    paths.extend(current_import_paths(&record, usage)?);
    Ok(paths)
}

pub(super) fn current_import_paths(record: &Value, usage: ImportUse<'_>) -> Result<Vec<PathBuf>> {
    let mut paths = Vec::new();
    let pending = match successor::Previous::reserved_successor(record) {
        Ok(Some(pending)) => vec![pending],
        // A restore can lose an old fence even when active retains its ID.
        Ok(None) => {
            successor::check_unavailable_fence(record, usage)?;
            Vec::new()
        }
        Err(_) => {
            successor::check_unavailable_fence(record, usage)?;
            successor::Previous::local_exclusions(record, &shipping::installed_package_profile()?)
        }
    };
    // As with an unreadable root, a damaged index cannot identify additional
    // names. Keep the known paths protected and independent profiles usable.
    let indexed = successor::indexed_exclusion(record)
        .ok()
        .flatten()
        .filter(|next| !pending.contains(next));
    for claim in std::iter::once(record)
        .chain(&pending)
        .chain(indexed.as_ref())
    {
        let Ok(destination) = successor::path(claim) else {
            continue;
        };
        paths.push(destination.to_owned());
        if let (Some(parent), Ok(stage)) = (destination.parent(), stage_name(claim)) {
            paths.push(parent.join(stage));
        }
    }
    Ok(paths)
}

const DATABASE_FAMILY: [&str; 4] = [
    "sync-state.db",
    "sync-state.db-wal",
    "sync-state.db-shm",
    "sync-state.db-journal",
];

// Reserve enough room for every sidecar and the longest decimal encoding
// of each file ID. Never write these estimates into a receipt.
fn check_record_capacity(partial: &Value, previous: Option<&successor::Previous>) -> Result<()> {
    let mut bound = partial.clone();
    let id = [u8::MAX; 24];
    let hash = "f".repeat(64);
    bound["destinationId"] = json!(id);
    bound["activeId"] = json!(id);
    bound["sourceGeneration"] = json!(hash);
    bound["stagedDatabase"] = json!({});
    for name in DATABASE_FAMILY {
        bound["stagedDatabase"][name] = json!({"id":id, "sha256":hash});
    }
    encode_record(&bound)?;
    if let Some(previous) = previous {
        previous.retirement_records(&bound)?;
    }
    Ok(())
}

/// Bind the private SQLite files after their first clean close. Only unpublished
/// staging is checked against these bytes; normal activity can change the live database.
fn staged_database(active: &Directory) -> Result<Value> {
    use sha2::{Digest, Sha256};
    let mut files = serde_json::Map::new();
    for name in DATABASE_FAMILY {
        let entry = OsStr::new(name);
        if name != "sync-state.db" && !active.entry_present(entry)? {
            continue;
        }
        let mut file = active.open_single_link_file(entry)?;
        let stamp = file.change_stamp()?;
        let size = file.metadata()?.len();
        let mut hash = Sha256::new();
        let mut reader = (&mut file).take(size);
        let mut buffer = [0; 32 * 1024];
        while reader.limit() != 0 {
            let count = reader.read(&mut buffer)?;
            if count == 0 {
                return Err("The staged database ended before its recorded size.".into());
            }
            hash.update(&buffer[..count]);
        }
        if file.metadata()?.len() != size
            || file.change_stamp()? != stamp
            || !file.is_current_single_link()?
        {
            return Err("The staged database changed while verifying the imported profile.".into());
        }
        files.insert(
            name.into(),
            json!({"id":file.identity().to_bytes(), "sha256": editor::hex(hash.finalize().into())}),
        );
    }
    Ok(Value::Object(files))
}

const IMPORT_CHECKPOINT: &str = "import-mapping-checkpoint-v1.json";

pub(super) struct ImportCheckpoint {
    pub imported: Option<u64>,
    pub startup: u64,
}

// Keep each incomplete first copy outside the set of selectable generations.
// A previous crash may have completed this rename but not the next backup.
fn incomplete_name(directory: &Directory, sequence: u64) -> Result<String> {
    use sha2::{Digest, Sha256};
    let identity = directory.directory_identity()?.to_bytes();
    let digest = editor::hex(Sha256::digest(identity).into());
    Ok(format!("ifw-incomplete-{sequence:016x}-{digest}"))
}

fn unsealed_copy(directory: &Directory) -> bool {
    // Recognize only intermediate inventories from backup publication.
    // hard_link can leave two names before removal of the temporary one.
    // Never open the partial image as a recovery source.
    let Ok(entries) = directory.entries(4) else {
        return false;
    };
    let mut names = Vec::new();
    for entry in &entries {
        let Some(name) = entry.name.to_str() else {
            return false;
        };
        if entry.kind != safe_fs::EntryKind::File {
            return false;
        }
        names.push(name);
    }
    names.sort_unstable();
    let single = |name: &str| directory.observe_child_file(OsStr::new(name)).is_ok();
    let pair = |temporary: &str, published: &str| {
        let temporary = OsStr::new(temporary);
        let published = OsStr::new(published);
        directory.file_identity(temporary).is_ok_and(|id| {
            directory
                .open_linked_pair(temporary, published, 4, id.to_bytes())
                .is_ok()
        })
    };
    match names.as_slice() {
        [] => true,
        ["snapshot.partial"]
        | ["snapshot.partial", "snapshot.partial-journal"]
        | ["snapshot.db"]
        | ["config.yaml", "snapshot.db"]
        | ["config.yaml", "recovery.partial", "snapshot.db"] => names.iter().all(|n| single(n)),
        ["snapshot.db", "snapshot.partial"] => pair("snapshot.partial", "snapshot.db"),
        [
            "config.yaml",
            "recovery.manifest",
            "recovery.partial",
            "snapshot.db",
        ] => {
            single("config.yaml")
                && single("snapshot.db")
                && pair("recovery.partial", "recovery.manifest")
        }
        _ => false,
    }
}

fn preserve_incomplete(profile: &profile::Profile, sequence: u64, copy: Directory) -> Result<()> {
    let backups = &profile.backup_directory;
    let generation = format!("ifw-backup-{sequence:016x}");
    let target = incomplete_name(&copy, sequence)?;
    let source = OsStr::new(&generation);
    let name = OsStr::new(&target);
    if !unsealed_copy(&copy) {
        return Err("The interrupted first backup changed before it could be retained.".into());
    }
    #[cfg(target_os = "linux")]
    backups.publish_staged_directory(source, &copy, name)?;
    #[cfg(windows)]
    {
        let witness = backups.observe_child_directory(source)?;
        if !copy.matches_observation(&witness)? {
            return Err("The interrupted backup directory changed.".into());
        }
        drop(copy);
        backups.rename_child_directory_noreplace(source, name, &witness)?;
    }
    let retained = backups.open_directory(name)?;
    if incomplete_name(&retained, sequence)? != target || !unsealed_copy(&retained) {
        return Err("The retained first backup could not be verified.".into());
    }
    Ok(())
}

/// Reserve the first backup under the transfer and writer leases, before
/// SQLite can change the copied files. A reservation alone proves no row.
/// AlbumCheckpointHistory verifies the actual seal, profile and full row.
pub(super) fn initial_mapping_checkpoint(
    profile: &profile::Profile,
    now: u64,
) -> Result<ImportCheckpoint> {
    let mut ordinary = ImportCheckpoint {
        imported: None,
        startup: super::free_checkpoint(&profile.backup_directory, now)?,
    };
    if profile.config_base == profile.live {
        return Ok(ordinary);
    }
    let root = &profile.root_directory;
    let import = read_record(root, RECEIPT)?;
    let saved = root.entry_present(OsStr::new(IMPORT_CHECKPOINT))?;
    let mut partial = None;
    let backups = &profile.backup_directory;
    let sequence = if saved {
        let record = read_record(root, IMPORT_CHECKPOINT)?;
        if record["profile"] != editor::hex(profile.id)
            || record["donor"] != import["sourceGeneration"]
        {
            return Err(
                "The initial mapping checkpoint does not belong to this imported profile.".into(),
            );
        }
        let sequence = record["sequence"]
            .as_u64()
            .ok_or("Invalid imported mapping checkpoint sequence.")?;
        // A repeated clock tick must not let an unrelated startup or its
        // final checkpoint populate an abandoned reservation.
        ordinary.startup =
            super::free_checkpoint(backups, super::checkpoint_sequence(sequence, now)?)?;
        let generation = format!("ifw-backup-{sequence:016x}");
        let name = OsStr::new(&generation);
        if backups.entry_present(name)? {
            let copy = backups.open_directory(name)?;
            if record["reserved"] != true || !unsealed_copy(&copy) {
                // A sealed generation must still pass the independent reader.
                return Ok(ImportCheckpoint {
                    imported: Some(sequence),
                    startup: ordinary.startup,
                });
            }
            partial = Some(copy);
        }
        if record["reserved"] != true {
            return Ok(ordinary);
        }
        sequence
    } else {
        ordinary.startup
    };
    // Never re-establish provenance from the interrupted snapshot. Require
    // the original staged identities and bytes, and no other backup history.
    if !editor::transaction::only_settings_or_interrupted_backups(backups, |name| {
        saved
            && backups.open_directory(name).is_ok_and(|dir| {
                (partial
                    .as_ref()
                    .is_some_and(|seen| seen.same_directory(&dir).unwrap_or(false))
                    || incomplete_name(&dir, sequence)
                        .is_ok_and(|expected| OsStr::new(&expected) == name))
                    && unsealed_copy(&dir)
            })
    }) {
        return Ok(ordinary);
    }
    let Some(staged) = import.get("stagedDatabase") else {
        return Ok(ordinary);
    };
    if *staged != staged_database(profile.active_directory()?.directory())? {
        return Ok(ordinary);
    }
    if let Some(copy) = partial {
        preserve_incomplete(profile, sequence, copy)?;
    }
    if saved {
        profile::sync_directory(&profile.backups, backups)?;
    }
    if !saved {
        let record = json!({
            "profile": editor::hex(profile.id), "donor": import["sourceGeneration"],
            "sequence": sequence, "reserved": true
        });
        profile::publish_new(root, IMPORT_CHECKPOINT, &encode_record(&record)?)?;
    }
    // A previous run may have stopped between the rename and directory flush.
    profile::sync_directory(profile.live.parent().ok_or("missing profile root")?, root)?;
    Ok(ImportCheckpoint {
        imported: Some(sequence),
        startup: sequence,
    })
}

fn original_database_matches(
    active: &Directory,
    record: &Value,
    donor: &mut LegacyImport<'_>,
) -> Result<bool> {
    let Some((source_id, original)) = donor.standalone_database()? else {
        return Ok(false);
    };
    // These are the only entries the original importer created in a standalone copy.
    // Exclude journals, aliases and unrecognized companions before SQLite can open them.
    let plain = || -> Result<bool> {
        let entries = active.entries(3)?;
        Ok(entries.len() == 3
            && entries.iter().all(|entry| {
                entry.kind == safe_fs::EntryKind::File
                    && matches!(
                        entry.name.to_str(),
                        Some("config.yaml" | "writer.lock" | "sync-state.db")
                    )
            }))
    };
    if !plain()? {
        return Ok(false);
    }
    let copy = staged_database(active)?;
    check_generation(record, donor)?;
    Ok(copy["sync-state.db"]["id"] != json!(source_id.to_bytes())
        && copy["sync-state.db"]["sha256"] == editor::hex(original)
        && plain()?)
}

fn matches_stage(held: &Directory, record: &Value, donor: &mut LegacyImport<'_>) -> Result<bool> {
    if json!(held.directory_identity()?.to_bytes()) != record["destinationId"]
        || read_record(held, RECEIPT)? != *record
        || profile::Profile::signature(held)? != SIGNATURE
    {
        return Ok(false);
    }
    let active = imported_active(held, record)?;
    held.open_directory(OsStr::new("backups"))?;
    let (_, config) = ActiveConfigFile::open(&active, profile::TEXT)?;
    let mut db = active.open_single_link_file(OsStr::new("sync-state.db"))?;
    let mut header = [0; 16];
    db.read_exact(&mut header)?;
    if header != *b"SQLite format 3\0"
        || db.metadata()?.len() < 100
        || !db.is_current_single_link()?
        || record["configSha256"] != editor::hex(config.original_sha256())
    {
        return Ok(false);
    }
    match record.get("stagedDatabase") {
        Some(original) => Ok(*original == staged_database(&active)?),
        None => original_database_matches(&active, record, donor),
    }
}

fn require_stage(
    held: &Directory,
    path: &Path,
    record: &Value,
    donor: &mut LegacyImport<'_>,
) -> Result<()> {
    if matches_stage(held, record, donor).unwrap_or(false) {
        return Ok(());
    }
    if record.get("stagedDatabase").is_none() {
        return Err(format!("This older staged import lacks a database checksum. Its copy could not be verified against the unchanged standalone .NET database. Quit both applications and keep the original .NET profile. Move the unpublished stage at {} and its registration at {} into a private recovery directory, then import the retained original into a new destination.",
            path.display(), registry()?.join(CLAIM).display()).into());
    }
    Err(format!(
        "Restore the original staged profile at {} before finishing the import.",
        path.display()
    )
    .into())
}

fn publish_selected(
    store: &Directory,
    parent: &ConfigDirectory,
    destination: &Path,
    record: &Value,
    donor: &mut LegacyImport<'_>,
    preserve: bool,
) -> Result<()> {
    let directory = parent.directory();
    let stage = stage_name(record)?;
    let name = destination.file_name().ok_or("Missing destination name.")?;
    let witness = directory.observe_child_directory(stage)?;
    let held = directory.open_directory(stage)?;
    if !held.matches_observation(&witness)? {
        return Err("The reserved import directory changed. Keep it for recovery.".into());
    }
    require_stage(&held, &parent.logical_path().join(stage), record, donor)?;
    if preserve {
        successor::keep_stage(&held, &parent.logical_path().join(stage), record)?;
    } else if successor::preserved(&imported_active(&held, record)?, record)? {
        return Err(
            "Keep the reserved copy and review the current profile before importing.".into(),
        );
    }
    if record.get("previousSelection").is_none() {
        if !store.entry_present(OsStr::new(FIRST_IMPORT))? {
            profile::publish_new(store, FIRST_IMPORT, &encode_record(record)?)?;
        }
        profile::sync_directory(&registry()?, store)?;
        if read_record(store, FIRST_IMPORT)? != *record || read_record(store, CLAIM)? != *record {
            return Err("The initial registration changed before publication.".into());
        }
    }
    #[cfg(target_os = "linux")]
    directory.publish_staged_directory(stage, &held, name)?;
    #[cfg(windows)]
    {
        drop(held);
        directory.rename_child_directory_noreplace(stage, name, &witness)?;
        profile::sync_directory(parent.logical_path(), directory)?;
    }
    if !Directory::open_root(destination)?.matches_observation(&witness)? {
        return Err("The imported profile changed before admission.".into());
    }
    Ok(())
}

pub(super) fn import(
    selected: &Path,
    destination: &Path,
    expected_offer: Option<&str>,
) -> Result<Value> {
    import_checked(
        selected,
        destination,
        expected_offer,
        ImportOrigin::Ordinary,
    )
}

pub(super) fn preserve_interrupted(
    selected: &Path,
    destination: &Path,
    expected_offer: &str,
) -> Result<Value> {
    import_checked(
        selected,
        destination,
        Some(expected_offer),
        ImportOrigin::PreserveInterrupted,
    )
}

enum ImportOrigin<'a> {
    Ordinary,
    PreserveInterrupted,
    #[cfg_attr(not(all(windows, target_arch = "x86_64")), allow(dead_code))]
    Service {
        proof: Option<&'a service_copy::Provenance>,
        check_default: &'a dyn Fn() -> Result<()>,
    },
}

// The service importer admits only the default under the Windows known folder.
// A later portable launch can have a different LOCALAPPDATA environment value.
fn service_default_path(installed_profile: &Path) -> PathBuf {
    installed_profile.with_file_name("immich-folder-watch-prototype")
}

fn check_media_and_log_paths(
    runtime: &ifw_persistence::config_yaml::RuntimeConfig,
    check: impl Fn(&Path) -> Result<()>,
) -> Result<()> {
    let settings = runtime.settings();
    for folder in &settings.watch.sources {
        if !folder.path.is_empty() {
            check(Path::new(&folder.path))?;
        }
    }
    let log_directory = &settings.logging.log_directory;
    if settings.worker_log_target() == "file" && !log_directory.is_empty() {
        check(Path::new(log_directory))?;
    }
    Ok(())
}

fn import_checked(
    selected: &Path,
    destination: &Path,
    expected_offer: Option<&str>,
    origin: ImportOrigin<'_>,
) -> Result<Value> {
    let shipping = shipping::installed_package_profile()?;
    let source = ConfigDirectory::open(&shipping)?;
    if !source
        .directory()
        .same_directory(&Directory::open_root(&std::path::absolute(selected)?)?)?
    {
        return Err(
            "Select the data directory of the current user's installed MSI or Flatpak.".into(),
        );
    }
    let admission = Admission::acquire(&source)?;
    #[cfg(target_os = "linux")]
    if let Err(error) = admission.guard.prevent_reentry() {
        if error.kind() == std::io::ErrorKind::WouldBlock {
            return Err("The original settings are in use. Stop monitoring and close both applications before repeating the import.".into());
        }
        return Err(error.into());
    }
    let mut donor = admission.donor(&source)?;
    let destination = std::path::absolute(destination)?;
    shipping::require_separate_shipping(&destination)?;
    let name = destination
        .file_name()
        .ok_or("Select a new profile directory.")?;
    let parent_path = destination
        .parent()
        .ok_or("Select a new profile directory.")?;
    let store_path = registry()?;
    shipping::require_disjoint(&destination, &store_path)?;
    let runtime = donor.runtime_at(&shipping)?;
    let registration = read_registration()?;
    if registration.is_none() && successor::reserved_destination(name) {
        return Err(
            "Choose a different profile name. This name is reserved for an interrupted import."
                .into(),
        );
    }
    if matches!(origin, ImportOrigin::Service { .. })
        || registration
            .as_ref()
            .is_some_and(|entry| entry.from_service)
    {
        let default = service_default_path(&shipping);
        shipping::require_disjoint(&default, &destination)?;
        check_media_and_log_paths(&runtime, |path| shipping::require_disjoint(&default, path))?;
    }
    if !runtime.settings().watch.sources.is_empty()
        && !source
            .directory()
            .entry_present(OsStr::new("sync-state.db"))?
    {
        let ImportOrigin::Service {
            proof: Some(proof), ..
        } = origin
        else {
            return Err("The configured profile has no synchronization database. Restore its database before switching.".into());
        };
        proof.check(&source, donor.settings().original_sha256())?;
    }
    // Reject a source that would prevent the ordinary watcher from opening
    // this selection before staging data or reserving its registry entry.
    shipping::check_media_sources(
        &shipping::media_paths(&runtime),
        &destination,
        vec![shipping.clone(), store_path.clone()],
    )?;
    let before = registration.as_ref().map(|entry| &entry.current);
    let preserve = matches!(origin, ImportOrigin::PreserveInterrupted);
    if preserve && (before.is_none() || expected_offer.is_none()) {
        return Err("Review the interrupted import before keeping its copy.".into());
    }
    if matches!(origin, ImportOrigin::Service { .. })
        && before.is_some_and(|r| r["serviceMigration"] != true)
    {
        return Err("An independent profile is already registered.".into());
    }
    let confirmed_parent = if let Some(expected) = expected_offer {
        let parent = offer::verify(expected, &source, &destination, &donor, before, preserve)?;
        if before.is_none() && std::fs::symlink_metadata(&destination).is_ok() {
            return Err(
                "Choose a destination that does not yet exist. Existing profiles are preserved."
                    .into(),
            );
        }
        Some(parent)
    } else {
        None
    };
    let store_parent = store_path.parent().ok_or("Missing user data directory.")?;
    #[cfg(target_os = "linux")]
    {
        // Both explicit and confirmed imports need the standard registry,
        // even on a fresh account with a separate XDG data directory.
        linux::trusted_directory(&shipping)?;
        let (_, missing) = profile::resolve_source(store_parent)?;
        linux::trusted_directory(
            store_parent
                .ancestors()
                .nth(missing.components().count())
                .ok_or("Missing import registry ancestor.")?,
        )?;
    }
    let store_base = shipping::open_separate(store_parent)?;
    #[cfg(target_os = "linux")]
    {
        linux::trusted_directory(store_parent)?;
        profile::sync_ancestors(&store_base)?;
    }
    let store_name = store_path
        .file_name()
        .ok_or("Missing import registry name.")?;
    if !store_base.directory().entry_present(store_name)? {
        match store_base
            .directory()
            .create_private_directory_new(store_name)
        {
            Ok(_) => (),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => (),
            Err(e) => return Err(e.into()),
        }
    }
    let lease = PrivateProfileWriter::acquire(&store_path)?;
    let store = lease.directory();
    if !store.same_directory(&store_base.directory().open_directory(store_name)?)? {
        return Err("The import registry changed before handover.".into());
    }
    // The registry can be on a different filesystem from the writable copy.
    // An existing name can also belong to a previous, interrupted creation.
    profile::sync_directory(store_parent, store_base.directory())?;
    // Missing components belong to the approved destination. Create them only
    // after checking the registry, retained trees and any earlier writer.
    let open_parent = || -> Result<ConfigDirectory> {
        let parent = match &confirmed_parent {
            Some(confirmed) => confirmed.open(parent_path)?,
            None => ConfigDirectory::open(parent_path)?,
        };
        #[cfg(target_os = "linux")]
        {
            linux::trusted_directory(parent_path)?;
            profile::sync_ancestors(&parent)?;
        }
        Ok(parent)
    };
    let claim = successor::registration(store)?;
    if claim != registration {
        return Err(
            "The registered import changed. Review the current paths before importing.".into(),
        );
    }
    let former = if let Some(record) = claim.map(|entry| entry.current) {
        if record["destination"] == json!(destination) {
            check_stage_action(&record, &source, &donor, preserve)?;
            profile::sync_directory(&store_path, store)?;
            let parent = open_parent()?;
            if !parent.directory().entry_present(name)? {
                let _first_transfer = record
                    .get("previousSelection")
                    .is_none()
                    .then(|| store.try_lock_file(OsStr::new(TRANSFERS)))
                    .transpose()?;
                admission.recheck()?;
                donor.recheck()?;
                lease.check_current()?;
                publish_selected(store, &parent, &destination, &record, &mut donor, preserve)?;
                if preserve {
                    return Ok(json!({"preservedDestination":destination}));
                }
            } else if preserve {
                return Err(
                    "The destination is already occupied. Review the current paths.".into(),
                );
            }
            check_imported(&ConfigDirectory::open(&destination)?, None)?;
            return Ok(json!({"importedProfile": record, "alreadyImported":true}));
        }
        if expected_offer.is_none() {
            return Err("An installed-profile handover already exists for this user. Open its original destination.".into());
        }
        let former = successor::Previous::open(&record, &shipping)?;
        if former.ordinary_reopen(&donor)? {
            return Err("An installed-profile handover already exists for this user. Open its original destination.".into());
        }
        former.require_disjoint(&destination)?;
        check_media_and_log_paths(&runtime, |path| former.require_disjoint(path))?;
        let lock = former.reserve()?;
        offer::verify(
            expected_offer.expect("confirmed successor"),
            &source,
            &destination,
            &donor,
            Some(&record),
            preserve,
        )?;
        if let Some(next) = former.pending_switch()? {
            check_stage_action(&next, &source, &donor, preserve)?;
            if next["destination"] != json!(destination) {
                return Err(
                    "The staged successor destination changed. Restore it before switching.".into(),
                );
            }
            let parent = open_parent()?;
            if parent.directory().entry_present(name)? {
                return Err(
                    "The staged successor destination changed. Restore it before switching.".into(),
                );
            }
            let stage = parent.directory().open_directory(stage_name(&next)?)?;
            require_stage(
                &stage,
                &parent_path.join(stage_name(&next)?),
                &next,
                &mut donor,
            )?;
            if preserve {
                successor::keep_stage(&stage, &parent_path.join(stage_name(&next)?), &next)?;
            } else if successor::preserved(&imported_active(&stage, &next)?, &next)? {
                return Err(
                    "Keep the reserved copy and review the current profile before importing."
                        .into(),
                );
            }
            drop(stage);
            donor.recheck()?;
            admission.recheck()?;
            lease.check_current()?;
            let index = successor::PendingIndex::prepare(store, &store_path)?;
            former.commit(&lock, &index, &next)?;
            profile::sync_directory(&store_path, store)?;
            publish_selected(store, &parent, &destination, &next, &mut donor, preserve)?;
            if preserve {
                return Ok(json!({"preservedDestination":destination}));
            }
            return Ok(json!({"importedProfile": next, "alreadyImported":false}));
        }
        if preserve {
            return Err("The interrupted successor is no longer reserved.".into());
        }
        let index = successor::PendingIndex::prepare(store, &store_path)?;
        Some((former, lock, index))
    } else {
        None
    };
    let parent = open_parent()?;
    if former.is_none() {
        successor::check_stages(None, ImportUse::Successor(&destination))?;
    }
    if parent.directory().entry_present(name)? {
        return Err(
            "Choose a destination that does not yet exist. Existing profiles are preserved.".into(),
        );
    }
    // Take the transfer lease before creating any first stage. A live
    // writer outside this data home must also exclude a competing import.
    let _first_transfer = former
        .is_none()
        .then(|| store.try_lock_file(OsStr::new(TRANSFERS)))
        .transpose()?;
    // The marker is assembled inside a private staging directory. Its final name
    // becomes visible atomically. Only the matching durable claim admits a writer.
    let nonce = super::now()?.ticks();
    let stage_name = format!("ifw-import-{}-{nonce}", std::process::id());
    let stage_name = OsStr::new(&stage_name);
    let stage_path = parent_path.join(stage_name);
    // Check paths and history before creating a private copy. Native IDs and
    // the SQLite family only become known once the copy exists.
    let mut record = json!({
        "version":1, "source":shipping, "sourceId":source.directory().directory_identity()?.to_bytes(),
        "destination":destination,
        "configSha256":editor::hex(donor.settings().original_sha256()),
        "stagingName":stage_name.to_str().ok_or("invalid staging name")?,
        "watchFolders":runtime.settings().watch.sources.len(),
    });
    if matches!(origin, ImportOrigin::Service { .. }) {
        record["serviceMigration"] = json!(true);
    }
    if let Some((former, _, _)) = &former {
        former.annotate(&mut record)?;
    }
    check_record_capacity(&record, former.as_ref().map(|(previous, _, _)| previous))?;
    let stage = parent
        .directory()
        .create_private_directory_new(stage_name)?;
    let witness = parent.directory().observe_child_directory(stage_name)?;
    if !stage.matches_observation(&witness)? {
        return Err("The import staging directory changed.".into());
    }
    let active = stage.create_private_directory_new(OsStr::new("active"))?;
    let backups = stage.create_private_directory_new(OsStr::new("backups"))?;
    let live_path = stage_path.join("active");
    let writer = PrivateProfileWriter::acquire(&live_path)?;
    if !active.same_directory(writer.directory())? {
        return Err("The import staging directory changed.".into());
    }
    donor.copy_to(&writer, &live_path)?;
    record["destinationId"] = json!(stage.directory_identity()?.to_bytes());
    record["activeId"] = json!(active.directory_identity()?.to_bytes());
    record["stagedDatabase"] = staged_database(&active)?;
    record["sourceGeneration"] = json!(editor::hex(donor.source_generation()?));
    let bytes = encode_record(&record)?;
    if let Some((former, _, _)) = &former {
        former.retirement_records(&record)?;
    }
    profile::publish_new(&stage, RECEIPT, &bytes)?;
    profile::publish_new(&stage, MARKER, SIGNATURE)?;
    profile::sync_directory(&live_path, &active)?;
    profile::sync_directory(&stage_path.join("backups"), &backups)?;
    profile::sync_directory(&stage_path, &stage)?;
    drop((writer, active, backups, stage));
    donor.recheck()?;
    if let ImportOrigin::Service {
        proof: Some(proof), ..
    } = origin
    {
        proof.check(&source, donor.settings().original_sha256())?;
    }
    admission.recheck()?;
    lease.check_current()?;
    if !source
        .directory()
        .same_directory(&Directory::open_root(&shipping)?)?
        || !parent
            .directory()
            .same_directory(&Directory::open_root(parent_path)?)?
    {
        return Err("The selected profile location changed before handover.".into());
    }
    // First make the private stage and its parent entry durable. The claim
    // names its original identity so an interrupted rename can be retried.
    profile::sync_directory(parent_path, parent.directory())?;
    if let ImportOrigin::Service { check_default, .. } = origin {
        check_default()?;
    }
    if let Some((former, lock, index)) = &former {
        former.commit(lock, index, &record)?;
    } else {
        profile::publish_new(store, CLAIM, &bytes)?;
    }
    profile::sync_directory(&store_path, store)?;
    publish_selected(store, &parent, &destination, &record, &mut donor, false)?;
    Ok(json!({"importedProfile":record, "alreadyImported":false}))
}

#[cfg(test)]
mod tests {
    use super::*;
    use ifw_persistence::pre_migration::create_fresh_database;
    use std::{
        fs,
        io::{Seek, SeekFrom, Write},
    };

    #[test]
    fn interrupted_publication_requires_exactly_two_names_of_the_same_object() {
        let home = std::env::temp_dir().join(format!("ifw-unsealed-links-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let root = Directory::open_root(&home).unwrap();
        for (temporary, published) in [
            ("snapshot.partial", "snapshot.db"),
            ("recovery.partial", "recovery.manifest"),
        ] {
            let folder = root
                .create_private_directory_new(OsStr::new(temporary))
                .unwrap();
            let base = home.join(temporary);
            // The snapshot publisher writes directly inside the new generation.
            // Avoid adding an unrelated safe-fs download staging directory.
            let write = |name: &str, data: &[u8]| {
                folder
                    .create_private_file_noreplace(OsStr::new(name))
                    .unwrap()
                    .write_all(data)
                    .unwrap();
            };
            if published == "recovery.manifest" {
                write("snapshot.db", b"database");
                write("config.yaml", b"config");
            }
            write(temporary, b"copy");
            write(published, b"copy");
            assert!(!unsealed_copy(&folder));
            fs::remove_file(base.join(published)).unwrap();
            fs::hard_link(base.join(temporary), base.join(published)).unwrap();
            assert!(unsealed_copy(&folder));
            fs::hard_link(base.join(temporary), home.join(published)).unwrap();
            assert!(!unsealed_copy(&folder));
            fs::remove_file(home.join(published)).unwrap();
            assert!(unsealed_copy(&folder));
            write("unexpected", b"extra");
            assert!(!unsealed_copy(&folder));
        }
        drop(root);
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn only_a_private_unsealed_copy_can_be_set_aside() {
        let home = std::env::temp_dir().join(format!("ifw-unsealed-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let root = Directory::open_root(&home).unwrap();
        let first = root
            .create_private_directory_new(OsStr::new("first"))
            .unwrap();
        let second = root
            .create_private_directory_new(OsStr::new("second"))
            .unwrap();
        let name = incomplete_name(&first, 7).unwrap();
        assert_ne!(name, incomplete_name(&second, 7).unwrap());
        assert_ne!(name, incomplete_name(&first, 8).unwrap());
        assert!(unsealed_copy(&first));
        profile::publish_new(&first, "snapshot.db", b"interrupted").unwrap();
        assert!(unsealed_copy(&first));
        profile::publish_new(&first, "config.yaml", b"copy").unwrap();
        assert!(unsealed_copy(&first));
        profile::publish_new(&first, "recovery.manifest", b"sealed").unwrap();
        assert!(!unsealed_copy(&first));
        profile::publish_new(&second, "unexpected", b"unknown").unwrap();
        assert!(!unsealed_copy(&second));
        drop((first, second, root));
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn import_history_leaves_room_for_the_entire_database_family_before_copying() {
        let path = "あ".repeat(340);
        let mut partial = json!({"destination":"album", "retainedDestinations":vec![&path; 63]});
        assert!(encode_record(&partial).is_ok());
        assert!(check_record_capacity(&partial, None).is_err());
        partial["retainedDestinations"] = json!([path]);
        let original = partial.clone();
        check_record_capacity(&partial, None).unwrap();
        assert_eq!(partial, original);
    }

    #[test]
    fn receipt_size_is_measured_after_utf8_and_json_escaping() {
        let mut record = json!({"destination":"C:\\写真\\あ", "retainedDestinations":[]});
        let overhead = encode_record(&record).unwrap().len();
        let path = "a".repeat(RECORD_LIMIT - overhead - 2);
        record["retainedDestinations"] = json!([path]);
        let encoded = encode_record(&record).unwrap();
        assert_eq!(encoded.len(), RECORD_LIMIT);
        assert_eq!(serde_json::from_slice::<Value>(&encoded).unwrap(), record);
        record["retainedDestinations"][0] = json!(format!("{path}x"));
        assert!(encode_record(&record).is_err());
        record["destination"] = json!("あ".repeat(RECORD_LIMIT / 3));
        record["retainedDestinations"] = json!([]);
        assert!(encode_record(&record).is_err());
    }

    #[test]
    fn imported_active_rejects_replacement_but_reopens_the_original_and_legacy_receipts() {
        let home = std::env::temp_dir().join(format!("ifw-active-import-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let root = Directory::open_root(&home).unwrap();
        let create = || {
            root.create_private_directory_new(OsStr::new("active"))
                .unwrap()
        };
        let active = create();
        let record = json!({"activeId":active.directory_identity().unwrap().to_bytes()});
        assert!(
            imported_active(&root, &record)
                .unwrap()
                .same_directory(&active)
                .unwrap()
        );
        assert!(imported_active(&root, &json!({"activeId":null})).is_err());
        drop(active);
        let live = home.join("active");
        let parked = home.join("parked");
        fs::rename(&live, &parked).unwrap();
        drop(create());
        assert!(imported_active(&root, &record).is_err());
        fs::remove_dir(&live).unwrap();
        fs::rename(&parked, &live).unwrap();
        assert!(imported_active(&root, &record).is_ok());
        assert!(imported_active(&root, &json!({"version":1})).is_ok());
        drop(root);
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn preflight_resolves_relative_sources_against_the_donor_before_registration() {
        let home = std::env::temp_dir().join(format!("ifw-import-media-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let shipping = home.join("shipping");
        profile::private_dir(&shipping).unwrap();
        let source = ConfigDirectory::open(&shipping).unwrap();
        let destination = home.join("next");
        let check = |path: &str| {
            let config = json!({"watch": {"sources": [{"path": path, "syncMode": "uploadAll"}]}});
            fs::write(
                shipping.join("config.yaml"),
                serde_json::to_vec(&config).unwrap(),
            )
            .unwrap();
            let donor = LegacyImport::open(&source, profile::TEXT).unwrap();
            let runtime = donor.runtime_at(&shipping).unwrap();
            shipping::check_media_sources(
                &shipping::media_paths(&runtime),
                &destination,
                vec![shipping.clone()],
            )
        };
        assert!(check(".").is_err());
        assert!(check("../next/backups").is_err());
        assert!(check("..").is_err());
        check("../next-photos").unwrap();
        check("").unwrap();
        assert!(!destination.exists() && !home.join("next-photos").exists());
        drop(source);
        fs::remove_dir_all(&home).unwrap();
    }

    #[test]
    fn service_media_and_active_file_log_must_stay_outside_the_independent_profile() {
        let home = std::env::temp_dir().join(format!("ifw-service-paths-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let default = service_default_path(&home.join("Immich Folder Watch"));
        profile::private_dir(&default).unwrap();
        let inside = default.join("backups");
        let outside = home.join("media");
        let check = |folder: &Path, log: &Path, target: &str| {
            let yaml = serde_json::to_vec(&json!({
                "watch": {"sources": [{"path": folder, "mode": "syncBidirectional"}]},
                "logging": {"target": target, "logDirectory": log}
            }))
            .unwrap();
            let runtime = ifw_persistence::config_yaml::decode_with_profile(&yaml, profile::TEXT)
                .unwrap()
                .into_editable()
                .unwrap()
                .runtime_settings(&home)
                .unwrap();
            check_media_and_log_paths(&runtime, |path| shipping::require_disjoint(&default, path))
        };
        assert!(check(&inside, &outside, "file").is_err());
        assert!(check(&home, &outside, "file").is_err());
        assert!(check(&outside, &inside, "file").is_err());
        check(&outside, &outside, "file").unwrap();
        check(&outside, &inside, "eventLog").unwrap();
        assert!(!inside.exists() && !outside.exists());
        fs::remove_dir(&default).unwrap();
        fs::remove_dir(&home).unwrap();
    }

    #[test]
    fn preservation_requires_a_changed_donor_and_a_bound_successor() {
        let home = std::env::temp_dir().join(format!("ifw-keep-stage-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        fs::write(home.join("config.yaml"), b"logging: {target: file}\n").unwrap();
        let source = ConfigDirectory::open(&home).unwrap();
        let donor = LegacyImport::open(&source, profile::TEXT).unwrap();
        let mut record = json!({
            "source":source.logical_path(),
            "sourceId":source.directory().directory_identity().unwrap().to_bytes(),
            "sourceGeneration":editor::hex(donor.source_generation().unwrap()),
            "previousDestination":home.with_file_name("previous"),
            "previousSelection":"a".repeat(64),
            "stagedDatabase":{"sync-state.db":{"sha256":"b".repeat(64)}}
        });
        check_stage_action(&record, &source, &donor, false).unwrap();
        assert!(check_stage_action(&record, &source, &donor, true).is_err());
        record["sourceGeneration"] = json!("c".repeat(64));
        check_stage_action(&record, &source, &donor, true).unwrap();
        assert!(check_stage_action(&record, &source, &donor, false).is_err());
        assert!(check_generation(&record, &donor).is_err());
        for field in [
            "source",
            "sourceId",
            "previousDestination",
            "previousSelection",
            "stagedDatabase",
        ] {
            let mut incomplete = record.clone();
            incomplete.as_object_mut().unwrap().remove(field);
            assert!(
                check_stage_action(&incomplete, &source, &donor, true).is_err(),
                "{field}"
            );
        }
        drop(donor);
        drop(source);
        fs::remove_dir_all(&home).unwrap();
    }

    #[test]
    fn first_stage_preservation_requires_both_identities_and_no_predecessor_or_service() {
        let record = json!({
            "version":1, "destinationId":[1], "activeId":[2],
            "stagedDatabase":{"sync-state.db":{"sha256":"a".repeat(64)}}
        });
        assert!(preservable_import(&record));
        for field in ["version", "destinationId", "activeId", "stagedDatabase"] {
            let mut incomplete = record.clone();
            incomplete.as_object_mut().unwrap().remove(field);
            assert!(!preservable_import(&incomplete), "{field}");
        }
        for field in [
            "previousSelection",
            "previousDestination",
            "retainedDestinations",
            "serviceMigration",
        ] {
            let mut other = record.clone();
            other[field] = json!(true);
            assert!(!preservable_import(&other), "{field}");
        }
    }

    #[test]
    fn unpublished_older_receipt_requires_the_original_standalone_database_bytes() {
        let home = std::env::temp_dir().join(format!("ifw-legacy-stage-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let source_path = home.join("source");
        profile::private_dir(&source_path).unwrap();
        let config = b"logging: {target: file}\n";
        fs::write(source_path.join("config.yaml"), config).unwrap();
        {
            let writer = PrivateProfileWriter::acquire(&source_path).unwrap();
            create_fresh_database(&writer, &source_path).unwrap();
        }
        let source = ConfigDirectory::open(&source_path).unwrap();
        let mut donor = LegacyImport::open(&source, profile::TEXT).unwrap();
        let stage = home.join("ifw-import-1234");
        let active = stage.join("active");
        fs::create_dir_all(&active).unwrap();
        fs::create_dir(stage.join("backups")).unwrap();
        fs::write(active.join("config.yaml"), config).unwrap();
        fs::write(active.join("writer.lock"), b"").unwrap();
        let database = active.join("sync-state.db");
        fs::copy(source_path.join("sync-state.db"), &database).unwrap();
        let held = Directory::open_root(&stage).unwrap();
        let record = json!({
            "version":1, "destinationId":held.directory_identity().unwrap().to_bytes(),
            "configSha256":editor::hex(donor.settings().original_sha256()),
            "sourceGeneration":editor::hex(donor.source_generation().unwrap())
        });
        fs::write(stage.join(RECEIPT), serde_json::to_vec(&record).unwrap()).unwrap();
        fs::write(stage.join(MARKER), SIGNATURE).unwrap();
        assert!(matches_stage(&held, &record, &mut donor).unwrap());
        // A different SQLite application ID retains a valid header and file identity.
        let mut file = fs::OpenOptions::new().write(true).open(&database).unwrap();
        file.seek(SeekFrom::Start(68)).unwrap();
        file.write_all(&[1, 2, 3, 4]).unwrap();
        drop(file);
        assert!(require_stage(&held, &stage, &record, &mut donor).is_err());
        assert_eq!(&fs::read(&database).unwrap()[68..72], &[1, 2, 3, 4]);
        fs::copy(source_path.join("sync-state.db"), &database).unwrap();
        fs::write(active.join("sync-state.db-wal"), b"extra staged WAL").unwrap();
        assert!(require_stage(&held, &stage, &record, &mut donor).is_err());
        drop((donor, held));
        for suffix in ["-wal", "-shm"] {
            fs::write(
                source_path.join(format!("sync-state.db{suffix}")),
                [0u8; 96],
            )
            .unwrap();
        }
        let mut with_wal = LegacyImport::open(&source, profile::TEXT).unwrap();
        assert!(with_wal.standalone_database().unwrap().is_none());
        drop(with_wal);
        drop(source);
        fs::remove_dir_all(&home).unwrap();
    }
}
