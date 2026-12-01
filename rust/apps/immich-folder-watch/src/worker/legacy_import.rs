//! Cut over a retired MSI or Flatpak profile to one private writable desktop profile.
#[cfg(target_os = "linux")]
mod linux;
pub(super) mod offer;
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
const RECEIPT: &str = "legacy-import.json";

fn retired() -> Result<()> {
    #[cfg(target_os = "linux")]
    linux::require_retired()?;
    #[cfg(windows)]
    windows::require_retired()?;
    Ok(())
}

pub(super) fn registry() -> Result<PathBuf> {
    #[cfg(windows)]
    let base = shipping::installed_package_profile()?
        .parent()
        .ok_or("Missing user data directory.")?
        .to_owned();
    #[cfg(target_os = "linux")]
    let base = std::env::home_dir()
        .ok_or("Missing user home directory.")?
        .join(".local/share");
    Ok(base.join("immich-folder-watch-imports"))
}

fn read_record(directory: &Directory, name: &str) -> Result<Value> {
    let mut file = directory.open_single_link_file(OsStr::new(name))?;
    let mut bytes = Vec::new();
    (&mut file).take(65537).read_to_end(&mut bytes)?;
    if bytes.len() > 65536 || !file.is_current_single_link()? {
        return Err("The import receipt changed or exceeds its size limit.".into());
    }
    Ok(serde_json::from_slice(&bytes)?)
}

/// Looking up an import never reserves its registry or finishes a staged import.
pub(super) fn registered() -> Result<Option<Value>> {
    let path = registry()?;
    match std::fs::symlink_metadata(&path) {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        result => {
            result?;
        }
    }
    let directory = Directory::open_root(&path)?;
    if !directory.entry_present(OsStr::new(CLAIM))? {
        return Ok(None);
    }
    Ok(Some(read_record(&directory, CLAIM)?))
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
pub(super) fn check_imported(root: &ConfigDirectory, expected: Option<&Value>) -> Result<PathBuf> {
    #[cfg(target_os = "linux")]
    for path in [
        root.logical_path(),
        &registry()?,
        &shipping::installed_package_profile()?,
    ] {
        linux::trusted_directory(path)?;
    }
    let record = read_record(root.directory(), RECEIPT)?;
    let registry = ConfigDirectory::open(&registry()?)?;
    let claimed = read_record(registry.directory(), CLAIM)?;
    let destination = Path::new(
        record["destination"]
            .as_str()
            .ok_or("invalid import destination")?,
    );
    let source = shipping::installed_package_profile()?;
    let parent_path = destination.parent().ok_or("Missing import parent.")?;
    let name = destination.file_name().ok_or("Missing import name.")?;
    let parent = ConfigDirectory::open(parent_path)?;
    if claimed != record
        || expected.is_some_and(|earlier| earlier != &record)
        || record["version"] != 1
        || record["source"] != json!(source)
        || record["destinationId"] != json!(root.directory().directory_identity()?.to_bytes())
        || !root
            .directory()
            .same_directory(&parent.directory().open_directory(name)?)?
    {
        return Err("The selected directory does not own this installed-profile handover.".into());
    }
    retired()?;
    let selected = ConfigDirectory::open(&source)?;
    let donor = LegacyImport::open(&selected, profile::TEXT)?;
    check_generation(&record, &donor)?;
    // A previous importer may have exited after the rename and before flushing
    // its parent. The ordinary editor can be the first process to see that name.
    profile::sync_directory(parent_path, parent.directory())?;
    Ok(source)
}

fn check_generation(record: &Value, donor: &LegacyImport<'_>) -> Result<()> {
    if record["sourceGeneration"] != editor::hex(donor.source_generation()?) {
        return Err("The .NET profile changed since handover. Reconcile its newer state before resuming the imported profile.".into());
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

/// Bind the private SQLite files after their first clean close. Only unpublished
/// staging is checked against these bytes; normal activity can change the live database.
fn staged_database(active: &Directory) -> Result<Value> {
    use sha2::{Digest, Sha256};
    let mut files = serde_json::Map::new();
    for name in [
        "sync-state.db",
        "sync-state.db-wal",
        "sync-state.db-shm",
        "sync-state.db-journal",
    ] {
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

fn matches_stage(held: &Directory, record: &Value) -> Result<bool> {
    if json!(held.directory_identity()?.to_bytes()) != record["destinationId"]
        || read_record(held, RECEIPT)? != *record
        || profile::Profile::signature(held)? != SIGNATURE
    {
        return Ok(false);
    }
    let active = held.open_directory(OsStr::new("active"))?;
    held.open_directory(OsStr::new("backups"))?;
    let (_, config) = ActiveConfigFile::open(&active, profile::TEXT)?;
    let mut db = active.open_single_link_file(OsStr::new("sync-state.db"))?;
    let mut header = [0; 16];
    db.read_exact(&mut header)?;
    Ok(header == *b"SQLite format 3\0"
        && db.metadata()?.len() >= 100
        && db.is_current_single_link()?
        && record["configSha256"] == editor::hex(config.original_sha256())
        && match record.get("stagedDatabase") {
            Some(original) => *original == staged_database(&active)?,
            None => true,
        })
}

fn publish_selected(parent: &ConfigDirectory, destination: &Path, record: &Value) -> Result<()> {
    let directory = parent.directory();
    let stage = stage_name(record)?;
    let name = destination.file_name().ok_or("Missing destination name.")?;
    let witness = directory.observe_child_directory(stage)?;
    let held = directory.open_directory(stage)?;
    if !held.matches_observation(&witness)? || !matches_stage(&held, record)? {
        return Err("The reserved import directory changed. Keep it for recovery.".into());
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
    retired()?;
    let mut donor = LegacyImport::open(&source, profile::TEXT)?;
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
    if !runtime.settings().watch.sources.is_empty()
        && !source
            .directory()
            .entry_present(OsStr::new("sync-state.db"))?
    {
        return Err("The configured profile has no synchronization database. Restore its database before switching.".into());
    }
    for folder in &runtime.settings().watch.sources {
        if folder.path.is_empty() {
            continue;
        }
        let folder = Path::new(&folder.path);
        for private in [&destination, &shipping, &store_path] {
            shipping::require_disjoint(private, folder)?;
        }
    }
    let (offer_claim, confirmed_parent) = if let Some(expected) = expected_offer {
        let claim = registered()?;
        let parent = offer::verify(expected, &source, &destination, &donor, claim.as_ref())?;
        if claim.is_none() && std::fs::symlink_metadata(&destination).is_ok() {
            return Err(
                "Choose a destination that does not yet exist. Existing profiles are preserved."
                    .into(),
            );
        }
        (Some(claim), Some(parent.open(parent_path)?))
    } else {
        (None, None)
    };
    let store_parent = store_path.parent().ok_or("Missing user data directory.")?;
    if expected_offer.is_some() {
        // The standard data directories may be absent on a fresh user account.
        #[cfg(target_os = "linux")]
        {
            let (_, missing) = profile::resolve_source(store_parent)?;
            linux::trusted_directory(
                store_parent
                    .ancestors()
                    .nth(missing.components().count())
                    .ok_or("Missing import registry ancestor.")?,
            )?;
        }
        shipping::open_separate(store_parent)?;
    }
    #[cfg(target_os = "linux")]
    for path in [parent_path, store_parent, &shipping] {
        linux::trusted_directory(path)?;
    }
    let store_base = shipping::open_separate(store_parent)?;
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
    let parent = match confirmed_parent {
        Some(parent) => parent,
        None => ConfigDirectory::open(parent_path)?,
    };
    let claim = if store.entry_present(OsStr::new(CLAIM))? {
        Some(read_record(store, CLAIM)?)
    } else {
        None
    };
    if offer_claim
        .as_ref()
        .is_some_and(|earlier| earlier != &claim)
    {
        return Err(
            "The registered import changed. Review the current paths before importing.".into(),
        );
    }
    if let Some(record) = claim {
        if record["destination"] != json!(destination) {
            return Err("An installed-profile handover already exists for this user. Open its original destination.".into());
        }
        check_generation(&record, &donor)?;
        profile::sync_directory(&store_path, store)?;
        if !parent.directory().entry_present(name)? {
            // Recover loss of the importing process after its durable reservation.
            publish_selected(&parent, &destination, &record)?;
        }
        check_imported(&ConfigDirectory::open(&destination)?, None)?;
        return Ok(json!({"importedProfile": record, "alreadyImported":true}));
    }
    if parent.directory().entry_present(name)? {
        return Err(
            "Choose a destination that does not yet exist. Existing profiles are preserved.".into(),
        );
    }
    // The marker is assembled inside a private staging directory. Its final name
    // becomes visible atomically. Only the matching durable claim admits a writer.
    let nonce = super::now()?.ticks();
    let stage_name = format!("ifw-import-{}-{nonce}", std::process::id());
    let stage_name = OsStr::new(&stage_name);
    let stage_path = parent_path.join(stage_name);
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
    let record = json!({
        "version":1, "source":shipping, "sourceId":source.directory().directory_identity()?.to_bytes(),
        "destination":destination, "destinationId":stage.directory_identity()?.to_bytes(),
        "stagedDatabase": staged_database(&active)?,
        "configSha256":editor::hex(donor.settings().original_sha256()),
        "sourceGeneration":editor::hex(donor.source_generation()?), "stagingName":stage_name.to_str().ok_or("invalid staging name")?,
        "watchFolders":runtime.settings().watch.sources.len(),
    });
    let bytes = serde_json::to_vec(&record)?;
    profile::publish_new(&stage, RECEIPT, &bytes)?;
    profile::publish_new(&stage, MARKER, SIGNATURE)?;
    profile::sync_directory(&live_path, &active)?;
    profile::sync_directory(&stage_path.join("backups"), &backups)?;
    profile::sync_directory(&stage_path, &stage)?;
    drop((writer, active, backups, stage));
    donor.recheck()?;
    retired()?;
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
    profile::publish_new(store, CLAIM, &bytes)?;
    profile::sync_directory(&store_path, store)?;
    publish_selected(&parent, &destination, &record)?;
    Ok(json!({"importedProfile":record, "alreadyImported":false}))
}
