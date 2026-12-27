"""Portable controls for the additional ordinary MSI installation. No VM or real installer."""
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import Mock, patch

import prototype_msi_clean as clean
import prototype_msi_disc as disc


class CleanInstallation(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.volume, self.state = self.home/'fat', self.home/'state'
        self.volume.mkdir()
        self.state.mkdir()
        self.builds = {}
        for key, (revision, version, digest) in clean.PAIR.items():
            (self.state/key).mkdir()
            (self.state/key/'prototype.msi').write_text('fixture')
            self.builds[key] = dict(revision=revision, version=version, sha256=digest, productCode=key,
                                    applicationTarget='x86_64-pc-windows-gnullvm',
                                    upgradeCode='5cc2816a-e16b-505c-9063-12526abf607f',
                                    processGuard={}, files={clean.WORKER: 'worker'},
                                    eventMessages=dict(name=disc.EVENT_DLL, sha256='resource'))
        self.runtime = dict(dllSha256='ucrt')
        self.bin, self.link, self.message = self.home/'bin', self.home/'link', self.home/disc.EVENT_DLL
        self.reg = {}
        self.calls = []
        self.install = dict(before={}, systemUcrtSha256='ucrt')

    def stage(self, **options):
        fake = dict(verify_pair=Mock(return_value=self.builds), verify_payload=Mock())
        source = self.state/'new/prototype.msi'
        real = runpy.run_path
        def reader(path):
            return fake if Path(path).name == 'candidate_msi_pair.py' else real(path)
        with patch.object(disc.runpy, 'run_path', side_effect=reader), patch.object(disc, 'verify_sdk'), \
                patch.object(disc, 'create_evidence_disk'):
            media = disc.stage_candidate(self.home, self.home, {}, source, source, source, source,
                                         system_ucrt=True, **options)
        return dict(media, **{'BOUND.ID': 'fixture'})

    def test_select_only_the_clean_pair(self):
        with self.assertRaises(ValueError):
            disc.stage_candidate(None, None, None, None, None, None, None, clean=True)
        with self.assertRaises(ValueError):
            self.stage(clean=True, reboot=True)
        media = self.stage()
        self.assertNotIn('prototype_msi_clean.py', media)
        inputs = dict(trial='prototype-msi', msiSystemUcrt=True, msiBuildInputs=media)
        self.assertFalse(disc.clean_selected(inputs))
        with self.assertRaises(ValueError):
            disc.clean_selected(dict(inputs, msiClean=True))
        media['prototype_msi_clean.py'] = 'selected'
        for change in ({'msiClean': False}, {'msiReboot': True}, {'msiSystemUcrt': False}, {'trial': 'other'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                disc.clean_selected({**inputs, 'msiClean': True, **change})
        self.assertTrue(disc.clean_selected(dict(inputs, msiClean=True)))
        self.assertEqual(disc.trial_stages(media), disc.GUARDED_STAGES)
        for key in ('old', 'new'):
            for field in ('revision', 'sha256', 'version', 'applicationTarget', 'upgradeCode'):
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    clean.require_pair({**self.builds, key: {**self.builds[key], field: 'other'}})

    def simulate(self, cmd, *, cwd, timeout):
        tool, op, msi, *flags, log = cmd
        self.assertEqual((tool.name, flags, cwd, timeout), ('msiexec.exe', ['/qn','/norestart','/l*v'], self.state, 240))
        version = msi.parent.name
        self.calls.append((op, version))
        code = 0
        fields = dict(ProductCode=version, ProductVersion=self.builds[version]['version'])
        if version == 'old':
            self.assertTrue(self.reg)
            rust = self.builds['old']['version'] == '0.2.2862'
            fields['IFW_NEWER' if rust else 'WIX_DOWNGRADE_DETECTED'] = 'new'
            code = 1603
        elif op == '/x':
            fields['REMOVE'] = 'ALL'
            self.reg = {}
            self.message.unlink()
            self.link.unlink()
            shutil.rmtree(self.bin)
        else:
            if op == '/fa':
                fields.update(REINSTALL='ALL', REINSTALLMODE='a')
                self.assertFalse((self.bin/clean.WORKER).exists() or self.message.exists())
            else:
                self.bin.mkdir()
                self.link.touch()
            self.message.write_text('resource')
            (self.bin/clean.WORKER).write_text('worker')
            self.reg = dict(new=dict(name='Immich Folder Watch Rust Prototype (x64)',
                                     productCode='new', version=self.builds['new']['version']))
        body = ''.join(f'Property(S): {k} = {v}\r\n' for k,v in fields.items())
        if code:
            body += (clean.RUST_REFUSAL if rust else clean.REFUSAL) + '\r\n'
        log.write_bytes((body + f'MSI (c) [time]: MainEngineThread is returning {code}\r\n').encode('utf-16le'))
        return Mock(returncode=code)

    def exercise(self):
        self.media = self.stage(clean=True)
        proof = dict(scriptSha256=self.media[disc.INSTALLED_CHECK], productCode='new', versionString=self.builds['new']['version'],
                     message='All twelve installed files match the verified build receipt.', msiExportMatched=True)
        def record(stage, row, volume):
            for area in (self.state, volume):
                (area/(stage+'.json')).write_text(json.dumps(row))
        def sha(path):
            return self.builds[path.parent.name]['sha256'] if path.suffix=='.msi' else (
                disc.sha(path) if path.suffix in ('.log','.json') else path.read_text())
        def provider(events, resource, build):
            if not build:
                return dict(clients=[], values={}, formatted=None)
            return dict(clients=['new'], values={'EventMessageFile': ['String',
                        r'C:\Program Files\Common Files\Immich Folder Watch\ImmichFolderWatchMessages.dll'],
                        'TypesSupported': ['DWord',7]}, formatted=dict(module=disc.EVENT_DLL,
                        sha256='resource', eventId=1, locale=1033, text='Native event resource: Grüße 二'))
        api = dict(STATE=self.state, BIN=self.bin, LINK=self.link, SYSTEM=self.home, sha=sha,
                   products=lambda: self.reg, observe_ucrt=lambda: self.runtime, protected_result=record,
                   verify_files=lambda build: build['files'], installed_check=lambda build: proof, event_provider=provider)
        with patch.object(clean.subprocess, 'run', side_effect=self.simulate):
            self.install['cleanSha256'] = clean.run(api, self.volume, self.builds, {}, self.message, self.runtime)

    def verify(self):
        return clean.verify(self.volume, self.builds, self.media, self.install, vars(disc))

    def test_sequence_and_cleanup(self):
        self.exercise()
        self.assertEqual(self.calls, [('/i','new'),('/i','old'),('/fa','new'),('/x','new')])
        self.assertFalse(self.reg or self.bin.exists() or self.message.exists() or self.link.exists())
        self.assertEqual(self.verify()['returnCodes'], {'clean-install':0,'clean-downgrade':1603,
                                                       'clean-repair':0,'clean-uninstall':0})
        self.install['cleanSha256'] = 'different'
        with self.assertRaises(AssertionError):
            self.verify()

    def test_rust_predecessor_requires_its_own_downgrade_condition(self):
        previous = self.builds['old'].copy()
        for key, (revision, version, digest) in clean.RUST_PAIR.items():
            self.builds[key].update(revision=revision, version=version, sha256=digest)
        with self.assertRaises(ValueError):
            clean.require_pair({**self.builds, 'old': previous})
        self.exercise()
        self.assertEqual(self.verify()['returnCodes']['clean-downgrade'], 1603)
        log = self.volume/'clean-downgrade.log'
        raw = log.read_text(encoding='utf-16le')
        for field, wrong in [('IFW_NEWER', 'WIX_DOWNGRADE_DETECTED'), (clean.RUST_REFUSAL, clean.REFUSAL)]:
            log.write_text(raw.replace(field, wrong), encoding='utf-16le')
            with self.subTest(field=field), self.assertRaises((AssertionError, KeyError)):
                clean.verify_log(log, 'clean-downgrade', self.builds['old'], 1603, 'new')

    def test_evidence_keeps_the_installed_version_and_checks_the_downgrade_reason(self):
        self.exercise()
        for stage, change in [('clean-install', dict(before={'old':{}})), ('clean-install', dict(files={})),
                              ('clean-downgrade', dict(after={})), ('clean-downgrade', dict(exitCode=0)),
                              ('clean-repair', dict(removedForRepair=[])), ('clean-repair', dict(installedCheck={})),
                              ('clean-uninstall', dict(systemUcrtSha256='other')), ('clean-uninstall', dict(files={'x':'y'}))]:
            path = self.volume/(stage+'.json')
            original = path.read_bytes()
            path.write_text(json.dumps(dict(json.loads(original), **change)))
            self.install['cleanSha256'] = clean.digest(self.volume, disc.sha)
            with self.subTest(stage=stage, change=change), self.assertRaises((AssertionError, KeyError)):
                self.verify()
            path.write_bytes(original)
        log = self.volume/'clean-downgrade.log'
        raw = log.read_text(encoding='utf-16le')
        for field in (clean.REFUSAL, 'WIX_DOWNGRADE_DETECTED', '1603', '0.2.2526'):
            log.write_text(raw.replace(field, 'other'), encoding='utf-16le')
            with self.subTest(field=field), self.assertRaises((AssertionError, KeyError)):
                clean.verify_log(log, 'clean-downgrade', self.builds['old'], 1603, 'new')


if __name__ == '__main__':
    unittest.main()
