//! Validated v1 timestamp-repair records. Stored path keys identify database
//! rows. They do not authorize access to files or establish a historical casing profile.

#[cfg(windows)]
mod retired_source;

use crate::SyncEntry;
use crate::repair_json::{RawEntry, RawRepair};
use ifw_legacy::casing::ReferenceCaseMap;
use ifw_legacy::paths::{PathCodecError, normalize_absolute_source};
use ifw_legacy::timestamp::UtcTicks;
use ifw_legacy::{EntryStatus, TransferDirection};
use std::borrow::Cow;
use std::fmt;
use std::path::{Path, PathBuf};

/// The caller selects the casing profile for both stored path components.
#[derive(Clone, Copy)]
pub enum PathMode<'a> {
    Sensitive,
    Insensitive(&'a ReferenceCaseMap),
}

impl PathMode<'_> {
    pub(crate) fn key(self, display: &str) -> String {
        match self {
            Self::Sensitive => display.to_owned(),
            Self::Insensitive(map) => map.uppercase(display),
        }
    }

    fn equal(self, first: &str, second: &str) -> bool {
        first == second
            || matches!(self, Self::Insensitive(map) if map.uppercase(first) == map.uppercase(second))
    }
}

/// Model errors identify fields without including user data.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ModelError {
    InvalidField(&'static str),
    InvalidWorkingDirectory,
    UnsupportedSourcePath,
}

impl fmt::Display for ModelError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidField(name) => write!(f, "invalid timestamp repair field {name}"),
            Self::InvalidWorkingDirectory => {
                f.write_str("expected an absolute working directory for the repair")
            }
            Self::UnsupportedSourcePath => {
                f.write_str("unsupported native timestamp repair source path")
            }
        }
    }
}

impl std::error::Error for ModelError {}

/// Native spelling evidence scoped to the current configuration. Construction
/// accepts resolved configured directories. No spelling read from a database
/// or journal is ever passed to the filesystem by the model.
#[derive(Clone, Default)]
pub struct SourceSpellings {
    #[cfg(windows)]
    configured:
        Option<std::sync::Arc<std::collections::BTreeMap<String, Option<safe_fs::Directory>>>>,
}

impl PartialEq for SourceSpellings {
    fn eq(&self, _other: &Self) -> bool {
        #[cfg(windows)]
        {
            match (&self.configured, &_other.configured) {
                (Some(a), Some(b)) => std::sync::Arc::ptr_eq(a, b),
                (None, None) => true,
                _ => false,
            }
        }
        #[cfg(unix)]
        {
            true
        }
    }
}

impl Eq for SourceSpellings {}

impl SourceSpellings {
    pub fn capture<'a>(roots: impl Iterator<Item = &'a str>) -> Self {
        #[cfg(windows)]
        {
            Self::default().including(roots)
        }
        #[cfg(unix)]
        {
            let _ = roots;
            Self::default()
        }
    }

    /// Retry the unavailable configured directories. Readers holding the old
    /// evidence keep an immutable snapshot until their operation completes.
    #[cfg(windows)]
    pub fn including<'a>(&self, roots: impl Iterator<Item = &'a str>) -> Self {
        let mut result = self.clone();
        for root in roots {
            let Ok(normalized) = lexical_source(root, Path::new("")) else {
                continue;
            };
            if result.confirmed(&normalized) {
                continue;
            }
            let pin = if normalized.contains('~') {
                let path = Path::new(&normalized);
                // Keep the verified directory from being renamed while another
                // configured source is comparing its historical mappings.
                let Ok(pin) = safe_fs::Directory::open_root(path) else {
                    continue;
                };
                if !safe_fs::existing_legacy_long_path(path)
                    .is_ok_and(|name| name.as_os_str() == path.as_os_str())
                    || !safe_fs::Directory::open_root(path)
                        .and_then(|current| pin.same_directory(&current))
                        .unwrap_or(false)
                {
                    continue;
                }
                Some(pin)
            } else {
                None
            };
            std::sync::Arc::make_mut(result.configured.get_or_insert_with(Default::default))
                .insert(normalized, pin);
        }
        result
    }

    #[cfg(windows)]
    fn confirmed(&self, path: &str) -> bool {
        self.configured
            .as_ref()
            .is_some_and(|roots| roots.contains_key(path))
    }

    /// A valid configured tilde label can be retried if the volume returns.
    pub fn awaiting_confirmation(&self, path: &str) -> bool {
        #[cfg(windows)]
        {
            lexical_source(path, Path::new(""))
                .is_ok_and(|s| s.contains('~') && !self.confirmed(&s))
        }
        #[cfg(unix)]
        {
            let _ = path;
            false
        }
    }

    // A retired label is usable only to exclude a row. Its spelling is not
    // established and must never be returned as a validated entry.
    pub(crate) fn excludes_retired(&self, display: &str, requested: &str) -> bool {
        #[cfg(windows)]
        {
            display.contains('~')
                && self.confirmed(requested)
                && !self.confirmed(display)
                && lexical_source(display, Path::new("")).is_ok_and(|s| s == display)
                && retired_source::disjoint(display, requested)
        }
        #[cfg(unix)]
        {
            let _ = (display, requested);
            false
        }
    }

    pub(crate) fn normalized_source(&self, source: &str, cwd: &Path) -> Result<String, ModelError> {
        let normalized = lexical_source(source, cwd)?;
        #[cfg(windows)]
        if normalized.contains('~') && !self.confirmed(&normalized) {
            return Err(ModelError::UnsupportedSourcePath);
        }
        Ok(normalized)
    }
}

/// The eleven public fields of the shipping mapping after native path and UTC
/// normalization. Database rowid and the physical path keys are kept separately.
#[derive(Clone)]
pub struct ValidatedEntry {
    pub(crate) spellings: SourceSpellings,
    account_scope: String,
    source_path: String,
    relative_path: String,
    asset_id: Option<String>,
    album_name: String,
    file_size: i64,
    last_write_time_utc: UtcTicks,
    direction: TransferDirection,
    status: EntryStatus,
    last_synchronized_at_utc: UtcTicks,
    tombstone_expires_at_utc: Option<UtcTicks>,
}

impl ValidatedEntry {
    /// Validate the fully decoded record. Relative source paths are resolved
    /// against the explicit native working directory without opening them.
    pub fn from_raw(raw: RawEntry, cwd: &Path) -> Result<Self, ModelError> {
        Self::from_raw_with(raw, cwd, &SourceSpellings::default())
    }

    pub(crate) fn from_raw_with(
        raw: RawEntry,
        cwd: &Path,
        spellings: &SourceSpellings,
    ) -> Result<Self, ModelError> {
        Self::from_raw_using(raw, spellings, |source| {
            spellings.normalized_source(source, cwd)
        })
    }

    fn from_raw_using(
        raw: RawEntry,
        spellings: &SourceSpellings,
        normalize: impl FnOnce(&str) -> Result<String, ModelError>,
    ) -> Result<Self, ModelError> {
        let account_scope = nonblank(raw.account_scope, "AccountScope")?;
        let source = nonblank(raw.source_path, "SourcePath")?;
        let relative = nonblank(raw.relative_path, "RelativePath")?;
        let album_name = raw
            .album_name
            .ok_or(ModelError::InvalidField("AlbumName"))?;
        if raw.file_size < 0 {
            return Err(ModelError::InvalidField("FileSize"));
        }
        let direction = TransferDirection::try_from(i64::from(raw.direction))
            .map_err(|_| ModelError::InvalidField("Direction"))?;
        let status = EntryStatus::try_from(i64::from(raw.status))
            .map_err(|_| ModelError::InvalidField("Status"))?;
        if (status == EntryStatus::Tombstone) != raw.tombstone_expires_at_utc.is_some() {
            return Err(ModelError::InvalidField("TombstoneExpiresAtUtc"));
        }
        let source_path = normalize(&source)?;
        let relative_path = normalized_relative(&relative)?;
        Ok(Self {
            spellings: spellings.clone(),
            account_scope,
            source_path,
            relative_path,
            asset_id: raw.asset_id,
            album_name,
            file_size: raw.file_size,
            last_write_time_utc: raw.last_write_time_utc,
            direction,
            status,
            last_synchronized_at_utc: raw.last_synchronized_at_utc,
            tombstone_expires_at_utc: raw.tombstone_expires_at_utc,
        })
    }

    /// Project the SQL row into the mapping compared by C#. Before writing,
    /// the caller must separately verify its stored keys in the selected mode.
    pub fn from_stored(row: &SyncEntry, cwd: &Path) -> Result<Self, ModelError> {
        Self::from_stored_with(row, cwd, &SourceSpellings::default())
    }

    pub(crate) fn from_stored_with(
        row: &SyncEntry,
        cwd: &Path,
        spellings: &SourceSpellings,
    ) -> Result<Self, ModelError> {
        Self::from_raw_with(
            RawEntry {
                account_scope: Some(row.account_scope.clone()),
                source_path: Some(row.source_path.clone()),
                relative_path: Some(row.relative_path.clone()),
                asset_id: row.asset_id.clone(),
                album_name: Some(row.album_name.clone()),
                file_size: i64::try_from(row.file_size)
                    .map_err(|_| ModelError::InvalidField("FileSize"))?,
                last_write_time_utc: row.last_write_time_utc,
                direction: row.direction as i32,
                status: row.status as i32,
                last_synchronized_at_utc: row.last_synchronized_at_utc,
                tombstone_expires_at_utc: row.tombstone_expires_at_utc,
            },
            cwd,
            spellings,
        )
    }

    /// Return a replacement with the actual time measured on the post-repair file.
    pub fn with_last_write_time_utc(&self, time: UtcTicks) -> Self {
        Self {
            last_write_time_utc: time,
            ..self.clone()
        }
    }

    /// Project both normalized display paths using the same qualified mode.
    pub fn path_keys(&self, mode: PathMode<'_>) -> (String, String) {
        (mode.key(&self.source_path), mode.key(&self.relative_path))
    }

    /// Check the exact physical account and both stored keys. A mismatch must
    /// be resolved before the caller can use this mapping to update a row.
    pub fn matches_stored_key(
        &self,
        account: &str,
        source_key: &str,
        relative_key: &str,
        mode: PathMode<'_>,
    ) -> bool {
        self.account_scope == account
            && mode.key(&self.source_path) == source_key
            && mode.key(&self.relative_path) == relative_key
    }

    /// Compare the scoped file identity without depending on a rowid.
    pub fn same_identity(&self, other: &Self, mode: PathMode<'_>) -> bool {
        self.account_scope == other.account_scope
            && mode.equal(&self.source_path, &other.source_path)
            && mode.equal(&self.relative_path, &other.relative_path)
    }

    /// Compare the entire public mapping for the transaction's expected-value check.
    pub fn equivalent(&self, other: &Self, mode: PathMode<'_>) -> bool {
        self.same_identity(other, mode)
            && self.asset_id == other.asset_id
            && self.album_name == other.album_name
            && self.file_size == other.file_size
            && self.last_write_time_utc == other.last_write_time_utc
            && self.direction == other.direction
            && self.status == other.status
            && self.last_synchronized_at_utc == other.last_synchronized_at_utc
            && self.tombstone_expires_at_utc == other.tombstone_expires_at_utc
    }

    pub fn account_scope(&self) -> &str {
        &self.account_scope
    }
    pub fn source_path(&self) -> &str {
        &self.source_path
    }
    pub fn relative_path(&self) -> &str {
        &self.relative_path
    }
    pub fn asset_id(&self) -> Option<&str> {
        self.asset_id.as_deref()
    }
    pub fn album_name(&self) -> &str {
        &self.album_name
    }
    pub fn file_size(&self) -> i64 {
        self.file_size
    }
    pub fn last_write_time_utc(&self) -> UtcTicks {
        self.last_write_time_utc
    }
    pub fn direction(&self) -> TransferDirection {
        self.direction
    }
    pub fn status(&self) -> EntryStatus {
        self.status
    }
    pub fn last_synchronized_at_utc(&self) -> UtcTicks {
        self.last_synchronized_at_utc
    }
    pub fn tombstone_expires_at_utc(&self) -> Option<UtcTicks> {
        self.tombstone_expires_at_utc
    }
}

/// An immutable normalized repair, with its expected original mapping and content fingerprint.
#[derive(Clone)]
pub struct ValidatedRepair {
    original: ValidatedEntry,
    creation: UtcTicks,
    modified: UtcTicks,
    digest: String,
}

impl ValidatedRepair {
    /// Validate after decoding all JSON properties, including repeated ones.
    pub fn from_raw(raw: RawRepair, cwd: &Path) -> Result<Self, ModelError> {
        Self::from_raw_with(raw, cwd, &SourceSpellings::default())
    }

    pub(crate) fn from_raw_with(
        raw: RawRepair,
        cwd: &Path,
        spellings: &SourceSpellings,
    ) -> Result<Self, ModelError> {
        Self::from_raw_using(raw, |entry| {
            ValidatedEntry::from_raw_with(entry, cwd, spellings)
        })
    }

    /// Check the other fields of a repair proven disjoint from the query.
    /// No entry or source label escapes this validation.
    pub(crate) fn retired_identity(raw: RawRepair) -> Result<(String, String), ModelError> {
        let checked = Self::from_raw_using(raw, |entry| {
            ValidatedEntry::from_raw_using(entry, &SourceSpellings::default(), |source| {
                Ok(source.to_owned())
            })
        })?;
        Ok((
            checked.original.account_scope,
            checked.original.relative_path,
        ))
    }

    fn from_raw_using(
        raw: RawRepair,
        validate: impl FnOnce(RawEntry) -> Result<ValidatedEntry, ModelError>,
    ) -> Result<Self, ModelError> {
        let entry = raw
            .original_entry
            .ok_or(ModelError::InvalidField("OriginalEntry"))?;
        let original = validate(entry)?;
        let mut digest = raw
            .content_sha256
            .ok_or(ModelError::InvalidField("ContentSha256"))?;
        if digest.len() != 64 || !digest.bytes().all(|byte| byte.is_ascii_hexdigit()) {
            return Err(ModelError::InvalidField("ContentSha256"));
        }
        digest.make_ascii_uppercase();
        Ok(Self {
            original,
            creation: raw.creation_time_utc,
            modified: raw.last_write_time_utc,
            digest,
        })
    }

    pub fn original_entry(&self) -> &ValidatedEntry {
        &self.original
    }
    pub fn creation_time_utc(&self) -> UtcTicks {
        self.creation
    }
    pub fn last_write_time_utc(&self) -> UtcTicks {
        self.modified
    }
    pub fn content_sha256(&self) -> &str {
        &self.digest
    }

    /// Match normalized journal records even when serialization or path case differs.
    pub fn equivalent(&self, other: &Self, mode: PathMode<'_>) -> bool {
        self.creation == other.creation
            && self.modified == other.modified
            && self.digest == other.digest
            && self.original.equivalent(&other.original, mode)
    }

    /// Encode a new intent using the shipping property names, integer enums,
    /// explicit nullable fields and UTC timestamps at 100-nanosecond precision.
    pub fn encode_json(&self) -> String {
        let entry = &self.original;
        serde_json::json!({
            "OriginalEntry": {
                "AccountScope": entry.account_scope, "SourcePath": entry.source_path, "RelativePath": entry.relative_path,
                "AssetId": entry.asset_id, "AlbumName": entry.album_name, "FileSize": entry.file_size,
                "LastWriteTimeUtc": entry.last_write_time_utc.format_json_utc_scalar(), "Direction": entry.direction as i64,
                "Status": entry.status as i64, "LastSynchronizedAtUtc": entry.last_synchronized_at_utc.format_json_utc_scalar(),
                "TombstoneExpiresAtUtc": entry.tombstone_expires_at_utc.map(UtcTicks::format_json_utc_scalar),
            },
            "CreationTimeUtc": self.creation.format_json_utc_scalar(), "LastWriteTimeUtc": self.modified.format_json_utc_scalar(),
            "ContentSha256": self.digest,
        }).to_string()
    }
}

fn nonblank(value: Option<String>, field: &'static str) -> Result<String, ModelError> {
    value
        .filter(|text| !text.chars().all(char::is_whitespace))
        .ok_or(ModelError::InvalidField(field))
}

pub(crate) fn normalized_paths(
    source: &str,
    relative: &str,
    cwd: &Path,
    spellings: &SourceSpellings,
) -> Result<(String, String), ModelError> {
    if source.chars().all(char::is_whitespace) {
        return Err(ModelError::InvalidField("SourcePath"));
    }
    if relative.chars().all(char::is_whitespace) {
        return Err(ModelError::InvalidField("RelativePath"));
    }
    Ok((
        spellings.normalized_source(source, cwd)?,
        normalized_relative(relative)?,
    ))
}

fn lexical_source(source: &str, cwd: &Path) -> Result<String, ModelError> {
    let path = Path::new(source);
    let absolute = if path.is_absolute() {
        Cow::Borrowed(path)
    } else {
        if !cwd.is_absolute() {
            return Err(ModelError::InvalidWorkingDirectory);
        }
        Cow::Owned(resolve_source(path, cwd)?)
    };
    let normalized = normalize_absolute_source(&absolute)
        .map_err(|err| match err {
            PathCodecError::EmptyOrNul => ModelError::InvalidField("SourcePath"),
            _ => ModelError::UnsupportedSourcePath,
        })?
        .into_os_string()
        .into_string()
        .map_err(|_| ModelError::UnsupportedSourcePath)?;
    // CLR may expand an existing 8.3 path or parent here. Matching that name
    // requires the original volume, which the detached model does not access.
    #[cfg(windows)]
    {
        use std::path::{Component, Prefix};
        let prefix = match Path::new(&normalized).components().next() {
            Some(Component::Prefix(prefix)) => prefix.kind(),
            _ => return Err(ModelError::UnsupportedSourcePath),
        };
        let ordinary = match prefix {
            Prefix::Disk(_) => true,
            Prefix::UNC(server, share) => !server.is_empty() && !share.is_empty(),
            _ => false,
        };
        if !ordinary {
            return Err(ModelError::UnsupportedSourcePath);
        }
    }
    Ok(normalized)
}

#[cfg(unix)]
fn resolve_source(path: &Path, cwd: &Path) -> Result<PathBuf, ModelError> {
    Ok(cwd.join(path))
}

#[cfg(windows)]
fn resolve_source(path: &Path, cwd: &Path) -> Result<PathBuf, ModelError> {
    use std::path::{Component, Prefix};
    // Joining an incomplete UNC name to a drive can turn it into a local path.
    let bytes = path.as_os_str().as_encoded_bytes();
    if bytes.starts_with(br"\??\")
        || bytes
            .get(..2)
            .is_some_and(|start| start.iter().all(|&byte| matches!(byte, b'/' | b'\\')))
    {
        return Err(ModelError::UnsupportedSourcePath);
    }
    if let Some(Component::Prefix(prefix)) = path.components().next() {
        // A different drive's per-drive current directory is process state.
        let Prefix::Disk(drive) = prefix.kind() else {
            return Err(ModelError::UnsupportedSourcePath);
        };
        if !matches!(cwd.components().next(), Some(Component::Prefix(p)) if p.kind() == Prefix::Disk(drive))
        {
            return Err(ModelError::UnsupportedSourcePath);
        }
        return Ok(cwd.join(
            path.strip_prefix(prefix.as_os_str())
                .map_err(|_| ModelError::UnsupportedSourcePath)?,
        ));
    }
    Ok(cwd.join(path))
}

// Unlike the filesystem adapter, the shipping repair decoder retains interior
// NULs and dot components in a relative identity. Only the leading root or
// drive designator and native alternate directory separator are significant.
pub(crate) fn normalized_relative(value: &str) -> Result<String, ModelError> {
    #[cfg(windows)]
    {
        let bytes = value.as_bytes();
        if value.starts_with(['\\', '/'])
            || (bytes.len() >= 2 && bytes[0].is_ascii_alphabetic() && bytes[1] == b':')
        {
            return Err(ModelError::InvalidField("RelativePath"));
        }
        Ok(value.replace('/', "\\"))
    }
    #[cfg(unix)]
    {
        if value.starts_with('/') {
            return Err(ModelError::InvalidField("RelativePath"));
        }
        Ok(value.to_owned())
    }
}
