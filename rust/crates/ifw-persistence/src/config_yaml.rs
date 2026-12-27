//! Decode captured shipping configuration bytes using the caller's qualified legacy text rules.
use crate::config_validation::{NonPositiveSetting, validate_watch_and_retry};
use sha2::{Digest, Sha256};
use yaml_codec::model::{Config, Immich, Localization, Logging, Retry, Watch};
use yaml_codec::{codec, encoding};

mod local;
mod profiles;
mod server_uri;
mod settings;
mod sources;
pub use local::{LocalConfigError, ServerUrlError};
pub use profiles::{LegacyTextProfile, decode_with_profile};
pub use server_uri::UnresolvedServerUri;
pub use settings::{ApiKeyError, LoggingError};
pub use sources::WatchSourceError;

pub use yaml_codec::codec::{Failure, MAX_FILE_BYTES};

pub use yaml_codec::encoding::Encoding;
pub use yaml_codec::model::{Casing, Source as WatchSource, TextRules};

/// Example credential used by the shipping settings template.
pub const EXAMPLE_API_KEY: &str = "REPLACE_WITH_IMMICH_API_KEY";

/// Settings for inspection, including documents which contained decoding errors.
pub struct DecodedConfig {
    settings: Config,
    original_sha256: [u8; 32],
    encoding: Encoding,
    had_decoding_errors: bool,
}

/// Borrow the original normalized sections without exposing the assessment editor.
#[derive(Clone, Copy)]
pub struct ConfigView<'a> {
    pub immich: &'a Immich,
    pub watch: &'a Watch,
    pub retry: &'a Retry,
    pub logging: &'a Logging,
    pub localization: &'a Localization,
}

impl ConfigView<'_> {
    /// Settings shown by the native editor before any explicit save.
    #[cfg(any(target_os = "linux", windows))]
    pub fn desktop_logging(&self) -> Logging {
        let mut logging = self.logging.clone();
        logging.select_desktop_target();
        logging
    }

    /// Sink selected by the shipping desktop host when starting from the saved profile.
    pub fn worker_log_target(&self) -> &str {
        match self.logging.target() {
            #[cfg(target_os = "linux")]
            "eventLog" => "journald",
            // WPF starts its file provider for a journal target until the editor saves.
            #[cfg(windows)]
            "journald" => "file",
            target => target,
        }
    }

    /// Return the scheduling fields rejected by the shipping runtime validator.
    pub fn scheduling_errors(&self) -> impl Iterator<Item = NonPositiveSetting> {
        validate_watch_and_retry(
            self.watch.batch_interval_seconds,
            self.watch.max_batch_size,
            self.watch.file_ready_timeout_seconds,
            self.retry.max_attempts,
            self.retry.base_delay_milliseconds,
        )
    }
}

impl<'a> From<&'a Config> for ConfigView<'a> {
    fn from(config: &'a Config) -> Self {
        Self {
            immich: &config.immich,
            watch: &config.watch,
            retry: &config.retry,
            logging: &config.logging,
            localization: &config.localization,
        }
    }
}

/// Settings whose original bytes decoded without replacements.
pub struct EditableConfig(DecodedConfig);

/// A source document cannot identify the account used by the sync worker.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AccountScopeError {
    LossyConfiguration,
    MissingServerUrl,
    MissingApiKey,
}

impl std::fmt::Display for AccountScopeError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(match self {
            Self::LossyConfiguration => "configuration contains decoding errors",
            Self::MissingServerUrl => "missing configured server URL",
            Self::MissingApiKey => "missing configured API key",
        })
    }
}

impl std::error::Error for AccountScopeError {}

/// A normalized copy of an editable draft with source and log paths resolved for this host.
/// Resolved path strings grant no authority for subsequent filesystem operations.
pub struct RuntimeConfig {
    settings: Config,
    original_sha256: [u8; 32],
}

impl RuntimeConfig {
    pub fn settings(&self) -> ConfigView<'_> {
        (&self.settings).into()
    }

    /// Serialize exactly the runtime settings that the caller inspects for Save and Apply.
    /// Local settings validation, the Immich access check and writer ownership are separate.
    pub fn prepare_save(&self) -> Result<PreparedConfigSave, Failure> {
        PreparedConfigSave::from_config(&self.settings, self.original_sha256)
    }
}

/// Normalized bytes for an explicit save and the identity of the file they were edited from.
pub struct PreparedConfigSave {
    original_sha256: [u8; 32],
    yaml: Vec<u8>,
}

impl PreparedConfigSave {
    fn from_config(config: &Config, original_sha256: [u8; 32]) -> Result<Self, Failure> {
        let yaml = codec::write(config)?;
        // Writing expands inherited lists and aliases. Even a file within the
        // output byte limit must also fit the reader's node and scalar limits.
        let text = std::str::from_utf8(&yaml).map_err(|_| Failure::InvalidDocument)?;
        codec::parse(text, codec::options(), codec::MAX_TEXT_BYTES)?;
        Ok(Self {
            original_sha256,
            yaml,
        })
    }

    /// SHA-256 of the original file, including its original encoding and byte-order mark.
    pub fn original_sha256(&self) -> [u8; 32] {
        self.original_sha256
    }

    /// Digest of the exact proposed YAML for host authorization and publication recovery.
    pub fn proposed_sha256(&self) -> [u8; 32] {
        Sha256::digest(&self.yaml).into()
    }

    /// Bounded UTF-8 YAML with normalized per-source extensions and the current editing values.
    pub fn yaml(&self) -> &[u8] {
        &self.yaml
    }
}

/// The original byte sequence contained an encoding error and must be preserved.
#[derive(Debug, PartialEq, Eq)]
pub struct LossyDecoding;

impl std::fmt::Display for LossyDecoding {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("cannot edit a configuration containing decoding errors")
    }
}

impl std::error::Error for LossyDecoding {}

impl DecodedConfig {
    /// The shipping worker's database scope for this loaded configuration.
    /// The loader has trimmed both fields. The account codec then strips
    /// trailing URL slashes and hashes the UTF-8 URL, a newline and the key.
    /// No other URL normalization or case folding participates in this identity.
    pub fn sync_account_scope(&self) -> Result<String, AccountScopeError> {
        if self.had_decoding_errors {
            return Err(AccountScopeError::LossyConfiguration);
        }
        let immich = self.settings().immich;
        let url = immich.server_api_url();
        let key = immich.expose_api_key();
        if url.is_empty() {
            return Err(AccountScopeError::MissingServerUrl);
        }
        if key.is_empty() {
            return Err(AccountScopeError::MissingApiKey);
        }
        let mut digest = Sha256::new();
        digest.update(url.trim_end_matches('/').as_bytes());
        digest.update(b"\n");
        digest.update(key.as_bytes());
        use std::fmt::Write;
        let mut scope = String::with_capacity(64);
        for byte in digest.finalize() {
            write!(scope, "{byte:02x}").expect("writing to a String is infallible");
        }
        Ok(scope)
    }

    /// Inspect the five configuration sections.
    ///
    /// ```compile_fail
    /// use ifw_persistence::config_yaml::DecodedConfig;
    /// fn change_demo_source(document: &DecodedConfig) {
    ///     document.settings().clone().mutate();
    /// }
    /// ```
    pub fn settings(&self) -> ConfigView<'_> {
        (&self.settings).into()
    }

    /// SHA-256 of the complete original file, including its byte-order mark.
    pub fn original_sha256(&self) -> [u8; 32] {
        self.original_sha256
    }

    pub fn encoding(&self) -> Encoding {
        self.encoding
    }

    pub fn had_decoding_errors(&self) -> bool {
        self.had_decoding_errors
    }

    pub fn into_editable(self) -> Result<EditableConfig, LossyDecoding> {
        if self.had_decoding_errors {
            return Err(LossyDecoding);
        }
        Ok(EditableConfig(self))
    }

    /// Load a draft for the native settings editor, including its platform log selection.
    /// The source digest still identifies the original bytes for backup and verification.
    #[cfg(any(target_os = "linux", windows))]
    pub fn into_desktop_draft(self) -> Result<EditableConfig, LossyDecoding> {
        let mut draft = self.into_editable()?;
        draft.0.settings.logging.select_desktop_target();
        Ok(draft)
    }
}

impl EditableConfig {
    pub fn document(&self) -> &DecodedConfig {
        &self.0
    }

    /// Copy the editor's URL and API key into the draft used for both the
    /// connection check and serialization. The loaded plaintext policy and
    /// original file digest stay bound to this draft.
    pub fn set_immich_connection(&mut self, server_api_url: &str, api_key: &str) {
        self.0
            .settings
            .immich
            .set_connection_text(server_api_url, api_key);
    }

    /// Update the editing value. Runtime validation checks its permitted range when applying settings.
    pub fn set_retry_max_attempts(&mut self, attempts: i32) {
        self.0.settings.retry.max_attempts = attempts;
    }

    /// Normalize the current draft against the absolute directory containing config.yaml.
    /// The returned model owns the resolved paths. The draft keeps its editing spellings.
    /// Call on the source host with paths admitted for metadata lookup. On Windows a
    /// DOS short name can require querying that volume for its existing long spelling.
    pub fn runtime_settings(
        &self,
        profile_directory: &std::path::Path,
    ) -> Result<RuntimeConfig, Failure> {
        #[cfg(windows)]
        let settings = self
            .0
            .settings
            .runtime_with(profile_directory, |original, name| {
                let path =
                    safe_fs::expand_legacy_config_path(original, std::path::Path::new(&name))
                        .map_err(|_| Failure::InvalidPath)?;
                path.into_os_string()
                    .into_string()
                    .map_err(|_| Failure::InvalidPath)
            })?;
        #[cfg(not(windows))]
        let settings = self.0.settings.runtime(profile_directory)?;
        Ok(RuntimeConfig {
            settings,
            original_sha256: self.0.original_sha256,
        })
    }

    /// Prepare normalized editing values using the shipping writer's field selection.
    /// The output contains the recognized fields and must fit the reader's
    /// document budgets. Preserve the original bytes in the recovery backup for
    /// comments, unknown properties and encoding. Applying or publishing the
    /// result requires separate runtime validation, exclusive ownership and a
    /// check of the original digest.
    pub fn prepare_save(&self) -> Result<PreparedConfigSave, Failure> {
        PreparedConfigSave::from_config(&self.0.settings, self.0.original_sha256)
    }
}

/// Apply shipping decoding, typed assignment order and editing normalization to these bytes.
/// Runtime configuration validation and filesystem admission are separate operations.
pub fn decode(bytes: &[u8], rules: &TextRules) -> Result<DecodedConfig, Failure> {
    if bytes.len() > codec::MAX_FILE_BYTES {
        return Err(Failure::InputBytes);
    }
    let decoded = encoding::read(bytes, codec::MAX_FILE_BYTES, codec::MAX_TEXT_BYTES)?;
    let settings = codec::parse(&decoded.text, codec::options(), codec::MAX_TEXT_BYTES)?;
    Ok(DecodedConfig {
        settings: settings.normalize(rules),
        original_sha256: Sha256::digest(bytes).into(),
        encoding: decoded.encoding,
        had_decoding_errors: decoded.had_errors,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::path::Path;

    #[test]
    fn derives_the_shipping_account_from_the_loaded_fields() {
        let profile = LegacyTextProfile::IcuUnicode15_1;
        for (url, key, expected) in [
            (
                " https://immich.example.invalid/api/// ",
                " RW01-SYNTHETIC-NOT-A-CREDENTIAL ",
                "29975cc6cf48f8943e4321a7c8cf9e3db160d3f68c7331bda0c2b3650c9beb13",
            ),
            (
                "https://immich.example.invalid/api/",
                "RW01-SYNTHETIC-ä-日本語",
                "381bea6e467a882d6f8a4d8ae64caf52b34d3966440bcff7f8684b5910ecc471",
            ),
        ] {
            let bytes = format!("immich: {{serverApiUrl: '{url}', apiKey: '{key}'}}");
            let config = decode_with_profile(bytes.as_bytes(), profile).unwrap();
            assert_eq!(config.sync_account_scope().unwrap(), expected);
        }
        for (bytes, err) in [
            (
                b"immich: {serverApiUrl: ' ', apiKey: demo}".as_slice(),
                AccountScopeError::MissingServerUrl,
            ),
            (
                b"immich: {serverApiUrl: 'https://example.invalid', apiKey: ' '}",
                AccountScopeError::MissingApiKey,
            ),
            (
                b"# \xff\nimmich: {serverApiUrl: 'https://example.invalid', apiKey: demo}",
                AccountScopeError::LossyConfiguration,
            ),
        ] {
            assert_eq!(
                decode_with_profile(bytes, profile)
                    .unwrap()
                    .sync_account_scope(),
                Err(err)
            );
        }
    }

    #[test]
    fn desktop_draft_selects_a_supported_log_target_and_preserves_the_source_digest() {
        let profile = LegacyTextProfile::IcuUnicode15_1;
        let native = if cfg!(windows) {
            "eventLog"
        } else {
            "journald"
        };
        let journal_sink = if cfg!(windows) { "file" } else { "journald" };
        for (stored, core, worker, editor) in [
            ("target: file, ", "file", "file", "file"),
            ("target: JOURNALD, ", "journald", journal_sink, native),
            ("target: eventLog, ", "eventLog", native, native),
            ("target: journal, ", "eventLog", native, native),
            ("", "eventLog", native, native),
        ] {
            let yaml = format!("logging: {{{stored}logDirectory: old-logs}}");
            let source = decode_with_profile(yaml.as_bytes(), profile).unwrap();
            let digest = source.original_sha256();
            assert_eq!(source.settings().logging.target(), core);
            assert_eq!(source.settings().worker_log_target(), worker);
            assert_eq!(source.settings().desktop_logging().target(), editor);
            let draft = source.into_desktop_draft().unwrap();
            assert_eq!(draft.document().settings().logging.target(), editor);
            let saved = draft.prepare_save().unwrap();
            assert_eq!(saved.original_sha256(), digest);
            let reopened = decode_with_profile(saved.yaml(), profile).unwrap();
            assert_eq!(reopened.settings().logging.target(), editor);
            assert_eq!(reopened.settings().worker_log_target(), editor);
            assert_eq!(reopened.settings().logging.log_directory, "old-logs");
        }
    }

    #[test]
    fn connection_edits_keep_the_original_digest_policy_and_prior_runtime_snapshot() {
        let profile = LegacyTextProfile::IcuUnicode15_1;
        let base = std::env::temp_dir();
        for insecure in [true, false] {
            let input = format!(
                "immich: {{serverApiUrl: 'https://old.invalid/api', apiKey: old, allowInsecureHttp: {insecure}}}\nretry: {{maxAttempts: 17}}"
            );
            let original = decode_with_profile(input.as_bytes(), profile).unwrap();
            let digest = original.original_sha256();
            let mut draft = original.into_editable().unwrap();
            let before = draft.runtime_settings(&base).unwrap();
            draft.set_immich_connection("　https://new.invalid/api/\t", " \u{85}X # Y\0Z　");
            let after = draft.runtime_settings(&base).unwrap();
            let saved = after.prepare_save().unwrap();
            let reopened = decode_with_profile(saved.yaml(), profile).unwrap();
            assert_eq!(
                before.settings().immich.server_api_url(),
                "https://old.invalid/api"
            );
            assert!(before.settings().immich.expose_api_key() == "old");
            assert_eq!(saved.original_sha256(), digest);
            for view in [after.settings(), reopened.settings()] {
                assert_eq!(view.immich.server_api_url(), "https://new.invalid/api/");
                assert!(view.immich.expose_api_key() == "X # Y\0Z");
                assert_eq!(view.immich.allow_insecure_http(), insecure);
                assert_eq!(view.retry.max_attempts, 17);
            }
            // Clearing either field must reach the ordinary local validator.
            draft.set_immich_connection(" ", "\n");
            let cleared = draft.runtime_settings(&base).unwrap();
            assert_eq!(cleared.api_key_error(), Some(ApiKeyError::Required));
            assert_eq!(cleared.settings().immich.server_api_url(), "");
            assert!(after.settings().immich.expose_api_key() == "X # Y\0Z");
        }
    }

    #[test]
    fn runtime_save_uses_resolved_paths_and_keeps_the_draft_and_original_identity() {
        let original = b"watch: {sources: [{path: 'unused/../Pictures/'}, {path: ''}]}\nlogging: {logDirectory: 'logs/../Logs'}";
        let profile = LegacyTextProfile::IcuUnicode15_1;
        let mut draft = decode_with_profile(original, profile)
            .unwrap()
            .into_editable()
            .unwrap();
        draft.set_retry_max_attempts(11);
        // A Windows TEMP directory can itself use an 8.3 alias. Use the volume
        // root for this lexical trial. The NTFS fixture checks real aliases.
        let base = std::env::temp_dir()
            .ancestors()
            .last()
            .unwrap()
            .join("ifw-runtime-config-synthetic");
        let runtime = draft.runtime_settings(&base).unwrap();
        let save = runtime.prepare_save().unwrap();
        assert_eq!(save.original_sha256(), draft.document().original_sha256());
        let decoded = decode_with_profile(save.yaml(), profile).unwrap();
        for view in [decoded.settings(), runtime.settings()] {
            let directory =
                base.join("Pictures").display().to_string() + std::path::MAIN_SEPARATOR_STR;
            assert_eq!(view.watch.sources[0].path, directory);
            assert_eq!(view.watch.sources[1].path, "");
            assert_eq!(
                view.logging.log_directory,
                base.join("Logs").to_str().unwrap()
            );
            assert_eq!(view.retry.max_attempts, 11);
        }
        assert_eq!(
            draft.document().settings().watch.sources[0].path,
            "unused/../Pictures/"
        );
        assert_eq!(
            draft.document().settings().logging.log_directory,
            "logs/../Logs"
        );
    }

    #[test]
    fn runtime_refuses_a_relative_profile_and_bounds_the_total_resolved_paths() {
        let yaml = format!("watch:\n  sources:\n{}", "    - path: Photos\n".repeat(300));
        let draft = decode_with_profile(yaml.as_bytes(), LegacyTextProfile::IcuUnicode15_1)
            .unwrap()
            .into_editable()
            .unwrap();
        assert_eq!(
            draft.runtime_settings(Path::new("relative")).err(),
            Some(Failure::InvalidPath)
        );
        let mut deep = std::env::temp_dir();
        for _ in 0..10 {
            deep.push("a".repeat(120));
        }
        assert_eq!(draft.runtime_settings(&deep).err(), Some(Failure::Budget));
        assert_eq!(
            draft.document().settings().watch.sources[299].path,
            "Photos"
        );
    }

    #[test]
    fn prepares_normalized_utf8_and_keeps_the_original_file_identity() {
        let source = "# original\nwatch:\n  extensions: [JPG]\n  sources:\n  - &first {path: Pictures, albumName: '�', futureNested: old}\n  - *first\nfutureRoot: v2\n";
        let mut original = vec![0xff, 0xfe];
        original.extend(source.encode_utf16().flat_map(u16::to_le_bytes));
        let profile = LegacyTextProfile::IcuUnicode15_1;
        let mut editing = decode_with_profile(&original, profile)
            .unwrap()
            .into_editable()
            .unwrap();
        editing.set_retry_max_attempts(7);
        let save = editing.prepare_save().unwrap();
        assert_eq!(
            save.original_sha256(),
            <[u8; 32]>::from(Sha256::digest(&original))
        );
        let text = std::str::from_utf8(save.yaml()).unwrap();
        assert!(
            !text.contains("futureNested")
                && !text.contains("futureRoot")
                && !text.contains("# original")
        );
        assert!(!text.starts_with('\u{feff}'));
        assert_eq!(text.matches("albumName: '�'").count(), 2);
        assert_eq!(text.matches("extensions:").count(), 2);
        let reopened = decode_with_profile(save.yaml(), profile).unwrap();
        assert_eq!(reopened.settings().retry.max_attempts, 7);
        for source in &reopened.settings().watch.sources {
            assert_eq!(source.path, "Pictures");
            assert_eq!(source.extensions(), &[".jpg"]);
        }
        let identical = reopened.into_editable().unwrap().prepare_save().unwrap();
        assert_eq!(identical.yaml(), save.yaml());
        assert_ne!(identical.original_sha256(), save.original_sha256());
    }

    #[test]
    fn equivalent_saves_retain_different_digests_for_a_same_length_comment_edit() {
        let save = |input: &[u8]| {
            decode_with_profile(input, LegacyTextProfile::IcuUnicode15_1)
                .unwrap()
                .into_editable()
                .unwrap()
                .prepare_save()
                .unwrap()
        };
        let before = save(b"{} # A");
        let after = save(b"{} # B");
        assert_eq!(before.yaml(), after.yaml());
        assert_ne!(before.original_sha256(), after.original_sha256());
    }

    #[test]
    fn refuses_an_expanded_save_that_would_exceed_the_reader_or_writer_limits() {
        let extensions = (0..12)
            .map(|i| format!("\"{}{}\"", "x".repeat(160), i))
            .collect::<Vec<_>>()
            .join(",");
        for (sources, expected) in [(78, Failure::Budget), (160, Failure::OutputBytes)] {
            let folders = (0..sources)
                .map(|i| format!("    - path: folder-{i}\n"))
                .collect::<String>();
            let input = format!("watch:\n  extensions: [{extensions}]\n  sources:\n{folders}");
            let editing = decode_with_profile(input.as_bytes(), LegacyTextProfile::IcuUnicode15_1)
                .unwrap()
                .into_editable()
                .unwrap();
            assert_eq!(editing.prepare_save().err(), Some(expected));
            assert_eq!(
                editing.document().original_sha256(),
                <[u8; 32]>::from(Sha256::digest(input.as_bytes()))
            );
        }
    }

    // These numeric/encoding cases do not use a locale-sensitive mapping.
    fn rules() -> TextRules {
        let casing = serde_json::from_value(serde_json::json!({
            "scalars": 1_112_064, "contextBatches": 272, "lower": [], "ordinal": [], "whitespace": []
        })).unwrap();
        TextRules::from_reference(casing).unwrap()
    }

    #[test]
    fn sources_share_inherited_extensions_and_keep_their_overrides() {
        let yaml = b"watch:\n  extensions: [jpg, png]\n  sources:\n    - path: a\n    - {path: b, extensions: []}\n    - {path: c, extensions: [tif]}";
        let doc = decode_with_profile(yaml, LegacyTextProfile::IcuUnicode15_1).unwrap();
        let sources = &doc.settings().watch.sources;
        assert_eq!(sources[0].extensions(), &[".jpg", ".png"]);
        assert!(std::ptr::eq(
            sources[0].extensions(),
            sources[1].extensions()
        ));
        assert_eq!(sources[2].extensions(), &[".tif"]);
    }

    #[test]
    fn validates_typed_scheduling_fields_and_legacy_defaults() {
        let rules = rules();
        let explicit = decode(
            b"watch: {batchIntervalSeconds: 0, fileReadyTimeoutSeconds: -1}\nretry: {baseDelayMilliseconds: 0}",
            &rules,
        )
        .unwrap();
        assert!(explicit.settings().scheduling_errors().eq([
            NonPositiveSetting::BatchIntervalSeconds,
            NonPositiveSetting::FileReadyTimeoutSeconds,
            NonPositiveSetting::BaseDelayMilliseconds,
        ]));
        assert_eq!(
            decode(b"{}", &rules)
                .unwrap()
                .settings()
                .scheduling_errors()
                .count(),
            0
        );
    }

    #[test]
    fn identifies_exact_utf16_bytes_through_a_valid_edit() {
        let rules = rules();
        let yaml = "# sample\r\nretry: {maxAttempts: 7}\r\n";
        let mut bytes = vec![0xff, 0xfe];
        bytes.extend(yaml.encode_utf16().flat_map(u16::to_le_bytes));
        let doc = decode(&bytes, &rules).unwrap();
        assert!(matches!(doc.encoding(), Encoding::Utf16Le));
        assert!(!doc.had_decoding_errors());
        assert_eq!(doc.settings().retry.max_attempts, 7);
        assert_ne!(
            doc.original_sha256(),
            decode(yaml.as_bytes(), &rules).unwrap().original_sha256()
        );
        let mut editable = doc.into_editable().unwrap();
        editable.set_retry_max_attempts(8);
        assert_eq!(editable.document().settings().retry.max_attempts, 8);
        assert_eq!(
            editable.document().original_sha256(),
            <[u8; 32]>::from(Sha256::digest(&bytes))
        );
    }

    #[test]
    fn encoding_replacement_allows_inspection_and_refuses_editing() {
        let rules = rules();
        let doc = decode(b"# \xff\nretry: {maxAttempts: 7}\n", &rules).unwrap();
        assert_eq!(doc.settings().retry.max_attempts, 7);
        assert!(doc.had_decoding_errors());
        assert!(matches!(doc.into_editable(), Err(LossyDecoding)));
        let literal = decode("# �\nretry: {maxAttempts: 7}".as_bytes(), &rules).unwrap();
        assert!(literal.into_editable().is_ok());
    }

    #[test]
    fn rejects_invalid_earlier_typed_occurrences_and_a_non_mapping_document() {
        let rules = rules();
        assert!(decode(b"retry: {maxAttempts: broken, maxAttempts: 1}", &rules).is_err());
        assert_eq!(
            decode(b"retry: {maxAttempts: 0, maxAttempts: 1}", &rules)
                .unwrap()
                .settings()
                .retry
                .max_attempts,
            1
        );
        assert!(decode(b"null", &rules).is_err());
        assert!(matches!(
            decode(&vec![b' '; codec::MAX_FILE_BYTES + 1], &rules),
            Err(Failure::InputBytes)
        ));
    }
}
