use super::windows_status::{self, ERROR_NOTIFY_ENUM_DIR, Next};
use super::{FileIdentity, Scope, Shared};
use std::ffi::{c_char, c_void};
use std::fs::File;
use std::io;
use std::os::windows::fs::MetadataExt;
use std::os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle};
use std::ptr::{null, null_mut};
use std::sync::Arc;
use std::sync::mpsc::SyncSender;

const FILE_LIST_DIRECTORY: u32 = 1;
const FILE_READ_ATTRIBUTES: u32 = 0x80;
const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x400;
const SYNCHRONOUS_IO: u32 = 0x10 | 0x20;
// File name, directory name, size, last write and creation time.
const CHANGES: u32 = 1 | 2 | 8 | 0x10 | 0x40;
const ERROR_OPERATION_ABORTED: i32 = 995;
const ERROR_NOT_FOUND: i32 = 1168;

type ReadChangesEx = unsafe extern "system" fn(
    RawHandle,
    *mut c_void,
    u32,
    i32,
    u32,
    *mut u32,
    *mut Overlapped,
    *const c_void,
    i32,
) -> i32;

#[repr(C)]
struct Overlapped {
    internal: usize,
    internal_high: usize,
    offsets: [u32; 2],
    event: RawHandle,
}

#[repr(C)]
#[derive(Default, PartialEq, Eq)]
struct FileIdInfo {
    volume: u64,
    file_id: [u8; 16],
}

#[repr(C)]
#[derive(Default)]
struct IoStatusBlock {
    status: usize,
    information: usize,
}

#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetModuleHandleA(module: *const c_char) -> RawHandle;
    fn GetProcAddress(module: RawHandle, symbol: *const c_char) -> *const c_void;
    fn GetFileInformationByHandleEx(
        file: RawHandle,
        class: i32,
        information: *mut c_void,
        size: u32,
    ) -> i32;
    fn CreateEventW(
        security: *const c_void,
        manual: i32,
        initial: i32,
        name: *const u16,
    ) -> RawHandle;
    fn SetEvent(event: RawHandle) -> i32;
    fn ResetEvent(event: RawHandle) -> i32;
    fn WaitForMultipleObjects(count: u32, handles: *const RawHandle, all: i32, millis: u32) -> u32;
    fn ReadDirectoryChangesW(
        directory: RawHandle,
        buffer: *mut c_void,
        bytes: u32,
        subtree: i32,
        filter: u32,
        count: *mut u32,
        overlapped: *mut Overlapped,
        completion: *const c_void,
    ) -> i32;
    fn GetOverlappedResult(
        directory: RawHandle,
        overlapped: *mut Overlapped,
        count: *mut u32,
        wait: i32,
    ) -> i32;
    fn CancelIoEx(directory: RawHandle, overlapped: *mut Overlapped) -> i32;
}

#[link(name = "ntdll")]
unsafe extern "system" {
    fn NtQueryInformationFile(
        file: RawHandle,
        status: *mut IoStatusBlock,
        information: *mut c_void,
        length: u32,
        class: i32,
    ) -> i32;
    fn RtlNtStatusToDosError(status: i32) -> u32;
}

fn information_u32(file: &File, class: i32) -> io::Result<u32> {
    let mut status = IoStatusBlock::default();
    let mut value = 0u32;
    // SAFETY: access/mode queries are synchronous APIs even on asynchronous
    // file objects. Both writable buffers cover their declared native layouts.
    let result = unsafe {
        NtQueryInformationFile(
            file.as_raw_handle(),
            &raw mut status,
            (&raw mut value).cast(),
            size_of_val(&value) as u32,
            class,
        )
    };
    if result < 0 {
        // SAFETY: this converts the returned NTSTATUS without dereferencing memory.
        return Err(io::Error::from_raw_os_error(
            unsafe { RtlNtStatusToDosError(result) } as i32,
        ));
    }
    if status.information != size_of_val(&value) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "incomplete notification handle information",
        ));
    }
    Ok(value)
}

/// A dedicated asynchronous file object acquired inside the caller's authorized
/// directory grant. Acquisition must deny delete sharing and open the entry
/// without following reparse points. The file must have no other outstanding I/O.
///
/// Binding verifies the expected directory; it does not authorize a pathname or
/// confer permission for file mutations. Acquire distinct file objects for
/// simultaneous or replacement subscriptions, never `try_clone` an active watch.
pub struct NotificationDirectory {
    file: File,
    pub(super) rename_root: Option<FileIdentity>,
}

impl NotificationDirectory {
    pub fn bind(authorized: &File, notification: File) -> io::Result<Self> {
        let attributes = notification.metadata()?;
        if !attributes.is_dir()
            || attributes.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
            || identity(authorized)? != identity(&notification)?
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "notification acquisition differs from the authorized directory",
            ));
        }
        let access = information_u32(&notification, 8)?;
        let mode = information_u32(&notification, 16)?;
        if access & (FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES)
            != FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES
            || mode & SYNCHRONOUS_IO != 0
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "notification acquisition requires an asynchronous listing handle",
            ));
        }
        Ok(Self {
            file: notification,
            rename_root: None,
        })
    }

    pub(super) fn file(&self) -> &File {
        &self.file
    }
}

fn identity(handle: &impl AsRawHandle) -> io::Result<FileIdInfo> {
    let mut id = FileIdInfo::default();
    // SAFETY: the caller owns a live handle and the output covers one FILE_ID_INFO.
    let ok = unsafe {
        GetFileInformationByHandleEx(
            handle.as_raw_handle(),
            18, // FileIdInfo
            (&raw mut id).cast(),
            size_of::<FileIdInfo>() as u32,
        )
    };
    if ok == 0 {
        return Err(io::Error::last_os_error());
    }
    windows_status::require_file_id(&id.file_id)?;
    Ok(id)
}

fn event() -> io::Result<OwnedHandle> {
    // SAFETY: this creates an unnamed, non-inheritable, manual-reset event.
    let handle = unsafe { CreateEventW(null(), 1, 0, null()) };
    if handle.is_null() {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: CreateEventW returned a new owned handle.
    Ok(unsafe { OwnedHandle::from_raw_handle(handle) })
}

pub(super) struct Stop(Arc<OwnedHandle>);

impl Stop {
    pub(super) fn signal(&self) -> io::Result<()> {
        // SAFETY: the shared event stays live until after the worker has drained.
        if unsafe { SetEvent(self.0.as_raw_handle()) } == 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(())
    }
}

pub(super) struct Backend {
    directory: OwnedHandle,
    stop: Arc<OwnedHandle>,
    completed: OwnedHandle,
    tree: bool,
    rename: Option<(FileIdentity, ReadChangesEx)>,
}

#[derive(Clone, Copy)]
enum ReadStage {
    Submission,
    Completion,
}

pub(super) fn prepare(
    directory: NotificationDirectory,
    scope: Scope<'_>,
    shared: &Shared,
) -> io::Result<(Stop, Backend)> {
    // Move the acquired object, including its original open mode and sharing
    // lease. An ID lookup can identify the same directory while producing a
    // file object that the filesystem refuses for directory notifications.
    // Keep the existing ordinary provider on older hosts, network shares and
    // filesystems that cannot report NTFS file and parent references.
    let rename = directory.rename_root.and_then(|parent| {
        // SAFETY: kernel32 stays loaded for the process lifetime. Both names are C strings.
        let module = unsafe { GetModuleHandleA(c"kernel32.dll".as_ptr()) };
        if module.is_null() {
            return None;
        }
        let address = unsafe { GetProcAddress(module, c"ReadDirectoryChangesExW".as_ptr()) };
        if address.is_null() {
            return None;
        }
        // SAFETY: this is the documented Win32 signature of the named system export.
        Some((parent, unsafe {
            std::mem::transmute::<*const c_void, ReadChangesEx>(address)
        }))
    });
    let directory: OwnedHandle = directory.file.into();
    shared
        .state
        .lock()
        .expect("watch state poisoned")
        .rename_capable = rename.is_some();
    let stop = Arc::new(event()?);
    let tree = matches!(scope, Scope::Tree { .. });
    Ok((
        Stop(Arc::clone(&stop)),
        Backend {
            directory,
            stop,
            completed: event()?,
            tree,
            rename,
        },
    ))
}

impl Backend {
    fn completion(&self, request: *mut Overlapped) -> io::Result<u32> {
        let mut count = 0;
        // SAFETY: exactly this request is outstanding on this handle. The
        // caller retains its buffer and OVERLAPPED storage throughout this wait.
        if unsafe { GetOverlappedResult(self.directory.as_raw_handle(), request, &mut count, 1) }
            == 0
        {
            return Err(io::Error::last_os_error());
        }
        Ok(count)
    }

    fn cancel_and_drain(&self, request: *mut Overlapped) -> io::Result<Option<u32>> {
        // SAFETY: this addresses only the outstanding request owned by this worker.
        let cancellation = if unsafe { CancelIoEx(self.directory.as_raw_handle(), request) } == 0 {
            let error = io::Error::last_os_error();
            (error.raw_os_error() != Some(ERROR_NOT_FOUND)).then_some(error)
        } else {
            None
        };
        // A racing completion is valid. Cancellation alone never releases the storage.
        let finished = self.completion(request);
        if let Some(error) = cancellation {
            return Err(error);
        }
        match finished {
            Ok(bytes) => Ok(Some(bytes)),
            Err(e) if e.raw_os_error() == Some(ERROR_OPERATION_ABORTED) => Ok(None),
            Err(e) if e.raw_os_error() == Some(ERROR_NOTIFY_ENUM_DIR) => Ok(Some(0)),
            Err(e) => Err(e),
        }
    }

    pub(super) fn run(self, shared: &Shared, ready: SyncSender<()>) -> io::Result<()> {
        self.run_with_observer(shared, ready, |_, _| Ok(()))
    }

    fn run_with_observer(
        mut self,
        shared: &Shared,
        ready: SyncSender<()>,
        mut observe: impl FnMut(ReadStage, Result<u32, Option<i32>>) -> io::Result<()>,
    ) -> io::Result<()> {
        let mut ready = Some(ready);
        let mut decoder = windows_status::RenameDecoder::default();
        let mut final_reads = 0;
        // DWORD alignment and a 32-KiB buffer also satisfy the documented remote limit.
        let mut buffer = [0u32; 8192];
        let handles = [self.stop.as_raw_handle(), self.completed.as_raw_handle()];
        loop {
            // SAFETY: the previous request has completed before this event is reused.
            if unsafe { ResetEvent(handles[1]) } == 0 {
                return Err(io::Error::last_os_error());
            }
            let mut request = Overlapped {
                internal: 0,
                internal_high: 0,
                offsets: [0; 2],
                event: handles[1],
            };
            let pending = &raw mut request;
            // SAFETY: the aligned buffer and OVERLAPPED remain in this scope,
            // unmoved and exclusively accessible to the OS until completion.
            let started = unsafe {
                if let Some((_, read)) = self.rename {
                    read(
                        self.directory.as_raw_handle(),
                        buffer.as_mut_ptr().cast(),
                        size_of_val(&buffer) as u32,
                        i32::from(self.tree),
                        CHANGES,
                        null_mut(),
                        pending,
                        null(),
                        2, // ReadDirectoryNotifyExtendedInformation
                    )
                } else {
                    ReadDirectoryChangesW(
                        self.directory.as_raw_handle(),
                        buffer.as_mut_ptr().cast(),
                        size_of_val(&buffer) as u32,
                        i32::from(self.tree),
                        CHANGES,
                        null_mut(),
                        pending,
                        null(),
                    )
                }
            };
            let error = (started == 0).then(io::Error::last_os_error);
            let code = error.as_ref().and_then(io::Error::raw_os_error);
            if self.fallback(code, shared) {
                continue;
            }
            if windows_status::submitted(error, shared)? == Next::ReplaceAfterInventory {
                // No I/O was submitted. Expose overflow even on the very first arm.
                observe(ReadStage::Submission, Err(code))?;
                if let Some(announce) = ready.take() {
                    let _ = announce.send(());
                }
                return Ok(());
            }
            if let Some(announce) = ready.take()
                && announce.send(()).is_err()
            {
                return self.cancel_and_drain(pending).map(|_| ());
            }
            // SAFETY: both distinct unnamed events stay open for the whole wait.
            let signaled = unsafe { WaitForMultipleObjects(2, handles.as_ptr(), 0, u32::MAX) };
            match signaled {
                0 | 1 => {
                    let completed = if signaled == 0 {
                        let delivered = self.cancel_and_drain(pending)?;
                        if shared.baselines.is_none() {
                            return Ok(());
                        }
                        let Some(bytes) = delivered else {
                            return Ok(());
                        };
                        // Cancellation may lose a race to a delivered completion.
                        // Decode it, then drain any changes buffered on this same handle.
                        final_reads += 1;
                        if final_reads > 256 {
                            return Err(io::Error::other(
                                "directory changes did not settle during shutdown",
                            ));
                        }
                        Ok(bytes)
                    } else {
                        self.completion(pending)
                    };
                    // No request is outstanding here. The native test adds an ordinary
                    // batch of files between reads on this same directory handle.
                    observe(
                        ReadStage::Completion,
                        completed.as_ref().copied().map_err(io::Error::raw_os_error),
                    )?;
                    if self.fallback(
                        completed.as_ref().err().and_then(io::Error::raw_os_error),
                        shared,
                    ) {
                        continue;
                    }
                    if let Ok(count) = &completed
                        && *count > 0
                    {
                        let length = *count as usize;
                        if length > size_of_val(&buffer) {
                            return Err(io::Error::other("invalid directory notification length"));
                        }
                        // SAFETY: the request completed, length is in bounds, and all
                        // buffer bytes were initialized before submitting the read.
                        let bytes =
                            unsafe { std::slice::from_raw_parts(buffer.as_ptr().cast(), length) };
                        if let Some(names) = shared.baselines.as_ref() {
                            windows_status::modified_names(
                                bytes,
                                self.rename.map(|(parent, _)| parent.volume),
                                |relative, ids| {
                                    names.modified(std::path::Path::new(relative), ids);
                                },
                            )?;
                        }
                        if let Some((root, _)) = self.rename {
                            decoder.record(bytes, root, shared);
                            continue;
                        }
                    }
                    if windows_status::completed(completed, shared)? == Next::ReplaceAfterInventory
                    {
                        return Ok(());
                    }
                }
                _ => {
                    let wait_error = io::Error::last_os_error();
                    self.cancel_and_drain(pending)?;
                    return Err(wait_error);
                }
            }
        }
    }

    fn fallback(&mut self, error: Option<i32>, shared: &Shared) -> bool {
        if self.rename.is_some() && matches!(error, Some(1 | 50 | 87)) {
            self.rename = None;
            shared
                .state
                .lock()
                .expect("watch state poisoned")
                .rename_capable = false;
            shared.record(super::Reason::Changed);
            true
        } else {
            false
        }
    }
}

#[cfg(test)]
#[path = "watch_windows_overflow_test.rs"]
mod overflow_test;

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::windows::fs::OpenOptionsExt;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn native_request_has_the_64_bit_windows_abi() {
        assert_eq!(size_of::<Overlapped>(), 32);
        assert_eq!(std::mem::offset_of!(Overlapped, event), 24);
        assert_eq!(size_of::<FileIdInfo>(), 24);
        assert_eq!(std::mem::offset_of!(FileIdInfo, file_id), 8);
        assert_eq!(size_of::<IoStatusBlock>(), 16);
        assert_eq!(std::mem::offset_of!(IoStatusBlock, information), 8);
    }

    #[test]
    fn native_ntfs_rename_reports_two_names_and_the_held_directory_reference() {
        use crate::Directory;
        use std::path::Path;
        use std::time::{Duration, Instant};

        let path = std::env::temp_dir().join(format!(
            "ifw-watch-rename-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir(&path).unwrap();
        let result = std::panic::catch_unwind(|| {
            let old = Path::new("été.jpg");
            let new = Path::new("café.jpg");
            std::fs::write(path.join(old), b"synthetic original").unwrap();
            let root = Directory::open_root(&path).unwrap();
            root.require_local_ntfs().unwrap();
            let mut watch = root.watch_changes(&path, Scope::Direct, || {}).unwrap();
            let baseline = watch.begin_inventory();
            let parent = root.directory_identity().unwrap();
            let file = root.single_link_identity(old.as_os_str()).unwrap();
            let mark = baseline
                .rename_window()
                .mark()
                .expect("local NTFS extended provider");
            assert!(baseline.finish(true));
            // No object ID is assigned and no file handle spans this rename.
            std::fs::rename(path.join(old), path.join(new)).unwrap();
            let timeout = Duration::from_secs(10);
            let deadline = Instant::now() + timeout;
            let window = loop {
                let inventory = watch.begin_inventory();
                let generation = inventory.observed().generation;
                let window = inventory.rename_window();
                let _ = inventory.finish(true);
                if window.proves_since(&mark, old, new, parent, file) {
                    break window;
                }
                let remaining = deadline.saturating_duration_since(Instant::now());
                assert!(
                    !remaining.is_zero(),
                    "no matching NTFS pair at {generation}"
                );
                watch.wait_after(generation, remaining);
            };
            assert_eq!(root.single_link_identity(new.as_os_str()).unwrap(), file);
            watch.stop_and_join(timeout).unwrap();
            assert!(!window.proves_since(&mark, old, new, parent, file));
        });
        std::fs::remove_dir_all(path).unwrap();
        result.unwrap();
    }

    #[test]
    fn native_modified_original_is_observed_through_immediate_stop_on_ntfs() {
        use crate::{Directory, watch::BaselineChanges};
        use std::{io::Write, path::Path, time::Duration};

        let path = std::env::temp_dir().join(format!(
            "ifw-watch-modified-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir(&path).unwrap();
        let result = std::panic::catch_unwind(|| {
            let name = Path::new("original.jpg");
            let file = path.join(name);
            std::fs::write(&file, b"AAAA").unwrap();
            let root = Directory::open_root(&path).unwrap();
            root.require_local_ntfs().unwrap();
            let parent = root.directory_identity().unwrap();
            let identity = root.single_link_identity(name.as_os_str()).unwrap();
            let names = Arc::new(BaselineChanges::default());
            let mut watch = root
                .watch_changes_with_baselines(&path, Scope::Direct, Some(names.clone()), || {})
                .unwrap();
            let mark = names.track(name, parent, identity);
            assert!(names.finish_initial());
            {
                let mut writer = std::fs::OpenOptions::new().write(true).open(&file).unwrap();
                let original = writer.metadata().unwrap().modified().unwrap();
                writer.write_all(b"BBBB").unwrap();
                writer.flush().unwrap();
                writer.set_modified(original).unwrap();
            }
            watch.stop_and_join(Duration::from_secs(10)).unwrap();
            assert!(mark.was_modified(parent, identity));
        });
        std::fs::remove_dir_all(path).unwrap();
        result.unwrap();
    }

    #[test]
    fn binding_accepts_only_the_matching_asynchronous_directory() {
        let name = format!(
            "ifw-watch-bind-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        );
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path).unwrap();
        std::fs::create_dir(path.join("other")).unwrap();
        let open = |path: &std::path::Path, asynchronous| {
            File::options()
                .access_mode(FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES | 0x10_0000)
                .share_mode(3)
                .custom_flags(0x0200_0000 | 0x20_0000 | if asynchronous { 0x4000_0000 } else { 0 })
                .open(path)
                .unwrap()
        };
        {
            let authorized = open(&path, false);
            assert!(NotificationDirectory::bind(&authorized, open(&path, false)).is_err());
            assert!(
                NotificationDirectory::bind(&authorized, open(&path.join("other"), true)).is_err()
            );
            let without_listing = File::options()
                .access_mode(FILE_READ_ATTRIBUTES | 0x10_0000)
                .share_mode(3)
                .custom_flags(0x0200_0000 | 0x20_0000 | 0x4000_0000)
                .open(&path)
                .unwrap();
            assert!(NotificationDirectory::bind(&authorized, without_listing).is_err());
            let notification = NotificationDirectory::bind(&authorized, open(&path, true)).unwrap();
            drop(notification);
        }
        std::fs::remove_dir_all(path).unwrap();
    }
}
