//! Claim the shipping Unix launch endpoint in one private Linux runtime directory.
//!
//! The lease covers cooperating processes looking up this exact endpoint. It
//! carries no authority to change a profile or to assume a legacy worker drained.
use std::fs::{self, File};
use std::io;
use std::net::Shutdown;
use std::os::fd::{AsRawFd, OwnedFd};
use std::os::unix::fs::{FileTypeExt, MetadataExt, OpenOptionsExt};
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::{Component, Path, PathBuf};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::thread::{self, JoinHandle};
use std::time::{Duration, SystemTime};

const ENDPOINT: &str = "immich-folder-watch.sock";

fn current_uid() -> io::Result<u32> {
    // Read the calling thread's effective UID, independent of file ownership,
    // environment strings or the dumpable flag of the process.
    let status = fs::read_to_string("/proc/thread-self/status")?;
    status
        .lines()
        .find_map(|line| line.strip_prefix("Uid:"))
        .and_then(|values| values.split_ascii_whitespace().nth(1))
        .and_then(|value| value.parse().ok())
        .ok_or_else(|| io::Error::other("Cannot identify the current effective UID"))
}

fn identity(info: &fs::Metadata) -> (u64, u64) {
    (info.dev(), info.ino())
}

fn pin(path: &Path) -> io::Result<File> {
    // Linux O_PATH pins a filesystem node without opening any socket or FIFO for I/O.
    const O_PATH: i32 = 0x200000;
    #[cfg(target_arch = "x86_64")]
    const O_NOFOLLOW: i32 = 0x20000;
    #[cfg(target_arch = "aarch64")]
    const O_NOFOLLOW: i32 = 0x8000;
    File::options()
        .read(true)
        .custom_flags(O_PATH | O_NOFOLLOW)
        .open(path)
}

fn check_anchor(path: &Path, directory: &fs::Metadata) -> io::Result<()> {
    let anchor = fs::metadata(path)?;
    if !anchor.is_dir() || identity(&anchor) != identity(directory) {
        return Err(io::Error::other(
            "Cannot resolve the private runtime directory through its handle",
        ));
    }
    Ok(())
}

fn private_runtime(path: &Path, uid: u32) -> io::Result<File> {
    let mut components = path.components();
    if components.next() != Some(Component::RootDir) || components.clone().next().is_none() {
        return Err(io::Error::other(
            "Expected an absolute, existing private runtime directory",
        ));
    }
    let mut dir = pin(Path::new("/"))?;
    for component in components {
        let Component::Normal(name) = component else {
            return Err(io::Error::other("Invalid runtime directory component"));
        };
        let metadata = dir.metadata()?;
        if !metadata.is_dir()
            || (metadata.uid() != 0 && metadata.uid() != uid)
            || (metadata.mode() & 0o022 != 0 && metadata.mode() & 0o1000 == 0)
        {
            return Err(io::Error::other("Untrusted runtime directory ancestor"));
        }
        dir = pin(&PathBuf::from(format!("/proc/self/fd/{}", dir.as_raw_fd())).join(name))?;
    }
    let leaf = dir.metadata()?;
    if !leaf.is_dir() || leaf.uid() != uid || leaf.mode() & 0o777 != 0o700 {
        return Err(io::Error::other(
            "Expected a private current-user runtime directory",
        ));
    }
    Ok(dir)
}

/// An open directory selected for the released application's normal socket lookup.
pub struct LegacyRuntime {
    path: PathBuf,
    directory: File,
    uid: u32,
}

impl LegacyRuntime {
    /// Inspect this specific runtime directory. The caller establishes which
    /// launch paths refer to it; ownership and each path component are checked here.
    pub fn open(path: &Path) -> io::Result<Self> {
        let uid = current_uid()?;
        std::os::unix::net::SocketAddr::from_pathname(path.join(ENDPOINT))?;
        Ok(Self {
            path: path.to_owned(),
            directory: private_runtime(path, uid)?,
            uid,
        })
    }

    fn verify(&self) -> io::Result<()> {
        let named = private_runtime(&self.path, self.uid)?.metadata()?;
        let opened = self.directory.metadata()?;
        if identity(&named) != identity(&opened) {
            return Err(io::Error::other("The selected runtime directory changed"));
        }
        check_anchor(&self.anchor(), &opened)
    }
    fn anchor(&self) -> PathBuf {
        PathBuf::from(format!("/proc/self/fd/{}", self.directory.as_raw_fd()))
    }

    /// Publish an already-listening socket without replacing any existing entry.
    pub fn claim(self) -> io::Result<LegacyEndpoint> {
        self.claim_at(SystemTime::now())
    }

    fn claim_at(self, time: SystemTime) -> io::Result<LegacyEndpoint> {
        let timestamp = time
            .duration_since(SystemTime::UNIX_EPOCH)
            .map_err(io::Error::other)?
            .as_nanos();
        self.verify()?;
        let anchor = self.anchor();
        // Concurrent claims can read the same clock tick. Each owns a distinct
        // directory descriptor until its staged name has been removed.
        let staged = anchor.join(format!(
            ".ifw-listener-{}-{}-{timestamp:x}",
            std::process::id(),
            self.directory.as_raw_fd()
        ));
        let public = anchor.join(ENDPOINT);
        // Bind and listen at an exclusive staging name. The old store reclaims a
        // visible bound socket on ECONNREFUSED, including the interval before listen.
        let listener = UnixListener::bind(&staged)?;
        // A listener has a separate socketfs inode. Pin the filesystem socket before
        // publishing or removing any name. A failure here leaves the unpublished name alone.
        let created = fs::symlink_metadata(&staged)?;
        let node = pin(&staged)?;
        if !created.file_type().is_socket() || identity(&node.metadata()?) != identity(&created) {
            return Err(io::Error::other(
                "The unpublished listener changed before it could be pinned",
            ));
        }
        let mut guard = LegacyEndpoint {
            runtime: self,
            node,
            staged: Some(staged.clone()),
            public: None,
            rejector: None,
        };
        guard.check_name(&staged)?;
        guard.rejector = Some(Rejector::start(listener)?);
        guard.runtime.verify()?;
        fs::hard_link(&staged, &public).map_err(|error| {
            if error.kind() == io::ErrorKind::AlreadyExists {
                io::Error::new(
                    io::ErrorKind::AlreadyExists,
                    "Shipping activation endpoint is occupied. Startup refused.",
                )
            } else {
                error
            }
        })?;
        guard.public = Some(public.clone());
        guard.check_name(&public)?;
        guard.remove_owned(&staged)?;
        guard.staged = None;
        guard.verify_current()?;
        Ok(guard)
    }
}

/// Keep the selected legacy endpoint alive until the owning host finishes draining.
pub struct LegacyEndpoint {
    runtime: LegacyRuntime,
    node: File,
    staged: Option<PathBuf>,
    public: Option<PathBuf>,
    rejector: Option<Rejector>,
}

impl LegacyEndpoint {
    fn check_name(&self, name: &Path) -> io::Result<()> {
        let entry = fs::symlink_metadata(name)?;
        if !entry.file_type().is_socket() || identity(&entry) != identity(&self.node.metadata()?) {
            return Err(io::Error::other("Installed socket identity changed"));
        }
        Ok(())
    }

    fn remove_owned(&self, name: &Path) -> io::Result<()> {
        self.runtime.verify()?;
        self.check_name(name)?;
        fs::remove_file(name)
    }
}

impl LegacyEndpoint {
    /// Recheck both the public directory and the identity of the listening socket.
    pub fn verify_current(&self) -> io::Result<()> {
        self.runtime.verify()?;
        let path = self
            .public
            .as_ref()
            .ok_or_else(|| io::Error::other("Endpoint is not published"))?;
        self.check_name(path)
    }

    /// Release the original socket after the host drains. The result counts
    /// accepted legacy connections and reports cleanup or listener failure.
    pub fn release(mut self) -> io::Result<u64> {
        self.close()
    }

    fn close(&mut self) -> io::Result<u64> {
        let mut cleanup = Ok(());
        for name in [self.public.take(), self.staged.take()]
            .into_iter()
            .flatten()
        {
            if let Err(error) = self.remove_owned(&name) {
                cleanup = Err(error);
            }
        }
        let accepted = self.rejector.take().map(Rejector::finish).transpose()?;
        cleanup.map(|()| accepted.unwrap_or_default())
    }
}

impl Drop for LegacyEndpoint {
    fn drop(&mut self) {
        let _ = self.close();
    }
}

struct Rejector {
    stop: Arc<AtomicBool>,
    shutdown: UnixStream,
    worker: JoinHandle<u64>,
}

impl Rejector {
    fn start(listener: UnixListener) -> io::Result<Self> {
        // Linux shutdown on this duplicated listening descriptor wakes a blocking
        // accept without opening a connection or periodically waking the idle GUI.
        let shutdown = UnixStream::from(OwnedFd::from(listener.try_clone()?));
        let stop = Arc::new(AtomicBool::new(false));
        let stopping = Arc::clone(&stop);
        let worker = thread::Builder::new()
            .name("legacy-socket".into())
            .spawn(move || {
                let mut count = 0_u64;
                while !stopping.load(Ordering::Acquire) {
                    // Keep just one accepted descriptor. Closing it requires no peer data or PID.
                    match listener.accept() {
                        Ok(_) => count = count.saturating_add(1),
                        Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                        Err(_) if stopping.load(Ordering::Acquire) => break,
                        Err(_) => thread::park_timeout(Duration::from_millis(100)),
                    }
                }
                count
            })?;
        Ok(Self {
            stop,
            shutdown,
            worker,
        })
    }

    fn finish(self) -> io::Result<u64> {
        self.stop.store(true, Ordering::Release);
        self.worker.thread().unpark();
        self.shutdown.shutdown(Shutdown::Both)?;
        self.worker
            .join()
            .map_err(|_| io::Error::other("Installed socket receiver terminated unexpectedly"))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Read;
    use std::os::unix::fs::{DirBuilderExt, symlink};
    use std::sync::Barrier;

    struct Private(PathBuf);

    impl Private {
        fn new(label: &str) -> io::Result<Self> {
            let path =
                std::env::temp_dir().join(format!("ifw-legacy-{}-{label}", std::process::id()));
            fs::DirBuilder::new().mode(0o700).create(&path)?;
            Ok(Self(path))
        }

        fn runtime(&self) -> io::Result<LegacyRuntime> {
            LegacyRuntime::open(&self.0)
        }
    }

    impl Drop for Private {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn occupied_live_stale_file_and_link_are_preserved() -> io::Result<()> {
        let dir = Private::new("occupied")?;
        let leaf = dir.0.join(ENDPOINT);
        let occupied = || -> io::Result<()> {
            let before = identity(&fs::symlink_metadata(&leaf)?);
            assert_eq!(
                dir.runtime()?.claim().err().unwrap().kind(),
                io::ErrorKind::AlreadyExists
            );
            assert_eq!(before, identity(&fs::symlink_metadata(&leaf)?));
            assert_eq!(fs::read_dir(&dir.0)?.count(), 1);
            Ok(())
        };
        let listener = UnixListener::bind(&leaf)?;
        occupied()?;
        drop(listener);
        occupied()?;
        fs::remove_file(&leaf)?;
        fs::write(&leaf, b"fixture")?;
        occupied()?;
        assert_eq!(fs::read(&leaf)?, b"fixture");
        fs::remove_file(&leaf)?;
        symlink("absent", &leaf)?;
        occupied()?;
        assert_eq!(fs::read_link(&leaf)?, PathBuf::from("absent"));
        fs::remove_file(leaf)
    }

    #[test]
    fn competing_claims_publish_one_listening_socket_and_drain_idle_connections() -> io::Result<()>
    {
        let dir = Private::new("compete")?;
        let gate = Arc::new(Barrier::new(2));
        let tick = SystemTime::now();
        let handles = [dir.runtime()?, dir.runtime()?].map(|runtime| {
            let gate = Arc::clone(&gate);
            thread::spawn(move || {
                gate.wait();
                // Force the same timestamp for both contenders so that only
                // publication of the public name decides the winner.
                runtime.claim_at(tick)
            })
        });
        let [left, right] = handles.map(|h| h.join().unwrap());
        let (guard, refused) = match (left, right) {
            (Ok(guard), Err(error)) | (Err(error), Ok(guard)) => (guard, error),
            _ => panic!("expected exactly one exclusive claim"),
        };
        assert_eq!(refused.kind(), io::ErrorKind::AlreadyExists);
        let leaf = dir.0.join(ENDPOINT);
        let mut pending = UnixStream::connect(&leaf)?;
        for _ in 0..16 {
            let mut probe = UnixStream::connect(&leaf)?;
            probe.set_read_timeout(Some(Duration::from_secs(2)))?;
            assert_eq!(probe.read(&mut [0])?, 0);
        }
        pending.set_read_timeout(Some(Duration::from_secs(2)))?;
        assert_eq!(pending.read(&mut [0])?, 0);
        drop(guard);
        assert_eq!(fs::read_dir(&dir.0)?.count(), 0);
        drop(UnixListener::bind(&leaf)?);
        fs::remove_file(leaf)
    }

    #[test]
    fn cleanup_keeps_a_replacement_socket_and_admission_requires_the_original_directory()
    -> io::Result<()> {
        let dir = Private::new("replacement")?;
        let leaf = dir.0.join(ENDPOINT);
        let guard = dir.runtime()?.claim()?;
        fs::remove_file(&leaf)?;
        let replacement = UnixListener::bind(&leaf)?;
        let expected = identity(&fs::symlink_metadata(&leaf)?);
        drop(guard);
        assert_eq!(identity(&fs::symlink_metadata(&leaf)?), expected);
        drop(replacement);
        fs::remove_file(&leaf)?;
        let runtime = dir.runtime()?;
        let opened = runtime.directory.metadata()?;
        assert!(check_anchor(&dir.0.join("missing"), &opened).is_err());
        assert!(check_anchor(dir.0.parent().unwrap(), &opened).is_err());
        let moved = dir.0.with_extension("moved");
        fs::rename(&dir.0, &moved)?;
        fs::DirBuilder::new().mode(0o700).create(&dir.0)?;
        assert!(runtime.claim().is_err());
        assert_eq!(fs::read_dir(&moved)?.count(), 0);
        fs::remove_dir(moved)
    }

    #[test]
    fn refuses_linked_or_unprotected_ancestry_and_never_replaces_an_occupied_name() -> io::Result<()>
    {
        use std::os::unix::fs::PermissionsExt;
        let dir = Private::new("ancestors")?;
        let parent = dir.0.join("parent");
        let leaf = parent.join("runtime");
        fs::DirBuilder::new().mode(0o700).create(&parent)?;
        fs::DirBuilder::new().mode(0o700).create(&leaf)?;
        fs::set_permissions(&parent, fs::Permissions::from_mode(0o777))?;
        assert!(LegacyRuntime::open(&leaf).is_err());
        fs::set_permissions(&parent, fs::Permissions::from_mode(0o700))?;
        symlink(&parent, dir.0.join("alias"))?;
        assert!(LegacyRuntime::open(&dir.0.join("alias/runtime")).is_err());
        fs::set_permissions(&leaf, fs::Permissions::from_mode(0o755))?;
        assert!(LegacyRuntime::open(&leaf).is_err());
        fs::set_permissions(&leaf, fs::Permissions::from_mode(0o700))?;
        let guard = LegacyRuntime::open(&leaf)?.claim()?;
        guard.verify_current()?;
        fs::rename(leaf.join(ENDPOINT), leaf.join("old"))?;
        fs::write(leaf.join(ENDPOINT), b"later entry")?;
        assert!(guard.verify_current().is_err());
        assert!(guard.release().is_err());
        assert_eq!(fs::read(leaf.join(ENDPOINT))?, b"later entry");
        Ok(())
    }
}
