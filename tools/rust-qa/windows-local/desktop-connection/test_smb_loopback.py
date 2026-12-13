"""Verify the offline SMB recipe and serial evidence without starting a guest."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

import install
import smb_loopback as trial


REVISION = 'c' * 40


def workspace(path, wrong_owner=False):
    binaries, messages = {}, []
    with ZipFile(path, 'w') as archive:
        for case, library in trial.TARGETS.items():
            for kind, target in [('lib', library), ('test', case)]:
                filename = target + '-abc.exe'
                program = filename.encode()
                original = 'D:\\build\\' + filename
                owner = 'unrelated' if wrong_owner and target == 'handles' else library
                messages.append(dict(reason='compiler-artifact', profile=dict(test=True), executable=original,
                                     package_id=owner, target=dict(name=target, kind=[kind])))
                binaries[filename] = dict(package=owner, target=target, kind=[kind], original=original,
                                          sha256=hashlib.sha256(program).hexdigest())
                archive.writestr(filename, program)
        compiler = '\n'.join(map(json.dumps, messages)).encode()
        build = dict(suite='workspace', revision=REVISION, target='x86_64-pc-windows-msvc', binaries=binaries,
                     lockSha256=trial.digest(install.REPO/'rust/Cargo.lock'),
                     compilerSha256=hashlib.sha256(compiler).hexdigest())
        archive.writestr('compiler.jsonl', compiler)
        archive.writestr('build.json', json.dumps(build))
    return trial.digest(path)


def report():
    sid, nonce = 'S-1-5-21-1-2-3-1001', 'e'*32
    pair = {name: str(i)*64 for i, name in enumerate(install.PACKAGE_FILES) if name.endswith('.exe')}
    files = {'app/'+name: sha for name, sha in pair.items()}
    files.update({'smb_control.ps1': 'a'*64, 'handles.exe': 'b'*64, 'recovery_set.exe': 'c'*64})
    data = dict(nonce=nonce, controllerSha256=files['smb_control.ps1'],
                harnesses={target: dict(sha256=files[target+'.exe']) for target in trial.TARGETS})
    inputs = dict(trial='smb-loopback', revision=REVISION, packageSha256='f'*64, files=files, smbWorkspace=data)
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui', sid=sid,
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    ready = dict(nonce=nonce, sid=sid, temporary=True, encryptedShare=True, singleUser=True,
                 adapters=0, controllerSid='S-1-5-18', controllerSession=0)
    connection = dict(nonce=nonce, sid=sid, probeOpen=True, encrypted=True, dialect='3.1.1')
    observation = dict(sessionDialect='3.1.1', connections=1, encryptedConnections=1, sessionEncrypted=False)
    finished = dict(nonce=nonce, shareRemoved=True, signalled=True, scratchRemoved=True, observation=observation)
    tests = {}
    for case in ('handles', *trial.RECOVERY):
        names = trial.REQUIRED if case == 'handles' else ['settings_apply_windows::'+case]
        lines = [f'test {name} ... ok' for name in names]
        if case == 'handles':
            lines.append('smb_fixture=IfwRustQa'+nonce)
            lines.extend(marker+'=true' for marker in trial.CHECKS)
        else:
            lines.append(trial.RECOVERY[case]+'=true')
        lines.append(f'test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;')
        tests[case] = dict(exit=0, log='\n'.join(lines))
    result = dict(ready=ready, connection=connection, finished=finished, probeMatched=True, tests=tests,
                  temporaryProfilesRemoved=True, sourceRevision=REVISION, packageSha256=inputs['packageSha256'],
                  sha256=pair, standardUser=True, architecture='AMD64', smbWorkspace=data)
    return inputs, desktop, result


class Loopback(unittest.TestCase):
    def test_selects_two_test_targets_from_matching_library_owners_and_revision(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            archive = job/'kit.zip'
            sha = workspace(archive, wrong_owner=True)
            with self.assertRaisesRegex(ValueError, 'integration test package'):
                trial.stage(job, archive, sha, REVISION, {})
            sha = workspace(archive)
            for pin, revision in [('0'*64, REVISION), (sha, 'a'*40)]:
                with self.assertRaises(ValueError):
                    trial.stage(job, archive, pin, revision, {})
            files = {}
            staged = trial.stage(job, archive, 'sha256:'+sha, REVISION, files)
            self.assertEqual(set(files), {'handles.exe', 'recovery_set.exe', 'smb_control.ps1', 'smb_loopback.py'})
            self.assertEqual(staged['controllerSha256'], files['smb_control.ps1'])
            self.assertRegex(staged['nonce'], '^[a-f0-9]{32}$')

    def test_refuses_unbound_or_networked_guests_before_preparation(self):
        for extra in [[], ['--smb-workspace', 'workspace.zip', 'a'*64]]:
            cli = subprocess.run([sys.executable, '-B', install.__file__, 'a', 'b', 'c', 'd', 'e',
                                  '--trial', 'smb-loopback', *extra], capture_output=True, text=True)
            self.assertEqual(cli.returncode, 2)
            self.assertIn('Use --smb-workspace', cli.stderr)
        for guard in ['service_rdp_guard', 'connected_service']:
            with self.assertRaisesRegex(ValueError, 'without a network adapter'):
                install.prepare(None, None, None, None, None, 'encrypted-local', 'smb-loopback', None,
                                smb_workspace=['workspace.zip', 'a'*64], **{guard: True})

    def test_live_encryption_at_share_or_whole_session(self):
        inputs, desktop, result = report()
        install.validate_result(inputs, desktop, result)
        result['finished']['observation'].update(connections=0, encryptedConnections=0, sessionEncrypted=True)
        install.validate_result(inputs, desktop, result)

    def test_incomplete_or_different_observation_fails(self):
        for phase, key, value in [
                ('ready', 'adapters', 1), ('ready', 'temporary', 1), ('ready', 'singleUser', False),
                ('ready', 'controllerSession', 1), ('ready', 'encryptedShare', False),
                ('connection', 'sid', 'S-1-5-18'), ('connection', 'probeOpen', False),
                ('connection', 'dialect', '2.0'), ('connection', 'encrypted', False),
                ('finished', 'nonce', '1'*32), ('finished', 'shareRemoved', False),
                ('finished', 'scratchRemoved', False), ('finished', 'signalled', False),
                ('finished', 'observation', dict(sessionDialect='3.1.1', connections=0,
                                                encryptedConnections=0, sessionEncrypted=False))]:
            inputs, desktop, result = report()
            result[phase][key] = value
            with self.subTest(phase=phase, key=key), self.assertRaises(ValueError):
                install.validate_result(inputs, desktop, result)

    def test_unrelated_or_incomplete_test_logs_rejected(self):
        for old, new in [('0 ignored', '1 ignored'), ('0 filtered', '1 filtered'),
                         ('smb_fixture=IfwRustQa', 'smb_fixture=Other'), ('smb_final_unlink_refused=true', ''),
                         ('smb_final_unlink_refused=true', 'smb_final_unlink_refused=true\nsmb_final_unlink_refused=false'),
                         ('test result:', 'test result: FAILED\ntest result:')]:
            inputs, desktop, result = report()
            record = result['tests']['handles']
            record['log'] = record['log'].replace(old, new)
            with self.subTest(change=new), self.assertRaises(ValueError):
                install.validate_result(inputs, desktop, result)

    def test_serial_failure_preserved_and_rejected_after_shutdown(self):
        inputs, desktop, result = report()
        stats = dict(desktop=desktop)
        del result['tests'][next(iter(trial.RECOVERY))]
        raw = json.dumps(result).encode()
        with tempfile.TemporaryDirectory() as name:
            install.save_result(Path(name), inputs, stats, base64.b64encode(raw))
            self.assertEqual((Path(name)/'native-com1-result.json').read_bytes(), raw)
            self.assertFalse(stats['uiResultAccepted'])
            with self.assertRaisesRegex(RuntimeError, 'Incomplete SMB trial'):
                install.require_combined_checks(inputs, stats)


if __name__ == '__main__':
    unittest.main()
