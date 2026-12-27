"""Check the portable handover evidence and Windows command size on the host."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch


class InstallerReceipt(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.dict(os.environ, LOCALAPPDATA=str(root)):
            guided = runpy.run_path(str(Path(__file__).with_name('fresh_guided.py')))
        self.msi = guided['msi']
        self.enterContext(patch.dict(self.msi.__globals__, RUNTIME=root, WORK=root))
        (root/'msi-remove.json').touch()
        self.receipt = dict(stage='remove', exitCode=0, msiSha256=guided['MSI'],
                            imagePresent=False, productState=-1, wpfSha256=None)
        self.sleep = self.enterContext(patch('time.sleep'))
        self.request = self.enterContext(patch.object(Path, 'touch'))

    def test_receipt_becomes_readable_without_another_request(self):
        with patch.object(Path, 'read_bytes', side_effect=[PermissionError(), json.dumps(self.receipt).encode()]):
            self.assertEqual(self.msi('remove'), self.receipt)
        self.sleep.assert_called_once_with(.1)
        self.request.assert_not_called()

    def test_persistent_denial_fails_at_the_deadline(self):
        with patch.object(Path, 'read_bytes', side_effect=PermissionError()), \
                patch('time.monotonic', side_effect=[10, 10, 10, 15]), self.assertRaises(PermissionError):
            self.msi('remove')
        self.sleep.assert_called_once_with(.1)
        self.request.assert_not_called()

    def test_invalid_receipt_is_not_retried(self):
        with patch.object(Path, 'read_bytes', return_value=b'{'), self.assertRaises(json.JSONDecodeError):
            self.msi('remove')
        self.sleep.assert_not_called()
        self.request.assert_not_called()


class LocalReservation(unittest.TestCase):
    """Only simulate the worker protocol and real file moves, without launching a binary."""
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.dict(os.environ, LOCALAPPDATA=str(root)):
            self.module = runpy.run_path(str(Path(__file__).with_name('repeat_import.py')))
        self.verify = runpy.run_path(str(Path(__file__).with_name('verify_fresh_handover.py')))['verify_local_reservation']
        self.registry = self.module['REGISTRY']
        self.first, self.second = root/'first', root/'second'
        for folder in (self.registry/'pending-v1', self.first, self.second/'active',
                       self.module['MEDIA'], self.module['SOURCE']):
            folder.mkdir(parents=True)
        self.worker = root/'worker'
        self.worker.write_bytes(b'not executable')
        self.digest = self.module['trial']['digest']
        identity = lambda p: [1]*8 + list(p.stat().st_ino.to_bytes(16, 'big'))
        self.old = dict(version=1, source=str(self.module['SOURCE']),
                        destination=str(self.first), destinationId=identity(self.first))
        self.claim = self.module['CLAIM']
        self.claim.write_text(json.dumps(self.old))
        self.token = self.digest(self.claim)
        self.link = self.registry/('successor-' + self.token + '.json')
        self.new = dict(version=1, source=str(self.module['SOURCE']), destination=str(self.second),
                        destinationId=identity(self.second), activeId=identity(self.second/'active'),
                        previousDestination=str(self.first), retainedDestinations=[str(self.first)],
                        previousSelection=self.token)
        self.link.write_text(json.dumps(self.new))
        (self.second/'legacy-import.json').write_bytes(self.link.read_bytes())
        (self.second/'prototype-v1').write_bytes(b'Immich Folder Watch imported profile v1\n')
        (self.registry/'pending-v1'/self.link.name).write_text('index')
        self.choice = dict(path=str(self.second), selection=self.digest(self.link))
        self.original = self.module['inventory'](self.registry)
        self.registry_id = self.registry.stat().st_ino
        self.attempts = []

    def observe(self, worker, *args, refused=False):
        self.assertEqual(worker, self.worker)
        if args == ('select-profile',):
            self.check_restored()
            return self.choice
        connected = self.claim.exists()
        self.assertEqual(set(self.registry.iterdir()), {self.claim, self.link} if connected else {self.link})
        if connected:
            self.assertEqual(self.digest(self.claim), self.token)
        record = json.loads(self.link.read_bytes())
        shadow = Path(record['destination'])
        self.assertNotEqual(shadow, self.second)
        self.assertEqual(self.link.read_bytes(), (shadow/'legacy-import.json').read_bytes())
        self.assertEqual(record['previousSelection'], self.token)
        self.assertEqual(record['activeId'][8:], list((shadow/'active').stat().st_ino.to_bytes(16, 'big')))
        if args == ('select-profile', '--offer-import'):
            self.assertTrue(refused)
            return 'The import registry has disconnected successor records.'
        root = shadow/'pending-successor-v1.json'
        fence = shadow/'active/settings-transactions'
        stage = shadow.parent/'ifw-import-43-315'
        destination = shadow.parent/'immich-folder-watch-imported-3'
        if args[-1] == '--background':
            self.assertTrue(connected and refused)
            self.assertEqual(args, ('--profile', self.first, '--expect-profile', self.token,
                                    'select-profile', '--background'))
            return 'This location is reserved for an earlier import. Launch the desktop normally to open the current copy.'
        self.assertEqual(args[0], '--profile')
        self.assertIn(args[1], (stage/'child', destination/'child'))
        self.assertFalse(destination.exists())
        if not refused:
            self.assertFalse(root.exists() or fence.exists() or stage.exists() or connected)
            self.assertEqual(args[-1], 'select-profile')
            return dict(path=str(args[1]), selection=None)
        self.assertIn(args[-1], ('select-profile', 'describe'))
        if stage.exists():
            self.assertFalse(connected or root.exists() or fence.exists())
            if (stage/'legacy-import.json').exists():
                case = 'receipt'
                self.assertTrue((stage/'prototype-v1').is_file())
                pending = json.loads((stage/'legacy-import.json').read_bytes())
                self.assertEqual(pending['previousSelection'], self.digest(self.link))
                self.assertEqual(pending['destination'], str(destination))
                self.assertEqual(pending['stagingName'], stage.name)
                self.assertEqual(pending['destinationId'][8:], list(stage.stat().st_ino.to_bytes(16, 'big')))
            else:
                case = 'missingReceipt'
                self.assertEqual(set(stage.iterdir()), {stage/'active'})
        else:
            parked = shadow.parent/'offline-copy'
            pending = json.loads((parked/'legacy-import.json').read_bytes())
            if connected:
                self.assertNotEqual(root.read_bytes() == b'{', fence.read_bytes() == b'{')
                case = 'damagedRoot' if root.read_bytes() == b'{' else 'damagedFence'
            else:
                case = {(True, True): 'both', (True, False): 'rootOnly', (False, True): 'fenceOnly'}[
                    (root.exists(), fence.exists())]
            for file in (root, fence):
                if file.exists() and file.read_bytes() != b'{':
                    self.assertEqual(json.loads(file.read_bytes())['successor'], pending)
        self.attempts.append((case, args[1].parent.name, args[-1]))
        if stage.exists() or (connected and args[1].parent == stage):
            return 'Restore the previous import before choosing this directory.'
        return 'This folder belongs to the installed application. Choose a separate prototype profile.'

    def probe(self, observe):
        run = self.module['local_reservation_trial']
        with patch.dict(run.__globals__, selected=observe):
            return run(self.worker, self.link, self.new, self.choice)

    def check_restored(self):
        self.assertEqual(self.registry.stat().st_ino, self.registry_id)
        self.assertEqual(self.module['inventory'](self.registry), self.original)
        self.assertFalse((self.second/'pending-successor-v1.json').exists())
        self.assertFalse((self.second/'active/settings-transactions').exists())

    def test_restore_even_when_the_child_probe_times_out(self):
        def timeout(worker, *args, **kwargs):
            if args[-1] == 'describe':
                raise TimeoutError('simulated worker timeout')
            return self.observe(worker, *args, **kwargs)
        with self.assertRaises(TimeoutError):
            self.probe(timeout)
        self.check_restored()
        self.probe(self.observe)
        self.check_restored()

    def test_restore_if_connected_probe_times_out_or_visible_copy_changes(self):
        def timeout(worker, *args, **kwargs):
            if args[-1] == 'describe' and self.claim.exists():
                raise TimeoutError('damaged record')
            return self.observe(worker, *args, **kwargs)

        def modified(worker, *args, **kwargs):
            result = self.observe(worker, *args, **kwargs)
            if args[-1] == 'describe' and args[1].parent.is_dir():
                args[1].touch()
            return result

        with self.assertRaises(TimeoutError):
            self.probe(timeout)
        self.check_restored()
        with self.assertRaises(AssertionError):
            self.probe(modified)
        self.check_restored()

    def test_native_drive_paths_are_bound_to_the_private_test_area(self):
        trial = self.probe(self.observe)
        local = r'C:\Users\ifw-ui\AppData\Local'
        scratch = local + r'\IFW-QA\portable-import-test\local-reservation-abcd12_3'
        shadow = scratch + r'\second'
        third = scratch + r'\immich-folder-watch-imported-3'
        stage = 'ifw-import-43-315'
        old = dict(self.old, destination=local + r'\immich-folder-watch-imported')
        new = dict(self.new, source=local + r'\Immich Folder Watch', destination=old['destination'] + '-2',
                   previousDestination=old['destination'], retainedDestinations=[old['destination']])
        digest = lambda obj: hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        identity = lambda key: [1]*8 + list(trial[key].to_bytes(16, 'big'))
        orphan = dict(new, destination=shadow, destinationId=identity('rootId'), activeId=identity('activeId'))
        successor = dict(orphan, previousDestination=shadow, destination=third,
                         destinationId=identity('stageId'), activeId=identity('stageActiveId'),
                         sourceGeneration=hashlib.sha256(b'IFW synthetic third generation').hexdigest(),
                         stagingName=stage, retainedDestinations=[old['destination'], shadow], previousSelection=digest(orphan))
        trial.update(shadow=shadow, orphanSha256=digest(orphan), stageSha256=digest(successor),
                     controls=dict(destination=dict(path=third + r'\child', selection=None),
                                   stage=dict(path=scratch + '\\' + stage + r'\child', selection=None)),
                     rootSha256=digest(dict(activeId=identity('activeId'), successor=successor)),
                     fenceSha256=digest(dict(format='ifw-retired-import-v1', successor=successor)))
        repeat = dict(priorClaim=old, newClaim=new, newClaimSha256=digest(new), indexBefore=trial['before']['index'],
                      claimFileBefore=[self.claim.stat().st_ino, self.token], successorFile=[self.link.stat().st_ino, digest(new)])
        self.verify(trial, self.digest(self.worker), repeat)
        trial['shadow'] = shadow.replace('ifw-ui', 'another-user')
        with self.assertRaises(AssertionError):
            self.verify(trial, self.digest(self.worker), repeat)

    def test_all_seven_exclusion_cases_and_both_positive_controls_are_bound(self):
        evidence = self.probe(self.observe)
        cases = ('receipt', 'missingReceipt', 'both', 'rootOnly', 'fenceOnly', 'damagedRoot', 'damagedFence')
        self.assertEqual(self.attempts, [(case, path, verb) for case in cases
                                         for path in ('immich-folder-watch-imported-3', 'ifw-import-43-315')
                                         for verb in ('select-profile', 'describe')])
        self.check_restored()
        repeat = dict(priorClaim=self.old, newClaim=self.new, newClaimSha256=self.digest(self.link),
                      indexBefore=self.module['reservation']['reservation_index'](self.link),
                      claimFileBefore=[self.claim.stat().st_ino, self.token],
                      successorFile=[self.link.stat().st_ino, self.digest(self.link)])
        with patch.dict(self.verify.__globals__, PureWindowsPath=Path):
            self.verify(evidence, self.digest(self.worker), repeat)
            for name in ('rootSha256', 'fenceSha256', 'orphanSha256', 'workerSha256', 'controls',
                         'simulated', 'rootId', 'activeId', 'after', 'offerRefusal', 'connectedRefusal',
                         'stageId', 'stageActiveId', 'stageSha256', 'visibleStage', 'connectedDamage'):
                with self.subTest(field=name), self.assertRaises(AssertionError):
                    self.verify(dict(evidence, **{name: False if name == 'simulated' else ''}), self.digest(self.worker), repeat)
            for key in ('checks', 'visibleStage', 'connectedDamage'):
                for case in evidence[key]:
                    for child in ('stage', 'destination'):
                        changed = deepcopy(evidence)
                        changed[key][case][child]['describe'] = 'another error'
                        with self.subTest(case=case, child=child), self.assertRaises(AssertionError):
                            self.verify(changed, self.digest(self.worker), repeat)


class UnregisteredCopy(unittest.TestCase):
    def test_resume_only_the_original_interrupted_directory(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.dict(os.environ, LOCALAPPDATA=str(root)):
            retain = runpy.run_path(str(Path(__file__).with_name('repeat_import.py')))['retain_interruption']
        stage, held = root / 'stage', root / 'retained'
        receipts = {}

        def saved(key, action):
            if key not in receipts:
                receipts[key] = action()
            return receipts[key]

        with self.assertRaises(TimeoutError):
            retain(stage, held, saved, lambda: self.fail_timeout())
        original = stage.stat().st_ino
        other = root / 'other'
        stage.rename(other)
        stage.mkdir()
        with self.assertRaises(AssertionError):
            retain(stage, held, saved, lambda: self.fail('accepted a replacement'))
        stage.rename(root / 'replacement')
        other.rename(stage)
        result = retain(stage, held, saved, lambda: dict(observed=True))
        self.assertEqual(result, dict(observed=True, retainedId=original))
        self.assertEqual(result, retain(stage, held, saved, lambda: self.fail('replayed a completed phase')))
        (held / 'late').touch()
        with self.assertRaises(AssertionError):
            retain(stage, held, saved, lambda: self.fail('replayed after modification'))

    @staticmethod
    def fail_timeout():
        raise TimeoutError('UI Automation')

    def test_require_the_interrupted_directory_and_no_activation_in_both_languages(self):
        verify = runpy.run_path(str(Path(__file__).with_name('verify_fresh_handover.py')))['verify_unregistered_copy']
        destination = r'C:\User\Test\Local\new profile'
        ui = dict(stage=r'C:\User\Test\Local\ifw-import-42-314', exit=0, watcherCount=0,
                  startupLinks=[], mode='unregistered', hwnd=89)
        observation = dict(ui=ui, posted=[], retainedId=902)
        for reason, advice in [('An unregistered copy interrupted the profile switch.', 'Keep the copy.'),
                               ('Eine noch nicht registrierte Kopie blockiert den Profilwechsel.',
                                'Bewahren Sie die Kopie auf.')]:
            ui.update(reason=reason, advice=advice)
            verify(observation, destination)
            verify(dict(observation, ui=dict(ui, stage='\\\\?\\' + ui['stage'])), destination)
            for change in (dict(stage=destination), dict(watcherCount=1), dict(exit=1), dict(mode='cancel'),
                           dict(advice=''), dict(reason=''), dict(startupLinks=['new.lnk'])):
                with self.subTest(change=change), self.assertRaises(AssertionError):
                    verify(dict(observation, ui=dict(ui, **change)), destination)
            for change in (dict(retainedId=0), dict(retainedId=True), dict(posted=['unexpected'])):
                with self.subTest(change=change), self.assertRaises(AssertionError):
                    verify(dict(observation, **change), destination)


class DonorAccess(unittest.TestCase):
    def setUp(self):
        area = self.enterContext(tempfile.TemporaryDirectory())
        with patch.dict(os.environ, LOCALAPPDATA=area):
            self.guided = runpy.run_path(str(Path(__file__).with_name('guided_import.py')))
        self.details = dict(ntfsId=1, createdNs=100, modifiedNs=200, attributes=32, size=1, sha256='a'*64)
        self.access = dict(before=dict(Read=0, Write=0), monitoring=dict(Read=32, Write=32),
                           beforeQuit=dict(Read=32, Write=32), released=dict(Read=0, Write=0))

    def test_require_the_precise_sharing_violation_across_monitoring_and_release(self):
        verify = self.guided['verify_donor']
        original = dict(donorAccess=self.access, donorBefore=self.details, donorAfter=self.details)
        verify(original)
        for phase in self.access:
            for mode in ('Read', 'Write'):
                for code in (5, 0 if self.access[phase][mode] else 32):
                    with self.subTest(phase=phase, mode=mode, code=code), self.assertRaises(RuntimeError):
                        changed = deepcopy(original)
                        changed['donorAccess'][phase][mode] = code
                        verify(changed)
        for key in self.details:
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                verify(dict(original, donorAfter=dict(self.details, **{key: 0})))

    def test_observe_on_first_launch_and_restart_and_leave_earlier_controls_optional(self):
        observe = self.guided['observe']
        for case, enabled in (('confirm', True), ('reopen', True), ('reject', False), ('confirm', False)):
            with self.subTest(case=case, enabled=enabled), patch.object(subprocess, 'run') as command, \
                    patch.dict(observe.__globals__, donor_snapshot=lambda: self.details):
                command.return_value.returncode = 0
                command.return_value.stdout = json.dumps(dict(donorAccess=self.access) if enabled else {})
                result = observe(case, Path('synthetic.exe'), 'time', check_donor=enabled)
                self.assertEqual('donorBefore' in result, enabled)
                self.assertEqual(command.call_args.kwargs['env']['IFW_GUIDED_CHECK_DONOR'], '1' if enabled else '0')
                line = subprocess.list2cmdline(command.call_args.args[0])
                self.assertLess(len(line.encode('utf-16-le')) // 2, 32767)
                self.assertIn('[IO.File]::ReadAllText($path)', line)
                self.assertIn('[IO.FileMode]::Open,[IO.FileAccess]::Write,[IO.FileShare]::Read', line)


if __name__ == '__main__':
    unittest.main()
