//! Export a selected sealed generation while the original active profile is idle.
#[cfg(target_os = "linux")]
mod mounts;

use crate::{
    Result, editor,
    profile::{self, Profile},
};
use ifw_persistence::{
    config_file::{ActiveConfigFile, ConfigDirectory, PrivateProfileWriter},
    config_yaml::DecodedConfig,
    recovery::ProfileRestore,
};
use serde_json::{Value, json};
use std::{ffi::OsStr, path::Path};

pub(super) fn restore_copy(path: &Path, sequence: u64) -> Result<Value> {
    let path = std::path::absolute(path)?;
    let root = ConfigDirectory::open(&path)?;
    let profile = Profile::open_existing(&root)?;
    let active = ConfigDirectory::open(&profile.live)?;
    let writer = PrivateProfileWriter::acquire_selected(&active)?;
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
    let selected = ProfileRestore::select(
        &path,
        root.directory(),
        &profile.backup_directory,
        sequence,
        profile.id,
    )?;
    let donor = profile
        .backup_directory
        .open_directory(OsStr::new(&format!("ifw-backup-{sequence:016x}")))?;
    let (mut live_file, current) = ActiveConfigFile::open(writer.directory(), profile::TEXT)?;
    let (mut donor_file, original) = ActiveConfigFile::open(&donor, profile::TEXT)?;
    let expected_config = original.original_sha256();
    if expected_config != selected.config_sha256() {
        return Err("the selected recovery configuration changed".into());
    }
    for settings in [current, original] {
        check_destinations(&profile, settings)?;
    }
    live_file.recheck_original()?;
    donor_file.recheck_original()?;
    check()?;
    let (directory, record) = selected.export(expected_config)?;
    live_file.recheck_original()?;
    check()?;
    Ok(json!({"restoredCopy": {
        "sequence": record.sequence.to_string(), "profileId": editor::hex(record.profile_id),
        "configSha256": editor::hex(record.config.sha256), "databaseSha256": editor::hex(record.snapshot.sha256),
        "directory": directory
    }}))
}

fn check_destinations(profile: &Profile, document: DecodedConfig) -> Result<()> {
    let draft = document.into_editable()?.runtime_settings(&profile.live)?;
    profile.check_sources(&draft)?;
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
            .map(|s| Path::new(&s.path));
        mounts::require_separate_media(profile_root, sources)?;
    }
    Ok(())
}
