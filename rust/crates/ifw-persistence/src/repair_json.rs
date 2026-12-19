//! Typed JSON fields of a shipping v1 timestamp repair, before store normalization.
//!
//! This decoder preserves the CLR constructor defaults for absent fields. String
//! and object references may be null. Enum domain, ownership, path and fingerprint
//! checks belong to the store after the entire record has been deserialized.
use ifw_legacy::timestamp::{LocalClockTicks, RepairTimestamp, UtcTicks};
use serde_core::de::{DeserializeSeed, Deserializer, Error as _, IgnoredAny, MapAccess, Visitor};
use std::{borrow::Cow, fmt};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RawRepair {
    pub original_entry: Option<RawEntry>,
    pub creation_time_utc: UtcTicks,
    pub last_write_time_utc: UtcTicks,
    pub content_sha256: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RawEntry {
    pub account_scope: Option<String>,
    pub source_path: Option<String>,
    pub relative_path: Option<String>,
    pub asset_id: Option<String>,
    pub album_name: Option<String>,
    pub file_size: i64,
    pub last_write_time_utc: UtcTicks,
    pub direction: i32,
    pub status: i32,
    pub last_synchronized_at_utc: UtcTicks,
    pub tombstone_expires_at_utc: Option<UtcTicks>,
}

/// Decoding failures exclude raw input from diagnostics. An unresolved local
/// clock identifies the wall time for which the native adapter must supply an offset.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DecodeError {
    InvalidRecord,
    TooDeep,
    InvalidTimestamp,
    LocalOffsetRequired(LocalClockTicks),
}

impl fmt::Display for DecodeError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.write_str(match self {
            Self::InvalidRecord => "invalid timestamp-repair record",
            Self::TooDeep => "timestamp-repair JSON exceeds 64 containers",
            Self::InvalidTimestamp => "invalid timestamp-repair date",
            Self::LocalOffsetRequired(_) => "a timestamp-repair date requires a local time zone",
        })
    }
}

impl std::error::Error for DecodeError {}

fn default_date() -> UtcTicks {
    UtcTicks::from_ticks(0).expect("zero is the first representable tick")
}

impl Default for RawRepair {
    fn default() -> Self {
        Self {
            original_entry: None,
            creation_time_utc: default_date(),
            last_write_time_utc: default_date(),
            content_sha256: None,
        }
    }
}

impl Default for RawEntry {
    fn default() -> Self {
        Self {
            account_scope: None,
            source_path: None,
            relative_path: None,
            asset_id: None,
            album_name: None,
            file_size: 0,
            last_write_time_utc: default_date(),
            direction: 0,
            status: 0,
            last_synchronized_at_utc: default_date(),
            tombstone_expires_at_utc: None,
        }
    }
}

// IgnoredAny skips entire subtrees without applying Serde's recursion limit.
// Stop before container 65 so earlier typed properties retain their error order.
// All recognized numbers are signed integers of at most 19 decimal digits.
// Keeping 20 digits of longer unquoted runs preserves JSON grammar, including
// leading-zero errors, and bounds serde_json's i128 digit buffer.
// Escaped strings, signs, decimal points and exponent markers remain intact.
fn prepare_input(input: &str) -> (Cow<'_, str>, bool) {
    let bytes = input.as_bytes();
    let mut depth = 0_u8;
    let mut quoted = false;
    let mut escaped = false;
    let mut compact = String::new();
    let mut start = 0;
    let mut cursor = 0;
    while cursor < bytes.len() {
        let byte = bytes[cursor];
        if quoted {
            if escaped {
                escaped = false;
            } else if byte == b'\\' {
                escaped = true;
            } else if byte == b'"' {
                quoted = false;
            }
        } else {
            match byte {
                b'"' => quoted = true,
                b'[' | b'{' => {
                    if depth == 64 {
                        break;
                    }
                    depth += 1;
                }
                b']' | b'}' => depth = depth.saturating_sub(1),
                b'0'..=b'9' => {
                    let first = cursor;
                    while cursor < bytes.len() && bytes[cursor].is_ascii_digit() {
                        cursor += 1;
                    }
                    if cursor - first > 20 {
                        compact.push_str(&input[start..first + 20]);
                        start = cursor;
                    }
                    continue;
                }
                _ => {}
            }
        }
        cursor += 1;
    }
    let too_deep = cursor < bytes.len();
    if start == 0 {
        (Cow::Borrowed(&input[..cursor]), too_deep)
    } else {
        compact.push_str(&input[start..cursor]);
        (Cow::Owned(compact), too_deep)
    }
}

struct Clock<'a> {
    offset: &'a mut dyn FnMut(LocalClockTicks) -> Option<i16>,
    error: Option<DecodeError>,
}

impl Clock<'_> {
    fn timestamp<E: serde_core::de::Error>(&mut self, text: &str) -> Result<UtcTicks, E> {
        let resolved = match RepairTimestamp::parse(text) {
            Ok(RepairTimestamp::Utc(ticks)) => Ok(ticks),
            Ok(RepairTimestamp::Local(clock)) => match (self.offset)(clock) {
                Some(minutes) => clock
                    .at_offset(minutes)
                    .map_err(|_| DecodeError::InvalidTimestamp),
                None => Err(DecodeError::LocalOffsetRequired(clock)),
            },
            Err(_) => Err(DecodeError::InvalidTimestamp),
        };
        resolved.map_err(|cause| {
            self.error = Some(cause);
            E::custom(cause)
        })
    }
}

/// Decode from a stored JSON string. The callback returns local-minus-UTC
/// minutes for each offset-free clock, even when a later duplicate replaces it.
pub fn decode_repair(
    input: &str,
    mut local_offset: impl FnMut(LocalClockTicks) -> Option<i16>,
) -> Result<RawRepair, DecodeError> {
    let (prepared, too_deep) = prepare_input(input);
    let mut json = serde_json::Deserializer::from_str(&prepared);
    let mut clock = Clock {
        offset: &mut local_offset,
        error: None,
    };
    let result = (&mut json)
        .deserialize_map(RepairVisitor(&mut clock))
        .and_then(|repair| {
            json.end()?;
            Ok(repair)
        });
    result.map_err(|error| {
        clock.error.unwrap_or_else(|| {
            if too_deep && error.is_eof() {
                DecodeError::TooDeep
            } else {
                DecodeError::InvalidRecord
            }
        })
    })
}

struct RepairVisitor<'a, 'b>(&'a mut Clock<'b>);

impl<'de> Visitor<'de> for RepairVisitor<'_, '_> {
    type Value = RawRepair;

    fn expecting(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.write_str("a timestamp-repair object")
    }

    fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Self::Value, A::Error> {
        let mut repair = RawRepair::default();
        while let Some(name) = map.next_key::<String>()? {
            match name.as_str() {
                "OriginalEntry" => {
                    repair.original_entry = map.next_value_seed(EntryVisitor(self.0))?
                }
                "CreationTimeUtc" => {
                    repair.creation_time_utc = self.0.timestamp(&map.next_value::<String>()?)?
                }
                "LastWriteTimeUtc" => {
                    repair.last_write_time_utc = self.0.timestamp(&map.next_value::<String>()?)?
                }
                "ContentSha256" => repair.content_sha256 = map.next_value()?,
                _ => {
                    map.next_value::<IgnoredAny>()?;
                }
            }
        }
        Ok(repair)
    }
}

struct EntryVisitor<'a, 'b>(&'a mut Clock<'b>);

impl<'de> DeserializeSeed<'de> for EntryVisitor<'_, '_> {
    type Value = Option<RawEntry>;

    fn deserialize<D: Deserializer<'de>>(self, d: D) -> Result<Self::Value, D::Error> {
        d.deserialize_any(self)
    }
}

impl<'de> Visitor<'de> for EntryVisitor<'_, '_> {
    type Value = Option<RawEntry>;

    fn expecting(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.write_str("an entry object or null")
    }

    fn visit_unit<E>(self) -> Result<Self::Value, E> {
        Ok(None)
    }

    fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Self::Value, A::Error> {
        let mut entry = RawEntry::default();
        while let Some(name) = map.next_key::<String>()? {
            match name.as_str() {
                "AccountScope" => entry.account_scope = map.next_value()?,
                "SourcePath" => entry.source_path = map.next_value()?,
                "RelativePath" => entry.relative_path = map.next_value()?,
                "AssetId" => entry.asset_id = map.next_value()?,
                "AlbumName" => entry.album_name = map.next_value()?,
                // JSON -0 is legal for CLR integers. serde_json's i128 reader
                // consumes integer digits directly, avoiding the float path for -0.
                "FileSize" => {
                    entry.file_size = i64::try_from(map.next_value::<i128>()?)
                        .map_err(|_| A::Error::custom("file size outside Int64"))?
                }
                "LastWriteTimeUtc" => {
                    entry.last_write_time_utc = self.0.timestamp(&map.next_value::<String>()?)?
                }
                "Direction" => {
                    entry.direction = i32::try_from(map.next_value::<i128>()?)
                        .map_err(|_| A::Error::custom("direction outside Int32"))?
                }
                "Status" => {
                    entry.status = i32::try_from(map.next_value::<i128>()?)
                        .map_err(|_| A::Error::custom("status outside Int32"))?
                }
                "LastSynchronizedAtUtc" => {
                    entry.last_synchronized_at_utc =
                        self.0.timestamp(&map.next_value::<String>()?)?
                }
                "TombstoneExpiresAtUtc" => {
                    entry.tombstone_expires_at_utc = map
                        .next_value::<Option<String>>()?
                        .map(|value| self.0.timestamp(&value))
                        .transpose()?
                }
                _ => {
                    map.next_value::<IgnoredAny>()?;
                }
            }
        }
        Ok(Some(entry))
    }
}
