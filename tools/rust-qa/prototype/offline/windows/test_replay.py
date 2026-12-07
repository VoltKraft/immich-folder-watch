import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import tarfile
import unittest

from replay import TARGET, check_kit, check_toolset, digest, unpack


class WindowsSourceKitTests(unittest.TestCase):
    def test_altered_package_receipt_cannot_enter_the_new_kit(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'different.json'
            source.write_text(json.dumps({'revision': kit['REPRODUCIBLE']}))
            destination = root / 'embedded.json'
            with self.assertRaisesRegex(ValueError, 'receipt differs'):
                kit['package_record'](source, destination, kit['REPRODUCIBLE'])
            self.assertFalse(destination.exists())

    def test_selected_package_refuses_a_compiler_archive_from_another_revision(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = root / 'selected.zip'
            package.write_bytes(b'qualified package')
            foreign = root / 'different.zip'
            foreign.write_bytes(b'other desktop')
            kit['ARCHIVES']['fixture'] = {'package': digest(package), 'desktop': 'f' * 64}
            with self.assertRaisesRegex(ValueError, 'desktop archive differs'):
                kit['reference'](root / 'reference', package, foreign, foreign)
            self.assertFalse((root / 'reference').exists())

    def test_replay_checks_rust_lld_sdk_libraries_and_toolset_against_native_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            libs = Path(temp)
            lib = libs / 'kernel32.lib'
            lib.write_bytes(b'OS import library')
            observed = dict(linker='rust-lld.exe', linkerSha256='a' * 64, rustc=['rustc 1.100.0'],
                            windowsSdk='10.0.26100.0', vcToolsVersion='14.52.37025')
            reference = dict(codegen={**observed, 'coffTimestamp': 0, 'debugDirectoryBytes': 0},
                             linkerSha256=observed['linkerSha256'], rustc=observed['rustc'],
                             windowsSdk=observed['windowsSdk'], sdkImportLibrarySha256={lib.name: digest(lib)})
            check_toolset(reference, observed, libs)
            for key, value in [('linkerSha256', 'e' * 64), ('vcToolsVersion', '14.52.36815')]:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'differs'):
                    check_toolset(reference, {**observed, key: value}, libs)
            lib.write_bytes(b'changed library')
            with self.assertRaisesRegex(ValueError, 'import libraries differ'):
                check_toolset(reference, observed, libs)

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
