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
        self.record = dict(self.report, revision='a' * 40, projectPackSha256='b' * 64,
                           historicalPreviewMatched=True, inputs={'wix.tar.gz': 'subset'})

    def compare(self, sdk=None):
        return trial.match(self.report, pins.encode(self.record), 'a' * 40, 'b' * 64, sdk)

    def test_require_the_particular_project_and_effective_inputs(self):
        self.assertEqual(self.compare()['comparisonSha256'], pins.digest(pins.encode(self.record)))
        for key, bad in [('revision', 'b' * 40), ('projectPackSha256', 'c' * 64), ('originalTextsSha256', 'wrong'),
                         ('editedDiagnostic', {}), ('inputs', {'wix.tar.gz': pins.UPSTREAM}),
                         ('historicalPreviewMatched', False), ('sdkBuilt', True)]:
            with self.subTest(key=key), patch.dict(self.record, {key: bad}), self.assertRaises(ValueError):
                self.compare()
        with self.assertRaises(ValueError):
            self.compare(self.sdk)

    def test_compare_native_receipt_and_require_the_saved_package(self):
        expected = pins.digest(self.sdk.read_bytes())
        self.record.update(sdkBuilt=True, nativeReceipt={'sourceSha256': 'subset'}, sdkSha256=expected)
        with self.assertRaisesRegex(ValueError, 'saved SDK'):
            self.compare()
        with patch.object(trial.offline, 'verify_build') as check, \
                patch.object(source.private_receipts.candidate, 'PRIVATE_SDK', expected):
            self.assertEqual(self.compare(self.sdk)['verifiedSdkSha256'], expected)
            check.assert_called_once_with(source.private_receipts, self.record['nativeReceipt'])
            self.sdk.write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'private.nupkg'):
                self.compare(self.sdk)
            check.side_effect = ValueError('bad native receipt')
            with self.assertRaisesRegex(ValueError, 'bad native receipt'):
                self.compare(self.sdk)
        self.assertEqual(source.sdk.WIX_SOURCE, pins.UPSTREAM)


if __name__ == '__main__':
    unittest.main()
