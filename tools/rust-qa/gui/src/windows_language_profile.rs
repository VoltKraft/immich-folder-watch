//! Open the settings of an explicitly marked, synthetic Windows observer profile.
use crate::windows_language::{APP_DIR, CONFIG};
use crate::windows_launcher::{pinned, pinned_settings};
use std::fs::File;
use std::io::{self, Read};
use std::path::{Component, PathBuf, Prefix};

const OWNER: &[u8] = b"ifw-language-profile-v1\n";

pub(super) fn open(root: PathBuf) -> io::Result<Option<File>> {
    let local = root.join("LOCALAPPDATA");
    let denied = || {
        io::Error::new(
            io::ErrorKind::PermissionDenied,
            "Invalid synthetic language profile",
        )
    };
    if !root.is_absolute()
        || !matches!(root.components().next(), Some(Component::Prefix(p))
            if matches!(p.kind(), Prefix::Disk(_) | Prefix::VerbatimDisk(_)))
        || root.components().any(|part| part == Component::ParentDir)
        || std::env::var_os("USERPROFILE").as_deref() != Some(root.as_os_str())
        || std::env::var_os("LOCALAPPDATA").as_deref() != Some(local.as_os_str())
    {
        return Err(denied());
    }

    // Pin from the drive to the leaf without following reparse points or sharing deletion.
    // Keep each directory until the settings file itself has been opened.
    let directories: Vec<_> = root.ancestors().collect();
    let mut pins = Vec::new();
    for path in directories.into_iter().rev() {
        pins.push(pinned(path, true, false)?);
    }
    let marker = pinned(&root.join("language.owner"), false, false)?;
    let mut contents = Vec::new();
    marker
        .take(OWNER.len() as u64 + 1)
        .read_to_end(&mut contents)?;
    if contents != OWNER {
        return Err(denied());
    }
    pins.push(pinned(&local, true, false)?);
    let app = local.join(APP_DIR);
    match pinned(&app, true, false) {
        Ok(directory) => pins.push(directory),
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error),
    }
    match pinned_settings(&app.join(CONFIG)) {
        Ok(file) => Ok(Some(file)),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(error) => Err(error),
    }
}
