"""Offline checks for the original x64 installer pair. Never invoke Windows Installer."""
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import candidate_msi_pair as pair
import install
import prototype_msi_disc as disc


class CandidateInputs(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.seed = self.root/'seed'
        self.seed.mkdir()
        for generation in ('old', 'new'):
            package = self.root/(generation+'.msi')
            package.write_bytes(generation.encode())
            build = dict(revision=generation, archiveSha256=generation+'-zip', target='x86_64-pc-windows-msvc',
                         sha256=disc.sha(package), repeatedSha256=disc.sha(package))
            (self.root/(generation+'-build.json')).write_text(json.dumps(build))
        self.files = [self.root/name for name in ('old.msi', 'old-build.json', 'new.msi', 'new-build.json')]
        self.hashes = {path.name: disc.sha(path) for path in self.files}
        self.inputs = dict(revision='new', packageSha256='new-zip', msiBuildInputs=dict(self.hashes))

    def test_require_the_storage_mode_checked_after_shutdown(self):
        argv = ['install.py', 'iso', 'python', 'zip', 'receipt', 'output', '--trial', 'prototype-msi',
                '--prototype-candidate-inputs', 'old', 'old-build', 'new', 'new-build', 'redist']
        for options in ([], ['--storage', 'ram-zstd']):
            error = io.StringIO()
            with patch('sys.argv', argv+options), redirect_stderr(error), self.assertRaises(SystemExit):
                install.main()
            self.assertIn('requires --storage encrypted-local', error.getvalue())

    def test_self_consistent_substitutes_are_rejected_before_staging_disk(self):
        with patch.object(disc, 'create_evidence_disk') as create, self.assertRaisesRegex(ValueError, 'old.msi'):
            disc.stage_candidate(self.root, self.seed, self.inputs, *self.files)
        create.assert_not_called()

    def test_mixed_generations_and_missing_media(self):
        with patch.dict(pair.PINS, self.hashes):
            self.assertEqual(list(pair.verify_pair(self.root)), ['old', 'new'])
            for source, target in zip(self.files[:2], self.files[2:]):
                original = target.read_bytes()
                target.write_bytes(source.read_bytes())
                with self.subTest(target=target), self.assertRaises(ValueError):
                    pair.verify_pair(self.root)
                target.write_bytes(original)
            self.files[-1].unlink()
            with self.assertRaises(FileNotFoundError):
                pair.verify_pair(self.root)

    def test_wrong_payload_or_revision(self):
        with patch.dict(pair.PINS, self.hashes):
            candidate = pair.verify_pair(self.root)['new']
        pair.verify_payload(candidate, self.inputs)
        for field in ('packageSha256', 'revision'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                pair.verify_payload(candidate, {**self.inputs, field: 'other'})

    def test_standalone_is_a_distinct_pinned_predecessor_only(self):
        receipt = self.files[1]
        original = receipt.read_bytes()
        build = json.loads(original)
        del build['target']
        build.update(version='0.1.4', revision='170eb55a178f121aa570d42730b572cfc4bf9093')
        receipt.write_text(json.dumps(build))
        standalone = {'old.msi': self.hashes['old.msi'], 'old-build.json': disc.sha(receipt)}
        with patch.dict(pair.STANDALONE, standalone), patch.dict(pair.PINS, self.hashes):
            self.assertEqual(pair.verify_pair(self.root)['old'], build)
            self.files[2].write_bytes(self.files[0].read_bytes())
            with self.assertRaisesRegex(ValueError, 'new.msi'):
                pair.verify_pair(self.root)
            receipt.write_bytes(original)
            with self.assertRaisesRegex(ValueError, 'old-build.json'):
                pair.verify_pair(self.root)

    def test_prebuilt_pair_requires_the_x64_target(self):
        build = json.loads(self.files[1].read_bytes())
        del build['target']
        self.files[1].write_text(json.dumps(build))
        with patch.dict(pair.PINS, {**self.hashes, 'old-build.json': disc.sha(self.files[1])}):
            with self.assertRaisesRegex(ValueError, 'x64 MSI target'):
                pair.verify_pair(self.root)

    def test_replacement_requires_its_predecessor_and_successor_receipts(self):
        with patch.dict(pair.REPLACEMENT, self.hashes):
            self.assertEqual(pair.verify_pair(self.root, inputs=self.inputs)['new']['revision'], 'new')
            for name in ('old-build.json', 'new.msi', 'new-build.json'):
                with self.subTest(name=name), patch.dict(pair.REPLACEMENT, {name: 'other'}):
                    with self.assertRaisesRegex(ValueError, name):
                        pair.verify_pair(self.root)

    def test_returned_bytes_and_staging_record_are_independently_bound(self):
        for generation in ('old', 'new'):
            destination = self.root/generation
            destination.mkdir()
            (self.root/(generation+'.msi')).rename(destination/'prototype.msi')
            (self.root/(generation+'-build.json')).rename(destination/'build.json')
        with patch.dict(pair.PINS, self.hashes):
            def verify():
                return pair.verify_pair(self.root, exported=True, inputs=self.inputs)
            self.assertEqual(verify()['new']['revision'], 'new')
            with patch.dict(self.inputs['msiBuildInputs'], {'new.msi': 'other'}), self.assertRaises(ValueError):
                verify()
            returned = self.root/'new'/'prototype.msi'
            returned.write_bytes(b'changed')
            self.inputs['msiBuildInputs']['new.msi'] = disc.sha(returned)
            with self.assertRaises(ValueError):
                verify()


if __name__ == '__main__':
    unittest.main()
