use serde_json::{Map, Value, json};

/// Keep new configuration fields and the original revision intact when editing a known field.
/// The backend withholds the stored key. A blank replacement preserves it during Save.
#[derive(Default)]
pub struct Draft {
    pub document: Map<String, Value>,
    pub replacement_key: String,
}

impl Draft {
    pub fn read(report: Value) -> Result<Self, &'static str> {
        let Value::Object(mut document) = report else {
            return Err("Invalid profile response");
        };
        let Some(sources) = document.get("sources").and_then(Value::as_array) else {
            return Err("Profile response has no folder list");
        };
        if !document.get("serverUrl").is_some_and(Value::is_string)
            || sources.iter().any(|s| {
                !s.get("path").is_some_and(Value::is_string)
                    || !s.get("mode").is_some_and(Value::is_string)
            })
        {
            return Err("Profile response has an invalid connection or folder");
        }
        document.remove("apiKey");
        Ok(Self {
            document,
            replacement_key: String::new(),
        })
    }

    pub fn sources(&self) -> &[Value] {
        self.document
            .get("sources")
            .and_then(Value::as_array)
            .map_or(&[], Vec::as_slice)
    }
    pub fn sources_mut(&mut self) -> &mut Vec<Value> {
        self.document
            .get_mut("sources")
            .and_then(Value::as_array_mut)
            .expect("checked folder list")
    }

    pub fn add_source(&mut self) -> usize {
        let defaults = self
            .document
            .get("defaultExtensions")
            .cloned()
            .unwrap_or_else(|| json!([]));
        let sources = self.sources_mut();
        sources.push(json!({"path":"","mode":"uploadNew","albumName":"", "includeSubdirectories":true,"deleteAfterUpload":false,"extensions":defaults,"excludeDirectories":[],"excludeFileNames":[]}));
        sources.len() - 1
    }

    pub fn save_payload(&self) -> Result<Value, &'static str> {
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
        if self.sources().iter().any(|source| {
            source["path"]
                .as_str()
                .unwrap_or_default()
                .trim()
                .is_empty()
        }) {
            return Err("Enter a path for each watched folder.");
        }
        let mut document = self.document.clone();
        document.insert("apiKey".into(), Value::String(self.replacement_key.clone()));
        Ok(Value::Object(document))
    }
}

pub fn media_summary(report: &Value) -> String {
    let mut counts = Vec::new();
    for (key, label) in [
        ("uploaded", "uploaded"),
        ("downloaded", "downloaded"),
        ("unchanged", "unchanged"),
        ("pending", "pending"),
        ("deleted", "deleted"),
        ("failed", "failed"),
    ] {
        if let Some(count) = report.get(key).and_then(Value::as_u64) {
            counts.push(format!("{count} {label}"));
        }
    }
    if counts.is_empty() {
        "Scan report received".into()
    } else {
        counts.join("  ·  ")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ordinary_save_retains_the_revision_future_settings_and_original_server_key() {
        let mut draft = Draft::read(json!({"revision":"generation-1", "serverUrl":"http://localhost/api", "hasApiKey":true,"futureSetting":17,"sources":[]})).unwrap();
        draft.add_source();
        draft.sources_mut()[0]["path"] = json!("/some/media");
        let saved = draft.save_payload().unwrap();
        assert_eq!(saved["revision"], "generation-1");
        assert_eq!(saved["futureSetting"], 17);
        assert_eq!(saved["apiKey"], "");
        assert_eq!(saved["sources"][0]["mode"], "uploadNew");
        assert_eq!(saved["sources"][0]["deleteAfterUpload"], false);
    }
}
