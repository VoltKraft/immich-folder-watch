//! Local editor protocol. The key is accepted on stdin and never echoed.
use super::{
    Result,
    profile::{Profile, TEXT, publish_new, sync_directory},
};
use ifw_persistence::{
    config_file::{ConfigDirectory, PrivateProfileWriter},
    config_yaml::{DecodedConfig, MAX_FILE_BYTES, decode_with_profile},
};
use safe_fs::Directory;
use serde_json::{Value, json};
use std::{
    ffi::OsStr,
    fs,
    io::{self, Read},
    path::Path,
};

const EXTENSIONS: &str = include_str!("default-extensions.txt");

fn hex(bytes: [u8; 32]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

pub fn describe(profile: &Profile, doc: &DecodedConfig) -> Result<Value> {
    let last = match doc.sync_account_scope() {
        Ok(scope) => ifw_persistence::account_history::read_profile_clock(
            &ConfigDirectory::open(&profile.live)?,
            &scope,
        )?,
        Err(_) => None,
    };
    let settings = doc.settings();
    let watch = settings.watch;
    let sources: Vec<_> = watch.sources.iter().map(|s| json!({
        "path": s.path, "mode": s.sync_mode(), "albumName": s.album_name(),
        "extensions": s.extensions(), "includeSubdirectories": s.include_subdirectories(),
        "excludeDirectories": s.exclude_directories(), "excludeFileNames": s.exclude_file_names(),
        "deleteAfterUpload": s.delete_after_upload()
    })).collect();
    Ok(json!({
        "profile":profile.live.parent(), "activity":super::activity::recent(&profile.live).unwrap_or_default(), "lastSuccessfulSync":last.map(|v| v.format_sql()),
        "revision": hex(doc.original_sha256()), "serverUrl": settings.immich.server_api_url(),
        "hasApiKey": !settings.immich.expose_api_key().is_empty(), "sources": sources,
        "allowInsecureHttp": settings.immich.allow_insecure_http(),
        "batchIntervalSeconds": watch.batch_interval_seconds, "maxBatchSize": watch.max_batch_size,
        "fileReadyTimeoutSeconds": watch.file_ready_timeout_seconds, "transferOrder": watch.transfer_order(),
        "maxAttempts": settings.retry.max_attempts, "baseDelayMilliseconds": settings.retry.base_delay_milliseconds,
        "logging": settings.logging, "localization": settings.localization,
        "defaultExtensions": EXTENSIONS.lines().collect::<Vec<_>>(),
    }))
}

fn required<'a>(v: &'a Value, key: &str) -> Result<&'a str> {
    v.get(key)
        .and_then(Value::as_str)
        .ok_or_else(|| format!("expected a text field for {key}").into())
}

fn candidate(doc: &DecodedConfig, edit: &Value, profile: &Path) -> Result<Vec<u8>> {
    if required(edit, "revision")? != hex(doc.original_sha256()) {
        return Err("settings changed in another editor; reload the profile".into());
    }
    let settings = doc.settings();
    let mut watch = serde_json::to_value(settings.watch)?;
    let mut retry = serde_json::to_value(settings.retry)?;
    let sources = edit["sources"]
        .as_array()
        .ok_or("expected a list of folders")?;
    let mut rows = Vec::with_capacity(sources.len());
    for source in sources {
        let mut row = source.as_object().ok_or("invalid watch source")?.clone();
        let mode = required(source, "mode")?;
        if !matches!(mode, "uploadNew" | "uploadAll" | "sync") {
            return Err("unknown synchronization mode".into());
        }
        required(source, "path")?;
        row.remove("mode");
        row.insert("syncMode".into(), json!(mode));
        rows.push(row);
    }
    watch["sources"] = json!(rows);
    for field in [
        "batchIntervalSeconds",
        "maxBatchSize",
        "fileReadyTimeoutSeconds",
        "transferOrder",
    ] {
        if let Some(v) = edit.get(field) {
            watch[field] = v.clone();
        }
    }
    for field in ["maxAttempts", "baseDelayMilliseconds"] {
        if let Some(v) = edit.get(field) {
            retry[field] = v.clone();
        }
    }
    let replacement = match edit.get("apiKey") {
        Some(_) => required(edit, "apiKey")?,
        None => "",
    };
    let key = if replacement.is_empty() {
        settings.immich.expose_api_key()
    } else {
        replacement
    };
    let mut config = json!({"immich": {
        "serverApiUrl": required(edit, "serverUrl")?, "apiKey": key,
        "allowInsecureHttp": edit.get("allowInsecureHttp").and_then(Value::as_bool).unwrap_or(settings.immich.allow_insecure_http())
    }, "watch": watch, "retry": retry, "logging": settings.logging, "localization": settings.localization});
    for section in ["logging", "localization"] {
        if let Some(value) = edit.get(section) {
            config[section] = value.clone();
        }
    }
    let normalized = decode_with_profile(&serde_json::to_vec(&config)?, TEXT)?.into_editable()?;
    let runtime = normalized.runtime_settings(profile)?;
    if let Some(error) = runtime
        .server_url_error()
        .map_err(|_| "invalid server URL")?
    {
        return Err(error.to_string().into());
    }
    if let Some(error) = runtime.settings().scheduling_errors().next() {
        return Err(error.to_string().into());
    }
    // Save permits a partial setup (connection before folders). Check and Start validate all sections.
    let saved = normalized.prepare_save()?;
    Ok(saved.yaml().to_vec())
}

fn read_bytes(dir: &Directory, name: &str) -> Result<Vec<u8>> {
    let mut data = Vec::new();
    dir.open_single_link_file(OsStr::new(name))?
        .take(MAX_FILE_BYTES as u64 + 1)
        .read_to_end(&mut data)?;
    if data.len() > MAX_FILE_BYTES {
        return Err("settings exceed the size limit".into());
    }
    Ok(data)
}

fn keep_exact(dir: &Directory, name: &str, data: &[u8]) -> Result<()> {
    if dir.entry_present(OsStr::new(name))? {
        if read_bytes(dir, name)? != data {
            return Err("reserved settings filename already occupied".into());
        }
    } else {
        publish_new(dir, name, data)?;
    }
    Ok(())
}

pub async fn save(profile: &Profile, verify_access: bool) -> Result<Value> {
    let mut input = Vec::new();
    io::stdin()
        .take(MAX_FILE_BYTES as u64 + 1)
        .read_to_end(&mut input)?;
    if input.len() > MAX_FILE_BYTES {
        return Err("settings exceed the size limit".into());
    }
    let edit: Value = serde_json::from_slice(&input).map_err(|_| "invalid editor JSON")?;
    let lock = PrivateProfileWriter::acquire(&profile.live)?;
    let (mut original, doc) = profile.configuration()?;
    if doc.had_decoding_errors() {
        return Err("settings contain invalid text and require recovery".into());
    }
    let proposed = candidate(&doc, &edit, &profile.live)?;
    if verify_access {
        let checked = decode_with_profile(&proposed, TEXT)?
            .into_editable()?
            .runtime_settings(&profile.live)?;
        let errors = checked
            .local_errors(super::exists)
            .map_err(|_| "invalid server URL")?;
        if let Some(first) = errors.first() {
            return Err(first.to_string().into());
        }
        let (ok, _) = super::check_access(&checked).await?;
        if !ok {
            return Err("Immich did not accept the proposed connection, key or required permissions; settings were preserved".into());
        }
    }
    let original_data = read_bytes(lock.directory(), "config.yaml")?;
    original.recheck_original()?;
    if original_data != proposed {
        let backups = ConfigDirectory::open(&profile.backups)?;
        let captured = decode_with_profile(&original_data, TEXT)?;
        if captured.original_sha256() != doc.original_sha256() {
            return Err("configuration changed before saving".into());
        }
        keep_exact(
            backups.directory(),
            &format!("settings-{}.yaml", hex(doc.original_sha256())),
            &original_data,
        )?;
        sync_directory(&profile.backups, backups.directory())?;
        let digest = decode_with_profile(&proposed, TEXT)?.original_sha256();
        let next = format!("settings-next-{}.yaml", hex(digest));
        keep_exact(lock.directory(), &next, &proposed)?;
        lock.check_directory(&profile.live)?;
        lock.check_current()?;
        original.recheck_original()?;
        drop(original);
        fs::rename(profile.live.join(&next), profile.live.join("config.yaml"))?;
        sync_directory(&profile.live, lock.directory())?;
        let (_, reopened) = profile.configuration()?;
        if reopened.original_sha256() != digest {
            return Err("saved configuration could not be verified".into());
        }
        super::record(
            profile,
            reopened.settings(),
            super::activity::Event::SettingsSaved,
        );
        describe(profile, &reopened)
    } else {
        describe(profile, &doc)
    }
}
