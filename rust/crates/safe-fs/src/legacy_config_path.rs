//! Native Windows spelling of already-resolved legacy configuration paths.

use std::ffi::OsString;
use std::io;
use std::os::windows::ffi::{OsStrExt, OsStringExt};
use std::path::{Path, PathBuf};

// GetLongPathNameW reports UTF-16 units, including the terminator on a buffer resize.
const MAX_WIDE: usize = 32_768;
// A sparse tree can have thousands of missing parents, including on a share.
const MAX_QUERIES: usize = 64;
const SLASH: u16 = b'\\' as u16;

#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetLongPathNameW(short: *const u16, long: *mut u16, capacity: u32) -> u32;
}

/// Expand existing Windows short names in a lexically resolved configuration path.
///
/// Supply the spelling before lexical resolution and its resolved Windows path.
/// An empty field, a canonical extended input and ordinary names without a tilde
/// keep their spelling. For ordinary tilde paths this queries filesystem name
/// metadata, including on UNC shares. A missing suffix keeps its spelling when
/// its existing parent can be expanded. Other lookup failures keep the original.
/// More than 64 native name queries or a lookup buffer beyond 32,768 UTF-16
/// units returns an error. Callers should perform this lookup off the UI thread.
/// The result carries no authority to access the named file.
pub fn expand_legacy_config_path(original: &Path, resolved: &Path) -> io::Result<PathBuf> {
    expand(original, resolved, false)
}

/// Return the long spelling of an existing, ordinary absolute Windows path.
/// Every component must resolve. No missing suffix or failed lookup is accepted.
pub fn existing_legacy_long_path(resolved: &Path) -> io::Result<PathBuf> {
    use std::path::{Component, Prefix};
    if !resolved.is_absolute()
        || !matches!(resolved.components().next(), Some(Component::Prefix(p))
            if matches!(p.kind(), Prefix::Disk(_) | Prefix::UNC(_, _)))
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "expected ordinary absolute path",
        ));
    }
    expand(resolved, resolved, true)
}

fn expand(original: &Path, resolved: &Path, require_existing: bool) -> io::Result<PathBuf> {
    let source = original.as_os_str().as_encoded_bytes();
    let raw = resolved.as_os_str().as_encoded_bytes();
    // Even verbatim names remain bounded by the product's decoded-text limit.
    if [source, raw]
        .into_iter()
        .any(|s| s.len() > 256 * 1024 || s.contains(&0))
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "invalid configuration path",
        ));
    }
    if source.starts_with(br"\\?\") || source.starts_with(br"\??\") {
        return Ok(original.to_owned());
    }
    if !raw.is_empty() && !resolved.is_absolute() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "expected resolved Windows configuration path",
        ));
    }
    if !require_existing && !raw.contains(&b'~') {
        return Ok(resolved.to_owned());
    }
    // Use the extended syntax for lookup. Restore the resolved spelling of
    // its prefix on return, including an originally dot-spelled device.
    let (original_prefix, wire_prefix) = if raw.starts_with(br"\\.\") {
        (r"\\.\", r"\\?\")
    } else if raw.starts_with(br"\\?\") {
        // Non-verbatim inputs such as //?/C:/ can acquire this prefix during
        // lexical resolution and still permit short-name expansion.
        (r"\\?\", r"\\?\")
    } else if raw.starts_with(br"\\") {
        (r"\\", r"\\?\UNC\")
    } else {
        ("", r"\\?\")
    };
    let wire_len =
        wire_prefix.len() + resolved.as_os_str().encode_wide().count() - original_prefix.len();
    if wire_len >= MAX_WIDE {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "configuration path exceeds native name limit",
        ));
    }
    let mut wire = Vec::with_capacity(wire_len + 1);
    wire.extend(wire_prefix.encode_utf16());
    wire.extend(
        resolved
            .as_os_str()
            .encode_wide()
            .skip(original_prefix.len()),
    );
    wire.push(0);

    // Never probe above the drive/device root or the UNC server/share.
    let unc = original_prefix == r"\\"
        || (!original_prefix.is_empty()
            && raw
                .get(4..8)
                .is_some_and(|tag| tag.eq_ignore_ascii_case(br"UNC\")));
    let start = if unc { 8 } else { 4 };
    let required_separator = usize::from(unc);
    let root = wire[start..wire_len]
        .iter()
        .enumerate()
        .filter(|&(_, c)| *c == SLASH)
        .nth(required_separator)
        .map_or(wire_len, |(i, _)| start + i);
    let mut end = wire_len;
    let mut output = vec![0; (wire_len + 1).max(260)];
    for _ in 0..MAX_QUERIES {
        let terminator = wire[end];
        wire[end] = 0;
        // SAFETY: wire is NUL-terminated at end. Output contains exactly the
        // declared writable number of UTF-16 units, in a distinct allocation.
        let len =
            unsafe { GetLongPathNameW(wire.as_ptr(), output.as_mut_ptr(), output.len() as u32) }
                as usize;
        wire[end] = terminator;
        if len == 0 {
            let error = io::Error::last_os_error();
            if require_existing {
                return Err(error);
            }
            if !matches!(error.raw_os_error(), Some(2 | 3)) {
                return Ok(resolved.to_owned());
            }
            // Look for the preceding component. Ignore a final separator, but
            // retain it along with the complete missing suffix for the result.
            let Some(last) = end.checked_sub(1).filter(|&last| last > root) else {
                return Ok(resolved.to_owned());
            };
            let Some(split) = wire[root + 1..last].iter().rposition(|&c| c == SLASH) else {
                return Ok(resolved.to_owned());
            };
            end = root + 1 + split;
        } else if len >= output.len() {
            if len == output.len() || len > MAX_WIDE {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "unusable expanded configuration path size",
                ));
            }
            output.resize(len, 0);
        } else {
            let expanded = output[..len]
                .strip_prefix(&wire[..wire_prefix.len()])
                .ok_or_else(|| {
                    io::Error::new(
                        io::ErrorKind::InvalidData,
                        "unexpected expanded path namespace",
                    )
                })?;
            let mut result = OsString::from(original_prefix);
            result.push(OsString::from_wide(expanded));
            result.push(OsString::from_wide(&wire[end..wire_len]));
            if wire_len == end && wire[wire_len - 1] == SLASH && output[len - 1] != SLASH {
                result.push(r"\");
            }
            return Ok(PathBuf::from(result));
        }
    }
    Err(io::Error::new(
        io::ErrorKind::InvalidInput,
        "configuration path exceeds native lookup budget",
    ))
}
