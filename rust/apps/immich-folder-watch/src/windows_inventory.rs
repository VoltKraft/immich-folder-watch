//! Inventory the shipping per-machine MSI family and running images in all sessions.
use std::{
    ffi::c_void,
    io, mem,
    os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle},
};
#[cfg(target_arch = "x86_64")]
use std::{
    ffi::{OsStr, OsString},
    os::windows::ffi::{OsStrExt, OsStringExt},
    path::PathBuf,
    ptr,
};
#[cfg(target_arch = "x86_64")]
pub(crate) const SHIPPING: &str = "{50554B02-DB63-4388-A959-8F0B25856F5A}";
#[cfg(target_arch = "x86_64")]
pub(crate) const SUCCESSOR: &str = "{49CDD0D7-6CB8-57BF-9755-A302B1363355}";
#[cfg(target_arch = "x86_64")]
const MACHINE: u32 = 4;
#[cfg(target_arch = "x86_64")]
fn wide(text: &OsStr) -> Vec<u16> {
    text.encode_wide().chain(Some(0)).collect()
}

const ERROR_NO_MORE_ITEMS: u32 = 259;
const ERROR_NO_MORE_FILES: i32 = 18;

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
    image: [u16; 260],
}
#[link(name = "msi")]
unsafe extern "system" {
    #[cfg(target_arch = "x86_64")]
    fn MsiGetComponentPathExW(
        product: *const u16,
        component: *const u16,
        user_sid: *const u16,
        context: u32,
        buffer: *mut u16,
        length: *mut u32,
    ) -> i32;
    #[cfg(target_arch = "x86_64")]
    fn MsiGetProductInfoExW(
        product: *const u16,
        user_sid: *const u16,
        context: u32,
        property: *const u16,
        buffer: *mut u16,
        length: *mut u32,
    ) -> u32;
    fn MsiEnumRelatedProductsW(
        upgrade: *const u16,
        reserved: u32,
        index: u32,
        code: *mut u16,
    ) -> u32;
}
#[link(name = "kernel32")]
unsafe extern "system" {
    fn CreateToolhelp32Snapshot(flags: u32, pid: u32) -> *mut c_void;
    fn Process32FirstW(snapshot: *mut c_void, entry: *mut ProcessEntry) -> i32;
    fn Process32NextW(snapshot: *mut c_void, entry: *mut ProcessEntry) -> i32;
}

/// Return the MSI product at this index in the shipping upgrade family.
pub(crate) fn related_product(index: u32) -> io::Result<Option<String>> {
    let upgrade: Vec<u16> = "{F82E51D6-6D61-4A5D-B8AA-9D84A5D0D57D}"
        .encode_utf16()
        .chain(Some(0))
        .collect();
    let mut code = [0; 39];
    // MSI writes at most 39 WCHARs (braced GUID and NUL) for one related product.
    match unsafe { MsiEnumRelatedProductsW(upgrade.as_ptr(), 0, index, code.as_mut_ptr()) } {
        ERROR_NO_MORE_ITEMS => Ok(None),
        0 if code[38] == 0 => String::from_utf16(&code[..38])
            .map(Some)
            .map_err(io::Error::other),
        0 => Err(io::Error::other("Invalid Windows Installer product code")),
        error => Err(io::Error::from_raw_os_error(error as i32)),
    }
}

#[cfg(target_arch = "x86_64")]
pub(crate) fn machine_property(product: &str, property: &str) -> io::Result<Option<String>> {
    // Both State and PackageCode fit in a braced GUID-sized buffer. Request
    // only per-machine properties, using a null SID as required by MSI.
    let mut buffer = [0u16; 39];
    let mut length = buffer.len() as u32;
    let result = unsafe {
        MsiGetProductInfoExW(
            wide(product.as_ref()).as_ptr(),
            ptr::null(),
            MACHINE,
            wide(property.as_ref()).as_ptr(),
            buffer.as_mut_ptr(),
            &mut length,
        )
    };
    match result {
        0 if (length as usize) < buffer.len() && buffer[length as usize] == 0 => {
            String::from_utf16(&buffer[..length as usize])
                .map(Some)
                .map_err(io::Error::other)
        }
        0 => Err(io::Error::other("Incomplete Windows Installer property.")),
        1605 => Ok(None), // ERROR_UNKNOWN_PRODUCT
        error => Err(io::Error::from_raw_os_error(error as i32)),
    }
}

#[cfg(target_arch = "x86_64")]
pub(crate) fn installed(product: &str) -> io::Result<bool> {
    match machine_property(product, "State")?.as_deref() {
        Some("5") => Ok(true),
        None => Ok(false),
        Some(_) => Err(io::Error::other(format!(
            "Incomplete MSI registration for {product}"
        ))),
    }
}

#[cfg(target_arch = "x86_64")]
pub(crate) fn require_family(expected: &str) -> io::Result<()> {
    if !related_product(0)?.is_some_and(|code| code.eq_ignore_ascii_case(expected))
        || related_product(1)?.is_some()
        || !installed(expected)?
    {
        return Err(io::Error::other(format!(
            "Expected one installed MSI family member, {expected}"
        )));
    }
    Ok(())
}

#[cfg(target_arch = "x86_64")]
pub(crate) fn machine_component(product: &str, component: &str) -> io::Result<PathBuf> {
    let mut path = vec![0; 32_768];
    let mut length = path.len() as u32;
    // Retrieve only the registered machine keypath for this exact component.
    let state = unsafe {
        MsiGetComponentPathExW(
            wide(product.as_ref()).as_ptr(),
            wide(component.as_ref()).as_ptr(),
            ptr::null(),
            MACHINE,
            path.as_mut_ptr(),
            &mut length,
        )
    };
    if state != 3 || length as usize >= path.len() || path[length as usize] != 0 {
        return Err(io::Error::other(format!(
            "The registered MSI component is not installed locally (state {state})."
        )));
    }
    Ok(PathBuf::from(OsString::from_wide(&path[..length as usize])))
}

pub(crate) fn require_no_wpf() -> io::Result<()> {
    // TH32CS_SNAPPROCESS returns an owned kernel handle or INVALID_HANDLE_VALUE.
    let raw = unsafe { CreateToolhelp32Snapshot(2, 0) };
    if raw as isize == -1 {
        return Err(io::Error::last_os_error());
    }
    let snapshot = unsafe { OwnedHandle::from_raw_handle(raw) };
    // PROCESSENTRY32W is a C structure of plain integers. Both calls require dwSize.
    let mut item: ProcessEntry = unsafe { mem::zeroed() };
    item.size = mem::size_of::<ProcessEntry>() as u32;
    if unsafe { Process32FirstW(snapshot.as_raw_handle(), &mut item) } == 0 {
        return Err(io::Error::last_os_error());
    }
    loop {
        let end = item
            .image
            .iter()
            .position(|&x| x == 0)
            .ok_or_else(|| io::Error::other("invalid process image name"))?;
        if String::from_utf16_lossy(&item.image[..end])
            .eq_ignore_ascii_case("ImmichFolderWatch.exe")
        {
            return Err(io::Error::other(
                "Quit the .NET application in all Windows sessions before using the imported profile.",
            ));
        }
        if unsafe { Process32NextW(snapshot.as_raw_handle(), &mut item) } == 0 {
            let error = io::Error::last_os_error();
            return if error.raw_os_error() == Some(ERROR_NO_MORE_FILES) {
                Ok(())
            } else {
                Err(error)
            };
        }
    }
}
