//! Replace the login registration in place so a sign-in sees a complete old or new entry.
use super::{platform, retired::RetiredEntry};
use crate::controller::SelectedProfile;
use safe_fs::{Directory, FileIdentity};
use std::{
    env, fs, io,
    path::{Path, PathBuf},
    sync::atomic::{AtomicU64, Ordering},
};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const CHANGED: &str =
    "The login entry changed while updating its executable. Check login startup again.";

pub(crate) fn relocate(profile: &SelectedProfile) -> std::result::Result<(), String> {
    let run = || -> Result<()> {
        let Some(path) = platform::retired_path(&profile.path)? else {
            return Ok(());
        };
        let Some(entry) = RetiredEntry::observe(path)? else {
            return Ok(());
        };
        update(
            &entry,
            &profile.path,
            profile.import_token(),
            &env::current_exe()?,
        )
    };
    run().map_err(|e| e.to_string())
}

fn update(old: &RetiredEntry, profile: &Path, token: Option<&str>, exe: &Path) -> Result<()> {
    let Some(target) = platform::registered_target(&old.bytes, profile, token)? else {
        return Ok(());
    };
    // Only the canonical portable editor is eligible. Opening a renamed binary
    // must not take over a registration; the old directory may already be gone.
    let product = if cfg!(windows) {
        "immich-folder-watch.exe"
    } else {
        "immich-folder-watch"
    };
    if target.executable != exe
        && (target.executable.file_name() != Some(product.as_ref())
            || exe.file_name() != Some(product.as_ref()))
    {
        return Ok(());
    }
    if target.executable == exe && !target.needs_command_repair {
        return Ok(());
    }
    let stage = Stage::new(old)?;
    platform::write_entry(&stage.staging_name("candidate"), exe, profile, token)?;
    let prepared = stage.observe("candidate")?;
    if !platform::registered_target(&prepared.bytes, profile, token)?
        .is_some_and(|entry| entry.executable == exe && !entry.needs_command_repair)
    {
        return Err("The new login entry could not be verified.".into());
    }
    let candidate_id = prepared.checked(|file| Ok(file.identity()))?;
    let result = replace(old, &prepared, &stage, exchange);
    // On a prepublication refusal discard only our own original candidate.
    // Once exchanged, the same path can contain someone else's registration.
    if result.is_err()
        && let Ok(left) = stage.observe("candidate")
        && matches(&left, candidate_id, &prepared.bytes).unwrap_or(false)
    {
        let _ = stage.discard("candidate", &left);
    }
    result
}

struct Stage {
    display: PathBuf,
    parent: Directory,
    directory: Option<Directory>,
    #[cfg(target_os = "linux")]
    parent_fd: fs::File,
    #[cfg(target_os = "linux")]
    stage_fd: fs::File,
}

#[cfg(target_os = "linux")]
fn pinned_dir(path: &Path, directory: &Directory) -> Result<fs::File> {
    let file = fs::File::open(path)?;
    if !directory.matches_observation(&file)? {
        return Err(CHANGED.into());
    }
    Ok(file)
}

#[cfg(target_os = "linux")]
fn pinned_name(file: &fs::File, name: &std::ffi::OsStr) -> PathBuf {
    use std::os::fd::AsRawFd;
    PathBuf::from(format!("/proc/self/fd/{}", file.as_raw_fd())).join(name)
}

impl Stage {
    fn new(old: &RetiredEntry) -> Result<Self> {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let parent = old.path.parent().ok_or("Missing startup directory")?;
        #[cfg(target_os = "linux")]
        let parent_fd = pinned_dir(parent, &old.parent)?;
        loop {
            let name = format!(
                ".ifw-login-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            );
            match old.parent.create_private_directory_new(name.as_ref()) {
                Ok(directory) => {
                    #[cfg(target_os = "linux")]
                    let stage_fd = pinned_dir(&pinned_name(&parent_fd, name.as_ref()), &directory)?;
                    return Ok(Self {
                        display: parent.join(name),
                        parent: old.parent.clone(),
                        directory: Some(directory),
                        #[cfg(target_os = "linux")]
                        parent_fd,
                        #[cfg(target_os = "linux")]
                        stage_fd,
                    });
                }
                Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
                Err(e) => return Err(e.into()),
            }
        }
    }

    fn startup_name(&self, name: &std::ffi::OsStr) -> PathBuf {
        #[cfg(target_os = "linux")]
        return pinned_name(&self.parent_fd, name);
        #[cfg(windows)]
        return self.display.with_file_name(name);
    }

    fn staging_name(&self, name: &str) -> PathBuf {
        #[cfg(target_os = "linux")]
        return pinned_name(&self.stage_fd, name.as_ref());
        #[cfg(windows)]
        return self.display.join(name);
    }

    // Only the private stage can use ordinary unlink. The login directory
    // remains shared; its registration is changed solely by a native exchange.
    fn discard(&self, name: &str, entry: &RetiredEntry) -> Result<()> {
        if entry.path != self.display.join(name)
            || !self
                .directory
                .as_ref()
                .ok_or(CHANGED)?
                .same_directory(&entry.parent)?
        {
            return Err(CHANGED.into());
        }
        entry.checked(|_| Ok(fs::remove_file(self.staging_name(name))?))?;
        entry.release()
    }

    fn observe(&self, name: &str) -> Result<RetiredEntry> {
        let entry = RetiredEntry::observe(self.display.join(name))?.ok_or(CHANGED)?;
        if !self
            .directory
            .as_ref()
            .ok_or(CHANGED)?
            .same_directory(&entry.parent)?
        {
            return Err(CHANGED.into());
        }
        Ok(entry)
    }
}

impl Drop for Stage {
    fn drop(&mut self) {
        let Some(name) = self.display.file_name() else {
            return;
        };
        let Some(held) = self.directory.take() else {
            return;
        };
        if self
            .parent
            .open_directory(name)
            .and_then(|current| held.same_directory(&current))
            .unwrap_or(false)
        {
            drop(held); // Windows pins the directory name until the last handle closes.
            // An ambiguous outcome leaves any displaced registration available.
            let _ = fs::remove_dir(self.startup_name(name));
        }
    }
}

fn matches(entry: &RetiredEntry, id: FileIdentity, bytes: &[u8]) -> Result<bool> {
    entry.checked(|file| Ok(file.identity() == id && entry.bytes.as_ref() == bytes))
}

fn replace(
    old: &RetiredEntry,
    prepared: &RetiredEntry,
    stage: &Stage,
    publish: impl FnOnce(&Path, &Stage, &'static str, &'static str) -> Result<&'static str>,
) -> Result<()> {
    let candidate_id = prepared.checked(|file| Ok(file.identity()))?;
    // ReplaceFileW opens the private candidate without file sharing. Check its
    // identity again at the published name before discarding the displaced link.
    #[cfg(windows)]
    prepared.release()?;
    let active = stage.startup_name(old.path.file_name().ok_or(CHANGED)?);
    let (backup, old_id) = old.checked(|file| {
        let name = publish(&active, stage, "candidate", "previous")?;
        Ok((name, file.identity()))
    })?;
    let published = RetiredEntry::observe(old.path.clone())?.ok_or(CHANGED)?;
    if !matches(&published, candidate_id, &prepared.bytes)? {
        return Err(CHANGED.into());
    }
    let displaced = stage.observe(backup).and_then(|entry| {
        if matches(&entry, old_id, &old.bytes)? {
            Ok(entry)
        } else {
            Err(CHANGED.into())
        }
    });
    old.release()?;
    let Ok(displaced) = displaced else {
        // A replacement or edit arrived between validation and the atomic OS
        // operation. Restore exactly what it displaced while our candidate is live.
        let reverted = published.checked(|_| exchange(&active, stage, backup, "reverted"))?;
        let discarded = stage.observe(reverted)?;
        if matches(&discarded, candidate_id, &prepared.bytes)? {
            stage.discard(reverted, &discarded)?;
        }
        return Err(CHANGED.into());
    };
    stage.discard(backup, &displaced)?;
    #[cfg(target_os = "linux")]
    old.parent.sync_entries()?;
    Ok(())
}

#[cfg(target_os = "linux")]
#[allow(unsafe_code)]
fn exchange(
    active: &Path,
    stage: &Stage,
    candidate: &'static str,
    _: &'static str,
) -> Result<&'static str> {
    use std::{
        ffi::{CString, c_char, c_int},
        os::unix::ffi::OsStrExt,
    };
    unsafe extern "C" {
        fn renameat2(
            oldfd: c_int,
            old: *const c_char,
            newfd: c_int,
            new: *const c_char,
            flags: u32,
        ) -> c_int;
    }
    let from = CString::new(stage.staging_name(candidate).as_os_str().as_bytes())?;
    let to = CString::new(active.as_os_str().as_bytes())?;
    // RENAME_EXCHANGE requires both names. It cannot recreate a disabled
    // entry. Both paths are absolute and both C strings outlive the syscall.
    if unsafe { renameat2(-100, from.as_ptr(), -100, to.as_ptr(), 2) } != 0 {
        return Err(io::Error::last_os_error().into());
    }
    Ok(candidate)
}

#[cfg(windows)]
#[allow(unsafe_code)]
fn exchange(
    active: &Path,
    stage: &Stage,
    candidate: &'static str,
    backup: &'static str,
) -> Result<&'static str> {
    use windows::Win32::Storage::FileSystem::{MoveFileW, REPLACE_FILE_FLAGS, ReplaceFileW};
    use windows::core::HSTRING;
    // ReplaceFileW requires an existing entry and keeps the displaced shortcut
    // in the private staging directory. All strings outlive this synchronous call.
    unsafe {
        let destination = HSTRING::from(active.as_os_str());
        let rollback = HSTRING::from(stage.staging_name(backup).as_os_str());
        if let Err(error) = ReplaceFileW(
            &destination,
            &HSTRING::from(stage.staging_name(candidate).as_os_str()),
            &rollback,
            REPLACE_FILE_FLAGS(0),
            None,
            None,
        ) {
            // ERROR_UNABLE_TO_MOVE_REPLACEMENT_2 leaves the prior file at the
            // backup name. MoveFileW restores it only if the login name is free.
            if error.code() == windows::core::HRESULT::from_win32(1177) {
                MoveFileW(&rollback, &destination)?;
            }
            return Err(error.into());
        }
    }
    Ok(backup)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ffi::OsStr;

    struct Fixture {
        root: PathBuf,
        path: PathBuf,
        old: PathBuf,
        new: PathBuf,
        profile: PathBuf,
        token: String,
    }

    impl Fixture {
        fn new() -> Self {
            static NEXT: AtomicU64 = AtomicU64::new(0);
            let root = env::temp_dir().join(format!(
                "ifw-login-update-{}-{}",
                std::process::id(),
                NEXT.fetch_add(1, Ordering::Relaxed)
            ));
            fs::create_dir(&root).unwrap();
            let name = if cfg!(windows) {
                "immich-folder-watch.exe"
            } else {
                "immich-folder-watch"
            };
            let old = root.join("older portable folder").join(name);
            let new = root.join("newer portable folder").join(name);
            for path in [&old, &new] {
                fs::create_dir(path.parent().unwrap()).unwrap();
                fs::write(path, b"test").unwrap();
            }
            let profile = root.join("previous profile");
            let path = root.join(if cfg!(windows) {
                "login.lnk"
            } else {
                "login.desktop"
            });
            Self {
                root,
                path,
                old,
                new,
                profile,
                token: "a".repeat(64),
            }
        }

        fn observe(&self) -> RetiredEntry {
            RetiredEntry::observe(self.path.clone()).unwrap().unwrap()
        }

        fn put(&self, exe: &Path, profile: &Path, token: Option<&str>) {
            platform::write_test_entry(&self.path, profile, token, exe);
        }

        fn update(&self) -> Result<()> {
            update(&self.observe(), &self.profile, Some(&self.token), &self.new)
        }

        fn check_clean(&self) {
            assert!(fs::read_dir(&self.root).unwrap().all(|e| {
                !e.unwrap()
                    .file_name()
                    .to_string_lossy()
                    .starts_with(".ifw-login-")
            }));
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.root).unwrap();
        }
    }

    #[test]
    fn move_an_existing_login_to_a_new_package_when_the_donor_disappears() {
        let f = Fixture::new();
        assert!(RetiredEntry::observe(f.path.clone()).unwrap().is_none());
        f.put(&f.old, &f.profile, Some(&f.token));
        fs::remove_file(&f.old).unwrap();
        f.update().unwrap();
        let bytes = fs::read(&f.path).unwrap();
        assert_eq!(
            platform::registered_target(&bytes, &f.profile, Some(&f.token))
                .unwrap()
                .map(|entry| entry.executable),
            Some(f.new.clone())
        );
        assert!(
            platform::registered_target(&bytes, &f.profile, Some(&"b".repeat(64)))
                .unwrap()
                .is_none()
        );
        let before = f.observe().checked(|file| Ok(file.identity())).unwrap();
        f.update().unwrap();
        assert_eq!(
            f.observe().checked(|file| Ok(file.identity())).unwrap(),
            before
        );
        f.check_clean();
    }

    #[test]
    fn only_a_matching_portable_login_can_move_and_a_legacy_import_gains_its_binding() {
        let f = Fixture::new();
        let other_profile = f.root.join("different profile");
        let other_exe = f.root.join("another executable");
        fs::write(&other_exe, b"other").unwrap();
        let other_token = "b".repeat(64);
        for (exe, profile, key) in [
            (&f.old, &other_profile, f.token.as_str()),
            (&f.old, &f.profile, other_token.as_str()),
            (&other_exe, &f.profile, f.token.as_str()),
        ] {
            f.put(exe, profile, Some(key));
            let original = fs::read(&f.path).unwrap();
            f.update().unwrap();
            assert_eq!(fs::read(&f.path).unwrap(), original);
        }
        f.put(&f.old, &f.profile, None);
        f.update().unwrap();
        let bytes = fs::read(&f.path).unwrap();
        assert_eq!(
            platform::registered_target(&bytes, &f.profile, Some(&f.token))
                .unwrap()
                .map(|entry| entry.executable),
            Some(f.new.clone())
        );
        assert!(
            platform::registered_target(&bytes, &f.profile, None)
                .unwrap()
                .is_none()
        );
        f.check_clean();
    }

    #[test]
    fn never_reinstall_a_disabled_entry_or_overwrite_a_replacement_after_observation() {
        let f = Fixture::new();
        f.put(&f.old, &f.profile, Some(&f.token));
        let old = f.observe();
        fs::rename(&f.path, f.root.join("saved")).unwrap();
        let attempt = || update(&old, &f.profile, Some(&f.token), &f.new);
        assert!(attempt().is_err());
        assert!(!f.path.exists());
        fs::write(&f.path, b"independent entry").unwrap();
        assert!(attempt().is_err());
        assert_eq!(fs::read(&f.path).unwrap(), b"independent entry");
        assert_eq!(
            old.parent.file_identity(OsStr::new("saved")).unwrap(),
            FileIdentity::from_file(&fs::File::open(f.root.join("saved")).unwrap()).unwrap()
        );
        f.check_clean();
    }

    #[test]
    fn put_back_the_entry_displaced_by_a_racing_replacement() {
        let f = Fixture::new();
        f.put(&f.old, &f.profile, Some(&f.token));
        let old = f.observe();
        {
            let stage = Stage::new(&old).unwrap();
            platform::write_entry(
                &stage.staging_name("candidate"),
                &f.new,
                &f.profile,
                Some(&f.token),
            )
            .unwrap();
            let prepared = stage.observe("candidate").unwrap();
            let result = replace(
                &old,
                &prepared,
                &stage,
                |active, stage, candidate, backup| {
                    fs::rename(&f.path, f.root.join("moved"))?;
                    fs::write(&f.path, b"separately written login entry")?;
                    exchange(active, stage, candidate, backup)
                },
            );
            assert!(result.is_err());
        }
        assert_eq!(
            fs::read(&f.path).unwrap(),
            b"separately written login entry"
        );
        f.check_clean();
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn repair_a_historical_percent_command_in_place_once_and_after_a_move() {
        let f = Fixture::new();
        let package = f.root.join("Bilder 50% = O'Brien");
        let exe = package.join("immich-folder-watch");
        let historical = |exe: &Path| {
            format!(
                "[Desktop Entry]\nType=Application\nName=Immich Folder Watch (Rust prototype)\nExec=\"{}\" --background --profile \"{}\" --expect-profile {}\nTerminal=false\n",
                exe.display().to_string().replace('%', "%%"),
                f.profile.display(),
                f.token
            )
        };
        let expected = format!(
            "[Desktop Entry]\nType=Application\nName=Immich Folder Watch (Rust prototype)\nExec=/usr/bin/env -C \"{}/Bilder 50%% = O'Brien\" ./immich-folder-watch --background --profile \"{}\" --expect-profile {}\nTerminal=false\n",
            f.root.display(),
            f.profile.display(),
            f.token
        );
        for from in [&f.old, &exe] {
            let original = historical(from);
            fs::write(&f.path, &original).unwrap();
            let observed = f.observe();
            let target = platform::registered_target(&observed.bytes, &f.profile, Some(&f.token))
                .unwrap()
                .unwrap();
            assert_eq!(target.executable, *from);
            assert_eq!(target.needs_command_repair, from == &exe);
            let id = observed.checked(|file| Ok(file.identity())).unwrap();
            for (profile, token) in [
                (&f.profile, None),
                (&f.profile, Some("wrong-token")),
                (&f.root, Some(f.token.as_str())),
            ] {
                update(&observed, profile, token, &exe).unwrap();
                assert_eq!(fs::read_to_string(&f.path).unwrap(), original);
            }
            update(&observed, &f.profile, Some(&f.token), &exe).unwrap();
            assert_eq!(fs::read_to_string(&f.path).unwrap(), expected);
            let fixed = f.observe();
            let new_id = fixed.checked(|file| Ok(file.identity())).unwrap();
            assert_ne!(id, new_id);
            update(&fixed, &f.profile, Some(&f.token), &exe).unwrap();
            assert_eq!(
                f.observe().checked(|file| Ok(file.identity())).unwrap(),
                new_id
            );
            f.check_clean();
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn relocate_literal_paths_and_leave_the_new_registration_in_place_on_restart() {
        let f = Fixture::new();
        for part in ["photos\\x61", "photos$HOME", "photos`date`"] {
            let package = f.root.join(part).join("immich-folder-watch");
            let profile = f.root.join(part);
            for (from, to, profile) in [
                (&f.old, &package, &f.profile),
                (&package, &package, &f.profile),
                (&f.old, &f.new, &profile),
                (&f.old, &f.old, &profile),
            ] {
                f.put(from, profile, Some(&f.token));
                let existing = f.observe();
                update(&existing, profile, Some(&f.token), to).unwrap();
                let fixed = f.observe();
                let target = platform::registered_target(&fixed.bytes, profile, Some(&f.token))
                    .unwrap()
                    .unwrap();
                assert_eq!(target.executable, *to);
                assert!(!target.needs_command_repair);
                assert!(
                    std::str::from_utf8(&fixed.bytes)
                        .unwrap()
                        .contains("\nExec=/bin/sh -c ")
                );
                let id = fixed.checked(|file| Ok(file.identity())).unwrap();
                update(&fixed, profile, Some(&f.token), to).unwrap();
                assert_eq!(f.observe().checked(|file| Ok(file.identity())).unwrap(), id);
                f.check_clean();
            }
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn ignore_changed_encoded_commands_or_different_profile_generations() {
        let f = Fixture::new();
        let exe = f.root.join("photos$HOME").join("immich-folder-watch");
        let profile = f.root.join("profile`2`");
        f.put(&exe, &profile, Some(&f.token));
        let canonical = fs::read_to_string(&f.path).unwrap();
        for other in [
            canonical.replace("/bin/sh -c", "/bin/sh -xc"),
            canonical.replace("/usr/bin/basenc", "/tmp/basenc"),
            canonical.replace("--expect-profile", "--profile"),
            format!("{canonical}Hidden=true\n"),
        ] {
            fs::write(&f.path, &other).unwrap();
            update(&f.observe(), &profile, Some(&f.token), &f.new).unwrap();
            assert_eq!(fs::read_to_string(&f.path).unwrap(), other);
        }
        f.put(&exe, &profile, Some(&f.token));
        for (dir, binding) in [
            (&profile, None),
            (&profile, Some("wrong-token")),
            (&f.profile, Some(f.token.as_str())),
        ] {
            update(&f.observe(), dir, binding, &f.new).unwrap();
            assert_eq!(fs::read_to_string(&f.path).unwrap(), canonical);
        }
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn escaped_desktop_paths_are_supported_and_custom_exec_or_hidden_flags_survive() {
        let f = Fixture::new();
        let old = f.root.join("old\"50%=Größe").join("immich-folder-watch");
        let profile = f.root.join("escaped \" = % profile");
        f.put(&old, &profile, None);
        let canonical = fs::read_to_string(&f.path).unwrap();
        assert!(canonical.contains("\nExec=/usr/bin/env -C \""));
        for other in [
            canonical.replace(" --background", " --foreign --background"),
            canonical.replace("/usr/bin/env -C", "/usr/local/bin/env -C"),
            canonical.replace("/usr/bin/env -C", "/usr/bin/env --chdir"),
            canonical.replace("./immich-folder-watch", "./different-program"),
            format!("{canonical}Hidden=true\n"),
        ] {
            fs::write(&f.path, &other).unwrap();
            update(&f.observe(), &profile, None, &f.new).unwrap();
            assert_eq!(fs::read_to_string(&f.path).unwrap(), other);
        }
        f.put(&old, &profile, None);
        update(&f.observe(), &profile, None, &f.new).unwrap();
        assert_eq!(
            platform::registered_target(&fs::read(&f.path).unwrap(), &profile, None)
                .unwrap()
                .map(|entry| entry.executable),
            Some(f.new.clone())
        );
    }
}
