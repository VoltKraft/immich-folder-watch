//! Select an existing import before desktop election and bind each later operation to it.
use super::{
    Result, editor, legacy_import,
    profile::{self, Profile},
};
use ifw_persistence::config_file::ConfigDirectory;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::path::{Path, PathBuf};

pub(super) struct Selection {
    path: PathBuf,
    token: Option<String>,
    imported: Option<Profile>,
}

pub(super) fn import_token(record: &Value) -> Result<String> {
    Ok(editor::hex(
        Sha256::digest(serde_json::to_vec(record)?).into(),
    ))
}

impl Selection {
    #[cfg(all(windows, target_arch = "x86_64"))]
    pub fn path(&self) -> &Path {
        &self.path
    }

    fn ordinary(path: PathBuf, token: Option<&str>) -> Self {
        Self {
            path,
            token: token.map(str::to_owned),
            imported: None,
        }
    }

    /// An independent explicit profile remains available when the registry needs repair.
    /// A named destination in a readable claim must pass ordinary import admission.
    pub fn resolve(
        explicit: Option<&Path>,
        expected: Option<&str>,
        scheduled: bool,
    ) -> Result<Self> {
        let explicit = explicit.map(std::path::absolute).transpose()?;
        let registered = match (legacy_import::registered(), &explicit) {
            (Ok(None), _) => {
                use legacy_import::ImportUse;
                match &explicit {
                    Some(path) if expected.is_none() => {
                        legacy_import::check_unregistered_stage(ImportUse::Directory(path))?;
                    }
                    _ => legacy_import::check_unregistered_stage(ImportUse::Default(
                        &profile::default_path()?,
                    ))?,
                }
                None
            }
            (Ok(record), _) => record,
            (Err(_), Some(path))
                if expected.is_none() && (!scheduled || Profile::is_existing_ordinary(path)) =>
            {
                profile::shipping::require_outside(
                    path,
                    &legacy_import::disconnected_import_paths(
                        legacy_import::ImportUse::Directory(path),
                    )?,
                )?;
                None
            }
            (Err(error), _) => return Err(error),
        };
        let destination = registered
            .as_ref()
            .and_then(|record| record["destination"].as_str())
            .map(Path::new);
        if registered.is_some()
            && destination.is_none()
            && scheduled
            && explicit
                .as_ref()
                .is_some_and(|path| !Profile::is_existing_ordinary(path))
        {
            return Err("The registered import has no destination. Repair its receipt before starting this profile at login.".into());
        }
        if let (Some(path), Some(record)) = (&explicit, &registered) {
            let former = legacy_import::retained_destinations(record)?;
            if profile::shipping::require_outside(path, &former).is_err() {
                return Err("This location is reserved for an earlier import. Launch the desktop normally to open the current copy.".into());
            }
        }
        if let Some(path) = &explicit
            && expected.is_none()
            && !destination
                .map(|dest| profile::shipping::same_spelling(dest, path))
                .transpose()?
                .unwrap_or(false)
        {
            // An unpublished import still owns its destination. Creating an
            // ordinary child would occupy it and prevent the staged rename.
            if let Some(record) = &registered {
                profile::shipping::require_outside(
                    path,
                    &legacy_import::current_import_paths(
                        record,
                        legacy_import::ImportUse::Directory(path),
                    )?,
                )?;
            }
            return Ok(Self::ordinary(path.clone(), None));
        }
        let selected = match registered {
            None => Self::ordinary(profile::default_path()?, Some("default")),
            Some(record) => {
                let path = PathBuf::from(
                    record["destination"]
                        .as_str()
                        .ok_or("The registered import has no destination.")?,
                );
                if !path.is_absolute() {
                    return Err("The registered import has no absolute destination.".into());
                }
                let token = import_token(&record)?;
                if expected.is_some_and(|earlier| earlier != token) {
                    return Err("The registered import changed. Reopen the desktop to select the current profile.".into());
                }
                if expected.is_some() && explicit.as_ref() != Some(&path) {
                    return Err(
                        "The bound profile path does not match the registered import.".into(),
                    );
                }
                let imported = legacy_import::open_registered(&path, &record)?;
                Self {
                    path,
                    token: Some(token),
                    imported: Some(imported),
                }
            }
        };
        if expected.is_some()
            && (expected != selected.token.as_deref() || explicit.as_ref() != Some(&selected.path))
        {
            return Err(
                "The selected profile changed. Reopen the desktop to select the current profile."
                    .into(),
            );
        }
        Ok(selected)
    }

    pub fn description(&self) -> Result<Value> {
        Ok(
            json!({"path":self.path.to_str().ok_or("The profile path is not valid Unicode.")?, "selection":self.token}),
        )
    }

    pub fn open(self, existing_only: bool) -> Result<Profile> {
        match self.imported {
            Some(profile) => Ok(profile),
            None if existing_only => {
                Profile::open_existing(&ConfigDirectory::open(&self.path)?, None)
            }
            None => Profile::open(&self.path),
        }
    }
}
