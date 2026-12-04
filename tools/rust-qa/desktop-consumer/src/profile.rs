//! Settings and activity belong to one explicitly selected notebook.
use desktop_platform_log::{Level, Record};
use safe_fs::{Directory, FileLock, VerifiedFile};
use std::ffi::OsStr;
use std::io::{self, Read};
use std::path::Path;
use std::time::{SystemTime, UNIX_EPOCH};

const ENABLED: &str = "settings.txt";
const DISABLED: &str = "settings.off";
const LONG: &[u8] = b"long batches\n";

pub struct Profile(Directory);

impl Profile {
    pub fn open(parent: &Path) -> io::Result<Self> {
        let root = Directory::open_root(parent)?;
        let name = OsStr::new("job-notebook");
        let directory = match root.create_private_directory_new(name) {
            Ok(dir) => dir,
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => root.open_directory(name)?,
            Err(e) => return Err(e),
        };
        Ok(Self(directory))
    }

    pub fn activation_key(&self) -> io::Result<String> {
        let bytes = self.0.directory_identity()?.to_bytes();
        Ok(bytes.iter().map(|b| format!("{b:02x}")).collect())
    }

    pub fn try_lock(&self) -> io::Result<FileLock> {
        self.0.try_lock_file(OsStr::new("profile.lock"))
    }

    fn open_or_create(&self, name: &str) -> io::Result<VerifiedFile> {
        let name = OsStr::new(name);
        match self.0.create_private_file_noreplace(name) {
            Ok(file) => drop(file),
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {}
            Err(e) => return Err(e),
        }
        self.0.open_single_link_file(name)
    }

    fn marker(file: &VerifiedFile) -> io::Result<Vec<u8>> {
        let mut bytes = Vec::new();
        file.reader()
            .take((LONG.len() + 1) as u64)
            .read_to_end(&mut bytes)?;
        Ok(bytes)
    }

    pub fn load(&self) -> io::Result<bool> {
        match self.0.open_single_link_file(OsStr::new(ENABLED)) {
            Ok(file) if Self::marker(&file)? == LONG => Ok(true),
            Ok(_) => Err(io::Error::other("Unrecognized notebook settings")),
            Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(false),
            Err(e) => Err(e),
        }
    }

    pub fn save(&self, long: bool) -> io::Result<()> {
        // This one checkbox has one immutable marker. Moving it between the
        // enabled and disabled names changes the setting in a single rename.
        if self.load()? == long {
            return Ok(());
        }
        let (file, target) = if long {
            let file = self.open_or_create(DISABLED)?;
            let previous = Self::marker(&file)?;
            let Some(missing) = LONG.strip_prefix(previous.as_slice()) else {
                return Err(io::Error::other("Unrecognized notebook settings"));
            };
            // A stopped first save may have written only a prefix at the inactive name.
            if !missing.is_empty() {
                file.append_private_record(missing)?;
            }
            (file, ENABLED)
        } else {
            (self.0.open_single_link_file(OsStr::new(ENABLED))?, DISABLED)
        };
        file.rename_private_noreplace(OsStr::new(target))
            .map_err(io::Error::other)?;
        #[cfg(target_os = "linux")]
        self.0.sync_entries()?;
        #[cfg(windows)]
        self.0
            .open_single_link_file(OsStr::new(target))?
            .sync_private_ntfs()?;
        Ok(())
    }

    pub fn open_log(&self) -> io::Result<VerifiedFile> {
        self.open_or_create("activity.log")
    }
}

pub fn batch_name(long: bool) -> &'static str {
    if long {
        "long batches"
    } else {
        "short batches"
    }
}

pub fn record(file: &VerifiedFile, message: &str) -> io::Result<()> {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(io::Error::other)?;
    let timestamp = format!("{}.{:03} UTC", now.as_secs(), now.subsec_millis());
    let mut record = Vec::new();
    Record {
        level: Level::Information,
        category: "Job Notebook",
        event_id: 1,
        message,
    }
    .write_file(&mut record, &timestamp)?;
    file.append_private_record(&record)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        path::PathBuf,
        sync::atomic::{AtomicU64, Ordering},
    };
    static NEXT: AtomicU64 = AtomicU64::new(0);

    struct PrivateTestDir(PathBuf);

    impl PrivateTestDir {
        fn new() -> Self {
            loop {
                let name = format!(
                    "job-notebook-test-{}-{}",
                    std::process::id(),
                    NEXT.fetch_add(1, Ordering::Relaxed)
                );
                let path = std::env::temp_dir().join(name);
                match fs::create_dir(&path) {
                    Ok(()) => return Self(path),
                    Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
                    Err(e) => panic!("create private test parent: {e}"),
                }
            }
        }
    }

    impl Drop for PrivateTestDir {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn settings_can_be_toggled_and_reopened_after_an_interrupted_first_save() {
        let temp = PrivateTestDir::new();
        let disk = temp.0.join("job-notebook");
        let p = Profile::open(&temp.0).unwrap();
        let writer = p.try_lock().unwrap();
        fs::write(disk.join(DISABLED), &LONG[..3]).unwrap();
        for long in [false, true, true, false, false, true] {
            p.save(long).unwrap();
            assert_eq!(p.load().unwrap(), long);
            if long {
                assert_eq!(fs::read(disk.join(ENABLED)).unwrap(), LONG);
            }
        }
        drop(writer);
        drop(p);
        assert!(Profile::open(&temp.0).unwrap().load().unwrap());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn replacing_the_profile_directory_cannot_redirect_a_saved_setting_or_log_record() {
        let temp = PrivateTestDir::new();
        let p = Profile::open(&temp.0).unwrap();
        let _writer = p.try_lock().unwrap();
        let log = p.open_log().unwrap();
        let original = temp.0.join("original");
        let at_name = temp.0.join("job-notebook");
        fs::rename(&at_name, &original).unwrap();
        fs::create_dir(&at_name).unwrap();
        fs::write(at_name.join(ENABLED), b"unrelated settings").unwrap();
        fs::write(at_name.join("activity.log"), b"unrelated log").unwrap();

        p.save(true).unwrap();
        record(&log, "Selected original").unwrap();
        assert_eq!(fs::read(original.join(ENABLED)).unwrap(), LONG);
        assert!(
            fs::read_to_string(original.join("activity.log"))
                .unwrap()
                .contains("Selected original")
        );
        assert_eq!(
            fs::read(at_name.join(ENABLED)).unwrap(),
            b"unrelated settings"
        );
        assert_eq!(
            fs::read(at_name.join("activity.log")).unwrap(),
            b"unrelated log"
        );

        fs::hard_link(original.join("activity.log"), temp.0.join("external-log")).unwrap();
        let before = fs::read(temp.0.join("external-log")).unwrap();
        assert!(record(&log, "Must fail").is_err());
        assert_eq!(fs::read(temp.0.join("external-log")).unwrap(), before);
    }
}
