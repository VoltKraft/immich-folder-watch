"""Small input, output and identity failures for the dual Windows recipient trial."""
import io
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
import uuid
from zipfile import ZipFile
import zlib

import recipient_package as trial


class PackageTests(unittest.TestCase):
    def test_require_every_extra_record_and_its_digest(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            data = {name: name.encode() for name in trial.PINS}
            for name, value in data.items():
                path = folder / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(value)
            with patch.object(trial, 'PINS', {k: trial.sha(v) for k, v in data.items()}):
                self.assertEqual(trial.records(folder), data)
                for name, value in data.items():
                    path = folder / name
                    with self.subTest(name=name):
                        path.write_bytes(value + b'!')
                        with self.assertRaisesRegex(ValueError, 'Wrong record'):
                            trial.records(folder)
                        path.unlink()
                        with self.assertRaisesRegex(ValueError, 'Missing regular'):
                            trial.records(folder)
                        path.write_bytes(value)

    def test_version_is_shared_but_product_identity_is_not(self):
        for arch in ('x64', 'arm64'):
            facts = dict(revision=trial.REVISION, architecture=arch, version='0.2.2526',
                         sha256='a'*64, repeatedSha256='a'*64, experimental=arch == 'x64',
                         target='wrong', productCode='wrong', upgradeCode='wrong')
            family = uuid.uuid5(uuid.NAMESPACE_URL, arch)
            value = trial.identity(arch, trial.REVISION, family, 'target', facts)
            self.assertEqual(value['productCode'], '{' + str(uuid.uuid5(
                family, 'product ' + trial.REVISION)).upper() + '}')
            self.assertEqual(value['upgradeCode'], str(family))
            self.assertEqual(value['target'], 'target')
            self.assertEqual(value['experimental'], arch == 'arm64')
            for change in (dict(version='0.2.2525'), dict(repeatedSha256='b'*64),
                           dict(architecture='other'), dict(revision='a'*40)):
                with self.subTest(arch=arch, change=change), self.assertRaises(ValueError):
                    trial.identity(arch, trial.REVISION, family, 'target', facts | change)

    def test_compare_every_executable_and_replay_before_selecting_the_original_record(self):
        image = b'test image'
        digest = trial.sha(image)
        link = dict(replaySha256=digest, inputs={'a.rlib': 'a', 'lib.a': 'b'}, objects=[])
        record = dict(revision=trial.REVISION, sha256=digest, gnullvm=link)
        normalize = runpy.run_path(str(Path(__file__).with_name('replay.py')))['comparable_receipt']

        def compare(content=image, **changes):
            return trial.compare_program(content, record | changes, record, normalize, 'sha256')

        self.assertTrue(compare()['identicalReceipt'])
        self.assertFalse(compare(gnullvm=link | dict(inputs={'a.rlib': 'c', 'lib.a': 'b'}))['identicalReceipt'])
        for change in (dict(content=b'changed'), dict(sha256='bad'), dict(revision='a'*40),
                       dict(gnullvm=link | dict(replaySha256='bad')),
                       dict(gnullvm=link | dict(inputs={'a.rlib': 'a', 'lib.a': 'c'}))):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'Different program'):
                compare(**change)

    def test_reduced_registry_is_required_only_for_the_reduced_editor(self):
        image = b'example'
        digest = trial.sha(image)
        link = dict(replaySha256=digest)
        original = dict(revision=trial.REVISION, executableSha256=digest, gnullvm=link,
                        registryReceiptSha256=trial.ORIGINAL_VENDOR)
        changed = original | dict(registryReceiptSha256=trial.REDUCED_VENDOR)
        def compare(record, reference=original, reduced=True, key='executableSha256'):
            return trial.compare_program(image, record, reference, dict, key, reduced=reduced)

        self.assertFalse(compare(changed)['identicalReceipt'])
        self.assertTrue(compare(original, reduced=False)['identicalReceipt'])
        for record, reference, reduced in [(changed, changed, True), (original, original, True),
                                           (changed, original, False), (changed | {'feature': 1}, original, True),
                                           (changed | {'registryReceiptSha256': 'other'}, original, True)]:
            with self.subTest(record=record), self.assertRaises(ValueError):
                compare(record, reference, reduced)
        with self.assertRaises(ValueError):
            compare(changed | dict(sha256=digest), original | dict(sha256=digest), key='sha256')

    def test_streaming_archive_keeps_order_headers_and_timestamps(self):
        items = [('messages/a.dll', 19, 52, b'data'), ('application.zip', 19, 48, b'program')]
        with patch.object(trial, 'deflate', side_effect=lambda data: zlib.compress(data, wbits=-15)):
            raw = trial.stream_zip(items)
        with ZipFile(io.BytesIO(raw)) as archive:
            self.assertEqual(archive.namelist(), [item[0] for item in items])
            for name, minute, second, data in items:
                entry = archive.getinfo(name)
                self.assertEqual(archive.read(entry), data)
                self.assertEqual(entry.date_time, (2026, 12, 20, 19, minute, second))
                self.assertEqual(entry.external_attr, 0x81a40020)
                self.assertEqual((entry.flag_bits, entry.create_version, entry.extract_version), (8, 45, 20))

    def test_different_compression_stops_before_emitting_the_payload(self):
        with tempfile.TemporaryDirectory() as work, patch.object(trial, 'stream_zip', return_value=b'wrong'):
            folder = Path(work)
            (folder / 'message-resource').mkdir()
            for item in ('message-resource/ImmichFolderWatchMessages.dll', 'message-resource/compiler.json',
                         'process-guard.dll', 'program.zip'):
                (folder / item).write_bytes(b'input')
            with self.assertRaisesRegex(ValueError, 'Different Actions payload'):
                trial.payload('arm64', folder, folder / 'program.zip', {})
