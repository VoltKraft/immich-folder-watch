use serde_json::{Map, Value, json};
use std::sync::atomic::{AtomicU64, Ordering};

#[derive(Debug, PartialEq, Eq)]
pub enum AssetScope {
    Upload,
    VerifyOriginal,
    Sync,
}

#[derive(Debug, PartialEq, Eq)]
pub struct ServerCheck {
    pub checked_at_local: Option<String>,
    failure: Option<(&'static str, ProbeFailure)>,
}

#[derive(Debug, PartialEq, Eq)]
enum ProbeFailure {
    Http(u16),
    Message(&'static str),
}

impl ServerCheck {
    pub fn read(value: &Value, reachable: bool) -> Option<Self> {
        let route = match value["route"].as_str()? {
            "server/ping" => "server/ping",
            "server-info/ping" => "server-info/ping",
            "server-info" => "server-info",
            _ => return None,
        };
        let failure = match (value["httpStatus"].as_u64(), value["error"].as_str()) {
            (Some(200..=299), None) if reachable => None,
            (Some(status @ 100..=599), None) if !reachable && !(200..300).contains(&status) => {
                Some(ProbeFailure::Http(status as u16))
            }
            (None, Some(class)) if !reachable => Some(ProbeFailure::Message(match class {
                "timeout" => "Connection timed out",
                "tls" => "TLS initialization failed",
                "invalidResponse" => "Invalid server response",
                "limit" => "Response too large",
                "proxy" => "Proxy unavailable",
                "transport" => "Could not connect",
                _ => return None,
            })),
            _ => return None,
        };
        let checked_at_local = value["checkedAtLocal"]
            .as_str()
            .filter(|time| {
                let mut fields = time.split(':');
                [23, 59, 60].into_iter().all(|maximum| {
                    fields.next().is_some_and(|field| {
                        field.len() == 2
                            && field.bytes().all(|b| b.is_ascii_digit())
                            && field.parse::<u8>().is_ok_and(|number| number <= maximum)
                    })
                }) && fields.next().is_none()
            })
            .map(str::to_owned);
        Some(Self {
            checked_at_local,
            failure: failure.map(|why| (route, why)),
        })
    }

    pub fn diagnosis(&self, german: bool) -> Option<String> {
        self.failure.as_ref().map(|(route, why)| match why {
            ProbeFailure::Http(status) => format!("{route}: HTTP {status}"),
            ProbeFailure::Message(message) => {
                format!("{route}: {}", crate::language::text(german, message))
            }
        })
    }
}

/// Match the shipping editor when the worker admits a configuration with an
/// optional permission failure. Its permission summary can still be Passed.
pub(crate) fn permissions_state(report: &Value) -> &str {
    let rows = report["permissions"]
        .as_array()
        .map(Vec::as_slice)
        .unwrap_or_default();
    let state = report["permissionsState"].as_str().unwrap_or_else(|| {
        if rows
            .iter()
            .any(|row| row["required"] == true && row["state"] == "Failed")
        {
            "Failed"
        } else if report["ok"] != true {
            "NotChecked"
        } else {
            "Passed"
        }
    });
    match state {
        "Passed" if rows.is_empty() => "NotChecked",
        "Passed" if rows.iter().any(|row| row["state"] != "Passed") => "Warning",
        _ => state,
    }
}

pub(crate) fn check_summary(report: &Value) -> &'static str {
    if report["ok"] != true {
        "Connection check failed"
    } else if permissions_state(report) == "Warning" {
        "Connection check passed with warnings"
    } else {
        "Connection check passed"
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(crate) struct TrayStatus {
    pub german: bool,
    pub reachable: Option<bool>,
    pub checking: bool,
    pub pending: u64,
    last_minute_utc: Option<(u8, u8)>,
}

impl TrayStatus {
    pub(crate) fn new(
        german: bool,
        reachable: Option<bool>,
        checking: bool,
        stamp: Option<&str>,
        pending: u64,
    ) -> Self {
        // The worker serializes its account clock as an ISO timestamp in UTC.
        let last_minute_utc = stamp.and_then(|value| {
            let value = value.strip_suffix("+00:00")?;
            let (_, time) = value.split_once('T')?;
            let mut parts = time.split(':');
            let hour = parts.next()?.parse::<u8>().ok()?;
            let minute = parts.next()?.parse::<u8>().ok()?;
            (hour < 24 && minute < 60).then_some((hour, minute))
        });
        Self {
            german,
            reachable,
            checking,
            pending,
            last_minute_utc,
        }
    }

    pub(crate) fn text(self) -> String {
        let labels = if self.german {
            ("Server-Verbindung", "Letzter Sync", "Warteschlange")
        } else {
            ("Server Connection", "Last Sync", "Queue")
        };
        let state = match (self.reachable, self.checking, self.german) {
            (Some(true), _, _) => "OK",
            (Some(false), _, true) => "Fehler",
            (Some(false), _, false) => "Error",
            (None, true, true) => "Prüfe…",
            (None, true, false) => "Checking…",
            (None, false, true) => "Unbekannt",
            (None, false, false) => "Unknown",
        };
        let time = self.last_minute_utc.map_or_else(
            || "—".to_owned(),
            |(hour, minute)| format!("{hour:02}:{minute:02} UTC"),
        );
        format!(
            "{}: {state}\n{}: {time}\n{}: {}",
            labels.0, labels.1, labels.2, self.pending
        )
    }
}

/// A folder chosen for upload suggests its name once. Saved and manually
/// edited album values, including an empty one, belong to the user.
#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum AlbumSuggestion {
    Available,
    TypingPath,
    Suggested,
    Fixed,
}

impl AlbumSuggestion {
    pub fn path_changed(&mut self, source: &mut Map<String, Value>) {
        if !matches!(self, Self::Available | Self::TypingPath) || source["mode"] == "sync" {
            return;
        }
        let name = source["path"]
            .as_str()
            .unwrap_or_default()
            .trim()
            .trim_end_matches(['\\', '/'])
            .rsplit(['\\', '/'])
            .next()
            .unwrap_or_default();
        if name.trim().is_empty() {
            if *self == Self::TypingPath {
                source.insert("albumName".into(), Value::String(String::new()));
                *self = Self::Available;
            }
        } else {
            source.insert("albumName".into(), Value::String(name.to_owned()));
            *self = Self::TypingPath;
        }
    }

    pub fn finish_path_edit(&mut self) {
        if *self == Self::TypingPath {
            *self = Self::Suggested;
        }
    }

    pub fn mode_changed(&mut self, source: &mut Map<String, Value>) {
        if matches!(self, Self::TypingPath | Self::Suggested) && source["mode"] == "sync" {
            source.insert("albumName".into(), Value::String(String::new()));
            *self = Self::Fixed;
        }
    }
}

struct FolderEditor {
    id: u64,
    album: AlbumSuggestion,
}

impl FolderEditor {
    fn new(album: AlbumSuggestion) -> Self {
        // Text input and undo history belong to one row of one open draft.
        static NEXT_ID: AtomicU64 = AtomicU64::new(0);
        Self {
            id: NEXT_ID.fetch_add(1, Ordering::Relaxed),
            album,
        }
    }
}

/// Keep new configuration fields and the original revision intact when editing a known field.
/// The backend withholds the stored key. A blank replacement can only reuse it for the saved API URL.
#[derive(Default)]
pub struct Draft {
    pub document: Map<String, Value>,
    pub replacement_key: String,
    // These describe the revision behind the worker's reports, even during
    // edits to the destination or removal of the last watched folder.
    saved_server: String,
    saved_folder_count: usize,
    folder_editors: Vec<FolderEditor>,
}

impl Draft {
    pub fn read(report: Value) -> Result<Self, &'static str> {
        let Value::Object(mut document) = report else {
            return Err("Invalid profile response");
        };
        let Some(sources) = document.get("sources").and_then(Value::as_array) else {
            return Err("Profile response has no folder list");
        };
        let saved_server = document
            .get("serverUrl")
            .and_then(Value::as_str)
            .ok_or("Profile response has an invalid connection or folder")?
            .to_owned();
        if sources.iter().any(|s| {
            !s.get("path").is_some_and(Value::is_string)
                || !s.get("mode").is_some_and(Value::is_string)
        }) {
            return Err("Profile response has an invalid connection or folder");
        }
        let saved_folder_count = sources.len();
        let folder_editors = sources
            .iter()
            .map(|_| FolderEditor::new(AlbumSuggestion::Fixed))
            .collect();
        document.remove("apiKey");
        Ok(Self {
            document,
            replacement_key: String::new(),
            saved_server,
            saved_folder_count,
            folder_editors,
        })
    }

    /// Server and source count for the last opened or saved settings.
    pub fn saved_overview(&self) -> (&str, usize) {
        (&self.saved_server, self.saved_folder_count)
    }

    pub fn sources(&self) -> &[Value] {
        self.document
            .get("sources")
            .and_then(Value::as_array)
            .map_or(&[], Vec::as_slice)
    }

    pub fn matching_source(&self, previous: &Self, index: usize) -> Option<usize> {
        let path = previous.sources().get(index)?["path"].as_str()?;
        self.sources()
            .iter()
            .position(|source| source["path"].as_str() == Some(path))
    }

    /// A pending change requires one identifiable target in both snapshots.
    pub fn matching_action_source(&self, previous: &Self, index: usize) -> Option<usize> {
        let path = previous.sources().get(index)?["path"].as_str()?;
        let unique = |draft: &Self| {
            let mut rows = draft
                .sources()
                .iter()
                .enumerate()
                .filter(|(_, row)| row["path"].as_str() == Some(path));
            let (index, _) = rows.next()?;
            rows.next().is_none().then_some(index)
        };
        unique(previous)?;
        unique(self)
    }

    pub fn nearest_source(&self, index: Option<usize>) -> Option<usize> {
        let last = self.sources().len().checked_sub(1)?;
        Some(index.unwrap_or_default().min(last))
    }

    fn sources_mut(&mut self) -> &mut Vec<Value> {
        self.document
            .get_mut("sources")
            .and_then(Value::as_array_mut)
            .expect("checked folder list")
    }

    pub fn edit_source(
        &mut self,
        index: usize,
    ) -> Option<(u64, &mut Map<String, Value>, &mut AlbumSuggestion)> {
        let source = self
            .document
            .get_mut("sources")?
            .get_mut(index)?
            .as_object_mut()?;
        let editor = self.folder_editors.get_mut(index)?;
        Some((editor.id, source, &mut editor.album))
    }

    pub fn set_picked_path(&mut self, index: usize, path: String) {
        if let Some((_, source, suggestion)) = self.edit_source(index) {
            suggestion.finish_path_edit();
            if source["path"] != path {
                source.insert("path".into(), Value::String(path));
                suggestion.path_changed(source);
                suggestion.finish_path_edit();
            }
        }
    }

    pub fn remove_source(&mut self, index: usize) {
        self.sources_mut().remove(index);
        self.folder_editors.remove(index);
    }

    pub fn add_source(&mut self) -> usize {
        let defaults = self
            .document
            .get("defaultExtensions")
            .cloned()
            .unwrap_or_else(|| json!([]));
        self.folder_editors
            .push(FolderEditor::new(AlbumSuggestion::Available));
        let sources = self.sources_mut();
        sources.push(json!({
            "path": "", "albumName": "", "mode": "uploadNew",
            "includeSubdirectories": false, "deleteAfterUpload": false,
            "extensions": defaults, "excludeDirectories": [], "excludeFileNames": []
        }));
        sources.len() - 1
    }

    /// A check remains valid while the combined rights of all folders match.
    pub fn permission_scope(&self) -> (bool, AssetScope) {
        let album = self.sources().iter().any(|source| {
            source["albumName"]
                .as_str()
                .is_some_and(|name| !name.trim().is_empty())
        });
        let assets = if self.sources().iter().any(|source| source["mode"] == "sync") {
            AssetScope::Sync
        } else if self
            .sources()
            .iter()
            .any(|source| source["deleteAfterUpload"] == true)
        {
            AssetScope::VerifyOriginal
        } else {
            AssetScope::Upload
        };
        (album, assets)
    }

    pub fn connection_payload(&self) -> Result<Value, &'static str> {
        if self
            .document
            .get("serverUrl")
            .and_then(Value::as_str)
            .unwrap_or_default()
            .trim()
            .is_empty()
        {
            return Err("Enter the Immich API URL on the Connection tab.");
        }
        let mut payload = Value::Object(self.document.clone());
        payload["apiKey"] = Value::String(self.replacement_key.clone());
        // The editor keeps the verbatim text of each edited list until the draft
        // is submitted. Untouched YAML arrays may contain literal punctuation.
        for source in payload["sources"]
            .as_array_mut()
            .expect("checked folder list")
        {
            for key in ["extensions", "excludeDirectories", "excludeFileNames"] {
                if let Some(text) = source[key].as_str() {
                    source[key] = Value::Array(
                        text.split(['\r', '\n', ',', ';'])
                            .map(str::trim)
                            .filter(|entry| !entry.is_empty())
                            .map(Value::from)
                            .collect(),
                    );
                }
            }
        }
        Ok(payload)
    }

    pub fn save_payload(&self) -> Result<Value, &'static str> {
        let payload = self.connection_payload()?;
        if self.sources().iter().any(|source| {
            source["path"]
                .as_str()
                .unwrap_or_default()
                .trim()
                .is_empty()
        }) {
            return Err("Enter a path for each watched folder.");
        }
        Ok(payload)
    }
}

/// Keep scan text in both languages so a paused editor can change language
/// without asking the worker for another report. Ordinary messages still use
/// the shared translation table. Never parse filenames or errors as counts.
#[derive(Clone, Default)]
pub(crate) struct DesktopText {
    pub source: String,
    german: Option<String>,
}

impl DesktopText {
    pub fn permission(name: &str, state: &str) -> Self {
        Self {
            source: format!("{name} · {state}"),
            german: Some(format!("{name} · {}", crate::language::text(true, state))),
        }
    }

    pub fn diagnostic(message: String, context: Option<&str>) -> Self {
        let german = crate::language::check_message(true, &message);
        match context {
            Some(prefix) => Self {
                source: format!("{prefix} {message}"),
                german: Some(format!("{} {german}", crate::language::text(true, prefix))),
            },
            None => Self {
                source: message,
                german: Some(german),
            },
        }
    }

    pub fn limit_log_entry(&mut self) {
        for line in std::iter::once(&mut self.source).chain(self.german.iter_mut()) {
            if let Some((end, _)) = line.char_indices().nth(8192) {
                line.truncate(end);
                line.push('…');
            }
        }
    }

    pub fn message(source: String) -> Self {
        Self {
            source,
            german: None,
        }
    }

    pub fn display(&self, german: bool) -> &str {
        if german && let Some(text) = &self.german {
            return text;
        }
        crate::language::text(german, &self.source)
    }
}

impl From<&str> for DesktopText {
    fn from(value: &str) -> Self {
        Self::message(value.into())
    }
}

pub(crate) struct MediaSummary {
    pub text: DesktopText,
    pub log: Option<DesktopText>,
    /// An album poll can leave local failures unchecked. It supplies no new
    /// success or failure observation for the desktop notification counter.
    pub watch_failed: Option<bool>,
}

pub(crate) fn media_summary(report: &Value) -> MediaSummary {
    let mut english = Vec::new();
    let mut german = Vec::new();
    for (key, label) in [
        ("uploaded", "hochgeladen"),
        ("downloaded", "heruntergeladen"),
        ("unchanged", "unverändert"),
        ("pending", "ausstehend"),
        ("deleted", "gelöscht"),
        ("failed", "fehlgeschlagen"),
    ] {
        if let Some(count) = report.get(key).and_then(Value::as_u64) {
            english.push(format!("{count} {key}"));
            german.push(format!("{count} {label}"));
        }
    }
    if english.is_empty() {
        english.push("Scan report received".into());
        german.push("Scanbericht empfangen".into());
    }
    let mut text = DesktopText {
        source: english.join("  ·  "),
        german: Some(german.join("  ·  ")),
    };
    let failed = report["failed"].as_u64().unwrap_or_default() > 0
        || report["errors"]
            .as_array()
            .is_some_and(|errors| errors.iter().any(Value::is_string));
    let unchecked = report["uncheckedUploadFailures"]
        .as_u64()
        .unwrap_or_default();
    let watch_failed = (failed || unchecked == 0).then_some(failed);
    let transferred = ["uploaded", "downloaded"]
        .iter()
        .any(|key| report[key].as_u64().unwrap_or_default() > 0);
    let log = (watch_failed.is_some() || transferred).then(|| text.clone());
    if unchecked > 0 {
        text.source
            .push_str(&format!("  ·  Local errors awaiting recheck ({unchecked})"));
        if let Some(german) = &mut text.german {
            german.push_str(&format!(
                "  ·  Lokale Fehler, erneute Prüfung ausstehend ({unchecked})"
            ));
        }
    }
    MediaSummary {
        text,
        log,
        watch_failed,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn server_check_shows_the_current_time_and_only_a_fixed_failure_diagnosis() {
        let mut frame = json!({"route":"server-info", "httpStatus":503, "checkedAtLocal":"02:05:08",
            "body":"sensitive test value", "url":"https://private.invalid:1234"});
        let check = ServerCheck::read(&frame, false).unwrap();
        assert_eq!(check.checked_at_local.as_deref(), Some("02:05:08"));
        assert_eq!(
            check.diagnosis(false).as_deref(),
            Some("server-info: HTTP 503")
        );
        frame["httpStatus"] = json!(200);
        assert!(
            ServerCheck::read(&frame, true)
                .unwrap()
                .diagnosis(true)
                .is_none()
        );
        frame["httpStatus"] = Value::Null;
        frame["error"] = json!("timeout");
        frame["checkedAtLocal"] = json!("24:15:40");
        let check = ServerCheck::read(&frame, false).unwrap();
        assert!(check.checked_at_local.is_none());
        assert_eq!(
            check.diagnosis(true).as_deref(),
            Some("server-info: Zeitüberschreitung bei der Verbindung")
        );
        frame["error"] = json!("https://private.invalid:1234");
        assert!(ServerCheck::read(&frame, false).is_none());
        frame["route"] = json!("https://private.invalid:1234");
        frame["error"] = json!("transport");
        assert!(ServerCheck::read(&frame, false).is_none());
        assert!(ServerCheck::read(&Value::Null, true).is_none());
    }

    fn folders(paths: &[&str]) -> Draft {
        let sources: Vec<_> = paths
            .iter()
            .map(|path| json!({"path":path,"mode":"uploadAll"}))
            .collect();
        Draft::read(json!({"serverUrl":"", "sources": sources})).unwrap()
    }

    #[test]
    fn text_edit_identity_stays_with_a_surviving_folder_and_is_never_reused() {
        let mut draft = folders(&["/A", "/B"]);
        let a = draft.edit_source(0).unwrap().0;
        let b = draft.edit_source(1).unwrap().0;
        assert_ne!(a, b);
        draft.remove_source(0);
        assert_eq!(draft.edit_source(0).unwrap().0, b);
        let new = draft.add_source();
        let new_id = draft.edit_source(new).unwrap().0;
        assert!(![a, b].contains(&new_id));
        let mut reloaded = folders(&["/A", "/B"]);
        for index in 0..2 {
            assert!(![a, b, new_id].contains(&reloaded.edit_source(index).unwrap().0));
        }
    }

    #[test]
    fn reload_finds_the_current_draft_path_by_exact_spelling() {
        let mut old = folders(&["/Album", "/Camera", "/old"]);
        old.set_picked_path(2, "/Edited".into());
        let new = folders(&["/Camera", "/edited", "/Album", "/Edited", "/Edited"]);
        assert_eq!(new.matching_source(&old, 0), Some(2));
        assert_eq!(new.matching_source(&old, 1), Some(0));
        assert_eq!(new.matching_source(&old, 2), Some(3));
        let spelling_changed = folders(&["/ignored", "/camera", "/Edited/"]);
        assert_eq!(spelling_changed.matching_source(&old, 1), None);
        assert_eq!(spelling_changed.matching_source(&old, 2), None);
    }

    #[test]
    fn pending_actions_never_follow_an_ambiguous_path_across_reload() {
        let single = folders(&["/A", "/B"]);
        let reordered = folders(&["/B", "/A"]);
        let duplicate = folders(&["/B", "/A", "/B"]);
        assert_eq!(reordered.matching_action_source(&single, 1), Some(0));
        assert_eq!(single.matching_action_source(&duplicate, 2), None);
        assert_eq!(duplicate.matching_action_source(&single, 1), None);
        assert_eq!(duplicate.matching_action_source(&duplicate, 2), None);
        assert_eq!(duplicate.matching_source(&duplicate, 2), Some(0));
    }

    #[test]
    fn a_missing_folder_has_no_action_target_but_selection_stays_near_the_old_row() {
        let old = folders(&["/A", "/B", "/C", "/D"]);
        let new = folders(&["/C", "/A"]);
        assert_eq!(new.matching_source(&old, 1), None);
        assert_eq!(new.nearest_source(Some(1)), Some(1));
        assert_eq!(new.matching_source(&old, 3), None);
        assert_eq!(new.nearest_source(Some(3)), Some(1));
        assert_eq!(new.nearest_source(None), Some(0));
        let empty = folders(&[]);
        assert_eq!(empty.matching_source(&old, 3), None);
        assert_eq!(empty.nearest_source(Some(3)), None);
        assert_eq!(empty.nearest_source(None), None);
    }

    #[test]
    fn the_visible_permission_summary_distinguishes_optional_and_required_failures() {
        let mut report = json!({"ok":true, "permissionsState":"Passed", "permissions":[]});
        assert_eq!(permissions_state(&report), "NotChecked");
        report["permissions"] = json!([{"name":"album.update","required":false,"state":"Passed"}]);
        assert_eq!(check_summary(&report), "Connection check passed");
        report["permissions"][0]["state"] = json!("Failed");
        assert_eq!(permissions_state(&report), "Warning");
        assert_eq!(
            check_summary(&report),
            "Connection check passed with warnings"
        );
        report["ok"] = json!(false);
        report["permissionsState"] = json!("Failed");
        report["permissions"][0]["required"] = json!(true);
        assert_eq!(permissions_state(&report), "Failed");
        assert_eq!(check_summary(&report), "Connection check failed");
    }

    #[test]
    fn suggestions_follow_the_first_edited_path_and_then_keep_the_selected_album() {
        let mut draft =
            Draft::read(json!({"serverUrl":"https://example.test/api","sources":[]})).unwrap();
        let index = draft.add_source();
        let (_, source, suggestion) = draft.edit_source(index).unwrap();
        for (path, name) in [
            ("/", ""),
            ("/ca", "ca"),
            (" /camera/Sommer 2026/ ", "Sommer 2026"),
        ] {
            source.insert("path".into(), json!(path));
            suggestion.path_changed(source);
            assert_eq!(source["albumName"], name);
        }
        suggestion.finish_path_edit();
        draft.set_picked_path(index, r"C:\Pictures\Other".into());
        assert_eq!(draft.sources()[index]["albumName"], "Sommer 2026");
        assert_eq!(draft.permission_scope(), (true, AssetScope::Upload));

        let (_, source, suggestion) = draft.edit_source(index).unwrap();
        source.insert("mode".into(), json!("sync"));
        suggestion.mode_changed(source);
        assert_eq!(source["albumName"], "");
        source.insert("mode".into(), json!("uploadAll"));
        suggestion.mode_changed(source);
        draft.set_picked_path(index, "/last".into());
        assert_eq!(draft.permission_scope(), (false, AssetScope::Upload));
    }

    #[test]
    fn picked_suggestions_observe_shipping_path_separators_and_root_spellings() {
        let mut draft =
            Draft::read(json!({"serverUrl":"https://example.test/api","sources":[]})).unwrap();
        for (path, expected) in [
            (r" /\ ", ""),
            (r"C:\", "C:"),
            (r"\\nas\Photos\", "Photos"),
            ("/run/user/1000/doc/abc/Camera", "Camera"),
        ] {
            let index = draft.add_source();
            draft.set_picked_path(index, path.to_owned());
            assert_eq!(draft.sources()[index]["albumName"], expected);
        }
    }

    #[test]
    fn explicit_and_loaded_albums_remain_with_their_folder_after_row_removal_and_reopen() {
        let mut draft = Draft::read(json!({"serverUrl":"https://example.test/api","sources":[
            {"path":"/old","albumName":"","mode":"uploadAll"}]}))
        .unwrap();
        let removed = draft.add_source();
        let cleared = draft.add_source();
        draft.set_picked_path(cleared, "/Photos".into());
        let (_, source, suggestion) = draft.edit_source(cleared).unwrap();
        source.insert("albumName".into(), json!(""));
        *suggestion = AlbumSuggestion::Fixed;
        let manual = draft.add_source();
        let (_, source, suggestion) = draft.edit_source(manual).unwrap();
        source.insert("albumName".into(), json!("Family"));
        *suggestion = AlbumSuggestion::Fixed;
        draft.remove_source(removed);
        for (index, expected) in [(0, ""), (1, ""), (2, "Family")] {
            draft.set_picked_path(index, "/new".into());
            let (_, source, suggestion) = draft.edit_source(index).unwrap();
            source.insert("mode".into(), json!("sync"));
            suggestion.mode_changed(source);
            assert_eq!(source["albumName"], expected);
        }
        let fresh = draft.add_source();
        let (_, source, state) = draft.edit_source(fresh).unwrap();
        source.insert("mode".into(), json!("sync"));
        state.mode_changed(source);
        draft.set_picked_path(fresh, "/mirror".into());
        assert_eq!(draft.sources()[fresh]["albumName"], "");
        let upload = draft.add_source();
        draft.set_picked_path(upload, "/Upload".into());
        let mut reopened = Draft::read(draft.save_payload().unwrap()).unwrap();
        let (_, source, suggestion) = reopened.edit_source(upload).unwrap();
        source.insert("mode".into(), json!("sync"));
        suggestion.mode_changed(source);
        assert_eq!(source["albumName"], "Upload");
    }

    #[test]
    fn permission_log_preserves_the_api_name_across_language_changes() {
        for (state, translated) in [
            ("Passed", "Erfolgreich"),
            ("Failed", "Fehlgeschlagen"),
            ("Skipped", "Übersprungen"),
        ] {
            let entry = DesktopText::permission("asset.upload", state);
            assert_eq!(entry.display(true), format!("asset.upload · {translated}"));
            assert_eq!(entry.display(false), format!("asset.upload · {state}"));
        }
    }

    #[test]
    fn exit_diagnostics_follow_the_draft_language_without_changing_the_reason() {
        let pending = "scan ended with pending or failed files";
        let scan = DesktopText::diagnostic(pending.into(), None);
        assert_eq!(
            scan.display(true),
            "Der Scan endete mit ausstehenden oder fehlgeschlagenen Dateiübertragungen."
        );
        assert_eq!(scan.display(false), pending);

        let cause = "München/photos.jpg: unavailable";
        for prefix in [
            "Settings were saved, but monitoring could not start.",
            "Monitoring could not resume with the previous settings.",
        ] {
            let watch = DesktopText::diagnostic(cause.into(), Some(prefix));
            let english = format!("{prefix} {cause}");
            assert_ne!(watch.display(true), english);
            assert!(watch.display(true).ends_with(cause));
            assert_eq!(watch.display(false), english);
        }
    }

    #[test]
    fn bilingual_log_entries_keep_the_character_limit_in_each_language() {
        let mut line = DesktopText::diagnostic(
            "画".repeat(8192),
            Some("Monitoring could not resume with the previous settings."),
        );
        line.limit_log_entry();
        for german in [true, false] {
            assert_eq!(line.display(german).chars().count(), 8193);
            assert!(line.display(german).ends_with("画…"));
        }
    }

    #[test]
    fn scan_counts_follow_a_language_change_without_a_new_worker_report() {
        let report = json!({"uploaded": 1, "downloaded": 2, "unchanged": 3,
                            "pending": 4, "deleted": 5, "failed": 6});
        let summary = media_summary(&report);
        let en =
            "1 uploaded  ·  2 downloaded  ·  3 unchanged  ·  4 pending  ·  5 deleted  ·  6 failed";
        let de = "1 hochgeladen  ·  2 heruntergeladen  ·  3 unverändert  ·  4 ausstehend  ·  5 gelöscht  ·  6 fehlgeschlagen";
        for line in [&summary.text, summary.log.as_ref().unwrap()] {
            assert_eq!(line.display(false), en);
            assert_eq!(line.display(true), de);
            assert_eq!(line.display(false), en);
            assert_eq!(line.source, en);
        }
        assert_eq!(summary.watch_failed, Some(true));
        assert_eq!(DesktopText::message(en.into()).display(true), en);
    }

    #[test]
    fn scan_display_keeps_partial_reports_and_omits_absent_counts() {
        let summary =
            media_summary(&json!({"pending": 0, "failed": 0, "uncheckedUploadFailures": 2}));
        assert_eq!(
            summary.text.display(true),
            "0 ausstehend  ·  0 fehlgeschlagen  ·  Lokale Fehler, erneute Prüfung ausstehend (2)"
        );
        assert!(summary.log.is_none());
        let fallback = media_summary(&json!({}));
        assert_eq!(fallback.text.display(true), "Scanbericht empfangen");
        assert_eq!(fallback.text.display(false), "Scan report received");
    }

    #[test]
    fn album_poll_preserves_unchecked_local_failures_without_repeating_notifications() {
        let mut report = json!({"failed": 0, "uncheckedUploadFailures": 2});
        let summary = media_summary(&report);
        assert!(
            summary
                .text
                .display(false)
                .contains("Local errors awaiting recheck (2)")
        );
        assert_eq!(summary.watch_failed, None);
        assert!(summary.log.is_none());
        report["downloaded"] = json!(1);
        let summary = media_summary(&report);
        assert!(
            summary
                .text
                .display(true)
                .contains("Lokale Fehler, erneute Prüfung ausstehend (2)")
        );
        assert_eq!(summary.watch_failed, None);
        assert_eq!(
            summary.log.as_ref().unwrap().source,
            "1 downloaded  ·  0 failed"
        );
        report["errors"] = json!(["new album failure"]);
        assert_eq!(media_summary(&report).watch_failed, Some(true));
        assert_eq!(
            media_summary(&json!({"failed": 1})).watch_failed,
            Some(true)
        );
        assert_eq!(
            media_summary(&json!({"failed": 0})).watch_failed,
            Some(false)
        );
    }

    #[test]
    fn tray_uses_account_time_and_localized_worker_state() {
        let stamp = Some("2026-11-30T18:07:58.0000000+00:00");
        let status = TrayStatus::new(false, Some(true), false, stamp, 23);
        assert_eq!(
            status.text(),
            "Server Connection: OK\nLast Sync: 18:07 UTC\nQueue: 23"
        );
        assert_eq!(
            status,
            TrayStatus::new(
                false,
                Some(true),
                false,
                Some("2026-11-30T18:07:59.1234567+00:00"),
                23
            )
        );
        assert_eq!(
            TrayStatus::new(true, Some(false), false, stamp, 0).text(),
            "Server-Verbindung: Fehler\nLetzter Sync: 18:07 UTC\nWarteschlange: 0"
        );
        assert_eq!(
            TrayStatus::new(true, None, true, None, 0).text(),
            "Server-Verbindung: Prüfe…\nLetzter Sync: —\nWarteschlange: 0"
        );
        assert_eq!(
            TrayStatus::default().text(),
            "Server Connection: Unknown\nLast Sync: —\nQueue: 0"
        );
    }

    #[test]
    fn permission_scope_uses_the_combined_folder_settings() {
        let mut draft =
            Draft::read(json!({"serverUrl":"https://example.test/api","sources":[]})).unwrap();
        draft.add_source();
        draft.add_source();
        assert!(draft.connection_payload().is_ok());
        assert!(draft.save_payload().is_err());
        draft.sources_mut()[0]["albumName"] = json!("  ");
        assert_eq!(draft.permission_scope(), (false, AssetScope::Upload));
        draft.sources_mut()[0]["deleteAfterUpload"] = json!(true);
        assert_eq!(
            draft.permission_scope(),
            (false, AssetScope::VerifyOriginal)
        );
        draft.sources_mut()[1]["deleteAfterUpload"] = json!(true);
        draft.sources_mut()[0]["deleteAfterUpload"] = json!(false);
        assert_eq!(
            draft.permission_scope(),
            (false, AssetScope::VerifyOriginal)
        );
        draft.sources_mut()[1]["deleteAfterUpload"] = json!(false);
        assert_eq!(draft.permission_scope(), (false, AssetScope::Upload));
        draft.sources_mut()[0]["albumName"] = json!("Photos");
        draft.sources_mut()[1]["mode"] = json!("sync");
        assert_eq!(draft.permission_scope(), (true, AssetScope::Sync));
        draft.sources_mut()[0]["deleteAfterUpload"] = json!(true);
        assert_eq!(draft.permission_scope(), (true, AssetScope::Sync));
        draft.sources_mut()[1]["albumName"] = json!("Trip");
        draft.remove_source(0);
        assert_eq!(draft.permission_scope(), (true, AssetScope::Sync));
        draft.sources_mut()[0]["mode"] = json!("uploadAll");
        assert_eq!(draft.permission_scope(), (true, AssetScope::Upload));
    }

    #[test]
    fn edited_filter_text_uses_shipping_separators_and_keeps_other_lists_intact() {
        let imported = json!({
            "path":"/media", "mode":"uploadAll", "extensions":[".jpg"],
            "excludeDirectories":["Trips,Private"], "excludeFileNames":["Original;name.jpg"]
        });
        let report = json!({"revision":"original", "serverUrl":"https://example.invalid/api",
            "sources":[imported, imported]});
        let mut draft = Draft::read(report.clone()).unwrap();
        let edited = " private.jpg, \tpassport.jpg ;\r\n;\n school.jpg\rhome.jpg, ";
        draft.sources_mut()[0]["excludeFileNames"] = json!(edited);
        draft.sources_mut()[1]["extensions"] = json!(" .jpg,; .png;\r");
        draft.sources_mut()[1]["excludeDirectories"] = json!(" \r; Hidden;,,Archive \n");
        let payload = draft.connection_payload().unwrap();
        assert_eq!(payload, draft.save_payload().unwrap());
        assert_eq!(
            payload["sources"][0]["excludeFileNames"],
            json!(["private.jpg", "passport.jpg", "school.jpg", "home.jpg"])
        );
        assert_eq!(
            payload["sources"][0]["excludeDirectories"],
            json!(["Trips,Private"])
        );
        assert_eq!(payload["sources"][1]["extensions"], json!([".jpg", ".png"]));
        assert_eq!(
            payload["sources"][1]["excludeDirectories"],
            json!(["Hidden", "Archive"])
        );
        assert_eq!(
            payload["sources"][1]["excludeFileNames"],
            json!(["Original;name.jpg"])
        );
        assert_eq!(draft.sources()[0]["excludeFileNames"], edited);
        draft.remove_source(0);
        assert_eq!(
            draft.save_payload().unwrap()["sources"][0],
            payload["sources"][1]
        );
        let reloaded = Draft::read(report).unwrap();
        assert_eq!(
            reloaded.save_payload().unwrap()["sources"],
            json!([imported, imported])
        );
    }

    #[test]
    fn overview_stays_with_the_saved_server_and_folders_until_reopened() {
        let saved = json!({
            "serverUrl": "https://first.invalid/api",
            "sources": [{"path": "/first", "mode": "uploadAll"}]
        });
        let mut draft = Draft::read(saved.clone()).unwrap();
        draft.document["serverUrl"] = json!("https://second.invalid/api");
        draft.replacement_key = "synthetic-second".into();
        draft.remove_source(0);
        let proposed = draft.save_payload().unwrap();
        assert_eq!(proposed["serverUrl"], "https://second.invalid/api");
        assert!(proposed["sources"].as_array().unwrap().is_empty());
        assert_eq!(draft.saved_overview(), ("https://first.invalid/api", 1));
        let reloaded = Draft::read(saved).unwrap();
        assert_eq!(reloaded.saved_overview(), draft.saved_overview());
        assert_eq!(reloaded.sources().len(), 1);
        assert!(reloaded.replacement_key.is_empty());
        let accepted = Draft::read(proposed).unwrap();
        assert_eq!(accepted.saved_overview(), ("https://second.invalid/api", 0));
    }

    #[test]
    fn ordinary_save_retains_the_revision_future_settings_and_original_server_key() {
        let prior =
            json!({"path": "/previous/media", "mode": "uploadAll", "includeSubdirectories": true});
        let mut draft = Draft::read(json!({"revision":"generation-1", "serverUrl":"http://localhost/api",
            "hasApiKey":true, "futureSetting":17, "sources":[prior], "defaultExtensions":[".jpg", ".mp4"]})).unwrap();
        let added = draft.add_source();
        draft.sources_mut()[added]["path"] = json!("/some/media");
        let saved = draft.save_payload().unwrap();
        assert_eq!(saved["revision"], "generation-1");
        assert_eq!(saved["futureSetting"], 17);
        assert_eq!(saved["apiKey"], "");
        assert_eq!(saved["sources"][0], prior);
        assert_eq!(saved["sources"][added]["mode"], "uploadNew");
        assert_eq!(saved["sources"][added]["includeSubdirectories"], false);
        assert_eq!(saved["sources"][added]["deleteAfterUpload"], false);
        assert_eq!(
            saved["sources"][added]["extensions"],
            json!([".jpg", ".mp4"])
        );
    }
}
