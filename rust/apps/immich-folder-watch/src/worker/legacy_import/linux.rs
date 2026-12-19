//! Query Flatpak's own installation and running-instance inventories.
use std::{
    fs, io,
    os::unix::{ffi::OsStrExt, fs::MetadataExt},
    process::Command,
};

const APP: &[u8] = b"io.github.voltkraft.immich-folder-watch";

pub(super) enum Admission {
    Retired {
        source: safe_fs::Directory,
        path: std::path::PathBuf,
        yaml: safe_fs::VerifiedFile,
        stamp: [u8; 16],
    },
    #[cfg(target_arch = "x86_64")]
    Installed {
        source: safe_fs::Directory,
        path: std::path::PathBuf,
        guard: Box<crate::flatpak_profile::Guard>,
    },
}

impl Admission {
    pub(super) fn acquire(
        source: &ifw_persistence::config_file::ConfigDirectory,
    ) -> io::Result<Self> {
        #[cfg(target_arch = "x86_64")]
        if inside_flatpak()? && crate::flatpak_profile::ready(source.directory())? {
            let (commit, digest) = installed_worker()?;
            let guard = crate::flatpak_profile::Guard::acquire(source.directory())?;
            guard.verify_successor(&commit, &digest)?;
            return Ok(Self::Installed {
                source: source.directory().clone(),
                path: source.logical_path().to_owned(),
                guard: Box::new(guard),
            });
        }
        require_retired()?;
        let yaml = ifw_persistence::legacy_import::open_retired_config(source.directory())?;
        Ok(Self::Retired {
            source: source.directory().clone(),
            path: source.logical_path().to_owned(),
            stamp: yaml.change_stamp()?,
            yaml,
        })
    }

    // The signed Linux application takes a shared flock on File.ReadAllText.
    // Hold the original descriptor through publication or the storage drain.
    // Read-only Rust commands can still run next to the active watcher.
    pub(super) fn prevent_reentry(&self) -> io::Result<()> {
        match self {
            Self::Retired { yaml, .. } => {
                yaml.try_lock_exclusive()?;
                // A former instance may already have loaded the settings.
                require_retired()?;
                self.check()
            }
            #[cfg(target_arch = "x86_64")]
            Self::Installed { .. } => self.check(),
        }
    }

    #[cfg(target_arch = "x86_64")]
    pub(super) fn parked(&self) -> bool {
        matches!(self, Self::Installed { .. })
    }

    pub(super) fn check(&self) -> io::Result<()> {
        let (source, path) = match self {
            Self::Retired { source, path, .. } => (source, path),
            #[cfg(target_arch = "x86_64")]
            Self::Installed { source, path, .. } => (source, path),
        };
        if !source.same_directory(&safe_fs::Directory::open_root(path)?)? {
            return Err(io::Error::other(
                "The original Flatpak profile directory changed.",
            ));
        }
        match self {
            Self::Retired { yaml, stamp, .. } => {
                if !yaml.is_current_single_link()? || yaml.change_stamp()? != *stamp {
                    return Err(io::Error::other(
                        "The retired Flatpak settings changed. Stop both applications and review the profile before resuming.",
                    ));
                }
                Ok(())
            }
            #[cfg(target_arch = "x86_64")]
            Self::Installed { guard, .. } => guard.check(source),
        }
    }

    pub(super) fn recheck(&self) -> io::Result<()> {
        match self {
            Self::Retired { .. } => require_retired(),
            #[cfg(target_arch = "x86_64")]
            Self::Installed { .. } => Ok(()),
        }
    }
}

#[cfg(target_arch = "x86_64")]
fn installed_worker() -> io::Result<(String, String)> {
    use safe_fs::{Directory, FileIdentity};
    use std::{ffi::OsStr, io::Read, path::Path};

    let bad_instance = || io::Error::other("Cannot verify the installed Flatpak worker.");
    let mut metadata = String::new();
    fs::File::open("/.flatpak-info")?
        .take(1024 * 1024 + 1)
        .read_to_string(&mut metadata)?;
    if metadata.len() > 1024 * 1024 {
        return Err(bad_instance());
    }
    let mut group = "";
    let mut app = None;
    let mut commit = None;
    for line in metadata.lines() {
        if line.starts_with('[') {
            group = line;
        } else if let Some((key, value)) = line.split_once('=') {
            let field = match (group, key) {
                ("[Application]", "name") => &mut app,
                ("[Instance]", "app-commit") => &mut commit,
                _ => continue,
            };
            if field.replace(value).is_some() {
                return Err(bad_instance());
            }
        }
    }
    let commit = commit
        .filter(|v| v.len() == 64 && v.bytes().all(|b| b.is_ascii_hexdigit()))
        .ok_or_else(bad_instance)?;
    let directory = Directory::open_root(Path::new("/app/bin"))?;
    let expected = directory.open_file(OsStr::new("immich-folder-watch-worker"))?;
    let image = fs::File::open("/proc/self/exe")?;
    if app.map(str::as_bytes) != Some(APP)
        || FileIdentity::from_file(&image)? != expected.identity()
    {
        return Err(bad_instance());
    }
    Ok((commit.into(), crate::flatpak_profile::file_digest(image)?))
}

pub(super) fn inside_flatpak() -> io::Result<bool> {
    std::path::Path::new("/.flatpak-info").try_exists()
}

/// Validate from the root down so a different local user cannot swap an ancestor
/// while SQLite opens files by name. A sticky shared directory can protect a child
/// owned by the importing user (as with a private test directory under /tmp).
pub(super) fn trusted_directory(path: &std::path::Path) -> io::Result<()> {
    use std::path::Component;
    let uid = fs::metadata("/proc/self")?.uid();
    let mut prefix = std::path::PathBuf::new();
    for component in path.components() {
        if !matches!(component, Component::RootDir | Component::Normal(_)) {
            return Err(io::Error::other(
                "Select an absolute directory without relative components.",
            ));
        }
        prefix.push(component);
        let info = fs::symlink_metadata(&prefix)?;
        if !info.is_dir()
            || (info.uid() != 0 && info.uid() != uid)
            || (info.mode() & 0o022 != 0 && info.mode() & 0o1000 == 0)
        {
            return Err(io::Error::other(format!(
                "The profile needs trusted directory ancestors. Check the owner and permissions of {}.",
                prefix.display()
            )));
        }
    }
    Ok(())
}

pub(super) fn require_retired() -> io::Result<()> {
    if inside_flatpak()? {
        return Err(io::Error::other(
            "Quit Immich Folder Watch in all sessions and uninstall the Flatpak, keeping its app data. Open the portable Rust application and choose Import profile.",
        ));
    }
    for args in [
        &["list", "--app", "--columns=application"][..],
        &["ps", "--columns=application"][..],
    ] {
        let result = Command::new("/usr/bin/flatpak")
            .args(args)
            .env("LC_ALL", "C")
            .output()?;
        if !result.status.success() {
            return Err(io::Error::other(
                "Could not verify the installed and running Flatpak applications.",
            ));
        }
        if result
            .stdout
            .split(|b| *b == b'\n')
            .any(|line| line.trim_ascii() == APP)
        {
            return Err(io::Error::other(
                "Quit the .NET application in all sessions and uninstall its Flatpak while keeping the application data.",
            ));
        }
    }
    // A Flatpak in another private XDG runtime can survive removal of its deployment.
    // The host PID namespace still sees the signed package's native apphost image.
    let uid = fs::metadata("/proc/self")?.uid();
    for entry in fs::read_dir("/proc")? {
        let entry = entry?;
        if !entry.file_name().as_bytes().iter().all(u8::is_ascii_digit) {
            continue;
        }
        let proc = entry.path();
        let process = match entry.metadata() {
            Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
            result => result?,
        };
        if process.uid() != uid {
            continue;
        }
        let name = match fs::read(proc.join("comm")) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
            result => result?,
        };
        if name.trim_ascii_end() != &b"immich-folder-watch"[..15] {
            continue;
        }
        let exe = match fs::read_link(proc.join("exe")) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
            result => result?,
        };
        let path = exe.as_os_str().as_bytes();
        let image = path.strip_suffix(b" (deleted)").unwrap_or(path);
        if image.ends_with(b"/lib/immich-folder-watch/immich-folder-watch") {
            return Err(io::Error::other(
                "A .NET Flatpak process is still running. Quit it in its original desktop session.",
            ));
        }
    }
    Ok(())
}
