"""Private offline WiX TAR and receipt checks with synthetic data."""
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_recipient_subset as trial

pins, source, observer = trial.pins, trial.source, trial.observer


class RecipientSubset(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.folder, self.output = root / 'inputs', root / 'subset'
        self.folder.mkdir()
        self.icon = self.folder / 'stub.ico'
        self.icon.write_bytes(b'placeholder')
        self.texts = self.folder / 'texts-originals.zip'
        self.archive = self.output / 'wix.tar.gz'
        self.receipt = self.output / 'receipt.json'

    def selection(self):
        text = ''.join(f'{k}=Synthetic message {k}\n' for k in range(1000, 1396)).encode()
        files = {'LICENSE.TXT': b'license', 'OSMFEULA.txt': b'terms', source.ERRORS + '.txt': text}
        files.update({f'src/test/{i}.cs': b'example' for i in range(1025)})
        with ZipFile(self.texts, 'x') as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        resource = source.error_table(files.pop(source.ERRORS + '.txt'))[1].replace(b'\n', b'\r\n')
        files[source.ERRORS + '.resources'] = resource
        files[source.ICON] = self.icon.read_bytes()
        contents = source.sdk.binding.canonical({name: pins.digest(data) for name, data in files.items()})
        trace = ''.join(observer.PREFIX + name + '\n' for name in sorted(files))
        self.enterContext(patch.object(source, 'PATHS', pins.digest(trace.encode())))
        self.enterContext(patch.multiple(pins, RESOURCE=pins.digest(resource), CONTENTS=contents,
                                         ICON=pins.digest(files[source.ICON]), TEXTS=pins.digest(self.texts.read_bytes())))
        self.enterContext(patch.object(observer, 'RESOURCE', pins.RESOURCE))
        self.enterContext(patch.dict(observer.CONTENTS, selected=contents))
        return files

    def test_exact_members_and_separate_archive_identities(self):
        files = self.selection()
        report = trial.prepare(self.folder, self.output)
        self.assertEqual(report, trial.verify(self.folder, self.output))
        self.assertEqual(report['sourceSha256'], pins.digest(self.archive.read_bytes()))
        self.assertEqual(report['originalReferenceSha256'], pins.UPSTREAM)
        self.assertNotEqual(report['sourceSha256'], pins.UPSTREAM)
        for key in ('distributionApproved', 'sdkBuilt', 'productMsiBuilt', 'independentRecipient'):
            self.assertIs(report[key], False)
        with tarfile.open(self.archive, 'r:gz') as archive:
            self.assertEqual(len(archive.getnames()), 1029)
            self.assertEqual({name: archive.extractfile(observer.PREFIX + name).read() for name in files}, files)
        with self.assertRaisesRegex(ValueError, 'new private'):
            trial.prepare(self.folder, self.output)

    def test_check_archive_and_receipt_against_inputs_on_every_readback(self):
        self.selection()
        report = trial.prepare(self.folder, self.output)
        self.receipt.write_bytes(pins.encode(dict(report, originalReferenceSha256=report['sourceSha256'])))
        with self.assertRaisesRegex(ValueError, 'receipt'):
            trial.verify(self.folder, self.output)
        self.archive.write_bytes(self.archive.read_bytes() + b'changed')
        self.receipt.write_bytes(pins.encode(trial.receipt(pins.digest(self.archive.read_bytes()))))
        with self.assertRaisesRegex(ValueError, 'wix.tar.gz'):
            trial.verify(self.folder, self.output)
        self.icon.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'stub.ico'):
            trial.verify(self.folder, self.output)

    def test_refuse_extra_files_links_and_changed_selections(self):
        self.selection()
        extra = self.folder / 'other'
        extra.write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError, 'directory contents'):
            trial.prepare(self.folder, self.output)
        extra.unlink()
        (self.folder.parent / 'alias').hardlink_to(self.texts)
        with self.assertRaisesRegex(ValueError, 'regular WiX file'):
            trial.prepare(self.folder, self.output)
        (self.folder.parent / 'alias').unlink()
        with patch.object(source, 'PATHS', 'changed'), self.assertRaisesRegex(ValueError, 'compiler paths'):
            trial.prepare(self.folder, self.output)
        self.texts.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'texts-originals.zip'):
            trial.prepare(self.folder, self.output)
        self.assertFalse(self.output.exists())

    def test_changed_observer_stops_before_publishing_the_private_directory(self):
        self.selection()
        with patch.object(observer, 'compressed_digest', return_value='wrong'):
            with self.assertRaisesRegex(ValueError, 'wix.tar.gz'):
                trial.prepare(self.folder, self.output)
        self.assertFalse(self.output.exists())


class ComparisonInputs(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.sdk = self.home / 'private.nupkg'
        self.sdk.write_bytes(b'checked')
        self.report = trial.receipt('subset')
        self.record = dict(revision='a'*40, tree='c'*40, projectPackSha256='b'*64,
                           historicalPreviewMatched=True, inputs={'wix.tar.gz': 'subset', 'support': 'pin'},
                           recipeManifestSha256=trial.recipes.MANIFEST, sourceManifestSha256=trial.editable.MANIFEST,
                           adaptations={}, comparisonRevision='reference', nativeUnits={}, stagedSha256='stage',
                           suppliedSha256='supplied', files={'notices/SimpleJson.txt': pins.NOTICE})
        for key in ('originalReferenceSha256', 'originalTextsSha256', 'iconSha256', 'selectedPathsSha256',
                    'contentsSha256', 'sdkBuilt', 'distributionApproved', 'productMsiBuilt', 'independentRecipient'):
            self.record[key] = self.report[key]
        preview = {k: self.record[k] for k in ('files', 'nativeUnits', 'stagedSha256', 'suppliedSha256')}
        preview.update(inputs={'wix.tar.gz': pins.UPSTREAM, 'support': 'pin'}, revision='reference',
                       sdkBuilt=False, productMsiBuilt=False, distributionApproved=False)
        self.enterContext(patch.object(pins, 'PREFLIGHT', pins.digest(pins.encode(preview))))
        self.enterContext(patch.object(trial, 'ADAPTATIONS', source.sdk.binding.canonical({})))

    def compare(self, mode='preview', sdk=None, raw=None):
        return trial.match(self.report, raw or pins.encode(self.record), mode, 'a'*40, 'c'*40, 'b'*64, sdk)

    def test_require_the_particular_project_and_effective_inputs(self):
        self.assertEqual(self.compare()['comparisonSha256'], pins.digest(pins.encode(self.record)))
        for key, bad in [('revision', 'b'*40), ('tree', 'd'*40), ('projectPackSha256', 'c'*64),
                         ('originalTextsSha256', 'wrong'), ('editedDiagnostic', {}), ('adaptations', {'edit': True}),
                         ('inputs', {'wix.tar.gz': pins.UPSTREAM, 'support': 'pin'}), ('inputs', {'wix.tar.gz': 'subset'}),
                         ('sourceManifestSha256', 'other'), ('recipeManifestSha256', 'other'), ('stagedSha256', 'other'),
                         ('historicalPreviewMatched', False), ('sdkBuilt', True), ('sdkBuilt', 0),
                         ('independentRecipient', True), ('distributionApproved', True), ('productMsiBuilt', True)]:
            with self.subTest(key=key), patch.dict(self.record, {key: bad}), self.assertRaises(ValueError):
                self.compare()
        with self.assertRaises(ValueError):
            self.compare(sdk=self.sdk)
        with self.assertRaises(ValueError):
            self.compare(raw=b'{"sdkBuilt":true,' + pins.encode(self.record)[1:])

    def test_managed_requires_all_layout_and_assembly_details_and_explicit_mode(self):
        with self.assertRaises(ValueError):
            self.compare('managed')
        layout, managed = {'path': 'hash'}, {'assemblies': {'file': 'hash'}, 'bindings': {'key': 'hash'}}
        canonical = source.sdk.binding.canonical
        self.record.update(layout=layout, managed=managed, layoutSha256=canonical(layout), patchSha256=trial.offline.PATCH)
        with patch.object(trial.offline, 'LAYOUT', canonical(layout)), patch.object(trial, 'LINUX_MANAGED', canonical(managed)):
            self.assertEqual(self.compare('managed')['comparisonMode'], 'managed')
            with self.assertRaises(ValueError):
                self.compare()
            for change in (dict(layout={}), dict(managed={}), dict(layoutSha256='x'), dict(patchSha256='x'),
                           dict(managed=dict(managed, bindings={}))):
                with patch.dict(self.record, change), self.assertRaisesRegex(ValueError, 'managed comparison'):
                    self.compare('managed')

    def test_preview_carries_only_a_complete_notice_record_when_supplied(self):
        self.assertNotIn('windowsNotices', self.compare())
        self.record['windowsNotices'] = trial.documents.expected()
        self.assertEqual(self.compare()['windowsNotices'], self.record['windowsNotices'])
        self.record['windowsNotices']['frameworkMitSha256'] = 'a'*64
        with self.assertRaisesRegex(ValueError, 'notice record'):
            self.compare()

    def test_compare_native_receipt_and_require_the_saved_package(self):
        expected = pins.digest(self.sdk.read_bytes())
        native = dict(sourceSha256='subset', package={'rawPackSha256': ['a'*64, 'b'*64]}, native={'x64': {'unit': 1}})
        normalized = dict(native, sourceSha256=trial.recipient_sdk.TAR, package={})
        self.record.update(sdkBuilt=True, nativeReceipt=native, sdkSha256=expected)
        with self.assertRaisesRegex(ValueError, 'saved SDK'):
            self.compare('native')
        with self.assertRaisesRegex(ValueError, 'notice record'):
            self.compare('native', self.sdk)
        notices = trial.documents.expected()
        self.record['windowsNotices'] = notices
        for change in (dict(distributionApproved=True), dict(operatorRightsVerified=0), dict(sourceNotices={}),
                       dict(windowsSdkNotices={}), dict(referenceZipSha256='0'*64)):
            with patch.dict(notices, change), self.assertRaisesRegex(ValueError, 'notice record'):
                self.compare('native', self.sdk)
        with patch.object(trial.offline, 'verify_build') as check, \
                patch.object(trial.recipient_sdk, 'RECEIPT', pins.digest(pins.encode(normalized))), \
                patch.object(source.private_receipts.candidate, 'PRIVATE_SDK', expected):
            result = self.compare('native', self.sdk)
            self.assertEqual(result['verifiedSdkSha256'], expected)
            self.assertEqual(result['windowsNotices'], notices)
            self.assertTrue(result['sdkBuilt'])
            self.assertFalse(result['productMsiBuilt'])
            check.assert_called_once_with(source.private_receipts, native)
            for change in (dict(sourceSha256=pins.UPSTREAM), dict(package={'rawPackSha256': '!!'}),
                           dict(native={'x64': {}})):
                with patch.dict(native, change), self.assertRaises(ValueError):
                    self.compare('native', self.sdk)
            self.assertEqual(check.call_count, 1)
            record = trial.check_record(self.report, pins.encode(self.record), 'native', 'a'*40, 'c'*40, 'b'*64)
            self.assertNotIn('verifiedSdkSha256', record)
            self.assertEqual(record, {k: v for k, v in result.items() if k != 'verifiedSdkSha256'})
            self.sdk.write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'private.nupkg'):
                self.compare('native', self.sdk)
            check.side_effect = ValueError('bad native receipt')
            with self.assertRaisesRegex(ValueError, 'bad native receipt'):
                self.compare('native', self.sdk)
        self.assertEqual(source.sdk.WIX_SOURCE, pins.UPSTREAM)


if __name__ == '__main__':
    unittest.main()
