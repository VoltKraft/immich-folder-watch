//! A separate, user-selected prototype profile. Only an empty private directory
//! can become a new profile. A missing file in an existing profile is an error.
pub(super) mod shipping;

use super::Result;
use ifw_persistence::{
    config_file::{ActiveConfigFile, ConfigDirectory, PrivateProfileWriter},
    config_yaml::{DecodedConfig, LegacyTextProfile},
    pre_migration::create_fresh_database,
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

pub struct Profile {
    pub root_directory: Directory,
    pub live: PathBuf,
    active: ConfigDirectory,
    pub config_base: PathBuf,
    retired_profiles: Vec<PathBuf>,
    pub backups: PathBuf,
    pub backup_directory: Directory,
    pub id: [u8; 32],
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
        let has_marker = || dir.entry_present(OsStr::new(MARKER));
        let live = path.join("active");
        let backups = path.join("backups");
        if !has_marker()? {
            // Check before claiming a lock so an unrelated nonempty directory stays untouched.
            let bootstrap_only = || -> Result<bool> {
                Ok(fs::read_dir(&path)?
                    .collect::<io::Result<Vec<_>>>()?
                    .iter()
                    .all(|e| e.file_name() == OsStr::new("writer.lock")))
            };
            if !bootstrap_only()? {
                return Err("choose an empty private directory for a new prototype profile".into());
            }
            let lock = PrivateProfileWriter::acquire(&path)?;
            lock.check_directory(&path)?;
            if !has_marker()? {
                if !bootstrap_only()? {
                    return Err("prototype setup found existing data".into());
                }
                private_dir(&live)?;
                private_dir(&backups)?;
                let active = PrivateProfileWriter::acquire(&live)?;
                create_fresh_database(&active, &live)?;
                let target = if cfg!(windows) {
                    "eventLog"
                } else {
                    "journald"
                };
                let yaml = format!("logging: {{target: {target}}}\n");
                publish_new(active.directory(), "config.yaml", yaml.as_bytes())?;
                sync_directory(&live, active.directory())?;
                publish_new(dir, MARKER, SIGNATURE)?;
                sync_directory(&path, dir)?;
            }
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
        let (config_base, retired_profiles) = if signature == SIGNATURE && expected_import.is_none()
        {
            (live.clone(), Vec::new())
        } else if signature == super::legacy_import::SIGNATURE {
            super::legacy_import::check_imported(root, expected_import)?
        } else {
            return Err("unrecognized prototype profile".into());
        };
        let active = ConfigDirectory::open(&live)?;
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
        let mut id = [0; 32];
        id[..24].copy_from_slice(&active.directory().directory_identity()?.to_bytes());
        id[24..].copy_from_slice(b"IFW-PV01");
        Ok(Self {
            root_directory: dir.clone(),
            active,
            config_base,
            retired_profiles,
            live,
            backups,
            backup_directory,
            id,
        })
    }

    pub fn check_log_destination(
        &self,
        draft: &ifw_persistence::config_yaml::RuntimeConfig,
    ) -> Result<()> {
        let logging = draft.settings().logging;
        if logging.target().eq_ignore_ascii_case("file") && !logging.log_directory.is_empty() {
            for former in &self.retired_profiles {
                shipping::require_disjoint(former, Path::new(&logging.log_directory))?;
            }
        }
        Ok(())
    }

    pub fn check_sources(&self, draft: &ifw_persistence::config_yaml::RuntimeConfig) -> Result<()> {
        self.check_log_destination(draft)?;
        let private = self
            .live
            .parent()
            .ok_or("private profile has no parent")?
            .canonicalize()?;
        for source in &draft.settings().watch.sources {
            if source.path.is_empty() {
                continue;
            }
            if self.config_base != self.live {
                let folder = Path::new(&source.path);
                for former in &self.retired_profiles {
                    shipping::require_disjoint(former, folder)?;
                }
                for reserved in [
                    &self.config_base,
                    &private,
                    &super::legacy_import::registry()?,
                ] {
                    shipping::require_disjoint(reserved, folder)?;
                }
            }
            let (ancestor, suffix) = resolve_source(Path::new(&source.path))?;
            let selected = ancestor.join(suffix);
            if selected.starts_with(&private) || private.starts_with(&selected) {
                return Err(
                    "Choose a media folder separate from the private prototype profile".into(),
                );
            }
        }
        Ok(())
    }

    pub fn check_writer(&self, writer: &PrivateProfileWriter) -> Result<()> {
        writer.check_directory(&self.live)?;
        writer.check_current()?;
        if self.config_base != self.live {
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
        if super::editor::transaction::pending(directory.directory())? {
            let writer = PrivateProfileWriter::acquire_selected(directory)?;
            super::editor::transaction::recover(self, &writer)?;
            return Ok(ActiveConfigFile::open(writer.directory(), TEXT)?);
        }
        Ok(ActiveConfigFile::open(directory.directory(), TEXT)?)
    }
}
