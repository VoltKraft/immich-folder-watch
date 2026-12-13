"""Small input and result checks for the disconnected native packaging step."""
import hashlib
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import offline_msi as offline


class OfflineMsi(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        (self.root / 'message-resource').mkdir()
        for name in (offline.PORTABLE, offline.MESSAGE, offline.COMPILER):
            (self.root / name).write_bytes(name.encode())
        self.control = replace(offline.ORIGINAL, portable=offline.digest(self.root / offline.PORTABLE))
        self.facts = dict(revision=self.control.revision, architecture='x64', version='0.2.1948',
                          processGuard=dict(codegen=dict(vcToolsVersion=self.control.vc_tools_version)),
                          sha256=self.control.installer, repeatedSha256=self.control.installer,
                          archiveSha256=self.control.portable,
                          eventMessages=dict(sha256=offline.digest(self.root / offline.MESSAGE),
                                             compilerSha256=offline.digest(self.root / offline.COMPILER)))
        metadata = dict(revision=self.control.revision, packageSha256=self.facts['archiveSha256'],
                        repeatSha256=self.facts['archiveSha256'])
        (self.root / 'windows-package.json').write_text(json.dumps(metadata))

    def test_payload_and_message_inputs_belong_to_the_original_pair(self):
        offline.validate_payload(self.root, self.facts, self.control)
        for key in ('architecture', 'revision', 'version', 'sha256', 'repeatedSha256', 'archiveSha256'):
            with self.subTest(field=key), patch.dict(self.facts, {key: 'different'}), self.assertRaises(ValueError):
                offline.validate_payload(self.root, self.facts, self.control)
        for control in (offline.UPDATE_1965, replace(self.control, portable='0' * 64),
                        replace(self.control, vc_tools_version='14.0.0')):
            with self.subTest(control=control), self.assertRaises(ValueError):
                offline.validate_payload(self.root, self.facts, control)
        for name in (offline.PORTABLE, offline.MESSAGE, offline.COMPILER):
            path = self.root / name
            before = path.read_bytes()
            path.write_bytes(b'changed')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'SHA-256'):
                offline.validate_payload(self.root, self.facts, self.control)
            path.write_bytes(before)

    def test_an_untrusted_archive_cannot_create_output_or_start_git(self):
        output = self.root / 'disc'
        with patch.object(offline, 'git') as git, self.assertRaisesRegex(ValueError, 'SHA-256'):
            offline.prepare(self.root / offline.PORTABLE, None, None, None, output)
        git.assert_not_called()
        self.assertFalse(output.exists())

    def test_guest_selects_only_an_exact_pair_of_archived_inputs_and_outputs(self):
        for control in offline.CONTROLS.values():
            manifest = dict(revision=control.revision, originalPayloadSha256=control.payload,
                            expectedOutputs=control.outputs, packagingRecipeMatched=True)
            self.assertIs(offline.selected_control(manifest), control)
            for other in offline.CONTROLS.values():
                if other == control:
                    continue
                changes = (dict(revision=other.revision), dict(originalPayloadSha256=other.payload),
                           dict(expectedOutputs=other.outputs), dict(revision=other.revision[:8]),
                           dict(packagingRecipeMatched=False))
                for change in changes:
                    with self.subTest(change=change), self.assertRaises(ValueError):
                        offline.selected_control(dict(manifest, **change))

    def test_original_driver_requires_the_exact_git_blob(self):
        with patch.object(offline, 'git') as git, self.assertRaisesRegex(ValueError, 'archived MSI driver'):
            git.return_value.stdout = b'changed'
            offline.stage_drivers(self.root, offline.ORIGINAL)
        self.assertFalse((self.root / 'offline_msi.py').exists())
        self.assertEqual(offline.digest(self.root / 'offline_msi.ps1'), offline.BOOTSTRAP)

    def test_rebuild_checks_both_output_files_even_after_successful_compilation(self):
        # Exercise only the driver. The fake compiler returns normally in all cases.
        expected = {name: hashlib.sha256(name.encode()).hexdigest() for name in offline.UPDATE_1965.outputs}
        control = replace(offline.UPDATE_1965, installer=expected['prototype.msi'], receipt=expected['build.json'])
        (self.root / 'inputs.json').write_text(json.dumps(dict(
            revision=control.revision, expectedOutputs=control.outputs,
            originalPayloadSha256=control.payload, packagingRecipeMatched=True)))
        with zipfile.ZipFile(self.root / 'tools.zip', 'w'):
            pass
        for wrong in expected:
            work = self.root / wrong
            (work / 'python').mkdir(parents=True)

            def compiler(args, *, cwd, check):
                self.assertEqual(cwd, work / 'project')
                self.assertEqual(args[2:5], ['tools/rust-qa/prototype/msi/candidate.py', 'x64', control.revision])
                self.assertTrue(check)
                args[-1].mkdir()
                for name in expected:
                    (args[-1] / name).write_bytes(b'wrong' if name == wrong else name.encode())

            with self.subTest(file=wrong), patch.object(offline, 'HERE', self.root), \
                    patch.object(offline.sys, 'platform', 'win32'), patch.dict(offline.CONTROLS, {control.revision: control}), \
                    patch.dict(offline.os.environ, SystemRoot=str(self.root)), patch.object(offline, 'restore'), \
                    patch.object(offline.subprocess, 'run', side_effect=compiler), self.assertRaisesRegex(ValueError, wrong):
                offline.rebuild(work)


if __name__ == '__main__':
    unittest.main()
