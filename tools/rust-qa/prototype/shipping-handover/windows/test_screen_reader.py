"""Portable NVDA host verification. No guest, editor or reader is started."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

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
                                    configBefore=config, configAfter=config, configFileId=pid, readerActive=True,
                                    providers={'Text':'three-masks', 'Value':'refused'}, revealChecked=False,
                                    quitExit=0, speech=probe.events[mark:]))
    report['utterances'] = probe.utterances
    return inputs, dict(session=2), report


class Reader(unittest.TestCase):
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
