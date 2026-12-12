//! Consent to remove the exact startup file observed for a retired import.
use super::platform;
use safe_fs::{Directory, VerifiedFile};
use std::io::{self, Read, Seek, SeekFrom};
use std::path::{Component, Path, PathBuf};
use std::sync::{Arc, Mutex};

const LIMIT: u64 = 1024 * 1024;
const CHANGED: &str = "The previous login entry changed. Reopen Settings to check it again.";

#[derive(Clone, Debug)]
pub(crate) struct RetiredEntry {
    pub(super) path: PathBuf,
    pub(super) parent: Directory,
    pub(super) bytes: Arc<[u8]>,
    stamp: [u8; 16],
    // Keep the inode/file ID live across user consent. Release the handle in
    // every clone on success so a Windows delete disposition takes effect.
    held: Arc<Mutex<Option<VerifiedFile>>>,
}

fn parent_of(path: &Path) -> io::Result<Directory> {
    let parent = path
        .parent()
        .ok_or_else(|| io::Error::other("Missing startup directory"))?;
    #[cfg(target_os = "linux")]
    let resolved = resolve_config_base(parent, platform::config_home().as_deref())?;
    #[cfg(target_os = "linux")]
    let parent: &Path = &resolved;
    let root = parent
        .ancestors()
        .last()
        .filter(|p| p.is_absolute())
        .ok_or_else(|| io::Error::other("Expected an absolute startup directory"))?;
    let mut directory = Directory::open_root(root)?;
    for component in parent
        .strip_prefix(root)
        .map_err(io::Error::other)?
        .components()
    {
        let Component::Normal(name) = component else {
            return Err(io::Error::other(
                "Unexpected component in startup directory",
            ));
        };
        directory = directory.open_directory(name)?;
    }
    Ok(directory)
}

#[cfg(target_os = "linux")]
fn resolve_config_base<'a>(
    parent: &'a Path,
    config: Option<&Path>,
) -> io::Result<std::borrow::Cow<'a, Path>> {
    // GNOME follows the user's configuration base. Keep verifying each child
    // below it without following links, including the autostart directory.
    if let Some(base) = config
        && let Ok(relative) = parent.strip_prefix(base)
        && relative.starts_with("autostart")
    {
        return Ok(std::fs::canonicalize(base)?.join(relative).into());
    }
    Ok(parent.into())
}

fn read_contents(file: &mut VerifiedFile) -> io::Result<Vec<u8>> {
    if file.metadata()?.len() > LIMIT {
        return Err(io::Error::other("Startup entry exceeds the size limit"));
    }
    let mut bytes = Vec::new();
    file.seek(SeekFrom::Start(0))?;
    file.take(LIMIT + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > LIMIT {
        return Err(io::Error::other("Startup entry exceeds the size limit"));
    }
    Ok(bytes)
}

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

impl RetiredEntry {
    fn inspect(path: PathBuf, profile: &Path, token: &str) -> Result<Option<Self>> {
        let Some(entry) = Self::observe(path)? else {
            return Ok(None);
        };
        if !platform::matches_retired(&entry.bytes, profile, token)? {
            return Err("The startup entry does not belong to the retired profile.".into());
        }
        Ok(Some(entry))
    }

    pub(super) fn observe(path: PathBuf) -> Result<Option<Self>> {
        // A missing login name is a disabled entry. No directory needs opening.
        #[cfg(target_os = "linux")]
        if matches!(std::fs::symlink_metadata(&path), Err(e) if e.kind() == io::ErrorKind::NotFound)
        {
            return Ok(None);
        }
        let parent = match parent_of(&path) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(None),
            result => result?,
        };
        let name = path.file_name().ok_or("Missing startup filename")?;
        let mut file = match parent.open_single_link_file(name) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(None),
            result => result?,
        };
        let stamp = file.change_stamp()?;
        let bytes = read_contents(&mut file)?;
        if file.change_stamp()? != stamp
            || !file.is_current_single_link()?
            || !parent.same_directory(&parent_of(&path)?)?
        {
            return Err(CHANGED.into());
        }
        Ok(Some(Self {
            path,
            parent,
            bytes: bytes.into(),
            stamp,
            held: Arc::new(Mutex::new(Some(file))),
        }))
    }

    fn verify(&self, file: &mut VerifiedFile) -> Result<()> {
        if !self.parent.same_directory(&parent_of(&self.path)?)?
            || !file.is_current_single_link()?
            || file.change_stamp()? != self.stamp
            || read_contents(file)?.as_slice() != self.bytes.as_ref()
            || file.change_stamp()? != self.stamp
        {
            return Err(CHANGED.into());
        }
        Ok(())
    }

    pub(super) fn checked<T>(&self, action: impl FnOnce(&VerifiedFile) -> Result<T>) -> Result<T> {
        let mut held = self.held.lock().map_err(|_| CHANGED)?;
        let file = held.as_mut().ok_or(CHANGED)?;
        self.verify(file)?;
        action(file)
    }

    pub(super) fn release(&self) -> Result<()> {
        self.held.lock().map_err(|_| CHANGED)?.take();
        Ok(())
    }

    fn remove(&self) -> Result<()> {
        let mut held = self.held.lock().map_err(|_| CHANGED)?;
        let file = held.as_mut().ok_or(CHANGED)?;
        self.verify(file)?;
        file.delete_current()?;
        held.take();
        Ok(())
    }
}

pub(crate) fn inspect_retired(
    profile: &Path,
    token: &str,
) -> std::result::Result<Option<RetiredEntry>, String> {
    if !profile.is_absolute()
        || token.len() != 64
        || !token
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("The previous import has no valid login identity.".to_owned());
    }
    #[cfg(target_os = "linux")]
    if super::portal::installed() {
        return super::portal::inspect_retired(profile, token).map_err(|e| e.to_string());
    }
    platform::retired_path(profile)
        .and_then(|path| match path {
            Some(path) => RetiredEntry::inspect(path, profile, token),
            None => Ok(None),
        })
        .map_err(|e| e.to_string())
}

pub(crate) fn remove_retired(entry: &RetiredEntry) -> std::result::Result<(), String> {
    #[cfg(target_os = "linux")]
    if super::portal::installed() {
        return super::portal::remove_retired(entry).map_err(|e| e.to_string());
    }
    entry.remove().map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        env, fs,
        sync::atomic::{AtomicU64, Ordering},
    };

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            loop {
                let path = env::temp_dir().join(format!(
                    "ifw-retired-login-{}-{}",
                    std::process::id(),
                    NEXT.fetch_add(1, Ordering::Relaxed)
                ));
                match fs::create_dir(&path) {
                    Ok(()) => return Self(path),
                    Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
                    Err(e) => panic!("create test directory: {e}"),
                }
            }
        }
        fn entry(&self) -> PathBuf {
            self.0.join("startup.lnk")
        }
        fn profile(&self) -> PathBuf {
            self.0.join("previous profile")
        }
        fn write_owned(&self) {
            platform::write_test_entry(
                &self.entry(),
                &self.profile(),
                Some(&"a".repeat(64)),
                &env::current_exe().unwrap(),
            );
        }
        fn check(&self) -> Result<Option<RetiredEntry>> {
            RetiredEntry::inspect(self.entry(), &self.profile(), &"a".repeat(64))
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    #[cfg(target_os = "linux")]
    fn follow_the_config_home_alias_but_keep_the_login_directory_and_file_bound() {
        use std::os::unix::fs::symlink;
        let fixture = Fixture::new();
        let alias = fixture.0.join("config alias");
        let real = fixture.0.join("real config");
        symlink(&real, &alias).unwrap();
        let logical = alias.join("autostart/immich-folder-watch-prototype.desktop");
        assert!(RetiredEntry::observe(logical.clone()).unwrap().is_none());
        fs::create_dir_all(real.join("autostart")).unwrap();
        let resolve = || {
            resolve_config_base(logical.parent().unwrap(), Some(&alias))
                .map(|parent| parent.join(logical.file_name().unwrap()))
        };
        fs::write(&logical, b"saved login").unwrap();
        let expected = fs::canonicalize(&real)
            .unwrap()
            .join("autostart")
            .join(logical.file_name().unwrap());
        assert_eq!(resolve().unwrap(), expected);
        let observed = RetiredEntry::observe(resolve().unwrap()).unwrap().unwrap();
        fs::rename(real.join("autostart"), real.join("prior")).unwrap();
        symlink(real.join("prior"), real.join("autostart")).unwrap();
        assert!(RetiredEntry::observe(resolve().unwrap()).is_err());
        assert!(observed.remove().is_err());
        assert_eq!(fs::read(&logical).unwrap(), b"saved login");
    }

    #[test]
    fn remove_the_observed_entry_once() {
        let fixture = Fixture::new();
        assert!(fixture.check().unwrap().is_none());
        fixture.write_owned();
        let entry = fixture.check().unwrap().unwrap();
        let same_consent = entry.clone();
        remove_retired(&entry).unwrap();
        assert!(!fixture.entry().exists());
        assert!(remove_retired(&same_consent).is_err());
    }

    #[test]
    fn require_the_recorded_profile_generation_and_executable() {
        let fixture = Fixture::new();
        let exe = env::current_exe().unwrap();
        let other_exe = fixture.0.join("other.exe");
        fs::write(&other_exe, b"other").unwrap();
        let token = "a".repeat(64);
        let other_token = "b".repeat(64);
        for (profile, binding, program) in [
            (fixture.profile(), None, &exe),
            (fixture.profile(), Some(other_token.as_str()), &exe),
            (fixture.0.join("different"), Some(token.as_str()), &exe),
            (fixture.profile(), Some(token.as_str()), &other_exe),
        ] {
            platform::write_test_entry(&fixture.entry(), &profile, binding, program);
            let original = fs::read(fixture.entry()).unwrap();
            assert!(fixture.check().is_err());
            assert_eq!(fs::read(fixture.entry()).unwrap(), original);
        }
    }

    #[test]
    fn keep_a_replacement_an_edit_and_a_hard_link_after_consent() {
        let fixture = Fixture::new();
        fixture.write_owned();
        let path = fixture.entry();
        let original = fs::read(&path).unwrap();
        let selected = fixture.check().unwrap().unwrap();
        fs::rename(&path, fixture.0.join("saved")).unwrap();
        fs::write(&path, &original).unwrap();
        assert!(selected.remove().is_err());
        assert_eq!(fs::read(&path).unwrap(), original);
        let selected = fixture.check().unwrap().unwrap();
        fs::write(&path, b"changed").unwrap();
        assert!(selected.remove().is_err());
        assert_eq!(fs::read(&path).unwrap(), b"changed");
        fs::write(&path, &original).unwrap();
        let selected = fixture.check().unwrap().unwrap();
        fs::hard_link(&path, fixture.0.join("alias")).unwrap();
        assert!(selected.remove().is_err());
        assert!(fixture.check().is_err());
        assert_eq!(fs::read(&path).unwrap(), original);
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn refuse_symbolic_links_and_replaced_parent_directories() {
        use std::os::unix::fs::symlink;
        let fixture = Fixture::new();
        let current = fixture.0.join("current");
        let retired = fixture.0.join("original directory");
        let name = "startup.desktop";
        fs::create_dir(&current).unwrap();
        let path = current.join(name);
        platform::write_test_entry(
            &path,
            &fixture.profile(),
            Some(&"a".repeat(64)),
            &env::current_exe().unwrap(),
        );
        let check = || RetiredEntry::inspect(path.clone(), &fixture.profile(), &"a".repeat(64));
        let held = check().unwrap().unwrap();
        fs::rename(&current, &retired).unwrap();
        symlink(&retired, &current).unwrap();
        assert!(check().is_err());
        assert!(held.remove().is_err());
        fs::remove_file(&current).unwrap();
        fs::create_dir(&current).unwrap();
        symlink(retired.join(name), &path).unwrap();
        assert!(check().is_err());
        assert!(held.remove().is_err());
        assert!(fs::symlink_metadata(&path).unwrap().is_symlink());
        assert!(retired.join(name).is_file());
    }
}
