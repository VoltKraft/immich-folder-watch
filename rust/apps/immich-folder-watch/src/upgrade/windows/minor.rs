//! Admission for the installed 3.0.5 -> 3.0.6 update of an imported WPF profile.
use super::{Directory, FileIdentity, SUCCESSOR, inventory, io, require_family, wide};
use std::{
    ffi::{OsStr, OsString},
    fs::{File, OpenOptions},
    os::windows::{
        ffi::OsStringExt,
        fs::{MetadataExt, OpenOptionsExt},
    },
    path::{Path, PathBuf},
    ptr,
};

pub(super) const PACKAGE: &str = "770409aa34c6364c119dc86fbf08357cd4416ad88b7f75669cfb5d9a342cd62e";
const OLD_CODE: &str = "{95BD1649-54F2-59EC-B3F0-EDE0F324A54B}";
const NEW_CODE: &str = "{A1BEEE46-C07F-5848-8650-447030FFA295}";

const DELETE_ACCESS: u32 = 0x10000;
const READ_ATTRIBUTES: u32 = 0x80;
const SHARE_READ_WRITE: u32 = 3;
const BACKUP_SEMANTICS: u32 = 0x0200_0000;
const OPEN_REPARSE_POINT: u32 = 0x0020_0000;
const REPARSE_POINT: u32 = 0x400;

struct Image {
    component: &'static str,
    name: &'static str,
    old: &'static str,
    new: &'static str,
}

const IMAGES: [Image; 3] = [
    Image {
        component: "{F052FE0B-7DAC-59E6-994A-150688FA69DE}",
        name: "immich-folder-watch-worker.exe",
        old: "837c000a6e33285ea33b202e06fc055a365e67f85222186ecf0974aa1c6fd7ac",
        new: "caca1dcea7d6863cce85f63281569c7a817b0f93a76039750e0dc9dcf5e5ca4f",
    },
    Image {
        component: "{21E61293-8AD8-543F-9EDC-E05E245BA7AC}",
        name: "immich-folder-watch.exe",
        old: "1ce5f8c12f612b0a978c1f4737d0baaef0ce254db515b3b7ef8607d059ac17d8",
        new: "997c9b86dcffde71ab4ae053c6ea1b63b8bae243d4faa2fd0b050884f3cee3e7",
    },
    Image {
        component: "{7D341C93-F6A0-58C4-B03D-58741335AEFC}",
        name: "Start-Immich-Folder-Watch.exe",
        old: "94a42d7eb0193e139782c76f6d312c6cffd516c795ffd9133b9cdbe397059ddf",
        new: "0e9af0ee6bf24801c2cb54370023660b736bf801137b79ce36232dffb6f6ec1e",
    },
];

#[link(name = "msi")]
unsafe extern "system" {
    fn MsiGetProductInfoExW(
        code: *const u16,
        user: *const u16,
        context: u32,
        property: *const u16,
        value: *mut u16,
        length: *mut u32,
    ) -> u32;
}

fn property(name: &str) -> io::Result<OsString> {
    let mut buffer = [0u16; 64];
    let mut length = buffer.len() as u32;
    let result = unsafe {
        MsiGetProductInfoExW(
            wide(SUCCESSOR.as_ref()).as_ptr(),
            ptr::null(),
            4,
            wide(name.as_ref()).as_ptr(),
            buffer.as_mut_ptr(),
            &mut length,
        )
    };
    if result != 0 {
        return Err(io::Error::from_raw_os_error(result as i32));
    }
    let value = buffer
        .get(..length as usize)
        .filter(|v| !v.is_empty())
        .ok_or_else(|| io::Error::other("Invalid registered MSI property."))?;
    Ok(OsString::from_wide(value))
}

struct Admission {
    path: PathBuf,
    _parent: Directory,
    _directory: File,
}

impl Admission {
    fn acquire() -> io::Result<Self> {
        require_family(SUCCESSOR)?;
        let worker = inventory::machine_component(SUCCESSOR, IMAGES[0].component)?;
        let path = worker
            .parent()
            .filter(|_| worker.file_name() == Some(OsStr::new(IMAGES[0].name)))
            .ok_or_else(|| io::Error::other("Unexpected registered worker location."))?;
        let name = path
            .file_name()
            .ok_or_else(|| io::Error::other("Missing install directory name."))?;
        let parent = Directory::open_machine_directory(
            path.parent()
                .ok_or_else(|| io::Error::other("Missing install directory parent."))?,
        )?;
        let expected = parent.open_directory(name)?.directory_identity()?;
        // Imported workers keep this directory open without delete sharing across profile writes.
        // DELETE access excludes that exact open on both sides of an MSI file replacement.
        let directory = OpenOptions::new().access_mode(DELETE_ACCESS | READ_ATTRIBUTES)
            .share_mode(SHARE_READ_WRITE).custom_flags(BACKUP_SEMANTICS | OPEN_REPARSE_POINT).open(path)
            .map_err(|e| io::Error::other(format!("Cannot reserve the installed Rust folder. Quit the desktop in every session and retry. {e}")))?;
        let attrs = directory.metadata()?;
        if !attrs.is_dir()
            || attrs.file_attributes() & REPARSE_POINT != 0
            || FileIdentity::from_directory(&directory)? != expected
        {
            return Err(io::Error::other(
                "The registered installation directory changed.",
            ));
        }
        Ok(Self {
            path: path.to_path_buf(),
            _parent: parent,
            _directory: directory,
        })
    }

    fn verify(&self, updated: bool) -> io::Result<()> {
        require_family(SUCCESSOR)?;
        let (version, code) = if updated {
            ("3.0.6", NEW_CODE)
        } else {
            ("3.0.5", OLD_CODE)
        };
        if property("VersionString")? != version
            || !property("PackageCode")?.eq_ignore_ascii_case(code)
        {
            return Err(io::Error::other(
                "Unexpected installed Rust version or MSI PackageCode.",
            ));
        }
        for image in &IMAGES {
            let path = inventory::machine_component(SUCCESSOR, image.component)?;
            if path != self.path.join(image.name) {
                return Err(io::Error::other(
                    "The registered component is outside the reserved installation.",
                ));
            }
            // The held directory cannot move. Reject reparses on the leaf and deny mutation
            // while hashing the registered image. MSI owns the replacement after this check.
            let file = OpenOptions::new()
                .read(true)
                .share_mode(1)
                .custom_flags(OPEN_REPARSE_POINT)
                .open(&path)?;
            let info = file.metadata()?;
            if !info.is_file() || info.file_attributes() & REPARSE_POINT != 0 {
                return Err(io::Error::other(
                    "Unexpected registered executable file type.",
                ));
            }
            let expected = if updated { image.new } else { image.old };
            if super::hex_digest(&super::file_sha256(&file)?) != expected {
                return Err(io::Error::other(format!(
                    "Unexpected installed executable: {}",
                    image.name
                )));
            }
        }
        Ok(())
    }
}

pub(super) fn install(source: &Path, rollback: bool) -> io::Result<u32> {
    let admission = Admission::acquire()?;
    admission.verify(false)?;
    let props = if rollback {
        "REINSTALL=ALL REINSTALLMODE=vamus REBOOT=ReallySuppress IFW_ROLLBACK=1"
    } else {
        "REINSTALL=ALL REINSTALLMODE=vamus REBOOT=ReallySuppress"
    };
    eprintln!(
        "Reserved the registered Rust installation: {}",
        admission.path.display()
    );
    let result = super::install_package(source, props);
    match result {
        0 => admission.verify(true)?,
        1641 | 3010 => {
            return Err(io::Error::other(
                "The Rust update requires a restart. Complete it before opening the imported profile.",
            ));
        }
        _ => admission.verify(false)?,
    }
    Ok(result)
}
