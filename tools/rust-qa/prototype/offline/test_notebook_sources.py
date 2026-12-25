"""Private Notebook staging from inert compiler outputs and notice records."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import notebook_sources as stage
import notebook_windows as windows

REVISION = 'c' * 40
DIGEST = 'd' * 64
linux = stage.linux


class NotebookSources(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.home / 'output'
        self.enterContext(patch.dict(os.environ, GITHUB_SHA=REVISION, GITHUB_RUN_ID='123',
                                     SOURCE_ID='456', SOURCE_DIGEST='sha256:' + DIGEST))
        self.enterContext(patch.object(stage, 'blob', side_effect=lambda rev, path: (rev + path).encode()))

    def program(self, platform):
        binary, receipt = (('job-notebook', 'consumer-compiler.json') if platform == 'linux'
                           else ('job-notebook.exe', 'compiler.json'))
        program = self.home / binary
        program.write_bytes(b'program')
        self.record = dict(revision=REVISION, target=linux.TARGET, executableSha256=sha256(b'program').hexdigest(),
                           compilerUnits=dict(binary=binary))
        (self.home / receipt).write_text(json.dumps(self.record))
        return program

    @patch.object(windows, 'build', return_value={windows.ARCHIVE: b'cargo', 'NOTEBOOK-NOTICE.txt': b'credits'})
    def test_windows_uses_early_project_and_exact_commit(self, build):
        self.program('windows')
        stage.stage('windows', self.home, self.out, self.home / 'cache')
        self.assertEqual({f.name for f in self.out.iterdir()},
                         {*stage.COMMON, 'job-notebook.exe', 'compiler.json', 'SOURCE.txt', *build.return_value})
        build.assert_called_once_with(self.record, self.home / 'cache', stage.blob)
        self.assertEqual((self.out / windows.ARCHIVE).read_bytes(), b'cargo')
        instructions = (self.out / 'SOURCE.txt').read_text()
        for value in (DIGEST, 'actions/runs/123/artifacts/456', 'windows-project-sources-' + REVISION + '.zip'):
            self.assertIn(value, instructions)
        self.assertEqual((self.out / 'LICENSE').read_text(), REVISION + 'LICENSE')
        self.assertIn('MSVC', instructions)
        with self.assertRaises(FileExistsError):
            stage.stage('windows', self.home, self.out, self.home / 'cache')

    def test_no_windows_download_without_verified_notices(self):
        self.program('windows')
        with self.assertRaisesRegex(ValueError, 'windows-cache'):
            stage.stage('windows', self.home, self.out)
        with patch.object(windows, 'build', side_effect=ValueError('bad inputs')), self.assertRaises(ValueError):
            stage.stage('windows', self.home, self.out, self.home)
        self.assertFalse(self.out.exists())

    def test_bundled_project_failure_does_not_stage_a_program(self):
        import candidate_project

        self.program('windows')
        with patch.object(windows, 'build', return_value={}), \
                patch.object(candidate_project, 'prepare', side_effect=ValueError('bad source plan')), \
                self.assertRaisesRegex(ValueError, 'source plan'):
            stage.stage('windows', self.home, self.out, self.home / 'cache', include_project=True)
        self.assertFalse((self.out / 'job-notebook.exe').exists())
        with self.assertRaisesRegex(ValueError, 'Windows GUI'):
            stage.stage('linux', self.home, self.out, include_project=True)

    def test_reject_replaced_binary_before_copying(self):
        self.program('windows').write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'executable'):
            stage.stage('windows', self.home, self.out, self.home / 'cache')
        self.assertFalse(self.out.exists())

    def test_malformed_reference(self):
        args = [REVISION, 'linux', 123, DIGEST, 456]
        for index, value in enumerate(('HEAD', 'arm64', True, 'sha256:' + DIGEST, 0)):
            with self.subTest(index=index), self.assertRaises(ValueError):
                stage.files(*args[:index], value, *args[index+1:])

    def portable(self, revision=REVISION, changed=False):
        data = io.BytesIO()
        gpl = (REVISION + stage.COMMON['GPL-3.0.txt']).encode()
        files = {linux.LGPL: b'terms', linux.GPL: gpl, linux.BLUR: b'protocol'}
        manifest = dict(platform='linux-x64', revision=revision,
                        notices={key: sha256(value).hexdigest() for key, value in files.items()})
        with ZipFile(data, 'w') as archive:
            archive.writestr('manifest.json', json.dumps(manifest))
            if changed:
                files[linux.GPL] = b'changed'
            for name, value in files.items():
                archive.writestr(name, value)
        product = dict(target=linux.TARGET, revision=REVISION, compilerUnits={'editor': {'units': ['peer']}})
        with tarfile.open(self.home / (stage.PORTABLE + '.tar.gz'), mode='w:gz') as package:
            for name, raw in [('compiler.json', json.dumps(product).encode()), ('third-party-notices.zip', data.getvalue())]:
                entry = tarfile.TarInfo(stage.PORTABLE + '/' + name)
                entry.size = len(raw)
                package.addfile(entry, io.BytesIO(raw))

    def test_linux_matches_units_before_including_the_notice_archive(self):
        self.program('linux')
        self.portable()
        with patch.object(linux, 'compare') as compare:
            stage.stage('linux', self.home, self.out)
        self.assertEqual(compare.call_args.args[:2], (self.record['compilerUnits'], ['peer']))
        self.assertEqual((self.out / 'blur.xml').read_bytes(), b'protocol')
        self.assertIn('rust-linux-inputs-x86_64-' + REVISION, (self.out / 'SOURCE.txt').read_text())
        self.assertIn(REVISION, (self.out / 'NOTEBOOK-NOTICE.txt').read_text())
        self.assertEqual(len(list(self.out.iterdir())), 11)
        if os.name == 'posix':
            self.assertEqual((self.out / 'job-notebook').stat().st_mode & 0o777, 0o700)
            self.assertFalse((self.out / 'consumer-compiler.json').stat().st_mode & 0o111)

    def test_reject_wrong_bundle_and_altered_terms(self):
        self.program('linux')
        for options in [dict(revision='a'*40), dict(changed=True)]:
            self.portable(**options)
            with self.subTest(options=options), patch.object(linux, 'compare'), self.assertRaises(ValueError):
                stage.stage('linux', self.home, self.out)
            self.assertFalse(self.out.exists())
