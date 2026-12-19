"""Portable controls for the SDK-independent starter and process guard comparison."""
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import rebuild_imports as review


class ImportReplay(unittest.TestCase):
    def test_hash_before_use(self):
        with tempfile.TemporaryDirectory() as work:
            package = Path(work) / 'archive'
            package.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                review.checked(package, review.digest(b'original'))

    def test_keep_msi_ordinal_in_both_controls(self):
        imports = review.imports('arm64', review.GUARD)
        for hinted in (True, False):
            self.assertIn(' MsiSetPropertyW @145 NONAME\n',
                          review.definition('msi.dll', imports['msi.dll'], hinted))
            kernel = review.definition('KERNEL32.dll', imports['KERNEL32.dll'], hinted)
            self.assertIn(' CloseHandle @162\n' if hinted else ' CloseHandle\n', kernel)
            self.assertNotIn('NONAME', kernel)

    def test_only_the_two_platform_specific_hints_change(self):
        for program in (review.GUARD, review.STARTER):
            imports = [review.imports(arch, program) for arch in ('x64', 'arm64')]
            by_name = [{name: hint for table in entry.values() for name, hint in table.items()}
                       for entry in imports]
            self.assertEqual(by_name[0].keys(), by_name[1].keys())
            changed = {name for name, hint in by_name[0].items() if hint != by_name[1][name]}
            self.assertEqual(changed, set() if program == review.GUARD else {'lstrcpynW', 'ShellExecuteW'})

    def test_reject_image_changes_and_unexpected_control_changes(self):
        symbols = {'sample.dll': {'Name': 0x1234, 'Ordinal': '#9'}}
        original = b'head\x34\x12Name\0tail'
        control = b'head\0\0Name\0tail'
        review.compare(original, original, control, symbols)
        with self.assertRaisesRegex(ValueError, 'Rebuilt'):
            review.compare(original, control, control, symbols)
        for bad in (original, control[:-1], control.replace(b'Name', b'name')):
            with self.assertRaisesRegex(ValueError, 'difference'):
                review.compare(original, original, bad, symbols)
        for bad in (control, original * 2):
            with self.assertRaisesRegex(ValueError, 'named import hint'):
                review.compare(bad, bad, control, symbols)

    def metadata(self, work, names):
        target = review.TARGETS['x64']
        base = f'rust-std-1.100.0-{target}'
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode='w:xz') as archive:
            for name in ['LICENSE-MIT', *names]:
                entry = name if name == 'LICENSE-MIT' else f'rust-std-{target}/lib/rustlib/{target}/lib/{name}'
                member = tarfile.TarInfo(base + '/' + entry)
                member.size = 4
                archive.addfile(member, io.BytesIO(b'test'))
        return review.metadata(raw.getvalue(), target, Path(work))

    def test_only_metadata_enters_target_sysroot(self):
        names = ['libcore-0123456789abcdef.rmeta', 'libcompiler_builtins-0123456789abcdef.rmeta']
        with patch.object(review, 'MIT', review.digest(b'test')), tempfile.TemporaryDirectory() as work:
            self.metadata(work, [*names, 'libcore-0123456789abcdef.rlib', 'kernel32.lib', 'unrelated.rmeta'])
            self.assertEqual(sorted(p.name for p in Path(work).rglob('*') if p.is_file()), sorted(names))
        with tempfile.TemporaryDirectory() as work, self.assertRaisesRegex(ValueError, 'license'):
            self.metadata(work, names)
        for bad in [names[:1], names + ['libcore-0000000000000000.rmeta']]:
            with patch.object(review, 'MIT', review.digest(b'test')), tempfile.TemporaryDirectory() as work, \
                    self.assertRaisesRegex(ValueError, 'metadata'):
                self.metadata(work, bad)
