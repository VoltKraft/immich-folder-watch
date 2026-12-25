//! Recognize a completed, untouched first launch before switching to a service import.
use super::{
    ConfigDirectory, Directory, INITIAL_YAML, MARKER, Path, PrivateProfileWriter, Profile, Result,
    SIGNATURE, bootstrap,
};
use ifw_persistence::pre_migration::fresh_database_image;
use safe_fs::VerifiedFile;
use std::ffi::OsStr;

const IN_USE: &str = "The independent Rust profile contains settings, files or transfer history. Its selection was preserved.";

/// Keep the old profile at its original path, locked until the import has been selected.
pub(crate) struct UnusedProfile {
    profile: Profile,
    writer: PrivateProfileWriter,
    settings: VerifiedFile,
    database: VerifiedFile,
}

fn only_names(dir: &Directory, allowed: &[&str]) -> Result<()> {
    let names = bootstrap::names(dir, allowed.len()).map_err(|_| IN_USE)?;
    if names.iter().any(|name| !allowed.contains(&name.as_str())) {
        return Err(IN_USE.into());
    }
    Ok(())
}

fn hold_file(dir: &Directory, name: &str) -> Result<VerifiedFile> {
    #[cfg(windows)]
    let file = dir.hold_read_only_file(OsStr::new(name))?;
    #[cfg(not(windows))]
    let file = dir.open_single_link_file(OsStr::new(name))?;
    Ok(file)
}

fn check_file(file: &VerifiedFile, expected: &[u8]) -> Result<()> {
    if bootstrap::prefix_length(file, expected).map_err(|_| IN_USE)? != expected.len() {
        return Err(IN_USE.into());
    }
    Ok(())
}

impl UnusedProfile {
    pub(crate) fn hold(path: &Path, expected_root: &Directory) -> Result<Self> {
        let root = ConfigDirectory::open(path)?;
        if !root.directory().same_directory(expected_root)?
            || Profile::signature(root.directory())? != SIGNATURE
        {
            return Err(IN_USE.into());
        }
        let profile = Profile::open_existing(&root, None)?;
        let active = profile.active_directory()?;
        let writer = PrivateProfileWriter::acquire_selected(active)?;
        let settings = hold_file(active.directory(), "config.yaml")?;
        let database = hold_file(active.directory(), "sync-state.db")?;
        let held = Self {
            profile,
            writer,
            settings,
            database,
        };
        held.check(path)?;
        Ok(held)
    }

    fn check(&self, path: &Path) -> Result<()> {
        let root = ConfigDirectory::open(path)?;
        if !root
            .directory()
            .same_directory(&self.profile.root_directory)?
            || Profile::signature(root.directory())? != SIGNATURE
        {
            return Err(IN_USE.into());
        }
        let active = self.profile.active_directory()?;
        only_names(
            root.directory(),
            &[MARKER, "writer.lock", "active", "backups"],
        )?;
        only_names(&self.profile.backup_directory, &[])?;
        only_names(
            active.directory(),
            &["config.yaml", "writer.lock", "sync-state.db"],
        )?;
        check_file(&self.settings, INITIAL_YAML)?;
        check_file(&self.database, &fresh_database_image()?)?;
        self.profile.check_writer(&self.writer)
    }
}

/// Recheck the default observed before import, immediately before registering the new selection.
pub(crate) fn check_before_selection(path: &Path, held: Option<&UnusedProfile>) -> Result<()> {
    if let Some(held) = held {
        return held.check(path);
    }
    match std::fs::symlink_metadata(path) {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(error) => Err(error.into()),
        Ok(_) => Err("An independent Rust profile appeared before handover.".into()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        time::{SystemTime, UNIX_EPOCH},
    };

    #[test]
    fn only_a_closed_unedited_first_launch_can_yield_to_an_explicit_service_import() {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path =
            std::env::temp_dir().join(format!("ifw-unused-default-{}-{nonce}", std::process::id()));
        check_before_selection(&path, None).unwrap();
        super::super::private_dir(&path).unwrap();
        assert!(check_before_selection(&path, None).is_err());
        let initial = Profile::open(&path).unwrap();
        let hold = || UnusedProfile::hold(&path, &initial.root_directory);
        let active = initial.active_directory().unwrap();
        let writer = PrivateProfileWriter::acquire_selected(active).unwrap();
        assert!(hold().is_err());
        drop(writer);
        let guard = hold().unwrap();
        assert!(PrivateProfileWriter::acquire_selected(active).is_err());
        check_before_selection(&path, Some(&guard)).unwrap();
        let late_backup = path.join("backups/later-checkpoint");
        fs::write(&late_backup, b"user checkpoint").unwrap();
        assert!(check_before_selection(&path, Some(&guard)).is_err());
        assert_eq!(fs::read(&late_backup).unwrap(), b"user checkpoint");
        fs::remove_file(late_backup).unwrap();
        check_before_selection(&path, Some(&guard)).unwrap();
        #[cfg(unix)]
        {
            // Same bytes under the same name must not authorize a replacement.
            let config = path.join("active/config.yaml");
            let replacement = path.join("active/replacement");
            fs::write(&replacement, INITIAL_YAML).unwrap();
            fs::rename(replacement, config).unwrap();
            assert!(check_before_selection(&path, Some(&guard)).is_err());
        }
        drop(guard);
        let config = path.join("active/config.yaml");
        fs::write(&config, b"logging: {target: file}\n").unwrap();
        assert!(hold().is_err());
        assert_eq!(fs::read(&config).unwrap(), b"logging: {target: file}\n");
        fs::write(&config, INITIAL_YAML).unwrap();
        for extra in [
            "backups/earlier-checkpoint",
            "active/sync-state.db-wal",
            "active/pending-work",
        ] {
            let extra = path.join(extra);
            fs::write(&extra, b"keep").unwrap();
            assert!(hold().is_err());
            assert_eq!(fs::read(&extra).unwrap(), b"keep");
            fs::remove_file(extra).unwrap();
        }
        let db = path.join("active/sync-state.db");
        let mut bytes = fs::read(&db).unwrap();
        *bytes.last_mut().unwrap() ^= 1;
        fs::write(&db, &bytes).unwrap();
        assert!(hold().is_err());
        assert_eq!(fs::read(&db).unwrap(), bytes);
        drop(initial);
        fs::remove_dir_all(path).unwrap();
    }
}
