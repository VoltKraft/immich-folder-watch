//! Explicit, one-time migration for the signed-in user of the retired Windows service.
use super::{
    ImportOrigin, Result, editor, import_checked, offer, profile, registered,
    service_copy::prepare, service_windows as machine, windows,
};
use ifw_persistence::config_file::PrivateProfileWriter;
use safe_fs::Directory;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    io::{self, Read},
    path::{Path, PathBuf},
};

const JOURNAL: &str = "immich-folder-watch-service-migration";
mod completion;
use completion::{AFTER_DEFAULT, Completion, DONE};

fn child(parent: &Directory, name: &OsStr) -> io::Result<Option<Directory>> {
    if parent.entry_present(name)? {
        parent.open_directory(name).map(Some)
    } else {
        Ok(None)
    }
}

fn selected() -> Result<Value> {
    crate::selection::Selection::resolve(None, None, true)?.description()
}

// The worker holds its private writer lock until the desktop confirms a verified
// shortcut write. If the editor exits, EOF leaves this step available on retry.
fn enable_login(
    journal: &Directory,
    journal_path: &Path,
    expected: Option<&Value>,
    completion: &Completion,
) -> Result<()> {
    // Use the ordinary import election too, since the user can launch an independent
    // foreground handover while this one-time installer operation is in progress.
    let registry = super::registry()?;
    let parent =
        Directory::open_machine_directory(registry.parent().ok_or("Missing registry parent")?)?;
    parent.ensure_private_directory(registry.file_name().ok_or("Missing registry name")?)?;
    let election = PrivateProfileWriter::acquire(&registry)?;
    if registered()?.as_ref() != expected || expected.is_some_and(|r| r["serviceMigration"] != true)
    {
        return Err("The selected import changed before login registration.".into());
    }
    let choice = selected()?;
    completion.check_choice(&choice)?;
    if read_optional(journal, completion.slot)? != completion.record {
        return Err("The service migration receipt changed before login registration.".into());
    }
    crate::emit(json!({"enable":choice}))?;
    let mut response = [0; 3];
    io::stdin().read_exact(&mut response)?;
    if response != *b"OK\n" || selected()? != choice {
        return Err("The editor could not confirm login for the selected profile.".into());
    }
    election.check_current()?;
    if completion.record.is_some() {
        if super::read_record(journal, completion.slot)? != choice {
            return Err(
                "The completed service migration changed during login registration.".into(),
            );
        }
    } else {
        profile::publish_new(journal, completion.slot, &serde_json::to_vec(&choice)?)?;
    }
    profile::sync_directory(journal_path, journal)
}

fn read_optional(journal: &Directory, name: &str) -> Result<Option<Value>> {
    journal
        .entry_present(OsStr::new(name))?
        .then(|| super::read_record(journal, name))
        .transpose()
}

pub(crate) fn run(mode: crate::ServiceMigration) -> Result<()> {
    let sid = safe_fs::windows_login_user_sid()?;
    let installed = machine::successor_installed()?;
    // Refuse a different portable worker beside an installed successor before
    // touching either user configuration, not just at final import admission.
    let _image = installed
        .then(windows::installed::hold_worker)
        .transpose()?;
    let default = profile::default_path()?;
    let local = safe_fs::windows_local_data_directory()?;
    let local_dir = Directory::open_machine_directory(&local)?;
    let parent = default.parent().ok_or("Missing default profile parent.")?;
    if !local_dir.same_directory(&Directory::open_machine_directory(parent)?)? {
        return Err("The default profile is outside the current account's LocalAppData.".into());
    }
    // Take the account-wide reservation before reading the registration or the
    // completion receipts. A child worker owns this handle through acknowledgement
    // even if the desktop that launched it disappears.
    let reservation = if matches!(mode, crate::ServiceMigration::Import { .. }) {
        let directory = crate::service_default::directory(&local_dir)?;
        match directory.try_lock_private_file(OsStr::new(crate::service_default::DEFAULT_LOCK)) {
            Ok(lock) => Some(lock),
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => None,
            Err(error) => return Err(error.into()),
        }
    } else {
        None
    };
    let mode = if reservation.is_some() {
        mode
    } else {
        crate::ServiceMigration::RepairOnly
    };
    let ignore = || crate::emit(json!({"enable":null}));
    if !local_dir.entry_present(OsStr::new(JOURNAL))? {
        match registered()? {
            Some(record) if record["serviceMigration"] != true => return ignore(),
            None => {
                // There is no prior import or default receipt to repair.
                mode.unused_default_for_import()?;
            }
            _ => (),
        }
    }
    let journal_path = local.join(JOURNAL);
    let journal = local_dir.ensure_private_directory(OsStr::new(JOURNAL))?;
    let _lock = journal.try_lock_private_file(OsStr::new("migration.lock"))?;
    profile::sync_directory(&local, &local_dir)?;
    let completion = Completion::from_receipts(
        read_optional(&journal, DONE)?,
        read_optional(&journal, AFTER_DEFAULT)?,
        &default,
    )?;
    let claim = registered()?;
    if let Some(record) = &claim {
        if record["serviceMigration"] != true {
            if completion.record.is_some() {
                return Err(
                    "The completed service migration belongs to a different profile.".into(),
                );
            }
            return ignore();
        }
        let path = Path::new(
            record["destination"]
                .as_str()
                .ok_or("Missing registered import destination.")?,
        );
        match std::fs::symlink_metadata(path) {
            Ok(_) => {
                if completion.record.is_none() {
                    mode.unused_default_for_import()?;
                }
                return enable_login(&journal, &journal_path, Some(record), &completion);
            }
            Err(e) if e.kind() == io::ErrorKind::NotFound => (),
            Err(e) => return Err(e.into()),
        }
    }
    if completion.record.is_some() {
        return Err(
            "Restore the registered service import before repairing its login shortcut.".into(),
        );
    }
    let product = OsStr::new("Immich Folder Watch");
    let user_path = local.join(product);
    let common_path = safe_fs::windows_common_data_directory()?;
    let common = Directory::open_machine_directory(&common_path)?;
    let service = child(&common, product)?;
    let mut user = child(&local_dir, product)?;
    let config = OsStr::new("config.yaml");
    let user_has = |name: &OsStr| {
        user.as_ref()
            .map(|dir| dir.entry_present(name))
            .transpose()
            .map(Option::unwrap_or_default)
    };
    let existing = user_has(config)?;
    let has_db = user_has(OsStr::new("sync-state.db"))?;
    let witnessed = journal.entry_present(OsStr::new(prepare::RECEIPT))?;
    let service_has = service
        .as_ref()
        .map(|directory| directory.entry_present(config))
        .transpose()?
        .unwrap_or(false);
    if completion.slot == AFTER_DEFAULT
        && claim.is_none()
        && !existing
        && !service_has
        && !witnessed
        && !(installed && machine::expects_service_copy()?)
    {
        for directory in [service.as_ref(), user.as_ref()].into_iter().flatten() {
            super::service_copy::require_yaml_only(directory)?;
        }
        return ignore();
    }
    // Keep an accidentally opened blank profile at its original path. Both its
    // idle desktop and its original files must stay reserved through the import.
    let unused_default = mode.unused_default_for_import()?;
    let default_name = default.file_name().ok_or("Missing default profile name.")?;
    let unused = if claim.is_none() && local_dir.entry_present(default_name)? {
        if unused_default != Some(default.as_path()) || !service_has || (existing && !witnessed) {
            return Err("The independent Rust profile is already present. To import the service settings after an unused first launch, turn off startup for that profile, quit the editor and run the migration again. For an existing WPF profile, open the editor to review its import.".into());
        }
        let held = profile::unused::UnusedProfile::hold(
            &default,
            &local_dir.open_directory(default_name)?,
        )?;
        // The frontend can inspect the Windows login shortcut. Check it again
        // now that another session cannot open the default and enable startup.
        crate::emit(json!({"confirmUnusedDefault":default}))?;
        let mut reply = [0; 3];
        io::stdin().read_exact(&mut reply)?;
        if reply != *b"OK\n" {
            return Err("The independent Rust profile's login setting changed.".into());
        }
        Some(held)
    } else {
        None
    };
    let mut proof = None;
    let mut _retained_recovery = None;
    if (!existing || (witnessed && !has_db))
        && let Some(origin) = &service
        && origin.entry_present(config)?
    {
        let original = super::service_copy::ServiceSource {
            directory: origin.clone(),
            file: if installed {
                origin.hold_read_only_file(config)?
            } else {
                origin.hold_machine_source_file(&common_path.join(product), config)?
            },
            require_machine_acl: !installed,
        };
        original.check()?;
        let bytes = prepare::original_bytes(&original.file)?;
        if installed {
            machine::check_receipt(
                &sid,
                &original.file,
                &editor::hex(Sha256::digest(&bytes).into()),
            )?;
            let saved = local_dir
                .open_directory(OsStr::new("IFW Service 1.6.3 Recovery"))?
                .hold_read_only_file(config)?;
            if saved.identity() == original.file.identity()
                || prepare::original_bytes(&saved)? != bytes
            {
                return Err("The independent user recovery copy does not match the retained service configuration.".into());
            }
            _retained_recovery = Some(saved);
        }
        if user.is_none() {
            user = Some(local_dir.create_private_directory_new(product)?);
        }
        proof = prepare::copy(
            user.as_ref().expect("selected user directory"),
            &user_path,
            &journal,
            &journal_path,
            original,
            &bytes,
        )?;
    }
    if !existing && proof.is_none() {
        for directory in [service.as_ref(), user.as_ref()].into_iter().flatten() {
            super::service_copy::require_yaml_only(directory)?;
        }
        if witnessed || claim.is_some() || (installed && machine::expects_service_copy()?) {
            return Err(
                "Restore the missing user configuration before migrating the profile.".into(),
            );
        }
        return enable_login(&journal, &journal_path, None, &completion);
    }
    if machine::successor_installed()? != installed {
        return Err("The installed application changed. Retry the service migration.".into());
    }
    let proposal =
        offer::discover()?.ok_or("The user profile cannot be imported in its present state.")?;
    let item = &proposal["importOffer"];
    let destination = PathBuf::from(
        item["destination"]
            .as_str()
            .ok_or("Missing destination in the import offer.")?,
    );
    let token = item["token"]
        .as_str()
        .ok_or("Missing import offer identity.")?;
    if item.get("previousDestination").is_some() {
        return Err("Use the desktop to review the existing handover.".into());
    }
    let imported = import_checked(
        &user_path,
        &destination,
        Some(token),
        ImportOrigin::Service {
            proof: proof.as_ref(),
            check_default: &|| profile::unused::check_before_selection(&default, unused.as_ref()),
        },
    )?;
    enable_login(
        &journal,
        &journal_path,
        Some(&imported["importedProfile"]),
        &completion,
    )
}
