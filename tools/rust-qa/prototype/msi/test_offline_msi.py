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

    def test_external_message_tools_are_checked_before_the_private_rebuild(self):
        import offline_msi_private as private

        self.toolchain.parent.mkdir(parents=True)
        (self.tools / 'rust').rename(self.toolchain)
        self.enterContext(patch.object(private.candidate, 'ROOT', self.project))
        self.enterContext(patch.object(private.shutil, 'which', side_effect=lambda name:
                          str((self.toolchain / 'bin' if name == 'rustc.exe' else self.sdk) / name)))
        facts = dict(revision=self.control.revision)

        def compile_messages(revision, output):
            self.assertEqual(revision, self.control.revision)
            output.mkdir()
            for name, tool in self.receipt['tools'].items():
                path = self.toolchain / self.linker if name == 'rust-lld.exe' else self.sdk / name
                tool['path'] = str(path.resolve(strict=True))
            (output / 'compiler.json').write_text(json.dumps(self.receipt))
            (output / self.dll.name).write_bytes(self.dll.read_bytes())

        # Earlier package checkouts expose the original three-tool builder.
        self.enterContext(patch.object(private.candidate, 'MESSAGE', {'build': compile_messages}))
        private.rebuild_messages(self.payload, self.work, facts)
        (self.sdk / 'mc.exe').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'mc.exe'):
            private.rebuild_messages(self.payload, self.work, facts)

    def test_serialized_message_rebuild_checks_only_the_pinned_linker(self):
        import offline_msi_private as private

        self.toolchain.parent.mkdir(parents=True)
        (self.tools / 'rust').rename(self.toolchain)
        self.enterContext(patch.object(private.candidate, 'ROOT', self.project))
        linker = self.toolchain / self.linker
        receipt = dict(revision=self.control.revision, target=offline.TARGET,
                       tools={linker.name: self.receipt['tools'][linker.name]},
                       commands=[private.candidate.MESSAGE['command'](offline.TARGET)],
                       resource=private.candidate.MESSAGE['RESOURCE'])
        (self.payload / offline.COMPILER).write_text(json.dumps(receipt))

        def compile_messages(revision, output):
            self.assertEqual(revision, self.control.revision)
            output.mkdir()
            receipt['tools'][linker.name]['path'] = str(linker.resolve(strict=True))
            (output / 'compiler.json').write_text(json.dumps(receipt))
            (output / self.dll.name).write_bytes(self.dll.read_bytes())

        self.enterContext(patch.dict(private.candidate.MESSAGE, build=compile_messages))
        with patch.object(private.shutil, 'which', return_value=str(self.toolchain / 'bin/rustc.exe')) as locate:
            private.rebuild_messages(self.payload, self.work, self.receipt)
            locate.assert_called_once_with('rustc.exe')
            linker.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'rust-lld.exe'):
                private.rebuild_messages(self.payload, self.work, self.receipt)

    def test_failed_network_check_stops_before_the_private_link(self):
        import offline_msi_private as private

        self.enterContext(patch.object(private.sys, 'platform', 'win32'))
        self.enterContext(patch.dict(private.os.environ, PROCESSOR_ARCHITECTURE='AMD64', SystemRoot='windows'))
        with patch.object(private.subprocess, 'run', side_effect=RuntimeError('offline VM')) as guard, \
                self.assertRaisesRegex(RuntimeError, 'offline VM'):
            private.check_guest()
        self.assertIn('Get-NetAdapter', guard.call_args.args[0][-1])
        self.assertTrue(guard.call_args.kwargs['check'])


class PrivateReplay(unittest.TestCase):
    def setUp(self):
        import offline_msi_private as private
        import test_candidate
        import test_process_guard

        self.private = private
        self.payload_texts = self.enterContext(patch.object(private, 'payload_texts', return_value=False))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.area = self.root / 'work'
        self.payload = self.root / 'payload.zip'
        self.receipt = self.root / 'build.json'
        self.revision = test_candidate.REVISION

        test_candidate.synthetic_programs(self, 'x64')
        test_candidate.inputs(self.root, 'x64', gnu=True)
        guard = private.process_guard
        image = test_process_guard.image(0x8664)
        sha = hashlib.sha256(image).hexdigest()
        record = guard.receipt_for('x64', self.revision, sha, sha,
                                   test_process_guard.codegen(offline.TARGET), guard.LIBRARIES['x64'])
        self.git = self.enterContext(patch.object(private.candidate.subprocess, 'check_output',
                                     side_effect=[self.revision, 'false', '100'] * 3))
        self.facts = private.inventory.windows_recipe(self.root, 'x64', self.revision, record, private=True)
        self.facts.update(sha256='a'*64, repeatedSha256='a'*64)
        self.receipt.write_text(json.dumps(self.facts))
        metadata = dict(revision=self.revision, packageSha256=self.facts['archiveSha256'],
                        repeatSha256=self.facts['archiveSha256'],
                        entries={k: v for k, v in self.facts['files'].items() if k != 'SHA256SUMS'})
        self.members = {name: (self.root / name).read_bytes()
                        for name in (offline.PORTABLE, offline.MESSAGE, offline.COMPILER)}
        self.members.update({private.GUARD: image, private.GUARD_RECORD: json.dumps(record),
                             private.PORTABLE_RECORD: json.dumps(metadata)})
        self.pack()

    def pack(self):
        with zipfile.ZipFile(self.payload, 'w') as package:
            for name, data in self.members.items():
                package.writestr(name, data)

    def verify(self):
        return self.private.inspect(self.payload, self.receipt, self.revision, offline.digest(self.payload),
                                    offline.digest(self.receipt), self.area)

    def test_check_only_replays_the_source_bound_recipe_without_linking_or_staging_tools(self):
        with patch.object(self.private.candidate, 'compile_msi') as link:
            self.assertEqual(self.verify(), self.facts)
        link.assert_not_called()
        self.assertFalse((self.area / 'payload' / self.private.GUARD).exists())
        self.assertFalse(list(self.area.rglob('*.nupkg')))

    def test_require_the_two_download_texts_without_adding_them_to_the_msi(self):
        self.payload_texts.return_value = True
        with self.assertRaisesRegex(ValueError, 'members'):
            self.verify()
        self.members.update({'LICENSE': b'test', 'SOURCE.txt': (
            f'Immich Folder Watch private Windows installer inputs for x64\nRevision {self.revision}\n').encode()})
        for name in ('LICENSE', 'SOURCE.txt'):
            with self.subTest(name=name), patch.dict(self.members, {name: b'wrong'}):
                self.pack()
                with self.assertRaisesRegex(ValueError, 'payload texts'):
                    self.verify()
        self.pack()
        self.assertEqual(self.verify(), self.facts)
        for name in ('LICENSE', 'SOURCE.txt'):
            self.assertFalse((self.area / 'payload' / name).exists())

    def test_payload_and_receipt_hashes_are_both_checked_before_unpacking(self):
        for ph, rh in [('0'*64, offline.digest(self.receipt)), (offline.digest(self.payload), '0'*64)]:
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                self.private.inspect(self.payload, self.receipt, self.revision, ph, rh, self.area)
            self.assertFalse(self.area.exists())

    def test_vendor_or_unmatched_binder_cannot_authorize_private_replay(self):
        for change in (dict(sdkSha256=self.private.candidate.build.WIX), dict(sourceBinder={}),
                       dict(sourceBinder=dict(host='arm64')), dict(repeatedSha256='0'*64)):
            self.receipt.write_text(json.dumps(dict(self.facts, **change)))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'double-build|recipe'):
                self.verify()

    def test_changed_guard_or_added_tool_in_authenticated_payload_stops_the_build(self):
        for name in (self.private.GUARD_RECORD, self.private.GUARD, 'wix.nupkg'):
            with self.subTest(name=name), patch.dict(self.members, {name: b'{}'}):
                self.pack()
                with self.assertRaisesRegex(ValueError, 'guard|members'):
                    self.verify()

    def test_rebuild_refuses_an_unpinned_sdk_before_invoking_any_tools(self):
        with patch.object(self.private, 'check_guest') as guest, self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.private.rebuild(self.area, self.facts, offline.digest(self.receipt), self.payload, self.root/'out')
        guest.assert_not_called()

    def test_rebuild_recompiles_the_guard_and_requires_both_original_output_hashes(self):
        private = self.private
        sdk = self.root / 'private.nupkg'
        sdk.write_bytes(b'local test only')
        self.enterContext(patch.object(private.candidate, 'PRIVATE_SDK', offline.digest(sdk)))
        self.enterContext(patch.object(private, 'check_guest'))

        def messages(inputs, work, facts):
            original = inputs / offline.MESSAGE
            original.parent.mkdir(exist_ok=True, parents=True)
            original.write_bytes(b'checked')
            fresh = work / offline.MESSAGE
            fresh.parent.mkdir(exist_ok=True)
            fresh.write_bytes(original.read_bytes())
            self.fresh_inode = fresh.stat().st_ino

        self.enterContext(patch.object(private, 'rebuild_messages', side_effect=messages))
        link = self.enterContext(patch.object(private.candidate, 'compile_msi'))
        for wrong in ('prototype.msi', 'build.json', None):
            output = self.root / ('result-' + str(wrong))

            def repeat(*args, **kwargs):
                self.assertEqual((args[0] / offline.MESSAGE).stat().st_ino, self.fresh_inode)
                self.assertFalse((self.area / offline.MESSAGE).exists())
                output.mkdir()
                for name in ('prototype.msi', 'build.json'):
                    (output / name).write_bytes((name if name != wrong else 'changed').encode())

            facts = dict(self.facts, sha256=hashlib.sha256(b'prototype.msi').hexdigest())
            link.side_effect = repeat
            args = (self.area, facts, hashlib.sha256(b'build.json').hexdigest(), sdk, output)
            if wrong:
                with self.assertRaisesRegex(ValueError, wrong):
                    private.rebuild(*args)
            else:
                private.rebuild(*args)
            link.assert_called_with(self.area / 'payload', sdk, output, 'x64', self.revision, private=True)


if __name__ == '__main__':
    unittest.main()
