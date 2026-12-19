//! Inspect an explicitly selected .NET profile without opening SQLite or starting a worker.
use super::{Result, profile::TEXT};
use ifw_persistence::config_file::{ActiveConfigFile, ConfigDirectory};
use safe_fs::Directory;
use serde_json::{Value, json};
use std::{ffi::OsStr, path::Path};

fn occupied_names(directory: &Directory) -> Result<Vec<&'static str>> {
    let mut names = Vec::new();
    for name in [
        "config.yaml",
        "sync-state.db",
        "sync-state.db-wal",
        "sync-state.db-shm",
        "sync-state.db-journal",
    ] {
        if directory.entry_present(OsStr::new(name))? {
            names.push(name);
        }
    }
    Ok(names)
}

pub(super) fn inspect(path: &Path) -> Result<Value> {
    let path = std::path::absolute(path)?;
    let selection = ConfigDirectory::open(&path)?;
    let directory = selection.directory();
    let names = occupied_names(directory)?;
    let settings = if names.contains(&"config.yaml") {
        let (mut original, decoded) = ActiveConfigFile::inspect(directory, TEXT)?;
        let settings = match decoded {
            Ok(doc) if doc.had_decoding_errors() => json!({"status": "lossyText"}),
            Ok(doc) => {
                json!({"status": "decoded", "watchFolders": doc.settings().watch.sources.len()})
            }
            Err(_) => json!({"status": "invalidYaml"}),
        };
        original.recheck_original()?;
        settings
    } else {
        json!({"status": "missing"})
    };
    if occupied_names(directory)? != names
        || !directory.same_directory(ConfigDirectory::open(&path)?.directory())?
    {
        return Err(
            "The selected directory changed during inspection. Retry the inspection.".into(),
        );
    }
    Ok(json!({"settings": settings, "occupiedNames": names}))
}
