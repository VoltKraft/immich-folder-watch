"""Portable controls for the private Linux fixture projection."""
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import fixture_projection as trial


def write_tar(path, files):
    with tarfile.open(path, 'w:') as tar:
        for name, data in files:
            member = tarfile.TarInfo(name)
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))


class FixtureProjectionTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.input = self.root / 'projected.tar'
        self.output = self.root / 'reduced.tar'
        self.members = [(name, basename.encode()) for name, basename in trial.MEMBERS.items()]
        self.members.extend([('unrelated', b'unchanged'), (trial.PREFIX + 'base64-0.23.1.crate', b'preserve')])
        self.expected = [(name, b'reduced-' + data if name in trial.MEMBERS else data) for name, data in self.members]
        write_tar(self.input, self.members)
        baseline = self.root / 'expected.tar'
        write_tar(baseline, self.expected)
        pins = patch.multiple(trial, PROJECTED=trial.digest(self.input), REDUCED=trial.digest(baseline),
                              COUNT=len(self.members))
        pins.start()
        self.addCleanup(pins.stop)

    def test_only_the_two_pinned_paths_are_passed_to_the_reducer(self):
        called = []

        def reduce(name, raw):
            called.append((name, raw))
            return b'reduced-' + raw

        original = self.input.read_bytes()
        with patch.dict(trial.fixtures, reduce_archive=reduce):
            record = trial.stage(self.input, self.output)
        self.assertEqual(self.input.read_bytes(), original)
        self.assertEqual(called, [(name, name.encode()) for name in trial.MEMBERS.values()])
        self.assertEqual(record['changedMembers'],
                         {name: trial.fixtures['sha'](data) for name, data in self.expected if name in trial.MEMBERS})
        self.assertEqual(record['unchangedMembers'], 2)
        self.assertFalse(record['distributionApproved'] or record['rebuilt'])
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        with tarfile.open(self.output) as tar:
            self.assertEqual([(item.name, tar.extractfile(item).read()) for item in tar], self.expected)

    def test_private_cli_needs_only_the_two_scripts(self):
        script = Path(trial.__file__)
        (self.root / 'windows').mkdir()
        shutil.copyfile(script, self.root / script.name)
        helper = Path('windows/fixture_archives.py')
        shutil.copyfile(script.parent / helper, self.root / helper)
        result = subprocess.run([sys.executable, '-IB', script.name, self.input, self.output],
                                cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Unexpected projected TAR', result.stderr)
        self.assertFalse(self.output.exists())

    def test_reject_misplaced_missing_duplicate_or_extra_members(self):
        path, data = self.members[0]
        for rows in ([('other/' + Path(path).name, data), *self.members[1:]], self.members[1:],
                     [*self.members, self.members[-1]], [*self.members, ('extra', b'')]):
            write_tar(self.input, rows)
            with patch.object(trial, 'PROJECTED', trial.digest(self.input)), \
                    patch.dict(trial.fixtures, reduce_archive=lambda name, raw: raw), self.assertRaises(ValueError):
                trial.stage(self.input, self.output)
            self.assertFalse(self.output.exists())

    def test_reject_wrong_crate_and_wrong_reduced_tar(self):
        with self.assertRaisesRegex(ValueError, 'original archive'):
            trial.stage(self.input, self.output)
        with patch.dict(trial.fixtures, reduce_archive=lambda name, raw: raw), \
                self.assertRaisesRegex(ValueError, 'reduced TAR'):
            trial.stage(self.input, self.output)
        self.assertFalse(self.output.exists())

    def test_destination_must_be_new(self):
        self.output.write_bytes(b'preserve')
        with patch.dict(trial.fixtures, reduce_archive=lambda name, raw: b'reduced-' + raw), \
                self.assertRaises(FileExistsError):
            trial.stage(self.input, self.output)
        self.assertEqual(self.output.read_bytes(), b'preserve')
