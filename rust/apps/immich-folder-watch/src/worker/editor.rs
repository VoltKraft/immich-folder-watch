//! Local editor protocol. The key is accepted on stdin and never echoed.
#[cfg(target_os = "linux")]
mod portal_history;
#[cfg(test)]
mod save_tests;
pub(super) mod transaction;

use super::{
    Result,
    profile::{Profile, TEXT, publish_new},
};
use ifw_legacy::timestamp::UtcTicks;
#[cfg(target_os = "linux")]
use ifw_persistence::config_file::PrivateProfileWriter;
use ifw_persistence::{
    account_history::{HistoryError, read_profile_clock},
    config_file::ActiveConfigFile,
    config_yaml::{DecodedConfig, EXAMPLE_API_KEY, MAX_FILE_BYTES, decode_with_profile},
};
use safe_fs::{Directory, VerifiedFile};
use serde_json::{Value, json};
use std::{
    ffi::OsStr,
    io::{self, Read, Seek},
    path::Path,
};

const EXTENSIONS: &str = include_str!("default-extensions.txt");

pub(super) fn hex(bytes: [u8; 32]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn displayable_key(doc: &DecodedConfig) -> Option<&str> {
    let key = doc.settings().immich.expose_api_key();
    (!doc.had_decoding_errors() && !matches!(key.trim(), "" | EXAMPLE_API_KEY)).then_some(key)
}

// For this private child operation the desktop installs the write end of its
// anonymous reply pipe as stdin. Ordinary terminal, file and log output stays
// separate from the displayed value.
#[cfg(unix)]
pub(super) fn key_reply_pipe() -> io::Result<std::fs::File> {
    use std::os::unix::{fs::FileTypeExt, io::AsFd};
    let pipe = std::fs::File::from(io::stdin().as_fd().try_clone_to_owned()?);
    if !pipe.metadata()?.file_type().is_fifo() {
        return Err(io::Error::other("Expected an editor pipe."));
    }
    Ok(pipe)
}

#[cfg(windows)]
#[allow(unsafe_code)]
pub(super) fn key_reply_pipe() -> io::Result<std::fs::File> {
    use std::os::windows::io::{AsHandle, AsRawHandle, RawHandle};
    const FILE_TYPE_PIPE: u32 = 3;
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetFileType(handle: RawHandle) -> u32;
    }
    let pipe = std::fs::File::from(io::stdin().as_handle().try_clone_to_owned()?);
    // SAFETY: GetFileType borrows an open handle owned by this file.
    if unsafe { GetFileType(pipe.as_raw_handle()) } != FILE_TYPE_PIPE {
        return Err(io::Error::other("Expected an editor pipe."));
    }
    Ok(pipe)
}

/// Send only the explicitly selected profile's key to the editor's one-use reply pipe.
/// A pending save is left to the ordinary editor recovery path.
pub(super) fn show_saved_key(
    profile: &Profile,
    profile_id: &str,
    revision: &str,
    mut reply: impl io::Write,
) -> Result<()> {
    if profile_id != hex(profile.id) {
        return Err("The selected profile changed.".into());
    }
    let directory = profile.active_directory()?.directory();
    if transaction::pending(directory)? {
        return Err("The selected profile has a pending save.".into());
    }
    let (mut original, doc) = ActiveConfigFile::open(directory, TEXT)?;
    if revision != hex(doc.original_sha256()) {
        return Err("The displayed settings changed.".into());
    }
    let key = displayable_key(&doc).ok_or("No saved key to show.")?;
    profile.active_directory()?;
    original.recheck_original()?;
    reply.write_all(key.as_bytes())?;
    Ok(())
}

pub fn describe(profile: &Profile, doc: &DecodedConfig) -> Result<Value> {
    let (last, recovery_pending) = match doc.sync_account_scope() {
        Ok(scope) => match read_profile_clock(profile.active_directory()?, &scope) {
            Ok(clock) => (clock, false),
            // Opening the editor is read-only. Its watcher owns rollback and
            // reports the committed clock once the profile is admitted.
            Err(error) if error.downcast_ref() == Some(&HistoryError::RollbackRequired) => {
                (None, true)
            }
            Err(error) => return Err(error),
        },
        Err(_) => (None, false),
    };
    description(profile, doc, last, recovery_pending)
}

fn description(
    profile: &Profile,
    doc: &DecodedConfig,
    last: Option<UtcTicks>,
    recovery_pending: bool,
) -> Result<Value> {
    let settings = doc.settings();
    let watch = settings.watch;
    let sources: Vec<_> = watch.sources.iter().map(|s| json!({
        "path": s.path, "mode": s.sync_mode(), "albumName": s.album_name(),
        "extensions": s.extensions(), "includeSubdirectories": s.include_subdirectories(),
        "excludeDirectories": s.exclude_directories(), "excludeFileNames": s.exclude_file_names(),
        "deleteAfterUpload": s.delete_after_upload()
    })).collect();
    Ok(json!({
        "profile":profile.live.parent(), "activity":super::activity::recent_in(profile.active_directory()?.directory()).unwrap_or_default(), "lastSuccessfulSync":last.map(|v| v.format_sql()),
        "historyRecoveryPending": recovery_pending, "revision": hex(doc.original_sha256()), "profileId": hex(profile.id), "serverUrl": settings.immich.server_api_url(),
        "canRevealSavedKey": displayable_key(doc).is_some(),
        "hasApiKey": !settings.immich.expose_api_key().is_empty(), "sources": sources,
        "allowInsecureHttp": settings.immich.allow_insecure_http(),
        "batchIntervalSeconds": watch.batch_interval_seconds, "maxBatchSize": watch.max_batch_size,
        "fileReadyTimeoutSeconds": watch.file_ready_timeout_seconds, "transferOrder": watch.transfer_order(),
        "maxAttempts": settings.retry.max_attempts, "baseDelayMilliseconds": settings.retry.base_delay_milliseconds,
        "logging": settings.desktop_logging(), "localization": settings.localization,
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
    let normalized =
        decode_with_profile(&serde_json::to_vec(&config)?, TEXT)?.into_desktop_draft()?;
    let runtime = normalized.runtime_settings(profile)?;
    if let Some(error) = runtime
        .server_url_error()
        .map_err(|_| "invalid server URL")?
    {
        return Err(error.to_string().into());
    }
    // A blank editor field only authorizes reuse within the saved account's
    // API URL. One host can route different path prefixes to separate servers.
    // Match sync_account_scope after the configuration loader trims both URLs.
    let new_url = runtime.settings().immich.server_api_url();
    if !settings.immich.expose_api_key().is_empty()
        && settings.immich.server_api_url().trim_end_matches('/') != new_url.trim_end_matches('/')
        && (replacement.is_empty() || runtime.api_key_error().is_some())
    {
        return Err("Enter the API key for the new server URL on the Connection tab.".into());
    }
    if let Some(error) = runtime.settings().scheduling_errors().next() {
        return Err(error.to_string().into());
    }
    // Save permits a partial setup (connection before folders). Check and Start validate all sections.
    let saved = normalized.prepare_save()?;
    Ok(saved.yaml().to_vec())
}

fn read_held(file: &mut VerifiedFile) -> Result<Vec<u8>> {
    if !file.is_current_single_link()? {
        return Err("settings file identity changed".into());
    }
    file.rewind()?;
    let mut data = Vec::new();
    file.take(MAX_FILE_BYTES as u64 + 1)
        .read_to_end(&mut data)?;
    if data.len() > MAX_FILE_BYTES || !file.is_current_single_link()? {
        return Err("settings file changed or exceeds the size limit".into());
    }
    Ok(data)
}

fn read_bytes(dir: &Directory, name: &str) -> Result<Vec<u8>> {
    read_held(&mut dir.open_single_link_file(OsStr::new(name))?)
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

fn read_edit() -> Result<Value> {
    let mut input = Vec::new();
    io::stdin()
        .take(MAX_FILE_BYTES as u64 + 1)
        .read_to_end(&mut input)?;
    if input.len() > MAX_FILE_BYTES {
        return Err("settings exceed the size limit".into());
    }
    serde_json::from_slice(&input).map_err(|_| "invalid editor JSON".into())
}

async fn access_report(checked: &ifw_persistence::config_yaml::RuntimeConfig) -> Result<Value> {
    let errors = checked
        .local_errors(super::exists)
        .map_err(|_| "invalid server URL")?;
    if let Some(first) = errors.first() {
        return Err(first.to_string().into());
    }
    let report =
        immich_folder_watch::editor_apply_report(checked, super::exists, env!("CARGO_PKG_VERSION"))
            .await
            .map_err(super::access_error)?;
    Ok(super::format_access(&report).1)
}

fn require_access(result: &Value) -> Result<()> {
    if result["ok"] != true {
        let missing: Vec<_> = result["permissions"]
            .as_array()
            .into_iter()
            .flatten()
            .filter(|p| p["required"] == true && p["state"] == "Failed")
            .filter_map(|p| p["name"].as_str())
            .collect();
        let mut error = String::from(
            "Immich did not accept the proposed connection, key or required permissions; settings were preserved",
        );
        if !missing.is_empty() {
            error.push_str(" (");
            error.push_str(&missing.join(", "));
            error.push(')');
        }
        return Err(error.into());
    }
    Ok(())
}

/// Check a live editor draft while the previous worker still owns the writer.
pub async fn check_draft(profile: &Profile, connection_only: bool) -> Result<()> {
    let edit = read_edit()?;
    let (_, doc) = profile.configuration()?;
    let proposed = candidate(&doc, &edit, &profile.config_base)?;
    let checked = decode_with_profile(&proposed, TEXT)?
        .into_editable()?
        .runtime_settings(&profile.config_base)?;
    let report = if connection_only {
        super::inspect_connection(&checked).await?.1
    } else {
        profile.check_sources(&checked)?;
        let report = access_report(&checked).await?;
        profile.check_sources(&checked)?;
        report
    };
    let decision = require_access(&report);
    super::emit(report)?;
    decision
}

pub async fn save(profile: &Profile, verify_access: bool) -> Result<Value> {
    let edit = read_edit()?;
    save_edit(profile, &edit, verify_access).await
}

async fn save_edit(profile: &Profile, edit: &Value, verify_access: bool) -> Result<Value> {
    let lock = profile.acquire_writer()?;
    transaction::recover(profile, &lock)?;
    let config_name = OsStr::new("config.yaml");
    let mut original = lock.directory().open_single_link_file(config_name)?;
    let original_data = read_held(&mut original)?;
    let doc = decode_with_profile(&original_data, TEXT)?;
    if doc.had_decoding_errors() {
        return Err("settings contain invalid text and require recovery".into());
    }
    let proposed = candidate(&doc, edit, &profile.config_base)?;
    let draft = decode_with_profile(&proposed, TEXT)?.into_editable()?;
    let checked = draft.runtime_settings(&profile.config_base)?;
    profile.check_sources(&checked)?;
    let access = if verify_access {
        let report = access_report(&checked).await?;
        if let Err(reason) = require_access(&report) {
            super::emit(json!({"accessCheck": report}))?;
            return Err(reason);
        }
        Some(report)
    } else {
        None
    };
    // The writer lease spans validation and publication. A failed clock read
    // must not turn a published edit into a reported failure.
    let scope = draft.document().sync_account_scope().ok();
    let last = lock.settings_save_clock(scope.as_deref())?;
    if read_held(&mut original)? != original_data {
        return Err("configuration changed before saving".into());
    }
    let mut description = if original_data != proposed {
        // The editor lease does not serialize imports by other profiles.
        profile.check_sources(&checked)?;
        transaction::publish(profile, &lock, original, &original_data, &proposed)?;
        let (_, reopened) = ActiveConfigFile::open(lock.directory(), TEXT)?;
        if reopened.original_sha256() != draft.document().original_sha256() {
            return Err("saved configuration could not be verified".into());
        }
        super::record(
            profile,
            checked.settings(),
            super::activity::Event::SettingsSaved,
        );
        description(profile, &reopened, last, false)?
    } else {
        description(profile, &doc, last, false)?
    };
    if let Some(report) = access {
        description["accessCheck"] = report;
    }
    Ok(description)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_matching_account_url_can_reuse_a_saved_key() {
        let doc = decode_with_profile(
            b"immich: {serverApiUrl: ' https://photos.invalid/site/api/ ', apiKey: 'synthetic-old'}",
            TEXT,
        )
        .unwrap();
        let base = std::env::temp_dir();
        let mut edit = json!({
            "revision": hex(doc.original_sha256()), "sources": [], "allowInsecureHttp":true,
            "serverUrl": " https://photos.invalid/site/api "
        });
        let saved = candidate(&doc, &edit, &base).unwrap();
        let reopened = decode_with_profile(&saved, TEXT).unwrap();
        assert_eq!(doc.sync_account_scope(), reopened.sync_account_scope());
        for url in [
            "https://other.invalid/site/api",
            "http://photos.invalid/site/api",
            "https://photos.invalid:8080/site/api",
            "https://photos.invalid/other/api",
            "https://photos.invalid/Site/api",
        ] {
            edit["serverUrl"] = json!(url);
            for absent in ["", "  ", EXAMPLE_API_KEY] {
                edit["apiKey"] = json!(absent);
                let error = candidate(&doc, &edit, &base).unwrap_err();
                assert_eq!(
                    error.to_string(),
                    "Enter the API key for the new server URL on the Connection tab."
                );
            }
            edit["apiKey"] = json!("synthetic-new");
            let saved = candidate(&doc, &edit, &base).unwrap();
            let reopened = decode_with_profile(&saved, TEXT).unwrap();
            assert!(reopened.settings().immich.expose_api_key() == "synthetic-new");
            assert_eq!(reopened.settings().immich.server_api_url(), url);
        }
    }
}
