//! Inventory the shipping per-machine MSI family and running images in all sessions.
use std::{
    ffi::c_void,
    io, mem,
    os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle},
};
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
