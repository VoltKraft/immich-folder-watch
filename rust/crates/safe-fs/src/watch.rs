//! Native wakeups for a single, already authorized watch source.
//! Each subscription owns one bounded queue. Its generation and reasons remain
//! observable when the queue fills. The caller always schedules periodic inventories.

use super::{Directory, FileIdentity};
#[path = "watch_baselines.rs"]
mod baselines;
pub use baselines::{BaselineChanges, FileBaseline};
use std::collections::VecDeque;
#[cfg(target_os = "linux")]
use std::fs::File;
use std::io;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Condvar, Mutex, Weak, mpsc};
use std::thread::{self, JoinHandle};
use std::time::Duration;

#[cfg(target_os = "linux")]
#[path = "watch_linux.rs"]
mod native;
#[cfg(windows)]
#[path = "watch_windows.rs"]
mod native;
#[cfg(any(windows, test))]
#[path = "watch_windows_status.rs"]
mod windows_status;
#[cfg(windows)]
use native::NotificationDirectory;
#[cfg(not(all(
    any(target_os = "linux", windows),
    any(target_arch = "x86_64", target_arch = "aarch64")
)))]
compile_error!("The native watch adapter requires Linux or Windows on x64 or ARM64");

/// Enumerate admitted descendants through their currently held parent directories.
#[cfg(target_os = "linux")]
pub type DirectoryWalk<'a> =
    dyn FnMut(&mut dyn FnMut(&Directory) -> io::Result<()>) -> io::Result<()> + 'a;

/// Directory handles come from the caller's complete, handle-bound inventory.
/// The Linux backend needs a watch per authorized directory. Windows can arm
/// the kernel subtree watch on the root. Supply an empty slice for a flat source.
pub enum Scope<'a> {
    Direct,
    /// Arm one inotify queue without keeping an open file per descendant.
    /// The caller receives the first coverage error even when the root still works.
    #[cfg(target_os = "linux")]
    StreamedTree {
        walk: &'a mut DirectoryWalk<'a>,
        incomplete: &'a mut Option<io::Error>,
    },
    Tree {
        descendants: &'a [Directory],
        inventory_complete: bool,
    },
}

/// Reasons accumulate until a complete inventory acknowledges the same generation.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u16)]
pub enum Reason {
    Initial = 1,
    Changed = 2,
    QueueFull = 4,
    NativeOverflow = 8,
    WatchLost = 16,
    CoverageIncomplete = 32,
    TreeChanged = 64,
    InventoryIncomplete = 128,
}

#[derive(Clone, Copy, Debug)]
pub struct Snapshot {
    pub generation: u64,
    native_generation: u64,
    pub acknowledged: u64,
    pub reasons: u16,
    pub requires_registration: bool,
    pub queued: usize,
    pub peak_queued: usize,
    pub coalesced: u64,
}

impl Snapshot {
    pub fn contains(&self, reason: Reason) -> bool {
        self.reasons & reason as u16 != 0
    }
}

/// Each hint belongs to this subscription's single source. It contains no path.
#[derive(Clone, Copy, Debug)]
pub struct Hint {
    pub generation: u64,
    pub reason: Reason,
}

/// An isolated native rename notification at the admitted root. It is a hint for
/// validating a local mapping, never authority to delete a file or a remote asset.
#[derive(Clone, Debug)]
pub struct RenameObservation {
    pub old: PathBuf,
    pub new: PathBuf,
    pub parent: FileIdentity,
    pub file: FileIdentity,
}

#[derive(Clone)]
pub struct RenameMark {
    source: Weak<Shared>,
    generation: u64,
}

/// One inventory's view of the most recent native batch. Only a continuously
/// armed local NTFS registration currently provides file and parent references.
#[derive(Clone)]
pub struct RenameWindow {
    source: Weak<Shared>,
    generation: u64,
    rename: Option<(u64, RenameObservation)>,
}

impl RenameWindow {
    pub fn current(&self) -> bool {
        self.source.upgrade().is_some_and(|source| {
            let state = source.state.lock().expect("watch state poisoned");
            state.rename_capable
                && !state.snapshot.requires_registration
                && state.snapshot.generation != u64::MAX
                && state.snapshot.native_generation == self.generation
        })
    }

    /// Take a mark while independently validating a mapped, still-named file.
    pub fn mark(&self) -> Option<RenameMark> {
        self.current().then(|| RenameMark {
            source: self.source.clone(),
            generation: self.generation,
        })
    }

    pub fn renames(&self) -> &[RenameObservation] {
        self.rename
            .as_ref()
            .map_or(&[], |(_, event)| std::slice::from_ref(event))
    }

    /// Reject any other notification between the baseline and the rename, or
    /// after it. Recheck the held destination, its parent and bytes separately.
    pub fn proves_since(
        &self,
        mark: &RenameMark,
        old: &Path,
        new: &Path,
        parent: FileIdentity,
        file: FileIdentity,
    ) -> bool {
        self.source.ptr_eq(&mark.source)
            && self.rename.as_ref().is_some_and(|(before, event)| {
                *before == mark.generation
                    && old.as_os_str() == event.old.as_os_str()
                    && new.as_os_str() == event.new.as_os_str()
                    && parent == event.parent
                    && file == event.file
            })
            && self.current()
    }
}

struct State {
    snapshot: Snapshot,
    capacity: usize,
    hints: VecDeque<Hint>,
    confirmation_pending: bool,
    #[cfg(target_os = "linux")]
    provider_lost: bool,
    #[cfg(target_os = "linux")]
    tree_generation: u64,
    rename_capable: bool,
    rename: Option<(u64, RenameObservation)>,
}

struct Shared {
    state: Mutex<State>,
    baselines: Option<Arc<BaselineChanges>>,
    wake: Condvar,
    notify: Option<Box<dyn Fn() + Send + Sync>>,
}

impl Shared {
    fn new(capacity: usize) -> Self {
        Self {
            state: Mutex::new(State {
                snapshot: Snapshot {
                    generation: 1,
                    native_generation: 1,
                    acknowledged: 0,
                    reasons: Reason::Initial as u16,
                    requires_registration: false,
                    queued: 0,
                    peak_queued: 0,
                    coalesced: 0,
                },
                capacity,
                hints: VecDeque::with_capacity(capacity),
                confirmation_pending: false,
                #[cfg(target_os = "linux")]
                provider_lost: false,
                #[cfg(target_os = "linux")]
                tree_generation: 0,
                rename_capable: false,
                rename: None,
            }),
            baselines: None,
            wake: Condvar::new(),
            notify: None,
        }
    }

    fn record(&self, reason: Reason) {
        self.record_event(reason, None);
    }

    fn record_event(
        &self,
        reason: Reason,
        rename: Option<(RenameObservation, Option<u64>)>,
    ) -> u64 {
        if reason == Reason::NativeOverflow
            && let Some(names) = &self.baselines
        {
            names.note_native_overflow();
        }
        let mut state = self.state.lock().expect("watch state poisoned");
        let generation = state.snapshot.generation.saturating_add(1);
        // A failed server request may abort an inventory. Only a native change
        // or registration loss supersedes the last filesystem observation.
        if reason != Reason::InventoryIncomplete {
            let prior = state.snapshot.native_generation;
            state.snapshot.native_generation = prior.saturating_add(1);
            state.rename = rename.and_then(|(event, old_record)| {
                if !state.rename_capable {
                    return None;
                }
                // Coalescing a wakeup never skips decoding its native completion.
                // The baseline must still precede exactly one event (or its two
                // halves). Native buffer loss separately retires the registration.
                let before = match old_record {
                    Some(old) if old == prior => old.checked_sub(1)?,
                    Some(_) => return None,
                    None => prior,
                };
                Some((before, event))
            });
        }
        let native_generation = state.snapshot.native_generation;
        state.snapshot.generation = generation;
        state.snapshot.reasons |= reason as u16;
        #[cfg(target_os = "linux")]
        match reason {
            Reason::WatchLost | Reason::NativeOverflow => state.provider_lost = true,
            Reason::TreeChanged => state.tree_generation = generation,
            _ => {}
        }
        if matches!(
            reason,
            Reason::CoverageIncomplete
                | Reason::WatchLost
                | Reason::TreeChanged
                | Reason::NativeOverflow
        ) {
            // A damaged subscription can only be replaced. A later comparison
            // must not declare an old descriptor set healthy again.
            state.snapshot.requires_registration = true;
            state.confirmation_pending = false;
        }
        if state.hints.len() < state.capacity {
            state.hints.push_back(Hint { generation, reason });
            state.snapshot.queued = state.hints.len();
            state.snapshot.peak_queued = state.snapshot.peak_queued.max(state.hints.len());
        } else {
            state.snapshot.coalesced = state.snapshot.coalesced.saturating_add(1);
            state.snapshot.reasons |= Reason::QueueFull as u16;
        }
        drop(state);
        self.wake.notify_all();
        if reason != Reason::InventoryIncomplete
            && let Some(notify) = self.notify.as_ref()
        {
            notify();
        }
        native_generation
    }
}

/// An inventory in progress. Dropping it leaves the source pending.
pub struct Inventory {
    source: Arc<Shared>,
    observed: Snapshot,
    finished: bool,
    pub hints: Vec<Hint>,
}

impl Inventory {
    pub fn observed(&self) -> Snapshot {
        self.observed
    }

    pub fn rename_window(&self) -> RenameWindow {
        let state = self.source.state.lock().expect("watch state poisoned");
        RenameWindow {
            source: Arc::downgrade(&self.source),
            generation: self.observed.native_generation,
            rename: (state.snapshot.native_generation == self.observed.native_generation)
                .then(|| state.rename.clone())
                .flatten(),
        }
    }

    /// Acknowledges only a complete inventory that saw every outstanding generation.
    /// A partial inventory or a change during the scan requires another full scan.
    pub fn finish(mut self, complete: bool) -> bool {
        self.finished = true;
        if !complete {
            self.source.record(Reason::InventoryIncomplete);
            return false;
        }
        let mut state = self.source.state.lock().expect("watch state poisoned");
        if state.confirmation_pending
            || state.snapshot.generation != self.observed.generation
            || state.snapshot.generation == u64::MAX
        {
            return false;
        }
        state.snapshot.acknowledged = state.snapshot.generation;
        state.snapshot.reasons = 0;
        true
    }
}

impl Drop for Inventory {
    fn drop(&mut self) {
        if !self.finished {
            self.source.record(Reason::InventoryIncomplete);
        }
    }
}

pub struct Watch {
    shared: Arc<Shared>,
    stop: native::Stop,
    done: mpsc::Receiver<()>,
    thread: Option<JoinHandle<io::Result<()>>>,
    #[cfg(target_os = "linux")]
    registration: Arc<native::Registration>,
}

impl Directory {
    /// Subscribe to changes of this admitted root. Windows acquires an independent
    /// asynchronous handle using the original grant and checks its identity against
    /// the still-held root. The callback may only enqueue a bounded wakeup.
    pub fn watch_changes(
        &self,
        configured_root: &std::path::Path,
        scope: Scope<'_>,
        notify: impl Fn() + Send + Sync + 'static,
    ) -> io::Result<Watch> {
        self.watch_changes_with_baselines(configured_root, scope, None, notify)
    }

    /// Keep observations of registered file names across this source's watch replacement.
    pub fn watch_changes_with_baselines(
        &self,
        configured_root: &Path,
        scope: Scope<'_>,
        baselines: Option<Arc<BaselineChanges>>,
        notify: impl Fn() + Send + Sync + 'static,
    ) -> io::Result<Watch> {
        #[cfg(windows)]
        let directory = {
            let mut bound = NotificationDirectory::bind(
                &self.0.file,
                super::native::open_notification_root(configured_root)?,
            )?;
            if self.is_local_ntfs().unwrap_or(false)
                && let Ok(id) = self.directory_identity()
                && self.matches_notify_reference(id).unwrap_or(false)
            {
                bound.rename_root = Some(id);
            }
            bound
        };
        #[cfg(target_os = "linux")]
        let directory = {
            let _ = configured_root;
            &self.0.file
        };
        Watch::start(directory, scope, 1, baselines, notify)
    }
}

impl Watch {
    /// Start the native provider and inspect the initial snapshot for coverage
    /// or loss requiring replacement. A start error requires the caller's regular
    /// inventory fallback. Queue size must be between 1 and 256.
    /// On Windows, consumes a separately acquired and bound asynchronous
    /// notification object. The worker never reopens an authorized path or ID.
    fn start(
        #[cfg(target_os = "linux")] directory: &File,
        #[cfg(windows)] directory: NotificationDirectory,
        scope: Scope<'_>,
        capacity: usize,
        baselines: Option<Arc<BaselineChanges>>,
        notify: impl Fn() + Send + Sync + 'static,
    ) -> io::Result<Self> {
        if !(1..=256).contains(&capacity) {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "hint capacity must be 1 to 256",
            ));
        }
        #[cfg(target_os = "linux")]
        let metadata = directory.metadata();
        #[cfg(windows)]
        let metadata = directory.file().metadata();
        if !metadata?.is_dir() {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "a directory and bounded hint capacity are required",
            ));
        }
        let mut shared = Shared::new(capacity);
        shared.notify = Some(Box::new(notify));
        shared.baselines = baselines;
        let shared = Arc::new(shared);
        #[cfg(target_os = "linux")]
        if matches!(scope, Scope::Tree { .. }) {
            let mut initial = shared.state.lock().expect("watch state poisoned");
            initial.confirmation_pending = true;
            initial.snapshot.requires_registration = true;
        }
        if matches!(
            scope,
            Scope::Tree {
                inventory_complete: false,
                ..
            }
        ) {
            shared.record(Reason::CoverageIncomplete);
        }
        let (stop, backend) = native::prepare(directory, scope, &shared)?;
        #[cfg(target_os = "linux")]
        let registration = Arc::clone(&backend.registration);
        let events = Arc::clone(&shared);
        let (ready_tx, ready_rx) = mpsc::sync_channel(1);
        let (done_tx, done) = mpsc::sync_channel(1);
        let thread = thread::Builder::new()
            .name("watch-hints".into())
            .spawn(move || {
                let result = backend.run(&events, ready_tx);
                if result.is_err() {
                    events.record(Reason::WatchLost);
                }
                let _ = done_tx.send(());
                result
            })?;
        let mut watch = Self {
            shared,
            stop,
            done,
            thread: Some(thread),
            #[cfg(target_os = "linux")]
            registration,
        };
        if ready_rx.recv().is_err() {
            watch.join()?;
            return Err(io::Error::other(
                "watch provider exited before registration",
            ));
        }
        Ok(watch)
    }

    /// Compare the armed Linux watch identities with a second, complete,
    /// authorized enumeration performed after startup. A changed set invalidates
    /// this subscription. Install its replacement before retiring it. A partial
    /// or unavailable enumeration must be supplied as None.
    #[cfg(target_os = "linux")]
    pub fn confirm_directory_set(
        &self,
        root: &Directory,
        descendants: Option<&[Directory]>,
    ) -> io::Result<bool> {
        match descendants
            .map(|children| self.registration.matches(&root.0.file, children))
            .transpose()
        {
            Ok(Some(true)) => {
                let mut state = self.shared.state.lock().expect("watch state poisoned");
                if state.confirmation_pending {
                    state.confirmation_pending = false;
                    state.snapshot.requires_registration = false;
                }
                Ok(!state.snapshot.requires_registration)
            }
            outcome => {
                self.shared.record(Reason::CoverageIncomplete);
                outcome.map(|_| false)
            }
        }
    }

    /// Update an existing streamed registration, retaining healthy marks across
    /// directory changes and temporary quota failures. A lost provider needs replacement.
    #[cfg(target_os = "linux")]
    pub fn extend_directory_tree(
        &self,
        root: &Directory,
        walk: &mut DirectoryWalk<'_>,
    ) -> io::Result<bool> {
        let generation = {
            let state = self.shared.state.lock().expect("watch state poisoned");
            if state.provider_lost {
                return Ok(false);
            }
            state.tree_generation
        };
        if !self.registration.extend_tree(&root.0.file, walk)? {
            return Ok(false);
        }
        let mut state = self.shared.state.lock().expect("watch state poisoned");
        if state.provider_lost {
            return Ok(false);
        }
        if state.tree_generation != generation {
            return Err(io::Error::other("watch tree changed during registration"));
        }
        state.snapshot.requires_registration = false;
        Ok(true)
    }

    pub fn snapshot(&self) -> Snapshot {
        self.shared
            .state
            .lock()
            .expect("watch state poisoned")
            .snapshot
    }

    /// Return the latest state on change or timeout. A periodic inventory can
    /// proceed on timeout even when the host never delivers a native event.
    pub fn wait_after(&self, generation: u64, timeout: Duration) -> Snapshot {
        let state = self.shared.state.lock().expect("watch state poisoned");
        self.shared
            .wake
            .wait_timeout_while(state, timeout, |s| s.snapshot.generation == generation)
            .expect("watch state poisoned")
            .0
            .snapshot
    }

    pub fn begin_inventory(&self) -> Inventory {
        let mut state = self.shared.state.lock().expect("watch state poisoned");
        let observed = state.snapshot;
        let hints = state.hints.drain(..).collect();
        state.snapshot.queued = 0;
        Inventory {
            source: Arc::clone(&self.shared),
            observed,
            finished: false,
            hints,
        }
    }

    /// On timeout the caller retains ownership and may wait again. The final
    /// owner joins the native worker before releasing its OS I/O resources.
    pub fn stop_and_join(&mut self, timeout: Duration) -> io::Result<()> {
        self.shared
            .state
            .lock()
            .expect("watch state poisoned")
            .rename_capable = false;
        if self.thread.is_none() {
            return Ok(());
        }
        self.stop.signal()?;
        if let Err(mpsc::RecvTimeoutError::Timeout) = self.done.recv_timeout(timeout) {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "native watch has not drained",
            ));
        }
        self.join()
    }

    /// At process exit the caller still has to save proven uploads after an
    /// incomplete drain. The provider thread owns its native buffer, outstanding
    /// I/O and handles until its own return, including when it outlives this call.
    pub fn finish_baselines_on_exit(mut self, timeout: Duration) -> io::Result<()> {
        if let Err(error) = self.stop_and_join(timeout) {
            // A second blocking join in Drop would prevent persistence on timeout.
            self.thread.take();
            return Err(error);
        }
        let snapshot = self.snapshot();
        if snapshot.contains(Reason::NativeOverflow)
            || self
                .shared
                .baselines
                .as_ref()
                .is_some_and(|names| names.overflowed())
        {
            return Err(io::Error::other(
                "native file change queue overflowed; the final uploadNew inventory may miss changes",
            ));
        }
        Ok(())
    }

    fn join(&mut self) -> io::Result<()> {
        match self.thread.take() {
            Some(handle) => handle
                .join()
                .map_err(|_| io::Error::other("watch worker panicked"))?,
            None => Ok(()),
        }
    }
}

impl Drop for Watch {
    fn drop(&mut self) {
        self.shared
            .state
            .lock()
            .expect("watch state poisoned")
            .rename_capable = false;
        if self.thread.is_some() {
            let _ = self.stop.signal();
            let _ = self.join();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn inventory(shared: &Arc<Shared>) -> Inventory {
        Inventory {
            source: Arc::clone(shared),
            observed: shared.state.lock().unwrap().snapshot,
            finished: false,
            hints: Vec::new(),
        }
    }

    #[test]
    fn cancelling_a_periodic_inventory_after_a_clean_ack_requests_another_scan() {
        let source = Arc::new(Shared::new(1));
        assert!(inventory(&source).finish(true));
        let cancelled = inventory(&source);
        let overlapping = inventory(&source);
        assert_eq!(cancelled.observed().reasons, 0);
        drop(cancelled);
        assert!(!overlapping.finish(true));
        let retry = inventory(&source);
        assert!(retry.observed().contains(Reason::InventoryIncomplete));
        assert!(retry.observed().generation > retry.observed().acknowledged);
        assert!(retry.finish(true));
    }

    #[test]
    fn failed_and_overtaken_inventories_cannot_clear_pending_work() {
        let source = Arc::new(Shared::new(1));
        let older = inventory(&source);
        source.record(Reason::Changed);
        assert!(!older.finish(true));
        let before_partial = inventory(&source);
        assert!(!inventory(&source).finish(false));
        assert!(!before_partial.finish(true));
        let next = inventory(&source);
        assert!(next.observed().contains(Reason::InventoryIncomplete));
        assert!(next.finish(true));
    }

    #[test]
    fn coverage_loss_survives_inventory_acknowledgement() {
        let source = Arc::new(Shared::new(2));
        source.record(Reason::WatchLost);
        assert!(inventory(&source).finish(true));
        let state = source.state.lock().unwrap().snapshot;
        assert!(state.requires_registration);
        assert_eq!(state.acknowledged, state.generation);
    }

    #[test]
    fn generation_exhaustion_never_acknowledges_newer_work() {
        let source = Arc::new(Shared::new(1));
        source.state.lock().unwrap().snapshot.generation = u64::MAX;
        let older = inventory(&source);
        source.record(Reason::Changed);
        assert!(!older.finish(true));
    }
}
