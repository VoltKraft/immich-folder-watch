//! Keep normal prototype startup away from the shipping application's data.
use super::Result;
use ifw_persistence::config_file::ConfigDirectory;
use immich_folder_watch::upload_worker::{import_stage, private_profile};
use safe_fs::Directory;
use std::path::{Component, Path, PathBuf};

const MEDIA_CONFLICT: &str =
    "Choose separate directories for media, the private prototype profile and installed profiles.";
const REFUSAL: &str =
    "This folder belongs to the installed application. Choose a separate prototype profile.";

pub(crate) fn open_separate(selected: &Path) -> Result<ConfigDirectory> {
    open_outside(selected, &platform::shipping_roots()?)
}

pub(crate) fn require_separate_shipping(selected: &Path) -> Result<()> {
    let roots = platform::shipping_roots()?;
    check_spelling(selected, &roots)?;
    if platform::inside_shipping(selected, &roots)? {
        return Err(REFUSAL.into());
    }
    Ok(())
}

pub(crate) fn same_spelling(left: &Path, right: &Path) -> std::io::Result<bool> {
    Ok(platform::starts_with(left, right)? && platform::starts_with(right, left)?)
}

/// Check the ordinary editor, watcher, single scan and recovery paths alike.
/// A saved extension list may include YAML files and request local cleanup.
pub(crate) fn check_media_sources(
    config: &ifw_persistence::config_yaml::RuntimeConfig,
    private: &Path,
    mut protected: Vec<PathBuf>,
) -> Result<()> {
    let settings = config.settings();
    let sources = settings
        .watch
        .sources
        .iter()
        .filter(|s| !s.path.is_empty())
        .map(|s| Path::new(&s.path));
    if sources.clone().next().is_none() {
        return Ok(());
    }
    protected.extend(platform::shipping_roots()?);
    #[cfg(windows)]
    {
        // The retired service and the user's recovery copy can still hold
        // credentials after the installed desktop has been replaced.
        protected.push(safe_fs::windows_common_data_directory()?.join("Immich Folder Watch"));
        protected.push(safe_fs::windows_local_data_directory()?.join("IFW Service 1.6.3 Recovery"));
    }
    protected.push(private.to_owned());
    protected.push(crate::legacy_import::registry()?);
    if let Ok(default) = super::default_path() {
        protected.push(default);
    }
    protected.sort_unstable();
    protected.dedup();
    require_separate_media(&protected, sources)
}

fn require_separate_media<'a>(
    protected: &[PathBuf],
    sources: impl Iterator<Item = &'a Path> + Clone,
) -> Result<()> {
    for source in sources.clone() {
        // Explicit roots can start below a stage or an unrelated private
        // profile, bypassing the recursive inventory's child check.
        let resolved = super::resolve_source(source)
            .ok()
            .map(|(root, suffix)| root.join(suffix));
        for ancestor in source.ancestors().chain(
            resolved
                .as_deref()
                .filter(|path| *path != source)
                .into_iter()
                .flat_map(Path::ancestors),
        ) {
            if ancestor.file_name().is_some_and(import_stage)
                || (ancestor.join("prototype-v1").symlink_metadata().is_ok()
                    && Directory::open_root(ancestor)
                        .and_then(|held| private_profile(&held))
                        .map_err(|_| MEDIA_CONFLICT)?)
            {
                return Err(MEDIA_CONFLICT.into());
            }
        }
        for root in protected {
            if platform::starts_with(source, root)? || platform::starts_with(root, source)? {
                return Err(MEDIA_CONFLICT.into());
            }
            #[cfg(windows)]
            require_disjoint(root, source)?;
        }
    }
    #[cfg(target_os = "linux")]
    crate::recovery::mounts::require_separate_media(protected, sources)?;
    Ok(())
}

/// The supported shipping packages use the Flatpak app directory or the MSI known folder.
pub(crate) fn installed_package_profile() -> Result<PathBuf> {
    platform::shipping_roots()?
        .pop()
        .ok_or_else(|| "could not locate the installed profile".into())
}

/// Check both containment directions, including aliases into a selected tree.
pub(crate) fn require_disjoint(left: &Path, right: &Path) -> Result<()> {
    for (selected, protected) in [(left, right), (right, left)] {
        let roots = [protected.to_path_buf()];
        if platform::starts_with(selected, protected)?
            || platform::inside_shipping(selected, &roots)?
        {
            return Err(
                "Choose separate directories for the installed profile, import, and media.".into(),
            );
        }
    }
    Ok(())
}

fn check_spelling(selected: &Path, roots: &[PathBuf]) -> Result<()> {
    if !selected.is_absolute() || selected.components().any(|c| c == Component::ParentDir) {
        return Err("choose an absolute profile location without parent traversal".into());
    }
    // Check the requested spelling too: a junction inside shipping storage
    // must not become a way to initialize a prototype under that user-facing path.
    for root in roots {
        if platform::starts_with(selected, root)? {
            return Err(REFUSAL.into());
        }
    }
    Ok(())
}

fn open_outside(selected: &Path, roots: &[PathBuf]) -> Result<ConfigDirectory> {
    check_spelling(selected, roots)?;
    let (base, suffix) = super::resolve_source(selected)?;
    let mut directory = Directory::open_root(&base)?;
    if platform::inside_shipping(&base.join(suffix), roots)? {
        return Err(REFUSAL.into());
    }
    if !directory.same_directory(&Directory::open_root(&base)?)? {
        return Err("selected prototype directory changed".into());
    }
    // Keep each admitted parent open. A new component cannot redirect creation
    // through a link that appeared after checking the missing suffix.
    for component in suffix.iter() {
        directory = directory.ensure_directory(component)?;
    }
    let root = ConfigDirectory::open(selected)?;
    if !directory.same_directory(root.directory())? {
        return Err("selected prototype directory changed".into());
    }
    Ok(root)
}

#[cfg(target_os = "linux")]
mod platform {
    use super::*;
    pub(super) use crate::recovery::mounts::inside_shipping;
    use std::{env, ffi::OsString};

    fn nonblank(s: Option<OsString>) -> Option<PathBuf> {
        s.filter(|v| !v.to_string_lossy().trim().is_empty())
            .map(PathBuf::from)
    }

    pub(super) fn shipping_roots() -> Result<Vec<PathBuf>> {
        let home = nonblank(env::var_os("HOME"))
            .or_else(env::home_dir)
            .ok_or("could not locate the shipping user's home directory")?;
        let config =
            nonblank(env::var_os("XDG_CONFIG_HOME")).unwrap_or_else(|| home.join(".config"));
        Ok(vec![
            std::path::absolute(config.join("immich-folder-watch"))?,
            std::path::absolute(home.join(
                ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch",
            ))?,
        ])
    }

    pub(super) fn starts_with(selected: &Path, root: &Path) -> std::io::Result<bool> {
        Ok(selected.starts_with(root))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, time::SystemTime};

    #[cfg(unix)]
    fn alias(target: &Path, link: &Path) {
        std::os::unix::fs::symlink(target, link).unwrap();
    }

    #[cfg(windows)]
    fn alias(target: &Path, link: &Path) {
        let result = std::process::Command::new("cmd.exe")
            .args(["/d", "/c", "mklink", "/J"])
            .arg(link)
            .arg(target)
            .output()
            .unwrap();
        assert!(result.status.success());
    }

    #[test]
    fn shipping_and_its_aliases_remain_untouched_before_first_start() {
        let nonce = SystemTime::now()
            .duration_since(SystemTime::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let home = std::env::temp_dir().join(format!(
            "ifw-profile-admission-{}-{nonce}",
            std::process::id()
        ));
        fs::create_dir(&home).unwrap();
        let config = home.join("Données-Ö");
        let root = config.join("Immich Folder Watch");
        let protected = std::slice::from_ref(&root);
        let reject = |p: &Path| {
            assert_eq!(
                open_outside(p, protected).err().unwrap().to_string(),
                REFUSAL
            );
            assert!(require_separate_media(protected, std::iter::once(p)).is_err());
        };
        reject(&root);
        reject(&root.join("still/missing"));
        #[cfg(windows)]
        reject(&home.join("DONNÉES-ö/IMMICH FOLDER WATCH./new"));
        assert!(!config.exists());

        fs::create_dir(&config).unwrap();
        let parent_alias = home.join("config-alias");
        alias(&config, &parent_alias);
        // Uploading through a parent directory can reach the same private
        // settings even though the selected spelling is outside the profile.
        assert!(
            require_separate_media(protected, std::iter::once(parent_alias.as_path())).is_err()
        );
        reject(&parent_alias.join("Immich Folder Watch/new"));
        assert!(!root.exists());

        fs::create_dir(&root).unwrap();
        let root_alias = home.join("root-alias");
        alias(&root, &root_alias);
        reject(&root_alias);
        reject(&root_alias.join("one/two"));
        assert_eq!(fs::read_dir(&root).unwrap().count(), 0);

        let child = root.join("child");
        fs::create_dir(&child).unwrap();
        let database = root.join("sync-state.db");
        fs::write(&database, b"private fixture content").unwrap();
        let child_alias = home.join("child-alias");
        alias(&child, &child_alias);
        reject(&child_alias.join("new"));
        assert_eq!(fs::read(&database).unwrap(), b"private fixture content");
        assert_eq!(fs::read_dir(&child).unwrap().count(), 0);
        assert_eq!(fs::read_dir(&root).unwrap().count(), 2);

        let sibling = config.join("Immich Folder Watch-prototype/private");
        drop(open_outside(&sibling, protected).unwrap());
        assert!(sibling.is_dir());
        require_separate_media(protected, std::iter::once(sibling.as_path())).unwrap();
        // An independent profile can be outside every registered location.
        let settings = sibling.join("active");
        fs::create_dir(&settings).unwrap();
        fs::write(sibling.join("prototype-v1"), b"private").unwrap();
        let hidden = home.join("independent-alias");
        alias(&sibling, &hidden);
        for path in [
            settings,
            hidden.join("active"),
            home.join("ifw-import-42-314/active"),
        ] {
            let error =
                require_separate_media(protected, std::iter::once(path.as_path())).unwrap_err();
            assert_eq!(error.to_string(), MEDIA_CONFLICT);
        }
        let ordinary = home.join("ifw-import-42-summer");
        require_separate_media(protected, std::iter::once(ordinary.as_path())).unwrap();
        fs::remove_dir_all(&home).unwrap();
    }

    #[cfg(unix)]
    #[test]
    fn missing_suffix_after_unresolved_link_is_never_created() {
        let root =
            std::env::temp_dir().join(format!("ifw-profile-dangling-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        let missing = root.join("missing");
        let link = root.join("alias");
        alias(&missing, &link);
        assert!(open_outside(&link.join("subdir"), &[root.join("shipping")]).is_err());
        assert!(!missing.exists());
        fs::remove_dir_all(&root).unwrap();
    }
}

#[cfg(windows)]
mod platform {
    use super::*;
    pub(super) use safe_fs::windows_path_starts_with as starts_with;

    pub(super) fn shipping_roots() -> Result<Vec<PathBuf>> {
        Ok(vec![
            safe_fs::windows_local_data_directory()?.join("Immich Folder Watch"),
        ])
    }

    fn physical_location(path: &Path) -> Result<PathBuf> {
        let (base, suffix) = super::super::resolve_source(path)?;
        // A handle supplies the normalized volume path across drive aliases,
        // junctions and short names. Use it only to exclude a selected location.
        Ok(Directory::open_root(&base)?
            .windows_device_path()?
            .join(suffix))
    }

    pub(super) fn inside_shipping(selected: &Path, roots: &[PathBuf]) -> Result<bool> {
        let selected = physical_location(selected)?;
        for root in roots {
            if starts_with(&selected, &physical_location(root)?)? {
                return Ok(true);
            }
        }
        Ok(false)
    }
}
