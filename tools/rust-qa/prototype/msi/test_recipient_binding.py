"""Small recipient records with inert files. No native compiler or SDK required."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import recipient_binding as observer
from recipient_binding import digest, encode


class BindingRecord(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.linked = root / 'linked'
        self.linked.mkdir()
        self.native = root / 'native.json'
        self.native.write_bytes(b'original native bytes')
        self.portable = root / 'local' / observer.PORTABLE
        self.portable.parent.mkdir()
        self.portable.write_bytes(b'zip')
        self.bound = self.linked / 'recipient.json'
        self.revision, self.tree, self.pack = 'a' * 40, 'b' * 40, 'c' * 64
        self.project_hash, self.subset = 'd' * 64, 'e' * 64
        self.sdk = observer.wix.source.private_receipts.candidate.PRIVATE_SDK
        self.row = dict(revision=self.revision, sourceId=10, version='0.2.123', sdkSha256=self.sdk,
                        msiSha256=digest(b'msi'), buildSha256=digest(b'build'))
        guard = dict(sha256=digest(b'guard'), repeatedSha256=digest(b'guard'))
        self.support = {}
        for name, data in zip(observer.SUPPORT, (b'msg', b'record', b'guard', encode(guard)), strict=True):
            path = self.portable.parent / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
            self.support[name] = digest(data)
        self.build = dict(archiveSha256=digest(b'zip'), packageCode='id', builderSha256=digest(b'candidate.py'),
                          version=self.row['version'], sdkSha256=self.sdk, files={'app': 'image'}, processGuard=guard,
                          eventMessages=dict(sha256=digest(b'msg'), compilerSha256=digest(b'record')))
        self.projects = dict(revision=self.revision, tree=self.tree, installers=dict(x64=self.row),
                             sources={'windows-project-sources': dict(sha256={'project.pack': self.pack})},
                             windowsBinaries=dict(x64=dict(files={'app': 'image'}, supportFiles=self.support, sourceId=10)))
        self.wix = dict(comparisonMode='native', comparisonSha256=digest(self.native.read_bytes()), sdkBuilt=True,
                        sourceSha256=self.subset, productMsiBuilt=False, independentRecipient=False)
        self.expected = dict(revision=self.revision, tree=self.tree, projectPackSha256=self.pack,
                             version=self.row['version'], usedLocalInputs=True, recipeMatched=True, rebuilt=True,
                             msiSha256=self.row['msiSha256'], expectedMsiSha256=self.row['msiSha256'],
                             buildSha256=self.row['buildSha256'], reportSha256=self.project_hash,
                             localInputs=self.support | {observer.PORTABLE: digest(b'zip')},
                             builderSha256=self.build['builderSha256'], versionProviderSha256=digest(b'recipient_candidate.py'),
                             packageCode='id', wixComparison=dict(self.wix, verifiedSdkSha256=self.sdk),
                             independentRecipient=False, distributionApproved=False)
        self.enterContext(patch.object(observer, 'tool', side_effect=lambda rev, name: digest(name.encode())))
        self.check = self.enterContext(patch.object(observer.wix, 'check_record', side_effect=lambda *a: self.wix.copy()))

    def verify(self, **changes):
        raw = encode(self.expected | changes)
        self.bound.write_bytes(raw)
        return observer.verify(self.projects, self.project_hash, self.build, self.linked, self.portable,
                               self.native, digest(raw), self.subset)

    def test_exact_native_comparison_and_local_input_record(self):
        result = self.verify()
        self.assertTrue(result['bindingRecordMatched'])
        self.assertFalse(result['sdkBytesCheckedByObserver'])
        self.check.assert_called_once_with(observer.wix.receipt(self.subset), self.native.read_bytes(), 'native',
                                           self.revision, self.tree, self.pack)
        self.assertEqual(len(result['localInputs']), 5)
        self.assertEqual(result['recipientSha256'], digest(self.bound.read_bytes()))

    def test_every_field_is_bound_even_if_recipient_digest_is_recomputed(self):
        for key in self.expected:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(**{key: 'false'})
        for name in self.expected['localInputs']:
            local = dict(self.expected['localInputs'])
            del local[name]
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify(localInputs=local)
        for key in self.expected['wixComparison']:
            with self.subTest(wix=key), self.assertRaises(ValueError):
                self.verify(wixComparison=self.expected['wixComparison'] | {key: 'stale'})
        for extra in (dict(payloadSha256='outer'), dict(recipeMatched=1), dict(rebuilt=1),
                      dict(independentRecipient=0), dict(distributionApproved=True)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.verify(**extra)

    def test_native_bytes_and_subset_evidence_cannot_be_substituted(self):
        self.native.write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'native.json'):
            self.verify()
        self.check.assert_not_called()
        self.native.write_bytes(b'original native bytes')
        self.check.side_effect = ValueError('bad native comparison')
        with self.assertRaisesRegex(ValueError, 'bad native'):
            self.verify()

    def test_reject_changed_dll_records_and_extra_files(self):
        for name in self.support:
            path = self.portable.parent / name
            original = path.read_bytes()
            path.write_bytes(b'other')
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify()
            path.write_bytes(original)
        (self.portable.parent / 'process-guard/other').touch()
        with self.assertRaisesRegex(ValueError, 'support files'):
            self.verify()

    def test_swapped_producer_or_recipe(self):
        for data, key in ((self.row, 'sourceId'), (self.build, 'version'), (self.build, 'files'),
                          (self.build, 'builderSha256'), (self.build, 'sdkSha256'),
                          (self.build['eventMessages'], 'compilerSha256'), (self.build['processGuard'], 'sha256')):
            with self.subTest(key=key), patch.dict(data, {key: 'different'}), self.assertRaises(ValueError):
                self.verify()
