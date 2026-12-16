//! Bounded native wakeups for the same full inventory used by periodic scans.
#[cfg(target_os = "linux")]
use super::{EntryKind, check_inventory_stop};
use super::{Source, UploadWorker};
use safe_fs::{
    Directory,
    watch::{Inventory, Scope, Watch},
};
use std::path::Path;
use std::{
    io,
    time::{Duration, Instant},
};
use tokio::sync::mpsc::Sender;

const MAX_SUBSCRIPTIONS: usize = 16;
const MAX_REGISTERED_DIRECTORIES: usize = 256;
const RETRY_AFTER_FAILURE: Duration = Duration::from_secs(5);

#[cfg(windows)]
fn missing_drive(path: &Path) -> bool {
    use std::path::{Component, Prefix};
    let Some(Component::Prefix(prefix)) = path.components().next() else {
        return false;
    };
    matches!(prefix.kind(), Prefix::Disk(_) | Prefix::VerbatimDisk(_))
        && path.is_absolute()
        && path.ancestors().last().is_some_and(|root| {
            root.symlink_metadata()
                .is_err_and(|e| e.kind() == io::ErrorKind::NotFound)
        })
}

impl UploadWorker {
    /// Retain the handles from validation without skipping any of the
    /// normal media, long-name and profile checks on the first inventory.
    #[cfg(any(windows, test))]
    pub fn remember_startup_roots(
        &mut self,
        roots: Vec<(std::path::PathBuf, Directory)>,
    ) -> io::Result<()> {
        if roots.len() != self.sources.len()
            || self.sources.iter().zip(&roots).any(|(source, (path, _))| {
                source.path != *path || source.root.is_some() || source.startup_root.is_some()
            })
        {
            return Err(io::Error::other("watch folders changed during startup"));
        }
        for (source, (_, root)) in self.sources.iter_mut().zip(roots) {
            source.startup_root = Some(root);
        }
        Ok(())
    }

    /// Only a live watcher can defer a disconnected drive. Startup, import
    /// and one-shot operations still require the complete configuration.
    #[cfg(windows)]
    pub fn check_watch_sources<E>(
        &mut self,
        check: impl FnMut(&[&Path]) -> Result<(), E>,
    ) -> Result<(), E> {
        self.check_attached(missing_drive, check)
    }

    #[cfg(any(windows, test))]
    pub(super) fn check_attached<E>(
        &mut self,
        missing: impl Fn(&Path) -> bool,
        mut check: impl FnMut(&[&Path]) -> Result<(), E>,
    ) -> Result<(), E> {
        // Check the whole profile first. A drive can disappear during that
        // check. Only retry if a drive root is now demonstrably absent.
        let mut paths: Vec<_> = self.sources.iter().map(|s| s.path.as_path()).collect();
        if let Err(error) = check(&paths) {
            let mut absent = Vec::with_capacity(paths.len());
            paths.retain(|path| {
                let detached = missing(path);
                absent.push(detached);
                !detached
            });
            if paths.len() == self.sources.len() {
                return Err(error);
            }
            // Keep the original indices, handles and pending work. If the
            // remaining checks fail, Stop must still skip disconnected roots.
            let result = if self.sources.iter().zip(&absent).any(|(source, detached)| {
                *detached && source.root.is_none() && source.startup_root.is_none()
            }) {
                Err(error)
            } else {
                check(&paths)
            };
            for (source, detached) in self.sources.iter_mut().zip(absent) {
                source.drive_missing = detached || (result.is_err() && source.drive_missing);
            }
            return result;
        }
        for source in &mut self.sources {
            source.drive_missing = false;
        }
        Ok(())
    }
}

#[derive(Default)]
struct Slot {
    armed: Option<(Watch, usize)>,
    retry: Option<Instant>,
    failure: Option<String>,
}

/// Only the first bounded set of sources consumes native provider threads.
/// Every configured source still participates in every inventory.
pub struct WatchSources {
    slots: Vec<Slot>,
    total: usize,
    wake: Sender<()>,
    registrations: u64,
}

impl WatchSources {
    pub fn new(worker: &UploadWorker, wake: Sender<()>) -> Self {
        let total = worker.sources.len();
        let slots = (0..total.min(MAX_SUBSCRIPTIONS))
            .map(|_| Slot::default())
            .collect();
        Self {
            slots,
            total,
            wake,
            registrations: 0,
        }
    }

    /// Register before the inventory. A later event stays pending even when
    /// the original scan is still in progress. Keep healthy subscriptions alive.
    pub fn begin_scan(&mut self, worker: &mut UploadWorker) -> Vec<Inventory> {
        let mut occupied: usize = self
            .slots
            .iter()
            .filter_map(|s| s.armed.as_ref().map(|v| v.1))
            .sum();
        let now = Instant::now();
        for (source, slot) in worker.sources.iter_mut().zip(&mut self.slots) {
            if slot.retry.is_some_and(|after| now < after) {
                continue;
            }
            let old = slot.armed.as_ref().map_or(0, |v| v.1);
            let available = MAX_REGISTERED_DIRECTORIES - (occupied - old);
            // The kernel can still see a healthy inode when an unwatched ancestor
            // is renamed. Revalidate the configured name before keeping that lease.
            let result = match source.held_root() {
                Ok(_)
                    if slot
                        .armed
                        .as_ref()
                        .is_some_and(|(watch, _)| !watch.snapshot().requires_registration) =>
                {
                    continue;
                }
                Ok(root) => {
                    #[cfg(target_os = "linux")]
                    if source.recursive
                        && source.upload_new
                        && let Some((watch, _)) = &slot.armed
                    {
                        source.baseline_changes.begin_registration();
                        let mut walk = |visit: &mut dyn FnMut(&Directory) -> io::Result<()>| {
                            visit_tree(source, &root, Path::new(""), 0, visit)
                        };
                        match watch.extend_directory_tree(&root, &mut walk) {
                            Ok(true) => {
                                if slot.failure.is_none() {
                                    self.registrations = self.registrations.saturating_add(1);
                                }
                                slot.failure = None;
                                slot.retry = None;
                                continue;
                            }
                            Err(error) if error.kind() != io::ErrorKind::InvalidData => {
                                slot.failure = Some(error.to_string());
                                slot.retry = Some(now + RETRY_AFTER_FAILURE);
                                continue;
                            }
                            _ => {}
                        }
                    }
                    let replacement = register(source, &root, available, &self.wake);
                    #[cfg(target_os = "linux")]
                    if source.recursive
                        && source.upload_new
                        && slot.armed.is_some()
                        && let Err(error) = &replacement
                        && matches!(error.raw_os_error(), Some(12 | 23 | 24 | 28))
                    {
                        // This root was just revalidated. Keep its existing queue if the
                        // kernel cannot even allocate the replacement's first mark.
                        slot.retry = Some(now + RETRY_AFTER_FAILURE);
                        slot.failure = Some(error.to_string());
                        continue;
                    }
                    replacement
                }
                Err(error) => Err(error),
            };
            match result {
                Ok((watch, cost, incomplete)) => {
                    // Start and confirm the replacement before retiring the old provider.
                    slot.armed = Some((watch, cost));
                    occupied = occupied - old + cost;
                    self.registrations = self.registrations.saturating_add(1);
                    slot.failure = incomplete.map(|error| error.to_string());
                    slot.retry = slot.failure.as_ref().map(|_| now + RETRY_AFTER_FAILURE);
                }
                Err(error) => {
                    // Stop and join the obsolete provider. Events in the detached
                    // tree must not keep scheduling inventories during the retry.
                    slot.armed = None;
                    occupied -= old;
                    slot.retry = Some(now + RETRY_AFTER_FAILURE);
                    slot.failure = Some(error.to_string());
                }
            }
        }
        let mut inventories = Vec::new();
        for (slot, source) in self.slots.iter().zip(&mut worker.sources) {
            let inventory = slot
                .armed
                .as_ref()
                .map(|(watch, _)| watch.begin_inventory());
            #[cfg(windows)]
            {
                source.rename_events = inventory.as_ref().map(Inventory::rename_window);
            }
            #[cfg(not(windows))]
            let _ = source;
            inventories.extend(inventory);
        }
        inventories
    }

    /// Deliver the kernel records preceding Stop before the final uploadNew inventory.
    pub fn stop_and_drain(&mut self, worker: &UploadWorker) -> io::Result<()> {
        let mut first = None;
        for (slot, source) in self.slots.iter_mut().zip(&worker.sources) {
            if source.upload_new
                && let Some((watch, _)) = slot.armed.take()
                && let Err(error) = watch.finish_baselines_on_exit(Duration::from_secs(5))
            {
                first.get_or_insert(error);
            }
        }
        first.map_or(Ok(()), Err)
    }

    pub fn coverage(&self) -> (usize, usize) {
        let active = self
            .slots
            .iter()
            .filter_map(|slot| slot.armed.as_ref())
            .filter(|(watch, _)| !watch.snapshot().requires_registration)
            .count();
        (active, self.total - active)
    }

    pub fn registrations(&self) -> u64 {
        self.registrations
    }

    pub fn warnings(&self) -> impl Iterator<Item = String> {
        self.slots.iter().enumerate().filter_map(|(index, slot)| {
            slot.failure
                .as_ref()
                .map(|error| format!("Source {} uses periodic scanning: {error}", index + 1))
        })
    }
}

fn register(
    source: &mut Source,
    root: &Directory,
    available: usize,
    wake: &Sender<()>,
) -> io::Result<(Watch, usize, Option<io::Error>)> {
    if available == 0 {
        return Err(io::Error::other("native watch directory limit reached"));
    }
    #[cfg(target_os = "linux")]
    if source.upload_new && source.recursive {
        source.baseline_changes.begin_registration();
        let mut incomplete = None;
        let mut walk = |visit: &mut dyn FnMut(&Directory) -> io::Result<()>| {
            visit_tree(source, root, Path::new(""), 0, visit)
        };
        let sender = wake.clone();
        let watch = root.watch_changes_with_baselines(
            &source.path,
            Scope::StreamedTree {
                walk: &mut walk,
                incomplete: &mut incomplete,
            },
            Some(source.baseline_changes.clone()),
            move || {
                let _ = sender.try_send(());
            },
        )?;
        if !root.same_directory(&source.held_root()?)? {
            return Err(io::Error::other("native watch root changed"));
        }
        // Descendants use kernel marks and need no long-lived application handles.
        return Ok((watch, 1, incomplete));
    }
    #[cfg(target_os = "linux")]
    let children = descendants(source, root, available - 1)?;
    #[cfg(windows)]
    let children: Vec<Directory> = Vec::new(); // One kernel subtree request covers descendants.
    let scope = if source.recursive {
        Scope::Tree {
            descendants: &children,
            inventory_complete: true,
        }
    } else {
        Scope::Direct
    };
    let sender = wake.clone();
    let baselines = source.upload_new.then(|| {
        source.baseline_changes.begin_registration();
        source.baseline_changes.clone()
    });
    let watch = root.watch_changes_with_baselines(&source.path, scope, baselines, move || {
        let _ = sender.try_send(());
    })?;
    #[cfg(target_os = "linux")]
    if source.recursive {
        let second = descendants(source, root, available - 1)?;
        if !watch.confirm_directory_set(root, Some(&second))? {
            return Err(io::Error::other("watch tree changed during registration"));
        }
    }
    if watch.snapshot().requires_registration || !root.same_directory(&source.held_root()?)? {
        return Err(io::Error::other("native watch registration changed"));
    }
    Ok((watch, 1 + children.len(), None))
}

/// Walk only admitted directories through retained parents, with the source's
/// ordinary recursion and exclusions. Linux inotify needs one watch per inode.
#[cfg(target_os = "linux")]
fn descendants(source: &Source, root: &Directory, limit: usize) -> io::Result<Vec<Directory>> {
    let mut found = Vec::new();
    if !source.recursive {
        return Ok(found);
    }
    visit_tree(source, root, Path::new(""), 0, &mut |child| {
        if found.len() >= limit {
            return Err(io::Error::other("native watch tree limit reached"));
        }
        found.push(child.clone());
        Ok(())
    })?;
    Ok(found)
}

#[cfg(target_os = "linux")]
fn visit_tree(
    source: &Source,
    parent: &Directory,
    prefix: &Path,
    depth: usize,
    visit: &mut dyn FnMut(&Directory) -> io::Result<()>,
) -> io::Result<()> {
    parent.visit_entries(
        || check_inventory_stop(&source.stop_requested),
        |entry| {
            if entry.kind == EntryKind::Directory && entry.name.to_str().is_some() {
                let relative = prefix.join(&entry.name);
                if source.filter.may_contain_files(&relative) {
                    if depth >= 128 {
                        return Err(io::Error::other("native watch tree limit reached"));
                    }
                    let directory = parent.open_directory(&entry.name)?;
                    visit(&directory)?;
                    visit_tree(source, &directory, &relative, depth + 1, visit)?;
                }
            }
            Ok(())
        },
    )
}
