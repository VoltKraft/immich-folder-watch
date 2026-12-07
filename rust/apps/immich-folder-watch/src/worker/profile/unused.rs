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
    _writer: PrivateProfileWriter,
    _settings: VerifiedFile,
    _database: VerifiedFile,
}

fn only_names(dir: &Directory, allowed: &[&str]) -> Result<()> {
    let names = bootstrap::names(dir, allowed.len()).map_err(|_| IN_USE)?;
    if names.iter().any(|name| !allowed.contains(&name.as_str())) {
        return Err(IN_USE.into());
    }
    Ok(())
}

fn original_file(dir: &Directory, name: &str, expected: &[u8]) -> Result<VerifiedFile> {
    #[cfg(windows)]
    let file = dir.hold_read_only_file(OsStr::new(name))?;
    #[cfg(not(windows))]
    let file = dir.open_single_link_file(OsStr::new(name))?;
    if bootstrap::prefix_length(&file, expected).map_err(|_| IN_USE)? != expected.len() {
        return Err(IN_USE.into());
    }
    Ok(file)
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
        only_names(
            root.directory(),
            &[MARKER, "writer.lock", "active", "backups"],
        )?;
        only_names(&profile.backup_directory, &[])?;
        only_names(
            active.directory(),
            &["config.yaml", "writer.lock", "sync-state.db"],
        )?;
        let settings = original_file(active.directory(), "config.yaml", INITIAL_YAML)?;
        let database = original_file(
            active.directory(),
            "sync-state.db",
            &fresh_database_image()?,
        )?;
        profile.check_writer(&writer)?;
        Ok(Self {
            _writer: writer,
            _settings: settings,
            _database: database,
        })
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
        super::super::private_dir(&path).unwrap();
        let initial = Profile::open(&path).unwrap();
        let hold = || UnusedProfile::hold(&path, &initial.root_directory);
        let active = initial.active_directory().unwrap();
        let writer = PrivateProfileWriter::acquire_selected(active).unwrap();
        assert!(hold().is_err());
        drop(writer);
        let guard = hold().unwrap();
        assert!(PrivateProfileWriter::acquire_selected(active).is_err());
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
