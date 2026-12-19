//! Windows settings for the active connection of the current desktop user.
#![cfg(windows)]
#![allow(unsafe_code)]
#![deny(unsafe_op_in_unsafe_fn)]

use std::{
    io,
    net::{IpAddr, Ipv4Addr, Ipv6Addr},
    ptr::{self, NonNull},
    slice,
};
use windows_sys::Win32::{
    Foundation::{ERROR_SUCCESS, GlobalFree},
    NetworkManagement::IpHelper::{
        FreeMibTable, GetUnicastIpAddressTable, MIB_UNICASTIPADDRESS_ROW,
        MIB_UNICASTIPADDRESS_TABLE,
    },
    Networking::{
        WinHttp::{
            ERROR_WINHTTP_AUTODETECTION_FAILED, WINHTTP_AUTO_DETECT_TYPE_DHCP,
            WINHTTP_AUTO_DETECT_TYPE_DNS_A, WINHTTP_CURRENT_USER_IE_PROXY_CONFIG,
            WinHttpDetectAutoProxyConfigUrl, WinHttpGetIEProxyConfigForCurrentUser,
        },
        WinSock::{AF_INET, AF_INET6, AF_UNSPEC},
    },
};

pub struct Settings {
    pub auto_detect: bool,
    pub configured_script: bool,
    pub proxies: Option<String>,
    pub bypass: Option<String>,
}

struct Config(WINHTTP_CURRENT_USER_IE_PROXY_CONFIG);

impl Drop for Config {
    fn drop(&mut self) {
        for field in [
            self.0.lpszAutoConfigUrl,
            self.0.lpszProxy,
            self.0.lpszProxyBypass,
        ] {
            if !field.is_null() {
                // WinHTTP transfers each allocated string to this caller. No
                // pointer escapes Config and GlobalFree is its documented deallocator.
                unsafe { GlobalFree(field.cast()) };
            }
        }
    }
}

impl Config {
    fn string(&self, field: *const u16) -> io::Result<Option<String>> {
        if field.is_null() {
            return Ok(None);
        }
        // Only called on fields from a successful WinHTTP query. Each is a
        // NUL-terminated LPWSTR owned by self throughout this conversion.
        let mut len = 0;
        while len < 65_536 {
            if unsafe { *field.add(len) } == 0 {
                let units = unsafe { slice::from_raw_parts(field, len) };
                return String::from_utf16(units)
                    .map(Some)
                    .map_err(|_| io::ErrorKind::InvalidData.into());
            }
            len += 1;
        }
        Err(io::ErrorKind::InvalidData.into())
    }
}

pub fn current_user() -> io::Result<Settings> {
    let mut raw = WINHTTP_CURRENT_USER_IE_PROXY_CONFIG::default();
    // On success the properly aligned, zero-initialized out struct owns the
    // returned strings. WinHTTP does not retain a pointer to the local struct.
    if unsafe { WinHttpGetIEProxyConfigForCurrentUser(&mut raw) } == 0 {
        return Err(io::Error::last_os_error());
    }
    let config = Config(raw);
    Ok(Settings {
        auto_detect: config.0.fAutoDetect != 0,
        configured_script: config
            .string(config.0.lpszAutoConfigUrl)?
            .is_some_and(|s| !s.is_empty()),
        proxies: config.string(config.0.lpszProxy)?,
        bypass: config.string(config.0.lpszProxyBypass)?,
    })
}

/// Ask WinHTTP whether the connection actually supplies a WPAD script. The
/// default Windows auto-detect checkbox is also enabled on networks without one.
pub fn discovered_script() -> io::Result<bool> {
    let mut url = ptr::null_mut();
    // SAFETY: the writable pointer receives a GlobalAlloc string only on success.
    // No URL, API key or proxy credentials are provided to discovery.
    let ok = unsafe {
        WinHttpDetectAutoProxyConfigUrl(
            WINHTTP_AUTO_DETECT_TYPE_DHCP | WINHTTP_AUTO_DETECT_TYPE_DNS_A,
            &mut url,
        )
    };
    if ok == 0 {
        let error = io::Error::last_os_error();
        if error.raw_os_error() == Some(ERROR_WINHTTP_AUTODETECTION_FAILED as i32) {
            return Ok(false);
        }
        return Err(error);
    }
    if url.is_null() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "WinHTTP returned no discovery result",
        ));
    }
    // SAFETY: WinHTTP transferred this allocation; the script is neither read nor run.
    unsafe {
        GlobalFree(url.cast());
    }
    Ok(true)
}

struct UnicastTable(NonNull<MIB_UNICASTIPADDRESS_TABLE>);

impl UnicastTable {
    fn current() -> io::Result<Self> {
        let mut out = ptr::null_mut();
        // IP Helper transfers the allocation only on success.
        let error = unsafe { GetUnicastIpAddressTable(AF_UNSPEC, &mut out) };
        if error != ERROR_SUCCESS {
            return Err(io::Error::from_raw_os_error(error as i32));
        }
        NonNull::new(out)
            .map(Self)
            .ok_or_else(|| io::ErrorKind::InvalidData.into())
    }

    fn rows(&self) -> io::Result<&[MIB_UNICASTIPADDRESS_ROW]> {
        let table = self.0.as_ptr();
        // The successful query initialized NumEntries and that many rows.
        let count = unsafe { (*table).NumEntries } as usize;
        if count == 0 {
            return Ok(&[]);
        }
        if count > isize::MAX as usize / size_of::<MIB_UNICASTIPADDRESS_ROW>() {
            return Err(io::ErrorKind::InvalidData.into());
        }
        // Follow the C field offset (including native padding) without borrowing
        // its one-element placeholder. The returned slice borrows the allocation owner.
        let start = unsafe { ptr::addr_of!((*table).Table).cast::<MIB_UNICASTIPADDRESS_ROW>() };
        Ok(unsafe { slice::from_raw_parts(start, count) })
    }
}

impl Drop for UnicastTable {
    fn drop(&mut self) {
        // No row borrow survives this release of the original IP Helper allocation.
        unsafe { FreeMibTable(self.0.as_ptr().cast()) };
    }
}

/// The Windows manual bypass token `<local>` includes interface unicast addresses.
pub fn has_local_address(needle: IpAddr) -> io::Result<bool> {
    let table = UnicastTable::current()?;
    let rows = table.rows()?;
    Ok(rows.iter().any(|row| {
        // The common address-family field identifies the initialized union
        // member. The table remains owned until iteration is complete.
        let address = unsafe {
            match row.Address.si_family {
                AF_INET => IpAddr::V4(Ipv4Addr::from(
                    row.Address.Ipv4.sin_addr.S_un.S_addr.to_ne_bytes(),
                )),
                AF_INET6 if row.Address.Ipv6.Anonymous.sin6_scope_id == 0 => {
                    IpAddr::V6(Ipv6Addr::from(row.Address.Ipv6.sin6_addr.u.Byte))
                }
                _ => return false,
            }
        };
        needle == address
    }))
}
