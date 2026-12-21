"""Private project handoff with synthetic Git repositories and no downloads."""
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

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

    def package(self, *, attributes=None, replacement='LICENSE', extra=None):
        self.archive = self.home / f'{project.PROJECT}-{self.revision}.zip'
        self.destination = self.home / 'recipient'
        with zipfile.ZipFile(self.archive, 'w', compression=zipfile.ZIP_DEFLATED) as output:
            for path in self.out.iterdir():
                if path.name == 'LICENSE':
                    if replacement is None:
                        continue
                    info = zipfile.ZipInfo(replacement)
                    if attributes is not None:
                        info.create_system, info.external_attr = attributes
                    output.writestr(info, path.read_bytes())
                else:
                    output.write(path, path.name)
            if extra:
                output.writestr(extra, b'other')
        return dict(archive=self.archive.name, id=1, run=2, bytes=self.archive.stat().st_size,
                    sha256=project.digest(self.archive.read_bytes()))

    def test_import_needs_no_previous_git_history_or_network(self):
        project.prepare(self.revision, self.out)
        for attributes in ((0, 0x20), (3, 0o600 << 16), (3, 0o100644 << 16)):
            row = self.package(attributes=attributes)
            dest = self.home / str(attributes[1])
            with self.subTest(attributes=attributes), patch.object(project.input_set, 'ROOT', self.home), \
                    patch.object(project.kit, 'ROOT', self.home), patch.object(project.inputs, 'fetch') as download:
                project.restore(self.archive, self.revision, row, dest)
                self.assertEqual({p.name: p.read_bytes() for p in dest.iterdir()},
                                 {p.name: p.read_bytes() for p in self.out.iterdir()})
                download.assert_not_called()
                with self.assertRaisesRegex(ValueError, 'fresh'):
                    project.restore(self.archive, self.revision, row, dest)

    def test_receipt_must_bind_the_original_zip_and_full_revision(self):
        project.prepare(self.revision, self.out)
        row = self.package()
        for change in (dict(id=0), dict(id=True), dict(run=-1), dict(run='2'), dict(bytes=True),
                       dict(bytes=row['bytes'] + 1), dict(archive='other.zip'), dict(sha256='0' * 64)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                project.restore(self.archive, self.revision, dict(row, **change), self.destination)
        for revision in (self.first, self.revision[:8]):
            with self.assertRaises(ValueError):
                project.restore(self.archive, revision, row, self.destination)
        self.assertFalse(self.destination.exists())

    def test_receipt_rejects_repeated_ids_keys_and_other_windows_runs(self):
        verified = self.home / 'verified.json'
        row = dict(id=1, run=2)
        verified.write_text(json.dumps({project.PROJECT: row}))
        self.assertEqual(project.receipt_row(verified), row)
        for other in (dict(id=1, run=2), dict(id=3, run=4)):
            verified.write_text(json.dumps({project.PROJECT: row, 'windows-support-x64': other}))
            with self.assertRaises(ValueError):
                project.receipt_row(verified)
        verified.write_text('{"windows-project-sources":{"id":1,"id":2}}')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            project.receipt_row(verified)

    def test_import_requires_six_exact_regular_files(self):
        project.prepare(self.revision, self.out)
        for options in (dict(replacement='../LICENSE'), dict(replacement=None), dict(extra='unrelated'),
                        dict(attributes=(0, 0x10)), dict(attributes=(0, 0x400)),
                        dict(attributes=(3, stat.S_IFLNK << 16)), dict(attributes=(3, stat.S_IFIFO << 16))):
            row = self.package(**options)
            with self.subTest(options=options), self.assertRaises(ValueError):
                project.restore(self.archive, self.revision, row, self.destination)
            self.assertFalse(self.destination.exists())
        with self.assertWarns(UserWarning):
            row = self.package(extra='LICENSE')
        with self.assertRaisesRegex(ValueError, 'entries'):
            project.restore(self.archive, self.revision, row, self.destination)
        self.assertFalse(self.destination.exists())

    def test_recomputed_manifest_does_not_override_the_restored_git_tree(self):
        project.prepare(self.revision, self.out)
        (self.out / 'README.md').write_bytes(b'different guide')
        (self.out / 'SHA256SUMS').write_bytes(project.sums(self.out))
        row = self.package()
        with self.assertRaisesRegex(ValueError, 'Different README'):
            project.restore(self.archive, self.revision, row, self.destination)
        self.assertFalse(self.destination.exists())
        with patch.object(project, 'check_pack', side_effect=ValueError('bad pack')):
            with self.assertRaisesRegex(ValueError, 'bad pack'):
                project.restore(self.archive, self.revision, row, self.destination)
        self.assertFalse(self.destination.exists())

    def test_restore_command_rejects_an_unrelated_receipt_before_import(self):
        verified = self.home / 'verified.json'
        verified.write_text('{}')
        result = subprocess.run([sys.executable, '-IB', project.__file__, 'restore', self.revision,
                                 verified, self.home / 'unused.zip', self.out],
                                cwd=self.home, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Missing project receipt', result.stderr)
        self.assertFalse(self.out.exists())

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
