"""Portable NVDA host verification. No guest, editor or reader is started."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path, PureWindowsPath
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

reader = runpy.run_path(str(Path(__file__).with_name('screen_reader.py')))
HEADER = 'IO - speech.speech.speak (17:03:40.183) - MainThread (3480):'
LABELS = {'en': ('Immich API URL', 'API key', 'Show API key'),
          'de': ('Immich-API-Adresse', 'API-Schlüssel', 'API-Schlüssel anzeigen')}


def say(probe, text):
    probe.line(HEADER)
    probe.line(f"Speaking ['{text}']")


def fixture():
    pair = {'immich-folder-watch.exe': 'a'*64, 'immich-folder-watch-worker.exe': 'b'*64}
    files = {'app/'+name: value for name, value in pair.items()}
    files[reader['ASSET']] = reader['DIGEST']
    files[reader['TEMPLATE']] = reader['digest'](reader['ROOT']/reader['TEMPLATE'])
    inputs = dict(revision='c'*40, trial='screen-reader', files=files)
    report = dict(architecture='AMD64', sourceRevision='c'*40, sha256=dict(pair), standardUser=True,
                  session=2, nvda='2026.3.1', installerSha256=reader['DIGEST'], synth='espeak',
                  initialized=True, profileRemoved=True, readerShutdown='owned reader window quit',
                  portableSha256='d'*64, logSha256='e'*64, readerPid=825, cases=[])
    probe = reader['Speech']()
    for pid, (language, (url, key, show)) in enumerate(LABELS.items(), 900):
        focus = []
        mark = len(probe.events)
        for label, role, action in [(url, 'Edit', 'Focus'), (key, 'Edit', 'Tab'), (show, 'CheckBox', 'Tab')]:
            focus.append(dict(name=label, role='ControlType.'+role, action=action,
                              focused=True, pid=pid, masked=label == key))
        for step, text in zip(reader['STEPS'], (url+' edit', key+' protected', 'star', '*', '•', show+' check box'), strict=True):
            probe.arm(language, step)
            say(probe, 'ordinary unrelated speech')
            say(probe, text)
        config = sha256(reader['settings'](language)).hexdigest()
        report['cases'].append(dict(session=2, language=language, readerPid=825, editorPid=pid, focus=focus,
                                    selection='initial' if language == 'en' else 'page-click',
                                    configBefore=config, configAfter=config, configFileId=pid, readerActive=True,
                                    providers={'Text':'three-masks', 'Value':'refused'}, revealChecked=False,
                                    quitExit=0, speech=probe.events[mark:]))
    report['utterances'] = probe.utterances
    return inputs, dict(session=2), report


class Reader(unittest.TestCase):
    def test_only_the_self_extractor_uses_the_disposable_unpack_directory(self):
        with tempfile.TemporaryDirectory() as guest:
            with tempfile.TemporaryDirectory(dir=guest, prefix='speech-') as name:
                profile = Path(name)
                program = reader['reader_program'](profile)
                common = dict(cwd=profile, env=dict(TEMP=name, TMP=name, APPDATA=name))
                options = reader['installer_options'](program, common)
                unpack = Path(guest)/'nvda-program'/'unpack'
                self.assertEqual(options, dict(cwd=profile, env=dict(
                    TEMP=str(unpack), TMP=str(unpack), APPDATA=name)))
                self.assertEqual(common['env'], dict(TEMP=name, TMP=name, APPDATA=name))
                (unpack/'IAccessible2proxy.dll').write_bytes(b'fixture')
                with self.assertRaises(FileExistsError):
                    reader['installer_options'](program, common)
            self.assertFalse(profile.exists())
            self.assertTrue((unpack/'IAccessible2proxy.dll').is_file())

    def test_program_is_outside_profile_and_never_reused(self):
        with tempfile.TemporaryDirectory() as guest:
            with tempfile.TemporaryDirectory(dir=guest, prefix='speech-') as name:
                profile = Path(name)
                program = reader['reader_program'](profile)
                self.assertEqual(program, Path(guest)/'nvda-program'/'portable')
                self.assertFalse(program.exists())
                program.mkdir()
                (program/'proxy.dll').write_bytes(b'fixture')
                (profile/'speech.log').touch()
            self.assertFalse(profile.exists())
            self.assertTrue((program/'proxy.dll').is_file())
            with self.assertRaises(FileExistsError):
                reader['reader_program'](Path(guest)/'speech-another')

    def test_require_armed_real_nvda_output_not_ui_or_stale_log_text(self):
        probe = reader['Speech']()
        say(probe, 'Immich API URL')
        probe.arm('en', 'address')
        probe.line('IO - keyboardHandler.internal_keyDownEvent (17:03:40.183):')
        probe.line("Speaking ['Immich API URL']")
        say(probe, 'API key')
        self.assertEqual(probe.events, [])
        say(probe, 'Immich API URL edit')
        self.assertEqual(probe.events, [dict(step='address', heard='Immich API URL', utterance=3)])
        probe.arm('de', 'password')
        say(probe, 'API-Schlüssel anzeigen')
        self.assertIsNotNone(probe.armed)

    def test_partial_log_events_and_synth(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'log'
            probe = reader['Speech']()
            tail = reader['READER']['LogTail'](path, probe)
            probe.arm('de', 'password')
            path.write_bytes(('Loaded synthDriver oneCore\r\nNVDA initialized\r\n'+HEADER+
                              "\r\nSpeaking ['API-Schl").encode())
            tail.read()
            self.assertTrue(tail.initialized)
            self.assertEqual(tail.synth, 'oneCore')
            self.assertFalse(probe.events)
            with path.open('ab') as stream:
                stream.write("üssel']\r\n".encode())
            tail.read()
            tail.read()
            self.assertEqual(probe.events, [dict(step='password', heard='API-Schlüssel', utterance=1)])

    def test_reject_clear_mixed_and_duplicate_echoes(self):
        for text in ('x', 'selected Y', 'x y z', 'xyz', "star', 'z", "star', '*", '\ufffd'):
            probe = reader['Speech']()
            probe.arm('en', 'password')
            say(probe, 'API key')
            probe.arm('en', 'mask-1')
            with self.assertRaises(ValueError):
                say(probe, text)
        probe = reader['Speech']()
        probe.arm('en', 'password')
        say(probe, 'API key')
        probe.arm('en', 'mask-1')
        say(probe, '*')
        with self.assertRaises(ValueError):
            say(probe, '*')
        probe.arm('en', 'reveal')
        say(probe, 'Show API key')
        with self.assertRaises(ValueError):
            say(probe, 'x')

    def test_driver_error_exports_only_a_safe_failure_location(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path/'failure').write_text('RuntimeException:235')
            self.assertIn('RuntimeException:235', str(reader['driver_error'](path, 'address')))
            (path/'failure').write_text('Unexpected field text')
            self.assertNotIn('Unexpected', str(reader['driver_error'](path, 'address')))

    def test_driver_progress_distinguishes_preflight_and_speech_without_raw_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'en'
            path.mkdir()
            driver, nvda = Mock(), Mock()
            driver.poll.return_value = 1
            nvda.poll.return_value = None
            probe = reader['Speech']()
            (path/'failure').write_text('RuntimeException:235')
            (path/'stage').write_text('reader-image')
            def error():
                return str(reader['driver_error'](path, 'address', driver, nvda, probe))
            self.assertIn('stage=reader-image, RuntimeException:235, driver=1, reader=running, cue=none', error())
            (path/'stage').write_text('speech')
            (path/'address.ready').touch()
            (path/'address.go').touch()
            probe.arm('en', 'address')
            say(probe, 'Unrelated')
            self.assertIn('cue=go, armed=True, utterances=1, matched=0', error())
            (path/'failure').write_text('UntrustedText:95')
            (path/'stage').write_text('UntrustedText')
            self.assertNotIn('UntrustedText', error())
            self.assertNotIn('Unrelated', error())
            (path/'failure').write_bytes(b'\xff')
            self.assertIn('no UI diagnostic', error())
            (path/'stage').write_text('page-aim')
            (path/'window').write_text('visible/sibling')
            self.assertIn('stage=page-aim', error())
            self.assertIn('window/foreground=visible/sibling', error())
            for value in ('editor/other', 'visible/PrivateTitle', 'visible/editor\nPrivateTitle'):
                (path/'window').write_text(value)
                self.assertNotIn('window/foreground=', error())
                self.assertNotIn('PrivateTitle', error())

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local parser')
    def test_select_only_the_verified_connection_button_before_speech(self):
        # Exercise only the setup functions, with inert UIA, cursor and window stand-ins.
        check = r"""
        $ErrorActionPreference='Stop'
        class NativeEditor {
            static [bool]$front
            static [bool]$restored
            static [bool]Foreground($id,$h){return [NativeEditor]::front}
            static [bool]GetCursorPos([ref]$pt){return $true}
            static [void]Restore($pt){[NativeEditor]::restored=$true}
        }
        class ReaderPointer {
            static [int]$clicks
            static [string]$scenario
            static [bool]Aim($id,$h,$x,$y){return [ReaderPointer]::scenario -ne 'covered'}
            static [bool]Click($id,$h,$x,$y){
                if($id -ne 2 -or $h -ne 9 -or $x -ne 30 -or $y -ne 18){throw 'Wrong target'}
                [ReaderPointer]::clicks++
                [NativeEditor]::front=$true
                return $true
            }
        }
        $tokens=$null;$errors=$null
        $tree=[Management.Automation.Language.Parser]::ParseInput([Console]::In.ReadToEnd(),[ref]$tokens,[ref]$errors)
        if($errors){exit 2}
        foreach($function in $tree.FindAll({param($n)
            $n -is [Management.Automation.Language.FunctionDefinitionAst] -and
            $n.Name -in 'Read-PagePoint','Select-ReaderWindow'
        },$true)){. ([scriptblock]::Create($function.Extent.Text))}
        function Set-ReaderStage($name){$script:stage=$name}
        function Test-IdlePointer {return $true}
        function New-Object($name){return @{}}
        function Start-Sleep([int]$Milliseconds){}
        function Find-Control($name,$kind){
            $script:reads++
            $box=@{Left=10;Top=10;Width=40;Height=16}
            $s=@{Name=$page;ProcessId=2;ControlType=@{ProgrammaticName='ControlType.Button'}
                 IsOffscreen=$false;IsEnabled=$true;BoundingRectangle=$box}
            if($reads -eq 2){
                switch([ReaderPointer]::scenario){
                    moved {$box.Left++}
                    sibling {$s.ProcessId=3}
                    hidden {$s.IsOffscreen=$true}
                    renamed {$s.Name='Other'}
                }
            }
            return @{Current=$s}
        }
        $page='Verbindung';$prior=[IntPtr]1;$hwnd=[IntPtr]9
        $app=[pscustomobject]@{Id=2;MainWindowHandle=$hwnd;HasExited=$false}
        $app|Add-Member ScriptMethod Refresh {}
        $reader=@{HasExited=$false}
        [NativeEditor]::front=$true
        if((Select-ReaderWindow) -cne 'initial' -or [ReaderPointer]::clicks){exit 3}
        [NativeEditor]::front=$false
        foreach($scenario in 'covered','moved','sibling','hidden','renamed'){
            [ReaderPointer]::scenario=$scenario
            $reads=0;[NativeEditor]::restored=$false
            try {Select-ReaderWindow;exit 4}catch{}
            if([ReaderPointer]::clicks -or -not [NativeEditor]::restored){exit 5}
        }
        [ReaderPointer]::scenario='normal'
        $reads=0;[NativeEditor]::restored=$false
        if((Select-ReaderWindow) -cne 'page-click' -or [ReaderPointer]::clicks -ne 1 -or
            $reads -ne 2 -or $stage -ne 'foreground' -or -not [NativeEditor]::restored){exit 6}
        """
        result = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                                input=reader['observer_script'](), capture_output=True, timeout=15, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local parser')
    def test_reader_path_guard_uses_python_staging_location_and_same_session(self):
        # Execute just the preflight function on inert process properties.
        with tempfile.TemporaryDirectory() as guest:
            target = reader['reader_program'](Path(guest)/'speech-test')/'nvda.exe'
            image = PureWindowsPath('C:/ifw-ui')/target.relative_to(guest)
        check = r"""
        $ErrorActionPreference='Stop'
        $tokens=$null;$errors=$null
        $tree=[Management.Automation.Language.Parser]::ParseInput([Console]::In.ReadToEnd(),[ref]$tokens,[ref]$errors)
        if($errors){exit 2}
        $function=$tree.Find({param($n)
            $n -is [Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Assert-Reader'
        },$true)
        if(-not $function){exit 3}
        . ([scriptblock]::Create($function.Extent.Text))
        function Set-ReaderStage([string]$name){$script:stage=$name}
        $owned=@{Path=$env:IFW_TEST_IMAGE;SessionId=4;HasExited=$false}
        Assert-Reader $owned 4
        if($stage -ne 'reader-session'){exit 4}
        foreach($row in @(
          @{Path='C:\ifw-ui\speech-test\portable\nvda.exe';SessionId=4;HasExited=$false},
          @{Path='C:\other\nvda-program\portable\nvda.exe';SessionId=4;HasExited=$false},
          @{Path=$owned.Path;SessionId=4;HasExited=$true},
          @{Path=$owned.Path;SessionId=5;HasExited=$false})){
            $stage=$null
            try{Assert-Reader $row 4;exit 5}catch{
                if($stage -ne $(if($row.SessionId -eq 5){'reader-session'}else{'reader-image'})){exit 6}
            }
        }
        """
        result = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                                input=reader['observer_script'](), capture_output=True, timeout=15, encoding='utf-8',
                                env=dict(os.environ, IFW_TEST_IMAGE=str(image)))
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)

    def test_exact_receipt_language_identity_masking_and_discard(self):
        inputs, desktop, report = fixture()
        verify = reader['verify']
        verify(inputs, desktop, report)
        for field, value in [('readerShutdown', 'owned child terminated'), ('synth', 'silence'),
                             ('initialized', False), ('profileRemoved', False), ('installerSha256', 'a'*64),
                             ('standardUser', False), ('session', 1), ('cases', report['cases'][:1]),
                             ('utterances', 2), ('sha256', {}), ('sourceRevision', 'f'*40)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(inputs, desktop, dict(report, **{field:value}))
        for path, value in [(('quitExit',), 1), (('language',), 'de'), (('session',), 3),
                            (('selection',), 'unverified'),
                            (('readerPid',), 1), (('readerActive',), False), (('configAfter',), 'a'*64),
                            (('providers','Text'), 'clear'), (('revealChecked',), True),
                            (('focus',1,'masked'), False), (('focus',0,'focused'), False),
                            (('focus',2,'pid'), 1), (('focus',1,'action'), 'Focus'),
                            (('speech',4,'utterance'), 1), (('speech',3,'heard'), 'edit'),
                            (('speech',2,'step'), 'mask-2'), (('speech',), [])]:
            bad = deepcopy(report)
            row = bad['cases'][0]
            for part in path[:-1]:
                row = row[part]
            row[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify(inputs, desktop, bad)

    def test_reject_unverified_or_absent_input(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/reader['ASSET']
            with self.assertRaises(ValueError):
                reader['check_installer'](path)
            path.write_bytes(b'wrong version')
            with self.assertRaises(ValueError):
                reader['check_installer'](path)

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local parser')
    def test_composed_script_parses(self):
        result = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command',
                                 '$tokens=$null;$errors=$null;'
                                 '$null=[Management.Automation.Language.Parser]::ParseInput('
                                 '[Console]::In.ReadToEnd(),[ref]$tokens,[ref]$errors);'
                                 'if($errors){$errors|ForEach-Object {$_.Message};exit 1}'],
                                input=reader['observer_script'](), capture_output=True, timeout=15, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)


if __name__ == '__main__':
    unittest.main()
