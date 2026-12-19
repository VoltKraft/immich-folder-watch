//! Explorer entry point for the portable Windows package.
#![cfg_attr(all(windows, not(test)), no_std)]
#![cfg_attr(all(windows, not(test)), no_main)]
#![deny(unsafe_op_in_unsafe_fn)]

// Rust's asm-free launcher is linked directly to three Windows SDK import libraries.
// Wide constants here are ASCII only so they never depend on the Windows code page.
#[cfg(any(windows, test))]
macro_rules! wide {
    ($text:literal) => {{
        const WIDE: [u16; $text.len() + 1] = {
            let mut result = [0; $text.len() + 1];
            let mut i = 0;
            while i < $text.len() {
                let byte = $text.as_bytes()[i];
                assert!(byte.is_ascii());
                result[i] = byte as u16;
                i += 1;
            }
            result
        };
        &WIDE
    }};
}

#[cfg(any(windows, test))]
fn sibling(path: &mut [u16], directory_len: usize, filename: &[u16]) -> bool {
    let Some(tail) = path.get_mut(directory_len..) else {
        return false;
    };
    if filename.len() > tail.len() {
        return false;
    }
    for (out, unit) in tail.iter_mut().zip(filename) {
        *out = *unit;
    }
    true
}

#[cfg(all(windows, not(test)))]
mod win {
    use super::sibling;
    use core::{
        ffi::c_void,
        mem::{MaybeUninit, size_of},
        ptr::{null, null_mut},
    };

    const CAPACITY: usize = 32768;
    const LOAD_LIBRARY_SEARCH_SYSTEM32: u32 = 0x800;
    const IDOK: i32 = 1;
    const MB_OKCANCEL: u32 = 1;
    const MB_ICONERROR: u32 = 0x10;
    const MB_ICONINFORMATION: u32 = 0x40;
    const MB_DEFBUTTON2: u32 = 0x100;
    const DOWNLOAD: &[u16] =
        wide!("https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist");
    const TITLE: &[u16] = wide!("Immich Folder Watch");

    // Windows can return extended-length executable paths and command lines. The
    // entry point owns these buffers for its whole, single-threaded lifetime.
    static mut PROGRAM: [u16; CAPACITY] = [0; CAPACITY];
    static mut COMMAND: [u16; CAPACITY] = [0; CAPACITY];

    #[repr(C)]
    struct StartupInfo {
        size: u32,
        reserved: *mut u16,
        desktop: *mut u16,
        title: *mut u16,
        position: [u32; 2],
        dimensions: [u32; 2],
        char_counts: [u32; 2],
        fill_attribute: u32,
        flags: u32,
        show_window: u16,
        reserved_size: u16,
        reserved_data: *mut u8,
        standard_handles: [*mut c_void; 3],
    }

    #[repr(C)]
    struct ProcessInfo {
        process: *mut c_void,
        thread: *mut c_void,
        process_id: u32,
        thread_id: u32,
    }

    const _: () = assert!(size_of::<StartupInfo>() == 104 && size_of::<ProcessInfo>() == 24);

    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetModuleFileNameW(module: *mut c_void, path: *mut u16, size: u32) -> u32;
        fn GetCommandLineW() -> *const u16;
        fn lstrcpynW(dest: *mut u16, src: *const u16, capacity: i32) -> *mut u16;
        fn GetUserDefaultUILanguage() -> u16;
        fn GetFileAttributesW(path: *const u16) -> u32;
        fn LoadLibraryExW(name: *const u16, file: *mut c_void, flags: u32) -> *mut c_void;
        fn FreeLibrary(module: *mut c_void) -> i32;
        fn CreateProcessW(
            application: *const u16,
            command: *mut u16,
            process_attributes: *const c_void,
            thread_attributes: *const c_void,
            inherit: i32,
            flags: u32,
            environment: *const c_void,
            directory: *const u16,
            startup: *const StartupInfo,
            result: *mut ProcessInfo,
        ) -> i32;
        fn CloseHandle(handle: *mut c_void) -> i32;
        fn ExitProcess(code: u32) -> !;
    }
    #[link(name = "user32")]
    unsafe extern "system" {
        fn MessageBoxW(
            owner: *mut c_void,
            text: *const u16,
            caption: *const u16,
            flags: u32,
        ) -> i32;
    }
    #[link(name = "shell32")]
    unsafe extern "system" {
        fn ShellExecuteW(
            owner: *mut c_void,
            action: *const u16,
            file: *const u16,
            args: *const u16,
            directory: *const u16,
            show: i32,
        ) -> isize;
    }

    fn message(english: &[u16], german: &[u16], flags: u32) -> i32 {
        let language = unsafe { GetUserDefaultUILanguage() };
        let text = if language & 0x3ff == 7 {
            german
        } else {
            english
        };
        unsafe { MessageBoxW(null_mut(), text.as_ptr(), TITLE.as_ptr(), flags) }
    }

    fn missing_runtime() -> u32 {
        let answer = message(
            #[cfg(target_arch = "aarch64")]
            wide!(
                "Immich Folder Watch needs the Microsoft Visual C++ v14 Redistributable (ARM64). Open Microsoft's download page? Install the ARM64 package, then start Immich Folder Watch again."
            ),
            #[cfg(not(target_arch = "aarch64"))]
            wide!(
                "Immich Folder Watch needs the Microsoft Visual C++ v14 Redistributable (x64). Open Microsoft's download page? Install the x64 package, then start Immich Folder Watch again."
            ),
            #[cfg(target_arch = "aarch64")]
            wide!(
                "Immich Folder Watch braucht die Microsoft Visual C++ v14-Laufzeit (ARM64). Die Downloadseite von Microsoft im Browser aufrufen? Installieren Sie das ARM64-Paket und starten Sie Immich Folder Watch danach erneut."
            ),
            #[cfg(not(target_arch = "aarch64"))]
            wide!(
                "Immich Folder Watch braucht die Microsoft Visual C++ v14-Laufzeit (x64). Die Downloadseite von Microsoft im Browser aufrufen? Installieren Sie das x64-Paket und starten Sie Immich Folder Watch danach erneut."
            ),
            MB_OKCANCEL | MB_ICONINFORMATION | MB_DEFBUTTON2,
        );
        if answer == IDOK {
            let opened = unsafe {
                ShellExecuteW(
                    null_mut(),
                    wide!("open").as_ptr(),
                    DOWNLOAD.as_ptr(),
                    null(),
                    null(),
                    1,
                )
            };
            if opened <= 32 {
                message(
                    wide!(
                        "Open this address in your browser:\nhttps://learn.microsoft.com/cpp/windows/latest-supported-vc-redist"
                    ),
                    wide!(
                        "Rufen Sie diese Adresse im Browser auf:\nhttps://learn.microsoft.com/cpp/windows/latest-supported-vc-redist"
                    ),
                    MB_ICONERROR,
                );
            }
        }
        2
    }

    fn incomplete() -> u32 {
        message(
            wide!(
                "Extract the complete ZIP into one folder. The starter needs immich-folder-watch.exe and immich-folder-watch-worker.exe beside it."
            ),
            wide!(
                "Entpacken Sie das komplette ZIP in einen Ordner. Neben dem Starter werden immich-folder-watch.exe und immich-folder-watch-worker.exe gebraucht."
            ),
            MB_ICONERROR,
        );
        1
    }

    fn launch() -> u32 {
        // No other thread or callback can borrow these buffers during startup.
        let path = unsafe { &mut *(&raw mut PROGRAM) };
        let len =
            unsafe { GetModuleFileNameW(null_mut(), path.as_mut_ptr(), CAPACITY as u32) } as usize;
        if len == 0 || len >= CAPACITY {
            return incomplete();
        }
        let Some(separator) = path[..len]
            .iter()
            .rposition(|&c| c == b'\\' as u16 || c == b'/' as u16)
        else {
            return incomplete();
        };
        for file in [
            wide!("immich-folder-watch-worker.exe").as_slice(),
            wide!("immich-folder-watch.exe").as_slice(),
        ] {
            if !sibling(path, separator + 1, file) {
                return incomplete();
            }
            let attributes = unsafe { GetFileAttributesW(path.as_ptr()) };
            if attributes == u32::MAX || attributes & 0x10 != 0 {
                return incomplete();
            }
        }
        // A system-installed runtime must also be available on a later login, without this launcher or a test PATH.
        let runtime = unsafe {
            LoadLibraryExW(
                wide!("VCRUNTIME140.dll").as_ptr(),
                null_mut(),
                LOAD_LIBRARY_SEARCH_SYSTEM32,
            )
        };
        if runtime.is_null() {
            return missing_runtime();
        }
        unsafe { FreeLibrary(runtime) };

        let mut startup: StartupInfo = unsafe { core::mem::zeroed() };
        startup.size = size_of::<StartupInfo>() as u32;
        let mut result = MaybeUninit::<ProcessInfo>::uninit();
        let command = (&raw mut COMMAND).cast::<u16>();
        // CreateProcessW needs a writable copy. GetCommandLineW contains at most 32767 characters
        // including NUL. The editor discards argv[0]; preserving the tail also preserves its quoting.
        let copied = unsafe { lstrcpynW(command, GetCommandLineW(), CAPACITY as i32) };
        if copied.is_null()
            || unsafe {
                CreateProcessW(
                    path.as_ptr(),
                    command,
                    null(),
                    null(),
                    0,
                    0,
                    null(),
                    null(),
                    &startup,
                    result.as_mut_ptr(),
                )
            } == 0
        {
            message(
                wide!("Windows could not start the Immich Folder Watch editor."),
                wide!("Windows konnte den Editor von Immich Folder Watch nicht starten."),
                MB_ICONERROR,
            );
            return 1;
        }
        let child = unsafe { result.assume_init() };
        unsafe {
            CloseHandle(child.thread);
            CloseHandle(child.process);
        }
        0
    }

    #[unsafe(no_mangle)]
    pub extern "system" fn ifw_start() -> ! {
        unsafe { ExitProcess(launch()) }
    }

    #[panic_handler]
    fn panic(_: &core::panic::PanicInfo<'_>) -> ! {
        unsafe { ExitProcess(1) }
    }
}

// The product target is Windows. The host can still run the path handling tests.
#[cfg(not(windows))]
fn main() {}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn preserves_unicode_parent_and_replaces_the_name_even_at_capacity() {
        let mut path = [0u16; 7];
        path[..5].copy_from_slice(&[0x5bb6, 92, 0xd83d, 0xdcf8, 92]);
        assert!(sibling(&mut path, 5, wide!("b")));
        assert_eq!(path, [0x5bb6, 92, 0xd83d, 0xdcf8, 92, 98, 0]);
        let before = path;
        assert!(!sibling(&mut path, 5, wide!("no")));
        assert!(!sibling(&mut path, 9, wide!("b")));
        assert_eq!(path, before);
    }
}
