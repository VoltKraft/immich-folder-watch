"""Synthetic boot records and temporary guest files. No system or guest operations."""
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import install
import msi_resume_host as host


def encode(value):
    return base64.b64encode(json.dumps(value).encode())


class Media(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def prepare(self, reboot, *, clean=False, wrong_marker=False):
        root = self.root/('clean' if clean else str(reboot))
        root.mkdir()
        package = root/'package.zip'
        iso, python = root/'fixture.iso', root/'python.zip'
        for f in (iso, python, root/'OVMF_VARS_4M.qcow2'):
            f.write_bytes(f.name.encode())
        revision = 'a'*40
        entries = {}
        with zipfile.ZipFile(package, 'w') as archive:
            for name in install.PACKAGE_FILES:
                data = revision.encode() if name == 'REVISION.txt' else name.encode()
                entries[name] = hashlib.sha256(data).hexdigest()
                archive.writestr('immich-folder-watch-windows-x64/'+name, data)
        digest = install.bootstrap.digest(package)
        receipt = root/'package.json'
        install.write_json(receipt, dict(revision=revision, entries=entries, packageSha256=digest, repeatSha256=digest))
        media = {}
        def dvd(path, label, directory):
            media[label] = (directory/'session.ps1').read_bytes() if label == 'IFWGUISEED' else None
        def stage(*args, **kwargs):
            if clean:
                self.assertEqual(kwargs, dict(system_ucrt=True, clean=True))
                return {} if wrong_marker else {'prototype_msi_clean.py': 'a'*64}
            self.assertEqual(kwargs, dict(system_ucrt=True, reboot=True) if reboot else dict(system_ucrt=True))
            return {'prototype_msi_reboot.py': 'a'*64} if reboot else {}
        original = install.runpy.run_path
        def load(path):
            if Path(path).name == 'prototype_msi_disc.py':
                return dict(stage_candidate=stage)
            if Path(path).name == 'candidate_msi_pair.py':
                return dict(verify_pair=lambda path: {key: dict(files=entries) for key in ('old', 'new')})
            return original(path)
        with (patch.multiple(install.bootstrap, FIRMWARE=root, ISO_SHA=install.bootstrap.digest(iso),
                             PYTHON_SHA=install.bootstrap.digest(python)),
              patch.object(install, 'make_dvd', dvd), patch.object(install.runpy, 'run_path', load),
              patch.object(install.subprocess, 'check_output', return_value='')):
            inputs = install.prepare(root, iso, python, package, receipt, 'encrypted-local', 'prototype-msi', root,
                                     prototype_candidate=[root]*4, console_login='fixture' if reboot else None,
                                     prototype_reboot=reboot, prototype_clean=clean)
        inputs['files'].update(install.observer_files(root/'job', inputs['trial'], root,
                                                     service_inputs=inputs['msiBuildInputs']))
        return media['IFWGUISEED'], install.manifest(inputs, inputs['files'])

    def test_clean_install_keeps_the_ordinary_session_and_selects_only_the_system_probe(self):
        ordinary, first = self.prepare(False)
        clean, second = self.prepare(False, clean=True)
        self.assertEqual(clean, ordinary)
        self.assertNotIn('msiClean', first)
        self.assertEqual(second, dict(first, msiClean=True))

    def test_clean_install_requires_its_protected_observer(self):
        with self.assertRaisesRegex(ValueError, 'clean install'):
            self.prepare(False, clean=True, wrong_marker=True)

    def test_clean_install_is_a_separate_disconnected_ucrt_trial(self):
        options = dict(trial='prototype-msi', mode='encrypted-local',
                       prototype_candidate=[self.root]*4, prototype_clean=True)
        for override in (dict(prototype_reboot=True, console_login='fixture'), dict(trial='three-folders'),
                         dict(mode='tmpfs'), dict(snapshot_files={}), dict(connected_service=True),
                         dict(prototype_candidate=[self.root]*5), dict(prototype_candidate=None),
                         dict(runtime_control=[self.root]*3), dict(console_login='fixture')):
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, 'clean install'):
                install.prepare(*([self.root]*5), output=self.root, **dict(options, **override))

    def test_cli_rejects_clean_install_with_restart_or_redistributable(self):
        argv = ['install.py', *(['fixture'] * 5), '--trial', 'prototype-msi',
                '--storage', 'encrypted-local', '--prototype-clean']
        for extra, message in ((['--prototype-reboot', '--prototype-ucrt-inputs', *(['p'] * 4)],
                                'not allowed with argument'),
                               (['--prototype-candidate-inputs', *(['p'] * 5)], 'Use --prototype-clean')):
            with self.subTest(extra=extra), patch('sys.argv', argv + extra), contextlib.redirect_stderr(io.StringIO()) as log:
                with self.assertRaises(SystemExit) as stopped:
                    install.main()
                self.assertEqual(stopped.exception.code, 2)
                self.assertIn(message, log.getvalue())

    def test_only_selected_seed_and_observer_include_the_two_phase_session(self):
        ordinary, first = self.prepare(False)
        opted_in, second = self.prepare(True)
        self.assertEqual(ordinary, (install.HERE/'session.ps1').read_bytes())
        self.assertEqual(opted_in, host.session_script(ordinary))
        self.assertEqual(second['msiRebootSessionSha256'], hashlib.sha256(opted_in).hexdigest())
        self.assertNotIn('msiReboot', first)
        self.assertNotIn('msiRebootSessionSha256', first)
        self.assertIs(second['msiReboot'], True)
        self.assertIs(second['msiSystemUcrt'], True)
        self.assertEqual(set(second['files']) - set(first['files']),
                         {'prototype_msi_reboot_user.py', 'msi_resume_console.ps1'})
        self.assertEqual(first['files'], {k: second['files'][k] for k in first['files']})

    def test_unrelated_or_unprotected_trials_cannot_request_a_restart(self):
        options = dict(trial='prototype-msi', mode='encrypted-local', console_login='fixture',
                       prototype_candidate=[self.root]*4, prototype_reboot=True)
        for override in (dict(trial='three-folders'), dict(mode='qcow2'), dict(service_rdp_guard=True),
                         dict(runtime_control=[self.root]*3), dict(portable_update=[self.root]*3),
                         dict(snapshot_files={}), dict(connected_service=True), dict(console_login=None),
                         dict(prototype_candidate=[self.root]*5), dict(prototype_candidate=None)):
            with self.subTest(override=override), self.assertRaisesRegex(ValueError, 'MSI restart'):
                install.prepare(*([self.root]*5), output=self.root, **dict(options, **override))
        with self.assertRaises(ValueError):
            host.session_script(b'changed')

    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for an offline syntax check')
    def test_guest_scripts_parse_without_execution(self):
        parser = ('$t=$null; $e=$null; $null=[Management.Automation.Language.Parser]::ParseInput('
                  '[Console]::In.ReadToEnd(),[ref]$t,[ref]$e); if($e){throw $e[0]}')
        for source in (host.session_script((install.HERE/'session.ps1').read_bytes()),
                       (install.HERE/'msi_resume_console.ps1').read_bytes()):
            subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', parser],
                           input=source, timeout=30, check=True)


class Reboot(unittest.TestCase):
    def setUp(self):
        self.output = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.qmp = self.output/'qmp.jsonl'
        self.stats = {}
        self.first = dict(user='ifw-ui', sid='fixture', administrator=False, session=1, explorer=11,
                          fs='NTFS', label='IFWDesktop', logonCleanup=True, preparationMediumAbsent=True,
                          boot=100, edition='test', ntBuild=26100, runtimeSha256='a'*64)
        self.after = dict(self.first, boot=200)
        self.report = dict(restartRequired=True, stages=dict(upgrade=dict(exitCode=3010, boot=100)))
        self.events = [(b'READY', json.dumps(self.first).encode())]
        self.marker = self.output/'enter-standard-login'
        self.reset()
        self.enterContext(patch.object(host.runpy, 'run_path', return_value={'verify_before': lambda *_: None}))
        self.poll()

    def reset(self, *additional):
        rows = [dict(event='RESET', data=row) for row in (host.RESET, *additional)]
        self.qmp.write_text(''.join(json.dumps(row)+'\n' for row in rows))

    def poll(self):
        host.poll(self.output, {}, self.stats, self.events)

    def restart(self):
        self.events.append((b'MSI-REBOOT', encode(self.report)))
        self.poll()
        self.assertNotIn('reloginRequested', self.stats)
        self.reset(host.RESET)
        self.poll()
        self.marker.touch()
        host.confirm_login(self.stats, self.marker)
        self.stats['msiReboot']['loginSent'] = True

    def test_single_restart_same_account_exact_report_and_replayed_stream(self):
        self.restart()
        self.events.extend([(b'READY', json.dumps(self.after).encode()),
                            (b'RESULT', encode(dict(before=self.report, stages=dict(resume=dict(boot=200)))))])
        self.poll()
        self.poll()
        self.assertEqual(self.stats['desktop'], self.after)
        self.assertEqual(self.stats['msiReboot']['firstDesktop'], self.first)
        self.assertEqual(self.stats['msiReboot']['firstResultSha256'],
                         install.bootstrap.digest(self.output/'native-com1-before.json'))
        with self.assertRaises(ValueError):
            host.confirm_login(self.stats, self.marker)
        self.events[-1] = (b'RESULT', encode(dict(before={}, stages=dict(resume=dict(boot=200)))))
        with self.assertRaises(ValueError):
            self.poll()

    def test_no_restart_or_early_reset_can_qualify(self):
        self.reset(host.RESET)
        with self.assertRaises(ValueError):
            self.poll()
        self.reset()
        self.report['stages']['upgrade']['exitCode'] = 0
        self.events.append((b'MSI-REBOOT', encode(self.report)))
        with self.assertRaises(ValueError):
            self.poll()
        self.assertNotIn('reloginRequested', self.stats)
        self.assertTrue((self.output/'native-com1-before.json').is_file())

    def test_signin_needs_one_empty_operator_marker_after_guest_reset(self):
        self.marker.touch()
        with self.assertRaises(ValueError):
            host.confirm_login(self.stats, self.marker)
        self.events.append((b'MSI-REBOOT', encode(self.report)))
        self.poll()
        self.reset(dict(guest=False, reason='host-qmp-system-reset'))
        with self.assertRaises(ValueError):
            self.poll()
        self.reset(host.RESET)
        self.poll()
        self.marker.write_bytes(b'wrong')
        with self.assertRaises(ValueError):
            host.confirm_login(self.stats, self.marker)

    def test_reject_other_user_stale_boot_extra_reset_and_missing_confirmation(self):
        self.restart()
        for change in (dict(sid='different'), dict(boot=100), dict(administrator=True), dict(logonCleanup=False)):
            self.events = self.events[:2]+[(b'READY', json.dumps(dict(self.after, **change)).encode())]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.poll()
        self.events[-1] = (b'READY', json.dumps(self.after).encode())
        self.reset(host.RESET, host.RESET)
        with self.assertRaises(ValueError):
            self.poll()
        self.reset(host.RESET)
        self.stats['msiReboot'].pop('loginSent')
        with self.assertRaises(ValueError):
            self.poll()


if __name__ == '__main__':
    unittest.main()
