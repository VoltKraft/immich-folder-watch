//! File selection from shipping extension lists and wildcard exclusions.
use ifw_persistence::config_yaml::TextRules;
use std::{ffi::OsStr, path::Path};

pub(super) struct Filter {
    text: &'static TextRules,
    extensions: Vec<String>,
    directories: Vec<String>,
    filenames: Vec<String>,
}

impl Filter {
    pub(super) fn new(
        text: &'static TextRules,
        extensions: &[String],
        filenames: &[String],
        directories: &[String],
    ) -> Self {
        Self {
            text,
            extensions: extensions
                .iter()
                .map(|ext| Self::extension_key(ext, text))
                .collect(),
            filenames: filenames.to_owned(),
            directories: directories
                .iter()
                .map(|p| p.trim().replace('\\', "/").trim_matches('/').to_owned())
                .collect(),
        }
    }

    fn extension_key(extension: &str, text: &TextRules) -> String {
        extension
            .trim_end()
            .chars()
            .map(|c| text.ordinal_scalar(text.lowercase_scalar(c)))
            .collect()
    }

    pub(super) fn file(&self, relative: &Path) -> bool {
        let Some(name) = relative.file_name().and_then(OsStr::to_str) else {
            return false;
        };
        // Path::extension considers dotfiles extensionless; .NET accepts ".jpg" itself.
        let Some(dot) = name.rfind('.') else {
            return false;
        };
        dot + 1 < name.len()
            && self
                .extensions
                .contains(&Self::extension_key(&name[dot..], self.text))
            && !self
                .filenames
                .iter()
                .any(|pattern| glob(pattern, name, false))
            && self.permits_file_parent(relative)
    }

    pub(super) fn may_contain_files(&self, relative: &Path) -> bool {
        let raw = relative.to_string_lossy();
        // The shipping reader makes its exclusion decision on a whole file path.
        // On these spellings a descendant can produce a different parent after
        // trimming and separator normalization. Keep walking and check each file.
        self.directories.is_empty()
            || (cfg!(unix) && raw.contains('\\'))
            || raw
                .split(std::path::is_separator)
                .any(|part| part.trim() != part)
            || !self.excludes_ancestor(&raw.replace('\\', "/"))
    }

    pub(super) fn permits_album_directory(&self, relative: &Path) -> bool {
        let raw = relative.to_string_lossy();
        if self.directories.is_empty() && (!cfg!(unix) || !raw.contains('\\')) {
            return true;
        }
        // A trailing space is trimmed from the parent of an immediate file, but
        // is internal to the relative path of a file in a deeper directory.
        let normalized = raw.trim_start().replace('\\', "/");
        let parent = normalized.trim_start_matches('/');
        if parent == ".." || parent.starts_with("../") {
            return false;
        }
        let direct = Self::direct_parent(parent);
        // For deeper files, the same two normalization steps can only trim the
        // start of this prefix. Its last segment is internal to the full parent.
        fn normalize_prefix(prefix: &str) -> &str {
            prefix.trim_start().trim_start_matches('/')
        }
        let nested = normalize_prefix(normalize_prefix(parent));
        !self.excludes_ancestor(direct) && (direct == nested || !self.excludes_ancestor(nested))
    }

    fn permits_file_parent(&self, relative: &Path) -> bool {
        let raw = relative.to_string_lossy();
        if self.directories.is_empty() && (!cfg!(unix) || !raw.contains('\\')) {
            return true;
        }
        let normalized = raw.trim().replace('\\', "/");
        let file = normalized.trim_matches('/');
        if file.starts_with("../") || file == ".." {
            return false;
        }
        let Some((parent, _)) = file.rsplit_once('/') else {
            return true;
        };
        !self.excludes_ancestor(Self::direct_parent(parent))
    }

    fn direct_parent(parent: &str) -> &str {
        // Path.GetDirectoryName consumes all separators immediately before the file.
        // GetRelativeDirectory then normalizes the parent and drops a single dot.
        let parent = parent.trim_end_matches('/').trim().trim_matches('/');
        if parent == "." {
            ""
        } else {
            // EnumerateDirectoryAncestors normalizes its input once more.
            parent.trim().trim_matches('/')
        }
    }

    fn excludes_ancestor(&self, parent: &str) -> bool {
        if self.directories.is_empty() {
            return false;
        }
        let mut ancestor = String::new();
        for segment in parent.split('/').filter(|s| !s.is_empty()) {
            if !ancestor.is_empty() {
                ancestor.push('/');
            }
            ancestor.push_str(segment);
            if self
                .directories
                .iter()
                .any(|pattern| glob(pattern, &ancestor, true))
            {
                return true;
            }
        }
        false
    }
}

/// The shipping filter compiles these globs as culture-invariant .NET regexes.
/// Regex consumes UTF-16 code units, even for an ignore-case literal in a surrogate pair.
fn regex_unit(unit: u16) -> u16 {
    let Some(c) = char::from_u32(u32::from(unit)) else {
        return unit;
    };
    if c.is_ascii() {
        return u16::from((unit as u8).to_ascii_lowercase());
    }
    let rules = ifw_persistence::config_yaml::LegacyTextProfile::ManagedInvariant10_0_12.rules();
    rules.lowercase_scalar(c) as u16
}

fn glob(pattern: &str, value: &str, path_aware: bool) -> bool {
    const STAR: u16 = b'*' as u16;
    const QUESTION: u16 = b'?' as u16;
    const SLASH: u16 = b'/' as u16;
    const LF: u16 = b'\n' as u16;
    let value: Vec<_> = value.encode_utf16().map(regex_unit).collect();
    let mut tokens = pattern.encode_utf16().map(regex_unit).peekable();
    let mut matched = vec![false; value.len() + 1];
    let mut next = vec![false; matched.len()];
    matched[0] = true;
    while let Some(c) = tokens.next() {
        if c == STAR {
            let double = tokens.next_if_eq(&STAR).is_some();
            next.copy_from_slice(&matched);
            if double && path_aware && tokens.next_if_eq(&SLASH).is_some() {
                let mut started = false;
                for (i, &ch) in value.iter().enumerate() {
                    if ch == SLASH {
                        next[i + 1] |= started;
                        started = false;
                    } else {
                        started |= next[i];
                    }
                }
            } else {
                let excluded = if path_aware && !double { SLASH } else { LF };
                for (i, &ch) in value.iter().enumerate() {
                    next[i + 1] |= next[i] && ch != excluded;
                }
            }
        } else {
            next[0] = false;
            for (i, &ch) in value.iter().enumerate() {
                next[i + 1] = matched[i]
                    && (if c == QUESTION {
                        ch != if path_aware { SLASH } else { LF }
                    } else {
                        c == ch
                    });
            }
        }
        std::mem::swap(&mut matched, &mut next);
    }
    // The .NET $ anchor also matches immediately before one final LF.
    matched[value.len()] || (value.last() == Some(&LF) && matched[value.len() - 1])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn filename_regex_matches_utf16_units_with_the_managed_invariant_table() {
        for (pattern, value, expected) in [
            ("?.jpg", "🦊.jpg", false),
            ("??.jpg", "🦊.jpg", true),
            ("???.jpg", "🦊x.jpg", true),
            ("𐐀.jpg", "𐐨.jpg", false),
            ("İ.jpg", "i\u{0307}.jpg", false),
            ("S.jpg", "ſ.jpg", false),
            ("k.jpg", "K.jpg", true),
            ("Σ.jpg", "ς.jpg", false),
            ("Σ.jpg", "σ.jpg", true),
            ("*.jpg", "a\nb.jpg", false),
            ("?.jpg", "\n.jpg", false),
            ("photo.jpg", "photo.jpg\n", true),
            ("photo.jpg", "photo.jpg\n\n", false),
        ] {
            assert_eq!(
                glob(pattern, value, false),
                expected,
                "{pattern:?} {value:?}"
            );
        }
    }

    #[test]
    fn filter_checks_normalized_ancestors_at_the_file_before_transferring() {
        let text = ifw_persistence::config_yaml::LegacyTextProfile::IcuUnicode15_1.rules();
        let filter = Filter::new(
            text,
            &[".JPG".into(), ".σ".into()],
            &["??.jpg".into()],
            &["Trips/??".into(), "Private".into()],
        );
        for (path, allowed) in [
            ("🦊.jpg", false),
            ("A.jpg", true),
            ("Trips/🦊/inside.jpg", false),
            ("Trips/xyz/allowed.jpg", true),
            ("Private /inside.jpg", false),
            ("Private /nested/inside.jpg", true),
            (".jpg", true),
            ("abc.JPG\n", true),
            ("abc.ς", true),
        ] {
            assert_eq!(filter.file(Path::new(path)), allowed, "{path:?}");
        }
        assert!(filter.may_contain_files(Path::new("Private ")));
        assert!(!filter.permits_album_directory(Path::new("Private ")));
        assert!(!filter.may_contain_files(Path::new("Trips/🦊")));
        #[cfg(unix)]
        for path in [
            r"Private\inside.jpg",
            r"..\inside.jpg",
            r"Trips\🦊\inside.jpg",
        ] {
            assert!(!filter.file(Path::new(path)), "{path:?}");
        }
    }

    #[cfg(unix)]
    #[test]
    fn a_single_normalized_dot_parent_is_the_source_root() {
        let text = ifw_persistence::config_yaml::LegacyTextProfile::IcuUnicode15_1.rules();
        for pattern in ["*", "?", "."] {
            let filter = Filter::new(text, &[".jpg".into()], &[], &[pattern.into()]);
            assert!(filter.file(Path::new(r".\photo.jpg")));
            assert!(!filter.file(Path::new(r".\.\photo.jpg")));
        }
    }

    #[cfg(unix)]
    #[test]
    fn parent_separators_are_consumed_before_trimming_whitespace() {
        let text = ifw_persistence::config_yaml::LegacyTextProfile::IcuUnicode15_1.rules();
        let path = Path::new("a /  /\\\\/ x.jpg ");
        let filter = Filter::new(text, &[".jpg".into()], &[], &["a".into()]);
        assert!(!filter.file(path));
        for parent in path.ancestors().skip(1) {
            assert!(filter.may_contain_files(parent));
        }
    }

    #[test]
    fn directory_globs_are_anchored_and_double_star_matches_zero_or_more_segments() {
        for (pattern, value, expected) in [
            ("**/cache", "cache", true),
            ("**/cache", "a/B/Cache", true),
            ("*/cache", "a/b/cache", false),
            ("a/**/z", "a/z", true),
            ("a/**/z", "a/b/c/z", true),
            ("vacation", "a/vacation", false),
            ("a/?", "a/b", true),
            ("a/?", "a/bb", false),
            ("a/??", "a/🦊", true),
            ("a/?", "a/\n", true),
            ("a/*", "a/x\ny", true),
            ("a/**", "a/x\ny", false),
            ("a/**/end", "a/x\ny/end", true),
        ] {
            assert_eq!(glob(pattern, value, true), expected, "{pattern} {value}");
        }
    }
}
