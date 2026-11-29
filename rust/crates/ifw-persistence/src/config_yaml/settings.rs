//! Local API-key and logging checks on the normalized Save and Apply settings.

use super::RuntimeConfig;
use std::fmt;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ApiKeyError {
    Required,
    Placeholder,
}

impl fmt::Display for ApiKeyError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::Required => "immich.apiKey is required.",
            Self::Placeholder => "immich.apiKey must be replaced with a real Immich API key.",
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum LoggingError {
    MissingLevel,
    MissingDirectory,
    RelativeDirectory,
}

impl fmt::Display for LoggingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::MissingLevel => "logging.level is required.",
            Self::MissingDirectory => {
                "logging.logDirectory is required when logging.target is 'file'."
            }
            Self::RelativeDirectory => "logging.logDirectory must be an absolute path.",
        })
    }
}

impl RuntimeConfig {
    /// Check the normalized key for the two conditions reported by the shipping settings validator.
    pub fn api_key_error(&self) -> Option<ApiKeyError> {
        match self.settings.immich.expose_api_key() {
            "" => Some(ApiKeyError::Required),
            "REPLACE_WITH_IMMICH_API_KEY" => Some(ApiKeyError::Placeholder),
            _ => None,
        }
    }

    /// Return logging diagnostics in shipping order. Checking a path's spelling performs no I/O.
    pub fn logging_errors(&self) -> impl Iterator<Item = LoggingError> {
        let logging = &self.settings.logging;
        let level = logging
            .level()
            .is_empty()
            .then_some(LoggingError::MissingLevel);
        let directory = if logging.target() != "file" {
            None
        } else if logging.log_directory.is_empty() {
            Some(LoggingError::MissingDirectory)
        } else if !fully_qualified(&logging.log_directory) {
            Some(LoggingError::RelativeDirectory)
        } else {
            None
        };
        [level, directory].into_iter().flatten()
    }
}

#[cfg(not(windows))]
fn fully_qualified(value: &str) -> bool {
    std::path::Path::new(value).is_absolute()
}

#[cfg(windows)]
fn fully_qualified(value: &str) -> bool {
    // Match Path.IsPathFullyQualified, including NT and UNC namespaces.
    // A single leading separator and D:relative both depend on drive context.
    match value.as_bytes() {
        [b'/' | b'\\', b'/' | b'\\' | b'?', ..] => true,
        [drive, b':', b'/' | b'\\', ..] => drive.is_ascii_alphabetic(),
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config_yaml::{LegacyTextProfile, decode_with_profile};

    fn runtime(document: &str) -> RuntimeConfig {
        decode_with_profile(document.as_bytes(), LegacyTextProfile::IcuUnicode15_1)
            .unwrap()
            .into_editable()
            .unwrap()
            .runtime_settings(&std::env::temp_dir())
            .unwrap()
    }

    #[test]
    fn normalized_keys_reject_only_missing_values_and_the_exact_placeholder() {
        let settings = runtime(
            "immich: {serverApiUrl: ' https://synthetic.invalid/api ', allowInsecureHttp: true}",
        );
        assert_eq!(settings.api_key_error(), Some(ApiKeyError::Required));
        let server = settings.settings().immich;
        assert_eq!(server.server_api_url(), "https://synthetic.invalid/api");
        assert!(server.allow_insecure_http());
        assert!(!format!("{server:?}").contains("synthetic.invalid"));
        let key = runtime("immich: {apiKey: '  synthetic-value  '}");
        assert_eq!(key.settings().immich.expose_api_key(), "synthetic-value");
        assert!(!format!("{:?}", key.settings().immich).contains("synthetic-value"));

        for (quoted, expected) in [
            ("null", Some(ApiKeyError::Required)),
            (r#""\u0085\u2003""#, Some(ApiKeyError::Required)),
            (
                r#""\u00A0REPLACE_WITH_IMMICH_API_KEY\u3000""#,
                Some(ApiKeyError::Placeholder),
            ),
            ("'REPLACE_WITH_IMMICH_API_KeY'", None),
            (r#""\u200B""#, None),
            (r#""middle\u000Aline""#, None),
            ("'synthetic-value'", None),
        ] {
            let config = runtime(&format!("immich: {{apiKey: {quoted}}}"));
            assert_eq!(config.api_key_error(), expected);
        }
    }

    #[test]
    fn logging_checks_use_the_normalized_section_and_accept_custom_levels() {
        let default = runtime("logging: {level: null, target: ' INVALID '}");
        assert_eq!(default.settings().logging.level(), "Information");
        assert_eq!(default.settings().logging.target(), "eventLog");
        assert!(default.logging_errors().next().is_none());

        let file = runtime(r#"logging: {level: "\u3000", target: ' fiLE ', logDirectory: '  '}"#);
        assert_eq!(file.settings().logging.target(), "file");
        assert!(std::path::Path::new(&file.settings().logging.log_directory).ends_with("logs"));
        assert!(file.logging_errors().eq([LoggingError::MissingLevel]));

        let custom =
            runtime("logging: {level: ' custom ', target: FILE, logDirectory: 'absent/../unused'}");
        assert_eq!(custom.settings().logging.level(), "custom");
        assert!(custom.logging_errors().next().is_none());
    }

    #[test]
    fn file_directory_diagnostics_follow_the_level_and_only_apply_to_file_logging() {
        // NormalizeForRuntime ordinarily fills and resolves the directory before validation.
        // Exercise the validator's two directory diagnostics with the same direct model
        // changes used by the shipping AppConfigValidator tests.
        let mut file = runtime("logging: {level: '  ', target: file}");
        for (path, expected) in [
            ("", LoggingError::MissingDirectory),
            ("relative", LoggingError::RelativeDirectory),
        ] {
            file.settings.logging.log_directory = path.to_owned();
            assert!(
                file.logging_errors()
                    .eq([LoggingError::MissingLevel, expected])
            );
        }
        let mut system = runtime("logging: {target: eventLog}");
        system.settings.logging.log_directory.clear();
        assert!(system.logging_errors().next().is_none());
    }

    #[test]
    fn fully_qualified_logging_paths_use_the_current_platform_rules() {
        for relative in ["", "logs", "D:logs"] {
            assert!(!fully_qualified(relative));
        }
        #[cfg(windows)]
        {
            for absolute in [
                r"D:\logs",
                "D:/logs",
                r"\\host\share",
                r"\\?\D:\logs",
                r"\??\D:\logs",
            ] {
                assert!(fully_qualified(absolute));
            }
            for relative in ["/logs", r"\logs", "0:/logs"] {
                assert!(!fully_qualified(relative));
            }
        }
        #[cfg(not(windows))]
        {
            assert!(fully_qualified("/logs"));
            assert!(!fully_qualified(r"D:\logs"));
        }
    }
}
