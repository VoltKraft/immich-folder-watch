"""Both Windows targets require exact runtime notices and architecture-specific imports."""
from io import BytesIO
import json
from pathlib import Path
import tarfile
import unittest
from unittest.mock import patch

import gnullvm_notices as runtime


ROOT = Path(__file__).resolve().parents[3]
X64 = 'x86_64-pc-windows-gnullvm'
ARM64 = 'aarch64-pc-windows-gnullvm'


def checkout(path):
    return (ROOT / path).read_bytes()


def synthetic_source(target):
    name = runtime.crate_name(target)
    files = {
        '.cargo_vcs_info.json': json.dumps(dict(
            git={'sha1': runtime.WINDOWS_RS},
            path_in_vcs='crates/targets/' + name.removeprefix('windows_'))).encode(),
        'Cargo.toml': (f'[package]\nname="{name}"\nversion="0.52.6"\n'
                       'license="MIT OR Apache-2.0"\n').encode(),
        'Cargo.toml.orig': b'', 'src/lib.rs': b'', 'build.rs': b'',
        runtime.LIBRARY: target.encode(),
        **{path: path.encode() for path in runtime.LICENSES},
    }
    output = BytesIO()
    with tarfile.open(fileobj=output, mode='w:gz') as archive:
        for path, data in files.items():
            entry = tarfile.TarInfo(name + '-0.52.6/' + path)
            entry.size = len(data)
            archive.addfile(entry, BytesIO(data))
    return output.getvalue(), {path: runtime.sha(data) for path, data in files.items()}


class WindowsImports(unittest.TestCase):
    def test_only_reviewed_target_and_input_row(self):
        with self.assertRaisesRegex(ValueError, 'target'):
            runtime.crate_name('x86_64-pc-windows-msvc')
        for target in (X64, ARM64):
            with self.subTest(target=target):
                data, hashes = synthetic_source(target)
                name = runtime.crate_name(target)
                original = dict(name=name.replace('gnullvm', 'msvc'), selected='MIT')
                pin = dict(baseline=runtime.canonical_digest(original), archive=runtime.sha(data),
                           tree=runtime.canonical_digest(hashes), library=hashes[runtime.LIBRARY])
                with patch.dict(runtime.PINS, {target: pin}), patch.dict(
                        runtime.LICENSES, {p: hashes[p] for p in runtime.LICENSES}):
                    runtime.verify_source(target, data)
                    row = runtime.row(target, original)
                    self.assertEqual(row['name'], name)
                    self.assertEqual(row['native'], {runtime.LIBRARY: pin['library']})
                    self.assertEqual(row['compilerTree']['compilerTreeSha256'], pin['tree'])
                    self.assertEqual(row['selected'], 'MIT')
                    with self.assertRaisesRegex(ValueError, 'baseline'):
                        runtime.row(target, dict(original, selected='Apache-2.0'))
                    with self.assertRaisesRegex(ValueError, 'archive'):
                        runtime.verify_source(target, data + b'!')
                    with patch.dict(pin, library='wrong'):
                        with self.assertRaisesRegex(ValueError, 'import library'):
                            runtime.verify_source(target, data)


class WindowsNotices(unittest.TestCase):
    def setUp(self):
        self.licenses = {path: path.encode() for path in runtime.LICENSES}
        fake = patch.dict(runtime.LICENSES, {p: runtime.sha(raw) for p, raw in self.licenses.items()})
        fake.start()
        self.addCleanup(fake.stop)

    def members(self, target):
        prefix = 'crates/' + runtime.crate_name(target) + '-0.52.6/'
        return {prefix + path: raw for path, raw in self.licenses.items()}

    def test_all_notices_are_pinned_and_reachable_from_manifest(self):
        for target in (X64, ARM64):
            with self.subTest(target=target):
                members = self.members(target)
                components = runtime.add(members, target, checkout)
                paths = {p for item in components.values() for p in item['notices']}
                self.assertEqual(paths, {p for p in members if not p.endswith('/license-apache-2.0')})
                self.assertEqual(components['windows-rs']['licenseConcluded'], 'MIT')
                self.assertIn(b'Lucent', members['repository/rust/audit/notices/mingw-w64-credits.txt'])
                self.assertIn(b'Keith Marshall', members['repository/rust/audit/notices/mingw-w64-credits.txt'])
                self.assertIn(b'2009, 2010', members['repository/rust/audit/notices/mingw-w64-DISCLAIMER'])

    def test_wrong_target_drift_and_collisions_are_rejected_before_updates(self):
        members = self.members(X64)
        with self.assertRaisesRegex(ValueError, 'windows-rs notice'):
            runtime.add(members, ARM64, checkout)
        for path in runtime.HASHES:
            with self.subTest(path=path):
                with self.assertRaisesRegex(ValueError, 'GNU LLVM notice'):
                    runtime.add(members, X64, lambda p: b'changed' if p == path else checkout(p))
                self.assertEqual(members, self.members(X64))
                duplicate = dict(members)
                duplicate['repository/' + path] = checkout(path)
                with self.assertRaisesRegex(ValueError, 'duplicate'):
                    runtime.add(duplicate, X64, checkout)
                self.assertEqual(len(duplicate), len(members) + 1)


if __name__ == '__main__':
    unittest.main()
