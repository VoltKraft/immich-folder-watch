//! Local server URL diagnostics against the normalized 3.0.4 configuration.
mod authority;
use super::ServerUrlError;
use authority::valid_host_and_port;
use std::fmt;

/// The spelling requires additional legacy URI parsing before the settings can be approved.
#[derive(Debug, Eq, PartialEq)]
pub struct UnresolvedServerUri;

impl fmt::Display for UnresolvedServerUri {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("could not establish legacy URI semantics for the configured server")
    }
}

impl std::error::Error for UnresolvedServerUri {}

type Diagnostic = Result<Option<ServerUrlError>, UnresolvedServerUri>;

/// Settings diagnostics only. No address or credentials leave this reader.
pub(super) fn diagnose(input: &str, allow_http: bool) -> Diagnostic {
    use ServerUrlError::*;
    if input.is_empty() {
        return Ok(Some(Required));
    }
    if input.starts_with(['/', '\\']) {
        return absolute_file_path(input);
    }
    if let [letter, b':' | b'|', tail @ ..] = input.as_bytes()
        && letter.is_ascii_alphabetic()
    {
        return Ok(Some(if matches!(tail.first(), Some(b'/' | b'\\')) {
            Scheme
        } else {
            InvalidAbsoluteUri
        }));
    }
    let Some((scheme, rest)) = input.split_once(':') else {
        return Ok(Some(InvalidAbsoluteUri));
    };
    if scheme.len() > 1024
        || !scheme
            .as_bytes()
            .first()
            .is_some_and(u8::is_ascii_alphabetic)
        || !scheme
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"+-.".contains(&b))
    {
        return Ok(Some(InvalidAbsoluteUri));
    }
    let is_http = scheme.eq_ignore_ascii_case("http");
    let is_https = scheme.eq_ignore_ascii_case("https");
    if !is_http
        && !is_https
        && !["ftp", "ws", "wss"]
            .iter()
            .any(|s| scheme.eq_ignore_ascii_case(s))
    {
        return other_scheme(scheme, rest);
    }
    let Some(rest) = rest.strip_prefix("//") else {
        return Ok(Some(InvalidAbsoluteUri));
    };
    let end = rest.find(['/', '?', '#', '\\']).unwrap_or(rest.len());
    let (authority, suffix) = rest.split_at(end);
    let (user, address) = authority.split_once('@').unwrap_or(("", authority));
    // System.Uri also recognizes embedded prefix lengths inside IPv6 brackets.
    if address.starts_with('[') && !address.contains(']') && suffix.contains(']') {
        return Err(UnresolvedServerUri);
    }
    if authority.is_empty() || suffix.starts_with('\\') {
        return Ok(Some(InvalidAbsoluteUri));
    }
    if !user
        .bytes()
        .all(|b| b.is_ascii_alphanumeric() || b"-._~:".contains(&b))
    {
        return Err(UnresolvedServerUri);
    }
    if !valid_host_and_port(address)? {
        return Ok(Some(InvalidAbsoluteUri));
    }
    Ok(if !is_http && !is_https {
        Some(Scheme)
    } else if is_http && !allow_http {
        Some(InsecureHttp)
    } else if !user.is_empty() || suffix.contains(['?', '#']) {
        Some(ExtraComponents)
    } else if !ends_in_api(suffix) {
        Some(ApiPath)
    } else {
        None
    })
}

fn absolute_file_path(input: &str) -> Diagnostic {
    use ServerUrlError::*;
    let separators = ['/', '\\'];
    if input[1..].starts_with(separators) {
        let tail = input.trim_start_matches(separators);
        let host = tail.split(separators).next().unwrap_or_default();
        if host.is_empty() {
            return Ok(Some(InvalidAbsoluteUri));
        }
        if host
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b))
        {
            return Ok(Some(if valid_host_and_port(host)? {
                Scheme
            } else {
                InvalidAbsoluteUri
            }));
        }
        return Err(UnresolvedServerUri);
    }
    Ok(Some(if input.starts_with('/') && !cfg!(windows) {
        Scheme
    } else {
        InvalidAbsoluteUri
    }))
}

fn other_scheme(scheme: &str, rest: &str) -> Diagnostic {
    use ServerUrlError::*;
    let ordinary_path = |s: &str| {
        !s.is_empty()
            && s.bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"/._~-".contains(&b))
    };
    if scheme.eq_ignore_ascii_case("file") {
        return if rest
            .strip_prefix("///")
            .is_some_and(|path| path.is_empty() || ordinary_path(path))
        {
            Ok(Some(Scheme))
        } else {
            Err(UnresolvedServerUri)
        };
    }
    if scheme.eq_ignore_ascii_case("mailto") {
        let (user, host) = rest.split_once('@').unwrap_or(("", rest));
        return if user
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b".-_+".contains(&b))
            && host
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b".-".contains(&b))
            && valid_host_and_port(host)?
        {
            Ok(Some(Scheme))
        } else {
            Err(UnresolvedServerUri)
        };
    }
    // These built-in hierarchical schemes have separate authority rules.
    // Other schemes accept a simple opaque path in the shipping runtime.
    if ordinary_path(rest) && !rest.starts_with('/') {
        let needs_authority = [
            "net.tcp", "net.pipe", "gopher", "ldap", "nntp", "telnet", "vsmacros",
        ]
        .iter()
        .any(|s| scheme.eq_ignore_ascii_case(s));
        return Ok(Some(if needs_authority {
            InvalidAbsoluteUri
        } else {
            Scheme
        }));
    }
    Err(UnresolvedServerUri)
}

// Only unreserved ASCII characters can decode into one of these three
// segments. Escaped separators still belong to the same segment.
fn segment_matches(segment: &str, target: &[u8]) -> bool {
    let mut bytes = segment.as_bytes().iter().copied();
    for expected in target {
        let actual = match bytes.next() {
            Some(b'%') => {
                let digit = |v: u8| char::from(v).to_digit(16);
                let Some(high) = bytes.next().and_then(digit) else {
                    return false;
                };
                let Some(low) = bytes.next().and_then(digit) else {
                    return false;
                };
                (high * 16 + low) as u8
            }
            Some(value) => value,
            None => return false,
        };
        if !actual.eq_ignore_ascii_case(expected) {
            return false;
        }
    }
    bytes.next().is_none()
}

fn ends_in_api(path: &str) -> bool {
    // Walk backwards to find the last surviving segment after dot compression.
    // Interior empty segments can be removed by ".."; trailing slashes are ignored.
    let mut parents = 0usize;
    for segment in path.rsplit(['/', '\\']) {
        if segment_matches(segment, b"..") {
            parents += 1;
        } else if segment_matches(segment, b".") {
            continue;
        } else if parents > 0 {
            parents -= 1;
        } else if !segment.is_empty() {
            return segment_matches(segment, b"api");
        }
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn canonical_path_uses_the_last_surviving_segment() {
        for path in [
            "/API///",
            "/%61p%69",
            "/api/remove/%2e.",
            "/api/a/.//../..",
            r"/dir\api",
        ] {
            assert!(ends_in_api(path), "{path}");
        }
        for path in [
            "/v2api",
            "/api%2F",
            "/api/a//..",
            "/api/%2e/../",
            "/apı",
            "/api/..",
        ] {
            assert!(!ends_in_api(path), "{path}");
        }
    }

    #[test]
    fn http_opt_in_and_empty_delimiters_follow_the_original_diagnostic_priority() {
        use ServerUrlError::*;
        for (url, disabled, enabled) in [
            ("", Some(Required), Some(Required)),
            ("http://fixture.invalid/api", Some(InsecureHttp), None),
            (
                "http://u@fixture.invalid/no",
                Some(InsecureHttp),
                Some(ExtraComponents),
            ),
            (
                "http://fixture.invalid:65536/api",
                Some(InvalidAbsoluteUri),
                Some(InvalidAbsoluteUri),
            ),
            ("https://@fixture.invalid/api", None, None),
            (
                "https://fixture.invalid/other?",
                Some(ExtraComponents),
                Some(ExtraComponents),
            ),
            (
                "https://fixture.invalid/api#",
                Some(ExtraComponents),
                Some(ExtraComponents),
            ),
            ("news:synthetic-group", Some(Scheme), Some(Scheme)),
            ("ftp://fixture.invalid/api", Some(Scheme), Some(Scheme)),
        ] {
            assert_eq!(diagnose(url, false), Ok(disabled));
            assert_eq!(diagnose(url, true), Ok(enabled));
        }
    }

    #[test]
    fn native_absolute_path_receives_the_shipping_platform_diagnostic() {
        assert_eq!(
            diagnose("/fixture/api", false),
            Ok(Some(if cfg!(windows) {
                ServerUrlError::InvalidAbsoluteUri
            } else {
                ServerUrlError::Scheme
            }))
        );
        for unc in ["//fixture/api", "////fixture/api", r"/\fixture/api"] {
            assert_eq!(diagnose(unc, true), Ok(Some(ServerUrlError::Scheme)));
        }
        for spelling in ["///", r"\fixture", "C|relative"] {
            assert_eq!(
                diagnose(spelling, true),
                Ok(Some(ServerUrlError::InvalidAbsoluteUri))
            );
        }
        assert_eq!(
            diagnose("C|/fixture/api", false),
            Ok(Some(ServerUrlError::Scheme))
        );
        assert_eq!(
            diagnose(r"C:\fixture\api", false),
            Ok(Some(ServerUrlError::Scheme))
        );
    }
}
