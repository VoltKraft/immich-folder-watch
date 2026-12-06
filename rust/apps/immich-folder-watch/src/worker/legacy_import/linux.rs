//! Query Flatpak's own installation and running-instance inventories.
use std::{
    fs, io,
    os::unix::{ffi::OsStrExt, fs::MetadataExt},
    process::Command,
};

const APP: &[u8] = b"io.github.voltkraft.immich-folder-watch";

pub(super) fn inside_flatpak() -> io::Result<bool> {
    std::path::Path::new("/.flatpak-info").try_exists()
}

/// Validate from the root down so a different local user cannot swap an ancestor
/// while SQLite opens files by name. A sticky shared directory can protect a child
/// owned by the importing user (as with a private test directory under /tmp).
pub(super) fn trusted_directory(path: &std::path::Path) -> io::Result<()> {
    use std::path::Component;
    let uid = fs::metadata("/proc/self")?.uid();
    let mut prefix = std::path::PathBuf::new();
    for component in path.components() {
        if !matches!(component, Component::RootDir | Component::Normal(_)) {
            return Err(io::Error::other(
                "Select an absolute directory without relative components.",
            ));
        }
        prefix.push(component);
        let info = fs::symlink_metadata(&prefix)?;
        if !info.is_dir()
            || (info.uid() != 0 && info.uid() != uid)
            || (info.mode() & 0o022 != 0 && info.mode() & 0o1000 == 0)
        {
            return Err(io::Error::other(format!(
                "The profile needs trusted directory ancestors. Check the owner and permissions of {}.",
                prefix.display()
            )));
        }
    }
    Ok(())
}

pub(super) fn require_retired() -> io::Result<()> {
    if inside_flatpak()? {
        return Err(io::Error::other(
            "Quit Immich Folder Watch in all sessions and uninstall the Flatpak, keeping its app data. Open the portable Rust application and choose Import profile.",
        ));
    }
    for args in [
        &["list", "--app", "--columns=application"][..],
        &["ps", "--columns=application"][..],
    ] {
        let result = Command::new("/usr/bin/flatpak")
            .args(args)
            .env("LC_ALL", "C")
            .output()?;
        if !result.status.success() {
            return Err(io::Error::other(
                "Could not verify the installed and running Flatpak applications.",
            ));
        }
        if result
            .stdout
            .split(|b| *b == b'\n')
            .any(|line| line.trim_ascii() == APP)
        {
            return Err(io::Error::other(
                "Quit the .NET application in all sessions and uninstall its Flatpak while keeping the application data.",
            ));
        }
    }
    // A Flatpak in another private XDG runtime can survive removal of its deployment.
    // The host PID namespace still sees the signed package's native apphost image.
    let uid = fs::metadata("/proc/self")?.uid();
    for entry in fs::read_dir("/proc")? {
        let entry = entry?;
        if !entry.file_name().as_bytes().iter().all(u8::is_ascii_digit) {
            continue;
        }
        let proc = entry.path();
        let process = match entry.metadata() {
            Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
            result => result?,
        };
        if process.uid() != uid {
            continue;
        }
        let name = match fs::read(proc.join("comm")) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
            result => result?,
        };
        if name.trim_ascii_end() != &b"immich-folder-watch"[..15] {
            continue;
        }
        let exe = match fs::read_link(proc.join("exe")) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => continue,
            result => result?,
        };
        let path = exe.as_os_str().as_bytes();
        let image = path.strip_suffix(b" (deleted)").unwrap_or(path);
        if image.ends_with(b"/lib/immich-folder-watch/immich-folder-watch") {
            return Err(io::Error::other(
                "A .NET Flatpak process is still running. Quit it in its original desktop session.",
            ));
        }
    }
    Ok(())
}
