"""Check the portable handover evidence and Windows command size on the host."""
from copy import deepcopy
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch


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
