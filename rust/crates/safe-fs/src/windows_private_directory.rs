//! Create a directory with its final inheritable DACL in the native create request.
use super::{
    DIRECTORY_ACCESS, FILE_CREATE, FILE_DIRECTORY_FILE, READ_CONTROL, SHARE_READ_WRITE, denied,
    open_with_security,
};
use std::ffi::{CStr, CString, OsStr, c_char, c_void};
use std::fs::File;
use std::io;
use std::os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle};
use std::ptr::{self, null_mut};

const OWNER_AND_DACL: u32 = 1 | 4;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetCurrentProcess() -> RawHandle;
    fn LocalFree(memory: *mut c_void) -> *mut c_void;
}

#[link(name = "advapi32")]
unsafe extern "system" {
    fn GetSecurityDescriptorOwner(
        sd: *const c_void,
        owner: *mut *mut c_void,
        defaulted: *mut i32,
    ) -> i32;
    fn GetSecurityDescriptorDacl(
        sd: *const c_void,
        present: *mut i32,
        acl: *mut *mut c_void,
        defaulted: *mut i32,
    ) -> i32;
    fn GetAclInformation(acl: *mut c_void, info: *mut c_void, len: u32, class: u32) -> i32;
    fn GetAce(acl: *mut c_void, index: u32, ace: *mut *mut c_void) -> i32;

    fn OpenProcessToken(process: RawHandle, access: u32, token: *mut RawHandle) -> i32;
    fn GetTokenInformation(
        token: RawHandle,
        class: u32,
        data: *mut c_void,
        size: u32,
        used: *mut u32,
    ) -> i32;
    fn ConvertSidToStringSidA(sid: *const c_void, text: *mut *mut c_char) -> i32;
    fn ConvertStringSecurityDescriptorToSecurityDescriptorA(
        sddl: *const c_char,
        revision: u32,
        descriptor: *mut *mut c_void,
        size: *mut u32,
    ) -> i32;
    fn ConvertSecurityDescriptorToStringSecurityDescriptorA(
        descriptor: *const c_void,
        revision: u32,
        info: u32,
        sddl: *mut *mut c_char,
        size: *mut u32,
    ) -> i32;
    fn GetSecurityInfo(
        handle: RawHandle,
        kind: u32,
        info: u32,
        owner: *mut *mut c_void,
        group: *mut *mut c_void,
        dacl: *mut *mut c_void,
        sacl: *mut *mut c_void,
        descriptor: *mut *mut c_void,
    ) -> u32;
}

/// Owned LocalAlloc result returned by the Windows security APIs.
struct Local(*mut c_void);
impl Drop for Local {
    fn drop(&mut self) {
        // SAFETY: created only after one of the allocating APIs succeeds.
        unsafe { LocalFree(self.0) };
    }
}

impl Local {
    fn text(&self) -> io::Result<String> {
        // SAFETY: callers use this only for successful SID/SDDL conversions,
        // which return NUL-terminated ASCII strings valid until LocalFree.
        let bytes = unsafe { CStr::from_ptr(self.0.cast()) };
        Ok(bytes.to_str().map_err(io::Error::other)?.to_owned())
    }
}

fn process_token() -> io::Result<OwnedHandle> {
    let mut token = null_mut();
    // SAFETY: the output receives a query-only handle to this process's token.
    if unsafe { OpenProcessToken(GetCurrentProcess(), 8, &mut token) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(unsafe { OwnedHandle::from_raw_handle(token) })
}

/// Obtain the current non-elevated desktop account, excluding session zero.
pub fn windows_login_user_sid() -> io::Result<String> {
    let token = process_token()?;
    let field = |class| -> io::Result<u32> {
        let mut data = 0u32;
        let mut used = 0;
        // SAFETY: TokenElevation and TokenSessionId both return a single DWORD.
        if unsafe {
            GetTokenInformation(
                token.as_raw_handle(),
                class,
                (&mut data as *mut u32).cast(),
                4,
                &mut used,
            )
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        if used != 4 {
            return Err(io::Error::other("unexpected Windows token data"));
        }
        Ok(data)
    };
    if field(20)? != 0 || field(12)? == 0 {
        return Err(denied(
            "Run the profile migration in the signed-in, non-elevated user account.",
        ));
    }
    token_sid(&token)
}

fn user_sid() -> io::Result<String> {
    token_sid(&process_token()?)
}

fn token_sid(token: &OwnedHandle) -> io::Result<String> {
    let mut needed = 0;
    // SAFETY: the initial TokenUser length query has a null buffer.
    unsafe { GetTokenInformation(token.as_raw_handle(), 1, null_mut(), 0, &mut needed) };
    if !(size_of::<usize>() as u32..=65536).contains(&needed) {
        return Err(io::Error::other("could not size the Windows account token"));
    }
    let mut data = vec![0usize; (needed as usize).div_ceil(size_of::<usize>())];
    let mut text = null_mut();
    // SAFETY: TokenUser returns an aligned SID_AND_ATTRIBUTES whose first
    // field points to the SID in this live token buffer.
    if unsafe {
        GetTokenInformation(
            token.as_raw_handle(),
            1,
            data.as_mut_ptr().cast(),
            needed,
            &mut needed,
        )
    } == 0
        || unsafe { ConvertSidToStringSidA(data[0] as *const c_void, &mut text) } == 0
    {
        return Err(io::Error::last_os_error());
    }
    Local(text.cast()).text()
}

pub(super) struct Descriptor(Local);

impl Descriptor {
    pub(super) fn as_ptr(&self) -> *const c_void {
        self.0.0
    }

    fn for_user() -> io::Result<Self> {
        Self::for_current_user("OICI")
    }

    pub(super) fn for_file() -> io::Result<Self> {
        Self::for_current_user("")
    }

    fn for_current_user(flags: &str) -> io::Result<Self> {
        let user = user_sid()?;
        let mut sddl = format!("O:{user}D:P(A;{flags};FA;;;SY)(A;{flags};FA;;;BA)");
        if user != "S-1-5-18" {
            sddl.push_str(&format!("(A;{flags};FA;;;{user})"));
        }
        let text = CString::new(sddl)?;
        let mut descriptor = null_mut();
        // SAFETY: Windows parses this NUL-terminated SDDL into an owned descriptor.
        if unsafe {
            ConvertStringSecurityDescriptorToSecurityDescriptorA(
                text.as_ptr(),
                1,
                &mut descriptor,
                null_mut(),
            )
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        Ok(Self(Local(descriptor)))
    }

    fn read(file: &File) -> io::Result<Self> {
        let mut descriptor = null_mut();
        // SAFETY: SE_FILE_OBJECT, one live handle with READ_CONTROL, and only
        // the independently allocated descriptor output are requested.
        let result = unsafe {
            GetSecurityInfo(
                file.as_raw_handle(),
                1,
                OWNER_AND_DACL,
                null_mut(),
                null_mut(),
                null_mut(),
                null_mut(),
                &mut descriptor,
            )
        };
        if result != 0 {
            return Err(io::Error::from_raw_os_error(result as i32));
        }
        Ok(Self(Local(descriptor)))
    }

    fn sddl(&self) -> io::Result<String> {
        let mut text = null_mut();
        // SAFETY: the owned descriptor stays live until the OS copies its owner
        // and DACL to a separately owned, NUL-terminated SDDL string.
        if unsafe {
            ConvertSecurityDescriptorToStringSecurityDescriptorA(
                self.as_ptr(),
                1,
                OWNER_AND_DACL,
                &mut text,
                ptr::null_mut(),
            )
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        Local(text.cast()).text()
    }
}

fn protected_policy(sddl: &str) -> io::Result<(&str, &str)> {
    let (owner, dacl) = sddl
        .split_once("D:")
        .ok_or_else(|| denied("missing directory DACL"))?;
    let (flags, aces) = dacl
        .split_once('(')
        .ok_or_else(|| denied("empty directory DACL"))?;
    // The filesystem may additionally report automatic inheritance processing.
    if !owner.starts_with("O:") || !flags.contains('P') {
        return Err(denied("the directory has no protected owner and DACL"));
    }
    Ok((owner, aces))
}

pub(super) fn create(parent: &File, name: &OsStr) -> io::Result<File> {
    admit(parent, name, FILE_CREATE)
}

pub(super) fn ensure(parent: &File, name: &OsStr) -> io::Result<File> {
    const FILE_OPEN_IF: u32 = 3;
    admit(parent, name, FILE_OPEN_IF)
}

pub(super) fn open(parent: &File, name: &OsStr) -> io::Result<File> {
    admit(parent, name, super::FILE_OPEN)
}

fn admit(parent: &File, name: &OsStr, disposition: u32) -> io::Result<File> {
    let requested = Descriptor::for_user()?;
    let directory = open_with_security(
        parent,
        name,
        DIRECTORY_ACCESS | READ_CONTROL,
        SHARE_READ_WRITE,
        disposition,
        FILE_DIRECTORY_FILE,
        Some(&requested),
    )?;
    let actual = Descriptor::read(&directory)?.sddl()?;
    if protected_policy(&requested.sddl()?)? != protected_policy(&actual)? {
        return Err(denied(
            "the filesystem did not preserve the private directory permissions",
        ));
    }
    Ok(directory)
}

pub(super) fn require_member(file: &File) -> io::Result<()> {
    let expected = Descriptor::for_user()?.sddl()?;
    let (owner, aces) = protected_policy(&expected)?;
    let handle = super::reopen_pinned(file, READ_CONTROL)?;
    let actual = Descriptor::read(&handle)?.sddl()?;
    let (file_owner, permissions) = actual
        .split_once("D:")
        .ok_or_else(|| denied("missing private file DACL"))?;
    let (flags, entries) = permissions
        .split_once('(')
        .ok_or_else(|| denied("empty private file DACL"))?;
    // The local system and administrators also receive explicit full control
    // on the parent. An elevated account can create a file owned by either.
    let inherited = entries == aces.replace(";OICI;", ";ID;");
    let protected = flags.contains('P') && entries == aces.replace(";OICI;", ";;");
    if ![owner, "O:SY", "O:BA"].contains(&file_owner) || !(inherited || protected) {
        return Err(denied(
            "the file does not have the private profile permissions",
        ));
    }
    Ok(())
}

impl crate::VerifiedFile {
    /// Require administrative ownership and control of the retained file and the
    /// machine directory chain. A new sibling may be created in ProgramData.
    /// No ordinary account may replace the selected child or rewrite its data.
    pub fn require_machine_source_permissions(&self) -> io::Result<()> {
        super::info(&self.file)?.require(crate::EntryKind::File)?;
        Descriptor::read(&self.file)?.require_machine_permissions(false)?;
        let mut dir = Some(&self.parent);
        while let Some(current) = dir {
            super::info(&current.0.file)?.require(crate::EntryKind::Directory)?;
            Descriptor::read(&current.0.file)?.require_machine_permissions(true)?;
            dir = current.0._parent.as_ref();
        }
        Ok(())
    }
}

fn trustee(sid: *const c_void) -> io::Result<String> {
    let mut s = null_mut();
    // The caller supplies the owner or an ordinary ACCESS_ALLOWED_ACE SID
    // from the live descriptor that Windows constructed for this file.
    if sid.is_null() || unsafe { ConvertSidToStringSidA(sid, &mut s) } == 0 {
        return Err(denied("invalid NTFS trustee"));
    }
    Local(s.cast()).text()
}

fn machine_principal(sid: &str) -> bool {
    matches!(
        sid,
        "S-1-5-18"
            | "S-1-5-32-544"
            | "S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"
    )
}

impl Descriptor {
    fn require_machine_permissions(&self, directory: bool) -> io::Result<()> {
        let mut owner = null_mut();
        let mut defaulted = 0;
        // The returned pointers borrow the descriptor returned by GetSecurityInfo.
        if unsafe { GetSecurityDescriptorOwner(self.as_ptr(), &mut owner, &mut defaulted) } == 0 {
            return Err(io::Error::last_os_error());
        }
        if !machine_principal(&trustee(owner)?) {
            return Err(denied(
                "the service source is not owned by a machine administrator",
            ));
        }
        let mut present = 0;
        let mut acl = null_mut();
        if unsafe {
            GetSecurityDescriptorDacl(self.as_ptr(), &mut present, &mut acl, &mut defaulted)
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        if present == 0 || acl.is_null() {
            return Err(denied("the service source has no restricting DACL"));
        }
        let mut size_info = [0u32; 3]; // ACL_SIZE_INFORMATION, first field is AceCount.
        if unsafe { GetAclInformation(acl, size_info.as_mut_ptr().cast(), 12, 2) } == 0 {
            return Err(io::Error::last_os_error());
        }
        // READ_CONTROL, SYNCHRONIZE, generic read/execute, and the specific read
        // and execute rights allowed by FILE_GENERIC_READ | FILE_GENERIC_EXECUTE.
        let read_only = 0x0012_00a9 | 0x8000_0000 | 0x2000_0000;
        // FILE_ADD_FILE / FILE_ADD_SUBDIRECTORY cannot delete an existing child.
        let allowed = if directory {
            read_only | 0x6
        } else {
            read_only
        };
        for index in 0..size_info[0] {
            let mut ace = null_mut();
            if unsafe { GetAce(acl, index, &mut ace) } == 0 {
                return Err(io::Error::last_os_error());
            }
            let start = std::ptr::NonNull::new(ace.cast::<u8>())
                .ok_or_else(|| denied("missing NTFS access entry"))?
                .as_ptr();
            // Every ACE starts with the same four-byte ACE_HEADER. Skip inherit-only
            // entries and ordinary denies. Never subtract denies to cancel a grant.
            let (kind, flags) = unsafe { (*start, *start.add(1)) };
            if flags & 8 != 0 || kind == 1 {
                continue;
            }
            if kind != 0 {
                return Err(denied("unsupported access entry on the service source"));
            }
            let size = unsafe { start.add(2).cast::<u16>().read_unaligned() };
            if size < 16 {
                return Err(denied("invalid NTFS allowed access entry"));
            }
            // ACCESS_ALLOWED_ACE.Mask starts at offset 4 and its variable SID at 8.
            // GetAce refers to a validated, live ACL owned by this descriptor.
            let mask = unsafe { start.add(4).cast::<u32>().read_unaligned() };
            if mask & !allowed != 0 {
                let sid = trustee(unsafe { start.add(8) }.cast())?;
                // Stock ProgramData grants Users creation and directory attribute
                // and EA writes on this container and child containers. Each
                // retained directory contains the pinned child. This ACE grants
                // neither deletion nor control of that child's data or DACL.
                let program_data_users = directory
                    && sid == "S-1-5-32-545"
                    && flags & !0x10 == 0x02 // container-inherit, optionally inherited
                    && mask == 0x116;
                if !machine_principal(&sid) && !program_data_users {
                    return Err(denied(
                        "another account can change or replace the service source",
                    ));
                }
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_child_file_inherits_the_recovery_directory_trustees() {
        let profile = crate::test_support::Synthetic::new();
        let root = profile.root();
        let _directory = root
            .create_private_directory_new(OsStr::new("new"))
            .unwrap();
        let path = profile.0.join("new").join("child");
        std::fs::write(&path, b"synthetic").unwrap();
        let expected = Descriptor::for_user().unwrap().sddl().unwrap();
        let actual = Descriptor::read(&File::open(path).unwrap())
            .unwrap()
            .sddl()
            .unwrap();
        let (_, requested) = protected_policy(&expected).unwrap();
        let (_, inherited) = actual.split_once('(').unwrap();
        assert_eq!(inherited, requested.replace(";OICI;", ";ID;"));
    }

    #[test]
    fn a_receipt_in_an_ordinary_directory_has_a_protected_file_acl() {
        let profile = crate::test_support::Synthetic::new();
        let root = profile.root();
        let name = OsStr::new("first-start");
        let file = root.create_private_receipt(name).unwrap();
        let secured = super::super::reopen_pinned(&file, READ_CONTROL).unwrap();
        let actual = Descriptor::read(&secured).unwrap().sddl().unwrap();
        let expected = Descriptor::for_file().unwrap().sddl().unwrap();
        assert_eq!(
            protected_policy(&actual).unwrap(),
            protected_policy(&expected).unwrap()
        );
        root.open_private_file(name)
            .unwrap()
            .append_private_record(b"ready")
            .unwrap();
    }
}

#[cfg(test)]
mod machine_source_tests {
    use super::*;

    #[test]
    fn retained_source_and_all_its_parents_grant_descriptor_reads() {
        let profile = crate::test_support::Synthetic::new();
        let root = profile.root();
        let name = OsStr::new("config.yaml");
        std::fs::write(profile.0.join(name), b"synthetic").unwrap();
        if crate::test_support::smb_fixture_name().is_some() {
            assert!(root.hold_machine_source_file(&profile.0, name).is_err());
            return;
        }
        let held = root.hold_machine_source_file(&profile.0, name).unwrap();
        Descriptor::read(&held.file).unwrap();
        let mut dir = Some(&held.parent);
        while let Some(current) = dir {
            Descriptor::read(&current.0.file).unwrap();
            dir = current.0._parent.as_ref();
        }
        let other = root
            .create_private_directory_new(OsStr::new("other"))
            .unwrap();
        assert!(other.hold_machine_source_file(&profile.0, name).is_err());
    }

    fn check(policy: &str, directory: bool) -> bool {
        let text = CString::new(policy).unwrap();
        let mut sd = null_mut();
        assert_ne!(
            unsafe {
                ConvertStringSecurityDescriptorToSecurityDescriptorA(
                    text.as_ptr(),
                    1,
                    &mut sd,
                    null_mut(),
                )
            },
            0
        );
        Descriptor(Local(sd))
            .require_machine_permissions(directory)
            .is_ok()
    }
    #[test]
    fn inherited_machine_acl_allows_reads_and_sibling_creation_but_preserves_the_original() {
        let base = "O:SYD:AI(A;ID;FA;;;SY)(A;ID;FA;;;BA)(A;ID;0x1200a9;;;BU)";
        assert!(check(base, false));
        let create = format!("{base}(A;CIID;0x6;;;AU)(A;OICIIOID;FA;;;CO)");
        assert!(check(&create, true));
        assert!(!check(&create, false));
        for ace in ["(A;CI;DCLCRPCR;;;BU)", "(A;CIID;DCLCRPCR;;;BU)"] {
            assert!(check(&format!("{base}{ace}"), true));
            assert!(!check(&format!("{base}{ace}"), false));
        }
        for ace in [
            "(A;CI;DCLCRPCR;;;AU)",
            "(A;OICI;DCLCRPCR;;;BU)",
            "(A;CI;0x156;;;BU)",   // also FILE_DELETE_CHILD
            "(A;CI;0x40116;;;BU)", // also WRITE_DAC
            "(A;CI;0x80116;;;BU)", // also WRITE_OWNER
        ] {
            assert!(!check(&format!("{base}{ace}"), true));
        }
        for right in ["FW", "WD", "WO", "SD", "0x40", "GW", "GA"] {
            assert!(!check(&format!("{base}(A;ID;{right};;;BU)"), false));
            assert!(!check(&format!("{base}(A;ID;{right};;;BU)"), true));
        }
        assert!(!check("O:BUD:AI(A;ID;FA;;;SY)(A;ID;FR;;;BU)", false));
        assert!(!check("O:SYD:NO_ACCESS_CONTROL", false));
    }

    #[test]
    fn retired_service_keeps_its_inherited_programdata_permissions() {
        let parent = "O:SYG:SYD:PAI(A;OICIIO;GA;;;CO)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;0x1200a9;;;BU)(A;CI;DCLCRPCR;;;BU)";
        let directory = "O:SYG:SYD:AI(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)(A;OICIIOID;GA;;;CO)(A;OICIID;0x1200a9;;;BU)(A;CIID;DCLCRPCR;;;BU)";
        let config = "O:SYG:SYD:AI(A;ID;FA;;;SY)(A;ID;FA;;;BA)(A;ID;0x1200a9;;;BU)";
        assert!(check(parent, true) && check(directory, true) && check(config, false));
    }
}
