//! Provenance for one YAML copied from the retired service. The ordinary WPF importer
//! keeps its required-database check even if a pre-existing user YAML has the same bytes.
use super::Result;
use ifw_persistence::config_file::ConfigDirectory;
pub(super) use ifw_persistence::legacy_import::require_yaml_only_service_directory as require_yaml_only;
use safe_fs::{Directory, VerifiedFile};
use std::ffi::OsStr;

pub(super) struct ServiceSource {
    pub(super) directory: Directory,
    pub(super) file: VerifiedFile,
    #[cfg(windows)]
    pub(super) require_machine_acl: bool,
}

pub(super) struct Provenance {
    original: ServiceSource,
    copy: VerifiedFile,
    sha: [u8; 32],
}

impl ServiceSource {
    pub(super) fn check(&self) -> Result<()> {
        #[cfg(windows)]
        if self.require_machine_acl {
            self.file.require_machine_source_permissions()?;
        }
        require_yaml_only(&self.directory)
    }
}

impl Provenance {
    pub(super) fn check(&self, user: &ConfigDirectory, sha: [u8; 32]) -> Result<()> {
        self.original.check()?;
        if self.sha != sha
            || !self.original.file.is_current_single_link()?
            || !self.copy.is_current_single_link()?
            || user.directory().file_identity(OsStr::new("config.yaml"))? != self.copy.identity()
        {
            return Err(
                "The service configuration or its per-user copy changed during migration.".into(),
            );
        }
        Ok(())
    }
}

#[cfg(any(all(windows, target_arch = "x86_64"), test))]
pub(super) mod prepare {
    use super::*;
    use crate::{editor, legacy_import, profile};
    use ifw_persistence::config_yaml::MAX_FILE_BYTES;
    use safe_fs::Directory;
    use serde_json::json;
    use sha2::{Digest, Sha256};
    use std::{
        io::{Read, Seek},
        path::Path,
        time::{SystemTime, UNIX_EPOCH},
    };
    pub(in crate::legacy_import) const RECEIPT: &str = "service-copy.json";
    const CONFIG: &str = "config.yaml";

    pub(in crate::legacy_import) fn original_bytes(held: &VerifiedFile) -> Result<Vec<u8>> {
        let mut bytes = Vec::new();
        let mut reader = held.reader();
        reader.rewind()?;
        reader
            .take(MAX_FILE_BYTES as u64 + 1)
            .read_to_end(&mut bytes)?;
        if bytes.len() > MAX_FILE_BYTES || !held.is_current_single_link()? {
            return Err("The service configuration exceeds the supported size or changed.".into());
        }
        Ok(bytes)
    }

    /// The caller holds the machine original against writers and replacement throughout.
    pub(in crate::legacy_import) fn copy(
        root: &Directory,
        path: &Path,
        journal: &Directory,
        journal_path: &Path,
        original: ServiceSource,
        bytes: &[u8],
    ) -> Result<Option<Provenance>> {
        let sha: [u8; 32] = Sha256::digest(bytes).into();
        let config = OsStr::new(CONFIG);
        let existing = root.entry_present(config)?;
        let recorded = if journal.entry_present(OsStr::new(RECEIPT))? {
            Some(legacy_import::read_record(journal, RECEIPT)?)
        } else {
            None
        };
        if existing && recorded.is_none() {
            return Ok(None);
        }
        if !existing {
            require_yaml_only(root)?;
        }
        original.check()?;
        let nonce = if let Some(record) = &recorded {
            record["stage"]
                .as_u64()
                .ok_or("Invalid staged service configuration receipt.")?
        } else {
            u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos())?
        };
        let stage_name = format!("ifw-service-copy-{nonce}.yaml");
        if recorded.is_none() {
            // An unacknowledged, orphaned staging file never proves the origin of another file.
            profile::publish_new(root, &stage_name, bytes)?;
        }
        let held = root.open_single_link_file(if existing {
            config
        } else {
            OsStr::new(&stage_name)
        })?;
        let expected = json!({"version":1,"stage":nonce,"sourceIdentity":original.file.identity().to_bytes(),
            "userDirectory":root.directory_identity()?.to_bytes(),"copyIdentity":held.identity().to_bytes(),"sha256":editor::hex(sha)});
        if recorded.as_ref().is_some_and(|r| r != &expected) {
            return Err("The existing service copy receipt belongs to a different file.".into());
        }
        if original_bytes(&held)? != bytes {
            return Err("The per-user service copy does not match the retained original.".into());
        }
        if recorded.is_none() {
            profile::sync_directory(path, root)?;
            profile::publish_new(journal, RECEIPT, &serde_json::to_vec(&expected)?)?;
            profile::sync_directory(journal_path, journal)?;
        }
        if !existing {
            held.rename_private_noreplace(config)?;
            profile::sync_directory(path, root)?;
        }
        let user = root.open_single_link_file(config)?;
        if user.identity() != held.identity() || !original.file.is_current_single_link()? {
            return Err("The published service copy changed.".into());
        }
        Ok(Some(Provenance {
            original,
            copy: user,
            sha,
        }))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use safe_fs::Directory;
    use sha2::{Digest, Sha256};
    use std::{
        fs,
        path::PathBuf,
        time::{SystemTime, UNIX_EPOCH},
    };
    const BYTES: &[u8] = b"watch: {sources: [{path: fixture}]}\n";

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            let nonce = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();
            let root = std::env::temp_dir()
                .join(format!("ifw-service-copy-{}-{nonce}", std::process::id()));
            crate::profile::private_dir(&root).unwrap();
            let dir = Directory::open_root(&root).unwrap();
            for name in ["machine", "user", "receipt"] {
                dir.create_private_directory_new(OsStr::new(name)).unwrap();
            }
            fs::write(root.join("machine/config.yaml"), BYTES).unwrap();
            Self(root)
        }
        fn original(&self) -> ServiceSource {
            let machine = Directory::open_root(&self.0.join("machine")).unwrap();
            #[cfg(windows)]
            let file = machine
                .hold_read_only_file(OsStr::new("config.yaml"))
                .unwrap();
            #[cfg(unix)]
            let file = machine
                .open_single_link_file(OsStr::new("config.yaml"))
                .unwrap();
            ServiceSource {
                directory: machine,
                file,
                #[cfg(windows)]
                require_machine_acl: false,
            }
        }
        fn copy(&self) -> Result<Option<Provenance>> {
            let origin = self.original();
            let bytes = prepare::original_bytes(&origin.file)?;
            let user = self.0.join("user");
            let journal = self.0.join("receipt");
            prepare::copy(
                &Directory::open_root(&user)?,
                &user,
                &Directory::open_root(&journal)?,
                &journal,
                origin,
                &bytes,
            )
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }

    #[test]
    fn only_a_copy_published_from_the_held_original_can_authorize_a_yaml_only_service_import() {
        let f = Fixture::new();
        let dir = f.0.join("user");
        let user = ConfigDirectory::open(&dir).unwrap();
        let proof = f.copy().unwrap().unwrap();
        let sha = Sha256::digest(BYTES).into();
        proof.check(&user, sha).unwrap();
        assert!(proof.check(&user, [3; 32]).is_err());
        assert_eq!(fs::read(dir.join("config.yaml")).unwrap(), BYTES);
        assert!(!dir.join("sync-state.db").exists());
        drop(proof);
        let receipt = crate::legacy_import::read_record(
            &Directory::open_root(&f.0.join("receipt")).unwrap(),
            prepare::RECEIPT,
        )
        .unwrap();
        // Recreate loss of the acknowledgement just before the same-file rename.
        let staged = dir.join(format!("ifw-service-copy-{}.yaml", receipt["stage"]));
        fs::rename(dir.join("config.yaml"), &staged).unwrap();
        f.copy().unwrap().unwrap().check(&user, sha).unwrap();
        f.copy().unwrap().unwrap().check(&user, sha).unwrap();
        fs::rename(dir.join("config.yaml"), dir.join("previous.yaml")).unwrap();
        fs::write(dir.join("config.yaml"), BYTES).unwrap();
        assert!(f.copy().is_err());
        assert_eq!(fs::read(dir.join("previous.yaml")).unwrap(), BYTES);
    }

    #[test]
    fn refuses_database_state_in_program_data_before_copy_and_on_final_admission() {
        let f = Fixture::new();
        let db = f.0.join("machine/sync-state.db");
        fs::write(&db, b"preserve machine history").unwrap();
        assert!(f.copy().is_err());
        assert!(!f.0.join("user/config.yaml").exists());
        fs::remove_file(db).unwrap();
        let proof = f.copy().unwrap().unwrap();
        fs::write(f.0.join("machine/sync-state.db-journal"), b"recover me").unwrap();
        let user = ConfigDirectory::open(&f.0.join("user")).unwrap();
        assert!(proof.check(&user, Sha256::digest(BYTES).into()).is_err());
    }

    #[test]
    fn preserves_quarantined_history_and_unknown_companions_during_service_import() {
        let f = Fixture::new();
        let user = f.0.join("user");
        let machine = f.0.join("machine");
        for directory in [&machine, &user] {
            for name in ["SYNC-STATE.DB.CORRUPT-previous", "sync-state.db-mj0001"] {
                let previous = directory.join(name);
                fs::write(&previous, b"preserve for recovery").unwrap();
                assert!(f.copy().is_err());
                assert!(!user.join("config.yaml").exists());
                assert!(!f.0.join("receipt").join(prepare::RECEIPT).exists());
                assert_eq!(fs::read(&previous).unwrap(), b"preserve for recovery");
                fs::remove_file(previous).unwrap();
            }
        }
        let proof = f.copy().unwrap().unwrap();
        let selected = ConfigDirectory::open(&user).unwrap();
        let late = machine.join("sync-state.db.corrupt-old");
        fs::write(&late, b"older history").unwrap();
        assert!(
            proof
                .check(&selected, Sha256::digest(BYTES).into())
                .is_err()
        );
        assert_eq!(fs::read(&late).unwrap(), b"older history");
        assert_eq!(fs::read(user.join("config.yaml")).unwrap(), BYTES);
    }

    #[test]
    fn preserves_an_existing_user_yaml_even_when_it_matches_and_refuses_orphan_database_state() {
        let f = Fixture::new();
        let dir = f.0.join("user");
        let file = dir.join("config.yaml");
        for contents in [BYTES, b"an independent user configuration"] {
            fs::write(&file, contents).unwrap();
            assert!(f.copy().unwrap().is_none());
            assert_eq!(fs::read(&file).unwrap(), contents);
            assert!(!f.0.join("receipt").join(prepare::RECEIPT).exists());
        }
        fs::remove_file(file).unwrap();
        let wal = dir.join("sync-state.db-wal");
        fs::write(&wal, b"retain this state").unwrap();
        assert!(f.copy().is_err());
        assert!(!dir.join("config.yaml").exists());
        assert_eq!(fs::read(wal).unwrap(), b"retain this state");
    }
}
