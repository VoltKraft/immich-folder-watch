"""Inert selected WiX sources, NuGet references and local Windows SDK license ranges."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

import wix_candidate_terms as documents
from wix_candidate_terms import sdk, terms


def archive(files):
    data = BytesIO()
    with ZipFile(data, 'w') as output:
        for name, raw in files.items():
            output.writestr(name, raw)
    return data.getvalue()


def compressed(data):
    return zlib.compress(data, wbits=-15)


class WindowsNotices(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.inputs, self.area = root / 'inputs', root / 'retained'
        self.inputs.mkdir()
        self.area.mkdir()
        self.source = self.area / 'source-notices'
        self.source.mkdir()
        self.folder = self.area / 'terms/sdk'
        self.folder.mkdir(parents=True)
        files = {'LICENSE.TXT': b'reciprocal', 'OSMFEULA.txt': b'original', 'SimpleJson.txt': b'attribution'}
        self.texts = {('notices/' if key == 'SimpleJson.txt' else '') + key: raw for key, raw in files.items()}
        for key, raw in files.items():
            (self.source / key).write_bytes(raw)
        (self.area / 'LICENSE').write_bytes(b'project')
        self.package = self.inputs / 'test.nupkg'
        texts = {'LICENSE.TXT': b'MIT', 'test.nuspec': b'metadata', 'THIRD-PARTY-NOTICES.TXT': b'credits'}
        self.package.write_bytes(archive(texts | {'lib.dll': b'inert'}))
        self.members = {'inputs/test.nupkg/' + k: v for k, v in texts.items()}
        self.members.update({'terms/framework-MIT.txt': b'external', 'comparison.json': b'{}'})
        self.reference = self.area / 'reference-terms-windows.zip'
        self.reference.write_bytes(archive(self.members))
        self.span = self.inputs / 'sdk.range'
        left, right = compressed(b'license'), compressed(b'notice')
        raw = left + b'gap' + right
        self.span.write_bytes(raw)
        row = (20, 19 + len(left), 23 + len(left), 19 + len(raw), 100, terms.digest(raw), terms.digest(b'notice'))
        (self.folder / 'LICENSE.txt').write_bytes(b'license')
        (self.folder / 'ThirdPartyNotices.txt').write_bytes(b'notice')
        self.enterContext(patch.multiple(sdk, SDK_TEXTS={'sdk': row}, SDK_LICENSE=terms.digest(b'license')))
        self.enterContext(patch.multiple(terms, FRAMEWORK=terms.digest(b'external'),
                                         SUPPORT={'inputs/test.nupkg': terms.digest(self.package.read_bytes())},
                                         SOURCE_TERMS={k: terms.digest(v) for k, v in files.items()}))
        self.enterContext(patch.multiple(documents, PROJECT=terms.digest(b'project'),
                                         REFERENCE=terms.digest(self.reference.read_bytes())))

    def check(self):
        return documents.verify(self.area, self.inputs, self.texts)

    def test_record_keeps_host_and_distribution_decisions_open(self):
        row = self.check()
        self.assertIs(row['operatorRightsVerified'], False)
        self.assertIs(row['distributionApproved'], False)
        self.assertEqual(row['sourceNotices'], terms.SOURCE_TERMS)
        self.assertEqual(row['windowsSdkNotices']['sdk/ThirdPartyNotices.txt'], terms.digest(b'notice'))
        self.assertEqual(row['referenceZipSha256'], terms.digest(self.reference.read_bytes()))

    def test_changed_retained_text_or_compiler_input(self):
        for path in [p for p in self.area.rglob('*') if p.is_file()] + [self.package, self.span]:
            raw = path.read_bytes()
            path.write_bytes(b'wrong')
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                self.check()
            path.write_bytes(raw)
        self.texts['notices/SimpleJson.txt'] = b'other'
        with self.assertRaisesRegex(ValueError, 'source notice'):
            self.check()

    def test_archive_pin_alone_cannot_replace_a_package_notice_or_external_license(self):
        for member in ('terms/framework-MIT.txt', 'inputs/test.nupkg/LICENSE.TXT', 'extra.dll'):
            raw = archive(self.members | {member: b'wrong'})
            self.reference.write_bytes(raw)
            with self.subTest(member=member), patch.object(documents, 'REFERENCE', terms.digest(raw)), \
                    self.assertRaises(ValueError):
                self.check()

    def test_retained_sdk_text_must_match_the_range(self):
        (self.folder / 'LICENSE.txt').write_bytes(b'other')
        with patch.object(sdk, 'SDK_LICENSE', terms.digest(b'other')), self.assertRaisesRegex(ValueError, 'SDK text'):
            self.check()

    def test_missing_extra_and_indirect_inputs(self):
        other = self.area.parent / 'outside'
        other.write_bytes(b'project')
        path = self.area / 'LICENSE'
        path.unlink()
        with self.assertRaisesRegex(ValueError, 'directory'):
            self.check()
        path.hardlink_to(other)
        with self.assertRaisesRegex(ValueError, 'single copy'):
            self.check()
        path.unlink()
        path.write_bytes(b'project')
        (self.folder / 'other.dll').write_bytes(b'inert')
        with self.assertRaisesRegex(ValueError, 'directory'):
            self.check()
