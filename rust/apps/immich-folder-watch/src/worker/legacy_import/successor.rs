//! Re-import a changed shipping generation while retaining earlier profiles and receipts.
use super::*;
use ifw_persistence::config_file::SETTINGS_TRANSACTION_RESERVATION as FENCE;
use safe_fs::FileLock;
use std::collections::BTreeSet;

const LIMIT: usize = 256;
const KIND: &str = "ifw-retired-import-v1";

fn key(record: &Value) -> Result<String> {
    Ok(format!(
        "successor-{}.json",
        crate::selection::import_token(record)?
    ))
}

pub(super) fn path(record: &Value) -> Result<&Path> {
    record["destination"]
        .as_str()
        .map(Path::new)
        .filter(|p| p.is_absolute())
        .ok_or_else(|| "The import receipt has no absolute destination.".into())
}

pub(crate) fn retained(record: &Value) -> Result<Vec<PathBuf>> {
    match record.get("retainedDestinations") {
        None => Ok(Vec::new()),
        Some(value) => {
            let paths: Vec<PathBuf> = serde_json::from_value(value.clone())?;
            if paths.len() >= LIMIT || paths.iter().any(|p| !p.is_absolute()) {
                return Err("Invalid retained import directories.".into());
            }
            Ok(paths)
        }
    }
}

fn history(record: &Value) -> Result<Vec<PathBuf>> {
    let mut paths = retained(record)?;
    paths.push(path(record)?.to_owned());
    if paths.len() >= LIMIT {
        return Err("The import history has reached its generation limit.".into());
    }
    Ok(paths)
}

fn check_link(old: &Value, new: &Value) -> Result<()> {
    if new["version"] != 1
        || new["source"] != old["source"]
        || new["previousSelection"] != crate::selection::import_token(old)?
        || new["previousDestination"] != old["destination"]
        || retained(new)? != history(old)?
        || path(new)? == path(old)?
    {
        return Err("The successor receipt does not match the retained import.".into());
    }
    Ok(())
}

pub(super) fn current(store: &Directory) -> Result<Option<Value>> {
    Ok(current_pair(store)?.map(|(current, _)| current))
}

fn current_pair(store: &Directory) -> Result<Option<(Value, Option<Value>)>> {
    // A surviving successor still claims the user's installed profile when its
    // original or intermediate registry entry has been moved out for recovery.
    let mut links = BTreeSet::new();
    for entry in store.entries(LIMIT + 16)? {
        if let Some(name) = entry.name.to_str()
            && name.starts_with("successor-")
            && name.ends_with(".json")
        {
            links.insert(name.to_owned());
        }
    }
    let mut current = None;
    if store.entry_present(OsStr::new(CLAIM))? {
        let mut record = read_record(store, CLAIM)?;
        let mut previous = None;
        loop {
            let name = key(&record)?;
            if !links.remove(&name) {
                break;
            }
            let next = read_record(store, &name)?;
            check_link(&record, &next)?;
            previous = Some(std::mem::replace(&mut record, next));
        }
        current = Some((record, previous));
    }
    if !links.is_empty() {
        return Err("The import registry has disconnected successor records. Restore its original and intermediate receipts before starting the desktop.".into());
    }
    Ok(current)
}

/// Identify only the direct predecessor of the import currently open in Settings.
/// The immutable registry link and the predecessor's separate retirement fence
/// must both name this successor. Ordinary startup does not need the old directory.
pub(crate) fn retired_login_profile(
    selected: &Path,
    expected: &str,
) -> Result<(Value, PrivateProfileWriter)> {
    let registry_path = registry()?;
    #[cfg(target_os = "linux")]
    linux::trusted_directory(&registry_path)?;
    let registry = ConfigDirectory::open(&registry_path)?;
    let election = PrivateProfileWriter::acquire_selected(&registry)?;
    let (current, previous) = current_pair(registry.directory())?
        .ok_or("There is no registered installed-profile handover.")?;
    if path(&current)? != selected || crate::selection::import_token(&current)? != expected {
        return Err(
            "The registered import changed. Reopen Settings to check the login entry.".into(),
        );
    }
    shipping::require_separate_shipping(selected)?;
    let root = ConfigDirectory::open(selected)?;
    if profile::Profile::signature(root.directory())? != SIGNATURE {
        return Err("The selected directory has no original import marker.".into());
    }
    let (_, shipping, _, _admission) = verify_registered(&root, Some(&current))?;
    let active = root.directory().open_directory(OsStr::new("active"))?;
    let old = match previous {
        Some(record) => {
            let former = Previous::open(&record, &shipping)?;
            former.verify_retirement(&current)?;
            json!({"path":path(&record)?, "selection":crate::selection::import_token(&record)?})
        }
        None => Value::Null,
    };
    if !root
        .directory()
        .same_directory(&Directory::open_root(selected)?)?
        || !active.same_directory(&root.directory().open_directory(OsStr::new("active"))?)?
        || active.entry_present(OsStr::new(FENCE))?
        || read_record(root.directory(), RECEIPT)? != current
        || profile::Profile::signature(root.directory())? != SIGNATURE
    {
        return Err("The selected import changed while checking the login entry.".into());
    }
    election.check_current()?;
    Ok((
        json!({"current":{"path":selected, "selection":expected}, "previous":old}),
        election,
    ))
}

pub(super) struct Previous {
    record: Value,
    root: ConfigDirectory,
    active: Directory,
}

impl Previous {
    pub fn open(record: &Value, shipping: &Path) -> Result<Self> {
        let destination = path(record)?;
        #[cfg(target_os = "linux")]
        linux::trusted_directory(destination)?;
        shipping::require_separate_shipping(destination)?;
        let root = ConfigDirectory::open(destination)?;
        let dir = root.directory();
        if record["version"] != 1
            || record["source"] != json!(shipping)
            || record["destinationId"] != json!(dir.directory_identity()?.to_bytes())
            || profile::Profile::signature(dir)? != SIGNATURE
            || read_record(dir, RECEIPT)? != *record
        {
            return Err(
                "Restore the original registered import and receipt before switching again.".into(),
            );
        }
        let active = dir.open_directory(OsStr::new("active"))?;
        dir.open_directory(OsStr::new("backups"))?;
        let (_, settings) = ActiveConfigFile::open(&active, profile::TEXT)?;
        if settings.had_decoding_errors() {
            return Err("Restore the previous Rust configuration before switching again.".into());
        }
        let mut db = active.open_single_link_file(OsStr::new("sync-state.db"))?;
        let mut magic = [0; 16];
        db.read_exact(&mut magic)?;
        if &magic != b"SQLite format 3\0"
            || db.metadata()?.len() < 100
            || !db.is_current_single_link()?
        {
            return Err("Restore the previous Rust database before switching again.".into());
        }
        if editor::transaction::pending(&active)? {
            return Err("Finish the previous settings change before switching again.".into());
        }
        Ok(Self {
            record: record.clone(),
            root,
            active,
        })
    }

    pub fn pending(&self) -> Result<Option<Value>> {
        if !self.active.entry_present(OsStr::new(FENCE))? {
            return Ok(None);
        }
        let fence = read_record(&self.active, FENCE)?;
        if fence["format"] != KIND {
            return Err(
                "Inspect the existing settings reservation in the previous Rust profile.".into(),
            );
        }
        let next = &fence["successor"];
        check_link(&self.record, next)?;
        Ok(Some(next.clone()))
    }

    pub fn reserve(&self) -> Result<FileLock> {
        let lock = self
            .active
            .try_lock_existing_file(OsStr::new("writer.lock"))
            .map_err(|e| format!("Stop the previous Rust watcher before switching again. {e}"))?;
        self.recheck(&lock)?;
        Ok(lock)
    }

    pub fn recheck(&self, lock: &FileLock) -> Result<()> {
        if !lock.is_current()? {
            return Err("The previous Rust profile changed during handover.".into());
        }
        self.check_identity()
    }

    fn check_identity(&self) -> Result<()> {
        let dir = self.root.directory();
        if !dir.same_directory(&Directory::open_root(path(&self.record)?)?)?
            || !self
                .active
                .same_directory(&dir.open_directory(OsStr::new("active"))?)?
            || read_record(dir, RECEIPT)? != self.record
            || profile::Profile::signature(dir)? != SIGNATURE
        {
            return Err("The previous Rust profile changed during handover.".into());
        }
        Ok(())
    }

    fn verify_retirement(&self, current: &Value) -> Result<()> {
        if self.pending()?.as_ref() != Some(current) {
            return Err("The previous import has no matching retirement record.".into());
        }
        self.check_identity()
    }

    pub fn annotate(&self, new: &mut Value) -> Result<()> {
        new["previousDestination"] = self.record["destination"].clone();
        new["previousSelection"] = json!(crate::selection::import_token(&self.record)?);
        new["retainedDestinations"] = json!(history(&self.record)?);
        Ok(())
    }

    pub fn require_disjoint(&self, selected: &Path) -> Result<()> {
        for former in history(&self.record)? {
            shipping::require_disjoint(&former, selected)?;
        }
        Ok(())
    }

    /// The reserved name is checked by earlier releases on both sides of their writer
    /// acquisition. An older process paused after selecting its profile cannot resume writes.
    pub fn commit(&self, lock: &FileLock, store: &Directory, new: &Value) -> Result<()> {
        self.recheck(lock)?;
        check_link(&self.record, new)?;
        let bytes = serde_json::to_vec(new)?;
        let fence = serde_json::to_vec(&json!({"format":KIND, "successor":new}))?;
        if fence.len() > 65536 {
            return Err("The successor receipt exceeds the import registry size limit.".into());
        }
        match self.pending()? {
            Some(existing) if existing != *new => {
                return Err("A different successor was already staged.".into());
            }
            Some(_) => (),
            None => profile::publish_new(&self.active, FENCE, &fence)?,
        }
        profile::sync_directory(&path(&self.record)?.join("active"), &self.active)?;
        if self.pending()?.as_ref() != Some(new) || current(store)?.as_ref() != Some(&self.record) {
            return Err(
                "The previous import or retirement record changed before publication.".into(),
            );
        }
        profile::publish_new(store, &key(&self.record)?, &bytes)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn earlier_writer_cannot_resume_after_a_durable_retirement_before_the_registry_link() {
        let home =
            std::env::temp_dir().join(format!("ifw-import-generations-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let base = ConfigDirectory::open(&home).unwrap();
        let store = base
            .directory()
            .create_private_directory_new(OsStr::new("registry"))
            .unwrap();
        let old_path = home.join("first");
        let old = base
            .directory()
            .create_private_directory_new(OsStr::new("first"))
            .unwrap();
        let active = old
            .create_private_directory_new(OsStr::new("active"))
            .unwrap();
        let active_path = old_path.join("active");
        let already_selected = ConfigDirectory::open(&active_path).unwrap();
        let first = json!({"version":1,"destination":old_path,"source":home.join("shipping")});
        let receipt = serde_json::to_vec(&first).unwrap();
        profile::publish_new(&store, CLAIM, &receipt).unwrap();
        profile::publish_new(&old, RECEIPT, &receipt).unwrap();
        profile::publish_new(&old, MARKER, SIGNATURE).unwrap();
        let former = Previous {
            record: first.clone(),
            root: ConfigDirectory::open(&old_path).unwrap(),
            active,
        };
        let running = PrivateProfileWriter::acquire(&active_path).unwrap();
        assert!(former.reserve().is_err());
        drop(running);
        let lock = former.reserve().unwrap();
        let mut next =
            json!({"version":1,"source":home.join("shipping"),"destination":home.join("second")});
        former.annotate(&mut next).unwrap();
        assert!(former.verify_retirement(&next).is_err());
        assert_eq!(current_pair(&store).unwrap(), Some((first.clone(), None)));
        let fence = serde_json::to_vec(&json!({"format":KIND, "successor":next})).unwrap();
        profile::publish_new(&former.active, FENCE, &fence).unwrap();
        profile::sync_directory(&active_path, &former.active).unwrap();
        drop(lock);
        assert!(PrivateProfileWriter::acquire_selected(&already_selected).is_err());
        assert_eq!(current(&store).unwrap(), Some(first.clone()));
        assert_eq!(former.pending().unwrap(), Some(next.clone()));
        former.verify_retirement(&next).unwrap();
        assert!(former.verify_retirement(&first).is_err());
        let resumed = former.reserve().unwrap();
        former.commit(&resumed, &store, &next).unwrap();
        drop(resumed);
        assert_eq!(
            current_pair(&store).unwrap(),
            Some((next.clone(), Some(first.clone())))
        );
        assert_eq!(read_record(&store, CLAIM).unwrap(), first);
        assert!(PrivateProfileWriter::acquire_selected(&already_selected).is_err());
        fs::remove_file(old_path.join(RECEIPT)).unwrap();
        assert!(former.verify_retirement(&next).is_err());
        assert_eq!(current(&store).unwrap(), Some(next));
        drop((former, store, old, base, already_selected));
        fs::remove_dir_all(home).unwrap();
    }
}
