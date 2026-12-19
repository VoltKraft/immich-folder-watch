"""Check the alternative against user-space ABI values without issuing system calls."""
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import source_kit_trial as trial
    import kit_sources
finally:
    sys.path.pop(0)

CACHED = Path(__file__).resolve().parents[4] / 'artifacts/rust/cargo-home/registry/cache/ifw-originals'
ARCHIVE = CACHED / (trial.NAME + '.crate')

# Each row holds the four public requests for one argument layout.
C_PROBE = """
#include <stdio.h>
#include <sys/ioctl.h>
#define CHECK(n) do { \\
    typedef unsigned char payload[n]; \\
    unsigned requests[] = { _IO(g,i), _IOW(g,i,payload), _IOR(g,i,payload), _IOWR(g,i,payload) }; \\
    if (fwrite(requests, sizeof requests, 1, stdout) != 1) return 1; \\
} while (0)
int main(void) {
    for (unsigned g=0; g<256; ++g)
        for (unsigned i=0; i<256; ++i) {
            CHECK(1); CHECK(8); CHECK(255); CHECK(256); CHECK(16383);
        }
    return fflush(stdout) != 0;
}
"""

RUST_PROBE = """
#![allow(non_snake_case)]
use std::mem::size_of;
use std::io::Write;
type Ioctl = u64;
include!("libc_ioctl_trial.rs");

fn sample<const N: usize>(out: &mut Vec<u8>, g: u32, i: u32) {
    for word in [_IO(g,i), _IOW::<[u8;N]>(g,i), _IOR::<[u8;N]>(g,i), _IOWR::<[u8;N]>(g,i)] {
        out.extend_from_slice(&u32::try_from(word).unwrap().to_ne_bytes());
    }
}

fn main() {
    let mut stream = Vec::new();
    for g in 0..256 {
        for i in 0..256 {
            sample::<1>(&mut stream,g,i);
            sample::<8>(&mut stream,g,i);
            sample::<255>(&mut stream,g,i);
            sample::<256>(&mut stream,g,i);
            sample::<16383>(&mut stream,g,i);
        }
    }
    std::io::stdout().write_all(&stream).unwrap();
}
"""


class LibcTrial(unittest.TestCase):
    def test_refuse_new_input_before_staging(self):
        with self.assertRaisesRegex(ValueError, 'archive'):
            trial.stage(b'altered', None)
        with self.assertRaisesRegex(ValueError, 'Linux source'):
            trial.substitute(b'altered')

    @unittest.skipUnless(ARCHIVE.is_file(), 'Needs original libc crate')
    def test_all_files_and_no_reuse_of_existing_output(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work)
            data = ARCHIVE.read_bytes()
            receipt = trial.stage(data, output)
            self.assertEqual(len(receipt['omitted']), 8)
            root = output / trial.NAME
            self.assertFalse((root / 'src/unix/nto').exists())
            files = {path.relative_to(root).as_posix(): trial.sha(path.read_bytes())
                     for path in root.rglob('*') if path.is_file()}
            del files['.cargo-checksum.json']
            self.assertEqual(len(files), 444)
            self.assertEqual(files, json.loads((root / '.cargo-checksum.json').read_bytes())['files'])
            self.assertEqual(trial.sha(trial.canonical(files)), receipt['trialTreeSha256'])
            self.assertEqual(receipt['trialTreeSha256'],
                             '798dafbc37a57f6c3353a1b8d7d63a5db74c69d3e7d045fa1469f272574ee737')
            with self.assertRaises(FileExistsError):
                trial.stage(data, output)

    @unittest.skipUnless(sys.platform == 'linux' and platform.machine() == 'x86_64'
                         and shutil.which('cc') and shutil.which('rustc'), 'Requires Linux x64 C and Rust')
    def test_ioctl_encoding_matches_system_headers(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            shutil.copyfile(trial.REPLACEMENT, root / trial.REPLACEMENT.name)
            (root / 'probe.rs').write_text(RUST_PROBE, encoding='utf-8')
            (root / 'probe.c').write_text(C_PROBE, encoding='utf-8')
            subprocess.run(['cc', '-std=c11', 'probe.c', '-o', 'c-probe'], check=True, cwd=root)
            subprocess.run(['rustc', '--edition=2021', 'probe.rs', '-o', 'rust-probe'], check=True, cwd=root)
            expected = subprocess.check_output([root / 'c-probe'])
            actual = subprocess.check_output([root / 'rust-probe'])
            self.assertEqual(len(expected), 256 * 256 * 5 * 4 * 4)
            self.assertEqual(hashlib.sha256(actual).digest(), hashlib.sha256(expected).digest())


GUI = CACHED.parents[3] / 'gui-registry/6180fb196854c578a398941baffb13c57983db14814a7fc34d4a87c7d0fab2ac'
INPUTS = GUI / 'registry/cache/reviewed'


@unittest.skipUnless(INPUTS.is_dir(), 'Requires the reviewed GUI archives')
class OptionalInputTests(unittest.TestCase):
    def test_repack_and_replay_only_exact_reviewed_bytes(self):
        for name, digest in kit_sources.DERIVED.items():
            raw = (INPUTS / (name + '.crate')).read_bytes()
            packed = kit_sources.archive(name, raw)
            self.assertEqual(kit_sources.sha(packed), digest)
            self.assertEqual(kit_sources.archive(name, packed), packed)
            self.assertEqual(kit_sources.files(name, packed), kit_sources.files(name, raw))
            for bad in (raw[:-1], packed + b'x'):
                with self.assertRaisesRegex(ValueError, 'Unexpected source'):
                    kit_sources.archive(name, bad)

    def test_only_reviewed_changes(self):
        with tempfile.TemporaryDirectory() as work:
            for name, digest in [
                (trial.MATH, '493100eb285755c98deebe83cc4791bfa6480bb5044e7c7609e721c55ee90db2'),
                (trial.XML, '56765202377c1bcc0da87bab25926e419ae6fac1fc3845f51685d2c686c4e716'),
            ]:
                raw = (INPUTS / (name + '.crate')).read_bytes()
                report = trial.stage(raw, Path(work), name)
                self.assertEqual(report['trialTreeSha256'], digest)
                with self.assertRaisesRegex(ValueError, 'Wrong archive'):
                    trial.stage(raw, Path(work), trial.NAME)

    @unittest.skipUnless(shutil.which('cargo'), 'Requires Cargo')
    def test_xml_default_and_rejected_html(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            vendor = root / 'vendor'
            vendor.mkdir()
            trial.stage((INPUTS / (trial.XML + '.crate')).read_bytes(), vendor, trial.XML)
            # Materialize the exact dependency from its archive, not from a network registry.
            raw = (INPUTS / 'memchr-2.8.3.crate').read_bytes()
            self.assertEqual(trial.sha(raw), 'cf8baf1c55e62ffcace7a9f06f4bd9cd3f0c4beb022d3b367256b91b87513d98')
            files = trial.unpack('memchr v2.8.3', raw)
            trial.materialize(files, vendor / 'memchr-2.8.3', trial.sha(raw))
            (root / 'Cargo.toml').write_text(
                '[package]\nname="probe"\nversion="0.0.0"\nedition="2021"\n'
                '[dependencies]\nquick-xml="=0.41.0"\n[workspace]\n', encoding='utf-8')
            (root / 'src').mkdir()
            (root / 'src/main.rs').write_text("""
use quick_xml::escape::unescape;
fn main() {
    assert_eq!(unescape("&gt;&lt;&amp;&quot;&apos;&#65;&#x41;").unwrap(), "><&\\"'AA");
    assert!(unescape("&nbsp;").is_err());
}
""", encoding='utf-8')
            options = ['--offline', '--config', 'source.crates-io.replace-with="trial"',
                       '--config', 'source.trial.directory=' + json.dumps(str(vendor)),
                       '--target-dir', str(root / 'target')]
            subprocess.run(['cargo', 'run', '--quiet', *options], check=True, cwd=root)
            blocked = subprocess.run(['cargo', 'check', *options, '--features', 'quick-xml/escape-html'],
                                     cwd=root, capture_output=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn(b'HTML entities excluded from this private source trial', blocked.stderr)

    def test_removed_examples_preserve_extension_and_other_manifest_fields(self):
        import tomllib

        name = kit_sources.X11RB
        raw = (INPUTS / (name + '.crate')).read_bytes()
        original = kit_sources._read(name, raw)
        reduced = kit_sources.files(name, raw)
        self.assertEqual(original.keys() - reduced.keys(), {'examples/record.rs', 'examples/tutorial.rs'})
        for path in ('Cargo.toml', 'Cargo.toml.orig'):
            expected = tomllib.loads(original[path].decode())
            expected['example'] = [item for item in expected['example'] if item['name'] not in ('record', 'tutorial')]
            self.assertIn('record', expected['features'])
            self.assertEqual(tomllib.loads(reduced[path].decode()), expected)
        for path in reduced.keys() - {'Cargo.toml', 'Cargo.toml.orig'}:
            self.assertEqual(original[path], reduced[path])

    def test_policy_absence_and_exact_ui_test_locations(self):
        for name in (kit_sources.MEMCHR, kit_sources.ZEROCOPY):
            raw = (INPUTS / (name + '.crate')).read_bytes()
            original = kit_sources._read(name, raw)
            reduced = kit_sources.files(name, raw)
            hashes = {k: trial.sha(v) for k, v in reduced.items()}
            self.assertEqual(kit_sources.baseline_hashes(name, hashes), {k: trial.sha(v) for k, v in original.items()})
            if name == kit_sources.MEMCHR:
                hashes['AI_POLICY.md'] = trial.sha(original.pop('AI_POLICY.md'))
            else:
                path = 'tests/ui/diagnostic-not-implemented.rs'
                hashes[path] = trial.sha(original[path])
                self.assertEqual(trial.sha(reduced[path]),
                                 'e98b8bf4cdef27a8c2225d99a9640516047cd1cf53685e132c2886a9292fd80d')
                self.assertEqual(reduced[path][:1589], original[path][:1589])
                self.assertEqual(reduced[path][3510:], original[path][3510:])
                self.assertEqual(list(map(len, reduced[path].splitlines())), list(map(len, original[path].splitlines())))
                original.pop(path)
                reduced.pop(path)
            self.assertEqual(original, reduced)
            with self.assertRaisesRegex(ValueError, 'projected member'):
                kit_sources.baseline_hashes(name, hashes)

    @unittest.skipUnless(shutil.which('rustc'), 'Requires Rust for the complete character comparison')
    def test_reverse_mapping_agrees_for_every_unicode_scalar(self):
        name = kit_sources.XKEYSYM
        raw = (INPUTS / (name + '.crate')).read_bytes()
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for label, files in [('original', kit_sources._read(name, raw)), ('new', kit_sources.files(name, raw))]:
                directory = root / label
                trial.materialize(files, directory, kit_sources.PINS[name])
                source = str(directory / 'src/lib.rs')
                subprocess.run(['rustc', '--edition=2018', '-O', '--crate-name', label,
                                '--crate-type=rlib', source], cwd=root, check=True)
            extension = '.exe' if sys.platform == 'win32' else ''
            check = root / ('check' + extension)
            subprocess.run(['rustc', '--test', '--edition=2018', source, '-o', check], cwd=root, check=True)
            subprocess.run([check], cwd=root, check=True)
            (root / 'probe.rs').write_text("""
fn main() {
    let mut count = 0;
    for ch in (0..=0x10ffff).filter_map(char::from_u32) {
        assert_eq!(original::Keysym::from_char(ch).raw(), new::Keysym::from_char(ch).raw(), "{ch:?}");
        count += 1;
    }
    assert_eq!(count, 1_112_064);
}
""", encoding='utf-8')
            subprocess.run(['rustc', '--edition=2021', '-O', '--extern', 'original=liboriginal.rlib',
                            '--extern', 'new=libnew.rlib', 'probe.rs', '-o', check], cwd=root, check=True)
            subprocess.run([check], cwd=root, check=True)
