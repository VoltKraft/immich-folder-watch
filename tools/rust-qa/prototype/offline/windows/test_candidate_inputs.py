"""Verify the boundary between the downloaded Actions archives and the offline replay."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import candidate_inputs as candidate


REVISION = 'a' * 40


class CandidateInputs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.verified = self.root / 'verified.json'
        self.output = self.root / 'local'
        self.archives = self.root / 'archives'
        self.archives.mkdir()
        self.rows = {key: dict(archive=f'{key}-{REVISION}.zip', sha256='0'*64, id=i, run=27)
                     for i, key in enumerate(candidate.MEMBERS, start=1)}

    def write_archives(self, sources, payload, *, extra=False):
        for key, contents in ((candidate.SOURCES, sources), (candidate.PAYLOAD, payload)):
            path = self.archives / self.rows[key]['archive']
            with zipfile.ZipFile(path, 'w') as archive:
                for name in candidate.MEMBERS[key]:
                    archive.writestr(name, contents.get(name, b'test data'))
                if extra and key == candidate.PAYLOAD:
                    archive.writestr('../unexpected', b'other')
            self.rows[key]['sha256'] = candidate.digest(path)
        self.verified.write_text(json.dumps(self.rows))

    def test_artifacts_require_one_run_distinct_ids_and_an_exact_revision(self):
        for changed in (dict(id=1), dict(run=28), dict(archive='windows-payload-x64-wrong.zip')):
            rows = {**self.rows, candidate.PAYLOAD: {**self.rows[candidate.PAYLOAD], **changed}}
            self.verified.write_text(json.dumps(rows))
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                candidate.paired_archives(self.verified, REVISION)
            self.assertFalse(self.output.exists())

    def test_replaced_outer_archive_and_unexpected_member_never_reach_the_kit(self):
        self.write_archives({}, {})
        (self.archives / self.rows[candidate.PAYLOAD]['archive']).write_bytes(b'replacement')
        with self.assertRaisesRegex(ValueError, 'ZIP digest'):
            candidate.restore(self.verified, REVISION, self.output)
        self.write_archives({}, {}, extra=True)
        with self.assertRaisesRegex(ValueError, 'ZIP members'):
            candidate.restore(self.verified, REVISION, self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def source_pair(self, entries):
        tar = io.BytesIO()
        with tarfile.open(fileobj=tar, mode='w:') as archive:
            for name, data in entries:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        files = {candidate.TAR: tar.getvalue(), 'desktop.zip': b'editor', 'worker.zip': b'worker'}
        files['SHA256SUMS'] = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                                      for name, data in files.items()).encode()
        return files

    def test_changed_compiler_archive_is_refused_even_when_outer_digest_matches(self):
        inputs = self.source_pair([])
        inputs['worker.zip'] = b'changed'
        self.write_archives(inputs, {})
        with self.assertRaisesRegex(ValueError, 'SHA256SUMS'):
            candidate.restore(self.verified, REVISION, self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_self_consistent_kit_cannot_change_the_replay_code_or_substitute_the_receipt(self):
        def checksum(data):
            return hashlib.sha256(data).hexdigest()

        entries = [('replay.py', b'kit code'), ('reference/portable-package.json', b'other receipt')]
        manifest = dict(revision=REVISION, target='x86_64-pc-windows-msvc',
                        files={name: checksum(data) for name, data in entries},
                        compilerArchives=dict(package=checksum(b'test data'), desktop=checksum(b'editor'),
                                              worker=checksum(b'worker')))
        self.write_archives(self.source_pair(entries + [('kit.json', json.dumps(manifest).encode())]), {})
        for original, message in [(b'reviewed code', 'replay script'), (b'kit code', 'package receipts')]:
            with (self.subTest(original=original), patch.object(candidate.subprocess, 'check_output', return_value=original),
                  self.assertRaisesRegex(ValueError, message)):
                candidate.restore(self.verified, REVISION, self.output)
            self.assertEqual(list(self.output.iterdir()), [])

    def test_unexpected_or_duplicate_kit_paths_cannot_replace_the_replay_script(self):
        for bad in ('../escape', 'C:/other', 'folder\\entry', 'replay.py'):
            inputs = self.source_pair([('replay.py', b'original'), (bad, b'other')])
            self.write_archives(inputs, {})
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'Unexpected source kit entry'):
                candidate.restore(self.verified, REVISION, self.output)
            self.assertEqual(list(self.output.iterdir()), [])

    def test_fresh_output_is_required_even_for_identical_inputs(self):
        self.write_archives({}, {})
        prior = self.output / 'isolated'
        prior.mkdir(parents=True)
        (prior / 'saved').write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            candidate.restore(self.verified, REVISION, self.output)
        self.assertEqual((prior / 'saved').read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
