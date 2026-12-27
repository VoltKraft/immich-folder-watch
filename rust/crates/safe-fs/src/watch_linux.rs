use super::{Reason, Scope, Shared};
use crate::FileIdentity;
use std::collections::{BTreeMap, BTreeSet};
use std::ffi::{CString, c_char, c_int, c_short, c_ulong};
use std::fs::File;
use std::io::{self, PipeReader, PipeWriter, Read};
use std::os::fd::{AsRawFd, FromRawFd};
use std::os::unix::{ffi::OsStrExt, fs::MetadataExt};
use std::sync::mpsc::SyncSender;
use std::sync::{Arc, Mutex};

const NONBLOCK: c_int = 0o4000;
const CLOEXEC: c_int = 0o2000000;
const MODIFY: u32 = 0x02;
const ATTRIB: u32 = 0x04;
const CLOSE_WRITE: u32 = 0x08;
const MOVED_FROM: u32 = 0x40;
const MOVED_TO: u32 = 0x80;
const CREATE: u32 = 0x100;
const DELETE: u32 = 0x200;
const DELETE_SELF: u32 = 0x400;
const MOVE_SELF: u32 = 0x800;
const UNMOUNT: u32 = 0x2000;
const Q_OVERFLOW: u32 = 0x4000;
const IGNORED: u32 = 0x8000;
const ONLYDIR: u32 = 0x0100_0000;
const ISDIR: u32 = 0x4000_0000;
const NAMES: u32 = MOVED_FROM | MOVED_TO | CREATE | DELETE;
const MASK: u32 = NAMES | MODIFY | ATTRIB | CLOSE_WRITE | DELETE_SELF | MOVE_SELF | ONLYDIR;
const MAX_DIRECTORIES: usize = 1024;
// At most 16 product subscriptions can run. Limit each streamed table independently
// so a large first source cannot consume every later source's mark allowance.
const MAX_STREAMED_DIRECTORIES: usize = 4096;
const POLLIN: c_short = 1;

#[repr(C)]
struct PollFd {
    fd: c_int,
    events: c_short,
    revents: c_short,
}

unsafe extern "C" {
    fn inotify_init1(flags: c_int) -> c_int;
    fn inotify_add_watch(fd: c_int, path: *const c_char, mask: u32) -> c_int;
    fn inotify_rm_watch(fd: c_int, wd: c_int) -> c_int;
    fn ioctl(fd: c_int, request: c_ulong, ...) -> c_int;
    fn poll(fds: *mut PollFd, count: c_ulong, timeout_ms: c_int) -> c_int;
}

fn add(events: &File, directory: &File) -> io::Result<c_int> {
    // The only name resolved is the live descriptor in this process's procfs.
    let path = CString::new(format!("/proc/self/fd/{}", directory.as_raw_fd())).unwrap();
    // SAFETY: both descriptors and the NUL-terminated string live across the call.
    let wd = unsafe { inotify_add_watch(events.as_raw_fd(), path.as_ptr(), MASK) };
    if wd == -1 {
        return Err(io::Error::last_os_error());
    }
    Ok(wd)
}

fn remove(events: &File, wd: c_int) -> io::Result<()> {
    // SAFETY: this live inotify instance owns the supplied watch descriptor.
    if unsafe { inotify_rm_watch(events.as_raw_fd(), wd) } == -1 {
        let error = io::Error::last_os_error();
        // EINVAL also means the kernel already retired a deleted inode.
        if error.raw_os_error() != Some(22) {
            return Err(error);
        }
    }
    Ok(())
}

pub(super) struct Stop(Option<PipeWriter>);

impl Stop {
    pub(super) fn signal(&mut self) -> io::Result<()> {
        // Closing the sole writer wakes the poller even in a network-free sandbox.
        self.0.take();
        Ok(())
    }
}

pub(super) struct Backend {
    events: File,
    stop: PipeReader,
    tree: bool,
    pub(super) registration: Arc<Registration>,
}

type Identity = (u64, u64);

fn identity(file: &File) -> io::Result<Identity> {
    let metadata = file.metadata()?;
    Ok((metadata.dev(), metadata.ino()))
}

#[derive(Clone, Copy)]
struct WatchedParent {
    identity: FileIdentity,
    ancestor: Option<c_int>,
}

impl WatchedParent {
    fn root(identity: FileIdentity) -> Self {
        Self {
            identity,
            ancestor: None,
        }
    }

    fn under(parents: &BTreeMap<c_int, Self>, mut wd: c_int, ancestor: c_int) -> bool {
        // Product inventory accepts at most 128 nested directories.
        for _ in 0..=128 {
            if wd == ancestor {
                return true;
            }
            let Some(parent) = parents.get(&wd).and_then(|entry| entry.ancestor) else {
                break;
            };
            wd = parent;
        }
        false
    }
}

pub(super) struct Registration {
    root: Identity,
    // Retaining each registered inode prevents reuse while identities are compared.
    directories: BTreeMap<Identity, File>,
    parents: Mutex<BTreeMap<c_int, WatchedParent>>,
    stream: Option<File>,
}

impl Registration {
    fn add(&mut self, events: &File, directory: &File) -> io::Result<()> {
        let key = identity(directory)?;
        if let std::collections::btree_map::Entry::Vacant(entry) = self.directories.entry(key) {
            let retained = directory.try_clone()?;
            let parent = FileIdentity::from_directory(&retained)?;
            let wd = add(events, &retained)?;
            self.parents
                .get_mut()
                .expect("watch parents poisoned")
                .insert(wd, WatchedParent::root(parent));
            entry.insert(retained);
        }
        Ok(())
    }

    pub(super) fn extend_tree(
        &self,
        root: &File,
        walk: &mut super::DirectoryWalk<'_>,
    ) -> io::Result<bool> {
        let Some(events) = self.stream.as_ref() else {
            return Ok(false);
        };
        if identity(root)? != self.root {
            return Ok(false);
        }
        let root_wd = add(events, root)?;
        let mut selected =
            BTreeMap::from([(FileIdentity::from_directory(root)?.to_bytes(), root_wd)]);
        // The stream's marks hold the inodes. The walk keeps only ancestor
        // directory handles open, even when the source has thousands of children.
        let mut visited = 1;
        let mut full_table = None;
        walk(&mut |child| {
            if visited >= MAX_STREAMED_DIRECTORIES {
                return Err(io::Error::other("native watch tree mark limit reached"));
            }
            visited += 1;
            let identity = child.directory_identity()?;
            let held = child
                .0
                ._parent
                .as_ref()
                .ok_or_else(|| io::Error::other("missing watched parent"))?;
            let ancestor = selected
                .get(&held.directory_identity()?.to_bytes())
                .copied()
                .ok_or_else(|| io::Error::other("watched parent changed during registration"))?;
            let mut parents = self.parents.lock().expect("watch parents poisoned");
            if !parents.contains_key(&ancestor) {
                return Err(io::Error::other(
                    "watched parent detached during registration",
                ));
            }
            if parents.len() >= MAX_STREAMED_DIRECTORIES {
                let known = full_table.get_or_insert_with(|| {
                    parents
                        .values()
                        .map(|parent| parent.identity.to_bytes())
                        .collect::<BTreeSet<_>>()
                });
                if !known.contains(&identity.to_bytes()) {
                    return Err(io::Error::other("native watch tree mark limit reached"));
                }
            }
            let wd = add(events, &child.0.file)?;
            if let Some(old) = parents.get(&wd) {
                if old.identity != identity {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidData,
                        "watch identity changed during registration",
                    ));
                }
            } else {
                if parents.len() >= MAX_STREAMED_DIRECTORIES {
                    remove(events, wd)?;
                    return Err(io::Error::other("native watch tree mark limit reached"));
                }
                parents.insert(
                    wd,
                    WatchedParent {
                        identity,
                        ancestor: Some(ancestor),
                    },
                );
            }
            selected.insert(identity.to_bytes(), wd);
            Ok(())
        })?;
        // Confirm by a second authorized enumeration. Never allocate additional
        // kernel marks in the confirmation pass, even if a path has been replaced.
        let mut confirmed = BTreeSet::from([root_wd]);
        walk(&mut |child| {
            let wd = selected
                .get(&child.directory_identity()?.to_bytes())
                .ok_or_else(|| io::Error::other("watch tree changed during registration"))?;
            confirmed.insert(*wd);
            Ok(())
        })?;
        let parents = self.parents.lock().expect("watch parents poisoned");
        if confirmed.len() != selected.len() || !parents.keys().eq(confirmed.iter()) {
            return Err(io::Error::other("watch tree changed during registration"));
        }
        Ok(true)
    }

    pub(super) fn matches(
        &self,
        root: &File,
        descendants: &[crate::Directory],
    ) -> io::Result<bool> {
        if descendants.len() >= MAX_DIRECTORIES || identity(root)? != self.root {
            return Ok(false);
        }
        let mut current = BTreeSet::from([self.root]);
        for directory in descendants {
            current.insert(identity(&directory.0.file)?);
        }
        Ok(self.directories.keys().eq(current.iter()))
    }
}

pub(super) fn prepare(
    directory: &File,
    scope: Scope<'_>,
    shared: &Shared,
) -> io::Result<(Stop, Backend)> {
    // SAFETY: the flags are valid for inotify_init1 on the supported Linux targets.
    let fd = unsafe { inotify_init1(CLOEXEC | NONBLOCK) };
    if fd == -1 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: success transfers the sole owned descriptor to this File.
    let events = unsafe { File::from_raw_fd(fd) };
    let mut registration = Registration {
        root: identity(directory)?,
        directories: BTreeMap::new(),
        parents: Mutex::default(),
        stream: None,
    };
    registration.add(&events, directory)?;
    let tree = !matches!(scope, Scope::Direct);
    if let Scope::StreamedTree { walk, incomplete } = scope {
        registration.stream = Some(events.try_clone()?);
        let covered = registration.extend_tree(directory, walk);
        if !matches!(covered, Ok(true)) {
            let error = covered
                .err()
                .unwrap_or_else(|| io::Error::other("watch tree changed during registration"));
            if error.kind() == io::ErrorKind::Interrupted {
                return Err(error);
            }
            *incomplete = Some(error);
            shared.record(Reason::CoverageIncomplete);
        }
    } else if let Scope::Tree { descendants, .. } = scope {
        let remaining = MAX_DIRECTORIES - 1;
        let mut incomplete = descendants.len() > remaining;
        for child in descendants.iter().take(remaining) {
            // A failing directory leaves the other established watches usable.
            incomplete |= registration.add(&events, &child.0.file).is_err();
        }
        if incomplete {
            shared.record(Reason::CoverageIncomplete);
        }
    }
    let (stop, sender) = io::pipe()?;
    Ok((
        Stop(Some(sender)),
        Backend {
            events,
            stop,
            tree,
            registration: Arc::new(registration),
        },
    ))
}

fn decode(
    mut data: &[u8],
    tree: bool,
    parents: &mut BTreeMap<c_int, WatchedParent>,
    shared: &Shared,
    stream: Option<&File>,
) -> io::Result<()> {
    while !data.is_empty() {
        let header = data
            .get(..16)
            .ok_or_else(|| io::Error::other("truncated inotify header"))?;
        let mask = u32::from_ne_bytes(header[4..8].try_into().unwrap());
        let name_len = u32::from_ne_bytes(header[12..16].try_into().unwrap()) as usize;
        let bytes = data
            .get(16..16 + name_len)
            .ok_or_else(|| io::Error::other("truncated inotify name"))?;
        let wd = c_int::from_ne_bytes(header[..4].try_into().unwrap());
        data = &data[16 + name_len..];
        if mask & Q_OVERFLOW == 0 && !parents.contains_key(&wd) {
            // The queue may already contain moves or writes from a subtree
            // whose entire registration was retired by an earlier record.
            continue;
        }
        let lost = mask & (DELETE_SELF | MOVE_SELF | UNMOUNT | IGNORED) != 0;
        let descendant = parents
            .get(&wd)
            .is_some_and(|parent| parent.ancestor.is_some());
        if lost {
            if stream.is_some() || descendant {
                // Inotify follows a moved inode outside the source. Release the
                // entire detached subtree, including its kernel quota, before
                // interpreting any later named changes in this same queue.
                let retired: Vec<_> = parents
                    .keys()
                    .copied()
                    .filter(|child| WatchedParent::under(parents, *child, wd))
                    .collect();
                for child in retired {
                    parents.remove(&child);
                    if let Some(events) = stream {
                        remove(events, child)?;
                    }
                }
            } else {
                parents.remove(&wd);
            }
        }
        if mask & (MODIFY | ATTRIB) != 0
            && mask & ISDIR == 0
            && let Some(names) = shared.baselines.as_ref()
            && let Some(parent) = parents.get(&wd)
            && let Some(end) = bytes.iter().position(|byte| *byte == 0)
        {
            // Comparison only. A writable close alone does not establish a change.
            names.modified(parent.identity, std::ffi::OsStr::from_bytes(&bytes[..end]));
        }
        let reason = if mask & Q_OVERFLOW != 0 {
            Reason::NativeOverflow
        } else if lost && descendant {
            Reason::TreeChanged
        } else if lost {
            Reason::WatchLost
        } else if tree && mask & ISDIR != 0 && mask & NAMES != 0 {
            Reason::TreeChanged
        } else {
            Reason::Changed
        };
        shared.record(reason);
    }
    Ok(())
}

impl Backend {
    fn drain_baselines(&mut self, buffer: &mut [u8], shared: &Shared) -> io::Result<()> {
        if shared.baselines.is_none() {
            return Ok(());
        }
        // FIONREAD takes a snapshot of the bytes already queued on this inotify
        // fd. A busy producer cannot extend this shutdown boundary indefinitely.
        let mut queued: c_int = 0;
        // SAFETY: this live inotify descriptor accepts FIONREAD and receives
        // a writable pointer to exactly one initialized native int.
        if unsafe { ioctl(self.events.as_raw_fd(), 0x541b, &raw mut queued) } == -1 {
            return Err(io::Error::last_os_error());
        }
        let mut remaining =
            usize::try_from(queued).map_err(|_| io::Error::other("invalid inotify queue size"))?;
        while remaining != 0 {
            match self.events.read(buffer) {
                Ok(0) => return Err(io::Error::other("inotify queue closed during drain")),
                Ok(n) => {
                    decode(
                        &buffer[..n],
                        self.tree,
                        &mut self
                            .registration
                            .parents
                            .lock()
                            .expect("watch parents poisoned"),
                        shared,
                        self.registration.stream.as_ref(),
                    )?;
                    remaining = remaining.saturating_sub(n);
                }
                Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                Err(error) => return Err(error),
            }
        }
        Ok(())
    }

    pub(super) fn run(mut self, shared: &Shared, ready: SyncSender<()>) -> io::Result<()> {
        ready
            .send(())
            .map_err(|_| io::Error::other("watch owner exited"))?;
        let mut fds = [
            PollFd {
                fd: self.stop.as_raw_fd(),
                events: POLLIN,
                revents: 0,
            },
            PollFd {
                fd: self.events.as_raw_fd(),
                events: POLLIN,
                revents: 0,
            },
        ];
        let mut buffer = [0u8; 8192];
        loop {
            // SAFETY: poll may update only these two initialized live descriptors' revents.
            if unsafe { poll(fds.as_mut_ptr(), 2, -1) } == -1 {
                let error = io::Error::last_os_error();
                if error.kind() == io::ErrorKind::Interrupted {
                    continue;
                }
                return Err(error);
            }
            if fds[0].revents != 0 {
                return self.drain_baselines(&mut buffer, shared);
            }
            if fds[1].revents != POLLIN {
                return Err(io::Error::other("inotify subscription became unavailable"));
            }
            match self.events.read(&mut buffer) {
                Ok(0) => return Err(io::Error::other("inotify subscription closed")),
                Ok(len) => decode(
                    &buffer[..len],
                    self.tree,
                    &mut self
                        .registration
                        .parents
                        .lock()
                        .expect("watch parents poisoned"),
                    shared,
                    self.registration.stream.as_ref(),
                )?,
                Err(e)
                    if matches!(
                        e.kind(),
                        io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                    ) => {}
                Err(e) => return Err(e),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn linux_kernel_overflow_record_survives_full_application_queue() {
        let shared = Shared::new(1);
        shared.record(Reason::Changed);
        let mut header = [0; 16];
        header[..4].copy_from_slice(&(-1i32).to_ne_bytes());
        header[4..8].copy_from_slice(&Q_OVERFLOW.to_ne_bytes());
        decode(&header, true, &mut BTreeMap::new(), &shared, None).unwrap();
        let state = shared.state.lock().unwrap().snapshot;
        assert!(state.contains(Reason::NativeOverflow));
        assert!(state.contains(Reason::QueueFull));
        assert!(state.requires_registration);
        assert_eq!(state.queued, 1);
    }

    #[test]
    fn only_a_named_edit_in_its_registered_parent_marks_a_live_baseline() {
        let first = FileIdentity { volume: 5, file: 9 };
        let other = FileIdentity {
            volume: 5,
            file: 10,
        };
        let photo = FileIdentity {
            volume: 5,
            file: 22,
        };
        let mut parents = BTreeMap::from([
            (1, WatchedParent::root(first)),
            (2, WatchedParent::root(other)),
        ]);
        let names = Arc::new(super::super::BaselineChanges::default());
        let mark = names.track(std::path::Path::new("one/photo.jpg"), first, photo);
        let sibling = names.track(std::path::Path::new("two/photo.jpg"), other, photo);
        assert!(names.finish_initial());
        let mut shared = Shared::new(1);
        shared.baselines = Some(Arc::clone(&names));
        let mut send = |wd: i32, mask: u32, name: &[u8]| {
            let mut record = [0; 16].to_vec();
            record[..4].copy_from_slice(&wd.to_ne_bytes());
            record[4..8].copy_from_slice(&mask.to_ne_bytes());
            record[12..16].copy_from_slice(&((name.len() + 1) as u32).to_ne_bytes());
            record.extend_from_slice(name);
            record.push(0);
            decode(&record, true, &mut parents, &shared, None).unwrap();
        };
        send(1, CLOSE_WRITE, b"photo.jpg");
        send(1, ATTRIB | ISDIR, b"photo.jpg");
        send(1, MODIFY, b"unknown.jpg");
        send(3, MODIFY, b"photo.jpg");
        assert!(!mark.was_modified(first, photo));
        send(1, MODIFY, b"photo.jpg");
        assert!(mark.was_modified(first, photo));
        assert!(!mark.was_modified(other, photo));
        assert!(!mark.was_modified(first, other));
        assert!(!sibling.was_modified(other, photo));
        send(2, ATTRIB, b"photo.jpg");
        assert!(sibling.was_modified(other, photo));
        drop(mark);
        names.prune();
        let fresh = names.track(std::path::Path::new("one/photo.jpg"), first, photo);
        assert!(!fresh.was_modified(first, photo));
        assert!(
            shared
                .state
                .lock()
                .unwrap()
                .snapshot
                .contains(Reason::QueueFull)
        );
    }

    #[test]
    fn moving_a_directory_does_not_attribute_its_descendants_writes_to_a_replacement() {
        let root = FileIdentity { volume: 5, file: 1 };
        let original = FileIdentity { volume: 5, file: 2 };
        let nested = FileIdentity { volume: 5, file: 3 };
        let replacement = FileIdentity { volume: 5, file: 4 };
        let photo = FileIdentity { volume: 5, file: 9 };
        let names = Arc::new(super::super::BaselineChanges::default());
        let path = std::path::Path::new("source/deep/photo.jpg");
        let before = names.track(path, nested, photo);
        let after = names.track(path, replacement, photo);
        let mut shared = Shared::new(1);
        shared.baselines = Some(names);
        let mut parents = BTreeMap::from([
            (1, WatchedParent::root(root)),
            (
                2,
                WatchedParent {
                    identity: original,
                    ancestor: Some(1),
                },
            ),
            (
                3,
                WatchedParent {
                    identity: nested,
                    ancestor: Some(2),
                },
            ),
            (
                4,
                WatchedParent {
                    identity: replacement,
                    ancestor: Some(1),
                },
            ),
        ]);
        let mut event = |wd: i32, mask: u32, name: &[u8]| {
            let mut record = vec![0; 16];
            record[..4].copy_from_slice(&wd.to_ne_bytes());
            record[4..8].copy_from_slice(&mask.to_ne_bytes());
            record[12..16].copy_from_slice(&(name.len() as u32).to_ne_bytes());
            record.extend_from_slice(name);
            decode(&record, true, &mut parents, &shared, None).unwrap();
        };
        event(2, MOVE_SELF, b"");
        event(3, MOVE_SELF, b"");
        event(3, MODIFY, b"photo.jpg\0");
        assert!(!shared.state.lock().unwrap().provider_lost);
        assert!(!before.was_modified(nested, photo));
        assert!(!after.was_modified(replacement, photo));
        event(4, MODIFY, b"photo.jpg\0");
        assert!(after.was_modified(replacement, photo));
    }

    #[test]
    fn stop_decodes_the_record_already_waiting_before_the_provider_can_run() {
        use std::{io::Write, os::fd::OwnedFd, path::Path};
        let parent = FileIdentity { volume: 5, file: 8 };
        let file = FileIdentity {
            volume: 5,
            file: 12,
        };
        let names = Arc::new(super::super::BaselineChanges::default());
        let mark = names.track(Path::new("photo.jpg"), parent, file);
        let mut shared = Shared::new(1);
        shared.baselines = Some(names);
        let (reader, mut writer) = io::pipe().unwrap();
        let name = b"photo.jpg\0";
        let mut record = vec![0; 16];
        record[..4].copy_from_slice(&2i32.to_ne_bytes());
        record[4..8].copy_from_slice(&MODIFY.to_ne_bytes());
        record[12..16].copy_from_slice(&(name.len() as u32).to_ne_bytes());
        record.extend_from_slice(name);
        writer.write_all(&record).unwrap();
        let (stop, sender) = io::pipe().unwrap();
        drop(sender);
        let backend = Backend {
            events: File::from(OwnedFd::from(reader)),
            stop,
            tree: false,
            registration: Arc::new(Registration {
                root: (0, 0),
                directories: BTreeMap::new(),
                parents: Mutex::new(BTreeMap::from([(2, WatchedParent::root(parent))])),
                stream: None,
            }),
        };
        let (ready, _receiver) = std::sync::mpsc::sync_channel(1);
        backend.run(&shared, ready).unwrap();
        assert!(mark.was_modified(parent, file));
    }

    #[test]
    fn exit_timeout_reaches_the_caller_while_the_native_provider_still_owns_its_resources() {
        use std::{sync::mpsc, thread, time::Duration};
        let (_stop_read, stop_write) = io::pipe().unwrap();
        let (release, blocked) = mpsc::channel();
        let (done, finished) = mpsc::channel();
        let (retired, retired_rx) = mpsc::channel();
        let provider = thread::spawn(move || {
            blocked.recv().unwrap();
            let _ = done.send(());
            retired.send(()).unwrap();
            Ok(())
        });
        let watch = super::super::Watch {
            shared: Arc::new(Shared::new(1)),
            stop: Stop(Some(stop_write)),
            done: finished,
            thread: Some(provider),
            registration: Arc::new(Registration {
                root: (0, 0),
                directories: BTreeMap::new(),
                parents: Mutex::default(),
                stream: None,
            }),
        };
        let (outcome, received) = mpsc::channel();
        let caller = thread::spawn(move || {
            outcome
                .send(watch.finish_baselines_on_exit(Duration::from_millis(10)))
                .unwrap()
        });
        let before_release = received.recv_timeout(Duration::from_secs(2));
        release.send(()).unwrap();
        caller.join().unwrap();
        retired_rx.recv_timeout(Duration::from_secs(2)).unwrap();
        assert_eq!(
            before_release.unwrap().unwrap_err().kind(),
            io::ErrorKind::TimedOut
        );
    }

    #[test]
    fn exit_reports_a_native_overflow_even_after_the_provider_finishes() {
        use std::{sync::mpsc, time::Duration};
        let (_reader, writer) = io::pipe().unwrap();
        let (_done, finished) = mpsc::channel();
        let shared = Shared::new(1);
        let mut record = [0; 16];
        record[..4].copy_from_slice(&(-1i32).to_ne_bytes());
        record[4..8].copy_from_slice(&Q_OVERFLOW.to_ne_bytes());
        decode(&record, false, &mut BTreeMap::new(), &shared, None).unwrap();
        let watch = super::super::Watch {
            shared: Arc::new(shared),
            stop: Stop(Some(writer)),
            done: finished,
            thread: None,
            registration: Arc::new(Registration {
                root: (0, 0),
                directories: BTreeMap::new(),
                parents: Mutex::default(),
                stream: None,
            }),
        };
        assert!(
            watch
                .finish_baselines_on_exit(Duration::ZERO)
                .unwrap_err()
                .to_string()
                .contains("overflow")
        );
    }

    #[test]
    fn malformed_record_is_reported() {
        let mut record = [0; 16];
        record[12..16].copy_from_slice(&12u32.to_ne_bytes());
        assert!(decode(&record, false, &mut BTreeMap::new(), &Shared::new(1), None).is_err());
    }
}
