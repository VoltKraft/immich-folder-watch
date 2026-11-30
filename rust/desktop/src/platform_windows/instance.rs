//! A current-user, session-local event elects the desktop and coalesces Open requests.
use std::ffi::{OsStr, c_void};
use std::io;
use std::os::windows::{
    ffi::OsStrExt,
    io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle},
};
use std::path::Path;
use std::ptr::{null, null_mut};

#[repr(C)]
struct SecurityAttributes {
    size: u32,
    descriptor: *mut c_void,
    inherit: i32,
}
#[link(name = "kernel32")]
unsafe extern "system" {
    fn CreateEventW(
        attributes: *const SecurityAttributes,
        manual: i32,
        initial: i32,
        name: *const u16,
    ) -> RawHandle;
    fn SetEvent(event: RawHandle) -> i32;
    fn GetLastError() -> u32;
    fn GetCurrentProcess() -> RawHandle;
    fn LocalFree(memory: *mut c_void) -> *mut c_void;
    fn GetUserDefaultUILanguage() -> u16;
}
#[link(name = "advapi32")]
unsafe extern "system" {
    fn OpenProcessToken(process: RawHandle, access: u32, token: *mut RawHandle) -> i32;
    fn GetTokenInformation(
        token: RawHandle,
        class: u32,
        data: *mut c_void,
        len: u32,
        used: *mut u32,
    ) -> i32;
    fn ConvertSidToStringSidW(sid: *mut c_void, text: *mut *mut u16) -> i32;
    fn ConvertStringSecurityDescriptorToSecurityDescriptorW(
        sddl: *const u16,
        revision: u32,
        descriptor: *mut *mut c_void,
        size: *mut u32,
    ) -> i32;
}
struct Local(*mut c_void);
impl Drop for Local {
    fn drop(&mut self) {
        // Both callers transfer a buffer allocated by the LocalAlloc family.
        unsafe { LocalFree(self.0) };
    }
}
fn sid() -> io::Result<String> {
    let mut token = null_mut();
    // Query-only access to this process's primary token. Transfer the returned handle once.
    unsafe {
        if OpenProcessToken(GetCurrentProcess(), 8, &mut token) == 0 {
            return Err(io::Error::last_os_error());
        }
    }
    let token = unsafe { OwnedHandle::from_raw_handle(token) };
    let mut needed = 0;
    // TokenUser returns an aligned SID_AND_ATTRIBUTES followed by the pointed-to SID.
    unsafe { GetTokenInformation(token.as_raw_handle(), 1, null_mut(), 0, &mut needed) };
    if !(size_of::<usize>() as u32..=65536).contains(&needed) {
        return Err(io::Error::other("invalid Windows account token length"));
    }
    let mut data = vec![0usize; (needed as usize).div_ceil(size_of::<usize>())];
    let mut text = null_mut();
    unsafe {
        if GetTokenInformation(
            token.as_raw_handle(),
            1,
            data.as_mut_ptr().cast(),
            needed,
            &mut needed,
        ) == 0
            || ConvertSidToStringSidW(data[0] as *mut c_void, &mut text) == 0
        {
            return Err(io::Error::last_os_error());
        }
    }
    let _owned = Local(text.cast());
    // A SID string produced by the OS is terminated and shorter than 256 WCHARs.
    for n in 0..256 {
        if unsafe { *text.add(n) } == 0 {
            let units = unsafe { std::slice::from_raw_parts(text, n) };
            return String::from_utf16(units).map_err(io::Error::other);
        }
    }
    Err(io::Error::other("invalid account SID string"))
}

fn profile_hash(path: &Path) -> io::Result<u64> {
    let absolute = std::path::absolute(path)?;
    // Resolve the first existing ancestor even before the worker creates a new
    // profile. First launch and a subsequent launch then select the same label.
    let mut parent = absolute.as_path();
    let mut missing = Vec::new();
    let mut resolved = loop {
        match std::fs::canonicalize(parent) {
            Ok(base) => break base,
            Err(e) if e.kind() == io::ErrorKind::NotFound => {
                missing.push(parent.file_name().ok_or(e)?);
                parent = parent
                    .parent()
                    .ok_or_else(|| io::Error::other("invalid profile path"))?;
            }
            Err(e) => return Err(e),
        }
    };
    for leaf in missing.into_iter().rev() {
        resolved.push(leaf);
    }
    // A non-secret name discriminator. The event's DACL grants access.
    let mut hash = 0xcbf29ce484222325u64;
    for w in resolved.as_os_str().encode_wide() {
        let unit = if (b'a' as u16..=b'z' as u16).contains(&w) {
            w - 32
        } else {
            w
        };
        for b in unit.to_le_bytes() {
            hash = (hash ^ u64::from(b)).wrapping_mul(0x100000001b3);
        }
    }
    Ok(hash)
}

pub(super) fn elect(path: &Path) -> io::Result<(OwnedHandle, bool, String)> {
    let user = sid()?;
    let hash = profile_hash(path)?;
    let title = format!("ImmichFolderWatch.Prototype.{user}.{hash:016x}");
    let event: Vec<_> = OsStr::new(&format!("Local\\{title}"))
        .encode_wide()
        .chain(Some(0))
        .collect();
    let acl: Vec<_> = format!("D:P(A;;GA;;;{user})")
        .encode_utf16()
        .chain(Some(0))
        .collect();
    let mut memory = null_mut();
    // Only this SID can signal the named event. Session isolation comes from Local\.
    if unsafe {
        ConvertStringSecurityDescriptorToSecurityDescriptorW(
            acl.as_ptr(),
            1,
            &mut memory,
            null_mut(),
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    let _acl = Local(memory);
    let attributes = SecurityAttributes {
        size: size_of::<SecurityAttributes>() as u32,
        descriptor: memory,
        inherit: 0,
    };
    let handle = unsafe { CreateEventW(&attributes, 0, 0, event.as_ptr()) };
    let last = unsafe { GetLastError() };
    if handle.is_null() {
        return Err(io::Error::from_raw_os_error(last as i32));
    }
    Ok((
        unsafe { OwnedHandle::from_raw_handle(handle) },
        last != 183,
        title,
    ))
}

pub(super) fn shutdown_event() -> io::Result<OwnedHandle> {
    // Unnamed, process-private manual-reset event.
    let handle = unsafe { CreateEventW(null(), 1, 0, null()) };
    if handle.is_null() {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(handle) })
}
pub(super) fn signal(handle: &OwnedHandle) -> io::Result<()> {
    if unsafe { SetEvent(handle.as_raw_handle()) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}
pub(super) fn german() -> bool {
    unsafe { GetUserDefaultUILanguage() & 0x3ff == 0x07 }
}
