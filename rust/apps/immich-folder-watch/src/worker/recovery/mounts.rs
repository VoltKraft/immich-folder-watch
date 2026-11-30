//! Detect existing Linux bind mounts that expose a private restore destination
//! below a configured source, including mounts below the visible watch root.
use crate::Result;
use std::{
    ffi::OsString,
    fs,
    io::{self, Read},
    os::{
        fd::AsRawFd,
        unix::{ffi::OsStringExt, fs::OpenOptionsExt},
    },
    path::{Path, PathBuf},
};

struct Mount {
    id: u64,
    device: Vec<u8>,
    root: PathBuf,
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
            Ok(Mount {
                id,
                device,
                root: mount_path(field()?)?,
                point: mount_path(field()?)?,
            })
        })
        .collect()
}

struct Location<'a> {
    device: &'a [u8],
    within_volume: PathBuf,
    visible: PathBuf,
}

impl<'a> Location<'a> {
    fn select(path: &Path, mounts: &'a [Mount]) -> Result<Self> {
        let mut ancestor = path;
        let current = loop {
            match ancestor.canonicalize() {
                Ok(p) => break p,
                Err(e) if e.kind() == io::ErrorKind::NotFound => {
                    if fs::symlink_metadata(ancestor).is_ok() {
                        return Err("configured directory contains an unresolved link".into());
                    }
                    ancestor = ancestor.parent().ok_or(e)?;
                }
                Err(e) => return Err(e.into()),
            }
        };
        // O_PATH acquires metadata without opening a device or waiting on a FIFO.
        let file = fs::OpenOptions::new()
            .read(true)
            .custom_flags(0x200000)
            .open(&current)?;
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
        let mount = mounts
            .iter()
            .find(|m| m.id == id)
            .ok_or("Linux mount changed during recovery selection")?;
        let visible = current.join(path.strip_prefix(ancestor)?);
        let within_volume = mount.root.join(visible.strip_prefix(&mount.point)?);
        Ok(Self {
            device: &mount.device,
            within_volume,
            visible,
        })
    }

    fn overlaps(&self, device: &[u8], other: &Path) -> bool {
        self.device == device
            && (self.within_volume.starts_with(other) || other.starts_with(&self.within_volume))
    }
}

pub(super) fn require_separate_media<'a>(
    private: &Path,
    sources: impl Iterator<Item = &'a Path>,
) -> Result<()> {
    let mounts = read_mounts()?;
    let private = Location::select(private, &mounts)?;
    for source in sources {
        let media = Location::select(source, &mounts)?;
        if private.overlaps(media.device, &media.within_volume)
            || mounts.iter().any(|m| {
                m.point.starts_with(&media.visible) && private.overlaps(&m.device, &m.root)
            })
        {
            return Err("a configured media source overlaps the private recovery profile through a Linux mount".into());
        }
    }
    Ok(())
}
