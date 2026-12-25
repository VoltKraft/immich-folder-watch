//! Shipping string behavior for three qualified globalization profiles.
use super::{Casing, DecodedConfig, Failure, TextRules, decode};
use std::sync::LazyLock;

/// Unicode data and ordinal rules observed together on a reference installation.
///
/// The ICU variants name the Unicode data version. Their supplementary ordinal
/// mappings follow the measured .NET CoreLib. The caller must identify the
/// profile used by the source installation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum LegacyTextProfile {
    IcuUnicode15_1,
    IcuUnicode17_0,
    ManagedInvariant10_0_12,
}

fn embedded_rules(bytes: &[u8]) -> TextRules {
    // These are fixed compiler inputs. The offline generator and the source
    // check verify all three table digests before release qualification.
    let casing: Casing = serde_json::from_slice(bytes).expect("invalid embedded text profile");
    TextRules::from_reference(casing).expect("invalid embedded text rules")
}

impl LegacyTextProfile {
    /// Borrow the cached immutable rules for this profile.
    pub fn rules(self) -> &'static TextRules {
        static ICU_UNICODE_15_1: LazyLock<TextRules> =
            LazyLock::new(|| embedded_rules(include_bytes!("profiles/icu-15.1.0.json")));
        static ICU_UNICODE_17_0: LazyLock<TextRules> =
            LazyLock::new(|| embedded_rules(include_bytes!("profiles/icu-17.0.0.json")));
        static MANAGED_10_0_12: LazyLock<TextRules> =
            LazyLock::new(|| embedded_rules(include_bytes!("profiles/managed-10.0.12.json")));
        match self {
            Self::IcuUnicode15_1 => &ICU_UNICODE_15_1,
            Self::IcuUnicode17_0 => &ICU_UNICODE_17_0,
            Self::ManagedInvariant10_0_12 => &MANAGED_10_0_12,
        }
    }
}

/// Decode the source bytes with a qualified, explicitly selected shipping text profile.
pub fn decode_with_profile(
    bytes: &[u8],
    profile: LegacyTextProfile,
) -> Result<DecodedConfig, Failure> {
    decode(bytes, profile.rules())
}

#[cfg(test)]
mod tests {
    use super::*;
    use LegacyTextProfile::*;

    #[test]
    fn uses_distinct_cached_rules_for_each_profile() {
        for profile in [IcuUnicode15_1, IcuUnicode17_0, ManagedInvariant10_0_12] {
            assert!(std::ptr::eq(profile.rules(), profile.rules()));
        }
        assert!(!std::ptr::eq(
            IcuUnicode15_1.rules(),
            IcuUnicode17_0.rules()
        ));
        assert!(!std::ptr::eq(
            IcuUnicode17_0.rules(),
            ManagedInvariant10_0_12.rules()
        ));
    }

    #[test]
    fn decodes_the_same_legacy_extensions_and_names_under_three_explicit_profiles() {
        let source = "watch:\n  extensions: ['Ƛ', 'ƛ', '꟒', 'ꟓ', '𖺠', '𖺻']\n  sources:\n    - path: Photos\n      excludeFileNames: ['Ƛ', 'ƛ', '꟒', 'ꟓ', '𖺠', '𖺻']\n";
        let cases: [(LegacyTextProfile, &[&str], &[&str]); 3] = [
            (
                IcuUnicode15_1,
                &[".Ƛ", ".ƛ", ".꟒", ".ꟓ", ".𖺠", ".𖺻"],
                &["Ƛ", "ƛ", "꟒", "ꟓ", "𖺠", "𖺻"],
            ),
            (IcuUnicode17_0, &[".ƛ", ".ꟓ", ".𖺻"], &["Ƛ", "꟒", "𖺠", "𖺻"]),
            (
                ManagedInvariant10_0_12,
                &[".ƛ", ".꟒", ".ꟓ", ".𖺠", ".𖺻"],
                &["Ƛ", "꟒", "ꟓ", "𖺠", "𖺻"],
            ),
        ];
        for (profile, extensions, names) in cases {
            let doc = decode_with_profile(source.as_bytes(), profile).unwrap();
            let settings = serde_json::to_value(&doc.settings().watch.sources[0]).unwrap();
            assert_eq!(settings["extensions"], serde_json::json!(extensions));
            assert_eq!(settings["excludeFileNames"], serde_json::json!(names));
        }
    }
}
