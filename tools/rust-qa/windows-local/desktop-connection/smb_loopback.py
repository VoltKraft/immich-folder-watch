"""Stage and replay the workspace handle and settings tests on the guest's encrypted UNC share."""
import argparse
from contextlib import contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import runpy
import secrets
import shutil
import subprocess
import tempfile
import time
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
RUNTIME = Path(r'C:\ifw-runtime')
LOOPBACK_INF = '0fe9f2925f91e0b66b4024e1a983beb671463af73555188793976c79a341a4c0'
OPEN_ATTEMPTS = 5
STARTUP_ERRORS = {53, 67}  # ERROR_BAD_NETPATH, ERROR_BAD_NET_NAME
SERVICES = {'clientService', 'serverService'}
READINESS = {'ipv4Loopback', 'ipv6Loopback', 'ipv4Listener', 'ipv6Listener'}
CHANNELS = {side + kind for side in ('client', 'server') for kind in ('Connectivity', 'Security', 'Operational')}
FAILURE_NUMBERS = {'errorHResult', 'cleanupHResult', 'errorLine', 'cleanupLine'}
TARGETS = {'handles': 'safe_fs', 'recovery_set': 'ifw_persistence'}
RECOVERY = {
    'network_profile_refuses_before_staging_either_settings_operation': 'smb_settings_preparation_refused_before_staging',
    'legacy_remote_backup_reconciles_only_the_observed_local_replacement': 'smb_legacy_backup_reconciled',
}
CHECKS = ('smb_original_reservation_refused', 'smb_original_withdrawal_refused',
          'smb_original_replacement_refused', 'smb_final_unlink_refused',
          'distinct_short_name', 'short_name_denial_verified', 'short_config_spelling_verified')
REQUIRED = {'file_observation_survives_rename_and_distinguishes_unlink_replacement_and_alias',
            'linked_directory_and_disguised_root_fail_closed_during_enumeration',
            'reported_windows_short_name_cannot_authorize_a_reserved_directory'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage(job, archive, expected, revision, files):
    workspace = runpy.run_path(str(HERE.parent / 'workspace.py'))
    pin = digest(archive)
    require(pin == expected.removeprefix('sha256:'), 'Unexpected x64 workspace ZIP')
    chosen = {}
    with ZipFile(archive) as kit:
        build = json.loads(kit.read('build.json'))
        compiler = kit.read('compiler.jsonl')
        rows = workspace['harnesses'](compiler)
        workspace['workspace_target'](build, rows)
        require(len(kit.namelist()) == len(set(kit.namelist())) and build['suite'] == 'workspace'
                and build['revision'] == revision
                and build['lockSha256'] == digest(workspace['LOCKS']['workspace'])
                and build['compilerSha256'] == hashlib.sha256(compiler).hexdigest()
                and set(rows) == set(build['binaries']), 'Different x64 workspace compiler receipt')
        for target, library in TARGETS.items():
            owner, = [r for r in rows.values() if r['target'] == library and r['kind'] == ['lib']]
            name, = [n for n, r in rows.items() if r['target'] == target and r['kind'] == ['test']]
            entry = build['binaries'][name]
            require(rows[name]['package'] == owner['package'] and entry == dict(rows[name], sha256=entry['sha256']),
                    'Unexpected integration test package: ' + target)
            path = job / (target + '.exe')
            with kit.open(name) as src, path.open('xb') as dst:
                shutil.copyfileobj(src, dst)
            files[path.name] = digest(path)
            require(files[path.name] == entry['sha256'], 'Different compiled test image: ' + target)
            chosen[target] = dict(name=name, sha256=entry['sha256'])
    for name in ('smb_loopback.py', 'smb_control.ps1'):
        shutil.copyfile(HERE / name, job / name)
        files[name] = digest(job / name)
    return dict(nonce=secrets.token_hex(16), harnesses=chosen, archiveSha256=pin,
                compilerSha256=build['compilerSha256'], controllerSha256=files['smb_control.ps1'])


def check_log(record, case, nonce):
    require(type(record['exit']) is int and record['exit'] == 0, 'Failed Windows test: ' + case)
    text = record['log']
    summaries = re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;', text, re.M)
    require(len(summaries) == 1 and len(re.findall(r'^test result:', text, re.M)) == 1,
            'Expected one complete successful Rust test summary')
    passed, filtered = map(int, summaries[0])
    names = re.findall(r'^test ([a-zA-Z0-9_:]+) \.\.\. ok$', text, re.M)
    require(passed == len(names) == len(set(names)), 'Incomplete or duplicate test names')
    if case == 'handles':
        require(filtered == 0 and REQUIRED <= set(names), 'Missing mandatory UNC handle case')
        roots = re.findall(r'^smb_fixture=(.*)$', text, re.M)
        require(roots and set(roots) == {'IfwRustQa' + nonce}, 'Unexpected synthetic UNC root')
        markers = CHECKS
    else:
        require(names == ['settings_apply_windows::' + case], 'Missing the selected ignored recovery case')
        markers = (RECOVERY[case],)
    for marker in markers:
        require(re.findall('^' + marker + r'=(.*)$', text, re.M) == ['true'], 'Missing SMB observation: ' + marker)


def safe_diagnostics(data):
    """Allow only the controller's fixed, local, failure-only observations on COM1."""
    if not isinstance(data, dict) or data.keys() != SERVICES | READINESS | CHANNELS:
        return False
    for key in SERVICES:
        if data[key] is not None and (type(data[key]) is not int or not 1 <= data[key] <= 7):
            return False
    if any(data[key] is not None and type(data[key]) is not bool for key in READINESS):
        return False
    for key in CHANNELS:
        rows = data[key]
        if rows is None:
            continue
        if not isinstance(rows, list) or len(rows) > 4:
            return False
        for row in rows:
            if (not isinstance(row, dict) or row.keys() != {'id', 'status'}
                    or type(row['id']) is not int or not 0 <= row['id'] <= 0xffff
                    or (row['status'] is not None and
                        (type(row['status']) is not int or not 0 <= row['status'] <= 0xffffffff))):
                return False
    return True


def verify(inputs, desktop, result):
    if result.get('error') or result.get('cleanupError'):
        raise RuntimeError(result.get('error') or result['cleanupError'])
    data = inputs['smbWorkspace']
    nonce, sid = data['nonce'], desktop['sid']
    require(result['smbWorkspace'] == data and result['packageSha256'] == inputs['packageSha256']
            and data['controllerSha256'] == inputs['files']['smb_control.ps1']
            and set(data['harnesses']) == set(TARGETS)
            and all(data['harnesses'][target]['sha256'] == inputs['files'][target + '.exe'] for target in TARGETS),
            'Unexpected controller, package or test images')
    ready, connection = result['ready'], result['connection']
    attempts = result.get('probeOpenWinErrors')
    require(isinstance(attempts, list) and 1 <= len(attempts) <= OPEN_ATTEMPTS
            and all(type(code) is int for code in attempts)
            and attempts[-1] == 0 and all(code in STARTUP_ERRORS for code in attempts[:-1]),
            'Invalid UNC probe open history')
    require(ready['nonce'] == connection['nonce'] == nonce and ready['sid'] == connection['sid'] == sid
            and ready['controllerSid'] == 'S-1-5-18'
            and all(type(ready[k]) is int and ready[k] == 0
                    for k in ('controllerSession', 'adaptersBefore', 'defaultRoutes'))
            and type(ready['adapters']) is int and ready['adapters'] == 1
            and re.fullmatch(r'ROOT\\NET\\[0-9A-Fa-f]{4}', ready['loopId'])
            and ready['signed'] is True and ready['provider'].lower() == 'microsoft'
            and ready['inf'].lower() == 'netloop.inf' and ready['infSha256'] == LOOPBACK_INF
            and ready['ipv6Listener'] is True
            and all(ready[k] is True for k in ('temporary', 'encryptedShare', 'singleUser'))
            and connection['probeOpen'] is True and connection['encrypted'] is True and connection['dialect'] == '3.1.1'
            and result['probeMatched'] is True, 'Missing the isolated SMB 3.1.1 connection')
    done = result['finished']
    require(not done.get('error') and not done.get('cleanupError') and 'diagnostics' not in done
            and FAILURE_NUMBERS.isdisjoint(done) and done['nonce'] == nonce
            and done['loopId'] == ready['loopId']
            and all(type(done[k]) is int and done[k] == 0 for k in ('adaptersAfter', 'removalExit'))
            and all(done[field] is True for field in ('signalled', 'shareRemoved', 'scratchRemoved', 'loopRemoved'))
            and result['temporaryProfilesRemoved'] is True, 'SMB cleanup failed')
    observed = done['observation']
    require(observed['sessionDialect'] == '3.1.1'
            and observed.get('client') in ('[::1]', '::1')
            and type(observed['connections']) is int and observed['connections'] > 0
            and type(observed['encryptedConnections']) is int
            and observed['connections'] == observed['encryptedConnections'], 'No live SMB encryption evidence')
    require(set(result['tests']) == {'handles', *RECOVERY}, 'Incomplete SMB trial')
    for case, record in result['tests'].items():
        check_log(record, case, nonce)


def receipt(phase, nonce, seconds):
    end = time.monotonic() + seconds
    path = RUNTIME / f'smb-{phase}.json'
    while not path.is_file():
        if (RUNTIME / 'smb-finished.json').is_file():
            raise RuntimeError('Controller stopped before ' + phase)
        if time.monotonic() >= end:
            raise TimeoutError('No controller receipt for ' + phase)
        time.sleep(.2)
    data = json.loads(path.read_bytes())
    require(data['nonce'] == nonce, 'Different one-use SMB fixture')
    if phase == 'finished':
        # Preserve the probe error and cleanup flags even if the optional observer failed.
        if 'diagnostics' in data and not safe_diagnostics(data['diagnostics']):
            data['diagnostics'] = None
        for key in FAILURE_NUMBERS.intersection(data):
            if type(data[key]) is not int or not -(2**31) <= data[key] < 2**31:
                data[key] = None
    return data


@contextmanager
def held_probe(kernel, nonce, report):
    # The CRT maps several unrelated Windows failures to EINVAL. Keep the
    # native handle open through the controller observation and Rust tests.
    require(re.fullmatch(r'[a-f0-9]{32}', nonce), 'Invalid SMB fixture nonce')
    path = fr'\\localhost\IfwRustQa{nonce}$\probe.txt'
    pointer, dword = ctypes.c_void_p, ctypes.c_uint32
    kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, dword, dword, pointer, dword, dword, pointer]
    kernel.CreateFileW.restype = pointer
    kernel.ReadFile.argtypes = [pointer, pointer, dword, ctypes.POINTER(dword), pointer]
    kernel.ReadFile.restype = ctypes.c_int
    kernel.CloseHandle.argtypes = [pointer]
    kernel.CloseHandle.restype = ctypes.c_int
    attempts = report['probeOpenWinErrors'] = []
    deadline = time.monotonic() + 10
    while True:
        # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL.
        handle = kernel.CreateFileW(path, 0x80000000, 1, None, 3, 0x80, None)
        if handle != pointer(-1).value:
            attempts.append(0)
            break
        code = ctypes.get_last_error()
        attempts.append(code)
        if code not in STARTUP_ERRORS or len(attempts) >= OPEN_ATTEMPTS or time.monotonic() + 1 > deadline:
            raise RuntimeError(f'UNC probe CreateFileW failed (WinError {code}, attempt {len(attempts)})')
        time.sleep(1)
    try:
        buffer = ctypes.create_string_buffer(100)
        count = dword()
        if not kernel.ReadFile(handle, buffer, len(buffer), ctypes.byref(count), None):
            raise RuntimeError(f'UNC probe ReadFile failed (WinError {ctypes.get_last_error()})')
        require(buffer.raw[:count.value] == ('ifw-synthetic-' + nonce).encode(), 'Different synthetic marker')
        report['probeMatched'] = True
        yield
    finally:
        if not kernel.CloseHandle(handle):
            raise RuntimeError(f'UNC probe CloseHandle failed (WinError {ctypes.get_last_error()})')


def exercise(data, report):
    nonce = data['nonce']
    require(re.fullmatch(r'[a-f0-9]{32}', nonce), 'Invalid SMB fixture nonce')
    report['ready'] = receipt('ready', nonce, 180)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenEventW.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_wchar_p]
    kernel.OpenEventW.restype = ctypes.c_void_p
    event = kernel.OpenEventW(2, 0, 'Global\\IFWSmbDone' + nonce)
    if not event:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        with held_probe(kernel, nonce, report):
            connection = report['connection'] = receipt('connection', nonce, 155)
            require(connection['probeOpen'] is True and connection['encrypted'] is True
                    and connection['dialect'] == '3.1.1' and connection['sid'] == report['ready']['sid'],
                    'Expected the held encrypted SMB 3.1.1 connection')
            with tempfile.TemporaryDirectory(dir=r'C:\ifw-ui', prefix='smb-run-') as name:
                env = dict(os.environ, TEMP=name, TMP=name, TMPDIR=name, RUNNER_TEMP=str(RUNTIME),
                           IFW_RUST_SMB_FIXTURE=nonce, IFW_RUST_REQUIRE_WINDOWS_SHORT_NAME='1', RUST_BACKTRACE='0')
                for case in ('handles', *RECOVERY):
                    target = 'handles' if case == 'handles' else 'recovery_set'
                    program = HERE / (target + '.exe')
                    require(digest(program) == data['harnesses'][target]['sha256'], 'Wrong native test image')
                    args = [] if case == 'handles' else ['--ignored', '--exact', 'settings_apply_windows::' + case]
                    trial = subprocess.run([program, '--test-threads=1', '--show-output', *args], env=env, cwd=name,
                                           timeout=180, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                           encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW)
                    report['tests'][case] = dict(exit=trial.returncode, log=trial.stdout[-32000:])
            report['temporaryProfilesRemoved'] = not Path(name).exists()
    finally:
        try:
            if not kernel.SetEvent(ctypes.c_void_p(event)):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            kernel.CloseHandle(ctypes.c_void_p(event))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(os.name == 'nt' and platform.machine().upper() == 'AMD64' and not ctypes.windll.shell32.IsUserAnAdmin()
            and os.environ.get('COMPUTERNAME', '').upper() == 'IFW-DESKTOP-QA' and os.getlogin().lower() == 'ifw-ui'
            and 'IFW_RUST_SMB_FIXTURE' not in os.environ and not os.getenv('GITHUB_ACTIONS')
            and args.editor == Path(r'C:\ifw-ui\app\immich-folder-watch.exe')
            and args.output == Path(r'C:\ifw-ui\result-1.json'), 'Requires a fresh standard-user disposable Windows desktop')
    job = json.loads((HERE / 'manifest.json').read_bytes())
    pair = {name: digest(args.editor.with_name(name)) for name in ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe')}
    require(job['mode'] == 'smb-loopback' and job['packageExecutables'] == pair
            and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision'],
            'Mismatched package or desktop task')
    data = job['smbWorkspace']
    report = dict(smbWorkspace=data, sourceRevision=job['sourceRevision'], packageSha256=job['packageSha256'],
                  sha256=pair, standardUser=True, architecture=platform.machine(), tests={})
    try:
        exercise(data, report)
    except Exception as error:
        report['error'] = f'{type(error).__name__}: {error}'[:700]
    try:
        report['finished'] = receipt('finished', data['nonce'], 180)
    except Exception as error:
        report['cleanupError'] = str(error)[:700]
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(report, output, separators=(',', ':'))


if __name__ == '__main__':
    main()
