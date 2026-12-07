import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import tarfile
import unittest

from replay import TARGET, check_kit, unpack


class WindowsSourceKitTests(unittest.TestCase):
    def test_different_native_archive_is_refused_before_any_source_kit_is_written(self):
        create = runpy.run_path(str(Path(__file__).with_name('kit.py')))['create']
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            unrelated = root / 'different.zip'
            unrelated.write_bytes(b'different native compiler artifact')
            output = root / 'sources.tar'
            with self.assertRaisesRegex(ValueError, 'package archive differs'):
                create(output, unrelated, unrelated, unrelated)
            self.assertFalse(output.exists())

    def test_changed_omitted_and_extra_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'original.crate'
            source.write_bytes(b'original')
            (root / 'kit.json').write_text(json.dumps({
                'target': TARGET, 'files': {source.name: hashlib.sha256(source.read_bytes()).hexdigest()}
            }))
            self.assertEqual(check_kit(root)['target'], TARGET)
            source.write_bytes(b'edited')
            with self.assertRaisesRegex(ValueError, 'differs'):
                check_kit(root)
            source.unlink()
            with self.assertRaisesRegex(ValueError, 'Missing'):
                check_kit(root)
            source.write_bytes(b'original')
            (root / 'unexpected.crate').touch()
            with self.assertRaisesRegex(ValueError, 'differs'):
                check_kit(root)

    def test_vendor_extract_rejects_links_and_parent_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for i, (name, kind) in enumerate([('crate/link', tarfile.SYMTYPE), ('../outside', tarfile.REGTYPE)]):
                with self.subTest(name=name):
                    archive = root / f'{i}.tar'
                    with tarfile.open(archive, 'w:') as tar:
                        entry = tarfile.TarInfo(name)
                        entry.type = kind
                        entry.linkname = 'target' if kind == tarfile.SYMTYPE else ''
                        tar.addfile(entry, io.BytesIO())
                    with self.assertRaises((ValueError, tarfile.FilterError)):
                        unpack(archive, root / f'tree{i}')
                    self.assertFalse((root / 'outside').exists())
