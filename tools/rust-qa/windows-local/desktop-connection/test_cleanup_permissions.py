"""Replay a synthetic Windows permission observation through the normal COM1 receiver."""
import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import install


OBS = runpy.run_path(str(install.QA / 'shipping-handover/windows/permission_report.py'))
PHOTO = runpy.run_path(str(install.QA / 'worker_flow.py'))['PHOTO']


def example():
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    pair = {exe: str(i)*64 for i, exe in enumerate(install.PACKAGE_FILES) if exe.endswith('.exe')}
    inputs = dict(trial='cleanup-permissions', packageSha256='a'*64, revision='b'*40,
                  files={'app/'+exe: digest for exe, digest in pair.items()})
    result = dict(architecture='AMD64', standardUser=True, sourceRevision=inputs['revision'],
                  packageSha256=inputs['packageSha256'], sha256=pair, cases={})
    for name, (method, path, operation) in OBS['PROBES'].items():
        row = dict(rowid=1, source_path='C:/private/'+name, relative_path='optional-permission.jpg',
                   asset_id='synthetic-photo-id', direction=0, status=0, file_size=len(PHOTO),
                   last_synchronized_at_utc='2026-12-11T12:00:00Z')
        phases = {}
        for i, stage in enumerate(OBS['PHASES']):
            required = stage == 'blocked'
            phases[stage] = dict(
                sessionId=2, editorPid=7, editorStart=f'2026-12-11T12:00:0{i}Z', quitExit=0,
                history=dict(row=dict(row), clock=row['last_synchronized_at_utc'], fileId='42',
                             sha256=hashlib.sha256(PHOTO).hexdigest()),
                configSha256='c'*64, deniedHttpProbes=(2, 3, 1)[i], openedDetails=True,
                specificScopeAndCause=True, ninePassed=True, row=name+' · Failed',
                reason=operation+' is not permitted for this API key.',
                scope=('Required' if required else 'Optional')+' for these settings',
                summary='Connection check failed' if required else 'Connection check passed with warnings')
        phases['optional']['applyStatus'] = 'Configuration applied with permission warnings'
        phases['blocked'].update(keptWatcher=True, watcherPid=8, watcherStart='2026-12-11T12:00:01Z',
                                 lateScopeIgnored=True, lateKeyIgnored=True)
        result['cases'][name] = dict(
            permissionReport='fixed', optionalApplied=True, blockedDraftNotSaved=True, redactedOutput=True,
            originalTransfers=1, replacementKeyDenials=1, savedRevision='c'*64, initialRevision='d'*64,
            delayedProbes=[['GET', '/api/server/ping'], ['POST', '/api/assets'], [method, path]],
            refusedProbe=dict(method=method, path=path, status=403, count=6), phases=phases)
    return inputs, desktop, result


class CleanupPermissions(unittest.TestCase):
    def test_same_observers_on_standalone_and_combined_disc(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            files = install.observer_files(root/'single', 'cleanup-permissions', root)
            combined = install.observer_files(root/'combined', 'three-folders', root,
                                              portable_update=True, check_cleanup_permissions=True)
            self.assertTrue(files.items() <= combined.items())
            self.assertIn('tools/rust-qa/prototype/windows_live_apply.py', files)
            self.assertIn('tools/rust-qa/prototype/shipping-handover/windows/permission_report.py', files)

    def test_separate_receipt_must_follow_sign_in_and_use_the_relocated_editor(self):
        inputs, desktop, result = example()
        inputs.update(trial='three-folders', portableUpdate=dict(checkCleanupPermissions=True))
        target = r'C:\ifw-ui\Portable Größe 50%=Fotos\immich-folder-watch.exe'
        login = b'{"previouslyVerified":"login"}'
        for variant in ('ok', 'different-folder', 'wrong-session', 'before-login', 'error', 'missing', 'changed-login'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                stats = dict(desktop=desktop, portableLoginExplorer=29, portableLoginTarget=target,
                             portableLoginSession=3 if variant == 'wrong-session' else 2)
                if variant != 'before-login':
                    stats['portableLoginSha256'] = hashlib.sha256(login).hexdigest()
                editor = target.replace('Portable Größe', 'Other') if variant == 'different-folder' else target
                payload = json.dumps(dict(result, editor=editor)).encode()
                if variant == 'error':
                    install.save_cleanup_permissions(root, inputs, stats, b'CLEANUPFAILURE', base64.b64encode(b'failed'))
                elif variant != 'missing':
                    install.save_cleanup_permissions(root, inputs, stats, b'CLEANUPPERMISSIONS', base64.b64encode(payload))
                # The ordinary three-folder verifier has its own integration tests.
                final = login + (b' ' if variant == 'changed-login' else b'')
                with patch.object(install, 'validate_result'):
                    install.save_result(root, inputs, stats, base64.b64encode(final))
                self.assertEqual((root/'native-com1-result.json').read_bytes(), final)
                self.assertTrue(stats['uiResultAccepted'])
                self.assertEqual(stats['cleanupPermissionsAccepted'], variant == 'ok')
                if variant == 'ok':
                    self.assertEqual((root/'cleanup-permissions.json').read_bytes(), payload)
                    self.assertEqual(stats['cleanupPermissionsSha256'], hashlib.sha256(payload).hexdigest())
                else:
                    self.assertTrue((root/'cleanup-permissions-failure.json').exists())

    def test_return_frame_and_reused_process_id(self):
        inputs, desktop, result = example()
        payload = json.dumps(result, separators=(',', ':')).encode()
        self.assertLessEqual(len(payload), 131072)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            stats = dict(desktop=desktop)
            install.save_result(root, inputs, stats, base64.b64encode(payload))
            self.assertTrue(stats['uiResultAccepted'])
            self.assertEqual((root / 'native-com1-result.json').read_bytes(), payload)
            self.assertEqual(stats['nativeDesktopSha256'], hashlib.sha256(payload).hexdigest())

    def test_disagreeing_state_and_missing_checks_are_rejected(self):
        inputs, desktop, result = example()
        for field, value in (('keptWatcher', False), ('lateScopeIgnored', False), ('lateKeyIgnored', False),
                             ('scope', 'Optional for these settings'), ('configSha256', 'alternate'),
                             ('editorStart', '2026-12-11T12:00:00Z'), ('sessionId', 4)):
            with self.subTest(field=field), self.assertRaises(AssertionError):
                copy = deepcopy(result)
                copy['cases']['asset.download']['phases']['blocked'][field] = value
                install.validate_result(inputs, desktop, copy)
        for field, value in (('fileId', '43'), ('sha256', '0'*64), ('clock', 'later')):
            with self.subTest(field=field), self.assertRaises(AssertionError):
                copy = deepcopy(result)
                copy['cases']['asset.read']['phases']['reopened']['history'][field] = value
                install.validate_result(inputs, desktop, copy)
        result['cases']['album.update']['originalTransfers'] = 2
        with self.assertRaises(AssertionError):
            install.validate_result(inputs, desktop, result)


if __name__ == '__main__':
    unittest.main()
