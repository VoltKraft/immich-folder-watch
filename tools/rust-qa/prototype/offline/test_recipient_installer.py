"""No intermediate ZIPs, producer reports, private receipts or native tools in these checks."""
import json
import os
import subprocess
import sys
from zipfile import ZipFile
from unittest import TestCase
from unittest.mock import patch

import recipient_installer as reader
from recipient_installer import FINAL, PROJECT, digest, project, receipt
import recipient_outputs
import test_candidate_msi_source as fixtures


class InstallerOnly(TestCase):
    def setUp(self):
        case = fixtures.InstallerDirections()
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.root, self.rev = case.root, case.revision
        early = self.root / 'early'
        early.mkdir()
        with patch.object(project.kit, 'ROOT', self.root):
            project.kit.git_objects(early, self.rev)
        self.enterContext(patch.object(project, 'GUIDE', 'LICENSE'))
        self.enterContext(patch.object(project, 'PLAN', digest(b'{}')))
        (early / 'inputs.json').write_bytes(b'{}')
        (early / 'REVISION.txt').write_text(self.rev + '\n', newline='\n')
        for file in ('README.md', 'LICENSE'):
            (early / file).write_bytes(b'project terms\n')
        (early / 'SHA256SUMS').write_bytes(project.sums(early))
        case.package(PROJECT, {p.name: p.read_bytes() for p in early.iterdir()})
        source = case.records[PROJECT]
        case.format.return_value = 3
        with patch.dict(os.environ, SOURCE_ID=str(source['id']), SOURCE_DIGEST='sha256:' + source['sha256']), \
                patch.object(reader.msi, 'wix_directions', return_value='WiX\n'):
            case.downloads()
        self.enterContext(patch.object(reader.msi, 'wix_directions', return_value='WiX\n'))
        case.workflow.return_value = b'name: windows-project-sources-'
        self.local = self.root / 'local'
        self.guard = self.local / 'process-guard' / reader.msi.GUARD
        self.guard.parent.mkdir(parents=True)
        (self.local / reader.PORTABLE).write_bytes(b'immich-folder-watch-windows-x64')
        with ZipFile(self.root / case.records['windows-payload-x64']['archive']) as payload:
            for name in payload.namelist():
                if name.startswith(('process-guard/', 'message-resource/')):
                    path = self.local / name
                    path.parent.mkdir(exist_ok=True)
                    path.write_bytes(payload.read(name))
        self.out = self.root / 'out'
        self.archives = self.root / 'originals'
        self.archives.mkdir()
        self.listing = self.root / 'listing'
        self.rows = {}
        for n, kind in enumerate(sorted(receipt.WINDOWS)):
            workflow = dict(id=source['run'], head_sha=self.rev, head_branch='rewrite/rust',
                            repository_id=receipt.REPOSITORY, head_repository_id=receipt.REPOSITORY)
            row = dict(name=kind + '-' + self.rev, workflow_run=workflow, id=1000 + n)
            if kind in (PROJECT, FINAL):
                record = case.records[kind]
                name = record['archive']
                (self.root / name).rename(self.archives / name)
                row.update(id=record['id'], digest='sha256:' + record['sha256'], size_in_bytes=record['bytes'],
                           expired=True, created_at='2026-12-01T00:00:00Z',
                           expires_at='2026-12-15T00:00:00Z' if kind == PROJECT else '2026-12-14T00:00:00Z')
            self.rows[kind] = row

    def prepare(self, expected=None, *, count=None):
        data = dict(artifacts=list(self.rows.values()), total_count=len(self.rows))
        self.listing.write_bytes(fixtures.encoded(data))
        return reader.prepare(self.rev, self.listing, expected or digest(self.listing.read_bytes()),
                              self.archives, self.local, self.out, first_parent_count=count)

    def test_recipe_scope_and_old_listing_without_claim_of_access(self):
        self.assertIn('recipient_installer.py', (self.root / 'x64/SOURCE.txt').read_text())
        self.assertNotIn('recipient_installer.py', (self.root / 'arm64/SOURCE.txt').read_text())
        pin = self.prepare()
        report = self.out / 'installer-inputs.json'
        self.assertEqual(digest(report.read_bytes()), pin)
        data = json.loads(report.read_bytes())
        self.assertIs(data['historyCountVerified'], True)
        self.assertEqual(data['firstParentCount'], 2)
        self.assertEqual(set(data['downloads']), {PROJECT, FINAL})
        self.assertTrue(data['downloads'][FINAL]['expired'])
        self.assertEqual(data['sources'][PROJECT]['sha256']['project.pack'], digest((self.out / 'project.pack').read_bytes()))
        self.assertEqual(data['installers']['x64']['buildSha256'], digest((self.out / 'build.json').read_bytes()))
        self.assertEqual(len(data['windowsBinaries']['x64']['supportFiles']), 4)
        result = recipient_outputs.compare(self.rev, report, pin, linked=self.root / 'x64')
        self.assertEqual(result['scope'], reader.INSTALLER_ONLY)
        for name in ('fullCandidateVerified', 'distributionApproved', 'independentRecipientVerified', 'accessVerified'):
            self.assertIs(data[name], False)
            self.assertIs(result[name], False)
        with self.assertRaisesRegex(ValueError, 'Windows x64'):
            recipient_outputs.compare(self.rev, report, pin, linux=self.root)
        with self.assertRaisesRegex(ValueError, 'fresh'):
            self.prepare()

    def test_cli_accepts_the_count_before_validating_the_revision(self):
        command = [sys.executable, '-IB', reader.__file__, 'invalid', 'listing', 'archives', 'local', 'output',
                   '--listing-sha256', 'a'*64, '--first-parent-count', '2526']
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Use a full revision', result.stderr)

    def test_one_commit_requires_an_external_count_and_never_claims_history(self):
        with self.assertRaisesRegex(ValueError, 'one-commit'):
            self.prepare(count=2)
        root = self.root / 'observer'
        project.check_pack(self.root / 'early/project.pack', self.rev, root)
        with patch.object(reader.msi, 'ROOT', root):
            for count in (None, 0, True, 65536, 1, 3):
                with self.subTest(count=count), self.assertRaises(ValueError):
                    self.prepare(count=count)
                self.assertFalse(self.out.exists())
            self.prepare(count=2)
        data = json.loads((self.out / 'installer-inputs.json').read_bytes())
        self.assertIs(data['historyCountVerified'], False)
        self.assertEqual(data['firstParentCount'], 2)
        self.assertEqual(data['installers']['x64']['version'], '0.2.2')

    def test_require_the_complete_local_build_before_issuing_a_report(self):
        for name in ('process-guard/compiler.json', 'message-resource/compiler.json',
                     'message-resource/' + reader.msi.MESSAGE):
            path = self.local / name
            original = path.read_bytes()
            for data in (None, original + b'changed'):
                if data is None:
                    path.unlink()
                else:
                    path.write_bytes(data)
                with self.subTest(name=name, missing=data is None), self.assertRaises(ValueError):
                    self.prepare()
                self.assertFalse(self.out.exists())
            path.write_bytes(original)
        (self.local / 'extra.dll').write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError, 'Unexpected local inputs'):
            self.prepare()
        self.assertFalse(self.out.exists())

    def test_refuse_to_write_a_recipe_if_physical_readback_fails(self):
        with patch.object(reader.msi, 'readback', side_effect=ValueError('Different embedded installer action')), \
                self.assertRaisesRegex(ValueError, 'embedded installer action'):
            self.prepare()
        self.assertFalse(self.out.exists())

    def test_reject_wrong_listing_or_unverified_bytes(self):
        with self.assertRaisesRegex(ValueError, 'listing'):
            self.prepare('0'*64)
        for change in (dict(id=self.rows[PROJECT]['id']), dict(expired=1), dict(size_in_bytes=True),
                       dict(expires_at=self.rows[PROJECT]['expires_at']), dict(digest='sha256:' + '0'*64),
                       dict(created_at='2026-11-30T00:00:00Z'), dict(name=self.rows[PROJECT]['name'])):
            with self.subTest(change=change), patch.dict(self.rows[FINAL], change), self.assertRaises(ValueError):
                self.prepare()
            self.assertFalse(self.out.exists())
        for change in (dict(id=True), dict(id=120), dict(head_branch='main'), dict(head_repository_id=0),
                       dict(repository_id=0), dict(head_sha='0'*40)):
            with self.subTest(change=change), patch.dict(self.rows[FINAL]['workflow_run'], change), \
                    self.assertRaisesRegex(ValueError, 'workflow'):
                self.prepare()

    def test_reject_unrelated_guard_and_changed_downloads_without_output(self):
        self.guard.write_bytes(b'unrelated')
        with self.assertRaisesRegex(ValueError, 'process guard'):
            self.prepare()
        self.guard.write_bytes(b'guard')
        for kind in (PROJECT, FINAL):
            path = self.archives / (self.rows[kind]['name'] + '.zip')
            original = path.read_bytes()
            path.write_bytes(b'!' + original[1:])
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, 'ZIP'):
                self.prepare()
            path.write_bytes(original)
        self.assertFalse(self.out.exists())
