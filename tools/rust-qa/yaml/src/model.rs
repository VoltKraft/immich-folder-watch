//! Legacy editing defaults and normalization, independent of filesystem authority.

pub(crate) mod writable;

use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use std::path::Path;
#[cfg(not(windows))]
use std::path::{Component, PathBuf};
use std::sync::Arc;

// The shipping typed reader assigns each occurrence as it reads it. An earlier
// malformed value still fails even when a later property would replace it.
macro_rules! legacy_mapping {
    ($visibility:vis struct $name:ident { $( $field:ident : $ty:ty => $key:literal ),* $(,)? }) => {
        #[derive(Default)]
        $visibility struct $name {
            $($field: $ty,)*
        }

        impl<'de> Deserialize<'de> for $name {
            fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
                struct Properties;
                impl<'de> serde::de::Visitor<'de> for Properties {
                    type Value = $name;

                    fn expecting(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                        formatter.write_str("a configuration mapping")
                    }

                    fn visit_map<A: serde::de::MapAccess<'de>>(self, mut map: A) -> Result<$name, A::Error> {
                        let mut section = $name::default();
                        while let Some(key) = map.next_key::<String>()? {
                            match key.as_str() {
                                $($key => section.$field = map.next_value()?,)*
                                _ => { map.next_value::<serde::de::IgnoredAny>()?; }
                            }
                        }
                        Ok(section)
                    }
                }

                deserializer.deserialize_map(Properties)
            }
        }
    };
}

legacy_mapping! {
    pub struct RawConfig {
        immich: Option<RawImmich> => "immich",
        watch: Option<RawWatch> => "watch",
        retry: Option<RawRetry> => "retry",
        logging: Option<RawLogging> => "logging",
        localization: Option<RawLocalization> => "localization",
    }
}

legacy_mapping! {
    struct RawImmich {
        allow_insecure_http: RawFlag => "allowInsecureHttp",
        server_api_url: RawText => "serverApiUrl",
        api_key: RawText => "apiKey",
    }
}

legacy_mapping! {
    struct RawWatch {
        sources: Option<Vec<Option<RawSource>>> => "sources",
        transfer_order: RawText => "transferOrder",
        extensions: Option<Vec<RawText>> => "extensions",
        batch_interval_seconds: RawInteger => "batchIntervalSeconds",
        max_batch_size: RawInteger => "maxBatchSize",
        file_ready_timeout_seconds: RawInteger => "fileReadyTimeoutSeconds",
    }
}

legacy_mapping! {
    struct RawSource {
        path: RawText => "path",
        album_name: RawText => "albumName",
        include_subdirectories: RawFlag => "includeSubdirectories",
        extensions: Option<Vec<RawText>> => "extensions",
        exclude_directories: Option<Vec<RawText>> => "excludeDirectories",
        exclude_file_names: Option<Vec<RawText>> => "excludeFileNames",
        sync_mode: RawText => "syncMode",
        delete_after_upload: RawFlag => "deleteAfterUpload",
    }
}

legacy_mapping! {
    struct RawRetry {
        max_attempts: RawInteger => "maxAttempts",
        base_delay_milliseconds: RawInteger => "baseDelayMilliseconds",
    }
}

// Direct string deserialization retains the spelling of untagged scalar values.
// The structural reader has already validated the document before marking a
// recognized property's explicit numeric or Boolean tag.
enum Scalar {
    Null,
    Text(String, bool),
    Int(i32),
    Bool(bool),
    Float(f64),
    Other(String),
}

impl Scalar {
    fn read<'de, D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let serde_saphyr::Tagged(value, tag) =
            serde_saphyr::Tagged::<Option<String>>::deserialize(deserializer)?;
        let invalid = || serde::de::Error::custom("invalid configuration scalar");
        // An alias replays the value assigned to its defining property. An
        // integer stored in an album name therefore reaches later uses as text.
        if let Some((kind @ ("bool" | "int" | "float" | "string" | "implicit"), property)) =
            tag.as_deref().and_then(|t| t.split_once(':'))
        {
            let typed = match (kind, value) {
                ("implicit", None) => Some(Self::Null),
                ("implicit", Some(text)) => Some(Self::Text(text, false)),
                ("string", Some(text)) => Some(Self::Text(text, true)),
                ("int", Some(text)) => legacy_integer(&text).map(Self::Int),
                ("bool", Some(text)) => legacy_flag(&text, false).map(Self::Bool),
                ("float", Some(text)) => legacy_float(&text).map(Self::Float),
                _ => None,
            }
            .ok_or_else(invalid)?;
            return match property {
                "text" => Ok(typed
                    .text()
                    .map_or(Self::Null, |value| Self::Text(value, true))),
                "integer" => typed.integer().map(Self::Int).ok_or_else(invalid),
                "boolean" => typed.flag().map(Self::Bool).ok_or_else(invalid),
                _ => Err(invalid()),
            };
        }
        Ok(match (tag.as_deref(), value) {
            (_, None) => Self::Null,
            (Some("tag:yaml.org,2002:str"), Some(text)) => Self::Text(text, true),
            (None | Some("!"), Some(text)) => Self::Text(text, false),
            (_, Some(text)) => Self::Other(text),
        })
    }

    fn text(self) -> Option<String> {
        match self {
            Self::Null => None,
            Self::Text(text, _) | Self::Other(text) => Some(text),
            Self::Int(number) => Some(number.to_string()),
            Self::Bool(value) => Some(if value { "True" } else { "False" }.into()),
            Self::Float(value) => Some(float_text(value)),
        }
    }

    fn integer(self) -> Option<i32> {
        match self {
            Self::Null => Some(0),
            Self::Int(value) => Some(value),
            Self::Bool(value) => Some(i32::from(value)),
            Self::Text(text, true) => text.trim().parse().ok(),
            Self::Text(text, false) => legacy_integer(&text),
            Self::Float(value) => {
                let rounded = value.round_ties_even();
                (f64::from(i32::MIN)..=f64::from(i32::MAX))
                    .contains(&rounded)
                    .then_some(rounded as i32)
            }
            Self::Other(_) => None,
        }
    }

    fn flag(self) -> Option<bool> {
        match self {
            Self::Null => Some(false),
            Self::Bool(value) => Some(value),
            Self::Int(value) => Some(value != 0),
            Self::Float(value) => Some(value != 0.0),
            Self::Text(text, tagged_string) => legacy_flag(&text, tagged_string),
            Self::Other(_) => None,
        }
    }
}

#[derive(Default)]
struct RawText(Option<String>);

impl<'de> Deserialize<'de> for RawText {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        Ok(Self(Scalar::read(deserializer)?.text()))
    }
}

// YamlDotNet supplies its own NumberFormatInfo to Double.Parse. Its group
// separator is allowed in the integral part after the first digit.
fn legacy_float(text: &str) -> Option<f64> {
    let text = text.trim_ascii();
    let unsigned = text.strip_prefix(['+', '-']).unwrap_or(text);
    if unsigned.eq_ignore_ascii_case(".inf") {
        return Some(if text.starts_with('-') {
            f64::NEG_INFINITY
        } else {
            f64::INFINITY
        });
    }
    if unsigned.eq_ignore_ascii_case(".nan") {
        return Some(f64::NAN);
    }
    if !text
        .bytes()
        .all(|b| matches!(b, b'0'..=b'9' | b'.' | b'+' | b'-' | b'e' | b'E' | b'_'))
    {
        return None;
    }
    if !text.contains('_') {
        return text.parse().ok();
    }
    let integer_end = unsigned.find(['.', 'e', 'E']).unwrap_or(unsigned.len());
    if !unsigned.as_bytes().first().is_some_and(u8::is_ascii_digit)
        || unsigned[integer_end..].contains('_')
    {
        return None;
    }
    text.replace('_', "").parse().ok()
}

// .NET 10 general-format Double uses shortest round-trip digits and switches
// to an uppercase, signed exponent outside its fixed-point range.
fn float_text(value: f64) -> String {
    if value.is_nan() {
        return "NaN".to_owned();
    }
    if value.is_infinite() {
        return if value.is_sign_negative() {
            "-Infinity"
        } else {
            "Infinity"
        }
        .to_owned();
    }
    let scientific = format!("{value:e}");
    let (mantissa, exponent) = scientific.split_once('e').expect("finite float exponent");
    let exponent: i32 = exponent.parse().expect("formatted exponent");
    if (-4..17).contains(&exponent) {
        value.to_string()
    } else {
        format!("{mantissa}E{exponent:+03}")
    }
}

// A missing integer keeps its C# class initializer. An explicit null assigns zero.
#[derive(Default)]
struct RawInteger(Option<i32>);

fn legacy_integer(text: &str) -> Option<i32> {
    let (negative, digits) = match text.as_bytes().first() {
        Some(b'-') => (true, &text[1..]),
        Some(b'+') => (false, &text[1..]),
        _ => (false, text),
    };
    let magnitude = if digits.starts_with('0') && digits.len() > 1 {
        let (radix, suffix) = match digits.as_bytes()[1] {
            b'b' => (2, &digits[2..]),
            b'x' => (16, &digits[2..]),
            _ => (8, &digits[1..]),
        };
        u64::from_str_radix(&suffix.replace('_', ""), radix).ok()?
    } else {
        // YamlDotNet treats each following decimal component as a base-60 digit.
        let mut number = 0u64;
        for (i, component) in digits.split(':').enumerate() {
            let part = component.replace('_', "");
            let part = part.trim_ascii().parse::<u64>().ok()?;
            if i != 0 && part >= 60 {
                return None;
            }
            number = number.checked_mul(60)?.checked_add(part)?;
        }
        number
    };
    let number = i64::try_from(magnitude).ok()?;
    i32::try_from(if negative { -number } else { number }).ok()
}

impl<'de> Deserialize<'de> for RawInteger {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let number = Scalar::read(deserializer)?.integer();
        number
            .map(|n| Self(Some(n)))
            .ok_or_else(|| serde::de::Error::custom("invalid legacy configuration integer"))
    }
}

fn legacy_flag(text: &str, tagged_string: bool) -> Option<bool> {
    let value = if tagged_string {
        text.trim()
    } else {
        text.strip_suffix('\n').unwrap_or(text)
    };
    match (value.to_ascii_lowercase().as_str(), tagged_string) {
        ("true", _) | ("y" | "yes" | "on", false) => Some(true),
        ("false", _) | ("n" | "no" | "off", false) => Some(false),
        _ => None,
    }
}

#[derive(Default)]
struct RawFlag(bool);

impl<'de> Deserialize<'de> for RawFlag {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let value = Scalar::read(deserializer)?.flag();
        value
            .map(Self)
            .ok_or_else(|| serde::de::Error::custom("invalid legacy configuration boolean"))
    }
}

legacy_mapping! {
    struct RawLogging {
        level: RawText => "level",
        target: RawText => "target",
        log_directory: RawText => "logDirectory",
    }
}

legacy_mapping! {
    struct RawLocalization {
        language: RawText => "language",
    }
}

#[derive(Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Config {
    pub immich: Immich,
    pub watch: Watch,
    pub retry: Retry,
    pub logging: Logging,
    pub localization: Localization,
}

impl fmt::Debug for Config {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("Config")
            .field("source_count", &self.watch.sources.len())
            .finish_non_exhaustive()
    }
}

#[derive(Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Immich {
    allow_insecure_http: bool,
    server_api_url: String,
    api_key: String,
}

impl Immich {
    /// Apply the two text fields from the desktop connection editor. The HTTP
    /// opt-in comes from the loaded configuration and is preserved.
    pub fn set_connection_text(&mut self, server_api_url: &str, api_key: &str) {
        self.server_api_url = server_api_url.trim().to_owned();
        self.api_key = api_key.trim().to_owned();
    }

    /// The normalized server URL as configured, before endpoint validation.
    pub fn server_api_url(&self) -> &str {
        &self.server_api_url
    }

    pub fn allow_insecure_http(&self) -> bool {
        self.allow_insecure_http
    }

    /// Borrow the normalized credential for validation or an authenticated request.
    /// Keep this value out of diagnostics and logs.
    pub fn expose_api_key(&self) -> &str {
        &self.api_key
    }
}

impl fmt::Debug for Immich {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("Immich")
            .field("allow_insecure_http", &self.allow_insecure_http)
            .finish_non_exhaustive()
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Watch {
    pub sources: Vec<Source>,
    transfer_order: String,
    extensions: Vec<String>,
    pub batch_interval_seconds: i32,
    pub max_batch_size: i32,
    pub file_ready_timeout_seconds: i32,
}

impl Watch {
    pub fn transfer_order(&self) -> &str {
        &self.transfer_order
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Source {
    pub path: String,
    album_name: String,
    include_subdirectories: bool,
    #[serde(
        serialize_with = "<[String]>::serialize",
        deserialize_with = "read_extensions"
    )]
    extensions: Arc<[String]>,
    exclude_directories: Vec<String>,
    exclude_file_names: Vec<String>,
    sync_mode: String,
    delete_after_upload: bool,
}

fn read_extensions<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Arc<[String]>, D::Error> {
    Vec::<String>::deserialize(input).map(Arc::from)
}

impl Source {
    /// Preserve the source's serialized settings when checking a previous named album.
    pub fn with_album_name(&self, name: &str) -> Self {
        Self {
            album_name: name.to_owned(),
            ..self.clone()
        }
    }

    pub fn include_subdirectories(&self) -> bool {
        self.include_subdirectories
    }

    pub fn exclude_directories(&self) -> &[String] {
        &self.exclude_directories
    }

    pub fn exclude_file_names(&self) -> &[String] {
        &self.exclude_file_names
    }

    pub fn delete_after_upload(&self) -> bool {
        self.delete_after_upload
    }

    pub fn album_name(&self) -> &str {
        &self.album_name
    }

    pub fn sync_mode(&self) -> &str {
        &self.sync_mode
    }

    /// Normalized extensions, including inherited watch defaults.
    pub fn extensions(&self) -> &[String] {
        &self.extensions
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Retry {
    pub max_attempts: i32,
    pub base_delay_milliseconds: i32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Logging {
    level: String,
    target: String,
    pub log_directory: String,
}

impl Logging {
    pub fn level(&self) -> &str {
        &self.level
    }

    pub fn target(&self) -> &str {
        &self.target
    }

    /// Select the target offered by the native editor when loading this profile.
    #[cfg(any(target_os = "linux", windows))]
    pub fn select_desktop_target(&mut self) {
        let system = if cfg!(windows) {
            "eventLog"
        } else {
            "journald"
        };
        if self.target != "file" && self.target != system {
            system.clone_into(&mut self.target);
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Localization {
    pub language: String,
}

/// Per-run development reference only: no universal casing table is embedded.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Casing {
    pub scalars: usize,
    pub context_batches: usize,
    lower: Vec<(u32, u32)>,
    ordinal: Vec<(u32, u32)>,
    whitespace: Vec<u32>,
}

pub struct TextRules {
    lower: BTreeMap<char, char>,
    ordinal: BTreeMap<char, char>,
    whitespace: BTreeSet<char>,
}

impl TextRules {
    pub fn from_reference(reference: Casing) -> Result<Self, &'static str> {
        fn map(pairs: Vec<(u32, u32)>) -> Result<BTreeMap<char, char>, &'static str> {
            if pairs.len() > 10_000 || pairs.windows(2).any(|pair| pair[0].0 >= pair[1].0) {
                return Err("invalid native casing reference order");
            }
            pairs
                .into_iter()
                .map(|(from, to)| {
                    Ok((
                        char::from_u32(from).ok_or("invalid casing scalar")?,
                        char::from_u32(to).ok_or("invalid casing scalar")?,
                    ))
                })
                .collect()
        }
        if reference.scalars != 1_112_064 || reference.context_batches != 272 {
            return Err("incomplete native string-operation reference");
        }
        Ok(Self {
            lower: map(reference.lower)?,
            ordinal: map(reference.ordinal)?,
            whitespace: reference
                .whitespace
                .into_iter()
                .map(|value| char::from_u32(value).ok_or("invalid trim scalar"))
                .collect::<Result<_, _>>()?,
        })
    }

    fn trim<'a>(&self, value: &'a str) -> &'a str {
        value.trim_matches(|value| self.whitespace.contains(&value))
    }

    fn text(&self, value: RawText, default: &str) -> String {
        self.trim(value.0.as_deref().unwrap_or(default)).to_owned()
    }

    /// Representative of this scalar in the selected .NET OrdinalIgnoreCase table.
    pub fn ordinal_scalar(&self, value: char) -> char {
        self.ordinal.get(&value).copied().unwrap_or(value)
    }

    /// Simple invariant lowercase for a single scalar in this reference profile.
    pub fn lowercase_scalar(&self, value: char) -> char {
        self.lower.get(&value).copied().unwrap_or(value)
    }

    fn key(&self, value: &str) -> String {
        value
            .chars()
            .map(|value| self.ordinal_scalar(value))
            .collect()
    }

    fn choice(&self, value: RawText, choices: &[&str], default: &str) -> String {
        let key = self.key(self.trim(value.0.as_deref().unwrap_or_default()));
        choices
            .iter()
            .find(|value| self.key(value) == key)
            .copied()
            .unwrap_or(default)
            .to_owned()
    }

    fn list(&self, values: Option<Vec<RawText>>, extensions: bool) -> Vec<String> {
        let mut seen = BTreeSet::new();
        values
            .unwrap_or_default()
            .into_iter()
            .filter_map(|item| item.0)
            .filter_map(|value| {
                let value = self.trim(&value);
                if value.is_empty() {
                    return None;
                }
                let mut normalized: String = if extensions {
                    value
                        .chars()
                        .map(|value| self.lowercase_scalar(value))
                        .collect()
                } else {
                    value.to_owned()
                };
                if extensions && !normalized.starts_with('.') {
                    normalized.insert(0, '.');
                }
                seen.insert(self.key(&normalized)).then_some(normalized)
            })
            .collect()
    }
}

impl RawConfig {
    #[cfg(any(target_os = "linux", windows))]
    pub(crate) fn startup_language(self) -> Option<String> {
        self.localization.and_then(|settings| settings.language.0)
    }

    pub fn normalize(self, rules: &TextRules) -> Config {
        let immich = self.immich.unwrap_or_default();
        let watch = self.watch.unwrap_or_default();
        let retry = self.retry.unwrap_or_default();
        let logging = self.logging.unwrap_or_default();
        let localization = self.localization.unwrap_or_default();
        let legacy: Arc<[String]> = rules.list(watch.extensions, true).into();
        let sources = watch
            .sources
            .unwrap_or_default()
            .into_iter()
            .flatten()
            .map(|source| {
                let extensions = rules.list(source.extensions, true);
                Source {
                    path: rules.text(source.path, ""),
                    album_name: rules.text(source.album_name, ""),
                    include_subdirectories: source.include_subdirectories.0,
                    extensions: if extensions.is_empty() {
                        legacy.clone()
                    } else {
                        extensions.into()
                    },
                    exclude_directories: rules.list(source.exclude_directories, false),
                    exclude_file_names: rules.list(source.exclude_file_names, false),
                    sync_mode: rules.choice(source.sync_mode, &["uploadAll", "sync"], "uploadNew"),
                    delete_after_upload: source.delete_after_upload.0,
                }
            })
            .collect();
        let language = rules.text(localization.language, "auto");
        let log_directory = rules.text(logging.log_directory, "logs");
        Config {
            immich: Immich {
                allow_insecure_http: immich.allow_insecure_http.0,
                server_api_url: rules.text(immich.server_api_url, ""),
                api_key: rules.text(immich.api_key, ""),
            },
            watch: Watch {
                sources,
                transfer_order: rules.choice(watch.transfer_order, &["oldestFirst"], "newestFirst"),
                extensions: Vec::new(),
                batch_interval_seconds: watch.batch_interval_seconds.0.unwrap_or(5),
                max_batch_size: watch.max_batch_size.0.unwrap_or(25),
                file_ready_timeout_seconds: watch.file_ready_timeout_seconds.0.unwrap_or(30),
            },
            retry: Retry {
                max_attempts: retry.max_attempts.0.unwrap_or(5),
                base_delay_milliseconds: retry.base_delay_milliseconds.0.unwrap_or(500),
            },
            logging: Logging {
                level: rules.text(logging.level, "Information"),
                target: rules.choice(
                    logging.target,
                    &["eventLog", "file", "journald"],
                    "eventLog",
                ),
                log_directory: if log_directory.is_empty() {
                    "logs".to_owned()
                } else {
                    log_directory
                },
            },
            localization: Localization {
                language: if language.is_empty() {
                    "auto".to_owned()
                } else {
                    language
                },
            },
        }
    }
}

impl Config {
    /// Resolve the draft's paths for the native host without opening the configured directories.
    pub fn runtime(&self, profile: &Path) -> Result<Self, crate::codec::Failure> {
        self.runtime_with(profile, |_, resolved| Ok(resolved))
    }

    /// Apply the host's name expansion to the absolute profile directory and each
    /// nonempty resolved field. The editing model retains its original spellings.
    pub fn runtime_with(
        &self,
        profile: &Path,
        expand: impl Fn(&Path, String) -> Result<String, crate::codec::Failure>,
    ) -> Result<Self, crate::codec::Failure> {
        use crate::codec::{Failure, MAX_TEXT_BYTES};
        let base = profile.to_str().ok_or(Failure::InvalidPath)?;
        if !(profile.is_absolute() || verbatim(base)) || base.contains('\0') {
            return Err(Failure::InvalidPath);
        }
        if base.len() > MAX_TEXT_BYTES {
            return Err(Failure::Budget);
        }
        // The shipping loader takes GetFullPath(configDirectory) once, before
        // processing the individual fields. Collapse redundant base components here too.
        let base = full_path(profile, &expand)?;
        if base.len() > MAX_TEXT_BYTES {
            return Err(Failure::Budget);
        }
        let profile = Path::new(&base);
        let mut result = self.clone();
        let paths = result
            .watch
            .sources
            .iter_mut()
            .map(|source| &mut source.path);
        let mut remaining = MAX_TEXT_BYTES;
        for path in paths.chain(std::iter::once(&mut result.logging.log_directory)) {
            if path.is_empty() {
                continue;
            }
            let resolved = normalize_path(path, profile, &expand)?;
            remaining = remaining
                .checked_sub(resolved.len())
                .ok_or(Failure::Budget)?;
            *path = resolved;
        }
        Ok(result)
    }

    pub fn mutate(&mut self) {
        self.localization.language = "de".to_owned();
        self.retry.max_attempts = 9;
        self.watch.sources.push(Source {
            path: "Neu/../Fotos 日本語".to_owned(),
            album_name: "Rust – Grüße 日本語 😀: # null".to_owned(),
            include_subdirectories: true,
            extensions: Arc::from([".heic".to_owned()]),
            exclude_directories: Vec::new(),
            exclude_file_names: Vec::new(),
            sync_mode: "sync".to_owned(),
            delete_after_upload: false,
        });
    }
}

fn normalize_path(
    value: &str,
    profile: &Path,
    expand: &impl Fn(&Path, String) -> Result<String, crate::codec::Failure>,
) -> Result<String, crate::codec::Failure> {
    use crate::codec::Failure;
    if value.contains('\0') {
        return Err(Failure::InvalidPath);
    }
    #[cfg(windows)]
    {
        // .NET resolves a rooted or drive-relative spelling against the process's
        // native drive context. Only an unrooted spelling uses the config directory.
        let path = Path::new(value);
        if path.has_root()
            || matches!(
                path.components().next(),
                Some(std::path::Component::Prefix(_))
            )
        {
            return full_path(path, expand);
        }
        // PathBuf::push rewrites dot segments on a verbatim base. Path.Combine
        // only inserts the separator before GetFullPath.
        let mut combined = profile.as_os_str().to_owned();
        if !matches!(combined.as_encoded_bytes().last(), Some(b'/' | b'\\')) {
            combined.push("\\");
        }
        combined.push(value);
        full_path(Path::new(&combined), expand)
    }
    #[cfg(not(windows))]
    full_path(&profile.join(value), expand)
}

fn verbatim(path: &str) -> bool {
    cfg!(windows) && (path.starts_with(r"\\?\") || path.starts_with(r"\??\"))
}

fn full_path(
    path: &Path,
    expand: &impl Fn(&Path, String) -> Result<String, crate::codec::Failure>,
) -> Result<String, crate::codec::Failure> {
    use crate::codec::Failure;
    if let Some(value) = path.to_str()
        && verbatim(value)
    {
        return Ok(value.to_owned());
    }
    #[cfg(windows)]
    let result = std::path::absolute(path).map_err(|_| Failure::InvalidPath)?;
    #[cfg(not(windows))]
    let result = {
        let mut result = PathBuf::from("/");
        for component in path.components() {
            match component {
                Component::Normal(value) => result.push(value),
                Component::ParentDir => {
                    result.pop();
                }
                Component::RootDir | Component::CurDir => {}
                Component::Prefix(_) => return Err(Failure::InvalidPath),
            }
        }
        result
    };
    let mut result = result
        .into_os_string()
        .into_string()
        .map_err(|_| Failure::InvalidPath)?;
    let separator = |c| c == '/' || (cfg!(windows) && c == '\\');
    let input = path.to_str().ok_or(Failure::InvalidPath)?;
    if input.ends_with(separator) && !result.ends_with(separator) {
        result.push(std::path::MAIN_SEPARATOR);
    }
    expand(path, result)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn configuration_debug_omits_profile_values_but_serialization_preserves_them() {
        let config = serde_json::json!({
            "immich": {
                "allowInsecureHttp": false, "serverApiUrl": "https://endpoint.invalid/private",
                "apiKey": "synthetic-yaml-key"
            },
            "watch": {
                "sources": [], "extensions": [], "transferOrder": "newestFirst",
                "batchIntervalSeconds": 5, "maxBatchSize": 25, "fileReadyTimeoutSeconds": 30
            },
            "retry": {"maxAttempts": 5, "baseDelayMilliseconds": 500},
            "logging": {"level": "Information", "target": "file", "logDirectory": "synthetic-log-dir"},
            "localization": {"language": "auto"}
        });
        let model: Config = serde_json::from_value(config.clone()).unwrap();
        let diagnostics = format!(
            "{model:?} {model:#?} {:?} {:#?}",
            model.immich, model.immich
        );
        for value in [
            "synthetic-yaml-key",
            "endpoint.invalid",
            "synthetic-log-dir",
        ] {
            assert!(
                !diagnostics.contains(value),
                "profile value in Debug output"
            );
        }
        assert!(serde_json::to_value(model).unwrap() == config);
    }
}
