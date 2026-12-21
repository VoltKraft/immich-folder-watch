"""Synthetic packages only. Never run the code from a reference archive."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_reference_terms as terms


def package(texts):
    data = BytesIO()
    with ZipFile(data, 'w') as archive:
        for name, raw in {'test.nuspec': b'test', 'lib/example.dll': b'omit', **texts}.items():
            archive.writestr(name, raw)
    return data.getvalue()


class ReferenceTermsTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.area = Path(tmp.name)
        self.external = 'terms/framework-MIT.txt'
        self.ref = 'inputs/microsoft.netframework.test.nupkg'
        self.lib = 'inputs/system.test.nupkg'
        self.build = 'build.nupkg'
        self.sdk = 'linux/ref.dll'

        def inputs(mapping):
            for name, raw in mapping.items():
                path = self.area / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            return {name: terms.digest(raw) for name, raw in mapping.items()}

        overrides = patch.multiple(
            terms, FRAMEWORK=inputs({self.external: b'MIT'})[self.external],
            SUPPORT=inputs({self.ref: package({}), self.lib: package(
                {'LICENSE.TXT': b'copyright', 'THIRD-PARTY-NOTICES.TXT': b'third party'})}),
            MSBUILD=inputs({self.build: package({'notices/THIRDPARTYNOTICES.txt': b'old\r\n'})}),
            SDK_REFS=inputs({self.sdk: b'reference'}),
            LINUX=inputs({'terms/msbuild-MIT.txt': b'MIT2'}),
            NOTICES={'linux-packages': terms.digest(b'old\n'), 'linux-sdk': terms.digest(b'new\n')})
        overrides.start()
        self.addCleanup(overrides.stop)
        self.notice = self.area / 'terms/msbuild-notices.txt'

    def test_windows_preserves_all_nuget_texts_without_libraries_or_linux_terms(self):
        count, digest = terms.retain('windows', self.area)
        path = self.area / 'reference-terms-windows.zip'
        self.assertEqual(count, 6)
        self.assertEqual(terms.digest(path.read_bytes()), digest)
        with ZipFile(path) as archive:
            self.assertEqual(archive.read(self.lib + '/LICENSE.TXT'), b'copyright')
            self.assertEqual(archive.read(self.external), b'MIT')
            self.assertEqual(archive.read(self.ref + '/test.nuspec'), b'test')
            self.assertFalse(any(n.endswith('.dll') for n in archive.namelist()))
            self.assertFalse(json.loads(archive.read('comparison.json'))['distributionApproved'])
        with self.assertRaises(FileExistsError):
            terms.retain('windows', self.area)

    def test_missing_or_changed_external_text_fails_before_creating_output(self):
        path = self.area / self.external
        path.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'Different framework'):
            terms.retain('windows', self.area)
        path.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            terms.retain('windows', self.area)
        self.assertFalse(list(self.area.glob('*.zip')))

    def test_archive_pin_precedes_extraction(self):
        (self.area / self.lib).write_bytes(b'not a package')
        with self.assertRaisesRegex(ValueError, 'Different system'):
            terms.collect('windows', self.area)

    def test_separate_references_keep_original_crlf_and_reject_other_notices(self):
        self.notice.write_bytes(b'old\n')
        texts = terms.collect('linux-packages', self.area)
        self.assertEqual(texts[self.build + '/notices/THIRDPARTYNOTICES.txt'], b'old\r\n')
        with self.assertRaisesRegex(ValueError, 'Different msbuild-notices'):
            terms.collect('linux-sdk', self.area)
        with self.assertRaisesRegex(ValueError, 'notices differ'):
            terms.package_texts((self.area / self.build).read_bytes(), self.build, b'other\n')

    def test_sdk_pair_requires_exact_references_and_no_separate_msbuild_package(self):
        (self.area / self.build).unlink()
        self.notice.write_bytes(b'new\n')
        texts = terms.collect('linux-sdk', self.area)
        self.assertEqual(json.loads(texts['comparison.json'])['linuxReferences'], terms.SDK_REFS)
        (self.area / self.sdk).write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'Different ref'):
            terms.collect('linux-sdk', self.area)


if __name__ == '__main__':
    unittest.main()
