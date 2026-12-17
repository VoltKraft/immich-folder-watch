"""Replay a private Windows pending scan without starting an editor or guest."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
PENDING = runpy.run_path(str(HERE/'pending_scan.py'))
LANGUAGE = runpy.run_path(str(HERE/'test_build_language.py'))


def fixture():
    editor = dict(editorPid=205, window=410, editor=r'C:\ifw-ui\app\immich-folder-watch.exe',
                  session=2, workerCount=0)
    english = dict(errorHeading='Sync error', reason=PENDING['EN'], heading='Last scan', summary=PENDING['PENDING'])
    german = dict(errorHeading='Synchronisationsfehler', reason=PENDING['DE'],
                  heading='Letzter Durchlauf', summary=PENDING['GERMAN'])
    popup = dict(pid=77, hwnd=203, surface='visible Shell accessibility element')
    states = ['Collapsed', 'Expanded', 'Collapsed', 'Expanded']
    phases = dict(prepare=dict(editor, summary=PENDING['EMPTY'], watcherPid=300),
                  pending=dict(editor, overview=english, popup=dict(popup, message=PENDING['WARNING'])),
                  languages=dict(editor, german=german, englishAgain=english.copy(), reloadedWhilePaused=True,
                                 toGerman=states, toEnglish=states.copy()),
                  retry=dict(editor, summary=PENDING['UPLOADED'], popup=dict(popup, message=PENDING['COMPLETE'])))
    return dict(phases=phases, shown=dict(prepare=0, pending=1, languages=1, retry=2, quit=2),
                before=dict(master='Off', dnd='On'), switches=dict(master='On', dnd='Off'),
                restored=dict(master='Off', dnd='On'), quitExit=0, unchangedHistory=True,
                unchangedConfigSha256='1'*64, configFileId=30, uploadHashes=['a'*64], uploadsBeforeRetry=0,
                originalSha256='a'*64, row=['still-writing.jpg', 'a'*64, 800, 0, 0],
                initialBytes=20, size=800, fileId=225, clock='2026-12-13T16:00:00Z')


class PendingScan(unittest.TestCase):
    def test_receipt_requires_the_visible_owner_and_counts_only_known_callbacks(self):
        _, _, login, _ = LANGUAGE['fixture']()
        report = fixture()
        popup = report['phases']['pending']['popup']
        popup.update(initialOwners=[55], observedOwners=[55, 77], sweeps=2)
        PENDING['verify'](report, login)
        for field, value in [('observedOwners', [55]), ('sweeps', 0), ('initialOwners', [-1])]:
            bad = deepcopy(report)
            bad['phases']['pending']['popup'][field] = value
            with self.assertRaises(AssertionError):
                PENDING['verify'](bad, login)
        with tempfile.TemporaryDirectory() as name:
            log = Path(name)/'stderr'
            log.write_text('Explorer notification: shown\n'*2 + 'other output\n'
                           'Explorer notification: hidden\nExplorer notification: timed out\n'
                           'Explorer did not accept a desktop notification.\n', encoding='utf-8')
            self.assertEqual(PENDING['notification_counts'](log),
                             {'shown': 2, 'hidden': 1, 'timed out': 1, 'rejected': 1})

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH to check Shell discovery')
    def test_shell_host_appears_after_the_first_sweep_in_the_same_session(self):
        source = (HERE/'pending_scan.ps1').read_text('utf-8')
        functions = source[source.index('function Get-ScanShellOwners'):source.index("$ErrorActionPreference='Stop'")]
        check = r"""
        $ErrorActionPreference='Stop'
        Add-Type -TypeDefinition @'
        public class ProductTray {
            public struct Pt {}
            public static bool GetCursorPos(ref Pt p) { return true; }
            public static void Restore(Pt p) {}
        }
        public class NoticeSurface {
            public static int[] Visible(int[] owners) { return owners; }
        }
'@
        $owners=@(55)
        $app=[pscustomobject]@{SessionId=2}
        $script:count=0
        function Get-Process {
            $script:count++
            [pscustomobject]@{Id=55;SessionId=2}
            [pscustomobject]@{Id=88;SessionId=3}
            if($script:count -gt 1){[pscustomobject]@{Id=77;SessionId=2}}
        }
        function Find-Popup($surfaces){
            if($surfaces -contains 88){throw 'Accepted another session'}
            if($surfaces -contains 77){return @{pid=77;message=$expect;hwnd=203;surface='test'}}
            if($script:count -ge 2){throw 'Shell process inventory did not refresh'}
        }
        . ([scriptblock]::Create([Console]::In.ReadToEnd()))
        $r=Wait-ScanPopup 'expected text'
        if($r.sweeps -ne 2 -or $r.message -cne 'expected text' -or
           $r.initialOwners -contains 77 -or $r.observedOwners -notcontains 77){throw 'Wrong popup'}
        """
        run = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                             input=functions, capture_output=True, timeout=20, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_only_standalone_language_trial_requires_the_extra_observer(self):
        verify = LANGUAGE['language']['verify']
        report, *metadata = LANGUAGE['fixture']()
        verify(report, *metadata)
        with self.assertRaises(KeyError):
            verify(report, *metadata, pending_scan=True)
        report['pendingScan'] = fixture()
        verify(report, *metadata, pending_scan=True)
        stage = runpy.run_path(str(QA.parent/'windows-local/desktop-connection/three_folder_disc.py'))['language_observer']
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            old = stage(QA, path/'portable')
            new = stage(QA, path/'standalone', pending_scan=True)
            self.assertEqual({key:new[key] for key in old}, old)
            self.assertEqual({Path(key).name for key in new.keys() - old.keys()}, {
                'pending_scan.py', 'pending_scan.ps1', 'windows_tray.py', 'notification_settings.ps1',
                'notification_surface.ps1', 'worker_flow.py'})
            for key, digest in new.items():
                self.assertEqual(sha256((path/'standalone'/key).read_bytes()).hexdigest(), digest)

    def test_requires_the_same_window_error_and_counts_and_two_visible_banners(self):
        _, _, login, _ = LANGUAGE['fixture']()
        report = fixture()
        for path, value in [
                ('phases.prepare.watcherPid', 0), ('phases.languages.editorPid', 206),
                ('phases.languages.toGerman', ['Collapsed', 'Expanded']),
                ('phases.languages.toEnglish', ['Collapsed', 'Expanded'] * 3),
                ('phases.languages.window', 100), ('phases.pending.workerCount', 1),
                ('phases.pending.overview.heading', 'Letzter Durchlauf'),
                ('phases.languages.german.errorHeading', 'Sync error'),
                ('phases.languages.german.reason', PENDING['EN']),
                ('phases.languages.german.summary', PENDING['PENDING']),
                ('phases.languages.englishAgain.reason', PENDING['DE']),
                ('phases.languages.reloadedWhilePaused', False), ('phases.retry.summary', PENDING['PENDING']),
                ('phases.pending.popup.message', PENDING['COMPLETE']),
                ('phases.retry.popup.surface', 'timed out'), ('shown.pending', 2), ('shown.languages', 2),
                ('shown.retry', 1), ('shown.quit', 3), ('quitExit', 1), ('unchangedHistory', False),
                ('uploadsBeforeRetry', 1), ('uploadHashes', ['a'*64]*2), ('restored.master', 'On'),
                ('row', ['still-writing.jpg','b'*64,800,0,0]), ('size', 20), ('clock', '')]:
            bad = deepcopy(report)
            target = bad
            *fields, key = path.split('.')
            for field in fields:
                target = target[field]
            target[key] = value
            with self.subTest(path=path), self.assertRaises(AssertionError):
                PENDING['verify'](bad, login)

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH to check UIA label parsing')
    def test_same_visible_overview_before_log_in_both_languages(self):
        script = (HERE/'pending_scan.ps1').read_text('utf-8')
        controls = (HERE/'launch_controls.ps1').read_text('ascii')
        complete = '\n'.join([runpy.run_path(str(QA/'windows_editor.py'))['EDITOR_INPUT'],
                              runpy.run_path(str(QA/'windows_tray.py'))['TRAY_NATIVE'], controls,
                              (HERE/'settings_controls.ps1').read_text('ascii'),
                              (HERE/'notification_surface.ps1').read_text('ascii'), script])
        check = r"""
        $ErrorActionPreference='Stop'
        $inputData=[Console]::In.ReadToEnd() | ConvertFrom-Json
        $tokens=$null;$errors=$null
        $null=[Management.Automation.Language.Parser]::ParseInput($inputData.full,[ref]$tokens,[ref]$errors)
        if($errors){throw ($errors.Message -join ', ')}
        . ([scriptblock]::Create($inputData.helpers))
        foreach($de in @($false,$true)){
            $target=if($de){$inputData.de}else{$inputData.en}
            $wrong=if($de){$inputData.en}else{$inputData.de}
            $labels=@('Overview',$target.errorHeading,$target.reason,'clock',$target.heading,$target.summary,'Activity log')
            $row=Read-PausedScan $labels $de
            if($row.summary -cne $target.summary -or $row.reason -cne $target.reason){throw 'Missing correct diagnosis'}
            foreach($test in @(
                @(1,$wrong.errorHeading),@(2,$wrong.reason),@(3,'Activity log'),@(3,'Aktivitätsprotokoll'),
                @(4,$wrong.heading),@(5,$wrong.summary),@(5,'1 pending'),@(5,($target.summary -replace '1 ', '2 ')))){
                $copy=$labels.Clone()
                $copy[$test[0]]=$test[1]
                if(Read-PausedScan ($copy+$labels) $de){throw "Accepted stale or mixed labels $test"}
            }
        }
        """
        stages = fixture()['phases']
        data = dict(full=complete, helpers=controls+'\n'+script.split('function Wait-PausedScan')[0],
                    en=stages['pending']['overview'], de=stages['languages']['german'])
        run = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                             input=json.dumps(data), capture_output=True, timeout=20, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)


if __name__ == '__main__':
    unittest.main()
