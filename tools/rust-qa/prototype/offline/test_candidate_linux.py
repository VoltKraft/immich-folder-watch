"""Small offline controls for the ordinary Linux source archive."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import candidate_linux as linux


class CandidateLinux(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.cache = self.root / 'downloads'
        self.cache.mkdir()
        self.out = self.root / 'originals.tar'
        self.plan = {}
        for name in ('example.crate', 'base64-0.23.1.crate', 'libloading-0.8.9.crate', 'wit-bindgen-0.57.1.crate'):
            (self.cache / name).write_bytes(name.encode())
            self.plan['artifacts/' + name] = ('unused', sha256(name.encode()).hexdigest())
        sources = linux.project.input_set.kit_sources
        self.enterContext(patch.object(sources, 'PINS', {'example': 'unused'}))
        self.transform = self.enterContext(patch.object(sources, 'archive', return_value=b'changed'))
        self.enterContext(patch.object(linux.project, 'inspect', return_value=self.plan))
        self.enterContext(patch.object(linux.project, 'check_pack'))
        self.workflow = self.enterContext(patch.object(linux.candidate_receipt, 'linux_input_pin', return_value='0'*64))

    def reconstruct(self):
        return linux.reconstruct('a'*40, self.root, self.cache, self.out)

    def test_only_regular_changes_and_exact_workflow_digest(self):
        tree = self.root / 'reference'
        (tree / 'artifacts').mkdir(parents=True)
        for file in self.cache.iterdir():
            data = b'changed' if file.name == 'example.crate' else file.read_bytes()
            (tree / 'artifacts' / file.name).write_bytes(data)
        expected = self.root / 'expected.tar'
        linux.project.kit.archive(tree, expected)
        self.workflow.return_value = linux.project.kit.digest(expected)
        self.assertEqual(self.reconstruct(), self.workflow.return_value)
        self.transform.assert_called_once_with('example', b'example.crate')
        self.assertEqual(self.out.read_bytes(), expected.read_bytes())
        with self.assertRaisesRegex(ValueError, 'fresh output'):
            self.reconstruct()
        self.assertEqual(self.out.read_bytes(), expected.read_bytes())

    def test_twelve_archive_workflow_requires_only_the_additional_base64_change(self):
        base = linux.kit_base64
        reference = self.root / 'reference'
        (reference / 'artifacts').mkdir(parents=True)
        for file in self.cache.iterdir():
            data = {'example.crate': b'changed', base.FILE: b'filtered'}.get(file.name, file.read_bytes())
            (reference / 'artifacts' / file.name).write_bytes(data)
        expected = self.root / 'expected.tar'
        linux.project.kit.archive(reference, expected)
        self.workflow.return_value = linux.project.kit.digest(expected)
        with patch.object(linux.project.inputs.base, 'STAGED', self.workflow.return_value), \
                patch.object(base, 'archive', return_value=b'filtered') as project:
            self.reconstruct()
            project.assert_called_once_with(self.cache / base.FILE, sha256(base.FILE.encode()).hexdigest())
            self.assertEqual(self.out.read_bytes(), expected.read_bytes())
            del self.plan['artifacts/' + base.FILE]
            with self.assertRaisesRegex(ValueError, 'Missing Linux source'):
                linux.populate(self.plan, self.cache, self.root / 'again', filtered_base64=True)

    def test_fourteen_archive_workflow_also_requires_both_fixture_crates(self):
        fixtures = linux.kit_fixtures
        originals = {name: sha256(name.encode()).hexdigest() for name in fixtures.ORIGINALS}
        changes = {name: b'reduced-' + name.encode() for name in originals}
        changes.update({'example.crate': b'changed', linux.kit_base64.FILE: b'filtered'})
        reference = self.root / 'reference'
        (reference / 'artifacts').mkdir(parents=True)
        for name, raw in changes.items():
            (reference / 'artifacts' / name).write_bytes(raw)
        expected = self.root / 'expected.tar'
        linux.project.kit.archive(reference, expected)
        self.workflow.return_value = linux.project.kit.digest(expected)
        with (patch.object(fixtures, 'STAGED', self.workflow.return_value),
              patch.object(fixtures, 'ORIGINALS', originals),
              patch.object(fixtures, 'archive', side_effect=lambda name, raw: b'reduced-' + raw),
              patch.object(linux.kit_base64, 'archive', return_value=b'filtered')):
            self.reconstruct()
            self.assertEqual(self.out.read_bytes(), expected.read_bytes())
            del self.plan['artifacts/' + next(iter(originals))]
            with self.assertRaisesRegex(ValueError, 'Missing Linux source'):
                linux.populate(self.plan, self.cache, self.root / 'again', filtered_base64=True, filtered_fixtures=True)

    def test_different_workflow_digest_leaves_no_output(self):
        with self.assertRaisesRegex(ValueError, 'Different regular Linux'):
            self.reconstruct()
        self.assertFalse(self.out.exists())

    def test_missing_transformation(self):
        del self.plan['artifacts/example.crate']
        with self.assertRaisesRegex(ValueError, 'Missing Linux source transformations'):
            self.reconstruct()
        self.assertFalse(self.out.exists())

    def test_original_must_match_before_projection(self):
        (self.cache / 'example.crate').write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'Different input'):
            self.reconstruct()
        self.transform.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_linked_download(self):
        path = self.cache / 'example.crate'
        path.rename(self.root / 'outside')
        path.symlink_to(self.root / 'outside')
        with self.assertRaisesRegex(ValueError, 'Missing regular'):
            self.reconstruct()
        self.assertFalse(self.out.exists())


if __name__ == '__main__':
    unittest.main()
