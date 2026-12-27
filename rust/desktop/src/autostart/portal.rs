//! The Background portal owns one entry per application ID. Its command reads
//! the last confirmed profile from the app's private Flatpak configuration.
use super::{Status, platform, retired::RetiredEntry};
use crate::controller::SelectedProfile;
use safe_fs::Directory;
use std::{
    error::Error,
    fs,
    io::{self, Read, Write},
    path::{Path, PathBuf},
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const FOLDER: &str = "ifw-portal-login-v2";
const RECORD: &str = "selection.json";
const STAGE: &str = "selection.next";
const OLD_CONFIRMATION: &[u8] = b"GNOME Background portal confirmed autostart v1\n";

pub(crate) fn installed() -> bool {
    static INSTALLED: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *INSTALLED.get_or_init(|| Path::new("/.flatpak-info").exists())
}

fn directory_path() -> Result<PathBuf> {
    Ok(platform::config_home()
        .ok_or("Missing Flatpak configuration directory")?
        .join(FOLDER))
}

fn directory() -> Result<Directory> {
    let path = directory_path()?;
    let base = Directory::open_root(
        path.parent()
            .ok_or("Missing Flatpak configuration directory")?,
    )?;
    let dir = base.ensure_private_directory(FOLDER.as_ref())?;
    base.sync_entries()?;
    Ok(dir)
}

// Refresh an open Settings page if another editor changes the installation's
// receipt. The metadata is just a wakeup; the worker reads the verified record.
#[derive(Default, Clone, Copy)]
pub(crate) struct Monitor {
    last_check: Option<std::time::Instant>,
    stamp: Option<(u64, u64, i64, i64)>,
}

impl Monitor {
    // Disabling temporarily replaces the receipt even when the portal refuses
    // and we restore the previous owner. A fast enable can also be denied
    // before the monitor has seen the preceding successful disable. Observe
    // the receipt on the worker before returning either failure to Settings.
    pub(crate) fn capture() -> Option<Self> {
        installed().then(|| Self::snapshot(directory_path().ok()))
    }

    fn snapshot(directory: Option<PathBuf>) -> Self {
        use std::os::unix::fs::MetadataExt;
        let file = directory.and_then(|p| fs::symlink_metadata(p.join(RECORD)).ok());
        Self {
            last_check: None,
            stamp: file.map(|m| (m.dev(), m.ino(), m.ctime(), m.ctime_nsec())),
        }
    }

    fn observe(&mut self, current: Self) -> bool {
        let changed = self.stamp != current.stamp;
        self.stamp = current.stamp;
        changed
    }

    pub(crate) fn changed(&mut self, schedule: impl FnOnce(std::time::Duration)) -> bool {
        use std::time::{Duration, Instant};
        if !installed() {
            return false;
        }
        let interval = Duration::from_secs(2);
        schedule(interval);
        if self
            .last_check
            .is_some_and(|when| when.elapsed() < interval)
        {
            return false;
        }
        self.last_check = Some(Instant::now());
        self.observe(Self::snapshot(directory_path().ok()))
    }
}

#[derive(Clone, PartialEq, Eq)]
enum Record {
    Legacy,
    Pending,
    Off,
    On(SelectedProfile),
}

impl Record {
    fn owner(profile: &SelectedProfile) -> Self {
        Self::On(SelectedProfile {
            path: profile.path.clone(),
            selection: profile.import_token().map(str::to_owned),
        })
    }

    fn decode(bytes: &[u8]) -> Result<Self> {
        let json: serde_json::Value = serde_json::from_slice(bytes)?;
        if json.is_null() {
            return Ok(Self::Off);
        }
        if json == "pending" {
            return Ok(Self::Pending);
        }
        let (path, selection): (PathBuf, Option<String>) = serde_json::from_value(json)?;
        if !path.is_absolute()
            || selection
                .as_deref()
                .is_some_and(|s| s.len() != 64 || !s.bytes().all(|c| c.is_ascii_hexdigit()))
        {
            return Err("Invalid portal login profile".into());
        }
        Ok(Self::On(SelectedProfile { path, selection }))
    }

    fn read(dir: &Directory) -> Result<Self> {
        let mut file = match dir.open_private_file(RECORD.as_ref()) {
            Ok(f) => f,
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(Self::Legacy),
            Err(e) => return Err(e.into()),
        };
        let mut bytes = vec![];
        (&mut file).take(65_537).read_to_end(&mut bytes)?;
        if bytes.len() > 65_536 {
            return Err("Invalid portal login profile".into());
        }
        Self::decode(&bytes)
    }

    fn save(&self, dir: &Directory) -> Result<()> {
        // The caller holds the shared installation's writer lock. A process
        // killed during the previous write can only leave this private stage.
        if dir.entry_present(STAGE.as_ref())? {
            dir.open_private_file(STAGE.as_ref())?.delete_current()?;
        }
        let data = match self {
            Self::Legacy => {
                if dir.entry_present(RECORD.as_ref())? {
                    dir.open_private_file(RECORD.as_ref())?.delete_current()?;
                }
                return Ok(dir.sync_entries()?);
            }
            Self::Pending => b"\"pending\"".to_vec(),
            Self::Off => b"null".to_vec(),
            Self::On(owner) => serde_json::to_vec(&(&owner.path, &owner.selection))?,
        };
        let mut file = dir.create_private_file_noreplace(STAGE.as_ref())?;
        file.write_all(&data)?;
        file.sync_all()?;
        drop(file);
        let stage = dir.open_private_file(STAGE.as_ref())?;
        if dir.entry_present(RECORD.as_ref())? {
            dir.open_private_file(RECORD.as_ref())?
                .exchange_private_entry(&stage)?;
            dir.open_private_file(STAGE.as_ref())?.delete_current()?;
        } else {
            stage.rename_private_noreplace(RECORD.as_ref())?;
        }
        dir.sync_entries()?;
        Ok(())
    }

    fn status(&self, profile: &SelectedProfile) -> Result<Status> {
        Ok(match self {
            Self::Pending => Status::Unconfirmed,
            Self::Legacy => {
                // Older packages wrote identical flags in each profile. The
                // portal has no API to identify which command is installed.
                let path = profile.path.join("active/autostart-requested");
                match fs::symlink_metadata(&path) {
                    Err(e) if e.kind() == io::ErrorKind::NotFound => Status::Known(false),
                    Ok(m)
                        if m.is_file()
                            && m.len() == OLD_CONFIRMATION.len() as u64
                            && fs::read(path)? == OLD_CONFIRMATION =>
                    {
                        Status::Unconfirmed
                    }
                    Ok(_) => {
                        return Err(
                            "Unrecognized autostart confirmation in the selected profile".into(),
                        );
                    }
                    Err(e) => return Err(e.into()),
                }
            }
            record => Status::Known(record == &Self::owner(profile)),
        })
    }
}

pub(super) fn status(profile: &SelectedProfile) -> Result<Status> {
    Record::read(&directory()?)?.status(profile)
}

pub(crate) fn launch_profile() -> Result<Option<SelectedProfile>> {
    if !installed() {
        return Err("The portal login command requires the installed Flatpak.".into());
    }
    Ok(match Record::read(&directory()?)? {
        Record::On(profile) => Some(profile),
        _ => None,
    })
}

pub(super) fn set(
    profile: &SelectedProfile,
    enabled: bool,
    monitor: &mut Option<Monitor>,
) -> Result<Status> {
    let dir = directory()?;
    set_and_observe(
        &dir,
        directory_path()?,
        profile,
        enabled,
        monitor,
        platform::submit,
    )
}

fn set_and_observe(
    dir: &Directory,
    path: PathBuf,
    profile: &SelectedProfile,
    enabled: bool,
    monitor: &mut Option<Monitor>,
    submit: impl FnOnce(bool) -> Result<Option<bool>>,
) -> Result<Status> {
    let _lock = dir.try_lock_private_file("writer.lock".as_ref())?;
    let result = change(dir, profile, enabled, submit);
    // Sample our own receipt before releasing the writer. Otherwise the next
    // poll can remove a freshly enabled checkbox while its click is in flight.
    // A later writer must still trigger a fresh check.
    *monitor = Some(Monitor::snapshot(Some(path)));
    result
}

fn change(
    dir: &Directory,
    profile: &SelectedProfile,
    enabled: bool,
    submit: impl FnOnce(bool) -> Result<Option<bool>>,
) -> Result<Status> {
    let before = Record::read(dir)?;
    let owner = Record::owner(profile);
    if !enabled && before != owner {
        // A checkbox can be stale if a second editor has since selected
        // another profile. Disabling the app-wide portal would remove it.
        return before.status(profile);
    }
    // Every confirmed owner uses the same dispatcher. While enabling another
    // profile, keep the old selection usable until the portal agrees. For a
    // disable, stop dispatching before GNOME can remove the registration.
    if !enabled {
        Record::Pending.save(dir)?;
    }
    match submit(enabled)? {
        None => {
            if !enabled {
                before.save(dir)?;
            }
            Err("The Background permission request was cancelled or denied".into())
        }
        Some(accepted) if accepted == enabled => {
            let after = if enabled { owner } else { Record::Off };
            after.save(dir)?;
            after.status(profile)
        }
        Some(_) => {
            Err("The Background portal did not confirm the requested autostart setting".into())
        }
    }
}

pub(super) fn inspect_retired(profile: &Path, token: &str) -> Result<Option<RetiredEntry>> {
    let Some(entry) = RetiredEntry::observe(directory_path()?.join(RECORD))? else {
        return Ok(None);
    };
    let expected = SelectedProfile {
        path: profile.into(),
        selection: Some(token.into()),
    };
    Ok((Record::decode(&entry.bytes)? == Record::On(expected)).then_some(entry))
}

pub(super) fn remove_retired(entry: &RetiredEntry) -> Result<()> {
    let dir = directory()?;
    let _lock = dir.try_lock_private_file("writer.lock".as_ref())?;
    if entry.path != directory_path()?.join(RECORD) || !dir.same_directory(&entry.parent)? {
        return Err("The previous login entry changed. Reopen Settings to check it again.".into());
    }
    let Record::On(owner) = Record::decode(&entry.bytes)? else {
        return Err("Invalid portal login profile".into());
    };
    entry.checked(|_| change(&dir, &owner, false, platform::submit))?;
    entry.release()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicU64, Ordering};

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            let path = std::env::temp_dir().join(format!(
                "ifw-test-login-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            fs::create_dir(&path).unwrap();
            Self(path)
        }

        fn profile(&self, name: &str, generation: char) -> SelectedProfile {
            SelectedProfile {
                path: self.0.join(name),
                selection: Some(generation.to_string().repeat(64)),
            }
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn rejecting_a_new_profile_keeps_the_old_owner_and_shows_the_error() {
        use crate::login_settings::{LoginSettings, PreviousLogin};
        let home = Fixture::new();
        let dir = Directory::open_root(&home.0)
            .unwrap()
            .ensure_private_directory(FOLDER.as_ref())
            .unwrap();
        let old = home.profile("old", 'a');
        let new = home.profile("new", 'b');
        change(&dir, &old, true, |_| Ok(Some(true))).unwrap();
        let receipt = home.0.join(FOLDER).join(RECORD);
        let before = fs::read(&receipt).unwrap();
        let error = change(&dir, &new, true, |_| Ok(None))
            .unwrap_err()
            .to_string();
        let entry = RetiredEntry::observe(receipt.clone()).unwrap().unwrap();
        let mut settings = LoginSettings {
            current: Err(error.clone()),
            previous: Some(PreviousLogin::new(old.clone(), entry)),
            portal_monitor: Some(Monitor::snapshot(Some(home.0.join(FOLDER)))),
        };
        assert_eq!(settings.visible_error(), Some(error.as_str()));
        assert_eq!(before, fs::read(&receipt).unwrap());
        let retained = Record::read(&dir).unwrap();
        assert_eq!(retained.status(&old).unwrap(), Status::Known(true));
        assert_eq!(retained.status(&new).unwrap(), Status::Known(false));
        // A passive portable check for a shared entry keeps the original UI.
        settings.portal_monitor = None;
        assert_eq!(settings.visible_error(), None);
    }

    #[test]
    fn confirmed_change_ignores_its_own_receipt_but_detects_a_later_writer() {
        let home = Fixture::new();
        let path = home.0.join(FOLDER);
        let dir = Directory::open_root(&home.0)
            .unwrap()
            .ensure_private_directory(FOLDER.as_ref())
            .unwrap();
        let a = home.profile("A", 'a');
        let b = home.profile("B", 'b');
        for enabled in [true, false] {
            let mut monitor = None;
            let actual = set_and_observe(&dir, path.clone(), &a, enabled, &mut monitor, |v| {
                Ok(Some(v))
            })
            .unwrap();
            assert_eq!(actual, Status::Known(enabled));
            let mut monitor = monitor.unwrap();
            assert!(!monitor.observe(Monitor::snapshot(Some(path.clone()))));
            change(&dir, &b, true, |_| Ok(Some(true))).unwrap();
            assert!(monitor.observe(Monitor::snapshot(Some(path.clone()))));
            change(&dir, &a, true, |_| Ok(Some(true))).unwrap();
        }
    }

    #[test]
    fn refused_change_survives_its_own_receipt_but_detects_a_new_owner() {
        let home = Fixture::new();
        let dir = Directory::open_root(&home.0)
            .unwrap()
            .ensure_private_directory(FOLDER.as_ref())
            .unwrap();
        let snapshot = || Monitor::snapshot(Some(home.0.join(FOLDER)));
        let a = home.profile("A", 'a');
        let b = home.profile("B", 'b');
        change(&dir, &a, true, |_| Ok(Some(true))).unwrap();
        for enable in [false, true] {
            let mut previous = snapshot();
            if enable {
                change(&dir, &a, false, |_| Ok(Some(false))).unwrap();
            }
            assert!(change(&dir, &a, enable, |_| Ok(None)).is_err());
            assert_eq!(
                Record::read(&dir).unwrap().status(&a).unwrap(),
                Status::Known(!enable)
            );
            let mut failure = snapshot();
            assert!(previous.observe(failure));
            assert!(!failure.observe(snapshot()));
            change(&dir, &b, true, |_| Ok(Some(true))).unwrap();
            assert!(failure.observe(snapshot()));
            assert!(!failure.observe(snapshot()));
            change(&dir, &a, true, |_| Ok(Some(true))).unwrap();
        }
    }

    #[test]
    fn one_confirmed_profile_controls_the_portal_and_stale_disable_is_inert() {
        let home = Fixture::new();
        let dir = Directory::open_root(&home.0)
            .unwrap()
            .ensure_private_directory(FOLDER.as_ref())
            .unwrap();
        let a = home.profile("A", 'a');
        let b = home.profile("B and spaces", 'b');
        let old_token = SelectedProfile {
            path: b.path.clone(),
            selection: a.selection.clone(),
        };
        for profile in [&a, &b] {
            fs::create_dir_all(profile.path.join("active")).unwrap();
            fs::write(
                profile.path.join("active/autostart-requested"),
                OLD_CONFIRMATION,
            )
            .unwrap();
            assert_eq!(Record::Legacy.status(profile).unwrap(), Status::Unconfirmed);
        }
        assert_eq!(
            change(&dir, &a, true, |enable| Ok(Some(enable))).unwrap(),
            Status::Known(true)
        );
        assert!(
            change(&dir, &b, true, |_| {
                assert!(Record::read(&dir)? == Record::owner(&a));
                Ok(None)
            })
            .is_err()
        );
        assert!(Record::read(&dir).unwrap() == Record::owner(&a));
        change(&dir, &b, true, |_| Ok(Some(true))).unwrap();
        for other in [&a, &old_token] {
            assert_eq!(
                change(&dir, other, false, |_| panic!(
                    "disabled another profile's registration"
                ))
                .unwrap(),
                Status::Known(false)
            );
        }
        assert!(Record::read(&dir).unwrap() == Record::owner(&b));
        change(&dir, &b, false, |_| Ok(Some(false))).unwrap();
        for profile in [&a, &b] {
            assert_eq!(
                Record::read(&dir).unwrap().status(profile).unwrap(),
                Status::Known(false)
            );
        }
    }

    #[test]
    fn a_lost_disable_response_can_be_reconfirmed_and_an_incomplete_stage_is_ignored() {
        let home = Fixture::new();
        let dir = Directory::open_root(&home.0)
            .unwrap()
            .ensure_private_directory(FOLDER.as_ref())
            .unwrap();
        let a = home.profile("A", 'a');
        let b = home.profile("B", 'b');
        change(&dir, &a, true, |_| Ok(Some(true))).unwrap();
        assert!(
            change(&dir, &a, false, |_| {
                assert!(Record::read(&dir)? == Record::Pending);
                Err("lost reply".into())
            })
            .is_err()
        );
        assert_eq!(
            Record::read(&dir).unwrap().status(&a).unwrap(),
            Status::Unconfirmed
        );
        dir.create_private_file_noreplace(STAGE.as_ref())
            .unwrap()
            .write_all(b"partial")
            .unwrap();
        change(&dir, &b, true, |_| Ok(Some(true))).unwrap();
        assert!(Record::read(&dir).unwrap() == Record::owner(&b));
        assert!(Record::decode(br#"["relative",null]"#).is_err());
        assert!(Record::decode(br#"["/ok","invalid"]"#).is_err());
        assert!(Record::decode(b"{").is_err());
    }
}
