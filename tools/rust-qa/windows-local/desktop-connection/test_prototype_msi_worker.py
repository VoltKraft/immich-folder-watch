"""Offline evidence checks for a live worker without an installed editor process."""
from contextlib import nullcontext
from copy import deepcopy
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import prototype_msi_disc as disc
import prototype_msi_user as user


class WorkerRefusalTests(unittest.TestCase):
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
        for guarded in (False, True):
            with self.subTest(guarded=guarded), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                source = root/'input'
                source.write_bytes(b'fixture')
                old = dict(revision='07e3a7efc245916cccf2236985b6cb91d56fd93c', sdkSha256=disc.EXPECTED['wix.nupkg'])
                new = (dict(revision=disc.MINGW_REVISION, sdkSha256=disc.SOURCE_SDK, sourceBinder=disc.SOURCE_BINDER,
                            applicationTarget='x86_64-pc-windows-gnullvm',
                            processGuard={'revision': disc.MINGW_REVISION}) if guarded else
                       dict(revision='earlier', sdkSha256=disc.EXPECTED['wix.nupkg']))
                pair = dict(verify_pair=Mock(return_value={'old': old, 'new': new}), verify_payload=Mock())
                with patch.object(disc.runpy, 'run_path', return_value=pair), patch.object(disc, 'create_evidence_disk'):
                    media = disc.stage_candidate(root, root, {}, source, source, source, source)
                self.assertEqual(disc.trial_stages(media), disc.GUARDED_STAGES if guarded else disc.UPDATE_STAGES)
                self.assertEqual(disc.INSTALLED_CHECK in media, guarded)
                if guarded:
                    self.assertEqual(media[disc.INSTALLED_CHECK], disc.sha(disc.HERE/disc.INSTALLED_CHECK))
                    self.assertFalse(any(name.endswith('.nupkg') for name in media))
                for name in ('upload_new_stop.py', 'worker_flow.py'):
                    self.assertEqual(name in media, guarded)
                    if guarded:
                        self.assertEqual(media[name], disc.sha(disc.BUILDER.parent/name))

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
