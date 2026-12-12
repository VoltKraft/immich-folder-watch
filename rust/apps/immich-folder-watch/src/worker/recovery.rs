//! Export a selected sealed generation while the original active profile is idle.
#[cfg(target_os = "linux")]
pub(super) mod mounts;

use crate::{
    Result, editor,
    profile::{self, Profile},
};
use ifw_persistence::{
    config_file::{ActiveConfigFile, PrivateProfileWriter},
    config_yaml::{DecodedConfig, RuntimeConfig},
    recovery::{ProfileRestore, VerifiedGeneration},
};
use immich_folder_watch::storage_session::{QuiescedStorage, UtcTicks};
use serde_json::{Value, json};
use std::{ffi::OsStr, path::PathBuf};

pub(super) fn restore_copy(profile: &Profile, sequence: u64) -> Result<Value> {
    let active = profile.active_directory()?;
    let writer = PrivateProfileWriter::acquire_selected(active)?;
    let check = || -> Result<()> {
        profile.check_writer(&writer)?;
        if editor::transaction::pending(writer.directory())? {
            return Err(
                "Inspect the interrupted settings save before exporting a recovery copy.".into(),
            );
        }
        Ok(())
    };
    check()?;
    let mut live_file = None;
    let current_status = if writer
        .directory()
        .entry_present(OsStr::new("config.yaml"))?
    {
        let (held, current) = ActiveConfigFile::inspect(writer.directory(), profile::TEXT)?;
        live_file = Some(held);
        match current {
            Ok(document) if !document.had_decoding_errors() => {
                check_document(profile, document)?;
                "readable"
            }
            // These bytes cannot start the ordinary watcher. Retain the
            // original file and check its identity and digest again after export.
            _ => "undecodable",
        }
    } else {
        "missing"
    };
    let mut check_live = || -> Result<()> {
        if let Some(file) = &mut live_file {
            file.recheck_original()?;
        } else if writer
            .directory()
            .entry_present(OsStr::new("config.yaml"))?
        {
            return Err("the active configuration appeared during recovery".into());
        }
        Ok(())
    };
    let (directory, record) = copy_generation(profile, sequence, || {
        check_live()?;
        check()
    })?;
    Ok(json!({"restoredCopy": {
        "sequence": record.sequence.to_string(), "profileId": editor::hex(record.profile_id),
        "configSha256": editor::hex(record.config.sha256), "databaseSha256": editor::hex(record.snapshot.sha256),
        "directory": directory, "liveSettings": current_status
    }}))
}

/// Keep the final scan's writer throughout selection, copying and readback.
pub(super) fn export_for_dotnet(
    profile: &Profile,
    drained: &QuiescedStorage,
    config: &mut ActiveConfigFile,
    sealed: &VerifiedGeneration,
    last: Option<UtcTicks>,
) -> Result<Value> {
    let (directory, restored) = copy_generation(profile, sealed.sequence, || {
        let active = profile.active_directory()?;
        drained.check_editor(active, config)?;
        config.recheck_original()?;
        if editor::transaction::pending(active.directory())? {
            return Err("Settings changed while preparing the .NET copy.".into());
        }
        if profile.config_base != profile.live {
            crate::legacy_import::require_current(&profile.root_directory)?;
        }
        Ok(())
    })?;
    if restored != *sealed {
        return Err("The recovered files differ from the final scan checkpoint.".into());
    }
    Ok(json!({"dotnetExport": {
        "sequence": restored.sequence.to_string(),
        "configSha256": editor::hex(restored.config.sha256),
        "databaseSha256": editor::hex(restored.snapshot.sha256),
        "directory": directory.to_str().ok_or("The profile path is not valid Unicode.")?,
        "lastSuccessfulSync": last.map(UtcTicks::format_sql)
    }}))
}

fn copy_generation(
    profile: &Profile,
    sequence: u64,
    mut check: impl FnMut() -> Result<()>,
) -> Result<(PathBuf, VerifiedGeneration)> {
    check()?;
    let path = profile.live.parent().ok_or("Missing profile root")?;
    let selected = ProfileRestore::select(
        path,
        &profile.root_directory,
        &profile.backup_directory,
        sequence,
        profile.id,
    )?;
    let donor = profile
        .backup_directory
        .open_directory(OsStr::new(&format!("ifw-backup-{sequence:016x}")))?;
    let (mut donor_file, original) = ActiveConfigFile::open(&donor, profile::TEXT)?;
    let expected_config = original.original_sha256();
    if expected_config != selected.config_sha256() {
        return Err("the selected recovery configuration changed".into());
    }
    check_document(profile, original)?;
    donor_file.recheck_original()?;
    check()?;
    let (directory, record) = selected.export(expected_config)?;
    check()?;
    Ok((directory, record))
}

fn check_document(profile: &Profile, document: DecodedConfig) -> Result<()> {
    let draft = document
        .into_editable()?
        .runtime_settings(&profile.config_base)?;
    check_destinations(profile, &draft)
}

pub(super) fn check_destinations(profile: &Profile, draft: &RuntimeConfig) -> Result<()> {
    profile.check_sources(draft)?;
    #[cfg(target_os = "linux")]
    {
        let profile_root = profile
            .live
            .parent()
            .ok_or("no prototype profile directory")?;
        let sources = draft
            .settings()
            .watch
            .sources
            .iter()
            .map(|s| std::path::Path::new(&s.path));
        mounts::require_separate_media(profile_root, sources)?;
    }
    Ok(())
}
