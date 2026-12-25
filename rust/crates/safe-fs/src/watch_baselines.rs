//! Changes in one native watch source. Event names can only match the names
//! independently selected by an inventory. They are never used for file I/O.
use super::FileIdentity;
use std::collections::{HashMap, HashSet};
use std::ffi::{OsStr, OsString};
use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, Weak};

#[cfg(target_os = "linux")]
#[derive(Clone, Eq, Hash, PartialEq)]
struct Parent([u8; 24]);
#[cfg(windows)]
type Parent = std::path::PathBuf;
type Ids = Option<([u8; 24], [u8; 24])>;
type InitialName = (Parent, OsString, Ids);
const MAX_INITIAL_NAMES: usize = 4096;
const MAX_INITIAL_BYTES: usize = 1024 * 1024;

#[derive(Default)]
struct Initial {
    names: HashSet<InitialName>,
    bytes: usize,
    overflow: bool,
}

impl Initial {
    fn record(&mut self, key: InitialName) {
        if self.names.contains(&key) {
            return;
        }
        let size = Self::cost(&key);
        if self.names.len() >= MAX_INITIAL_NAMES || self.bytes + size > MAX_INITIAL_BYTES {
            self.overflow = true;
        } else {
            self.names.insert(key);
            self.bytes += size;
        }
    }

    fn cost(key: &InitialName) -> usize {
        #[cfg(target_os = "linux")]
        let parent = key.0.0.len();
        #[cfg(windows)]
        let parent = key.0.as_os_str().len();
        parent + key.1.len()
    }

    fn confirm(
        &mut self,
        key: &Parent,
        name: &OsStr,
        parent: FileIdentity,
        file: FileIdentity,
    ) -> bool {
        if self.names.is_empty() {
            return false;
        }
        let exact = (
            key.clone(),
            name.to_owned(),
            Some((parent.to_bytes(), file.to_bytes())),
        );
        let named = (key.clone(), name.to_owned(), None);
        if self.names.remove(&named) {
            // Bind the early notification to the observed object. Retain the
            // claim until the entire inventory succeeds, even if its marks drop.
            self.bytes -= Self::cost(&named);
            self.record(exact);
            true
        } else {
            self.names.contains(&exact)
        }
    }
}

struct Registry {
    parents: HashMap<Parent, HashMap<OsString, Weak<FileBaseline>>>,
    initial: Option<Initial>,
    native_overflow: bool,
}

pub struct BaselineChanges(Mutex<Registry>);

impl Default for BaselineChanges {
    fn default() -> Self {
        Self(Mutex::new(Registry {
            parents: HashMap::new(),
            initial: Some(Initial::default()),
            native_overflow: false,
        }))
    }
}

/// A live file first seen in the initial inventory of an uploadNew source.
pub struct FileBaseline {
    parent: FileIdentity,
    file: FileIdentity,
    modified: AtomicBool,
}

impl FileBaseline {
    pub fn file(&self) -> FileIdentity {
        self.file
    }
    pub fn needs_rebind(&self, parent: FileIdentity, file: FileIdentity) -> bool {
        self.file == file && self.parent != parent
    }
    pub fn was_modified(&self, parent: FileIdentity, file: FileIdentity) -> bool {
        self.parent == parent && self.file == file && self.modified.load(Ordering::Acquire)
    }
    pub fn unchanged(&self, parent: FileIdentity, file: FileIdentity) -> bool {
        self.parent == parent && self.file == file && !self.modified.load(Ordering::Acquire)
    }
}

impl BaselineChanges {
    /// Register the actual parent and file selected at this source-relative name.
    pub fn track(
        &self,
        relative: &Path,
        parent: FileIdentity,
        file: FileIdentity,
    ) -> Arc<FileBaseline> {
        #[cfg(target_os = "linux")]
        let key = Parent(parent.to_bytes());
        #[cfg(windows)]
        let key = relative
            .parent()
            .expect("inventory file has a parent")
            .to_owned();
        let name = relative.file_name().expect("inventory file has a name");
        let mut registry = self.0.lock().expect("file baseline table poisoned");
        let modified = registry
            .initial
            .as_mut()
            .is_some_and(|initial| initial.confirm(&key, name, parent, file));
        let names = registry.parents.entry(key).or_default();
        if let Some(mark) = names.get(name).and_then(Weak::upgrade)
            && mark.parent == parent
            && mark.file == file
        {
            if modified {
                mark.modified.store(true, Ordering::Release);
            }
            return mark;
        }
        let mark = Arc::new(FileBaseline {
            parent,
            file,
            modified: AtomicBool::new(modified),
        });
        names.insert(name.to_owned(), Arc::downgrade(&mark));
        mark
    }

    /// Rebind one source-relative name after its independently inventoried parent changed.
    pub fn rebind(
        &self,
        relative: &Path,
        parent: FileIdentity,
        file: FileIdentity,
        previous: &FileBaseline,
    ) -> Arc<FileBaseline> {
        let current = self.track(relative, parent, file);
        if previous.needs_rebind(parent, file) && previous.modified.load(Ordering::Acquire) {
            current.modified.store(true, Ordering::Release);
        }
        current
    }

    pub(super) fn note_native_overflow(&self) {
        self.0
            .lock()
            .expect("file baseline table poisoned")
            .native_overflow = true;
    }

    pub(super) fn overflowed(&self) -> bool {
        let registry = self.0.lock().expect("file baseline table poisoned");
        registry.native_overflow
            || registry
                .initial
                .as_ref()
                .is_some_and(|initial| initial.overflow)
    }

    /// Retire the initial inventory and report loss once, including kernel loss
    /// on a replaced registration. Confirmed edits remain on their live marks.
    pub fn finish_initial(&self) -> bool {
        let mut registry = self.0.lock().expect("file baseline table poisoned");
        let complete = !std::mem::take(&mut registry.native_overflow);
        registry
            .initial
            .take()
            .is_none_or(|initial| !initial.overflow)
            && complete
    }

    pub fn begin_registration(&self) {
        self.0
            .lock()
            .expect("file baseline table poisoned")
            .initial
            .get_or_insert_with(Initial::default);
    }

    pub fn prune(&self) {
        self.0
            .lock()
            .expect("file baseline table poisoned")
            .parents
            .retain(|_, names| {
                names.retain(|_, mark| mark.strong_count() > 0);
                !names.is_empty()
            });
    }

    fn record(&self, parent: Parent, name: &OsStr, ids: Option<(FileIdentity, FileIdentity)>) {
        let mut registry = self.0.lock().expect("file baseline table poisoned");
        let mark = registry
            .parents
            .get(&parent)
            .and_then(|names| names.get(name))
            .and_then(Weak::upgrade);
        if let Some(mark) = mark {
            if ids.is_none_or(|(parent, file)| mark.parent == parent && mark.file == file) {
                mark.modified.store(true, Ordering::Release);
                if let Some(initial) = &mut registry.initial {
                    initial.record((
                        parent,
                        name.to_owned(),
                        Some((mark.parent.to_bytes(), mark.file.to_bytes())),
                    ));
                }
                return;
            }
            // An extended NTFS subtree event can precede the inventory that
            // rebinds the same file at this relative name in a replacement parent.
            if ids.is_some_and(|(parent, file)| mark.needs_rebind(parent, file)) {
                registry.initial.get_or_insert_with(Initial::default);
            }
        }
        if let Some(initial) = &mut registry.initial {
            initial.record((
                parent,
                name.to_owned(),
                ids.map(|(parent, file)| (parent.to_bytes(), file.to_bytes())),
            ));
        }
    }

    #[cfg(target_os = "linux")]
    pub(super) fn modified(&self, parent: FileIdentity, name: &OsStr) {
        if crate::validate_child(name).is_ok() {
            self.record(Parent(parent.to_bytes()), name, None);
        }
    }

    #[cfg(windows)]
    pub(super) fn modified(
        &self,
        relative: &Path,
        identities: Option<(FileIdentity, FileIdentity)>,
    ) {
        if let Some((parent, name)) = relative.parent().zip(relative.file_name()) {
            self.record(parent.to_owned(), name, identities);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    const ROOT: FileIdentity = FileIdentity { volume: 2, file: 7 };
    const OTHER: FileIdentity = FileIdentity { volume: 2, file: 9 };
    const FILE: FileIdentity = FileIdentity {
        volume: 2,
        file: 21,
    };

    fn parent_key(id: FileIdentity, relative: &Path) -> Parent {
        #[cfg(target_os = "linux")]
        {
            let _ = relative;
            Parent(id.to_bytes())
        }
        #[cfg(windows)]
        {
            let _ = id;
            relative.parent().unwrap().to_owned()
        }
    }

    #[test]
    fn early_notifications_match_a_later_inventory_and_never_cross_sources_or_parents() {
        let changes = BaselineChanges::default();
        let other_source = BaselineChanges::default();
        let late = Path::new("later/photo.jpg");
        changes.record(
            parent_key(ROOT, late),
            late.file_name().unwrap(),
            Some((ROOT, FILE)),
        );
        let wrong = changes.track(Path::new("earlier/photo.jpg"), OTHER, FILE);
        let right = changes.track(late, ROOT, FILE);
        assert!(wrong.unchanged(OTHER, FILE));
        assert!(right.was_modified(ROOT, FILE));
        assert!(other_source.track(late, ROOT, FILE).unchanged(ROOT, FILE));
        assert!(changes.finish_initial());
        let absent = Path::new("unobserved.jpg");
        changes.record(parent_key(ROOT, absent), absent.as_os_str(), None);
        assert!(changes.track(absent, ROOT, FILE).unchanged(ROOT, FILE));
    }

    #[test]
    fn only_a_confirmed_edit_in_the_replacement_parent_promotes_the_same_file() {
        let changes = BaselineChanges::default();
        let path = Path::new("dir/photo.jpg");
        let old = changes.track(path, ROOT, FILE);
        changes.finish_initial();
        assert!(old.needs_rebind(OTHER, FILE));
        assert!(!old.unchanged(OTHER, FILE));
        changes.begin_registration();
        let rebound = changes.track(path, OTHER, FILE);
        assert!(rebound.unchanged(OTHER, FILE));
        changes.record(
            parent_key(OTHER, path),
            path.file_name().unwrap(),
            Some((OTHER, FILE)),
        );
        assert!(rebound.was_modified(OTHER, FILE));
        assert!(old.unchanged(ROOT, FILE));
    }

    #[test]
    fn rebind_preserves_a_confirmed_edit_only_on_the_same_file() {
        let changes = BaselineChanges::default();
        let path = Path::new("dir/photo.jpg");
        let old = changes.track(path, ROOT, FILE);
        changes.finish_initial();
        changes.record(
            parent_key(ROOT, path),
            path.file_name().unwrap(),
            Some((ROOT, FILE)),
        );
        let replacement = changes.rebind(path, OTHER, OTHER, &old);
        assert!(replacement.unchanged(OTHER, OTHER));
        let rebound = changes.rebind(path, OTHER, FILE, &old);
        assert!(rebound.was_modified(OTHER, FILE));
    }

    #[test]
    fn an_interrupted_first_inventory_keeps_both_early_and_already_bound_edits() {
        for before in [true, false] {
            let changes = BaselineChanges::default();
            let path = Path::new("late/photo.jpg");
            let notify = || changes.record(parent_key(ROOT, path), path.file_name().unwrap(), None);
            if before {
                notify();
            }
            let temporary = changes.track(path, ROOT, FILE);
            if !before {
                notify();
            }
            assert!(temporary.was_modified(ROOT, FILE));
            drop(temporary); // The partially collected inventory is discarded.
            changes.prune();
            assert!(changes.track(path, ROOT, OTHER).unchanged(ROOT, OTHER));
            let retried = changes.track(path, ROOT, FILE);
            assert!(retried.was_modified(ROOT, FILE));
            assert!(changes.finish_initial());
            drop(retried);
            assert!(changes.track(path, ROOT, FILE).unchanged(ROOT, FILE));
        }
    }

    #[test]
    fn initial_buffer_reports_its_limit_and_keeps_watching_registered_files() {
        let changes = BaselineChanges::default();
        let path = Path::new("photo.jpg");
        for index in 0..=MAX_INITIAL_NAMES {
            changes.record(
                parent_key(ROOT, path),
                &OsString::from(index.to_string()),
                None,
            );
        }
        assert!(!changes.finish_initial());
        let mark = changes.track(path, ROOT, FILE);
        changes.record(parent_key(ROOT, path), path.as_os_str(), None);
        assert!(mark.was_modified(ROOT, FILE));
        assert!(changes.finish_initial());
    }
}
