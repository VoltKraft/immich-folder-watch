//! Detect existing Linux bind mounts that expose private application data
//! below a configured source, including mounts below the visible watch root.
use crate::Result;
use std::{
    ffi::OsString,
    fs,
    io::Read,
    os::{
        fd::AsRawFd,
        unix::{
            ffi::OsStringExt,
            fs::{MetadataExt, OpenOptionsExt},
        },
    },
    path::{Path, PathBuf},
};

struct Mount {
    id: u64,
    device: Vec<u8>,
    // Namespace files can have a kernel name such as net:[123] instead of
    // an absolute directory root. They cannot locate a directory on our volume.
    root: Option<PathBuf>,
    point: PathBuf,
}

fn mount_path(raw: &[u8]) -> Result<PathBuf> {
    let mut name = Vec::with_capacity(raw.len());
    let mut bytes = raw.iter().copied();
    while let Some(b) = bytes.next() {
        name.push(if b == b'\\' {
            match [bytes.next(), bytes.next(), bytes.next()] {
                [Some(b'0'), Some(b'4'), Some(b'0')] => b' ',
                [Some(b'0'), Some(b'1'), Some(b'1')] => b'\t',
                [Some(b'0'), Some(b'1'), Some(b'2')] => b'\n',
                [Some(b'1'), Some(b'3'), Some(b'4')] => b'\\',
                _ => return Err("unrecognized escape in Linux mount information".into()),
            }
        } else {
            b
        });
    }
    let path = PathBuf::from(OsString::from_vec(name));
    if !path.is_absolute() {
        return Err("expected an absolute Linux mount path".into());
    }
    Ok(path)
}

fn read_mounts() -> Result<Vec<Mount>> {
    // See the mountinfo and fdinfo sections of the Linux procfs documentation.
    const LIMIT: u64 = 16 * 1024 * 1024;
    let mut data = Vec::new();
    fs::File::open("/proc/self/mountinfo")?
        .take(LIMIT + 1)
        .read_to_end(&mut data)?;
    if data.len() as u64 > LIMIT {
        return Err("Linux mount information exceeds its read limit".into());
    }
    data.split(|&b| b == b'\n')
        .filter(|line| !line.is_empty())
        .map(|line| {
            let mut fields = line.split(|&b| b == b' ');
            let mut field = || fields.next().ok_or("incomplete Linux mount information");
            let id = std::str::from_utf8(field()?)?.parse()?;
            field()?;
            let device = field()?.to_vec();
            let raw_root = field()?;
            let root = raw_root
                .starts_with(b"/")
                .then(|| mount_path(raw_root))
                .transpose()?;
            Ok(Mount {
                id,
                device,
                root,
                point: mount_path(field()?)?,
            })
        })
        .collect()
}

struct Location<'a> {
    device: &'a [u8],
    within_volume: PathBuf,
    visible: PathBuf,
    existing: PathBuf,
    directory: fs::File,
}

fn open_directory(path: &Path) -> Result<(fs::File, u64)> {
    // O_PATH acquires metadata without opening a device or waiting on a FIFO.
    let file = fs::OpenOptions::new()
        .read(true)
        .custom_flags(0x200000)
        .open(path)?;
    if !file.metadata()?.is_dir() {
        return Err("expected a configured directory".into());
    }
    let info = fs::read_to_string(format!("/proc/self/fdinfo/{}", file.as_raw_fd()))?;
    let id: u64 = info
        .lines()
        .find_map(|l| l.strip_prefix("mnt_id:"))
        .ok_or("missing Linux mount ID")?
        .trim()
        .parse()?;
    Ok((file, id))
}

fn kernel_name(file: &fs::File) -> std::io::Result<PathBuf> {
    fs::read_link(format!("/proc/self/fd/{}", file.as_raw_fd()))
}

fn checked_name(current: &Path, file: &fs::File, id: u64, name: PathBuf) -> Result<PathBuf> {
    // The Documents portal can invalidate a FUSE directory entry while
    // its handle is still live. procfs then briefly reports a deleted
    // name. Never trim that suffix to construct a path: it is legal text.
    if name
        .as_os_str()
        .as_encoded_bytes()
        .strip_suffix(b" (deleted)")
        == Some(current.as_os_str().as_encoded_bytes())
    {
        let (again, mount) = open_directory(current)?;
        let held = file.metadata()?;
        let found = again.metadata()?;
        if mount != id || held.dev() != found.dev() || held.ino() != found.ino() {
            return Err("Linux directory changed during recovery selection".into());
        }
        let refreshed = kernel_name(file)?;
        if refreshed != kernel_name(&again)? || refreshed != current {
            return Err("Linux directory name changed during recovery selection".into());
        }
        return Ok(refreshed);
    }
    Ok(name)
}

impl<'a> Location<'a> {
    fn select(path: &Path, mounts: &'a [Mount]) -> Result<Self> {
        let (current, suffix) = crate::profile::resolve_source(path)?;
        let (file, id) = open_directory(&current)?;
        let mount = mounts
            .iter()
            .find(|m| m.id == id)
            .ok_or("Linux mount changed during recovery selection")?;
        // Use the kernel's spelling of the held directory. realpath can keep
        // the supplied casing on a casefold mount, while mountinfo names the
        // stored directory entry.
        let existing = checked_name(&current, &file, id, kernel_name(&file)?)?;
        let visible = existing.join(suffix);
        let within_volume = mount
            .root
            .as_ref()
            .ok_or("unsupported Linux mount root for a selected directory")?
            .join(visible.strip_prefix(&mount.point)?);
        Ok(Self {
            device: &mount.device,
            within_volume,
            visible,
            existing,
            directory: file,
        })
    }

    fn contains_by_identity(&self, selected: &Self) -> Result<bool> {
        let protected = self.directory.metadata()?;
        let required = self.visible.strip_prefix(&self.existing)?;
        for parent in selected.existing.ancestors() {
            // Until the reserved name exists we cannot ask for its inode.
            // Under the same pinned parent, reserve its ASCII case variants
            // too, without relying on a probe that would write into it.
            let mut relative = selected.visible.strip_prefix(parent)?.iter();
            if required.iter().all(|name| {
                relative.next().is_some_and(|part| {
                    name.as_encoded_bytes()
                        .eq_ignore_ascii_case(part.as_encoded_bytes())
                })
            }) {
                let ancestor = fs::metadata(parent)?;
                if ancestor.dev() == protected.dev() && ancestor.ino() == protected.ino() {
                    return Ok(true);
                }
            }
        }
        Ok(false)
    }

    fn overlaps(&self, device: &[u8], other: &Path) -> bool {
        self.device == device
            && (self.within_volume.starts_with(other) || other.starts_with(&self.within_volume))
    }
}

/// Compare the selected directory on its filesystem, including a not-yet-created
/// suffix under a bind mount of the shipping directory or one of its descendants.
pub(crate) fn inside_shipping(selected: &Path, roots: &[PathBuf]) -> Result<bool> {
    let mounts = read_mounts()?;
    let selected = Location::select(selected, &mounts)?;
    for root in roots {
        let protected = Location::select(root, &mounts)?;
        // A subtree mounted inside the installed profile also exposes the
        // original location used as the source of that mount.
        let nested_mount = mounts.iter().any(|m| {
            m.device == selected.device
                && m.point.starts_with(&protected.visible)
                && m.root
                    .as_ref()
                    .is_some_and(|r| selected.within_volume.starts_with(r))
        });
        if selected.visible.starts_with(&protected.visible)
            || (selected.device == protected.device
                && selected.within_volume.starts_with(&protected.within_volume))
            || nested_mount
            || protected.contains_by_identity(&selected)?
        {
            return Ok(true);
        }
    }
    Ok(false)
}

/// Use one bounded mount table per admission, including profiles that have
/// hundreds of media folders. Resolve one media directory at a time.
pub(crate) fn require_separate_media<'a>(
    protected: &[PathBuf],
    sources: impl Iterator<Item = &'a Path>,
) -> Result<()> {
    let mounts = read_mounts()?;
    let profiles = protected
        .iter()
        .map(|root| Location::select(root, &mounts))
        .collect::<Result<Vec<_>>>()?;
    for source in sources {
        let media = Location::select(source, &mounts)?;
        for private in &profiles {
            if private.visible.starts_with(&media.visible)
                || media.visible.starts_with(&private.visible)
                || private.overlaps(media.device, &media.within_volume)
                || private.contains_by_identity(&media)?
                || media.contains_by_identity(private)?
                || mounts.iter().any(|m| {
                    (m.device == private.device
                        && m.point.starts_with(&media.visible)
                        && m.root
                            .as_ref()
                            .is_none_or(|root| private.overlaps(&m.device, root)))
                        || (m.device == media.device
                            && m.point.starts_with(&private.visible)
                            && m.root
                                .as_ref()
                                .is_none_or(|root| media.overlaps(&m.device, root)))
                })
            {
                return Err("Choose separate directories. A configured media source overlaps a private profile through an alias or Linux mount.".into());
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn recheck_a_disconnected_name_without_accepting_another_directory() {
        let base = std::env::temp_dir()
            .canonicalize()
            .unwrap()
            .join(format!("ifw-mount-name-{}", std::process::id()));
        fs::create_dir(&base).unwrap();
        let path = base.join("Camera");
        let literal = base.join("Camera (deleted)");
        fs::create_dir(&path).unwrap();
        fs::create_dir(&literal).unwrap();
        let (held, id) = open_directory(&path).unwrap();
        assert_eq!(
            checked_name(&path, &held, id, literal.clone()).unwrap(),
            path
        );
        assert!(checked_name(&path, &held, id ^ 1, literal.clone()).is_err());
        let (other, other_id) = open_directory(&literal).unwrap();
        assert_eq!(
            checked_name(&literal, &other, other_id, kernel_name(&other).unwrap()).unwrap(),
            literal
        );
        let moved = base.join("Moved");
        fs::rename(&path, &moved).unwrap();
        assert!(checked_name(&path, &held, id, literal.clone()).is_err());
        // Even a link to the same inode cannot restore the original kernel name.
        std::os::unix::fs::symlink(&moved, &path).unwrap();
        assert!(checked_name(&path, &held, id, literal.clone()).is_err());
        fs::remove_file(&path).unwrap();
        fs::create_dir(&path).unwrap();
        assert!(checked_name(&path, &held, id, literal.clone()).is_err());
        fs::remove_dir(&moved).unwrap();
        assert!(checked_name(&moved, &held, id, kernel_name(&held).unwrap()).is_err());
        fs::remove_dir(&path).unwrap();
        fs::remove_dir(&literal).unwrap();
        fs::remove_dir(&base).unwrap();
    }
}
