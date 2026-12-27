//! Native Windows Installer client for a predecessor and MSI selected by the package builder.
use std::{ffi::OsString, io, path::PathBuf};

#[cfg(all(windows, target_arch = "x86_64"))]
#[path = "../windows_inventory.rs"]
mod inventory;
#[cfg(all(windows, target_arch = "x86_64"))]
mod windows;

struct Options {
    package: PathBuf,
    rollback_trial: bool,
}

impl Options {
    fn parse(mut args: impl Iterator<Item = OsString>) -> io::Result<Self> {
        let usage = || {
            io::Error::other(
                "Usage: immich-folder-watch-upgrade.exe [--rollback-trial] ABSOLUTE-MSI-PATH",
            )
        };
        let first = args.next().ok_or_else(usage)?;
        let rollback_trial = first == "--rollback-trial";
        let package = if rollback_trial {
            args.next().ok_or_else(usage)?
        } else {
            first
        };
        let package = PathBuf::from(package);
        if args.next().is_some()
            || !package.is_absolute()
            || !package
                .extension()
                .is_some_and(|ext| ext.eq_ignore_ascii_case("msi"))
        {
            return Err(usage());
        }
        Ok(Self {
            package,
            rollback_trial,
        })
    }
}

fn main() {
    let result = Options::parse(std::env::args_os().skip(1)).and_then(run);
    let status = result.unwrap_or_else(|error| {
        eprintln!("{error}");
        1
    });
    std::process::exit(status as i32);
}

#[cfg(all(windows, target_arch = "x86_64"))]
fn run(options: Options) -> io::Result<u32> {
    windows::install(&options.package, options.rollback_trial)
}

#[cfg(not(all(windows, target_arch = "x86_64")))]
fn run(
    Options {
        package,
        rollback_trial,
    }: Options,
) -> io::Result<u32> {
    let _ = (package, rollback_trial);
    Err(io::Error::other("This installer requires Windows x64."))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn accept_only_a_package_and_the_optional_rollback_switch() {
        let package = std::env::temp_dir().join("candidate.msi").into_os_string();
        let parse = |args: Vec<OsString>| Options::parse(args.into_iter());
        assert!(!parse(vec![package.clone()]).unwrap().rollback_trial);
        assert!(
            parse(vec!["--rollback-trial".into(), package.clone()])
                .unwrap()
                .rollback_trial
        );
        assert!(parse(vec![package.clone(), "TRANSFORMS=other.mst".into()]).is_err());
        assert!(parse(vec!["--sha256".into(), package]).is_err());
        assert!(parse(vec!["relative.msi".into()]).is_err());
        assert!(parse(vec!["--rollback-trial".into()]).is_err());
    }
}
