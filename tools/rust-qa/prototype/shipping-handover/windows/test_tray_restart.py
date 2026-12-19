"""Replay the private product's minimized Close, Restart and pending Quit evidence."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import unittest


trial = runpy.run_path(str(Path(__file__).with_name('tray_restart.py')))
verify = trial['verify']


def receipt():
    package = dict(sourceRevision='a'*40, standardUser=True, architecture='AMD64',
                   sha256={'immich-folder-watch.exe': 'b'*64, 'immich-folder-watch-worker.exe': 'c'*64},
                   checkReleases=['PATCH'])
    close = dict(hwnd=1000, reopenedHwnd=1000, pid=40, message='WM_CLOSE', menuLabel='Open GUI',
                 minimizedAtClose=True, hiddenDuringUpload=True, restored=True, foreground=True,
                 keyboardFocus=True, draftBefore='edited', draftAfter='edited',
                 hiddenWatcher=45, reopenedWatcher=45, checker=47)
    ui = dict(editorPid=40, explorerPid=20, sessionId=1, initialWatcher=45, replacementWatcher=48,
              checker=47, menuLabel='Restart', restartClicks=2, draft='edited', savedCheckStillRunning=True,
              pausedAfterCheck=True, minimizedClose=close, quitExit=0)
    pending = dict(**deepcopy(package), yamlSha256='d'*64, assignments=[], mappings=[], uploadedSha256=[],
                   watchStarts=1, watchStops=1, ui=dict(editorPid=88, explorerPid=20, sessionId=1, watcher=101,
                       checker=102, watcherStoppedBeforeRelease=True, watcherExit=0, editorWaiting=True,
                       checkerWaiting=True, checkerExit=0, quitExit=0))
    return dict(**package, trayVersion=2, ui=ui, yamlSha256='e'*64, pendingQuit=pending,
                watchStarts=2, watchStops=2, mappings=[['next.jpg', 'after-restart-id'], ['sample.jpg', 'synthetic-photo-id']],
                assignments=[['/api/albums/saved-id/assets', [i]] for i in ('synthetic-photo-id', 'after-restart-id')],
                uploadedSha256=[hashlib.sha256(trial[k]).hexdigest() for k in ('PHOTO', 'SECOND_PHOTO')])


class TrayRestart(unittest.TestCase):
    def test_only_explicit_historical_replay_can_omit_new_phases(self):
        data = receipt()
        verify(data)
        with self.assertRaises(ValueError):
            verify(data, version=1)
        del data['trayVersion'], data['ui']['minimizedClose'], data['pendingQuit'], data['checkReleases']
        verify(data, version=1)
        for kwargs in ({}, {'version': 3}, {'version': True}):
            with self.assertRaises(ValueError):
                verify(data, **kwargs)
        data['ui']['restartClicks'] = 1
        with self.assertRaises(ValueError):
            verify(data, version=1)

    def test_rejects_replaced_window_watcher_checker_or_draft(self):
        for key, invalid in [('hwnd', 0), ('reopenedHwnd', 1001), ('pid', 100), ('message', 'WM_QUIT'),
                             ('menuLabel', 'Restart'), ('hiddenWatcher', 43), ('reopenedWatcher', 48),
                             ('checker', 49), ('minimizedAtClose', False), ('hiddenDuringUpload', False),
                             ('restored', False), ('foreground', False), ('keyboardFocus', 1),
                             ('draftBefore', 'Saved'), ('draftAfter', 'saved')]:
            data = receipt()
            data['ui']['minimizedClose'][key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(data)

    def test_rejects_incomplete_shutdown_or_another_desktop(self):
        for key, invalid in [('editorPid', 40), ('explorerPid', 21), ('sessionId', 2), ('watcher', 102),
                             ('checker', 0), ('watcherStoppedBeforeRelease', False), ('watcherExit', 1),
                             ('checkerWaiting', False), ('editorWaiting', False), ('quitExit', 259),
                             ('checkerExit', 1), ('checkerExit', False)]:
            data = receipt()
            data['pendingQuit']['ui'][key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(data)

    def test_rejects_unpaired_payloads_profile_reuse_and_unexpected_work(self):
        for key, invalid in [('standardUser', False), ('sourceRevision', 'b'*40), ('sha256', {}),
                             ('architecture', 'ARM64'), ('yamlSha256', 'e'*64), ('checkReleases', []),
                             ('mappings', [['unexpected']]), ('assignments', [[]]), ('uploadedSha256', ['b'*64]),
                             ('watchStarts', 2), ('watchStops', 0)]:
            data = receipt()
            data['pendingQuit'][key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(data)

    def test_keeps_original_restart_transfer_and_stop_checks(self):
        for key, invalid in [('watchStarts', 3), ('watchStops', 1), ('mappings', []), ('assignments', []),
                             ('uploadedSha256', []), ('checkReleases', ['PATCH']*2)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(dict(receipt(), **{key: invalid}))
        for key, invalid in [('savedCheckStillRunning', False), ('pausedAfterCheck', False), ('restartClicks', 1),
                             ('replacementWatcher', 45), ('quitExit', 1), ('draft', 'other')]:
            data = receipt()
            data['ui'][key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(data)

    @unittest.skipUnless(os.environ.get('IFW_TRAY_V1'), 'Set IFW_TRAY_V1 for a local archived receipt')
    def test_archived_restart_only(self):
        data = json.loads(Path(os.environ['IFW_TRAY_V1']).read_bytes())
        verify(data, version=1)
        with self.assertRaises(ValueError):
            verify(data)

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local PowerShell parser')
    def test_composed_powershell(self):
        parsed = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command',
                                 '$tokens=$null;$errors=$null;'
                                 '$null=[Management.Automation.Language.Parser]::ParseInput('
                                 '[Console]::In.ReadToEnd(),[ref]$tokens,[ref]$errors);'
                                 'if($errors){$errors|ForEach-Object {$_.Message};exit 1}'],
                                input=trial['observer_script'](), capture_output=True, timeout=15, encoding='utf-8')
        self.assertEqual(parsed.returncode, 0, parsed.stdout+parsed.stderr)


if __name__ == '__main__':
    unittest.main()
