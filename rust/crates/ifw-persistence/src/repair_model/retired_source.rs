//! Negative comparisons of recorded Windows source labels. This module never opens a path.

/// Split a normalized drive or UNC path at the end of its root. Reject namespace,
/// relative and alternate-stream spellings before drawing conclusions from the components.
fn ordinary(path: &str) -> Option<(&str, &str)> {
    let (root, rest) = if let Some(unc) = path.strip_prefix(r"\\") {
        let (server, share_and_path) = unc.split_once('\\')?;
        let (share, rest) = share_and_path
            .split_once('\\')
            .unwrap_or((share_and_path, ""));
        if !ordinary_name(server) || !ordinary_name(share) {
            return None;
        }
        (&path[..2 + server.len() + 1 + share.len()], rest)
    } else {
        let raw = path.as_bytes();
        if raw.len() < 3 || !raw[0].is_ascii_alphabetic() || &raw[1..3] != br":\" {
            return None;
        }
        (&path[..2], &path[3..])
    };
    if !rest.is_empty() && !rest.split('\\').all(ordinary_name) {
        return None;
    }
    Some((root, rest))
}

fn ordinary_name(name: &str) -> bool {
    if name.is_empty()
        || name.ends_with(['.', ' '])
        || name.chars().any(|c| c < ' ' || r#"<>:"/|?*"#.contains(c))
    {
        return false;
    }
    let stem = name.split('.').next().unwrap_or("").trim_end_matches(' ');
    if ["CON", "NUL", "PRN", "AUX", "CONIN$", "CONOUT$"]
        .iter()
        .any(|device| device.eq_ignore_ascii_case(stem))
    {
        return false;
    }
    if let Some(prefix) = stem.get(..3)
        && (prefix.eq_ignore_ascii_case("COM") || prefix.eq_ignore_ascii_case("LPT"))
        && matches!(
            &stem[3..],
            "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" | "¹" | "²" | "³"
        )
    {
        return false;
    }
    true
}

fn cannot_be_short(ascii: &str) -> bool {
    let (base, ext) = ascii.split_once('.').unwrap_or((ascii, ""));
    ascii.contains(' ') || base.len() > 8 || ext.len() > 3 || ext.contains('.')
}

/// Prove that expanding short labels in `display` cannot yield the selected long
/// spelling. The caller must independently verify
/// the physical SQLite key under every qualified casing rule. A false result is
/// inconclusive. In particular a short component without a tilde may be a custom alias.
pub(super) fn disjoint(display: &str, requested: &str) -> bool {
    let (Some((old_root, old)), Some((current_root, current))) =
        (ordinary(display), ordinary(requested))
    else {
        return false;
    };
    if old_root.is_ascii()
        && current_root.is_ascii()
        && !old_root.eq_ignore_ascii_case(current_root)
    {
        return true;
    }
    let mut left = old.split_terminator('\\');
    let mut right = current.split_terminator('\\');
    loop {
        match (left.next(), right.next()) {
            (Some(old), Some(current)) => {
                if old.is_ascii()
                    && current.is_ascii()
                    && cannot_be_short(old)
                    && !old.eq_ignore_ascii_case(current)
                {
                    return true;
                }
            }
            (None, None) => return false,
            _ => return true,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn long_only_component_can_distinguish_a_retired_source_without_its_volume() {
        assert!(disjoint(
            r"C:\Pictures\Camera originals~edited",
            r"c:\Pictures\Neighbor"
        ));
        assert!(disjoint(r"C:\FOO~1\ABCDEFGHI", r"C:\Expanded\X"));
        assert!(disjoint(
            r"\\server\share\roll.one.two\A~1",
            r"\\SERVER\share\other\Album"
        ));
        assert!(!disjoint(
            r"C:\A~1\camera originals",
            r"C:\Expanded\Camera Originals"
        ));
    }

    #[test]
    fn ambiguous_short_labels_in_any_component_remain_unresolved() {
        assert!(!disjoint(
            r"C:\Pictures\TEST~7",
            r"C:\Pictures\Other camera"
        ));
        assert!(!disjoint(r"C:\CUSTOM\OLD~7", r"C:\Long name\Photos"));
        assert!(!disjoint(r"C:\MY~1\ABCDEFGHI", r"C:\My Photos\Abcdefghı"));
        assert!(disjoint(r"C:\OLD~7", r"D:\Pictures"));
        assert!(disjoint(r"C:\OLD~7\photos", r"C:\Pictures"));
        assert!(!disjoint(r"C:\OLD~7", r"C:\Old~7"));
    }

    #[test]
    fn ambiguous_windows_syntax_cannot_be_used_to_skip_a_row() {
        for label in [
            r"C:OLD~1",
            r"\\?\C:\OLD~1",
            r"C:\dir\..\OLD~1",
            r"C:\NUL\OLD~1",
            r"C:\long label:stream\OLD~1",
            r"C:\old.\OLD~1",
            r"C:\x\\OLD~1",
        ] {
            assert!(!disjoint(label, r"D:\Other"), "{label}");
            assert!(!disjoint(r"D:\Other", label), "{label}");
        }
    }
}
