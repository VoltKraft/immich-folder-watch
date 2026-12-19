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

    def test_archived_drivers_require_the_exact_git_blob(self):
        for control in offline.CONTROLS.values():
            if not control.archived_driver:
                continue
            with self.subTest(control=control.revision), patch.object(offline, 'git') as git, \
                    self.assertRaisesRegex(ValueError, 'archived MSI driver'):
                git.return_value.stdout = b'changed'
                offline.stage_drivers(self.root, control)
            self.assertFalse((self.root / 'offline_msi.py').exists())
            self.assertEqual(offline.digest(self.root / 'offline_msi.ps1'), offline.BOOTSTRAP)

    def test_only_the_two_earliest_discs_omit_the_resource_build(self):
        for control in offline.CONTROLS.values():
            with self.subTest(revision=control.revision):
                self.assertEqual(control.rebuild_resource, control not in (offline.ORIGINAL, offline.UPDATE_1965))

    def test_excluded_worker_retains_its_separate_msi_driver(self):
        old = offline.UPDATE_2420
        new = offline.UPDATE_2436
        self.assertEqual(old.archived_driver[0], new.revision)
        offline.stage_drivers(self.root, old)
        archived = self.root / 'offline_msi.py'
        self.assertEqual(offline.digest(archived), old.archived_driver[1])
        self.assertNotEqual(archived.read_bytes(), (offline.HERE / 'offline_msi.py').read_bytes())
        for field in ('payload', 'portable', 'installer', 'receipt'):
            self.assertNotEqual(getattr(old, field), getattr(new, field))

    def test_only_the_current_disc_uses_the_working_tree_driver(self):
        self.assertEqual([c for c in offline.CONTROLS.values() if c.archived_driver is None],
                         [offline.UPDATE_2436])

    def test_current_driver_stages_the_checked_source_without_git_fallback(self):
        control = offline.UPDATE_2436
        with patch.object(offline, 'git') as git:
            offline.stage_drivers(self.root, control)
        git.assert_not_called()
        for name in ('offline_msi.py', 'offline_msi.ps1'):
            self.assertEqual((self.root / name).read_bytes(), (offline.HERE / name).read_bytes())

    def test_new_driver_stops_before_linking_an_msi_if_messages_fail(self):
        control = replace(offline.UPDATE_2436, revision='a'*40)
        (self.root / 'inputs.json').write_text(json.dumps(dict(
            revision=control.revision, expectedOutputs=control.outputs,
            originalPayloadSha256=control.payload, packagingRecipeMatched=True)))
        with zipfile.ZipFile(self.root / 'tools.zip', 'w'):
            pass
        work = self.root / 'work'
        (work / 'python').mkdir(parents=True)
        with patch.object(offline, 'HERE', self.root), patch.object(offline.sys, 'platform', 'win32'), \
                patch.dict(offline.CONTROLS, {control.revision: control}), \
                patch.dict(offline.os.environ, SystemRoot=str(self.root)), patch.object(offline, 'restore'), \
                patch.object(offline, 'rebuild_messages', side_effect=ValueError('bad resource')) as messages, \
                patch.object(offline.subprocess, 'run') as compiler, self.assertRaisesRegex(ValueError, 'bad resource'):
            offline.rebuild(work)
        messages.assert_called_once_with(work, work / 'project', work / 'tools', control)
        compiler.assert_not_called()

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


class MessageRebuild(unittest.TestCase):
    """Synthetic tools and compiler replies only. No native program is launched."""
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        root = Path(area.name)
        self.payload = root / 'payload'
        self.work = root / 'work'
        self.tools = self.work / 'tools'
        self.project = self.work / 'project'
        self.control = replace(offline.UPDATE_1965, revision='b'*40, archived_driver=None)
        self.toolchain = self.project / 'artifacts/rust/toolchain'
        self.sdk = self.tools / 'sdk/bin' / offline.SDK / 'x64'
        self.linker = Path('lib/rustlib') / offline.TARGET / 'bin/rust-lld.exe'
        paths = [self.sdk / 'mc.exe', self.sdk / 'rc.exe', self.tools / 'rust' / self.linker]
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(path.name.encode())
        self.dll = self.payload / offline.MESSAGE
        self.dll.parent.mkdir(parents=True)
        self.dll.write_bytes(b'synthetic resource')
        self.receipt = dict(revision=self.control.revision, target=offline.TARGET,
                            windowsSdkVersion=offline.SDK, vcToolsVersion=self.control.vc_tools_version,
                            tools={p.name: dict(path='D:\\hosted\\' + p.name, sha256=offline.digest(p)) for p in paths},
                            commands=[['mc.exe', '-a']], source=dict(path='Messages.mc'),
                            dll=dict(name=self.dll.name, sha256=offline.digest(self.dll)))
        self.original = json.dumps(self.receipt).encode()
        (self.payload / offline.COMPILER).write_bytes(self.original)
        self.enterContext(patch.object(offline, 'HERE', root))
        self.enterContext(patch.dict(offline.os.environ))

    def run_driver(self):
        offline.rebuild_messages(self.work, self.project, self.tools, self.control)

    def test_disc_must_supply_all_three_original_message_tools_before_startup(self):
        archive = self.work / 'tools.zip'

        def verify(*, changed=None, missing=None, duplicate=None):
            with zipfile.ZipFile(archive, 'w') as staged:
                for path in self.tools.rglob('*.exe'):
                    if path.name == missing:
                        continue
                    relative = path.relative_to(self.tools).as_posix()
                    staged.writestr(relative, b'wrong' if path.name == changed else path.read_bytes())
                    if path.name == duplicate:
                        staged.writestr(relative.upper(), path.read_bytes())
            offline.verify_message_tools(self.payload, archive, self.control)

        verify()
        for name in ('mc.exe', 'rc.exe', 'rust-lld.exe'):
            for mutation in ('missing', 'changed', 'duplicate'):
                with self.subTest(tool=name, mutation=mutation), self.assertRaisesRegex(ValueError, name):
                    verify(**{mutation: name})

    def fake_compiler(self, args, *, cwd, check):
        self.assertEqual(cwd, self.project)
        self.assertTrue(check)
        self.assertEqual(args[1:-1], ['-B', 'tools/rust-qa/platform-logs/build_message_dll.py',
                                      '--revision', self.control.revision, '--target', offline.TARGET, '--output'])
        self.assertEqual(args[-1], self.work / 'message-resource')
        self.assertEqual(offline.os.environ['PATH'].split(offline.os.pathsep)[0], str(self.toolchain / 'bin'))
        args[-1].mkdir()
        for name, tool in self.receipt['tools'].items():
            path = self.toolchain / self.linker if name == 'rust-lld.exe' else self.sdk / name
            tool['path'] = str(path.resolve(strict=True))
        (self.work / offline.COMPILER).write_text(json.dumps(self.receipt))
        (self.work / offline.MESSAGE).write_bytes(self.dll.read_bytes())

    def test_uses_private_tools_and_keeps_both_original_inputs_unchanged(self):
        with patch.object(offline.subprocess, 'run', side_effect=self.fake_compiler), patch('builtins.print') as log:
            self.run_driver()
        self.assertEqual((self.payload / offline.COMPILER).read_bytes(), self.original)
        self.assertEqual(self.dll.read_bytes(), b'synthetic resource')
        self.assertEqual(log.call_args.args[0], 'IFW-MSI-MESSAGE')
        record = json.loads(log.call_args.args[1])
        self.assertEqual(record['originalReceiptSha256'], hashlib.sha256(self.original).hexdigest())
        self.assertEqual(record['rebuiltReceiptSha256'], offline.digest(self.work / offline.COMPILER))
        self.assertEqual(record['dllSha256'], offline.digest(self.dll))
        self.assertIs(record['matchedExceptToolPaths'], True)

    def test_wrong_sdk_tool_fails_before_invocation(self):
        (self.sdk / 'rc.exe').write_bytes(b'changed')
        with patch.object(offline.subprocess, 'run') as run, self.assertRaisesRegex(ValueError, 'rc.exe'):
            self.run_driver()
        run.assert_not_called()

    def test_wrong_revision_is_rejected_before_invocation(self):
        self.control = replace(self.control, revision='1'*40)
        with patch.object(offline.subprocess, 'run') as run, self.assertRaisesRegex(ValueError, 'compiler receipt'):
            self.run_driver()
        run.assert_not_called()

    def test_an_unexpected_tool_location_is_not_an_allowed_path_difference(self):
        def relocated(*args, **kwargs):
            self.fake_compiler(*args, **kwargs)
            self.receipt['tools']['mc.exe']['path'] = 'C:\\other\\mc.exe'
            (self.work / offline.COMPILER).write_text(json.dumps(self.receipt))
        with patch.object(offline.subprocess, 'run', side_effect=relocated), self.assertRaisesRegex(ValueError, 'receipt'):
            self.run_driver()

    def test_same_dll_does_not_excuse_changed_compiler_arguments(self):
        self.receipt['commands'][0].append('extra')
        with patch.object(offline.subprocess, 'run', side_effect=self.fake_compiler), \
                self.assertRaisesRegex(ValueError, 'receipt'):
            self.run_driver()

    def test_receipt_alone_does_not_prove_identical_dll_bytes(self):
        def altered(*args, **kwargs):
            self.fake_compiler(*args, **kwargs)
            (self.work / offline.MESSAGE).write_bytes(b'different resource')
        with patch.object(offline.subprocess, 'run', side_effect=altered), self.assertRaisesRegex(ValueError, 'DLL differs'):
            self.run_driver()


if __name__ == '__main__':
    unittest.main()
