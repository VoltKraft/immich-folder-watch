"""Rehearse the product IME observer and reject incomplete guest evidence off Windows."""
import copy
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ime = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name('product_ime.py'))))


def receipt():
    revision = 'a'*40
    pair = {ime.GUI: '2'*64, ime.WORKER: '3'*64}
    files = {'app/'+key: value for key, value in pair.items()}
    files['LanguagesAndOptionalFeatures/'+ime.CAB] = ime.CAB_SHA256
    observer = {name: str(i)*64 for i, name in enumerate(ime.INPUTS)}
    files.update(observer)
    inputs = dict(trial='product-ime', revision=revision, packageSha256='8'*64, files=files)
    desktop = dict(user='ifw-ui', session=2, administrator=False, fs='NTFS', label='IFWDesktop')
    ready = dict(sourceRevision=revision, state='ready', originalCapability='NotPresent', finalCapability=None,
                 capability=ime.FEATURE, cabSha256=ime.CAB_SHA256, helperSha256=files['product_ime_capability.ps1'],
                 controllerSession=0, system=True,
                 installedPackages=[ime.CAB[:-4]+'10.0.26100.1'], addNeedsRestart=False, removeNeedsRestart=False)
    ui = dict(session=2, status='passed', phase='reopen', editorStopped=True, field='Immich album',
              preeditSample=dict(value='Albumあ', selection='kana'), cancelSample=dict(value='Album', selection='caret'),
              initialLayout=0x4070407, finalLayout=0x4070407,
              japaneseLayout=0x4110411, immIme=False, enabledTsf=1, originalLanguages=['de-DE'],
              requestedLanguages=['de-DE','ja-JP'], currentLanguages=['de-DE','ja'],
              layoutRestored=True, languageListRestored=True, quitCodes=[0,0],
              windows=[dict(pid=9, hwnd=13), dict(pid=21, hwnd=18)],
              gestures=['end','ime-on','a','escape','a','enter'],
              observations=['Album','Albumあ','Album','Albumあ','Albumあ','Albumあ'])
    result = dict(status='passed', sourceRevision=revision, packageSha256=inputs['packageSha256'],
                  sha256=pair, observer=observer, standardUser=True, architecture='AMD64', ui=ui,
                  profileRemoved=True, savedAlbum='Albumあ', revisions=['b'*64,'c'*64], unexpectedRequests=0,
                  capabilityReady=ready, capabilityRestored=dict(ready, state='restored', finalCapability='NotPresent'))
    return inputs, desktop, result


class ProductIme(unittest.TestCase):
    def test_stage_private_keyboard_observer_without_language_media(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            files = ime.stage(job)
            self.assertEqual(set(files), set(ime.INPUTS))
            self.assertEqual(files, {p.name: ime.digest(p) for p in job.iterdir()})
            with self.assertRaises(FileExistsError):
                ime.stage(job)
            self.assertEqual(files, {p.name: ime.digest(p) for p in job.iterdir()})

    def test_committed_album_and_constrained_retry(self):
        inputs, desktop, result = receipt()
        ime.verify(inputs, desktop, result)
        ui = result['ui']
        ui['gestures'][2:2] = ['a','backspace','alt-backquote']
        ui['currentLanguages'] = ['de-DE','ja-JP']
        ui.update(immIme=True, enabledTsf=0)
        result['capabilityReady']['originalCapability'] = 'Installed'
        result['capabilityRestored'].update(originalCapability='Installed', finalCapability='Installed')
        ime.verify(inputs, desktop, result)

    def test_wrong_gesture_editor_layout_or_confirmation_fails(self):
        inputs, desktop, result = receipt()
        for field, value in [
                ('field','API key'), ('session',1), ('enabledTsf',0), ('initialLayout',0),
                ('layoutRestored',False), ('languageListRestored',False), ('japaneseLayout',0x4090409),
                ('originalLanguages',['ja-JP']), ('currentLanguages',['ja']), ('quitCodes',[0]),
                ('gestures',['end','ime-on','a','enter']), ('gestures',['paste','escape','paste','enter']),
                ('windows',[result['ui']['windows'][0]]*2)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                ime.verify(inputs, desktop, dict(result, ui=dict(result['ui'], **{field:value})))
        for index in range(6):
            changed = copy.deepcopy(result)
            changed['ui']['observations'][index] = 'Albuma'
            with self.subTest(index=index), self.assertRaises(ValueError):
                ime.verify(inputs, desktop, changed)

    def test_reference_or_inconsistent_samples_cannot_replace_the_editor(self):
        inputs, desktop, result = receipt()
        ui = result['ui']
        ui['cancelSample']['selection'] = 'unknown'
        ime.verify(inputs, desktop, result)
        for field, value in [
                ('reference', {'samples': [], 'layoutRestored': True}), ('referenceError', 'RuntimeException'),
                ('failureLine', 77), ('phase', 'cancel'), ('editorStopped', False), ('preeditSample', None),
                ('preeditSample', ui['cancelSample']), ('cancelSample', ui['preeditSample']),
                ('cancelSample', dict(value='Album', selection='unfiltered'))]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                ime.verify(inputs, desktop, dict(result, ui=dict(ui, **{field:value})))

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local parser')
    def test_selection_diagnostics_retain_only_fixture_values(self):
        check = r"""
        $ErrorActionPreference='Stop'
        $tokens=$null;$errors=$null
        $tree=[Management.Automation.Language.Parser]::ParseInput([Console]::In.ReadToEnd(),[ref]$tokens,[ref]$errors)
        if($errors){exit 2}
        foreach($function in $tree.FindAll({param($n)
            $n -is [Management.Automation.Language.FunctionDefinitionAst] -and
            $n.Name -in 'Get-FixtureValue','Get-FixtureSample'
        },$true)){. ([scriptblock]::Create($function.Extent.Text))}
        $seed='Album'
        $kana=[string][char]0x3042
        $text=$seed+$kana
        $pattern=[pscustomobject]@{selection=$kana}
        $pattern|Add-Member ScriptMethod GetSelection { return $this }
        $pattern|Add-Member ScriptMethod GetText { return $this.selection }
        $samples=@(Get-FixtureSample $pattern $text
            $pattern.selection=''
            Get-FixtureSample $pattern $seed
            $pattern.selection='unexpected'
            Get-FixtureSample $pattern 'unexpected'
            Get-FixtureSample $null 'Albuma')
        $samples | ConvertTo-Json -Compress
        """
        run = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                             input=(ime.HERE/'product_ime.ps1').read_text('ascii'), capture_output=True,
                             timeout=15, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), [
            dict(value='Albumあ', selection='kana'), dict(value='Album', selection='caret'),
            dict(value='other', selection='other'), dict(value='Albuma', selection='unknown')])

    def test_profile_removal_is_measured_after_cancellation_failure(self):
        with tempfile.TemporaryDirectory() as name:
            report = {}
            with self.assertRaisesRegex(ValueError, 'cancel'), ime.private_profile(name, report) as area:
                (area/'ui.json').write_text('{}')
                raise ValueError('cancel')
            self.assertTrue(report['profileRemoved'])
            self.assertFalse(area.exists())

    def test_delayed_and_permanently_busy_profiles(self):
        with tempfile.TemporaryDirectory() as name, patch.object(ime.time, 'sleep') as sleep:
            report = {}
            remove = ime.shutil.rmtree

            def transient_busy(area):
                if not sleep.called:
                    raise PermissionError()
                remove(area)

            with patch.object(ime.shutil, 'rmtree', side_effect=transient_busy), ime.private_profile(name, report):
                pass
            self.assertTrue(report['profileRemoved'])
            sleep.assert_called_once_with(0.25)
            sleep.reset_mock()
            with patch.object(ime.shutil, 'rmtree', side_effect=PermissionError()):
                with self.assertRaisesRegex(ValueError, 'removal'), ime.private_profile(name, report) as area:
                    pass
                self.assertTrue(area.exists())
                self.assertFalse(report['profileRemoved'])
                self.assertEqual(sleep.call_count, 20)
                with self.assertRaisesRegex(ValueError, 'cancel'), ime.private_profile(name, report):
                    raise ValueError('cancel')
                self.assertFalse(report['profileRemoved'])

    def test_unrelated_package_incomplete_cleanup_and_servicing_fail(self):
        inputs, desktop, result = receipt()
        for section, key, value in [
                ('capabilityReady','system',False), ('capabilityReady','controllerSession',2),
                ('capabilityReady','helperSha256','7'*64),
                ('capabilityReady','installedPackages',[]), ('capabilityReady','cabSha256','f'*64),
                ('capabilityRestored','finalCapability','Installed'), ('capabilityRestored','state','ready'),
                ('capabilityRestored','removeNeedsRestart',True), ('capabilityRestored','sourceRevision','0'*40),
                ('sha256',ime.WORKER,'9'*64), ('observer','product_ime_keys.cs','1'*64)]:
            changed = copy.deepcopy(result)
            changed[section][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                ime.verify(inputs, desktop, changed)
        for key, value in [('savedAlbum','Album'), ('revisions',['a'*64]*2), ('unexpectedRequests',1),
                           ('profileRemoved',False), ('status','error')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                ime.verify(inputs, desktop, dict(result, **{key:value}))

    def test_readback_uses_the_same_private_profile_and_saved_source(self):
        with tempfile.TemporaryDirectory() as name:
            area = Path(name)
            editor = area/ime.GUI
            report = dict(sourceRevision='a'*40)
            requests = []

            def invoke(args, **kw):
                if args[0] == 'powershell.exe':
                    self.assertEqual(kw['env']['IFW_IME_AREA'], str(area))
                    (area/'ui.json').write_text(json.dumps(receipt()[2]['ui']), encoding='utf-8')
                    return SimpleNamespace(returncode=0)
                self.assertEqual(args[:3], [area/ime.WORKER, '--profile', area/'profile'])
                requests.append(args[-1])
                if len(requests) == 1:
                    response = dict(localization={})
                elif len(requests) == 2:
                    draft = json.loads(kw['input'])
                    self.assertEqual(draft['sources'][0]['albumName'], 'Album')
                    self.assertEqual(draft['serverUrl'], 'http://127.0.0.1:4123/api')
                    response = dict(revision='a'*64)
                else:
                    response = dict(revision='b'*64, sources=[dict(path=str(area/'Pictures'), albumName='Albumあ')])
                return SimpleNamespace(returncode=0, stdout=json.dumps(response))

            with patch.object(ime.subprocess, 'run', side_effect=invoke):
                ime.trial(editor, area, report, SimpleNamespace(server_port=4123))
            self.assertEqual(requests, ['describe','save','describe'])
            self.assertEqual(report['savedAlbum'], 'Albumあ')
            self.assertNotIn('synthetic-ime-album-key', json.dumps(report))


if __name__ == '__main__':
    unittest.main()
