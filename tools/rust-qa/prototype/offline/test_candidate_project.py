"""Private project handoff with synthetic Git repositories and no downloads."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import candidate_project as project


class CandidateProject(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git = self.home / 'source'
        self.out = self.home / 'early'
        self.cache = self.home / 'downloads'
        subprocess.run(['git', 'init', '-q', '--template=', self.git], check=True)
        for name in (*project.PINS, project.GUIDE, 'LICENSE'):
            path = self.git / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode())
        self.first = self.commit('initial')
        (self.git / 'file').write_bytes(b'current content')
        self.revision = self.commit('candidate')
        (self.git / 'untracked').write_bytes(b'must stay out')
        for module in (project.kit, project.input_set):
            self.enterContext(patch.object(module, 'ROOT', self.git))
        self.enterContext(patch.object(project.inputs, 'REVISION', self.first))
        name = project.inputs.PATCH
        self.plan = {'path/pr-8828.diff': [name, project.digest(name.encode())]}
        self.enterContext(patch.object(project.inputs, 'plan', return_value=self.plan))
        self.enterContext(patch.object(project, 'PLAN', project.digest(project.encoded(self.plan))))

    def commit(self, subject):
        subprocess.run(['git', 'add', '.'], cwd=self.git, check=True)
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                        '-c', 'commit.gpgsign=false', 'commit', '-qm', subject], cwd=self.git, check=True)
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=self.git, text=True).strip()

    def test_one_commit_can_recover_the_patch_without_history(self):
        project.prepare(self.revision, self.out)
        copy = self.home / 'copy'
        project.check_pack(self.out / 'project.pack', self.revision, copy)
        self.assertEqual(subprocess.check_output(['git', 'rev-list', '--all'], cwd=copy, text=True).splitlines(),
                         [self.revision])
        self.assertNotIn('untracked', subprocess.check_output(['git', 'ls-tree', 'HEAD'], cwd=copy, text=True))
        for module in (project.kit, project.input_set):
            module.ROOT = copy
        project.fetch(self.out, self.cache)
        self.assertEqual((self.cache / 'pr-8828.diff').read_text(), project.inputs.PATCH)
        with patch.object(project.inputs, 'reconstruct', return_value={}) as rebuild, patch('builtins.print'):
            project.verify(self.out, self.cache)
            self.assertEqual(rebuild.call_args.args[:2], (self.cache, self.plan))
            self.assertFalse(rebuild.call_args.args[2].exists())

    def test_refuse_another_head_new_inputs_or_existing_destinations(self):
        with self.assertRaisesRegex(ValueError, 'checked-out'):
            project.prepare(self.first, self.out)
        (self.git / project.PINS[0]).write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'Review'):
            project.prepare(self.commit('changed pins'), self.out)
        self.assertFalse(self.out.exists())
        self.out.mkdir()
        with self.assertRaisesRegex(ValueError, 'fresh'):
            project.prepare(project.head(), self.out)

    def test_fail_before_fetch_even_with_regenerated_checksums(self):
        project.prepare(self.revision, self.out)
        with patch.object(project.inputs, 'fetch') as download:
            for file in ('README.md', 'LICENSE', 'REVISION.txt', 'inputs.json'):
                path = self.out / file
                previous = path.read_bytes()
                path.write_bytes(b'{}')
                (self.out / 'SHA256SUMS').write_bytes(project.sums(self.out))
                with self.subTest(file=file), self.assertRaises(ValueError):
                    project.fetch(self.out, self.cache)
                path.write_bytes(previous)
            download.assert_not_called()
        with self.assertRaisesRegex(ValueError, 'manifest'):
            project.inspect(self.out)
        (self.out / 'extra').touch()
        with self.assertRaisesRegex(ValueError, 'files'):
            project.inspect(self.out)
        (self.out / 'extra').unlink()
        (self.out / 'README.md').unlink()
        (self.out / 'README.md').symlink_to(self.git / project.GUIDE)
        with self.assertRaisesRegex(ValueError, 'files'):
            project.inspect(self.out)

    def test_bad_pack_cannot_leave_a_partial_listing(self):
        with patch.object(project, 'check_pack', side_effect=ValueError('bad pack')):
            with self.assertRaisesRegex(ValueError, 'bad pack'):
                project.prepare(self.revision, self.out)
        self.assertFalse(self.out.exists())
