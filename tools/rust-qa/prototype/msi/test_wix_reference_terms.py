"""Synthetic packages only. Never run the code from a reference archive."""
from io import BytesIO
import json
from pathlib import Path
import tarfile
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


class SourceTermsTests(unittest.TestCase):
    def setUp(self):
        self.area = Path(self.enterContext(TemporaryDirectory()))
        inputs = self.area / 'inputs'
        inputs.mkdir()
        header = b'The Outercurve Foundation\r\n'
        mit = b'Permission is hereby granted ...\r\n'
        self.files = {'LICENSE.TXT': b'MS-RL', 'OSMFEULA.txt': b'OSMF', 'SimpleJson.txt': header + mit}
        self.enterContext(patch.object(terms, 'SOURCE_TERMS', {k: terms.digest(v) for k, v in self.files.items()}))
        (inputs / 'SimpleJson.txt').write_bytes(header + mit)
        standard = package({'LICENSE.TXT': b'MIT License\r\n' + mit})
        (self.area / terms.STANDARD).write_bytes(standard)
        self.enterContext(patch.dict(terms.SUPPORT, {terms.STANDARD: terms.digest(standard)}))
        originals = dict(self.files)
        del originals['SimpleJson.txt']
        originals[terms.SIMPLE] = header + b'// VERSION: 1.0'
        originals['other.exe'] = b'synthetic'
        self.apache = b'Apache License'
        (self.area / 'terms').mkdir()
        (self.area / 'terms/Apache-2.0.txt').write_bytes(self.apache)
        self.enterContext(patch.object(terms, 'WEB_TERMS', {'Apache-2.0.txt': terms.digest(self.apache)}))
        buffer = BytesIO()
        with tarfile.open(fileobj=buffer, mode='w:gz') as archive:
            full = originals | {k: originals[terms.SIMPLE] for k in terms.EXTRA_SIMPLE}
            for key, raw in full.items():
                item = tarfile.TarInfo(terms.WIX_PREFIX + key)
                item.size = len(raw)
                archive.addfile(item, BytesIO(raw))
        self.windows = b'Windows bindings MIT notice\n'
        self.enterContext(patch.object(terms, 'EDITED_TERMS', {'windows-sys-MIT.txt': terms.digest(self.windows)}))
        edited = originals | {'notices/SimpleJson.txt': header + mit, 'notices/windows-sys-MIT.txt': self.windows}
        for route, data in [('whole', buffer.getvalue()), ('selected', package(originals)), ('edited', package(edited))]:
            name, _ = terms.SOURCES[route]
            (inputs / name).write_bytes(data)
            self.enterContext(patch.dict(terms.SOURCES, {route: (name, terms.digest(data))}))
        self.output = self.area / 'source-notices'

    def verify(self, route):
        expected = self.files.copy()
        if route == 'whole':
            expected['Apache-2.0.txt'] = self.apache
        if route == 'edited':
            expected['windows-sys-MIT.txt'] = self.windows
        self.assertEqual(terms.source_terms(route, self.area), len(expected))
        self.assertEqual({p.name: p.read_bytes() for p in self.output.iterdir()}, expected)
        with self.assertRaises(FileExistsError):
            terms.source_terms(route, self.area)

    def test_whole_derives_notice_without_existing_copy(self):
        (self.area / 'inputs/SimpleJson.txt').unlink()
        self.verify('whole')

    def test_only_whole_needs_web_fixture_license(self):
        (self.area / 'terms/Apache-2.0.txt').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            terms.source_terms('whole', self.area)
        self.verify('selected')

    def test_edited_requires_embedded_and_standalone_notices(self):
        name, _ = terms.SOURCES['edited']
        original = (self.area / 'inputs' / name).read_bytes()
        bad = package({**{k: b'bad' for k in ('LICENSE.TXT', 'OSMFEULA.txt', terms.SIMPLE)},
                       'notices/SimpleJson.txt': b'wrong', 'notices/windows-sys-MIT.txt': self.windows})
        (self.area / 'inputs' / name).write_bytes(bad)
        with patch.dict(terms.SOURCES, edited=(name, terms.digest(bad))):
            with self.assertRaisesRegex(ValueError, 'embedded'):
                terms.source_terms('edited', self.area)
        (self.area / 'inputs' / name).write_bytes(original)
        self.verify('edited')

    def test_edited_refuses_missing_or_changed_windows_notice_before_writing(self):
        name, _ = terms.SOURCES['edited']
        path = self.area / 'inputs' / name
        member = 'notices/windows-sys-MIT.txt'
        with ZipFile(path) as tree:
            remaining = {key: tree.read(key) for key in tree.namelist() if key != member}
        for change, error in [({}, 'Missing'), ({member: self.windows.rstrip()}, 'Different WiX')]:
            data = package(remaining | change)
            path.write_bytes(data)
            with self.subTest(error=error), patch.dict(terms.SOURCES, edited=(name, terms.digest(data))):
                with self.assertRaisesRegex(ValueError, error):
                    terms.source_terms('edited', self.area)
                self.assertFalse(self.output.exists())

    def test_selected_compares_existing_copy(self):
        self.verify('selected')

    def test_refuses_different_terms_before_writing(self):
        (self.area / 'inputs/SimpleJson.txt').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Different SimpleJson'):
            terms.source_terms('selected', self.area)
        with patch.dict(terms.SOURCE_TERMS, {'LICENSE.TXT': '0' * 64}):
            with self.assertRaisesRegex(ValueError, 'Different WiX'):
                terms.source_terms('whole', self.area)
        self.assertFalse(self.output.exists())

    def test_authenticates_both_archives_before_reading(self):
        for route, (name, _) in terms.SOURCES.items():
            (self.area / 'inputs' / name).write_bytes(b'invalid')
            with self.assertRaisesRegex(ValueError, 'Different ' + name):
                terms.source_terms(route, self.area)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
