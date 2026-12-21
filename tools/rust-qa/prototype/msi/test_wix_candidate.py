"""Private current-project WiX replay controls without running compilers or fetching inputs."""
from hashlib import sha256
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import wix_candidate as candidate


class CandidateReplay(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_require_the_independently_reviewed_project(self):
        candidate.verify_recipe(candidate.HERE.parents[3])
        with self.assertRaisesRegex(ValueError, 'trusted project'):
            candidate.restore(self.home, 'HEAD', self.home / 'work', False)
        with patch.object(candidate, 'SELECTOR', '0' * 64), self.assertRaisesRegex(ValueError, 'helpers'):
            candidate.verify_recipe(candidate.HERE.parents[3])

    def test_linked_pack_is_rejected_before_indexing(self):
        early = self.home / 'early'
        early.mkdir()
        (self.home / 'other').write_bytes(b'inert')
        (early / 'project.pack').symlink_to(self.home / 'other')
        with self.assertRaisesRegex(ValueError, 'regular project pack'):
            candidate.restore(early, 'a' * 40, self.home / 'work', False)

    def test_no_full_tar_or_extra_inputs(self):
        support = self.home / 'support'
        support.mkdir()
        sdk = SimpleNamespace(framework=SimpleNamespace(PACKAGES={'sample': ''}), SDK_TEXTS={'sdk': 1})
        source = SimpleNamespace(sdk=sdk)
        for name in ('sample.nupkg', 'sdk.range', 'stub.ico', 'wix.tar.gz'):
            (support / name).write_bytes(b'inert')
        with self.assertRaisesRegex(ValueError, 'six packages'):
            candidate.prepare_inputs(self.home / 'output', support, {}, source, None)
        self.assertFalse((self.home / 'output').exists())

    def test_three_adaptations_and_separate_config_prolog(self):
        source = SimpleNamespace(GENERATOR='a', PROPS='b', CONFIG='c',
                                 sdk=SimpleNamespace(text=SimpleNamespace(GENERATOR='generator')),
                                 sha=lambda raw: sha256(raw).hexdigest(),
                                 with_notice=lambda original, body: original + body)
        (self.home / 'generator').write_bytes(b'changed generator')
        (self.home / 'layout/tools').mkdir(parents=True)
        (self.home / 'layout/tools/wix.props').write_bytes(b'properties')
        (self.home / 'preview.config').write_bytes(b'redirects\n')
        files = {'c': b'credit', 'adapted/a': b'changed generator', 'adapted/b': b'properties',
                 'adapted/c': b'creditredirects\r\n'}
        result = candidate.compare_changes(self.home, files, source)
        self.assertNotEqual(result['compiledConfig'], result['creditedConfig'])
        self.assertTrue(result['creditInSelectionOnly'])
        for key in files:
            with self.subTest(key), patch.dict(files, {key: b'different'}), self.assertRaisesRegex(ValueError, 'adapted'):
                candidate.compare_changes(self.home, files, source)

    def test_local_windows_only(self):
        with patch.object(candidate.sys, 'platform', 'linux'), self.assertRaisesRegex(ValueError, 'local|Local'):
            candidate.run(SimpleNamespace(build=self.home))
