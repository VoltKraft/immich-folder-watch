//! Host-side upgrade of the current user's installed x86_64 Flatpak.
use std::{io, path::Path};

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod linux;

fn main() -> std::process::ExitCode {
    let mut args = std::env::args_os().skip(1);
    if let Some(input) = args.next()
        && (input == "--from-origin" || Path::new(&input).is_absolute())
        && args.next().is_none()
    {
        return match install((input != "--from-origin").then(|| Path::new(&input))) {
            Ok(()) => std::process::ExitCode::SUCCESS,
            Err(error) => {
                eprintln!("{error}");
                std::process::ExitCode::FAILURE
            }
        };
    }
    eprintln!("Usage: immich-folder-watch-flatpak-upgrade --from-origin | ABSOLUTE-BUNDLE-PATH");
    std::process::ExitCode::FAILURE
}

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
fn install(bundle: Option<&Path>) -> io::Result<()> {
    linux::install(bundle)
}

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
fn install(_: Option<&Path>) -> io::Result<()> {
    Err(io::Error::other("This upgrade requires a Linux x64 host."))
}
