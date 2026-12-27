//! Classify HTTP server authorities for legacy settings validation.
use super::UnresolvedServerUri;
use std::net::Ipv6Addr;

/// Check an address after user information has been removed. This returns a
/// settings verdict without translating the input into a connection address.
pub(super) fn valid_host_and_port(address: &str) -> Result<bool, UnresolvedServerUri> {
    let port = if let Some(bracketed) = address.strip_prefix('[') {
        let Some((literal, tail)) = bracketed.split_once(']') else {
            return Ok(false);
        };
        let (ip, scope) = literal.split_once('%').unwrap_or((literal, ""));
        if !scope
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"-._~%".contains(&b))
            || ip.contains('/')
        {
            return Err(UnresolvedServerUri);
        }
        if ip.parse::<Ipv6Addr>().is_err() {
            // Embedded legacy IPv4 forms have their own numeric grammar.
            return if ip.contains('.') {
                Err(UnresolvedServerUri)
            } else {
                Ok(false)
            };
        }
        if tail.is_empty() {
            return Ok(true);
        }
        // System.Uri can reinterpret text following ']' as a path.
        tail.strip_prefix(':').ok_or(UnresolvedServerUri)?
    } else {
        let (host, port) = address.split_once(':').unwrap_or((address, ""));
        if !valid_name(host)? {
            return Ok(false);
        }
        port
    };
    Ok(
        port.is_empty()
            || (port.bytes().all(|b| b.is_ascii_digit()) && port.parse::<u16>().is_ok()),
    )
}

fn valid_name(host: &str) -> Result<bool, UnresolvedServerUri> {
    if host.is_empty()
        || host.chars().any(|c| {
            (c.is_ascii() && !(c.is_ascii_alphanumeric() || "-_.".contains(c))) || c.is_control()
        })
    {
        return Ok(false);
    }
    if host.is_ascii() {
        let body = host.strip_suffix('.').unwrap_or(host);
        if body.split('.').all(|label| {
            label.len() <= 63
                && label
                    .as_bytes()
                    .first()
                    .is_some_and(u8::is_ascii_alphanumeric)
        }) {
            return Ok(true);
        }
        return Ok(ascii_unc_name(host, body) || legacy_ipv4(host));
    }

    let separators = ['.', '\u{3002}', '\u{ff0e}', '\u{ff61}'];
    let body = host.strip_suffix(separators).unwrap_or(host);
    for label in body.split(separators) {
        // When DNS validation fails, the UNC fallback uses the source
        // runtime's Unicode letter categories and its UTF-16 length limit.
        if label.is_empty() || label.starts_with(['_', '-']) {
            return Err(UnresolvedServerUri);
        }
        // System.Uri budgets IRI labels in UTF-16, with four extra positions
        // for a non-ASCII label and one more per UTF-16 unit above U+00FF.
        let mut length = if label.is_ascii() { 0 } else { 4 };
        for c in label.chars() {
            // IRI hosts admit symbols from U+00A0, including emoji and
            // fullwidth punctuation. Settings validation never needs IDNA.
            // The later normalization step can reject a noncharacter.
            if ('\u{fdd0}'..='\u{fdef}').contains(&c) || u32::from(c) & 0xffff >= 0xfffe {
                return Err(UnresolvedServerUri);
            }
            length += c.len_utf16() * if c > '\u{00ff}' { 2 } else { 1 };
            if length > 63 {
                return Err(UnresolvedServerUri);
            }
        }
    }
    Ok(true)
}

fn ascii_unc_name(host: &str, body: &str) -> bool {
    if host.len() > 256 {
        return false;
    }
    let mut labels = body.split('.');
    let first = labels.next().unwrap_or_default();
    // The initial UNC component must include a letter, '-' or '_'. The
    // second component may also begin with punctuation. Each later component
    // must begin with a letter or digit.
    first.bytes().any(|b| !b.is_ascii_digit())
        && labels.enumerate().all(|(index, label)| {
            !label.is_empty() && (index == 0 || label.as_bytes()[0].is_ascii_alphanumeric())
        })
}

fn legacy_ipv4(host: &str) -> bool {
    // Normally a numeric hostname is already admitted by DNS. Long runs of
    // leading zeros can exceed a DNS label while retaining a valid IPv4 value.
    let mut components = host.split('.').peekable();
    let mut preceding_octets = 0;
    while let Some(component) = components.next() {
        let (digits, radix) = if let Some(hex) = component
            .strip_prefix("0x")
            .or_else(|| component.strip_prefix("0X"))
        {
            (hex, 16)
        } else if component.starts_with('0') {
            (component, 8)
        } else {
            (component, 10)
        };
        let Ok(value) = u32::from_str_radix(digits, radix) else {
            return false;
        };
        if components.peek().is_none() {
            return value <= (u32::MAX >> (8 * preceding_octets));
        }
        if value > 255 || preceding_octets == 3 {
            return false;
        }
        preceding_octets += 1;
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn separates_dns_and_unc_names_from_numeric_port_syntax() {
        for name in [
            "localhost",
            "xn--bcher-kva.example.",
            "école。例",
            "x_y",
            "_",
            "-a.",
            "a.-b",
            "127.1",
            "256.0.0.1",
            "x:",
            "x:00065535",
        ] {
            assert_eq!(valid_host_and_port(name), Ok(true), "{name}");
        }
        for name in [
            "", ".", "..", "x..y", ".x", "a.b._c", "1.-c", "x y", "x:65536", "x:+1", "x:-2",
        ] {
            assert_eq!(valid_host_and_port(name), Ok(false), "{name}");
        }
    }

    #[test]
    fn respects_unc_length_and_retains_legacy_long_numeric_hosts() {
        assert_eq!(valid_host_and_port(&"a".repeat(256)), Ok(true));
        assert_eq!(valid_host_and_port(&"a".repeat(257)), Ok(false));
        assert_eq!(valid_host_and_port(&"1".repeat(64)), Ok(false));
        assert_eq!(
            valid_host_and_port(&format!("{}.1", "0".repeat(300))),
            Ok(true)
        );
    }

    #[test]
    fn admits_iri_symbols_using_the_original_utf16_label_budget() {
        for name in ["😃.invalid", "a／b.invalid", "e\u{301}。😃.", "a\u{a0}b"] {
            assert_eq!(valid_host_and_port(name), Ok(true), "{name}");
        }
        assert_eq!(valid_host_and_port(&"😃".repeat(14)), Ok(true));
        assert_eq!(
            valid_host_and_port(&"😃".repeat(15)),
            Err(UnresolvedServerUri)
        );
        assert_eq!(valid_host_and_port("a\u{85}b"), Ok(false));
        assert_eq!(valid_host_and_port("a\u{fffe}b"), Err(UnresolvedServerUri));
    }

    #[test]
    fn checks_bracketed_addresses_and_defers_extended_spellings() {
        for name in [
            "[::]",
            "[2001:db8::1]:443",
            "[fe80::1%25eth0]",
            "[::ffff:127.0.0.1]",
        ] {
            assert_eq!(valid_host_and_port(name), Ok(true), "{name}");
        }
        assert_eq!(valid_host_and_port("[a:b]"), Ok(false));
        assert_eq!(valid_host_and_port("[::1]:65536"), Ok(false));
        assert_eq!(valid_host_and_port("[::1]extra"), Err(UnresolvedServerUri));
        assert_eq!(
            valid_host_and_port("[fe80::1/64]"),
            Err(UnresolvedServerUri)
        );
    }
}
