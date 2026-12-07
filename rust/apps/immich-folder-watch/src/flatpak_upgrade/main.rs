//! Host-side upgrade of the current user's installed x86_64 Flatpak.
use std::io;

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
mod linux;

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("{e}");
            std::process::ExitCode::FAILURE
        }
    }
}

#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
fn run() -> io::Result<()> {
    use std::{ffi::OsStr, path::Path};
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let command = |input: &OsStr, prepare: bool| {
        if input == "--from-origin" {
            linux::install(None, prepare)
        } else if Path::new(input).is_absolute() {
            linux::install(Some(Path::new(input)), prepare)
        } else {
            Err(io::Error::other(
                "Specify --from-origin or an absolute bundle path.",
            ))
        }
    };
    match args.as_slice() {
        [one, two] if one == "--update-imported-profile" && two == "--from-origin" => {
            linux::update_imported()
        }
        [one] if one == "--park-profile" => linux::profile_command(true, false),
        [one] if one == "--restore-parked-profile" => linux::profile_command(false, false),
        [one, two]
            if one == "--restore-parked-profile" && two == "--original-donor-keep-rust-copy" =>
        {
            linux::profile_command(false, true)
        }
        [one, two] if one == "--prepare-profile-update" => command(two, true),
        [one] => command(one, false),
        _ => Err(io::Error::other(
            "Usage: immich-folder-watch-flatpak-upgrade [--prepare-profile-update] (--from-origin | ABSOLUTE-BUNDLE-PATH) | --park-profile | --update-imported-profile --from-origin | --restore-parked-profile [--original-donor-keep-rust-copy]",
        )),
    }
}

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
fn run() -> io::Result<()> {
    Err(io::Error::other("This upgrade requires a Linux x64 host."))
}
