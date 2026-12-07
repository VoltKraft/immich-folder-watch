use super::inventory;
use safe_fs::{Directory, FileIdentity};
use sha2::{Digest, Sha256};
use std::{
    ffi::{OsStr, OsString, c_void},
    fs::{File, OpenOptions},
    io::{self, Read},
    os::windows::{
        ffi::{OsStrExt, OsStringExt},
        fs::OpenOptionsExt,
        io::AsRawHandle,
    },
    path::{Component, Path, PathBuf, Prefix},
    ptr,
};

const SHIPPING: &str = "{50554B02-DB63-4388-A959-8F0B25856F5A}";
const COMPONENT: &str = "{60DA48D0-8717-5313-82A1-051AF3056A20}";
const SUCCESSOR: &str = "{49CDD0D7-6CB8-57BF-9755-A302B1363355}";
const APPHOST_SHA256: &str = "b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675";

#[link(name = "msi")]
unsafe extern "system" {
    fn MsiGetComponentPathExW(
        product: *const u16,
        component: *const u16,
        user_sid: *const u16,
        context: u32,
        buffer: *mut u16,
        length: *mut u32,
    ) -> i32;
    fn MsiGetProductInfoExW(
        product: *const u16,
        user_sid: *const u16,
        context: u32,
        property: *const u16,
        buffer: *mut u16,
        length: *mut u32,
    ) -> u32;
    fn MsiSetInternalUI(level: u32, owner: *mut *mut c_void) -> u32;
    fn MsiInstallProductW(package: *const u16, command: *const u16) -> u32;
}

#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetDriveTypeW(root: *const u16) -> u32;
    fn GetVolumeNameForVolumeMountPointW(root: *const u16, name: *mut u16, capacity: u32) -> i32;
    fn GetFinalPathNameByHandleW(
        file: *mut c_void,
        name: *mut u16,
        capacity: u32,
        flags: u32,
    ) -> u32;
    fn GetModuleHandleW(name: *const u16) -> *mut c_void;
    fn GetModuleHandleExW(flags: u32, name_or_address: *const u16, module: *mut *mut c_void)
    -> i32;
    fn FindResourceExW(
        module: *mut c_void,
        kind: *const u16,
        name: *const u16,
        lang: u16,
    ) -> *mut c_void;
    fn SizeofResource(module: *mut c_void, resource: *mut c_void) -> u32;
    fn LoadResource(module: *mut c_void, resource: *mut c_void) -> *mut c_void;
    fn LockResource(resource: *mut c_void) -> *const u8;
}

#[link(name = "advapi32")]
unsafe extern "system" {
    fn GetTokenInformation(
        token: *mut c_void,
        class: u32,
        data: *mut c_void,
        len: u32,
        used: *mut u32,
    ) -> i32;
    fn IsWellKnownSid(sid: *const c_void, kind: u32) -> i32;
}

const MACHINE: u32 = 4;
const SHARE_READ: u32 = 1;
const SHARE_DELETE: u32 = 4;

fn wide(text: &OsStr) -> Vec<u16> {
    text.encode_wide().chain(Some(0)).collect()
}

fn require_system_drive_namespace() -> io::Result<()> {
    // LocalSystem threads resolve drive letters in the global DOS namespace.
    // Check the effective token in case the caller is impersonating another user.
    const CURRENT_THREAD_EFFECTIVE_TOKEN: *mut c_void = -6isize as *mut c_void;
    const TOKEN_USER: u32 = 1;
    const WIN_LOCAL_SYSTEM_SID: u32 = 22;
    // Aligned storage for TOKEN_USER and its inline SID (SECURITY_MAX_SID_SIZE = 68).
    let mut data = [0usize; 16];
    let mut used = 0;
    if unsafe {
        GetTokenInformation(
            CURRENT_THREAD_EFFECTIVE_TOKEN,
            TOKEN_USER,
            data.as_mut_ptr().cast(),
            size_of_val(&data) as u32,
            &mut used,
        )
    } == 0
    {
        return Err(io::Error::last_os_error());
    }
    // The first field of TOKEN_USER is the user SID pointer, owned by data.
    if unsafe { IsWellKnownSid(data[0] as *const c_void, WIN_LOCAL_SYSTEM_SID) } == 0 {
        return Err(io::Error::other(
            "Run this machine upgrade client as LocalSystem.",
        ));
    }
    Ok(())
}

fn package_pin() -> io::Result<[u8; 32]> {
    // The builder binds the finished MSI digest into RT_RCDATA 24001 of this PE.
    // Require the resource bytes to reside in the running image itself, even on
    // systems where language-specific resources can be supplied by an MUI DLL.
    unsafe {
        let module = GetModuleHandleW(ptr::null());
        if module.is_null() {
            return Err(io::Error::last_os_error());
        }
        let resource = FindResourceExW(module, 10usize as *const u16, 24001usize as *const u16, 0);
        if resource.is_null() || SizeofResource(module, resource) != 32 {
            return Err(io::Error::other(
                "The upgrade client has no bound MSI SHA-256.",
            ));
        }
        let loaded = LoadResource(module, resource);
        let bytes = LockResource(loaded);
        let mut owner = ptr::null_mut();
        // FROM_ADDRESS | UNCHANGED_REFCOUNT; resource remains mapped to process exit.
        if bytes.is_null()
            || GetModuleHandleExW(6, bytes.cast(), &mut owner) == 0
            || owner != module
        {
            return Err(io::Error::other(
                "The MSI digest is outside the upgrade client.",
            ));
        }
        let mut pin = [0; 32];
        ptr::copy_nonoverlapping(bytes, pin.as_mut_ptr(), pin.len());
        Ok(pin)
    }
}

fn installed(product: &str) -> io::Result<bool> {
    let mut buffer = [0u16; 16];
    let mut length = buffer.len() as u32;
    // Machine context requires a null SID. State 5 is installed; an advertised
    // or broken registration is an unexpected machine state.
    let result = unsafe {
        MsiGetProductInfoExW(
            wide(product.as_ref()).as_ptr(),
            ptr::null(),
            MACHINE,
            wide("State".as_ref()).as_ptr(),
            buffer.as_mut_ptr(),
            &mut length,
        )
    };
    match result {
        0 if length == 1 && buffer[0] == u16::from(b'5') => Ok(true),
        0 => Err(io::Error::other(format!(
            "Incomplete MSI registration for {product}"
        ))),
        1605 => Ok(false), // ERROR_UNKNOWN_PRODUCT
        error => Err(io::Error::from_raw_os_error(error as i32)),
    }
}

fn require_family(expected: &str) -> io::Result<()> {
    if !inventory::related_product(0)?.is_some_and(|code| code.eq_ignore_ascii_case(expected))
        || inventory::related_product(1)?.is_some()
        || !installed(expected)?
    {
        return Err(io::Error::other(format!(
            "Expected one installed MSI family member, {expected}"
        )));
    }
    Ok(())
}

fn original_component() -> io::Result<PathBuf> {
    let mut path = vec![0; 32_768];
    let mut length = path.len() as u32;
    // The reviewed component GUID is the keypath of AppExecutableFile in the
    // 3.0.4 x64 MSI. Never select an executable by searching the filesystem.
    let state = unsafe {
        MsiGetComponentPathExW(
            wide(SHIPPING.as_ref()).as_ptr(),
            wide(COMPONENT.as_ref()).as_ptr(),
            ptr::null(),
            MACHINE,
            path.as_mut_ptr(),
            &mut length,
        )
    };
    if state != 3 || length as usize >= path.len() || path[length as usize] != 0 {
        return Err(io::Error::other(format!(
            "WPF's registered component is not installed locally (state {state})."
        )));
    }
    let path = PathBuf::from(OsString::from_wide(&path[..length as usize]));
    if path.file_name() != Some(OsStr::new("ImmichFolderWatch.exe")) {
        return Err(io::Error::other(
            "Unexpected registered WPF component filename.",
        ));
    }
    Ok(path)
}

struct HeldFile {
    parent: Directory,
    file: File,
}

impl HeldFile {
    fn open(path: &Path, share: u32) -> io::Result<Self> {
        let parent = path
            .parent()
            .ok_or_else(|| io::Error::other("Missing file parent"))?;
        let name = path
            .file_name()
            .ok_or_else(|| io::Error::other("Missing filename"))?;
        safe_fs::validate_child(name)?;
        let root = parent
            .ancestors()
            .last()
            .ok_or_else(|| io::Error::other("Missing volume root"))?;
        if !matches!(root.components().next(), Some(Component::Prefix(p)) if matches!(p.kind(), Prefix::Disk(_)))
            || !root.has_root()
        {
            return Err(io::Error::other(
                "A drive-qualified local path is required.",
            ));
        }
        // DRIVE_FIXED or DRIVE_CDROM. Reject network paths, URL and device namespaces.
        let drive = unsafe { GetDriveTypeW(wide(root.as_os_str()).as_ptr()) };
        if drive != 3 && drive != 5 {
            return Err(io::Error::other("Select a local disk or read-only disc."));
        }
        let mut directory = Directory::open_root(root)?;
        for part in parent
            .strip_prefix(root)
            .map_err(io::Error::other)?
            .components()
        {
            let Component::Normal(child) = part else {
                return Err(io::Error::other(
                    "The path must contain ordinary directories.",
                ));
            };
            directory = directory.open_directory(child)?;
        }
        // Parent handles deny rename and reject reparse points. OPEN_REPARSE_POINT
        // and the identity check also apply to the leaf. The MSI package allows
        // readers only; the apphost permits Installer to rename it during rollback.
        let file = OpenOptions::new()
            .read(true)
            .share_mode(share)
            .custom_flags(0x0020_0000)
            .open(path)?;
        if directory.file_identity(name)? != FileIdentity::from_file(&file)? {
            return Err(io::Error::other(
                "The selected file changed while acquiring the upgrade guard.",
            ));
        }
        Ok(Self {
            parent: directory,
            file,
        })
    }

    fn installer_source(&self, selected: &Path) -> io::Result<(PathBuf, HeldFile)> {
        // Installer accepts an ordinary drive path. Derive its relative part from the
        // held file and admit only a drive mounted at that volume in the global namespace.
        let mut path = vec![0u16; 32_768];
        let count = unsafe {
            GetFinalPathNameByHandleW(
                self.file.as_raw_handle(),
                path.as_mut_ptr(),
                path.len() as u32,
                1,
            )
        } as usize; // FILE_NAME_NORMALIZED | VOLUME_NAME_GUID
        if count == 0 {
            return Err(io::Error::last_os_error());
        }
        if count >= path.len()
            || !path[..count].starts_with(&r"\\?\Volume{".encode_utf16().collect::<Vec<_>>())
        {
            return Err(io::Error::other(
                "Cannot bind the MSI source to its volume GUID.",
            ));
        }
        let held_name = PathBuf::from(OsString::from_wide(&path[..count]));
        let root = selected
            .ancestors()
            .last()
            .ok_or_else(|| io::Error::other("Missing volume root."))?;
        let mut volume = [0u16; 64];
        if unsafe {
            GetVolumeNameForVolumeMountPointW(
                wide(root.as_os_str()).as_ptr(),
                volume.as_mut_ptr(),
                volume.len() as u32,
            )
        } == 0
        {
            return Err(io::Error::last_os_error());
        }
        let length = volume
            .iter()
            .position(|&c| c == 0)
            .ok_or_else(|| io::Error::other("Invalid drive mount point."))?;
        let volume_root = PathBuf::from(OsString::from_wide(&volume[..length]));
        let suffix = held_name.strip_prefix(&volume_root).map_err(|_| {
            io::Error::other("The machine drive and MSI handle refer to different volumes.")
        })?;
        let source = root.join(suffix);
        // Keep the entire normalized DOS path pinned throughout the synchronous
        // call, including when the selected filename used a short name.
        let reopened = Self::open(&source, SHARE_READ)?;
        if FileIdentity::from_file(&reopened.file)? != FileIdentity::from_file(&self.file)? {
            return Err(io::Error::other(
                "The machine MSI path no longer identifies the authenticated file.",
            ));
        }
        Ok((source, reopened))
    }

    fn sha256(&self) -> io::Result<sha2::digest::Output<Sha256>> {
        let mut hash = Sha256::new();
        let mut reader = &self.file;
        let mut buffer = [0u8; 65536];
        loop {
            let n = reader.read(&mut buffer)?;
            if n == 0 {
                break;
            }
            hash.update(&buffer[..n]);
        }
        Ok(hash.finalize())
    }
}

pub(super) fn install(package: &Path, rollback: bool) -> io::Result<u32> {
    require_system_drive_namespace()?;
    let target = HeldFile::open(package, SHARE_READ)?;
    if target.sha256()?.as_slice() != package_pin()? {
        return Err(io::Error::other(
            "MSI SHA-256 differs from the upgrade client.",
        ));
    }
    require_family(SHIPPING)?;
    let (source, source_guard) = target.installer_source(package)?;
    let path = original_component()?;
    let old = HeldFile::open(&path, SHARE_DELETE).map_err(|error| {
        io::Error::other(format!(
            "Cannot guard the registered WPF image. Quit WPF in every session and retry. {error}"
        ))
    })?;
    let original_digest: String = old.sha256()?.iter().map(|b| format!("{b:02x}")).collect();
    if original_digest != APPHOST_SHA256 {
        return Err(io::Error::other(
            "Installed WPF image SHA-256 differs from the upgrade client.",
        ));
    }
    inventory::require_no_wpf()?;
    if original_component()? != path
        || old.parent.file_identity(path.file_name().unwrap())?
            != FileIdentity::from_file(&old.file)?
    {
        return Err(io::Error::other(
            "The registered WPF component changed before installation.",
        ));
    }
    require_family(SHIPPING)?;
    // Installer must be able to remove the predecessor's now-empty directories.
    // Keep the authenticated image handle itself until the synchronous API returns.
    let HeldFile {
        parent,
        file: image_guard,
    } = old;
    drop(parent);
    let properties = if rollback {
        "IFW_CUTOVER_TEST=1 IFW_ROLLBACK=1 REBOOT=ReallySuppress"
    } else {
        "IFW_CUTOVER_TEST=1 REBOOT=ReallySuppress"
    };
    eprintln!("Held WPF component: {}", path.display());
    eprintln!("Installing guarded MSI: {}", source.display());
    let result = unsafe {
        MsiSetInternalUI(2, ptr::null_mut()); // INSTALLUILEVEL_NONE in this dedicated client.
        MsiInstallProductW(
            wide(source.as_os_str()).as_ptr(),
            wide(properties.as_ref()).as_ptr(),
        )
    };
    eprintln!("MsiInstallProductW returned {result}");
    if matches!(result, 0 | 1641 | 3010) {
        require_family(SUCCESSOR)?;
        if installed(SHIPPING)? {
            return Err(io::Error::other(
                "The predecessor is still registered after MSI success.",
            ));
        }
    }
    drop(image_guard);
    drop(source_guard);
    drop(target);
    Ok(result)
}
