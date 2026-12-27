//! Keep the installed predecessor out of the donor profile while its private copy runs.
#[path = "../../windows_inventory.rs"]
pub(super) mod inventory;

use safe_fs::Directory;
use std::{io, path::Path};

const RETIRE: &str =
    "Quit the .NET application in all sessions and uninstall its MSI while keeping the profile.";

pub(super) struct Admission {
    #[cfg(target_arch = "x86_64")]
    guard: Box<installed::Guard>,
}

impl Admission {
    pub(super) fn acquire(source_path: &Path, source: &Directory) -> io::Result<Self> {
        #[cfg(not(target_arch = "x86_64"))]
        let _ = (source_path, source);
        let admission = Self {
            #[cfg(target_arch = "x86_64")]
            guard: Box::new(installed::Guard::acquire(source_path, source)?),
        };
        admission.check()?;
        Ok(admission)
    }

    pub(super) fn check(&self) -> io::Result<()> {
        #[cfg(target_arch = "x86_64")]
        self.guard.check()?;
        #[cfg(not(target_arch = "x86_64"))]
        require_retired()?;
        // Inventory all sessions after acquiring the configuration guard.
        inventory::require_no_wpf()
    }
}

fn require_retired() -> io::Result<()> {
    if inventory::related_product(0)?.is_some() {
        return Err(io::Error::other(RETIRE));
    }
    #[cfg(target_arch = "x86_64")]
    if inventory::installed(inventory::SHIPPING)? || inventory::installed(inventory::SUCCESSOR)? {
        return Err(io::Error::other(RETIRE));
    }
    Ok(())
}

#[cfg(target_arch = "x86_64")]
pub(super) mod installed {
    use super::{Directory, inventory, io};
    use safe_fs::VerifiedFile;
    use std::{
        ffi::OsStr,
        path::{Path, PathBuf},
        ptr,
    };

    const WORKER: &str = "immich-folder-watch-worker.exe";
    const COMPONENT: &str = "{F052FE0B-7DAC-59E6-994A-150688FA69DE}";

    #[link(name = "msi")]
    unsafe extern "system" {
        fn MsiEnumProductsExW(
            product: *const u16,
            user_sid: *const u16,
            context: u32,
            index: u32,
            installed_product: *mut u16,
            installed_context: *mut u32,
            sid: *mut u16,
            sid_length: *mut u32,
        ) -> u32;
    }

    fn require_machine_only(product: &str) -> io::Result<()> {
        let code: Vec<_> = product.encode_utf16().chain(Some(0)).collect();
        // Both per-user contexts of the account that owns this donor. An
        // advertised product counts too. The null output buffers request existence.
        match unsafe {
            MsiEnumProductsExW(
                code.as_ptr(),
                ptr::null(),
                3,
                0,
                ptr::null_mut(),
                ptr::null_mut(),
                ptr::null_mut(),
                ptr::null_mut(),
            )
        } {
            259 | 1605 => Ok(()), // NO_MORE_ITEMS or UNKNOWN_PRODUCT
            0 => Err(io::Error::other(
                "A per-user MSI registration conflicts with the installed worker.",
            )),
            code => Err(io::Error::from_raw_os_error(code as i32)),
        }
    }

    fn worker_parent() -> io::Result<Directory> {
        inventory::require_family(inventory::SUCCESSOR)?;
        require_machine_only(inventory::SUCCESSOR)?;
        require_machine_only(inventory::SHIPPING)?;
        if inventory::installed(inventory::SHIPPING)? {
            return Err(io::Error::other(super::RETIRE));
        }
        let path = inventory::machine_component(inventory::SUCCESSOR, COMPONENT)?;
        let parent = path
            .parent()
            .filter(|_| path.file_name() == Some(OsStr::new(WORKER)))
            .ok_or_else(|| io::Error::other("Unexpected registered worker component filename."))?;
        Directory::open_machine_directory(parent)
    }

    pub(in crate::legacy_import) fn hold_worker() -> io::Result<VerifiedFile> {
        worker_parent()?.hold_running_image(OsStr::new(WORKER))
    }

    pub(in crate::legacy_import) struct Guard {
        image: Option<VerifiedFile>,
        source: Directory,
        source_path: PathBuf,
        config: VerifiedFile,
        config_stamp: [u8; 16],
    }

    impl Guard {
        pub(super) fn acquire(source_path: &Path, selected: &Directory) -> io::Result<Self> {
            let image = if inventory::related_product(0)?
                .as_deref()
                .is_some_and(|p| p.eq_ignore_ascii_case(inventory::SUCCESSOR))
            {
                Some(hold_worker()?)
            } else {
                super::require_retired()?;
                inventory::require_no_wpf()?;
                None
            };
            Self::with_donor(image, source_path, selected)
        }

        // Removing the MSI leaves retained copies of WPF usable. Block their
        // FileShare.Read opens until the imported writer has drained.
        fn with_donor(
            image: Option<VerifiedFile>,
            source_path: &Path,
            selected: &Directory,
        ) -> io::Result<Self> {
            let source = Directory::open_machine_directory(source_path)?;
            if !source.same_directory(selected)? {
                return Err(io::Error::other(
                    "The original .NET profile directory changed.",
                ));
            }
            let config = source
                .hold_legacy_config(OsStr::new("config.yaml"))
                .map_err(|error| {
                    if error.kind() == io::ErrorKind::NotFound {
                        io::Error::new(error.kind(), "The .NET profile has no config.yaml.")
                    } else {
                        error
                    }
                })?;
            let config_stamp = config.change_stamp()?;
            Ok(Self {
                image,
                source,
                source_path: source_path.to_owned(),
                config,
                config_stamp,
            })
        }

        pub(super) fn check(&self) -> io::Result<()> {
            if let Some(image) = &self.image {
                let parent = worker_parent()?;
                if !image.is_current_single_link()?
                    || image.identity() != parent.file_identity(OsStr::new(WORKER))?
                {
                    return Err(io::Error::other("The registered worker changed."));
                }
            } else {
                super::require_retired()?;
            }
            if !self
                .source
                .same_directory(&Directory::open_machine_directory(&self.source_path)?)?
                || !self.config.is_current_single_link()?
                || self.config_stamp != self.config.change_stamp()?
            {
                return Err(io::Error::other("The original .NET profile changed."));
            }
            Ok(())
        }
    }

    #[cfg(test)]
    mod tests {
        use super::*;
        use std::{fs, os::windows::fs::OpenOptionsExt, time::SystemTime};

        #[test]
        fn portable_admission_blocks_wpf_until_the_last_reader_releases_the_original() {
            let nonce = SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .unwrap()
                .as_nanos();
            let root =
                std::env::temp_dir().join(format!("ifw-retired-{}-{nonce}", std::process::id()));
            fs::create_dir(&root).unwrap();
            let config = root.join("config.yaml");
            let dir = Directory::open_root(&root).unwrap();
            let acquire = || Guard::with_donor(None, &root, &dir);
            assert!(acquire().is_err());
            assert!(!config.exists());
            fs::write(&config, b"# synthetic WPF profile\n").unwrap();
            let open = |write: bool| {
                fs::OpenOptions::new()
                    .read(!write)
                    .write(write)
                    .share_mode(1) // FileShare.Read, without creation or truncation
                    .open(&config)
            };
            let first = open(false).unwrap();
            assert!(acquire().is_err());
            drop(first);
            let before = dir
                .open_single_link_file(OsStr::new("config.yaml"))
                .unwrap();
            let stamp = before.change_stamp().unwrap();
            let one = acquire().unwrap();
            let two = acquire().unwrap();
            drop(one);
            for write in [false, true] {
                assert_eq!(open(write).unwrap_err().raw_os_error(), Some(32));
            }
            drop(two);
            drop(open(false).unwrap());
            drop(open(true).unwrap());
            assert!(before.is_current_single_link().unwrap());
            assert_eq!(before.change_stamp().unwrap(), stamp);
            assert_eq!(fs::read(&config).unwrap(), b"# synthetic WPF profile\n");
            drop((before, dir));
            fs::remove_file(config).unwrap();
            fs::remove_dir(root).unwrap();
        }
    }
}
