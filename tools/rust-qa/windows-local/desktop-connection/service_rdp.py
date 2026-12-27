"""One RDP client for the opt-in disposable Windows service migration trial."""
from contextlib import contextmanager
from pathlib import PureWindowsPath
import re
import shutil
import socket
import subprocess


def failure_before_shutdown(client_exit, observer_failed, requested):
    if client_exit is not None:
        return f'The private RDP client exited before the guest result (status {client_exit}).'
    if observer_failed and requested:
        return 'The operator ended the RDP trial after the recorded guest observer failure.'
    return None


def forward(monitor):
    def hmp(command):
        return monitor.call('human-monitor-command', {'command-line': command})

    for _ in range(8):
        with socket.socket() as empty:
            empty.bind(('127.0.0.1', 0))
            port = empty.getsockname()[1]
        if hmp(f'hostfwd_add ifwrdp tcp:127.0.0.1:{port}-10.0.2.15:3389').strip():
            continue  # Another process may have acquired the candidate port.
        rows = hmp('info usernet')
        pattern = rf'TCP\[HOST_FORWARD\]\s+\d+\s+127\.0\.0\.1\s+{port}\s+10\.0\.2\.15\s+3389\b'
        if not re.search(pattern, rows):
            hmp(f'hostfwd_remove ifwrdp tcp:127.0.0.1:{port}')
            raise RuntimeError('QEMU did not confirm the requested local RDP forwarding rule.')
        return port
    raise RuntimeError('Could not allocate a private local RDP forwarding rule.')


@contextmanager
def client(monitor, root, desktop, password):
    fingerprint = desktop['rdpCertificateSha256']
    if not re.fullmatch(r'[0-9A-Fa-f]{64}', fingerprint) or not password:
        raise ValueError('Missing guest certificate fingerprint or disposable login.')
    program = shutil.which('sdl-freerdp')
    if not program:
        raise RuntimeError('The local RDP observer requires sdl-freerdp.')
    port = forward(monitor)
    try:
        home = root / 'rdp-client'
        home.mkdir(mode=0o700)
        env = {'PATH': '/usr/bin:/bin', 'HOME': str(home), 'XDG_RUNTIME_DIR': str(home),
               'XDG_CONFIG_HOME': str(home), 'XDG_CACHE_HOME': str(home), 'LANG': 'C.UTF-8',
               'SDL_VIDEODRIVER': 'dummy', 'SDL_VIDEO_DRIVER': 'dummy', 'SDL_RENDER_DRIVER': 'software',
               'SDL_AUDIODRIVER': 'dummy'}
        args = [program, f'/v:127.0.0.1:{port}', '/u:ifw-ui', '/d:IFW-DESKTOP-QA', '/from-stdin:force',
                f'/cert:fingerprint:sha256:{fingerprint.lower()}', '-sdl-connection-dialog', '-clipboard', '/size:1024x768']
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env) as proc:
            try:
                proc.stdin.write(password.encode('ascii') + b'\n')
                proc.stdin.close()
                yield proc
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
    finally:
        try:
            monitor.call('human-monitor-command', {'command-line': f'hostfwd_remove ifwrdp tcp:127.0.0.1:{port}'})
        except (EOFError, OSError):
            pass  # The guest may already have shut down and released the listener.


def verify_workers(inputs, desktop, check):
    evidence = desktop['transfer']['writerHandover']
    binding = evidence['binding']
    expected = PureWindowsPath(check['remote']['profile']).parent / 'immich-folder-watch-imported'
    assert PureWindowsPath(binding['profile']) == expected == PureWindowsPath(desktop['destination'])
    assert PureWindowsPath(desktop['selection']['path']) == expected
    assert re.fullmatch('[a-f0-9]{64}', binding['selection']) and binding['selection'] == desktop['selection']['selection']
    assert binding['revision'] == inputs['revision']
    assert binding['workerSha256'] == inputs['files']['app/immich-folder-watch-worker.exe']
    assert binding['observerSha256'] == inputs['msiBuildInputs']['service_rdp_workers.py']
    locks = binding['locks']
    assert len(locks) == 2 and locks[0] != locks[1]
    assert all(re.fullmatch('[a-f0-9]+:[1-9a-f][a-f0-9]*', name) for name in locks)
    assert locks[0].split(':')[0] == locks[1].split(':')[0]
    for role, participant in (('upload', 'console'), ('rdpDenied', 'remote'), ('rdp', 'remote'),
                              ('consoleDenied', 'console'), ('restart', 'console')):
        row = evidence[role]
        assert type(row['pid']) is int and row['pid'] > 0
        assert type(row['session']) is int and row['session'] == check[participant]['session']
        assert type(row['exit']) is int
        if role.endswith('Denied'):
            assert row['exit'] == 1 and row['busy'] is True
            assert row['before'] == row['after'] == [33, 33]
        else:
            assert type(row['unchanged']) is int and row['unchanged'] > 0
            assert row['exit'] == 0 and row['held'] == [33, 33] and row['released'] == [0, 0]
            assert all(type(code) is int for code in row['released'])
    # Windows may reuse a PID after exit. Only simultaneous PIDs must differ.
    assert evidence['upload']['pid'] != evidence['rdpDenied']['pid']
    assert evidence['rdp']['pid'] != evidence['consoleDenied']['pid']


def verify(inputs, desktop, result, *, legacy=False):
    check = result['firstStart']['enabled']['otherSession']
    console, remote = check['console'], check['remote']
    assert console['protocol'] == 0 and remote['protocol'] == 2
    assert console['state'] == remote['state'] == remote['consoleStateDuringAttempt'] == 0
    assert console['session'] == desktop['session'] == remote['consoleSession'] != remote['session']
    assert console['sid'] == remote['sid'] == desktop['sid'] and not (console['admin'] or remote['admin'])
    assert console['explorer'] == desktop['explorer'] != remote['explorer'] and remote['explorer'] > 0
    assert remote['consoleEditor'] == check['editorStillOpen'] == result['firstStart']['enabled']['editorPid']
    assert remote['migrationPid'] > 0 and remote['migrationPid'] != remote['consoleEditor']
    assert remote['migrationSession'] == remote['session'] and type(remote['exit']) is int and remote['exit'] != 0
    assert remote['blockedByOpenEditor'] is True
    assert remote['revision'] == inputs['revision'] and remote['editorSha256'] == inputs['files']['app/immich-folder-watch.exe']
    assert PureWindowsPath(remote['editor']) == PureWindowsPath(result['firstStart']['enabled']['editor'])
    assert remote['profile'] == result['firstStart']['defaultSelection']['path']
    assert check['before'] == check['after'] and check['before']['loginCount'] == 0
    for key in (r'active\config.yaml', r'active\sync-state.db'):
        assert re.fullmatch(r'[A-Fa-f0-9]{64}', check['before'][key])
    assert result['desktop']['migrated']['exit'] == result['desktop']['repeat']['exit'] == 0
    assert result['desktop']['transfer']['upload'] == result['desktop']['transfer']['restart']
    if legacy:
        assert 'service_rdp_workers.py' not in inputs.get('msiBuildInputs', {})
        assert 'writerHandover' not in result['desktop']['transfer']
    else:
        verify_workers(inputs, result['desktop'], check)
