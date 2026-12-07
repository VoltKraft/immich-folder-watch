//! Host-side upgrade of the current user's installed x86_64 Flatpak.
use std::{io, path::Path};

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod linux;

fn main() -> std::process::ExitCode {
    let mut args = std::env::args_os().skip(1);
    if let Some(bundle) = args.next()
        && Path::new(&bundle).is_absolute()
        && args.next().is_none()
    {
        return match install(Path::new(&bundle)) {
            Ok(()) => std::process::ExitCode::SUCCESS,
            Err(error) => {
                eprintln!("{error}");
                std::process::ExitCode::FAILURE
            }
        };
    }
    eprintln!("Usage: immich-folder-watch-flatpak-upgrade ABSOLUTE-BUNDLE-PATH");
    std::process::ExitCode::FAILURE
}

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
fn install(bundle: &Path) -> io::Result<()> {
    linux::install(bundle)
}

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
fn install(_: &Path) -> io::Result<()> {
    Err(io::Error::other("This upgrade requires a Linux x64 host."))
}
