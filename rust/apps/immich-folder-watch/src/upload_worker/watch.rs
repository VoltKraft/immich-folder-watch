//! Bounded native wakeups for the same full inventory used by periodic scans.
#[cfg(target_os = "linux")]
use super::{EntryKind, check_inventory_stop};
use super::{Source, UploadWorker};
use safe_fs::{
    Directory,
    watch::{Inventory, Scope, Watch},
};
#[cfg(target_os = "linux")]
use std::path::Path;
use std::{
    io,
    time::{Duration, Instant},
};
use tokio::sync::mpsc::Sender;

const MAX_SUBSCRIPTIONS: usize = 16;
const MAX_REGISTERED_DIRECTORIES: usize = 256;
const RETRY_AFTER_FAILURE: Duration = Duration::from_secs(5);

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
                Ok(root) => register(source, &root, available, &self.wake),
                Err(error) => Err(error),
            };
            match result {
                Ok((watch, cost)) => {
                    // Start and confirm the replacement before retiring the old provider.
                    slot.armed = Some((watch, cost));
                    occupied = occupied - old + cost;
                    self.registrations = self.registrations.saturating_add(1);
                    slot.retry = None;
                    slot.failure = None;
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
) -> io::Result<(Watch, usize)> {
    if available == 0 {
        return Err(io::Error::other("native watch directory limit reached"));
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
    Ok((watch, 1 + children.len()))
}

/// Walk only admitted directories through retained parents, with the source's
/// ordinary recursion and exclusions. Linux inotify needs one watch per inode.
#[cfg(target_os = "linux")]
fn descendants(source: &Source, root: &Directory, limit: usize) -> io::Result<Vec<Directory>> {
    let mut found = Vec::new();
    if !source.recursive {
        return Ok(found);
    }
    let mut pending = vec![(root.clone(), Path::new("").to_path_buf(), 0usize)];
    while let Some((parent, prefix, depth)) = pending.pop() {
        parent.visit_entries(
            || check_inventory_stop(&source.stop_requested),
            |entry| {
                if entry.kind == EntryKind::Directory && entry.name.to_str().is_some() {
                    let relative = prefix.join(&entry.name);
                    if source.filter.may_contain_files(&relative) {
                        if found.len() >= limit || depth >= 128 {
                            return Err(io::Error::other("native watch tree limit reached"));
                        }
                        let directory = parent.open_directory(&entry.name)?;
                        found.push(directory.clone());
                        pending.push((directory, relative, depth + 1));
                    }
                }
                Ok(())
            },
        )?;
    }
    Ok(found)
}
