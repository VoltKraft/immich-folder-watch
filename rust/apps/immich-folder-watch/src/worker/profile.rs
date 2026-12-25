//! A separate, user-selected prototype profile. Only an empty private directory
//! can become a new profile. A missing file in an existing profile is an error.
mod bootstrap;
pub(super) mod shipping;
#[cfg(any(all(windows, target_arch = "x86_64"), test))]
pub(super) mod unused;

use super::{
    Result,
    legacy_import::{ImportUse, reserved_media_paths},
};
use ifw_persistence::{
    config_file::{ActiveConfigFile, ConfigDirectory, PrivateProfileWriter},
    config_yaml::{DecodedConfig, LegacyTextProfile},
};
use safe_fs::Directory;
use std::{
    env,
    ffi::OsStr,
    fs,
    io::{self, Read, Write},
    path::{Path, PathBuf},
};

pub(super) const MARKER: &str = "prototype-v1";
const SIGNATURE: &[u8] = b"Immich Folder Watch private Rust prototype profile v1\n";
pub const TEXT: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;
const INITIAL_YAML: &[u8] = if cfg!(windows) {
    b"logging: {target: eventLog}\n"
} else {
    b"logging: {target: journald}\n"
};

pub struct Profile {
    pub root_directory: Directory,
    pub live: PathBuf,
    active: ConfigDirectory,
    pub config_base: PathBuf,
    retired_profiles: Vec<PathBuf>,
    admission: Option<super::legacy_import::Admission>,
    pub backups: PathBuf,
    pub backup_directory: Directory,
    pub id: [u8; 32],
    admitted_log: std::sync::Mutex<Option<safe_fs::FileObservation>>,
}

pub fn default_path() -> Result<PathBuf> {
    #[cfg(windows)]
    let base = env::var_os("LOCALAPPDATA").map(PathBuf::from);
    #[cfg(unix)]
    let base = env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .or_else(|| env::var_os("HOME").map(|p| PathBuf::from(p).join(".local/share")));
    let base = base
        .filter(|p| p.is_absolute())
        .ok_or("no per-user data directory")?;
    Ok(base.join("immich-folder-watch-prototype"))
}

#[cfg(test)]
pub(super) fn private_dir(path: &Path) -> io::Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new().mode(0o700).create(path)
    }
    #[cfg(windows)]
    fs::create_dir(path)
}

pub fn sync_directory(path: &Path, dir: &Directory) -> Result<()> {
    #[cfg(unix)]
    {
        let _ = path;
        dir.sync_entries()?;
    }
    #[cfg(windows)]
    dir.sync_local_ntfs_at(path)?;
    Ok(())
}

/// Persist the names leading to a private directory before publishing a
/// profile marker or import claim. A previous attempt can leave a visible
/// mkdir after a failed flush, so checking only the missing suffix is unsafe.
#[cfg(target_os = "linux")]
pub(super) fn sync_ancestors(root: &ConfigDirectory) -> Result<()> {
    let path = root.logical_path().canonicalize()?;
    let home = env::home_dir().and_then(|p| p.canonicalize().ok());
    let mut held = root.directory().clone();
    for child in path.ancestors() {
        // The account home is an existing anchor. Custom data locations
        // outside it can have a separate chain of freshly created parents.
        if Some(child) == home.as_deref() {
            break;
        }
        let (Some(parent), Some(name)) = (child.parent(), child.file_name()) else {
            break;
        };
        let directory = Directory::open_root(parent)?;
        if !directory.open_directory(name)?.same_directory(&held)? {
            return Err("The profile location changed before its directories were saved.".into());
        }
        directory.sync_entries()?;
        held = directory;
    }
    Ok(())
}

pub fn publish_new(dir: &Directory, name: &str, data: &[u8]) -> Result<()> {
    let mut stage = dir.begin_download(OsStr::new(name))?;
    stage.write_all(data)?;
    stage.publish()?;
    Ok(())
}

/// Resolve an ordinary source through its nearest existing ancestor. Keep a
/// missing suffix so that creating a restore directory cannot turn an admitted
/// media source into a path inside the private profile.
pub(super) fn resolve_source(path: &Path) -> Result<(PathBuf, &Path)> {
    if !path.is_absolute() {
        return Err("expected an absolute source path".into());
    }
    for ancestor in path.ancestors() {
        match ancestor.canonicalize() {
            Ok(current) => {
                let suffix = path.strip_prefix(ancestor)?;
                if suffix
                    .components()
                    .any(|c| !matches!(c, std::path::Component::Normal(_)))
                {
                    return Err("unresolved source path contains a relative component".into());
                }
                return Ok((current, suffix));
            }
            Err(e) if e.kind() == io::ErrorKind::NotFound => match fs::symlink_metadata(ancestor) {
                Ok(_) => return Err("configured directory contains an unresolved link".into()),
                Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
                Err(e) => return Err(e.into()),
            },
            Err(e) => return Err(e.into()),
        }
    }
    Err("could not resolve the configured directory".into())
}

impl Profile {
    pub fn open(path: &Path) -> Result<Self> {
        let path = std::path::absolute(path)?;
        let root = shipping::open_separate(&path)?;
        let dir = root.directory();
        if !dir.entry_present(OsStr::new(MARKER))? {
            #[cfg(target_os = "linux")]
            sync_ancestors(&root)?;
            bootstrap::finish(&root)?;
        }
        Self::open_admitted(&root, None)
    }

    /// Read the original marker and both directories without bootstrapping or
    /// recovering the selected profile. The caller keeps the root pinned.
    pub(super) fn open_existing(
        root: &ConfigDirectory,
        expected_import: Option<&serde_json::Value>,
    ) -> Result<Self> {
        shipping::require_separate_shipping(root.logical_path())?;
        Self::open_admitted(root, expected_import)
    }

    pub(super) fn is_existing_ordinary(path: &Path) -> bool {
        Directory::open_root(path)
            .and_then(|directory| Self::signature(&directory))
            .is_ok_and(|bytes| bytes == SIGNATURE)
    }

    pub(super) fn signature(directory: &Directory) -> std::io::Result<Vec<u8>> {
        let mut signature = Vec::new();
        directory
            .open_single_link_file(OsStr::new(MARKER))?
            .take(SIGNATURE.len() as u64 + 1)
            .read_to_end(&mut signature)?;
        Ok(signature)
    }

    fn open_admitted(
        root: &ConfigDirectory,
        expected_import: Option<&serde_json::Value>,
    ) -> Result<Self> {
        let path = root.logical_path();
        let dir = root.directory();
        let live = path.join("active");
        let backups = path.join("backups");
        let signature = Self::signature(dir)?;
        let (config_base, retired_profiles, admission, active) =
            if signature == SIGNATURE && expected_import.is_none() {
                // A previous process may have published the marker and then
                // stopped before its directory flush. Make that rename durable
                // before accepting changes to the sealed first-start files.
                // NTFS needs a writable handle, so defer its flush to writer
                // admission. Passive inspection must still work without it.
                #[cfg(target_os = "linux")]
                Self::confirm_marker(path, dir)?;
                (
                    live.clone(),
                    Vec::new(),
                    None,
                    ConfigDirectory::open(&live)?,
                )
            } else if signature == super::legacy_import::SIGNATURE {
                let (source, retired, admission, active) =
                    super::legacy_import::check_imported(root, expected_import)?;
                (source, retired, Some(admission), active)
            } else {
                return Err("unrecognized prototype profile".into());
            };
        let backup_directory = ConfigDirectory::open(&backups)?.directory().clone();
        if !dir
            .open_directory(OsStr::new("active"))?
            .same_directory(active.directory())?
            || !dir
                .open_directory(OsStr::new("backups"))?
                .same_directory(&backup_directory)?
        {
            return Err("selected prototype directory changed".into());
        }
        let id = Self::directory_id(active.directory())?;
        Ok(Self {
            root_directory: dir.clone(),
            active,
            config_base,
            retired_profiles,
            admission,
            live,
            backups,
            backup_directory,
            id,
            admitted_log: std::sync::Mutex::new(None),
        })
    }

    pub(super) fn directory_id(active: &Directory) -> Result<[u8; 32]> {
        let mut id = [0; 32];
        id[..24].copy_from_slice(&active.directory_identity()?.to_bytes());
        id[24..].copy_from_slice(b"IFW-PV01");
        Ok(id)
    }

    pub fn check_log_destination(
        &self,
        draft: &ifw_persistence::config_yaml::RuntimeConfig,
    ) -> Result<()> {
        let settings = draft.settings();
        let directory = &settings.logging.log_directory;
        if settings.worker_log_target() == "file" && !directory.is_empty() {
            self.check_log_path(Path::new(directory))?;
        }
        Ok(())
    }

    fn check_log_path(&self, directory: &Path) -> Result<()> {
        for former in &self.retired_profiles {
            shipping::require_disjoint(former, directory)?;
        }
        if self.admission.is_none() {
            for reserved in reserved_media_paths(ImportUse::Directory(directory))? {
                shipping::require_disjoint(&reserved, directory)?;
            }
        }
        Ok(())
    }

    /// Only reuse admission while the same observed file is still selected.
    /// Creation, rotation and the end of a watcher require a fresh check.
    pub(super) fn admit_log(
        &self,
        path: &Path,
        file: Option<(&Directory, &OsStr, &safe_fs::VerifiedFile)>,
    ) -> io::Result<()> {
        let denied = || io::Error::other("External log destination unavailable");
        let mut admitted = self.admitted_log.lock().map_err(|_| denied())?;
        if let Some((_, _, held)) = file
            && admitted
                .as_ref()
                .is_some_and(|pin| pin.identity() == held.identity())
        {
            return Ok(());
        }
        *admitted = None;
        self.check_log_path(path).map_err(|_| denied())?;
        if let Some((directory, name, held)) = file {
            let pin = directory.observe_child_file(name)?;
            if pin.identity() != held.identity() {
                return Err(denied());
            }
            *admitted = Some(pin);
        }
        Ok(())
    }

    pub(super) fn forget_log(&self) {
        if let Ok(mut admitted) = self.admitted_log.lock() {
            *admitted = None;
        }
    }

    pub fn check_sources(&self, draft: &ifw_persistence::config_yaml::RuntimeConfig) -> Result<()> {
        self.check_selected_sources(draft, &shipping::media_paths(draft))
    }

    pub(super) fn check_selected_sources(
        &self,
        draft: &ifw_persistence::config_yaml::RuntimeConfig,
        sources: &[&Path],
    ) -> Result<()> {
        self.check_log_destination(draft)?;
        let private = self.live.parent().ok_or("private profile has no parent")?;
        let mut protected = self.retired_profiles.clone();
        if let Some(_admission) = &self.admission {
            #[cfg(target_os = "linux")]
            _admission.check_writer()?;
            protected.push(self.config_base.clone());
        } else {
            protected.extend(reserved_media_paths(ImportUse::Media(sources))?);
        }
        shipping::check_media_sources(sources, private, protected)
    }

    fn confirm_marker(path: &Path, dir: &Directory) -> Result<()> {
        sync_directory(path, dir)?;
        if Self::signature(dir)? != SIGNATURE {
            return Err("The prototype marker changed during setup.".into());
        }
        Ok(())
    }

    #[cfg(target_os = "linux")]
    pub(super) fn imported(&self) -> bool {
        self.admission.is_some()
    }

    pub fn guard_transfers(&self) -> Result<Option<safe_fs::FileLock>> {
        let lock = self
            .admission
            .as_ref()
            .map(|_| super::legacy_import::guard_transfers(&self.root_directory))
            .transpose()?;
        #[cfg(target_os = "linux")]
        if let Some(admission) = &self.admission {
            admission.protect_transfers(&self.root_directory, &self.config_base)?;
        }
        Ok(lock)
    }

    /// Admit a writer before modifying settings, recovering a transaction or
    /// starting storage. Imported profiles use their own publication protocol.
    pub fn acquire_writer(&self) -> Result<PrivateProfileWriter> {
        let writer = PrivateProfileWriter::acquire_selected(self.active_directory()?)?;
        #[cfg(windows)]
        if self.admission.is_none() {
            let path = self.live.parent().ok_or("private profile has no parent")?;
            Self::confirm_marker(path, &self.root_directory)?;
        }
        self.check_writer(&writer)?;
        #[cfg(target_os = "linux")]
        writer.reconcile_displaced_wal()?;
        Ok(writer)
    }

    pub fn check_writer(&self, writer: &PrivateProfileWriter) -> Result<()> {
        writer.check_directory(&self.live)?;
        writer.check_current()?;
        if let Some(admission) = &self.admission {
            admission.check_writer()?;
            super::legacy_import::require_current(&self.root_directory)?;
        }
        if writer.directory().directory_identity()?.to_bytes() != self.id[..24]
            || !ConfigDirectory::open(&self.backups)?
                .directory()
                .same_directory(&self.backup_directory)?
        {
            return Err("selected prototype profile or backup directory changed".into());
        }
        Ok(())
    }

    pub fn active_directory(&self) -> Result<&ConfigDirectory> {
        let directory = ConfigDirectory::open(&self.live)?;
        if self
            .root_directory
            .open_directory(OsStr::new("active"))?
            .same_directory(directory.directory())?
            && self
                .active
                .directory()
                .same_directory(directory.directory())?
        {
            Ok(&self.active)
        } else {
            Err("The selected profile directory changed.".into())
        }
    }

    pub fn configuration(&self) -> Result<(ActiveConfigFile, DecodedConfig)> {
        let directory = self.active_directory()?;
        #[cfg(target_os = "linux")]
        directory.check_displaced_wal()?;
        if super::editor::transaction::pending(directory.directory())? {
            let writer = self.acquire_writer()?;
            super::editor::transaction::recover(self, &writer)?;
            return Ok(ActiveConfigFile::open(writer.directory(), TEXT)?);
        }
        Ok(ActiveConfigFile::open(directory.directory(), TEXT)?)
    }
}
