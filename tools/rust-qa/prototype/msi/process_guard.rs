//! Immediate, read-only Windows Installer check for the private Rust product.
#![cfg_attr(not(test), no_std)]
#![deny(unsafe_op_in_unsafe_fn)]

const CAPACITY: usize = 260;
const EDITOR: &[u8] = b"immich-folder-watch.exe";
const WORKER: &[u8] = b"immich-folder-watch-worker.exe";
const ERROR_INSTALL_FAILURE: u32 = 1603;

// Read one code unit at a time. The part of szExeFile after its NUL need
// not have been written by Toolhelp. Both package names are ASCII.
fn is_product(mut unit: impl FnMut(usize) -> u16) -> Option<bool> {
    let (mut editor, mut worker) = (true, true);
    for i in 0..CAPACITY {
        let value = unit(i);
        if value == 0 {
            return Some((editor && i == EDITOR.len()) || (worker && i == WORKER.len()));
        }
        let byte = u8::try_from(value).unwrap_or(0).to_ascii_lowercase();
        editor &= EDITOR.get(i) == Some(&byte);
        worker &= WORKER.get(i) == Some(&byte);
    }
    None
}

fn publish(result: Option<bool>, set_property: impl FnOnce(&[u16; 2]) -> u32) -> u32 {
    let Some(open) = result else {
        return ERROR_INSTALL_FAILURE;
    };
    // Empty clears any earlier value, including on a second invocation.
    let value = [if open { b'1' as u16 } else { 0 }, 0];
    if set_property(&value) == 0 {
        0
    } else {
        ERROR_INSTALL_FAILURE
    }
}

#[cfg(all(windows, not(test)))]
mod windows {
    use super::{CAPACITY, is_product, publish};
    use core::{
        ffi::c_void,
        mem::{MaybeUninit, offset_of, size_of},
    };

    const ERROR_NO_MORE_FILES: u32 = 18;
    const TH32CS_SNAPPROCESS: u32 = 2;
    const PROPERTY: [u16; 17] = {
        let text = b"IfwPrototypeOpen";
        let mut wide = [0; 17];
        let mut i = 0;
        while i < text.len() {
            wide[i] = text[i] as u16;
            i += 1;
        }
        wide
    };

    #[repr(C)]
    struct ProcessEntry {
        size: u32,
        usage: u32,
        pid: u32,
        heap: usize,
        module: u32,
        threads: u32,
        parent: u32,
        priority: i32,
        flags: u32,
        image: [u16; CAPACITY],
    }

    const _: () =
        assert!(size_of::<ProcessEntry>() == 568 && offset_of!(ProcessEntry, image) == 44);

    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn CreateToolhelp32Snapshot(flags: u32, pid: u32) -> *mut c_void;
        fn Process32FirstW(snapshot: *mut c_void, entry: *mut ProcessEntry) -> i32;
        fn Process32NextW(snapshot: *mut c_void, entry: *mut ProcessEntry) -> i32;
        fn GetLastError() -> u32;
        fn CloseHandle(handle: *mut c_void) -> i32;
    }
    #[link(name = "msi")]
    unsafe extern "system" {
        fn MsiSetPropertyW(install: u32, name: *const u16, value: *const u16) -> u32;
    }

    fn observe() -> Option<bool> {
        // SAFETY: this flag takes no process handle. Only our private snapshot
        // is closed, including on an incomplete enumeration or an early match.
        let snapshot = unsafe { CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0) };
        if snapshot.is_null() || snapshot as isize == -1 {
            return None;
        }
        let mut storage = MaybeUninit::<ProcessEntry>::uninit();
        let entry = storage.as_mut_ptr();
        // SAFETY: dwSize is the sole input. Storage is aligned and remains
        // writable until enumeration ends. No reference to unused fields is made.
        unsafe { (&raw mut (*entry).size).write(size_of::<ProcessEntry>() as u32) };
        let mut ok = unsafe { Process32FirstW(snapshot, entry) } != 0;
        let result = loop {
            if !ok {
                break None;
            }
            // SAFETY: a successful call provides a NUL-terminated szExeFile.
            // The reader stops at that terminator and always stays in bounds.
            let image = unsafe { (&raw const (*entry).image).cast::<u16>() };
            match is_product(|i| unsafe { image.add(i).read() }) {
                Some(false) => (),
                other => break other,
            }
            // SAFETY: the same open snapshot and sized buffer remain valid.
            ok = unsafe { Process32NextW(snapshot, entry) } != 0;
            if !ok {
                break (unsafe { GetLastError() } == ERROR_NO_MORE_FILES).then_some(false);
            }
        };
        if unsafe { CloseHandle(snapshot) } == 0 {
            return None;
        }
        result
    }

    // SAFETY: this is the only exported name. MSI supplies its session handle
    // using the standard UINT WINAPI action(MSIHANDLE) ABI on both targets.
    #[unsafe(no_mangle)]
    pub extern "system" fn IfwObserveProcesses(install: u32) -> u32 {
        publish(observe(), |value| {
            // SAFETY: both UTF-16 strings remain terminated and live for the call.
            unsafe { MsiSetPropertyW(install, PROPERTY.as_ptr(), value.as_ptr()) }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn check(name: &str) -> Option<bool> {
        let mut units = name.encode_utf16().chain([0]);
        is_product(|_| units.next().expect("read beyond the terminator"))
    }

    #[test]
    fn only_exact_editor_and_worker_basenames_match() {
        assert_eq!(check("Immich-Folder-Watch.EXE"), Some(true));
        assert_eq!(check("immich-folder-watch-WORKER.exe"), Some(true));
        for name in [
            "ImmichFolderWatch.exe",
            "Start-Immich-Folder-Watch.exe",
            "immich-folder-watch.exe.bak",
            "immich-folder-watch-worker",
            "ĩmmich-folder-watch.exe",
            "immich-folder-watch.exe剪",
        ] {
            assert_eq!(check(name), Some(false));
        }
    }

    #[test]
    fn unterminated_result_fails_closed() {
        assert_eq!(check(&"a".repeat(CAPACITY - 1)), Some(false));
        assert_eq!(check(&"a".repeat(CAPACITY)), None);
    }

    #[test]
    fn complete_results_set_then_clear_the_property_and_errors_abort() {
        let mut values = Vec::new();
        for result in [Some(true), Some(false), None] {
            let code = publish(result, |value| {
                values.push(*value);
                0
            });
            assert_eq!(code, if result.is_some() { 0 } else { 1603 });
        }
        assert_eq!(values, [[49, 0], [0, 0]]);
        assert_eq!(publish(Some(true), |_| 87), 1603);
    }
}
