//! Observe both destruction of a mapped inode and removal of its exact parent
//! entry on the same inotify queue. The kernel can destroy the inode before
//! the parent event, or after it when another process still holds a reader.
use std::collections::HashMap;
use std::ffi::{CString, OsStr, c_char, c_int};
use std::fs::File;
use std::io::{self, Read};
use std::os::fd::{AsRawFd, FromRawFd};
use std::os::unix::ffi::OsStrExt;
use std::sync::{Arc, Mutex, Weak};

const NONBLOCK: c_int = 0o4000;
const CLOEXEC: c_int = 0o2000000;
const MODIFY: u32 = 0x02;
const ATTRIB: u32 = 0x04;
const FROM: u32 = 0x40;
const TO: u32 = 0x80;
const CREATE: u32 = 0x100;
const DELETE: u32 = 0x200;
const DELETE_SELF: u32 = 0x400;
const MOVE_SELF: u32 = 0x800;
const OVERFLOW: u32 = 0x4000;
const IGNORED: u32 = 0x8000;
const MASK_CREATE: u32 = 0x1000_0000;
const MAX_WATCHES: usize = 32_768;

unsafe extern "C" {
    fn inotify_init1(flags: c_int) -> c_int;
    fn inotify_add_watch(fd: c_int, path: *const c_char, mask: u32) -> c_int;
    fn inotify_rm_watch(fd: c_int, wd: c_int) -> c_int;
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Phase {
    Watching,
    SawDelete,
    Removed,
    Revoked,
}

struct FileWatch {
    parent: c_int,
    name: Arc<OsStr>,
    phase: Phase,
    name_deleted: bool,
}

struct Parent {
    identity: [u8; 24],
    names: HashMap<Arc<OsStr>, c_int>,
}

struct Queue {
    events: File,
    generation: Arc<()>,
    watches: HashMap<c_int, FileWatch>,
    parents: HashMap<c_int, Parent>,
    parent_ids: HashMap<[u8; 24], c_int>,
    highest: c_int,
}

impl Queue {
    fn new() -> io::Result<Self> {
        // SAFETY: inotify_init1 takes flags and returns a newly owned descriptor.
        let fd = unsafe { inotify_init1(NONBLOCK | CLOEXEC) };
        if fd < 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(Self {
            // SAFETY: fd is the successful result above and has one owner.
            events: unsafe { File::from_raw_fd(fd) },
            generation: Arc::new(()),
            watches: HashMap::new(),
            parents: HashMap::new(),
            parent_ids: HashMap::new(),
            highest: 0,
        })
    }

    fn record(&mut self, wd: c_int, mask: u32, name: &[u8]) -> io::Result<()> {
        if mask & OVERFLOW != 0 || wd <= 0 {
            return Err(io::Error::other("inode watch event history was lost"));
        }
        // A dropped token can leave an IGNORED record queued. A descriptor
        // number is never admitted twice on the same queue.
        if let Some(parent) = self.parents.get(&wd) {
            if name.is_empty() {
                return Err(io::Error::other("inode watch parent changed"));
            }
            if let Some(file) = parent.names.get(OsStr::from_bytes(name)) {
                let file = self.watches.get_mut(file).expect("registered child");
                if (mask == DELETE || mask == FROM) && !file.name_deleted {
                    file.name_deleted = true;
                } else {
                    file.phase = Phase::Revoked;
                }
            }
        } else if let Some(file) = self.watches.get_mut(&wd) {
            file.phase = match (file.phase, mask) {
                // A move or link-count change leaves the observed object alive.
                // Only its eventual destruction can authorize the soft trash.
                (Phase::Watching, ATTRIB | MOVE_SELF) => Phase::Watching,
                (Phase::Watching, DELETE_SELF) => Phase::SawDelete,
                (Phase::SawDelete, IGNORED) => Phase::Removed,
                _ => Phase::Revoked,
            };
        }
        Ok(())
    }

    fn drain(&mut self) -> io::Result<()> {
        if self.highest < 0 {
            return Err(io::Error::other("inode watch descriptor was reused"));
        }
        let mut buf = [0; 4096];
        // Fail closed on sustained load; do not hold the scan thread indefinitely.
        for _ in 0..128 {
            let size = match self.events.read(&mut buf) {
                Ok(0) => return Err(io::Error::other("inode watch queue closed")),
                Ok(size) => size,
                Err(e) if e.kind() == io::ErrorKind::WouldBlock => return Ok(()),
                Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                Err(e) => return Err(e),
            };
            let mut records = &buf[..size];
            while !records.is_empty() {
                let (record, rest) = records
                    .split_at_checked(16)
                    .ok_or_else(|| io::Error::other("truncated inode watch record"))?;
                let len = u32::from_ne_bytes(record[12..16].try_into().unwrap()) as usize;
                let (raw_name, rest) = rest
                    .split_at_checked(len)
                    .ok_or_else(|| io::Error::other("truncated inode watch name"))?;
                let name = raw_name.split(|&b| b == 0).next().unwrap_or_default();
                let wd = i32::from_ne_bytes(record[..4].try_into().unwrap());
                let mask = u32::from_ne_bytes(record[4..8].try_into().unwrap());
                self.record(wd, mask, name)?;
                records = rest;
            }
        }
        Err(io::Error::other("inode watch queue exceeds drain budget"))
    }

    fn attach(&mut self, handle: &File, mask: u32) -> io::Result<c_int> {
        let path = CString::new(format!("/proc/self/fd/{}", handle.as_raw_fd())).unwrap();
        // SAFETY: queue, held object and its procfs descriptor name live
        // through registration. MASK_CREATE refuses to steal an active mark.
        let wd = unsafe {
            inotify_add_watch(self.events.as_raw_fd(), path.as_ptr(), MASK_CREATE | mask)
        };
        if wd < 0 {
            return Err(io::Error::last_os_error());
        }
        if wd <= self.highest {
            // Even unread records from a retired watch could address this
            // number after kernel wrap. Retire the entire instance.
            self.highest = -1;
            return Err(io::Error::other("inode watch descriptor was reused"));
        }
        self.highest = wd;
        Ok(wd)
    }

    fn detach(&self, wd: c_int) -> io::Result<()> {
        // SAFETY: the queue is open, and wd came from its own inotify_add_watch.
        let result = unsafe { inotify_rm_watch(self.events.as_raw_fd(), wd) };
        if result == -1 {
            let error = io::Error::last_os_error();
            if error.raw_os_error() != Some(22) {
                return Err(error);
            }
            // EINVAL also means the kernel already removed the mark.
        }
        Ok(())
    }

    fn release_parent_if_empty(&mut self, parent: c_int) -> io::Result<()> {
        if self.parents[&parent].names.is_empty() {
            let unused = self.parents.remove(&parent).expect("unused parent mark");
            self.parent_ids.remove(&unused.identity);
            self.detach(parent)?;
        }
        Ok(())
    }

    fn release(&mut self, wd: c_int) -> io::Result<()> {
        if let Some(watch) = self.watches.remove(&wd) {
            self.parents
                .get_mut(&watch.parent)
                .expect("registered parent")
                .names
                .remove(&watch.name);
            self.detach(wd)?;
            self.release_parent_if_empty(watch.parent)?;
        }
        Ok(())
    }

    fn register(&mut self, file: &File, parent: &File, name: &OsStr) -> io::Result<c_int> {
        require_named(file, parent, name)?;
        if self.parents.len() + self.watches.len() + 2 > MAX_WATCHES {
            return Err(io::Error::other("inode watch budget exhausted"));
        }
        let identity = crate::native::info(parent)?.identity.to_bytes();
        let parent_wd = match self.parent_ids.get(&identity) {
            Some(&wd) => wd,
            None => {
                let wd = self.attach(
                    parent,
                    FROM | TO | CREATE | DELETE | MOVE_SELF | DELETE_SELF,
                )?;
                self.parents.insert(
                    wd,
                    Parent {
                        identity,
                        names: HashMap::new(),
                    },
                );
                self.parent_ids.insert(identity, wd);
                wd
            }
        };
        if self.parents[&parent_wd].names.contains_key(name) {
            return Err(io::Error::new(
                io::ErrorKind::AlreadyExists,
                "inode watch name is already in use",
            ));
        }
        let wd = match self.attach(file, MODIFY | ATTRIB | DELETE_SELF | MOVE_SELF) {
            Ok(wd) => wd,
            Err(error) => {
                self.release_parent_if_empty(parent_wd)?;
                return Err(error);
            }
        };
        let name: Arc<OsStr> = Arc::from(name);
        self.parents
            .get_mut(&parent_wd)
            .expect("registered parent")
            .names
            .insert(name.clone(), wd);
        self.watches.insert(
            wd,
            FileWatch {
                parent: parent_wd,
                name: name.clone(),
                phase: Phase::Watching,
                name_deleted: false,
            },
        );
        if let Err(error) = require_named(file, parent, &name) {
            self.release(wd)?;
            return Err(error);
        }
        Ok(wd)
    }
}

type Shared = Mutex<Option<Queue>>;

pub(crate) struct Pool(Arc<Shared>);

pub(crate) struct Token {
    pool: Weak<Shared>,
    generation: Arc<()>,
    wd: c_int,
}

fn require_named(file: &File, parent: &File, name: &OsStr) -> io::Result<()> {
    crate::validate_child(name)?;
    let held = crate::native::info(file)?;
    let entry = crate::native::entry_info(parent, name)?;
    if held.kind != crate::EntryKind::File
        || held.identity != entry.identity
        || held.links != 1
        || entry.links != 1
    {
        return Err(io::Error::other(
            "expected the named single-link regular file",
        ));
    }
    Ok(())
}

impl Pool {
    pub(crate) fn new() -> io::Result<Self> {
        Ok(Self(Arc::new(Mutex::new(Some(Queue::new()?)))))
    }

    pub(crate) fn observe(&self, file: &File, parent: &File, name: &OsStr) -> io::Result<Token> {
        let mut slot = self.0.lock().expect("inode watch pool poisoned");
        if slot.is_none() {
            *slot = Some(Queue::new()?);
        }
        let queue = slot.as_mut().expect("open inode watch queue");
        if let Err(error) = queue.drain() {
            *slot = None;
            return Err(error);
        }
        let wd = queue.register(file, parent, name)?;
        Ok(Token {
            pool: Arc::downgrade(&self.0),
            generation: queue.generation.clone(),
            wd,
        })
    }
}

impl Token {
    fn is(&self, phase: Phase) -> io::Result<bool> {
        let Some(pool) = self.pool.upgrade() else {
            return Ok(false);
        };
        let mut slot = pool.lock().expect("inode watch pool poisoned");
        let Some(queue) = slot
            .as_mut()
            .filter(|q| Arc::ptr_eq(&q.generation, &self.generation))
        else {
            return Ok(false);
        };
        if let Err(error) = queue.drain() {
            *slot = None;
            return Err(error);
        }
        Ok(queue.watches.get(&self.wd).is_some_and(|watch| {
            watch.phase == phase && watch.name_deleted == (phase == Phase::Removed)
        }))
    }

    pub(crate) fn active(&self) -> io::Result<bool> {
        self.is(Phase::Watching)
    }

    pub(crate) fn unlinked(&self) -> io::Result<bool> {
        self.is(Phase::Removed)
    }
}

impl Drop for Token {
    fn drop(&mut self) {
        if let Some(pool) = self.pool.upgrade() {
            let mut slot = pool.lock().expect("inode watch pool poisoned");
            if let Some(queue) = slot.as_mut()
                && Arc::ptr_eq(&queue.generation, &self.generation)
                && queue.release(self.wd).is_err()
            {
                *slot = None;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::test_support::Synthetic;
    use std::{fs, path::Path};

    fn observe(pool: &Pool, path: &Path) -> Token {
        fs::write(path, b"photo").unwrap();
        pool.observe(
            &File::open(path).unwrap(),
            &File::open(path.parent().unwrap()).unwrap(),
            path.file_name().unwrap(),
        )
        .unwrap()
    }

    #[test]
    fn only_a_continuously_observed_unlink_is_credited() {
        let dir = Synthetic::new();
        let pool = Pool::new().unwrap();
        let real = dir.0.join("original");
        let moved = dir.0.join("moved");
        let changed = dir.0.join("changed");
        let removal = observe(&pool, &real);
        let rename = observe(&pool, &moved);
        let write = observe(&pool, &changed);
        assert!(removal.active().unwrap());
        fs::remove_file(real).unwrap();
        fs::rename(moved, dir.0.join("outside")).unwrap();
        assert!(!rename.unlinked().unwrap());
        fs::remove_file(dir.0.join("outside")).unwrap();
        fs::write(&changed, b"other").unwrap();
        fs::remove_file(changed).unwrap();
        assert!(removal.unlinked().unwrap());
        assert!(rename.unlinked().unwrap());
        assert!(!write.unlinked().unwrap());
        assert!(!write.active().unwrap());
    }

    #[test]
    fn the_last_external_link_must_disappear_before_removal_is_confirmed() {
        let dir = Synthetic::new();
        let pool = Pool::new().unwrap();
        let file = dir.0.join("original");
        let token = observe(&pool, &file);
        let parent = File::open(&dir.0).unwrap();
        assert!(
            pool.observe(&File::open(&file).unwrap(), &parent, OsStr::new("original"))
                .is_err()
        );
        let outside = dir.0.join("outside");
        fs::create_dir(&outside).unwrap();
        let alias = outside.join("alias");
        fs::hard_link(&file, &alias).unwrap();
        fs::remove_file(file).unwrap();
        assert!(!token.unlinked().unwrap());
        fs::remove_file(alias).unwrap();
        assert!(token.unlinked().unwrap());

        let another = dir.0.join("another");
        let burst = observe(&pool, &another);
        let other_link = outside.join("last-link");
        fs::hard_link(&another, &other_link).unwrap();
        fs::remove_file(another).unwrap();
        fs::remove_file(other_link).unwrap();
        assert!(burst.unlinked().unwrap());
    }

    #[test]
    fn unrelated_names_do_not_cancel_multiple_deletions_or_a_delayed_last_close() {
        let dir = Synthetic::new();
        let pool = Pool::new().unwrap();
        let names = ["first", "second", "third"].map(|name| dir.0.join(name));
        let tokens = names.each_ref().map(|name| observe(&pool, name));
        let reader = File::open(&names[1]).unwrap();
        for name in names {
            fs::remove_file(name).unwrap();
        }
        assert!(tokens[0].unlinked().unwrap());
        assert!(!tokens[1].unlinked().unwrap());
        assert!(tokens[2].unlinked().unwrap());
        drop(reader);
        assert!(tokens[1].unlinked().unwrap());
    }

    #[test]
    fn an_old_queue_cannot_remove_a_new_registration() {
        let dir = Synthetic::new();
        let pool = Pool::new().unwrap();
        let token = observe(&pool, &dir.0.join("prior"));
        let nested = dir.0.join("subdir");
        fs::create_dir(&nested).unwrap();
        let nested_token = observe(&pool, &nested.join("original"));
        let moved = dir.0.join("moved");
        fs::rename(&nested, &moved).unwrap();
        fs::remove_file(moved.join("original")).unwrap();
        assert!(nested_token.unlinked().is_err());
        assert!(!token.unlinked().unwrap());
        let fresh_path = dir.0.join("next");
        let fresh = observe(&pool, &fresh_path);
        drop(token);
        fs::remove_file(fresh_path).unwrap();
        assert!(fresh.unlinked().unwrap());
    }

    #[test]
    fn a_lost_event_stream_revokes_all_outstanding_tokens() {
        let dir = Synthetic::new();
        let pool = Pool::new().unwrap();
        let file = dir.0.join("photo");
        let token = observe(&pool, &file);
        fs::remove_file(file).unwrap();
        {
            let mut slot = pool.0.lock().unwrap();
            let queue = slot.as_mut().unwrap();
            assert!(queue.record(-1, OVERFLOW, &[]).is_err());
            // Exercise the same replacement performed when the kernel reuses a
            // descriptor with a still-live token and outstanding notifications.
            queue.highest = i32::MAX;
        }
        let other = dir.0.join("unrelated");
        fs::write(&other, b"photo").unwrap();
        assert!(
            pool.observe(
                &File::open(&other).unwrap(),
                &File::open(&dir.0).unwrap(),
                other.file_name().unwrap()
            )
            .is_err()
        );
        assert!(token.unlinked().is_err());
        assert!(!token.unlinked().unwrap());
    }
}
