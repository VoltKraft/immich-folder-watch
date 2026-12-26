"""Offline evidence checks for a live worker without an installed editor process."""
from contextlib import nullcontext
from copy import deepcopy
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

import prototype_msi_disc as disc
import prototype_msi_user as user


class WorkerRefusalTests(unittest.TestCase):
    def test_installed_profile_restart_checks_the_localized_overview(self):
        english = '0 uploaded  ·  0 downloaded  ·  2 unchanged  ·  0 pending  ·  0 failed'
        german = '0 hochgeladen  ·  0 heruntergeladen  ·  2 unverändert  ·  0 ausstehend  ·  0 fehlgeschlagen'
        for heading, line in [('Last scan', english), ('Letzter Durchlauf', german)]:
            ui = dict(scanHeading=heading, overview=line, inventory=english)
            user.verify_inventory(ui, 2)
            for invalid in [dict(ui, overview=line.replace('2 ', '1 ')), dict(ui, scanHeading='Activity'),
                            dict(ui, inventory=english.replace('0 failed', '1 failed'))]:
                with self.assertRaises(AssertionError):
                    user.verify_inventory(invalid, 2)
        ui.update(overview=german.replace('0 fehl', '0 gelöscht  ·  0 fehl'),
                  inventory=english.replace('0 failed', '0 deleted  ·  0 failed'))
        user.verify_inventory(ui, 2)
        for invalid in [dict(ui, overview=german), dict(ui, overview=english),
                        dict(ui, overview=ui['overview'].replace('0 gelöscht', '1 gelöscht'))]:
            with self.assertRaises(AssertionError):
                user.verify_inventory(invalid, 2)

    def test_reused_executables_must_match_each_pinned_installer(self):
        old = dict(images=dict.fromkeys(user.EXES, 'base'))
        for changed in ([], [user.EXES[1]], [user.EXES[2]], user.EXES[1:]):
            new = deepcopy(old)
            new['images'].update(dict.fromkeys(changed, 'replacement'))
            inputs = dict(candidateImages=deepcopy(dict(old=old['images'], new=new['images'])),
                          files={'app/'+key: value for key, value in new['images'].items()},
                          msiBuildInputs={'candidate_msi_pair.py': 'observer'})
            user.verify_images(inputs, old, new)
            for generation in (old, new):
                for name in user.EXES:
                    with patch.dict(generation['images'], {name:'other'}), self.assertRaises(AssertionError):
                        user.verify_images(inputs, old, new)
            with patch.dict(inputs['files'], {'app/'+user.EXES[-1]:'other'}), self.assertRaises(AssertionError):
                user.verify_images(inputs, old, new)

    def test_only_a_guarded_successor_stages_the_extra_watch_observer(self):
        self.assertEqual(disc.trial_stages({}), disc.STAGES)
        self.assertEqual(disc.trial_stages({'old.msi': 'hash'}), disc.UPDATE_STAGES)
        for revision, sdk, binder in (('earlier', disc.EXPECTED['wix.nupkg'], None),
                                      (disc.DIVISION_REVISION, disc.SOURCE_SDK, disc.SOURCE_BINDER),
                                      (disc.TEXT_REVISION, disc.TEXT_SDK, disc.TEXT_BINDER),
                                      (disc.NAMED_REVISION, disc.TEXT_SDK, disc.TEXT_BINDER)):
            guarded = binder is not None
            with self.subTest(revision=revision), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                source = root/'input'
                source.write_bytes(b'fixture')
                old = dict(revision='07e3a7efc245916cccf2236985b6cb91d56fd93c', sdkSha256=disc.EXPECTED['wix.nupkg'])
                new = dict(revision=revision, sdkSha256=sdk)
                if guarded:
                    new.update(sourceBinder=binder, applicationTarget='x86_64-pc-windows-gnullvm',
                               processGuard={'revision': revision})
                    if revision in (disc.TEXT_REVISION, disc.NAMED_REVISION):
                        new['templateSha256'] = disc.TEXT_TEMPLATE
                    if revision == disc.NAMED_REVISION:
                        new['processGuard'].update(sha256=disc.NAMED_GUARD, repeatedSha256=disc.NAMED_GUARD,
                                                   importBuilderSha256=disc.IMPORT_BUILDER,
                                                   generatedImportSha256=disc.NAMED_IMPORTS,
                                                   imports={'msi.dll': ['MsiSetPropertyW']})
                pair = dict(verify_pair=Mock(return_value={'old': old, 'new': new}), verify_payload=Mock())
                with patch.object(disc.runpy, 'run_path', return_value=pair), patch.object(disc, 'create_evidence_disk'):
                    media = disc.stage_candidate(root, root, {}, source, source, source, source)
                self.assertEqual(disc.trial_stages(media), disc.GUARDED_STAGES if guarded else disc.UPDATE_STAGES)
                self.assertEqual(disc.INSTALLED_CHECK in media, guarded)
                if guarded:
                    self.assertEqual(media[disc.INSTALLED_CHECK], disc.sha(disc.HERE/disc.INSTALLATION_CHECKS[revision]))
                    self.assertFalse(any(name.endswith('.nupkg') for name in media))
                for name in ('upload_new_stop.py', 'worker_flow.py'):
                    self.assertEqual(name in media, guarded)
                    if guarded:
                        self.assertEqual(media[name], disc.sha(disc.BUILDER.parent/name))

    def test_both_pinned_generations_must_support_the_system_runtime(self):
        ucrt = dict(applicationTarget='x86_64-pc-windows-gnullvm')
        for old, new, clean in (({}, {}, False), ({}, ucrt, False), (ucrt, {}, False), (ucrt, ucrt, True)):
            builds = dict(old=old, new=new)
            disc.verify_runtime_selection(builds, clean)
            with self.assertRaises(ValueError):
                disc.verify_runtime_selection(builds, not clean)

    def test_user_and_installer_select_matching_start_signals(self):
        for clean in (True, False):
            with self.subTest(clean=clean), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                env = dict.fromkeys(('ProgramFiles', 'ProgramData', 'SystemRoot', 'LOCALAPPDATA'), work)
                with patch.dict(os.environ, env), patch.dict(sys.modules, {'winreg': Mock()}):
                    exercise = runpy.run_path(str(disc.HERE/'prototype_msi_system.py'))['exercise']
                    with (patch.object(user, 'powershell', return_value=dict(shortcut='fixture')),
                          patch.object(user, 'admin_stage', side_effect=TimeoutError), self.assertRaises(TimeoutError)):
                        user.trial(root/'editor', root, dict(msiSystemUcrt=clean), update=True)
                marker = 'msi-install.request' if clean else 'install-vc-runtime.request'
                self.assertEqual(list(root.iterdir()), [root/marker])
                (root/'candidate_msi_pair.py').touch()
                build = dict(version='fixture', productCode='fixture', applicationTarget='x86_64-pc-windows-gnullvm')
                old = dict(build)
                if not clean:
                    del old['applicationTarget']
                pair = dict(verify_pair=Mock(return_value=dict(old=old, new=build)))
                wait = Mock(side_effect=TimeoutError)
                with (patch.dict(exercise.__globals__, UI=root, HERE=root, RUNTIME=root, wait_file=wait),
                      patch.object(runpy, 'run_path', return_value=pair), self.assertRaises(TimeoutError)):
                    exercise(root, update=True)
                wait.assert_called_once_with(root/('msi-install.request' if clean else 'vc-runtime.json'))

    def test_no_vc_redist_on_msi_desktop_and_same_system_runtime_at_every_stage(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            env = dict.fromkeys(('ProgramFiles', 'ProgramData', 'SystemRoot'), work)
            registry = Mock(KEY_READ=1, KEY_WOW64_32KEY=2, KEY_WOW64_64KEY=4)
            registry.OpenKey.side_effect = FileNotFoundError
            with patch.dict(os.environ, env), patch.dict(sys.modules, {'winreg': registry}):
                system = runpy.run_path(str(disc.HERE/'prototype_msi_system.py'))
            observe = system['observe_ucrt']
            with patch.dict(observe.__globals__, SYSTEM=root, UI=root, RUNTIME=root/'qa', BIN=root/'app'):
                (root/'qa').mkdir()
                (root/'qa/vcruntime140.dll').touch()
                (root/'ucrtbase.dll').write_bytes(b'fixture')
                record = observe()
                for path in ('vcruntime140.dll', 'qa/VC_redist.x64.exe', 'install-vc-runtime.request', 'qa/vc-runtime.json'):
                    (root/path).touch()
                    with self.assertRaises(ValueError):
                        observe()
                    (root/path).unlink()
                registry.OpenKey.side_effect = None
                registry.OpenKey.return_value = nullcontext('key')
                registry.QueryValueEx.return_value = (1, 0)
                with self.assertRaises(ValueError):
                    observe()
            record['systemDll'] = r'C:\Windows\System32\ucrtbase.dll'
            (root/'runtime.json').write_text(json.dumps(record))
            stage = dict(systemUcrtSha256=record['dllSha256'])
            for name in disc.GUARDED_STAGES:
                (root/(name+'.json')).write_text(json.dumps(stage))
            disc.verify_system_ucrt(root)
            for changed in (dict(vcInstalled=True), dict(systemDll='app/ucrtbase.dll'), dict(registry={'32': 1})):
                (root/'runtime.json').write_text(json.dumps(record | changed))
                with self.assertRaises(AssertionError):
                    disc.verify_system_ucrt(root)
            (root/'runtime.json').write_text(json.dumps(record))
            for name in disc.GUARDED_STAGES:
                path = root/(name+'.json')
                path.write_text(json.dumps(dict(systemUcrtSha256='f'*64)))
                with self.assertRaises(AssertionError):
                    disc.verify_system_ucrt(root)
                path.write_text(json.dumps(stage))

    def test_named_guard_resolves_the_historical_export_without_calling_it(self):
        env = dict(ProgramFiles='C:/Program Files', ProgramData='C:/ProgramData', SystemRoot='C:/Windows')
        with patch.dict(os.environ, env), patch.dict(sys.modules, {'winreg': Mock()}):
            check = runpy.run_path(str(disc.HERE/'prototype_msi_system.py'))['installed_check']

        def version(code, name, buffer, size):
            buffer.value = '0.2.2526'
            return 0

        library = MagicMock(MsiSetPropertyW=1234)
        library.MsiGetProductInfoW.side_effect = version
        build = dict(productCode='current', version='0.2.2526')
        with patch('ctypes.WinDLL', return_value=library, create=True), patch('subprocess.run') as shell:
            shell.return_value = Mock(returncode=0, stdout=b'All twelve installed files match the verified build receipt.')
            self.assertNotIn('msiExportMatched', check(build))
            library.__getitem__.assert_not_called()
            build['processGuard'] = dict(generatedImportSha256=disc.NAMED_IMPORTS)
            library.__getitem__.return_value = 1234
            self.assertIs(check(build)['msiExportMatched'], True)
            library.__getitem__.assert_called_once_with(145)
            for address in (0, 1235):
                library.MsiSetPropertyW = address
                with self.assertRaisesRegex(ValueError, 'MsiSetPropertyW'):
                    check(build)

    def test_system_rejects_an_editor_starter_or_extra_worker_in_any_session(self):
        env = dict(ProgramFiles='C:/Program Files', ProgramData='C:/ProgramData', SystemRoot='C:/Windows')
        with patch.dict(os.environ, env), patch.dict(sys.modules, {'winreg': Mock()}):
            system = runpy.run_path(str(disc.HERE/'prototype_msi_system.py'))
        worker = '"Immich-Folder-Watch-Worker.exe","44","Console","1"\r\n'
        with patch('subprocess.check_output') as listing:
            listing.return_value.decode.return_value = worker + '"explorer.exe","1","Console","1"\r\n'
            self.assertEqual(system['sole_worker_pid'](), 44)
            for name in user.EXES:
                listing.return_value.decode.return_value = worker + f'"{name}","53","RDP","2"\r\n'
                with self.subTest(name=name), self.assertRaises(ValueError):
                    system['sole_worker_pid']()
            listing.return_value.decode.return_value = ''
            with self.assertRaises(ValueError):
                system['sole_worker_pid']()

    def test_two_unchanged_files_and_normal_stop_precede_upgrade(self):
        worker = Mock(pid=44)
        worker.poll.return_value = None
        receipt = dict(workerPidBefore=44, workerPidAfter=44)
        observer = dict(monitoring=Mock(return_value=nullcontext((worker, None))),
                        wait_report=Mock(return_value=user.WORKER_INVENTORY), stop=Mock(return_value=0))
        root = Path('C:/fixture')
        with patch.object(user.runpy, 'run_path', return_value=observer), \
                patch.object(user, 'powershell', return_value={'workerPid': 44}), \
                patch.object(user, 'admin_stage', return_value=receipt) as admin, \
                patch.object(user, 'installed', return_value='old'), patch.object(user, 'snapshot', return_value='rows'):
            def attempt():
                return user.standalone_refusal(root/user.EXES[1], root, root, root, root, root, 'old', 'rows')
            self.assertEqual(attempt()[1]['stopExit'], 0)
            admin.assert_called_once_with('blocked-worker', root, root, expected_exit=1603)
            observer['monitoring'].assert_called_once_with([root/user.EXES[2], '--profile', root], None)
            observer['stop'].assert_called_once_with(worker)
            observer['stop'].return_value = 1
            with self.assertRaises(AssertionError):
                attempt()
            observer['wait_report'].return_value = dict(user.WORKER_INVENTORY, failed=1)
            with self.assertRaises(AssertionError):
                attempt()
            self.assertEqual(admin.call_count, 2)

    def test_worker_and_installer_evidence_must_agree(self):
        old = dict(entry=dict(target='C:/bin/'+user.EXES[0]))
        who = dict(userSid='standard', session=1, profile='private')
        before = dict(who, startedUtc='start', workerPid=44, worker='C:/bin/'+user.EXES[2])
        receipt = dict(workerPidBefore=44, workerPidAfter=44, exitCode=1603, eventProvider='original',
                       refusal='Quit the Rust prototype in every session before changing this installation.')
        observed = dict(before=before, after=before.copy(), inventory=user.WORKER_INVENTORY, installed=old,
                        history='two photos', afterStop='two photos', stopExit=0)
        result = dict(who, generations=dict(old=old), sessions=dict(standalone=observed),
                      stages={'blocked': dict(eventProvider='original'), 'blocked-worker': receipt},
                      history=dict(repaired='two photos'))
        user.verify_standalone(result)
        for section, key, value in [
                ('receipt', 'workerPidBefore', 42), ('receipt', 'workerPidAfter', 99),
                ('receipt', 'exitCode', 0), ('receipt', 'refusal', ''), ('receipt', 'eventProvider', 'other'),
                ('after', 'startedUtc', 'different'), ('after', 'profile', 'other'), ('after', 'workerPid', 45),
                ('evidence', 'installed', {}), ('evidence', 'inventory', {}), ('evidence', 'stopExit', 1),
                ('evidence', 'history', 'modified'), ('evidence', 'afterStop', 'modified')]:
            changed = deepcopy(result)
            evidence = changed['sessions']['standalone']
            target = dict(receipt=changed['stages']['blocked-worker'], after=evidence['after'], evidence=evidence)
            target[section][key] = value
            with self.subTest(section=section, key=key), self.assertRaises(AssertionError):
                user.verify_standalone(changed)


if __name__ == '__main__':
    unittest.main()
