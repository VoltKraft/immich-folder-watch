"""The three separate build rehearsals must not expose unrelated producer inputs."""
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import recipient_trials as trials


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.base / 'source'
        self.new = self.base / 'trials'
        self.source.mkdir()
        expected = {}
        for name in trials.STAGE['EXPECTED']:
            raw = name.encode()
            (self.source / name).write_bytes(raw)
            expected[name] = hashlib.sha256(raw).hexdigest()
        (self.source / 'SHA256SUMS').write_bytes(b'trial')
        self.enterContext(patch.dict(trials.STAGE, EXPECTED=expected, MANIFEST=hashlib.sha256(b'trial').hexdigest()))

    def test_only_the_needed_files_and_separate_copies(self):
        (self.source / 'originals.tar').write_bytes(b'unfiltered')
        checksum = trials.split(self.source, self.new)
        self.assertEqual(checksum, hashlib.sha256((self.new / 'SHA256SUMS').read_bytes()).hexdigest())
        self.assertEqual(len((self.new / 'SHA256SUMS').read_text().splitlines()), 14)
        for folder, expected in {
            'linux-x64': 'LICENSE projected.tar native-x86_64.txt project.pack base64-recipient.patch rebuild_filtered.sh',
            'windows-x64': 'LICENSE filtered.tar',
            'wix-x64': 'LICENSE project.pack cli.zip recipient_msi.py wix_sources.py wix_recipient.py',
        }.items():
            self.assertEqual({p.name for p in (self.new / folder).iterdir()}, set(expected.split()))
        (self.new / 'linux-x64/project.pack').write_bytes(b'changed')
        for path in (self.source, self.new / 'wix-x64'):
            self.assertEqual((path / 'project.pack').read_bytes(), b'project.pack')

    def test_changed_late_input_does_not_leave_partial_trial(self):
        for name in ('cli.zip', 'SHA256SUMS'):
            with self.subTest(name=name):
                path = self.source / name
                old = path.read_bytes()
                path.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'Changed'):
                    trials.split(self.source, self.new)
                self.assertFalse(self.new.exists())
                path.write_bytes(old)

    def test_untrusted_script_and_reused_directory(self):
        with patch.dict(trials.OBSERVERS, {'wix_sources.py': (self.source, '0' * 64)}):
            with self.assertRaisesRegex(ValueError, 'regular'):
                trials.split(self.source, self.new)
        self.assertFalse(self.new.exists())
        with self.assertRaisesRegex(ValueError, 'separate'):
            trials.split(self.source, self.source / 'nested')
        self.new.mkdir()
        with self.assertRaises(FileExistsError):
            trials.split(self.source, self.new)

    def synthetic_transfer(self):
        facts = {}
        transfer = self.base / 'input.zip'
        with ZipFile(transfer, 'x') as qa:
            for arch in ('x64', 'arm64'):
                for msi in (False, True):
                    if msi:
                        package = 'private-rust-msi-' + ('arm64-experimental' if arch == 'arm64' else arch)
                        items = {'msi.json': 'build.json'}
                    else:
                        package = 'windows-compiler-' + arch
                        items = {'message.json': 'message-resource/compiler.json'}
                        if arch == 'arm64':
                            items.update({'desktop.json': 'prototype-desktop/compiler.json',
                                          'worker.json': 'prototype-worker/build.json',
                                          'starter.json': 'prototype-worker/launcher-compiler.json'})
                    data = io.BytesIO()
                    with ZipFile(data, 'w') as archive:
                        for name, member in items.items():
                            key = f'facts/{arch}/{name}'
                            facts[key] = hashlib.sha256(key.encode()).hexdigest()
                            archive.writestr(member, key)
                        archive.writestr('extra.exe', 'synthetic input')
                    qa.writestr(f"archives/{package}-{trials.STAGE['REVISION']}.zip", data.getvalue())
        self.enterContext(patch.dict(trials.STAGE, TRANSFER=hashlib.sha256(transfer.read_bytes()).hexdigest()))
        self.enterContext(patch.dict(trials.PROFILE, FACTS=facts))
        return transfer

    def test_only_reduced_sources_and_seven_known_records_reach_the_new_sets(self):
        transfer = self.synthetic_transfer()

        def reduce(source, target):
            data = b'reduced ' + source.read_bytes()
            target.write_bytes(data)
            return hashlib.sha256(data).hexdigest()

        with patch.object(trials, 'reduce_input', side_effect=reduce) as stage:
            trials.split(self.source, self.new, transfer)
            self.assertEqual(stage.call_count, 2)
        entries = (self.new / 'SHA256SUMS').read_text().splitlines()
        self.assertEqual(len(entries), 29)
        for line in entries:
            value, name = line.split('  ')
            self.assertEqual(value, hashlib.sha256((self.new / name).read_bytes()).hexdigest())
        self.assertEqual(len(list((self.new / 'linux-x64').iterdir())), 9)
        self.assertEqual((self.new / 'linux-x64/projected.tar').read_bytes(), b'reduced projected.tar')
        self.assertEqual((self.new / 'windows-x64/filtered.tar').read_bytes(), b'reduced filtered.tar')
        self.assertFalse(any(self.new.rglob('*.exe')))
        self.assertEqual({p.relative_to(self.new / 'windows-x64').as_posix()
                          for p in (self.new / 'windows-x64/facts').rglob('*.json')}, set(trials.PROFILE['FACTS']))

    def test_bad_windows_fact_aborts_before_exposing_any_kit(self):
        transfer = self.synthetic_transfer()
        trials.PROFILE['FACTS']['facts/arm64/msi.json'] = '0' * 64
        with patch.object(trials, 'reduce_input', side_effect=lambda src, dst: (
                dst.write_bytes(src.read_bytes()), trials.STAGE['EXPECTED'][src.name])[1]):
            with self.assertRaisesRegex(ValueError, 'Changed msi'):
                trials.split(self.source, self.new, transfer)
        self.assertFalse(self.new.exists())

    def test_reject_an_unverified_transfer_before_reading_any_member(self):
        transfer = self.synthetic_transfer()
        transfer.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Changed input.zip'):
            trials.copy_facts(transfer, self.new)
        self.assertFalse(self.new.exists())
