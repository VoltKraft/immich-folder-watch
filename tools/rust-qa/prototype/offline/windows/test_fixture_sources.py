"""Private Windows fixture projection controls. No candidate archive is required."""
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import fixture_sources as trial


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.original = Path(work.name) / 'filtered.tar'
        self.out = self.original.with_name('result.tar')
        self.rows = {k: dict(files=80, compilerTreeSha256='before', originalSha256=k) for k in trial.TREES}
        self.members = {'reference/desktop-vendor.json': trial.encoded(self.rows),
                        'desktop-vendor.tar': b'test vendor', 'replay.py': b'test script', 'project.pack': b'project'}
        self.members.update({'inputs/registry/' + k + '.crate': k.encode() for k in trial.TREES})

    def test_receipt_limits_changes_to_counts_and_source_hashes(self):
        old = trial.encoded(self.rows)
        new = trial.encoded({k: dict(self.rows[k], files=n, compilerTreeSha256=sha)
                             for k, (n, sha) in trial.TREES.items()})
        with patch.multiple(trial, OLD=trial.sha(old), NEW=trial.sha(new)):
            self.assertEqual(trial.vendor_receipt(old), new)
            with self.assertRaises(ValueError):
                trial.vendor_receipt(new)
        with patch.multiple(trial, OLD=trial.sha(old), NEW=trial.sha(old)):
            with self.assertRaises(ValueError):
                trial.vendor_receipt(old)

    def convert(self):
        record = dict(files={k: trial.sha(data) for k, data in self.members.items()},
                      inputs=dict(registry='registry', files={}))
        with tarfile.open(self.original, 'x:') as src:
            trial.write_member(src, 'kit.json', trial.encoded(record))
            for name, data in self.members.items():
                trial.write_member(src, name, data)
        result = io.BytesIO()
        transforms = dict(reduce_archive=lambda name, data: data + b' projected',
                          REMOVALS={}, ORIGINALS={}, REDUCED={})
        with patch.object(trial.runpy, 'run_path', return_value=transforms), \
                patch.object(trial, 'recipe', return_value=b'new script'), \
                patch.object(trial, 'vendor_receipt', return_value=b'new vendor'), \
                tarfile.open(self.original, 'r:') as src, tarfile.open(fileobj=result, mode='w:') as dst:
            trial.rewrite(src, dst)
        result.seek(0)
        return result

    def test_every_archive_is_replaced_and_references_remain_separate(self):
        with tarfile.open(fileobj=self.convert(), mode='r:') as src:
            manifest = json.load(src.extractfile('kit.json'))
            self.assertEqual(set(src.getnames()), set(manifest['files']) | {'kit.json'})
            for name, digest in manifest['files'].items():
                self.assertEqual(trial.sha(src.extractfile(name).read()), digest)
            self.assertEqual(src.extractfile('recipient-vendor.json').read(), b'new vendor')
            for name in ('reference/desktop-vendor.json', 'project.pack'):
                self.assertEqual(src.extractfile(name).read(), self.members[name])
            for name in trial.TREES:
                data = name.encode() + b' projected'
                key = name + '.crate'
                self.assertEqual(manifest['fixtureProjections'][key], trial.sha(data))
                self.assertEqual(manifest['inputs']['files']['registry/' + key],
                                 dict(bytes=len(data), sha256=trial.sha(data)))
            self.assertEqual(src.extractfile('desktop-vendor.tar').read(), b'test vendor projected')

    def test_misplaced_copy_is_rejected(self):
        self.members['extra'] = b'test vendor'
        with self.assertRaisesRegex(ValueError, 'Retained original'):
            self.convert()

    def test_wrong_input_never_reaches_extraction(self):
        self.original.write_bytes(b'wrong input')
        with self.assertRaisesRegex(ValueError, 'Wrong filtered'):
            trial.stage(self.original, self.out)
        self.assertFalse(self.out.exists())

    def test_new_replay_requires_the_original_anchors(self):
        with self.assertRaisesRegex(ValueError, 'Different Windows replay'):
            trial.recipe(b'print("unexpected")')

    def test_launcher_pins_and_inventory_patch_are_consistent(self):
        launcher = Path(trial.HERE / 'recipient_build.sh').read_text(encoding='utf-8')
        for pin in (trial.base['OUT'], trial.OUT, trial.sha((trial.HERE / 'recipient_inventory.patch').read_bytes())):
            self.assertEqual(launcher.count(pin), 1)
