//! Re-import a changed shipping generation while retaining earlier profiles and receipts.
use super::*;
use ifw_persistence::config_file::SETTINGS_TRANSACTION_RESERVATION as FENCE;
use safe_fs::FileLock;
use std::collections::BTreeSet;

const LIMIT: usize = 256;
const KIND: &str = "ifw-retired-import-v1";
const PRESERVED: &str = "ifw-preserved-import-v1";
pub(super) const RESERVATION: &str = "pending-successor-v1.json";
// One additional directory keeps the original registry enumeration bound.
// Only the slot keyed by the current generation can resume a switch.
const PENDING: &str = "pending-v1";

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

fn indexed_reservation(store: &Directory, old: &Value) -> Result<Option<Value>> {
    if !store.entry_present(OsStr::new(PENDING))? {
        return Ok(None);
    }
    let index = store.open_directory(OsStr::new(PENDING))?;
    let name = key(old)?;
    if !index.entry_present(OsStr::new(&name))? {
        return Ok(None);
    }
    Ok(Some(read_slot(&index, &name, old)?))
}

fn read_slot(index: &Directory, name: &str, old: &Value) -> Result<Value> {
    let saved = read_record(index, name)?;
    check_link(old, &saved["successor"])?;
    stage_name(&saved["successor"])?;
    Ok(saved)
}

/// Reserve the paths even if the entire predecessor and the prepared copy
/// move offline together. Only the normal successor link selects a writer.
pub(super) fn indexed_exclusion(record: &Value) -> Result<Option<Value>> {
    let store = Directory::open_root(&registry()?)?;
    Ok(indexed_reservation(&store, record)?.map(|saved| saved["successor"].clone()))
}

pub(super) struct PendingIndex<'a> {
    store: &'a Directory,
    path: &'a Path,
    directory: Directory,
}

impl<'a> PendingIndex<'a> {
    /// Make the index directory durable before staging a new copy. A failed
    /// parent flush must still permit a retry with no stranded successor.
    pub fn prepare(store: &'a Directory, path: &'a Path) -> Result<Self> {
        let directory = if store.entry_present(OsStr::new(PENDING))? {
            store.open_directory(OsStr::new(PENDING))?
        } else {
            store.create_private_directory_new(OsStr::new(PENDING))?
        };
        profile::sync_directory(path, store)?;
        let index = Self {
            store,
            path,
            directory,
        };
        index.check_current()?;
        Ok(index)
    }

    fn check_current(&self) -> Result<()> {
        if !self
            .store
            .same_directory(&Directory::open_root(self.path)?)?
            || !self
                .directory
                .same_directory(&self.store.open_directory(OsStr::new(PENDING))?)?
        {
            return Err("The import registry changed during handover.".into());
        }
        Ok(())
    }

    // A crash before the root copy is durable can still resume the same
    // prepared stage, after checking the original active ID and consent.
    fn reserve(&self, old: &Value, saved: &Value) -> Result<Vec<u8>> {
        let bytes = encode_record(saved)?;
        self.check_current()?;
        let name = key(old)?;
        if !self.directory.entry_present(OsStr::new(&name))? {
            profile::publish_new(&self.directory, &name, &bytes)?;
        }
        profile::sync_directory(&self.path.join(PENDING), &self.directory)?;
        self.check_current()?;
        if read_record(&self.directory, &name)? != *saved {
            return Err("The registered reservation changed before retirement.".into());
        }
        Ok(bytes)
    }
}

const UNSAFE_STAGE: &str = "The profile switch is blocked by an unreadable or unsafe staging directory. Quit both applications and keep both profiles. Check the data folder and its permissions before trying again.";

/// This copy needs the recovery dialog even before the first registration.
#[derive(Debug)]
pub(crate) struct InterruptedCopy(String);

impl std::fmt::Display for InterruptedCopy {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.0)
    }
}

impl std::error::Error for InterruptedCopy {}

fn recovery_guidance(path: &Path) -> String {
    let unsafe_char =
        |c: char| c.is_control() || matches!(c, '\u{2028}'..='\u{202e}' | '\u{2066}'..='\u{2069}');
    let Some(path) = path.to_str().filter(|s| !s.chars().any(unsafe_char)) else {
        return UNSAFE_STAGE.to_owned();
    };
    format!(
        "An unregistered copy interrupted the profile switch.\n{path}\nQuit both applications and keep both profiles. If this is the interrupted copy, move only this directory to a private location outside the data folder. Keep the copy. Reopen the desktop and review the import."
    )
}

/// A crash can leave a private stage even before its receipt or reservation
/// exists. A sibling can veto a conflicting path but cannot prove its own
/// provenance for resumption. Never discard an interrupted copy.
pub(super) fn check_unavailable_fence(record: &Value, usage: ImportUse<'_>) -> Result<()> {
    check_stages(Some(record), usage)
}

// Older workers published the first copy with only one registry record.
// Its marker still vetoes reuse. Never follow a sibling link or use this
// evidence to select a writer or instruct the user to move a live profile.
fn published_import(directory: &Directory) -> bool {
    profile::Profile::signature(directory).is_ok_and(|bytes| bytes == SIGNATURE)
}

// A resolved Windows parent can have a verbatim prefix absent from the
// original claim. Compare the leaf spelling and the open directory instead.
fn published_destination(destination: &Path, entry: &OsStr, stage: &Directory) -> Result<bool> {
    let name = destination.file_name().ok_or(UNSAFE_STAGE)?;
    Ok(shipping::same_spelling(Path::new(name), Path::new(entry))?
        && stage.same_directory(&Directory::open_root(destination)?)?)
}

// A disconnected registry cannot tell us which predecessor to trust.
// Inspect the selected location once and use surviving stages only as vetoes.
pub(super) fn check_stages(record: Option<&Value>, usage: ImportUse<'_>) -> Result<()> {
    let mut budget = 4096_usize;
    let mut count = || -> std::io::Result<()> {
        budget = budget
            .checked_sub(1)
            .ok_or_else(|| std::io::Error::other("directory enumeration limit reached"))?;
        Ok(())
    };
    let mut receipts = 16_usize;
    let refusal = "Restore the previous import before choosing this directory.";
    // A new successor must not compete with any stage for this predecessor,
    // even if an occupied name advances the desktop to its next suggestion.
    let switching = matches!(usage, ImportUse::Successor(_));
    let selecting_default = matches!(usage, ImportUse::Default(_));
    let mut inspect = |parent: &Path, name: &str| -> Result<()> {
        let directory = Directory::open_root(parent)?;
        // A first import may have any basename. Inspect only the marker
        // below direct, accessible directories through the pinned parent.
        // An empty registry left by a refused first import must still allow
        // normal profiles beside large numbers of unrelated media files.
        let mut stages = Vec::new();
        directory.visit_child_names(|entry| {
            // A confirmed predecessor can share its parent with unrelated
            // files. Stream those names on a switch and charge only stages
            // against the receipt limit. Keep the conservative enumeration
            // bound for independent paths with a possibly missing fence.
            if record.is_some() && !switching {
                count()?;
            }
            if entry.to_str().is_some_and(stage_component) {
                // Bound receipt reads to one MiB even in an untrusted parent.
                receipts = receipts
                    .checked_sub(1)
                    .ok_or_else(|| std::io::Error::other(refusal))?;
                stages.push(entry);
            } else if record.is_none()
                && (switching || selecting_default)
                && let Ok(child) = directory.open_directory(&entry)
                && child
                    .entry_present(OsStr::new(profile::MARKER))
                    .unwrap_or(false)
            {
                count()?;
                if published_import(&child) {
                    return Err(std::io::Error::other(
                        "Restore the missing registration for the existing imported profile.",
                    ));
                }
            }
            Ok(())
        })?;
        for entry in stages {
            let conflict = || -> Result<Option<Directory>> {
                let stage = directory.open_directory(&entry)?;
                if !stage.entry_present(OsStr::new(RECEIPT))? {
                    return Ok(Some(stage));
                }
                let receipt = read_record(&stage, RECEIPT)?;
                if receipt["destinationId"] != json!(stage.directory_identity()?.to_bytes()) {
                    return Err(UNSAFE_STAGE.into());
                }
                if !shipping::same_spelling(Path::new(stage_name(&receipt)?), Path::new(&entry))? {
                    // Earlier manual imports accepted a stage-shaped final name.
                    // Only the original claim at its published identity can
                    // explain this mismatch, even after later handovers.
                    if let Some(current) = record
                        && (current == &receipt
                            || retained(current)?.first().map(PathBuf::as_path)
                                == Some(path(&receipt)?))
                        && receipt == read_record(&Directory::open_root(&registry()?)?, CLAIM)?
                        && published_destination(path(&receipt)?, &entry, &stage)?
                        && published_import(&stage)
                    {
                        return Ok(None);
                    }
                    return Err(UNSAFE_STAGE.into());
                }
                let destination = path(&receipt)?.file_name().ok_or(UNSAFE_STAGE)?;
                if record.is_none_or(|old| check_link(old, &receipt).is_ok())
                    && (switching
                        || shipping::same_spelling(Path::new(destination), Path::new(name))?)
                {
                    return Ok(Some(stage));
                }
                if profile::Profile::signature(&stage)? != SIGNATURE {
                    return Err(UNSAFE_STAGE.into());
                }
                Ok(None)
            };
            match conflict() {
                Ok(None) => (),
                Ok(Some(stage)) if switching => {
                    // Give a recovery path only while both names still refer
                    // to the directories that were actually inspected.
                    let current = || -> std::io::Result<bool> {
                        Ok(stage.same_directory(&directory.open_directory(&entry)?)?
                            && directory.same_directory(&Directory::open_root(parent)?)?)
                    };
                    if !current().unwrap_or(false) {
                        return Err(InterruptedCopy(UNSAFE_STAGE.to_owned()).into());
                    }
                    return Err(InterruptedCopy(recovery_guidance(&parent.join(entry))).into());
                }
                Err(_) if switching => return Err(InterruptedCopy(UNSAFE_STAGE.to_owned()).into()),
                _ => return Err(refusal.into()),
            }
        }

        if !directory.same_directory(&Directory::open_root(parent)?)? {
            return Err(refusal.into());
        }
        Ok(())
    };
    // Older builds only recorded the reservation inside active. The data
    // home can change while the registered predecessor stays in place.
    if let (Some(record), ImportUse::Successor(selected)) = (record, &usage) {
        let parent = path(record)?
            .parent()
            .ok_or("Missing predecessor parent.")?;
        if Some(parent) != selected.parent() {
            inspect(parent, "")?;
        }
    }
    let mut check = |selected: &Path, media: bool| -> Result<()> {
        let (base, suffix) = profile::resolve_source(selected)?;
        let resolved = base.join(suffix);
        for candidate in resolved.ancestors() {
            let Some(name) = candidate.file_name().and_then(OsStr::to_str) else {
                continue;
            };
            #[cfg(windows)]
            let normalized = name.trim_end_matches([' ', '.']).to_ascii_lowercase();
            #[cfg(windows)]
            let name = normalized.as_str();
            if stage_component(name) && (record.is_some() || base.starts_with(candidate)) {
                return Err(refusal.into());
            }
            // A manual import can name any directory. Its unpublished
            // destination is the first missing component, even when the
            // requested profile, log or source is further below it.
            if record.is_none()
                && base.starts_with(candidate)
                && Directory::open_root(candidate).is_ok_and(|dir| published_import(&dir))
            {
                return Err(refusal.into());
            }
            let first_destination = record.is_none()
                && (((switching || selecting_default) && candidate == resolved)
                    || candidate.parent() == Some(&base));
            if !first_destination && !offer::suggested_name(name) {
                continue;
            }
            let parent = candidate.parent().ok_or("Missing destination parent.")?;
            if !parent.try_exists()? {
                continue;
            }

            inspect(parent, name)?;
        }
        if media && suffix.as_os_str().is_empty() {
            // A media root may itself contain a stage after XDG_DATA_HOME
            // changed. Stream only the names, without opening photos or
            // following any children. Ordinary media never spend the budget
            // for inspecting possible successor receipts.
            let directory = Directory::open_root(&base)?;
            directory.visit_child_names(|name| {
                if name.to_str().is_some_and(stage_component) {
                    return Err(std::io::Error::other(refusal));
                }
                Ok(())
            })?;
            if !directory.same_directory(&Directory::open_root(&base)?)? {
                return Err(refusal.into());
            }
        }
        Ok(())
    };
    match usage {
        ImportUse::Directory(path) | ImportUse::Default(path) | ImportUse::Successor(path) => {
            check(path, false)
        }
        ImportUse::Media(draft) => {
            for source in &draft.settings().watch.sources {
                if !source.path.is_empty() {
                    check(Path::new(&source.path), true)
                        .map_err(|_| immich_folder_watch::upload_worker::MEDIA_CONFLICT)?;
                }
            }
            Ok(())
        }
    }
}

pub(super) fn reserved_destination(name: &OsStr) -> bool {
    name.to_str().is_some_and(|name| {
        #[cfg(windows)]
        let name = name.trim_end_matches([' ', '.']);
        stage_component(name)
    })
}

fn stage_component(name: &str) -> bool {
    const PREFIX: &str = "ifw-import-";
    let Some((prefix, suffix)) = name.split_at_checked(PREFIX.len()) else {
        return false;
    };
    (prefix == PREFIX || cfg!(windows) && prefix.eq_ignore_ascii_case(PREFIX))
        && suffix.split_once('-').is_some_and(|(pid, ticks)| {
            [pid, ticks]
                .iter()
                .all(|n| !n.is_empty() && n.bytes().all(|b| b.is_ascii_digit()))
        })
}

pub(super) fn current(store: &Directory) -> Result<Option<Value>> {
    Ok(registration(store)?.map(|r| r.current))
}

#[derive(Debug, PartialEq)]
pub(super) struct Registration {
    pub current: Value,
    previous: Option<Value>,
    pub from_service: bool,
}

fn successor_name(name: &OsStr) -> Option<String> {
    let name = name.to_str()?;
    #[cfg(windows)]
    let name = name.to_ascii_lowercase();
    (name.starts_with("successor-") && name.ends_with(".json")).then(|| name.to_owned())
}

fn successor_names(directory: &Directory) -> Result<BTreeSet<String>> {
    let mut links = BTreeSet::new();
    for entry in directory.entries(LIMIT + 16)? {
        if let Some(name) = successor_name(&entry.name)
            && !links.insert(name)
        {
            return Err("The import registry has duplicate successor records.".into());
        }
    }
    Ok(links)
}

pub(super) fn registration(store: &Directory) -> Result<Option<Registration>> {
    // Both records can disappear while an older imported profile still
    // has a request in flight. Its directory may be outside this data home.
    if !store.entry_present(OsStr::new(CLAIM))? && store.entry_present(OsStr::new(TRANSFERS))? {
        store.try_lock_existing_file(OsStr::new(TRANSFERS)).map_err(|_| {
            "Quit the imported watcher and restore its missing registration before continuing."
        })?;
    }
    if store.entry_present(OsStr::new(FIRST_IMPORT))?
        && (!store.entry_present(OsStr::new(CLAIM))?
            || read_record(store, FIRST_IMPORT)? != read_record(store, CLAIM)?)
    {
        return Err(
            "Restore the original installed-profile registration before starting the desktop."
                .into(),
        );
    }
    let index = store
        .entry_present(OsStr::new(PENDING))?
        .then(|| store.open_directory(OsStr::new(PENDING)))
        .transpose()?;
    follow_links(store, index.as_ref())
}

fn follow_links(store: &Directory, index: Option<&Directory>) -> Result<Option<Registration>> {
    // A reservation survives even before the first successor link exists.
    // Every slot must belong to a reachable predecessor, including the tip.
    // Earlier versions published links without a separate index.
    let mut links = successor_names(store)?;
    let mut slots = index.map(successor_names).transpose()?.unwrap_or_default();
    let mut current = None;
    if store.entry_present(OsStr::new(CLAIM))? {
        let mut record = read_record(store, CLAIM)?;
        // The original claim survives every switch. Ordinary WPF successors
        // have their own receipts and must not become service repair targets.
        let from_service = record["serviceMigration"] == true;
        let mut previous = None;
        loop {
            let name = key(&record)?;
            let reserved = index
                .filter(|_| slots.remove(&name))
                .map(|dir| read_slot(dir, &name, &record))
                .transpose()?;
            if !links.remove(&name) {
                break;
            }
            let next = read_record(store, &name)?;
            check_link(&record, &next)?;
            if reserved.is_some_and(|saved| saved["successor"] != next) {
                return Err("The registered reservation and published successor disagree.".into());
            }
            previous = Some(std::mem::replace(&mut record, next));
        }
        current = Some(Registration {
            current: record,
            previous,
            from_service,
        });
    }
    if !links.is_empty() || !slots.is_empty() {
        return Err("The import registry has disconnected successor records. Restore its original and intermediate receipts before starting the desktop.".into());
    }
    Ok(current)
}

/// A damaged chain cannot authorize a writer or a new handover. Surviving
/// receipts still exclude their paths from unrelated explicit profiles.
pub(crate) fn disconnected_import_paths(usage: ImportUse<'_>) -> Result<Vec<PathBuf>> {
    let Ok(store) = Directory::open_root(&registry()?) else {
        check_stages(None, usage)?;
        return Ok(Vec::new());
    };
    let mut paths = disconnected_paths(&store)?;
    // An unreadable index must not hide an intact root reservation, active
    // retirement fence or older stage. Consult the original linked chain for
    // these exclusions only, never for admission or recovery.
    if let Ok(Some(linked)) = follow_links(&store, None) {
        paths.extend(current_import_paths(&linked.current, usage)?);
    } else {
        check_stages(None, usage)?;
    }
    Ok(paths)
}

fn disconnected_paths(store: &Directory) -> Result<Vec<PathBuf>> {
    let mut paths = BTreeSet::new();
    let mut exclude = |record: &Value| {
        if let Ok(former) = retained(record) {
            paths.extend(former);
        }
        if let Ok(destination) = path(record) {
            paths.insert(destination.to_owned());
            if let (Some(parent), Ok(stage)) = (destination.parent(), stage_name(record)) {
                paths.insert(parent.join(stage));
            }
        }
    };
    // Older workers kept the only reservation inside the predecessor.
    // Even an orphaned link can identify its own intact root and active
    // directory. Never use these local records to select a writer.
    let shipping = shipping::installed_package_profile()?;
    let mut visit = |record: &Value| {
        exclude(record);
        if record["version"] == 1 && record["source"] == json!(shipping) {
            for next in Previous::local_exclusions(record, &shipping) {
                exclude(&next);
            }
        }
    };
    for name in [CLAIM, FIRST_IMPORT] {
        if let Ok(record) = read_record(store, name) {
            visit(&record);
        }
    }
    let index = store.open_directory(OsStr::new(PENDING)).ok();
    for (directory, pending) in
        std::iter::once((store, false)).chain(index.as_ref().map(|dir| (dir, true)))
    {
        // A single unreadable entry must not hide other intact receipts.
        // Read each candidate through the same handle with the usual limits.
        let mut budget = LIMIT + 16;
        directory.visit_child_names(|entry| {
            budget = budget.checked_sub(1).ok_or_else(|| {
                std::io::Error::other("import registry enumeration limit reached")
            })?;
            if let Some(name) = successor_name(&entry)
                && let Ok(saved) = read_record(directory, &name)
            {
                let record = if pending { &saved["successor"] } else { &saved };
                if record["version"] == 1
                    && let Some(token) = record["previousSelection"].as_str()
                    && token.len() == 64
                    && token.bytes().all(|b| b.is_ascii_hexdigit())
                    && name == format!("successor-{token}.json")
                {
                    visit(record);
                }
            }
            Ok(())
        })?;
    }
    Ok(paths.into_iter().collect())
}

/// Skip only copies permanently excluded from monitoring. Each step must
/// match both the registry and the original predecessor's retirement.
pub(crate) fn retired_login_profile(
    selected: &Path,
    expected: &str,
) -> Result<(Value, PrivateProfileWriter)> {
    let registry_path = registry()?;
    #[cfg(target_os = "linux")]
    linux::trusted_directory(&registry_path)?;
    let registry = ConfigDirectory::open(&registry_path)?;
    let election = PrivateProfileWriter::acquire_selected(&registry)?;
    let Registration {
        current, previous, ..
    } = registration(registry.directory())?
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
    let (active, shipping, _, _admission) = verify_registered(&root, &current)?;
    let active = active.directory();
    let old = match previous {
        Some(mut record) => {
            let mut successor = current.clone();
            loop {
                let former = Previous::open(&record, &shipping)?;
                former.verify_retirement(&successor)?;
                if read_record(registry.directory(), &key(&record)?)? != successor {
                    return Err("The previous login registration changed.".into());
                }
                if !former.preserved()? {
                    break json!({"path":path(&record)?, "selection":crate::selection::import_token(&record)?});
                }
                // check_link requires a strictly shorter retained history.
                let earlier = record["previousDestination"]
                    .as_str()
                    .map(Path::new)
                    .filter(|p| p.is_absolute())
                    .ok_or("Missing previous login destination.")?;
                let earlier = read_record(&Directory::open_root(earlier)?, RECEIPT)?;
                check_link(&earlier, &record)?;
                successor = record;
                record = earlier;
            }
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

fn preserved_marker(record: &Value) -> Result<Value> {
    Ok(json!({"format":PRESERVED, "selection":crate::selection::import_token(record)?}))
}

pub(super) fn preserved(active: &Directory, record: &Value) -> Result<bool> {
    Ok(record["previousSelection"].is_string()
        && active.entry_present(OsStr::new(FENCE))?
        && read_record(active, FENCE)? == preserved_marker(record)?)
}

/// Older workers also refuse this reserved name. Publish it before the
/// directory can be selected, even if the donor later loses a sidecar and
/// exactly matches the original generation again.
pub(super) fn keep_stage(stage: &Directory, path: &Path, record: &Value) -> Result<()> {
    let active = imported_active(stage, record)?;
    // The exclusive acquisition checks both the length and the link count.
    let lock = active.try_lock_existing_file(OsStr::new("writer.lock"))?;
    if !active.entry_present(OsStr::new(FENCE))? {
        profile::publish_new(&active, FENCE, &encode_record(&preserved_marker(record)?)?)?;
    }
    profile::sync_directory(&path.join("active"), &active)?;
    if !preserved(&active, record)? || !lock.is_current()? {
        return Err("The staged profile could not be reserved for preservation.".into());
    }
    Ok(())
}

pub(super) struct Previous {
    record: Value,
    root: ConfigDirectory,
    active: Directory,
}

impl Previous {
    fn identify_root(record: &Value, shipping: &Path) -> Result<ConfigDirectory> {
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
        Ok(root)
    }

    pub(super) fn identify(record: &Value, shipping: &Path) -> Result<Self> {
        let root = Self::identify_root(record, shipping)?;
        let active = imported_active(root.directory(), record)?;
        Ok(Self {
            record: record.clone(),
            root,
            active,
        })
    }

    /// A retirement fence can already reserve the next pair of paths before
    /// the registry link exists. An independent profile needs only this
    /// exclusion, and must not open another writer's settings or database.
    pub fn reserved_successor(record: &Value) -> Result<Option<Value>> {
        Self::identify(record, &shipping::installed_package_profile()?)?.pending()
    }

    /// A broken or conflicting record cannot release a name held by the
    /// other record. Only pending() can reconcile them for resumption.
    pub(super) fn local_exclusions(record: &Value, shipping: &Path) -> Vec<Value> {
        let mut exclusions = Vec::new();
        let Ok(root) = Self::identify_root(record, shipping) else {
            return exclusions;
        };
        if let Ok(next) = Self::root_reservation(&root, record) {
            exclusions.push(next);
        }
        if let Ok(active) = imported_active(root.directory(), record)
            && let Ok(Some(next)) = Self::active_retirement(&active, record)
            && !exclusions.contains(&next)
        {
            exclusions.push(next);
        }
        exclusions
    }

    fn root_reservation(root: &ConfigDirectory, record: &Value) -> Result<Value> {
        let saved = read_record(root.directory(), RESERVATION)?;
        check_link(record, &saved["successor"])?;
        Ok(saved["successor"].clone())
    }

    pub fn open(record: &Value, shipping: &Path) -> Result<Self> {
        let previous = Self::identify(record, shipping)?;
        previous.require_ready()?;
        Ok(previous)
    }

    pub(super) fn require_ready(&self) -> Result<()> {
        // A missing backup directory blocks handover, but must not release
        // the paths reserved by a readable retirement fence.
        self.root
            .directory()
            .open_directory(OsStr::new("backups"))?;
        let active = &self.active;
        let (_, settings) = ActiveConfigFile::open(active, profile::TEXT)?;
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
        if editor::transaction::pending(active)? {
            return Err("Finish the previous settings change before switching again.".into());
        }
        Ok(())
    }

    // A temporary donor journal can disappear again while the successor
    // is still staged. Its reservation takes precedence over that match.
    pub(super) fn ordinary_reopen(&self, donor: &LegacyImport<'_>) -> Result<bool> {
        Ok(
            self.record["sourceGeneration"] == editor::hex(donor.source_generation()?)
                && !self.preserved()?
                && self.pending_switch()?.is_none(),
        )
    }

    fn retirement(&self) -> Result<Option<Value>> {
        Self::active_retirement(&self.active, &self.record)
    }

    pub(super) fn preserved(&self) -> Result<bool> {
        preserved(&self.active, &self.record)
    }

    fn active_retirement(active: &Directory, record: &Value) -> Result<Option<Value>> {
        if !active.entry_present(OsStr::new(FENCE))? {
            return Ok(None);
        }
        let fence = read_record(active, FENCE)?;
        if record["previousSelection"].is_string() && fence == preserved_marker(record)? {
            return Ok(None);
        }
        if fence["format"] != KIND {
            return Err(
                "Inspect the existing settings reservation in the previous Rust profile.".into(),
            );
        }
        let next = &fence["successor"];
        check_link(record, next)?;
        Ok(Some(next.clone()))
    }

    // The original root survives a replacement of active. Its own receipt
    // reserves the same stage even before the older writer's fence is durable.
    // Resumption still requires the donor, stage, consent and both locks.
    fn validate_reservation(&self, saved: Value) -> Result<Value> {
        if saved["activeId"] != json!(self.active.directory_identity()?.to_bytes()) {
            return Err("Restore the original active directory before resuming the switch.".into());
        }
        check_link(&self.record, &saved["successor"])?;
        Ok(saved["successor"].clone())
    }

    fn reservation(&self) -> Result<Value> {
        self.validate_reservation(read_record(self.root.directory(), RESERVATION)?)
    }

    fn pending_in(&self, store: &Directory) -> Result<Option<Value>> {
        let local = self.pending()?;
        let Some(saved) = indexed_reservation(store, &self.record)? else {
            return Ok(local);
        };
        let indexed = self.validate_reservation(saved)?;
        if local.as_ref().is_some_and(|next| next != &indexed) {
            return Err(
                "The import registry and previous profile disagree about the pending switch."
                    .into(),
            );
        }
        Ok(Some(indexed))
    }

    pub fn pending_switch(&self) -> Result<Option<Value>> {
        self.pending_in(&Directory::open_root(&registry()?)?)
    }

    fn pending(&self) -> Result<Option<Value>> {
        let retired = self.retirement()?;
        if !self
            .root
            .directory()
            .entry_present(OsStr::new(RESERVATION))?
        {
            return Ok(retired);
        }
        let saved = self.reservation()?;
        if retired.as_ref().is_some_and(|next| next != &saved) {
            return Err("The import reservation and retirement record disagree.".into());
        }
        Ok(Some(saved))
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
        if !(self.preserved()? || self.retirement()?.as_ref() == Some(current))
            || self.pending()?.as_ref() != Some(current)
        {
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

    // Both envelopes must fit before the stage receives a marker. A retry
    // after interruption checks them again under the previous writer lock.
    pub(super) fn retirement_records(&self, new: &Value) -> Result<(Vec<u8>, Value)> {
        let fence = encode_record(&json!({"format":KIND, "successor":new}))?;
        let saved = json!({
            "activeId":self.active.directory_identity()?.to_bytes(), "successor":new
        });
        encode_record(&saved)?;
        Ok((fence, saved))
    }

    /// The reserved name is checked by earlier releases on both sides of their writer
    /// acquisition. An older process paused after selecting its profile cannot resume writes.
    pub fn commit(&self, lock: &FileLock, index: &PendingIndex<'_>, new: &Value) -> Result<()> {
        let store = index.store;
        self.recheck(lock)?;
        check_link(&self.record, new)?;
        let bytes = encode_record(new)?;
        let (fence, saved) = self.retirement_records(new)?;
        if self
            .pending_in(store)?
            .is_some_and(|existing| existing != *new)
        {
            return Err("A different successor was already staged.".into());
        }
        let reservation = index.reserve(&self.record, &saved)?;
        self.recheck(lock)?;
        let root = self.root.directory();
        if !root.entry_present(OsStr::new(RESERVATION))? {
            profile::publish_new(root, RESERVATION, &reservation)?;
        }
        profile::sync_directory(path(&self.record)?, root)?;
        self.recheck(lock)?;
        if self.reservation()? != *new {
            return Err("The successor reservation changed before retirement.".into());
        }
        if self.retirement()?.is_none() && !self.preserved()? {
            profile::publish_new(&self.active, FENCE, &fence)?;
        }
        profile::sync_directory(&path(&self.record)?.join("active"), &self.active)?;
        self.verify_retirement(new)?;
        index.check_current()?;
        if self.reservation()? != *new
            || current(store)?.as_ref() != Some(&self.record)
            || indexed_reservation(store, &self.record)?.as_ref() != Some(&saved)
        {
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
    fn interrupted_stage_names_must_fit_one_unambiguous_line() {
        let stage = Path::new("Données/ifw-import-42-314");
        let message = recovery_guidance(stage);
        assert_eq!(message.lines().count(), 3);
        assert_eq!(message.lines().nth(1), stage.to_str());
        let paths = Vec::from(
            ["a\nb", "a\tb", "a\u{2028}b", "a\u{202e}b", "a\u{2066}b"].map(PathBuf::from),
        );
        #[cfg(unix)]
        let paths = {
            use std::os::unix::ffi::OsStrExt;
            let mut paths = paths;
            paths.push(PathBuf::from(OsStr::from_bytes(b"bad\xff")));
            paths
        };
        for unsafe_path in paths {
            assert_eq!(recovery_guidance(&unsafe_path), UNSAFE_STAGE);
        }
    }

    #[test]
    fn a_published_manual_name_requires_the_original_open_directory() {
        let home = std::env::temp_dir().join(format!("ifw-published-{}", std::process::id()));
        fs::create_dir(&home).unwrap();
        let name = OsStr::new("ifw-import-42-314");
        let destination = home.join(name);
        fs::create_dir(&destination).unwrap();
        let parent = Directory::open_root(&home.canonicalize().unwrap()).unwrap();
        let stage = parent.open_directory(name).unwrap();
        assert!(published_destination(&destination, name, &stage).unwrap());
        assert!(!published_destination(&destination, name, &parent).unwrap());
        assert!(
            !published_destination(&destination, OsStr::new("ifw-import-2-3"), &stage).unwrap()
        );
        drop(stage);
        drop(parent);
        fs::remove_dir(&destination).unwrap();
        fs::remove_dir(&home).unwrap();
    }

    #[test]
    fn stage_names_follow_platform_case_rules_and_require_both_numbers() {
        assert!(stage_component("ifw-import-42-314"));
        assert!(reserved_destination(OsStr::new("ifw-import-42-314")));
        assert_eq!(
            reserved_destination(OsStr::new("IfW-ImPoRt-42-314. ")),
            cfg!(windows)
        );
        assert_eq!(stage_component("IfW-ImPoRt-42-314"), cfg!(windows));
        for ordinary in [
            "ifw-import-42-summer",
            "ifw-import--314",
            "ifw-import-42-",
            "ifw-import-42-314-1",
        ] {
            assert!(!stage_component(ordinary));
            assert!(!reserved_destination(OsStr::new(ordinary)));
        }
    }

    #[test]
    fn a_reservation_without_its_claim_excludes_paths_but_never_selects_a_writer() {
        let home = std::env::temp_dir().join(format!("ifw-disconnected-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let store = Directory::open_root(&home).unwrap();
        let first =
            json!({"version":1,"destination":home.join("first"),"source":home.join("shipping")});
        let second = json!({
            "version":1, "source":first["source"], "destination":home.join("second"),
            "previousSelection":crate::selection::import_token(&first).unwrap(),
            "previousDestination":first["destination"], "retainedDestinations":[first["destination"]],
            "stagingName":"ifw-import-42-314"
        });
        let index = PendingIndex::prepare(&store, &home).unwrap();
        assert_eq!(current(&store).unwrap(), None);
        index.reserve(&first, &json!({"successor":second})).unwrap();
        assert!(current(&store).is_err());
        let reserved = disconnected_paths(&store).unwrap();
        for path in ["first", "second", "ifw-import-42-314"] {
            assert!(reserved.contains(&home.join(path)));
        }
        assert_eq!(reserved.len(), 3);

        let mut changed = first.clone();
        changed["destination"] = json!(home.join("independent-claim"));
        let claim = home.join(CLAIM);
        fs::write(&claim, serde_json::to_vec(&changed).unwrap()).unwrap();
        assert!(current(&store).is_err());
        assert!(
            disconnected_paths(&store)
                .unwrap()
                .contains(&home.join("second"))
        );
        fs::write(&claim, serde_json::to_vec(&first).unwrap()).unwrap();
        assert_eq!(current(&store).unwrap(), Some(first.clone()));

        let link = home.join(key(&first).unwrap());
        let mut conflicting = second.clone();
        conflicting["destination"] = json!(home.join("different"));
        fs::write(&link, serde_json::to_vec(&conflicting).unwrap()).unwrap();
        assert!(current(&store).is_err());
        let reserved = disconnected_paths(&store).unwrap();
        assert!(reserved.contains(&home.join("second")));
        assert!(reserved.contains(&home.join("different")));
        fs::write(link, serde_json::to_vec(&second).unwrap()).unwrap();
        assert_eq!(current(&store).unwrap(), Some(second));
        drop(index);
        drop(store);
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn first_import_witness_vetoes_a_missing_or_conflicting_claim_without_selecting_it() {
        let home = std::env::temp_dir().join(format!("ifw-first-witness-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let store = Directory::open_root(&home).unwrap();
        let destination = home.join("chosen copy");
        let first = json!({"version":1,"destination":destination,"stagingName":"ifw-import-12-34"});
        profile::publish_new(&store, FIRST_IMPORT, &serde_json::to_vec(&first).unwrap()).unwrap();
        assert!(registration(&store).is_err());
        let paths = disconnected_paths(&store).unwrap();
        assert!(paths.contains(&destination));
        assert!(paths.contains(&home.join("ifw-import-12-34")));
        profile::publish_new(&store, CLAIM, br#"{"version":1,"destination":"other"}"#).unwrap();
        assert!(registration(&store).is_err());
        fs::remove_file(home.join(CLAIM)).unwrap();
        profile::publish_new(&store, CLAIM, &serde_json::to_vec(&first).unwrap()).unwrap();
        assert_eq!(registration(&store).unwrap().unwrap().current, first);
        fs::remove_file(home.join(FIRST_IMPORT)).unwrap();
        assert_eq!(registration(&store).unwrap().unwrap().current, first);
        drop(store);
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn offline_fence_checks_the_stage_beside_an_unrelated_link() {
        let home = std::env::temp_dir().join(format!("ifw-offline-stage-{}", std::process::id()));
        profile::private_dir(&home).unwrap();
        let target = home.join("unrelated");
        fs::create_dir(&target).unwrap();
        let alias = home.join("alias");
        #[cfg(unix)]
        let linked = std::os::unix::fs::symlink(&target, &alias).is_ok();
        #[cfg(windows)]
        let linked = std::process::Command::new("cmd.exe")
            .args(["/d", "/c", "mklink", "/J"])
            .arg(&alias)
            .arg(&target)
            .output()
            .unwrap()
            .status
            .success();
        assert!(linked, "could not create the unrelated directory link");

        let base = Directory::open_root(&home).unwrap();
        let stage_name = if cfg!(windows) {
            "IfW-ImPoRt-42-314"
        } else {
            "ifw-import-42-314"
        };
        let stage = base
            .create_private_directory_new(OsStr::new(stage_name))
            .unwrap();
        let pending = home.join("immich-folder-watch-imported-2");
        let old =
            json!({"version":1,"destination":home.join("first"),"source":home.join("shipping")});
        let next = json!({
            "version":1, "source":old["source"], "destination":pending,
            "previousSelection":crate::selection::import_token(&old).unwrap(),
            "previousDestination":old["destination"], "retainedDestinations":[old["destination"]],
            "stagingName":"ifw-import-42-314", "destinationId":stage.directory_identity().unwrap().to_bytes()
        });
        profile::publish_new(&stage, RECEIPT, &serde_json::to_vec(&next).unwrap()).unwrap();
        profile::publish_new(&stage, MARKER, SIGNATURE).unwrap();
        let check = |path: &Path| check_unavailable_fence(&old, ImportUse::Directory(path));
        let disconnected = |path: &Path| check_stages(None, ImportUse::Directory(path));
        disconnected(&home.join("ifw-import-99-42").join("child")).unwrap();
        disconnected(&home.join("immich-folder-watch-imported-42")).unwrap();
        assert!(disconnected(&pending.join("child")).is_err());
        assert!(disconnected(&home.join(stage_name).join("child")).is_err());
        check(&home.join("immich-folder-watch-imported-42")).unwrap();
        let alternate = home.join("immich-folder-watch-imported-42");
        assert!(check_unavailable_fence(&old, ImportUse::Successor(&alternate)).is_err());
        assert!(check(&pending.join("child")).is_err());
        assert!(check(&home.join(stage_name).join("child")).is_err());
        assert!(!pending.exists());
        let manual = home.join("My private import");
        let mut first = next;
        first["destination"] = json!(manual);
        fs::remove_file(home.join(stage_name).join(RECEIPT)).unwrap();
        profile::publish_new(&stage, RECEIPT, &serde_json::to_vec(&first).unwrap()).unwrap();
        assert!(disconnected(&manual.join("child")).is_err());
        if cfg!(windows) {
            disconnected(&home.join("MY PRIVATE IMPORT. ").join("child"))
                .expect_err("a Windows alias must not occupy the manual import");
        }
        disconnected(&home.join("unrelated sibling")).unwrap();
        assert!(!manual.exists());
        drop((stage, base));
        #[cfg(windows)]
        fs::remove_dir(alias).unwrap();
        fs::remove_dir_all(home).unwrap();
    }

    #[test]
    fn earlier_writer_cannot_resume_after_a_durable_retirement_before_the_registry_link() {
        check_generations(false);
    }

    #[test]
    fn ordinary_successors_remember_an_original_service_import() {
        check_generations(true);
    }

    fn check_generations(from_service: bool) {
        let home = std::env::temp_dir().join(format!(
            "ifw-import-generations-{}-{from_service}",
            std::process::id()
        ));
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
        let mut first = json!({"version":1,"destination":old_path,"source":home.join("shipping")});
        if from_service {
            first["serviceMigration"] = json!(true);
        }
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
        let mut next = json!({"version":1,"source":home.join("shipping"),"destination":home.join("second"),
                   "stagingName":"ifw-import-21-19"});
        former.annotate(&mut next).unwrap();
        assert!(former.verify_retirement(&next).is_err());
        let registry_path = home.join("registry");
        let indexed = registry_path.join(PENDING).join(key(&first).unwrap());
        let saved = json!({
            "activeId":former.active.directory_identity().unwrap().to_bytes(), "successor":next
        });
        let index = PendingIndex::prepare(&store, &registry_path).unwrap();
        let mut oversized = next.clone();
        oversized["padding"] = json!("");
        let available = RECORD_LIMIT - encode_record(&oversized).unwrap().len();
        oversized["padding"] = json!("x".repeat(available));
        assert_eq!(encode_record(&oversized).unwrap().len(), RECORD_LIMIT);
        assert!(former.retirement_records(&oversized).is_err());
        assert!(former.commit(&lock, &index, &oversized).is_err());
        assert!(!indexed.exists());
        assert!(!old_path.join(RESERVATION).exists());
        assert!(!active_path.join(FENCE).exists());
        assert_eq!(read_record(&store, CLAIM).unwrap(), first);
        index.reserve(&first, &saved).unwrap();
        assert_eq!(former.pending_in(&store).unwrap(), Some(next.clone()));
        assert!(former.pending().unwrap().is_none());
        let mut stale = saved.clone();
        stale["activeId"] = json!([0]);
        fs::write(&indexed, serde_json::to_vec(&stale).unwrap()).unwrap();
        assert!(former.pending_in(&store).is_err());
        assert!(former.commit(&lock, &index, &next).is_err());
        assert!(!old_path.join(RESERVATION).exists());
        assert_eq!(read_record(&store, CLAIM).unwrap(), first);
        fs::write(&indexed, serde_json::to_vec(&saved).unwrap()).unwrap();
        assert_eq!(
            registration(&store).unwrap(),
            Some(Registration {
                current: first.clone(),
                previous: None,
                from_service
            })
        );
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
        former.commit(&resumed, &index, &next).unwrap();
        drop(index);
        assert_eq!(
            fs::read(indexed).unwrap(),
            fs::read(old_path.join(RESERVATION)).unwrap()
        );
        assert!(indexed_reservation(&store, &next).unwrap().is_none());
        drop(resumed);
        assert_eq!(
            registration(&store).unwrap(),
            Some(Registration {
                current: next.clone(),
                previous: Some(first.clone()),
                from_service
            })
        );
        assert_eq!(read_record(&store, CLAIM).unwrap(), first);
        assert!(PrivateProfileWriter::acquire_selected(&already_selected).is_err());
        fs::remove_file(old_path.join(RECEIPT)).unwrap();
        assert!(former.verify_retirement(&next).is_err());
        assert_eq!(current(&store).unwrap(), Some(next.clone()));
        // Historical ordinary successors did not copy the service marker.
        // Even a later WPF generation still protects the first user's default.
        let third = json!({
            "version":1, "source":next["source"], "destination":home.join("third"),
            "previousDestination":next["destination"], "previousSelection":crate::selection::import_token(&next).unwrap(),
            "retainedDestinations":history(&next).unwrap()
        });
        profile::publish_new(
            &store,
            &key(&next).unwrap(),
            &serde_json::to_vec(&third).unwrap(),
        )
        .unwrap();
        let selection = registration(&store).unwrap().unwrap();
        assert_eq!(selection.from_service, from_service);
        assert_eq!(selection.current, third);
        assert!(selection.current.get("serviceMigration").is_none());
        drop((former, store, old, base, already_selected));
        fs::remove_dir_all(home).unwrap();
    }
}
