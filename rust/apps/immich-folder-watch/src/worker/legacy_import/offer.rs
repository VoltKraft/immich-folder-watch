//! Read-only discovery for a foreground desktop. Confirmation reopens the same donor and destination.
use super::*;
use sha2::{Digest, Sha256};

const BASE_NAME: &str = "immich-folder-watch-imported";
const MAX_SUGGESTIONS: usize = 1024;

pub(super) fn suggested_name(name: &str) -> bool {
    name == BASE_NAME
        || name
            .strip_prefix(BASE_NAME)
            .and_then(|s| s.strip_prefix('-'))
            .and_then(|s| s.parse::<usize>().ok())
            .is_some_and(|n| (2..=MAX_SUGGESTIONS).contains(&n))
}

fn available_destination(default: &Path, retained: &[PathBuf]) -> Result<PathBuf> {
    let parent = default.parent().ok_or("Missing user data directory.")?;
    'candidate: for number in 1..=MAX_SUGGESTIONS {
        let name = if number == 1 {
            BASE_NAME.to_owned()
        } else {
            format!("{BASE_NAME}-{number}")
        };
        let path = parent.join(name);
        match std::fs::symlink_metadata(&path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                // An offline generation still owns its name. Offering it would
                // always fail the disjointness check on confirmation.
                for previous in retained {
                    if shipping::same_spelling(previous, &path)? {
                        continue 'candidate;
                    }
                }
                return Ok(path);
            }
            Err(error) => return Err(error.into()),
            Ok(_) => {}
        }
    }
    Err("Choose a separate destination with the import-legacy command.".into())
}

pub(super) struct ConfirmedParent {
    ancestor: Directory,
    missing: PathBuf,
}

impl ConfirmedParent {
    fn capture(destination: &Path) -> Result<Self> {
        let parent = destination.parent().ok_or("Missing destination parent.")?;
        let (existing, suffix) = profile::resolve_source(parent)?;
        Ok(Self {
            ancestor: Directory::open_root(&existing)?,
            missing: suffix.to_owned(),
        })
    }

    pub(super) fn open(&self, parent: &Path) -> Result<ConfigDirectory> {
        let mut path = parent
            .ancestors()
            .nth(self.missing.components().count())
            .ok_or("Missing destination ancestor.")?
            .to_owned();
        #[cfg(target_os = "linux")]
        linux::trusted_directory(&path)?;
        let mut dir = self.ancestor.clone();
        for name in self.missing.iter() {
            if !dir.same_directory(&Directory::open_root(&path)?)? {
                return Err("The confirmed destination parent changed.".into());
            }
            dir = dir.ensure_directory(name)?;
            path.push(name);
        }
        let current = ConfigDirectory::open(parent)?;
        if !current.directory().same_directory(&dir)? {
            return Err("The confirmed destination parent changed.".into());
        }
        Ok(current)
    }
}

fn binding(
    source: &ConfigDirectory,
    destination: &Path,
    donor: &LegacyImport<'_>,
    parent: &ConfirmedParent,
    claim: Option<&Value>,
) -> Result<String> {
    let generation = json!([
        "IFW desktop import offer v1",
        source.logical_path(),
        donor.settings().original_sha256(),
        donor.source_generation()?,
        destination,
        parent.ancestor.directory_identity()?.to_bytes(),
        parent.missing,
        claim
    ]);
    Ok(editor::hex(
        Sha256::digest(serde_json::to_vec(&generation)?).into(),
    ))
}

/// Keep a normal pending-selection error when the named staging directory or its receipt is gone.
fn staged_destination(claim: &Value, shipping: &Path) -> Result<Option<(PathBuf, Directory)>> {
    if claim["version"] != 1 || claim["source"] != json!(shipping) {
        return Ok(None);
    }
    let Some(destination) = claim["destination"]
        .as_str()
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
    else {
        return Ok(None);
    };
    #[cfg(target_os = "linux")]
    linux::trusted_directory(&registry()?)?;
    let parent = ConfigDirectory::open(destination.parent().ok_or("Missing destination parent.")?)?;
    let name = destination.file_name().ok_or("Missing destination name.")?;
    if parent.directory().entry_present(name)? {
        return Ok(None);
    }
    let stage = super::stage_name(claim)?;
    if !parent.directory().entry_present(stage)? {
        return Ok(None);
    }
    let held = parent.directory().open_directory(stage)?;
    Ok(Some((destination, held)))
}

/// A reservation made before the registry link became durable is part of consent.
fn consent_claim(claim: Option<&Value>, pending: Option<&Value>, preserve: bool) -> Option<Value> {
    let confirmed = match pending {
        Some(next) => Some(json!({"current":claim, "pendingSuccessor":next})),
        None => claim.cloned(),
    };
    if preserve {
        // A disappearing SQLite sidecar can restore the donor's original
        // generation. A prior approval to finish must never mean "keep".
        Some(json!({"preserveInterruptedImport":confirmed}))
    } else {
        confirmed
    }
}

// A restored active directory may predate the retirement fence.
// Check sibling receipts on discovery and again at both confirmation points.
// A stage can veto a fresh transfer but cannot authorize a resume.
fn check_fresh_successor(record: &Value, destination: &Path) -> Result<()> {
    successor::check_unavailable_fence(record, ImportUse::Successor(destination))
}

pub(in crate::legacy_import) fn verify(
    expected: &str,
    source: &ConfigDirectory,
    destination: &Path,
    donor: &LegacyImport<'_>,
    claim: Option<&Value>,
    preserve: bool,
) -> Result<ConfirmedParent> {
    let parent = ConfirmedParent::capture(destination)?;
    let pending = match claim {
        Some(record) if record["destination"] != json!(destination) => {
            let pending =
                successor::Previous::open(record, source.logical_path())?.pending_switch()?;
            if pending.is_none() {
                check_fresh_successor(record, destination)?;
            }
            pending
        }
        None => {
            check_unregistered_stage(ImportUse::Successor(destination))?;
            None
        }
        _ => None,
    };
    let confirmed = consent_claim(claim, pending.as_ref(), preserve);
    if binding(source, destination, donor, &parent, confirmed.as_ref())? != expected {
        return Err(
            "The import source or destination changed. Review the current paths before importing."
                .into(),
        );
    }
    Ok(parent)
}

enum ImportRoute {
    Ordinary,
    #[cfg(target_os = "linux")]
    PortableRequired,
    #[cfg(all(target_os = "linux", target_arch = "x86_64"))]
    PreparedFlatpak,
}

/// Discovery has no side effects; confirmation reopens and guards the same donor.
fn inspect_offer_source(source: &ConfigDirectory) -> Result<(LegacyImport<'_>, ImportRoute)> {
    #[cfg(target_os = "linux")]
    if linux::inside_flatpak()? {
        #[cfg(target_arch = "x86_64")]
        if crate::flatpak_profile::ready(source.directory())? {
            return Ok((
                LegacyImport::open_parked_flatpak(source, profile::TEXT)?,
                ImportRoute::PreparedFlatpak,
            ));
        }
        return Ok((
            LegacyImport::open(source, profile::TEXT)?,
            ImportRoute::PortableRequired,
        ));
    }
    Ok((
        LegacyImport::open(source, profile::TEXT)?,
        ImportRoute::Ordinary,
    ))
}

pub(crate) fn discover() -> Result<Option<Value>> {
    let shipping = shipping::installed_package_profile()?;
    let default = profile::default_path()?;
    let claim = registered()?;
    match std::fs::symlink_metadata(&shipping) {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
        value => {
            value?;
        }
    }
    let source = ConfigDirectory::open(&shipping)?;
    let config = OsStr::new("config.yaml");
    if !source.directory().entry_present(config)? {
        return Ok(None);
    }
    #[cfg(target_os = "linux")]
    linux::trusted_directory(&shipping)?;
    let (mut donor, route) = inspect_offer_source(&source).map_err(|_| {
        format!("Could not read the .NET profile at {}. Quit the old application and check its settings and database before trying again.", source.logical_path().display())
    })?;
    let mut previous = None;
    let mut pending = None;
    let mut staged = None;
    if let Some(record) = &claim {
        staged = staged_destination(record, &shipping)?;
        if staged.is_some() {
            previous = record.get("previousDestination").cloned();
        } else {
            // An ordinary launch must be able to recover an interrupted Save
            // under the writer lock before the settings are readable again.
            let former = successor::Previous::identify(record, &shipping)?;
            if former.ordinary_reopen(&donor)? {
                return Ok(None);
            }
            former.require_ready()?;
            previous = Some(record["destination"].clone());
            pending = former.pending_switch()?;
            if let Some(next) = &pending {
                staged = Some(staged_destination(next, &shipping)?.ok_or(
                    "Restore the prepared successor and its unoccupied destination before switching.",
                )?);
            }
        }
    }
    let resume = staged.is_some();
    let mut preserve_only = false;
    let destination = match staged {
        Some((path, held)) => {
            let record = pending.as_ref().or(claim.as_ref()).expect("staged import");
            preserve_only = super::preserve_only(record, &source, &donor)?;
            super::require_stage(
                &held,
                &path.with_file_name(super::stage_name(record)?),
                record,
                &mut donor,
            )?;
            path
        }
        None => {
            let retained = claim
                .as_ref()
                .map(successor::retained)
                .transpose()?
                .unwrap_or_default();
            let destination = available_destination(&default, &retained)?;
            if let Some(record) = &claim {
                check_fresh_successor(record, &destination)?;
            } else {
                check_unregistered_stage(ImportUse::Successor(&destination))?;
            }
            destination
        }
    };
    let confirmed = consent_claim(claim.as_ref(), pending.as_ref(), preserve_only);
    let token = binding(
        &source,
        &destination,
        &donor,
        &ConfirmedParent::capture(&destination)?,
        confirmed.as_ref(),
    )?;
    let (path, selection) = match &claim {
        Some(record) => (&destination, crate::selection::import_token(record)?),
        None => (&default, "default".to_owned()),
    };
    let mut result = json!({"path":path, "selection":selection, "importOffer":{
        "source":shipping, "destination":destination, "token":token, "resume":resume
    }});
    match route {
        ImportRoute::Ordinary => (),
        #[cfg(target_os = "linux")]
        ImportRoute::PortableRequired => result["importOffer"]["requiresPortable"] = json!(true),
        #[cfg(all(target_os = "linux", target_arch = "x86_64"))]
        ImportRoute::PreparedFlatpak => result["importOffer"]["preparedFlatpak"] = json!(true),
    }
    if let Some(previous) = previous {
        result["importOffer"]["previousDestination"] = previous;
    } else if preserve_only {
        result["importOffer"]["preserveFirst"] = json!(true);
    }
    if preserve_only {
        result["importOffer"]["preserveOnly"] = json!(true);
    }
    Ok(Some(result))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn consent_binds_the_displayed_destination_and_the_original_donor_generation() {
        let home = std::env::temp_dir().join(format!("ifw-offer-{}", std::process::id()));
        fs::create_dir(&home).unwrap();
        let data = home.join("data");
        let source = ConfigDirectory::open(&home).unwrap();
        fs::write(home.join("config.yaml"), "logging: {target: file}\n").unwrap();
        let db_path = home.join("sync-state.db");
        fs::write(&db_path, b"before").unwrap();
        let default = data.join("immich-folder-watch-prototype");
        let offered = available_destination(&default, &[]).unwrap();
        assert_eq!(offered, data.join(BASE_NAME));
        let retained = [offered.clone(), data.join(format!("{BASE_NAME}-2"))];
        assert_eq!(
            available_destination(&default, &retained).unwrap(),
            data.join(format!("{BASE_NAME}-3"))
        );
        let current = || {
            let donor = LegacyImport::open(&source, profile::TEXT).unwrap();
            binding(
                &source,
                &offered,
                &donor,
                &ConfirmedParent::capture(&offered).unwrap(),
                None,
            )
            .unwrap()
        };
        let original = current();
        assert_eq!(current(), original);
        assert!(!data.exists());
        fs::write(&db_path, b"new generation").unwrap();
        assert_ne!(current(), original);
        let before_parent = current();
        fs::create_dir(&data).unwrap();
        assert_ne!(current(), before_parent);
        fs::write(&offered, b"preserve occupant").unwrap();
        assert_eq!(
            available_destination(&default, &[]).unwrap(),
            data.join(format!("{BASE_NAME}-2"))
        );
        assert_eq!(fs::read(&offered).unwrap(), b"preserve occupant");
        drop(source);
        fs::remove_dir_all(&home).unwrap();
    }
}
