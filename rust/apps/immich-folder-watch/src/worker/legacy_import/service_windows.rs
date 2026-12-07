//! Machine-side evidence and current-user selection for the retired Windows service.
use super::windows::inventory;
use safe_fs::VerifiedFile;
use std::{ffi::c_void, io, ptr};

const PREDECESSOR: &str = "{6763A86C-D420-4F63-8AF1-966E66548DEA}";
const KEY: &str = r"SOFTWARE\VoltKraft\Immich Folder Watch\ServiceUpgrade163";
const RECEIPT_POLICY: &str = "O:SYG:SYD:P(A;;KA;;;SY)(A;;KA;;;BA)(A;;KR;;;BU)";

#[link(name = "advapi32")]
unsafe extern "system" {
    fn OpenSCManagerW(machine: *const u16, database: *const u16, access: u32) -> *mut c_void;
    fn OpenServiceW(manager: *mut c_void, name: *const u16, access: u32) -> *mut c_void;
    fn CloseServiceHandle(handle: *mut c_void) -> i32;
    fn RegOpenKeyExW(
        parent: isize,
        sub: *const u16,
        options: u32,
        access: u32,
        key: *mut isize,
    ) -> i32;
    fn RegCloseKey(key: isize) -> i32;
    fn RegQueryValueExW(
        key: isize,
        name: *const u16,
        reserved: *mut u32,
        kind: *mut u32,
        data: *mut u8,
        bytes: *mut u32,
    ) -> i32;
    fn GetSecurityInfo(
        handle: isize,
        kind: u32,
        flags: u32,
        owner: *mut *mut c_void,
        group: *mut *mut c_void,
        dacl: *mut *mut c_void,
        sacl: *mut *mut c_void,
        descriptor: *mut *mut c_void,
    ) -> u32;
    fn ConvertSecurityDescriptorToStringSecurityDescriptorW(
        descriptor: *mut c_void,
        version: u32,
        flags: u32,
        text: *mut *mut u16,
        len: *mut u32,
    ) -> i32;
}
#[link(name = "kernel32")]
unsafe extern "system" {
    fn LocalFree(handle: *mut c_void) -> *mut c_void;
}

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(Some(0)).collect()
}

struct Service(*mut c_void);
impl Drop for Service {
    fn drop(&mut self) {
        unsafe { CloseServiceHandle(self.0) };
    }
}

fn require_retired_service() -> io::Result<()> {
    // All handles request query access only. Both names refer to this machine.
    let manager = unsafe { OpenSCManagerW(ptr::null(), ptr::null(), 1) };
    if manager.is_null() {
        return Err(io::Error::last_os_error());
    }
    let manager = Service(manager);
    let h = unsafe { OpenServiceW(manager.0, wide("ImmichFolderWatch").as_ptr(), 4) };
    if h.is_null() {
        let e = io::Error::last_os_error();
        return if e.raw_os_error() == Some(1060) {
            Ok(())
        } else {
            Err(e)
        };
    }
    let _service = Service(h);
    Err(io::Error::other(
        "Uninstall the legacy Windows service before migrating the profile.",
    ))
}

pub(super) fn successor_installed() -> io::Result<bool> {
    require_retired_service()?;
    inventory::require_no_wpf()?;
    match inventory::related_product(0)? {
        Some(id) if id.eq_ignore_ascii_case(inventory::SUCCESSOR) => {
            inventory::require_family(inventory::SUCCESSOR)?;
            Ok(true)
        }
        None if !inventory::installed(inventory::SHIPPING)?
            && !inventory::installed(inventory::SUCCESSOR)? =>
        {
            Ok(false)
        }
        _ => Err(io::Error::other(
            "Retire the installed predecessor before migrating the service profile.",
        )),
    }
}

struct Key(isize);
impl Drop for Key {
    fn drop(&mut self) {
        unsafe { RegCloseKey(self.0) };
    }
}

fn system_error(code: i32) -> io::Result<()> {
    if code == 0 {
        Ok(())
    } else {
        Err(io::Error::from_raw_os_error(code))
    }
}

/// `text` must be null or point to a readable, NUL-terminated Windows string.
unsafe fn matches_receipt_policy(text: *const u16) -> bool {
    !text.is_null()
        && RECEIPT_POLICY
            .encode_utf16()
            .chain(Some(0))
            .enumerate()
            // A shorter string fails at its NUL; a longer one fails at ours.
            .all(|(i, expected)| unsafe { *text.add(i) == expected })
}

impl Key {
    fn open() -> io::Result<Self> {
        let mut h = 0;
        // HKLM, 64-bit KEY_READ; inspect the key itself instead of following a final registry link.
        system_error(unsafe {
            RegOpenKeyExW(-2147483646, wide(KEY).as_ptr(), 8, 0x20019 | 0x100, &mut h)
        })?;
        let key = Key(h);
        key.require_machine_acl()?;
        Ok(key)
    }

    fn require_machine_acl(&self) -> io::Result<()> {
        struct Local(*mut c_void);
        impl Drop for Local {
            fn drop(&mut self) {
                unsafe { LocalFree(self.0) };
            }
        }
        let mut d = ptr::null_mut();
        let null = ptr::null_mut();
        // SE_REGISTRY_KEY, owner, primary group and DACL.
        system_error(
            unsafe { GetSecurityInfo(self.0, 4, 7, null, null, null, null, &mut d) } as i32,
        )?;
        let descriptor = Local(d);
        let mut text = ptr::null_mut();
        // The optional size is the allocated capacity and can exceed the string length.
        if unsafe {
            ConvertSecurityDescriptorToStringSecurityDescriptorW(
                descriptor.0,
                1,
                7,
                &mut text,
                ptr::null_mut(),
            )
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        let _owned = Local(text.cast());
        // SAFETY: the converter returns a NUL-terminated string owned by `_owned`.
        if !unsafe { matches_receipt_policy(text) } {
            return Err(io::Error::other(
                "The service upgrade receipt is not machine-controlled.",
            ));
        }
        Ok(())
    }

    fn value(&self, name: &str, ty: u32) -> io::Result<Vec<u16>> {
        let mut data = [0u16; 256];
        let mut size = 512;
        let mut kind = 0;
        system_error(unsafe {
            RegQueryValueExW(
                self.0,
                wide(name).as_ptr(),
                ptr::null_mut(),
                &mut kind,
                data.as_mut_ptr().cast(),
                &mut size,
            )
        })?;
        if kind != ty || size % 2 != 0 || size > 512 {
            return Err(io::Error::other("Invalid machine service upgrade value."));
        }
        Ok(data[..(size / 2) as usize].to_vec())
    }

    fn matches(&self, name: &str, expected: &str) -> io::Result<bool> {
        Ok(self.value(name, 1)? == wide(expected))
    }
}

pub(super) fn expects_service_copy() -> io::Result<bool> {
    match Key::open() {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(error),
    }
}

pub(super) fn check_receipt(sid: &str, original: &VerifiedFile, sha: &str) -> io::Result<()> {
    let key = Key::open()?;
    let id = original.identity().to_bytes();
    let volume = u64::from_be_bytes(id[..8].try_into().expect("volume length"));
    let file_id = id[8..]
        .iter()
        .rev()
        .map(|b| format!("{b:02x}"))
        .collect::<String>();
    let package = inventory::machine_property(inventory::SUCCESSOR, "PackageCode")?
        .filter(|s| s.len() == 38 && s.starts_with('{') && s.ends_with('}'))
        .ok_or_else(|| io::Error::other("Missing registered successor MSI package code."))?;
    for (name, value) in [
        ("Predecessor", PREDECESSOR),
        ("Successor", inventory::SUCCESSOR),
        ("UserSid", sid),
        ("SourceSha256", sha),
        ("SourceVolume", &format!("{volume:016x}")),
        ("SourceFileId", &file_id),
        ("PackageCode", &package),
    ] {
        if !key.matches(name, value)? {
            return Err(io::Error::other(
                "The service upgrade receipt does not match this user, installation and original configuration.",
            ));
        }
    }
    if key.value("Complete", 4)? != [1, 0] {
        return Err(io::Error::other(
            "The service upgrade transaction has not completed.",
        ));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{RECEIPT_POLICY, matches_receipt_policy, wide};

    #[test]
    fn receipt_policy_ends_at_its_terminator_even_in_a_larger_buffer() {
        let mut exact = wide(RECEIPT_POLICY);
        assert!(unsafe { matches_receipt_policy(exact.as_ptr()) });
        exact.extend([0, 0x1234]);
        assert!(unsafe { matches_receipt_policy(exact.as_ptr()) });
    }

    #[test]
    fn receipt_policy_requires_the_entire_owner_group_and_protected_dacl() {
        for policy in [
            String::new(),
            RECEIPT_POLICY.replace("O:SY", "O:BU"),
            RECEIPT_POLICY.replace("G:SY", "G:BU"),
            RECEIPT_POLICY.replace("D:P", "D:"),
            RECEIPT_POLICY.replace("KR", "KA"),
            RECEIPT_POLICY.trim_end_matches(')').to_owned(),
            format!("{RECEIPT_POLICY}(A;;KA;;;WD)"),
        ] {
            assert!(!unsafe { matches_receipt_policy(wide(&policy).as_ptr()) });
        }
        assert!(!unsafe { matches_receipt_policy(std::ptr::null()) });
    }
}
