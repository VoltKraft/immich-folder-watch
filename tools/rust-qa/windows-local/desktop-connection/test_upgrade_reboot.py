"""Offline simulation of the Windows upgrade client's MSI result handling.

Run on Linux with IFW_TEST_RUSTC set to the absolute path of the project rustc. The harness
never loads an MSI, runs a PE or requests a restart. It compiles the product
branches directly and records the full exit argument before POSIX truncation.
Native installer and post-restart observations remain separate.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[4] / 'rust/apps/immich-folder-watch/src/upgrade'
RUSTC = os.environ.get('IFW_TEST_RUSTC')


def simulation():
    """Compile the two production result branches with a synthetic Windows API boundary."""
    cli = (SOURCE / 'main.rs').read_text(encoding='utf-8')
    windows = (SOURCE / 'windows.rs').read_text(encoding='utf-8')
    minor = (SOURCE / 'windows/minor.rs').read_text(encoding='utf-8')
    # Keep argument parsing, the Windows entry point and the exit conversion.
    # Select the Windows run() without enabling Windows APIs on the Linux host.
    cli = cli[cli.index('struct Options {'):cli.index('#[cfg(not(all(windows,')]
    selector = '#[cfg(all(windows, target_arch = "x86_64"))]'
    if cli.count(selector) != 1:
        raise ValueError('Review the platform selection in the upgrade client.')
    cli = cli.replace(selector, '')
    # The WPF fixture begins after package verification and image admission.
    # The minor-update fixture instead exercises its full install() function.
    wpf = windows[windows.index('    let properties = if rollback {'):]
    update = minor[minor.index('pub(super) fn install('):]
    return r"""
#![forbid(unsafe_code)]
use ::std::{ffi::OsString, io, path::PathBuf};
mod std {
    pub use ::std::env;
    pub mod process {
        pub fn exit(code: i32) -> ! {
            println!("exit {code}");
            ::std::process::exit(0)
        }
    }
}
mod windows {
    use ::std::{env, io, path::Path};
    const SHIPPING: &str = "shipping";
    const SUCCESSOR: &str = "successor";

    fn install_package(source: &Path, properties: &str) -> u32 {
        println!("install {} {properties}", source.display());
        env::var("RESULT").unwrap().parse().unwrap()
    }
    fn require_family(family: &str) -> io::Result<()> {
        println!("family {family}");
        if env::var("REGISTRATION").unwrap() == "missing" {
            return Err(io::Error::other("Missing successor"));
        }
        Ok(())
    }
    fn installed(product: &str) -> io::Result<bool> {
        println!("installed {product}");
        Ok(env::var("REGISTRATION").unwrap() == "retained")
    }
    mod minor {
        use ::std::{io, path::Path};
        struct Admission { path: &'static Path }
        impl Admission {
            fn acquire() -> io::Result<Self> {
                Ok(Self { path: Path::new("/installed") })
            }
            fn verify(&self, updated: bool) -> io::Result<()> {
                println!("verify {updated}");
                Ok(())
            }
        }
""" + update + r"""
    }
    pub(super) fn install(package: &Path, rollback: bool) -> io::Result<u32> {
        if package == Path::new("/minor.msi") { return minor::install(package, rollback); }
        let path = Path::new("/old");
        let source = package.to_path_buf();
        let (image_guard, source_guard, target) = (String::new(), String::new(), String::new());
""" + wpf + "\n}\n" + cli


@unittest.skipUnless(sys.platform == 'linux' and RUSTC, 'Set IFW_TEST_RUSTC for the offline Linux simulation')
class UpgradeReboot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        area = tempfile.TemporaryDirectory()
        cls.addClassCleanup(area.cleanup)
        cls.client = Path(area.name) / 'simulation'
        subprocess.run([RUSTC, '--edition=2024', '-Dwarnings', '-', '-o', cls.client],
                       text=True, input=simulation(), cwd=area.name, check=True, timeout=30)

    def exercise(self, name, result, probes, exit_code, *, registration='ok', rollback=False):
        args = [self.client]
        if rollback:
            args.append('--rollback-trial')
        args.append('/' + name + '.msi')
        output = subprocess.run(args, text=True, capture_output=True, check=True, timeout=5,
                                env=dict(RESULT=str(result), REGISTRATION=registration))
        trial = ' IFW_ROLLBACK=1' if rollback else ''
        if name == 'wpf':
            properties = f'IFW_CUTOVER_TEST=1{trial} REBOOT=ReallySuppress'
            initial = []
        else:
            properties = f'REINSTALL=ALL REINSTALLMODE=vamus REBOOT=ReallySuppress{trial}'
            initial = ['verify false']
        self.assertEqual(output.stdout.splitlines(),
                         [*initial, f'install /{name}.msi {properties}', *probes, f'exit {exit_code}'])
        return output.stderr

    def test_wpf_preserves_full_status_only_after_both_registration_checks(self):
        for result in (0, 1641, 3010):
            with self.subTest(result=result):
                checks = ['family successor', 'installed shipping']
                self.exercise('wpf', result, checks, result)
                self.assertIn('Missing successor',
                              self.exercise('wpf', result, checks[:1], 1, registration='missing'))
                self.assertIn('predecessor is still registered',
                              self.exercise('wpf', result, checks, 1, registration='retained'))

    def test_minor_returns_restart_error_without_accepting_either_image_set(self):
        for result in (1641, 3010):
            with self.subTest(result=result):
                self.assertIn('Complete it before opening the imported profile.',
                              self.exercise('minor', result, [], 1))

    def test_normal_commit_and_forced_rollback_remain_distinct(self):
        self.exercise('minor', 0, ['verify true'], 0)
        self.exercise('minor', 1603, ['verify false'], 1603, rollback=True)
        self.exercise('wpf', 1603, [], 1603, rollback=True)


if __name__ == '__main__':
    unittest.main()
