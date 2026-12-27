"""Controls for the transformed Cargo tree replay."""
from io import BytesIO
from itertools import permutations
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cargo_reconstructed_trees as replay


class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.kit = self.root / 'sources.tar'
        self.cache = self.root / 'inputs'
        self.inputs = {'inputs/a': replay.audit.sha(b'a'), 'inputs/b': replay.audit.sha(b'b')}

    def pack(self, *names):
        with tarfile.open(self.kit, 'w') as stream:
            for name in names:
                member = tarfile.TarInfo(name)
                member.size = 1
                stream.addfile(member, BytesIO(name[-1:].encode()))

    def test_only_selected_inputs(self):
        self.pack('inputs/a', 'inputs/b', 'other/a', 'inputs/ignored')
        replay.stage(self.kit, self.cache, self.inputs)
        self.assertEqual({p.name: p.read_bytes() for p in self.cache.iterdir()}, {'a': b'a', 'b': b'b'})

    def test_missing_input(self):
        self.pack('inputs/a')
        with self.assertRaisesRegex(ValueError, 'Missing reconstruction input'):
            replay.stage(self.kit, self.cache, self.inputs)

    def test_changed_input(self):
        self.pack(*self.inputs)
        self.inputs['inputs/a'] = replay.audit.sha(b'X')
        with self.assertRaisesRegex(ValueError, 'Different input'):
            replay.stage(self.kit, self.cache, self.inputs)

    def test_duplicate_selected_member(self):
        self.pack(*self.inputs, 'inputs/a')
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            replay.stage(self.kit, self.cache, self.inputs)

    def test_different_tree_report(self):
        self.kit.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Different remaining tree report'):
            replay.verify(None, self.kit)

    def test_require_the_selected_report_before_opening_the_source_kit(self):
        self.assertEqual(replay.REPORTS.keys(), replay.audit.CANDIDATES.keys())
        self.kit.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'Unreviewed candidate'):
            replay.verify(None, self.kit, '0' * 40)
        for revision, previous in permutations(replay.REPORTS, 2):
            with patch.object(replay.audit, 'sha', return_value=replay.REPORTS[previous]):
                with self.assertRaisesRegex(ValueError, 'Different remaining tree report'):
                    replay.verify(None, self.kit, revision)

    def test_report_revision_and_worksheet_must_match_the_selected_inputs(self):
        revision = replay.audit.DISCONNECT
        pins = replay.audit.CANDIDATES[revision]
        old = replay.audit.REVISION
        for source, worksheet in [(old, pins.worksheet), (revision, replay.audit.CANDIDATES[old].worksheet)]:
            data = json.dumps(dict(revision=source, worksheetSha256=worksheet)).encode()
            self.kit.write_bytes(data)
            with (patch.dict(replay.REPORTS, {revision: replay.audit.sha(data)}),
                  patch.object(replay.audit, 'check_inputs', return_value=pins),
                  self.assertRaisesRegex(ValueError, 'Different candidate or worksheet')):
                replay.verify(None, self.kit, revision)
