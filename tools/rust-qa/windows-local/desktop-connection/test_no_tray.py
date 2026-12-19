"""Use synthetic no-tray receipts only. No desktop API is called on the host."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import clock_notifications as candidate
import install
import no_tray as trial


def example():
    template = (trial.HERE.parents[3]/trial.FIXTURE).read_bytes()
    files = {'app/'+k: v for k, v in candidate.PAIR.items()}
    files['defaults.written.yaml'] = sha256(template).hexdigest()
    inputs = dict(trial=trial.MODE, revision=candidate.REVISION, packageSha256=candidate.PACKAGE, files=files)
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    name = 'IfwQa_' + 'e'*32

    def console(thread):
        return dict(session=2, activeConsoleSession=2, windowStation='WinSta0', stationVisible=True,
                    inputDesktop=thread, threadDesktop=thread, threadReceivesInput=True,
                    inputObjectReceivesInput=True, wts=dict(session=2, connectionState=0, lockFlags=1))

    def frame(iconic):
        return dict(hwnd=123, pid=40, session=2, desktop=name, visible=True, foreground=not iconic,
                    tray=False, iconic=iconic)

    settings = sha256(trial.empty_settings(template)).hexdigest()
    ui = dict(before=console(name), after=console(name), observerPid=34, editorPid=40, peerPid=50,
              first=frame(False), minimized=frame(True), restored=frame(False),
              button='Quit', quit='Quit', exit=0, peerExit=0, launch='--background',
              settingsBefore=settings, settingsAfter=settings, fileBefore=90, fileAfter=90)
    report = dict(standardUser=True, architecture='AMD64', sourceRevision=candidate.REVISION, sha256=candidate.PAIR,
                  packageSha256=candidate.PACKAGE, explorerBefore=11, explorerAfter=11,
                  beforeSwitch=console('Default'), returnedDesktop=console('Default'),
                  created=dict(requested=name, actual=name, supervisorDesktop='Default'),
                  afterSwitch=dict(inputDesktop=name, threadDesktop='Default'), switchToFixture=True,
                  cleanup=dict(switchBack=True, namedClosed=True, originalHandleClosed=True,
                               inputBeforeRestore=name, inputAfterRestore='Default'),
                  workerPid=34, workerExit=0, jobClosed=True, profilesRemoved=True, ui=ui)
    return inputs, desktop, report


class NoTray(unittest.TestCase):
    def test_isolated_staging_and_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            observer = install.product_observer(trial.MODE)
            observer['check_package'](candidate.REVISION, candidate.PACKAGE, candidate.PAIR)
            for key, value in candidate.PAIR.items():
                with self.assertRaises(ValueError):
                    observer['check_package'](candidate.REVISION, candidate.PACKAGE, {**candidate.PAIR, key:'f'*64})
            files = observer['stage'](job)
            self.assertEqual(files, {p.relative_to(job).as_posix(): trial.digest(p)
                                     for p in job.rglob('*') if p.is_file()})
            self.assertIn(b'ifw-desktop-qa', (job/'windows_guest.py').read_bytes())
            self.assertIn(b'not on_console()', (job/'windows_guest.py').read_bytes())
            self.assertIn(b'[sys.executable, "-IB", str(worker)', (job/'tools/rust-qa/windows-desktop/job.py').read_bytes())
            # Check all private helper imports with the embedded interpreter's isolated search path.
            subprocess.run([sys.executable, '-IB', '-c',
                            'import runpy,sys;sys.path.insert(0,"tools/rust-qa/windows-desktop");'
                            'ns=runpy.run_path("tools/rust-qa/windows-desktop/run.py");'
                            'from pathlib import Path;assert ns["ROOT"] == Path.cwd();'
                            'assert all(k in ns for k in ("Desktop","named_input_desktop","run_worker"))'],
                           cwd=job, check=True)

    def test_receipt_requires_fallback_activation_quit_and_restore(self):
        inputs, desktop, report = example()
        install.validate_result(inputs, desktop, report)
        for field, value in [('packageSha256', 'f'*64), ('ui.before.session', 3), ('ui.after.wts.lockFlags', 0),
                             ('ui.first.tray', True), ('ui.restored.tray', True), ('ui.first.visible', False),
                             ('ui.minimized.iconic', False), ('ui.restored.iconic', True), ('ui.restored.hwnd', 456),
                             ('ui.restored.pid', 123), ('ui.restored.foreground', False), ('ui.first.desktop', 'Default'),
                             ('ui.launch', '--autostart'), ('ui.button', ''), ('ui.quit', ''), ('ui.peerExit', 1),
                             ('ui.exit', 1), ('ui.settingsAfter', '0'*64), ('ui.fileAfter', 99), ('explorerAfter', 90),
                             ('profilesRemoved', False), ('cleanup.namedClosed', False), ('cleanup.switchBack', False),
                             ('workerExit', 1), ('jobClosed', False), ('returnedDesktop.inputDesktop', 'Other')]:
            with self.subTest(field=field):
                bad = deepcopy(report)
                row = bad
                *path, key = field.split('.')
                for part in path:
                    row = row[part]
                row[key] = value
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, bad)

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for an offline syntax check')
    def test_powershell_syntax(self):
        subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command',
                        '$t=$null; $e=$null; $null=[Management.Automation.Language.Parser]::ParseFile('
                        '(Resolve-Path no_tray.ps1).Path,[ref]$t,[ref]$e); if($e){throw $e[0]}'],
                       cwd=trial.HERE, check=True)


if __name__ == '__main__':
    unittest.main()
