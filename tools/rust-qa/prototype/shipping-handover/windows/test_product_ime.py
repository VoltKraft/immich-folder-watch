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
                  profileRemoved=True, savedAlbum='Albumあ', revisions=['b'*64,'c'*64], unexpectedRequests=0, permissionProbes=list(ime.PROBES)*2,
                  capabilityReady=ready, capabilityRestored=dict(ready, state='restored', finalCapability='NotPresent'))
    return inputs, desktop, result


def candidate_receipt(retry=False):
    inputs, desktop, result = receipt()
    ui = result['ui']
    ui['gestures'].insert(4, 'escape')
    if retry:
        ui['gestures'][2:2] = ['a','backspace','alt-backquote']
    ui['firstEscapeSample'] = dict(value='Albumあ', selection='kana')
    samples = [dict(key=key, value='Album', starts=0, ends=0, results=0,
                    candidateOpens=0, candidateCloses=0) for key in ui['gestures'][:-2]]
    if retry:
        samples[2]['value'] = 'Albuma'
    for row in samples[-3:]:
        row.update(starts=1, candidateOpens=1)
    samples[-2].update(candidateCloses=1)
    samples[-1].update(candidateCloses=1, ends=1)
    ui['reference'] = dict(samples=samples, layoutRestored=True, japaneseLayout=ui['japaneseLayout'])
    return inputs, desktop, result


class ProductIme(unittest.TestCase):
    def test_only_the_empty_upload_and_exact_permission_bodies_are_probes(self):
        boundary = '01234567-89ab-4cde-8123-0123456789ab'
        types = [f'multipart/form-data; boundary="{boundary}"']
        body = f'--{boundary}\r\n\r\n--{boundary}--\r\n'.encode()
        self.assertTrue(ime.is_probe('POST /api/assets', body, types))
        self.assertFalse(ime.is_probe('POST /api/assets', body.replace(b'\r\n\r\n', b'\r\nphoto\r\n'), types))
        self.assertFalse(ime.is_probe('POST /api/assets', body, []))
        json_type = ['application/json; charset=utf-8']
        for route, expected in ime.PROBES.items():
            if expected == 'multipart':
                continue
            with self.subTest(route=route):
                types = json_type if expected else []
                self.assertTrue(ime.is_probe(route, expected, types))
                self.assertFalse(ime.is_probe(route, expected + b'x', types))
                self.assertFalse(ime.is_probe(route + '/other', expected, types))
        self.assertFalse(ime.is_probe('POST /api/albums', b'{"albumName":"Album"}', json_type))
        self.assertFalse(ime.is_probe('DELETE /api/assets', b'{"ids":["photo"],"force":false}', json_type))

    def test_reject_incomplete_or_different_permission_evidence(self):
        inputs, desktop, result = receipt()
        probes = result.pop('permissionProbes')
        with self.assertRaisesRegex(ValueError, 'permission checks'):
            ime.verify(inputs, desktop, result)
        for invalid in [[], probes[:-1], list(reversed(probes)), probes[1:] + ['POST /api/assets/other']]:
            with self.assertRaisesRegex(ValueError, 'permission checks'):
                ime.verify(inputs, desktop, dict(result, permissionProbes=invalid))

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

    def test_two_escapes_require_a_complete_native_trace_and_both_editor_reads(self):
        for retry in (False, True):
            inputs, desktop, result = candidate_receipt(retry)
            ime.verify(inputs, desktop, result)
            ui = result['ui']
            for field in ('reference', 'firstEscapeSample', 'cancelSample', 'preeditSample'):
                changed = copy.deepcopy(ui)
                del changed[field]
                with self.subTest(field=field), self.assertRaises(ValueError):
                    ime.verify_composition(changed)
            for index, field, value in [
                    (0, 'key', 'a'), (0, 'starts', 1), (-3, 'starts', True), (-3, 'candidateOpens', 0),
                    (-2, 'candidateCloses', 0), (-2, 'ends', 1), (-1, 'ends', 0), (-1, 'results', 1),
                    (-1, 'value', 'Albumあ'), (-1, 'key', 'enter'), (-1, 'candidateOpens', 2)]:
                changed = copy.deepcopy(ui)
                changed['reference']['samples'][index][field] = value
                with self.subTest(field=field, index=index), self.assertRaises(ValueError):
                    ime.verify_composition(changed)
            for field, value in [('layoutRestored', False), ('japaneseLayout', 0x4070407),
                                 ('samples', ui['reference']['samples'][:-1])]:
                with self.subTest(field=field), self.assertRaises(ValueError):
                    ime.verify_composition(dict(ui, reference=dict(ui['reference'], **{field:value})))
            for field, value in [('firstEscapeSample', ui['cancelSample']), ('cancelSample', ui['firstEscapeSample']),
                                 ('gestures', ui['gestures'][:-2] + ['escape', 'a', 'enter'])]:
                with self.subTest(field=field), self.assertRaises(ValueError):
                    ime.verify_composition(dict(ui, **{field:value}))

    def test_reference_can_cancel_in_one_without_authorizing_two(self):
        inputs, desktop, result = candidate_receipt()
        ui = result['ui']
        del ui['reference']['samples'][-2]
        with self.assertRaises(ValueError):
            ime.verify_composition(ui)
        del ui['gestures'][4], ui['firstEscapeSample']
        ime.verify(inputs, desktop, result)
        for row in ui['reference']['samples']:
            row.update(candidateOpens=0, candidateCloses=0)
        ime.verify(inputs, desktop, result)

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local parser')
    def test_guest_requires_candidate_close_then_end_without_result(self):
        check = r"""
        $ErrorActionPreference='Stop'
        $tokens=$null;$errors=$null
        $data=[Console]::In.ReadToEnd() | ConvertFrom-Json
        $tree=[Management.Automation.Language.Parser]::ParseInput($data.script,[ref]$tokens,[ref]$errors)
        if($errors){exit 2}
        foreach($function in $tree.FindAll({param($n)
            $n -is [Management.Automation.Language.FunctionDefinitionAst] -and
            $n.Name -in 'Test-CandidateDismissal','Test-CandidateCancellation','Test-SecondEscape'
        },$true)){. ([scriptblock]::Create($function.Extent.Text))}
        $seed='Album'
        foreach($ui in $data.trials) {
            $keys=$ui.gestures[0..($ui.gestures.Count-4)]
            $probe=$ui.reference
            function Allowed { Test-SecondEscape $probe $keys $ui.japaneseLayout }
            if (-not (Allowed)) { throw 'Rejected a complete cancellation.' }
            $probe.samples[-1].ends=0
            if (Allowed) { throw 'Accepted unfinished composition.' }
            $probe.samples[-1].ends=1
            $probe.samples[-1].results=1
            if (Allowed) { throw 'Accepted commitment.' }
            $probe.samples[-1].results=0
            $probe.samples[-2].candidateCloses=0
            if (Allowed) { throw 'Accepted missing dismissal.' }
            $probe.samples[-2].candidateCloses=1
            $probe.samples[0].starts=1
            if (Allowed) { throw 'Accepted a prior composition.' }
            $probe.samples[0].starts=0
            $keys[0]='a'
            if (Allowed) { throw 'Accepted mismatched keys.' }
        }
        """
        data = dict(script=(ime.HERE/'product_ime.ps1').read_text('ascii'),
                    trials=[candidate_receipt(retry)[2]['ui'] for retry in (False, True)])
        run = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                             input=json.dumps(data), capture_output=True, timeout=15, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)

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
