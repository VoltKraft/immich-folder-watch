"""Private source recovery controls with synthetic archives and no external programs."""
from io import BytesIO
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


recovery = runpy.run_path(str(Path(__file__).with_name('candidate_recovery.py')))
sha = recovery['sha']
originals = recovery['originals']
verify_inputs = recovery['verify_inputs']


def transfer(source, pack=b'not an input'):
    inner = BytesIO()
    with ZipFile(inner, 'w') as archive:
        archive.writestr('candidate/originals.tar', source)
        archive.writestr('candidate/project.pack', pack)
    raw = inner.getvalue()
    outer = BytesIO()
    with ZipFile(outer, 'w') as archive:
        archive.writestr(recovery['ARCHIVE'], raw)
    return outer, sha(raw)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.destination = Path(tmp.name) / 'originals.tar'

    def test_selects_only_the_verified_source_tar_and_never_overwrites(self):
        data = b'private source inputs'
        archive, expected = transfer(data)
        with patch.dict(originals.__globals__, SOURCE=expected, ORIGINALS=sha(data)):
            originals(archive, self.destination)
            with self.assertRaises(FileExistsError):
                originals(archive, self.destination)
        self.assertEqual(self.destination.read_bytes(), data)
        self.assertEqual(list(self.destination.parent.iterdir()), [self.destination])

    def test_rejects_another_archive_even_with_the_same_input_payload(self):
        _, expected = transfer(b'input')
        archive, _ = transfer(b'input', b'another pack')
        with patch.dict(originals.__globals__, SOURCE=expected, ORIGINALS=sha(b'input')):
            with self.assertRaisesRegex(ValueError, 'Linux source ZIP'):
                originals(archive, self.destination)
        self.assertFalse(self.destination.exists())

    def test_rejects_unexpected_input_even_in_a_known_archive(self):
        archive, expected = transfer(b'changed')
        with patch.dict(originals.__globals__, SOURCE=expected, ORIGINALS=sha(b'input')):
            with self.assertRaisesRegex(ValueError, 'input TAR'):
                originals(archive, self.destination)
        self.assertFalse(self.destination.exists())

    def test_aliases_only_the_approved_registry_path(self):
        prefix = 'artifacts/rust/cargo-home/registry/'
        files = {prefix + str(n): str(n) for n in range(485)}
        files['artifacts/rust/gui-source-inputs/font'] = 'test'
        mapped = {k.replace('cargo-home', 'assessment-cache'): v for k, v in files.items()}
        expected = sha(json.dumps(mapped, sort_keys=True).encode())
        with patch.dict(verify_inputs.__globals__, CACHE=expected):
            verify_inputs(files)
            for changed in (dict(files, extra='item'), {**files, prefix + '1': 'altered'},
                            {**files, prefix.replace('cargo-home', 'assessment-cache') + '1': '1'}):
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    verify_inputs(changed)

    def test_refuses_a_mixed_donor_record_before_preparing_sources(self):
        self.destination.write_bytes(b'{"comparisons":[]}')
        with self.assertRaisesRegex(ValueError, 'donor report'):
            recovery['donors'](self.destination)

    def test_only_arm_imports_come_from_the_full_gui_registry(self):
        extra = 'windows_aarch64_gnullvm-0.52.6'
        root = self.destination.parent
        for directory in ('worker', 'gui'):
            for crate in ('test-0.0.0', extra):
                src = root / directory / crate / 'src'
                src.mkdir(parents=True)
                (src / 'lib.rs').write_text(directory)
        recovery['arm_vendor'](root / 'worker', root / 'gui', root / 'overlay')
        self.assertEqual((root / 'overlay' / extra / 'src/lib.rs').read_text(), 'gui')
        self.assertEqual((root / 'overlay/test-0.0.0/src/lib.rs').read_text(), 'worker')
        with self.assertRaises(FileExistsError):
            recovery['arm_vendor'](root / 'worker', root / 'gui', root / 'overlay')

    def test_missing_full_arm_input_is_not_silently_accepted(self):
        root = self.destination.parent
        (root / 'worker/windows_aarch64_gnullvm-0.52.6').mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'Missing ARM64'):
            recovery['arm_vendor'](root / 'worker', root / 'gui', root / 'overlay')
        self.assertFalse((root / 'overlay').exists())


if __name__ == '__main__':
    unittest.main()
