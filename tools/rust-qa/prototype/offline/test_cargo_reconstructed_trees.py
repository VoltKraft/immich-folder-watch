"""Controls for the transformed Cargo tree replay."""
from io import BytesIO
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest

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
