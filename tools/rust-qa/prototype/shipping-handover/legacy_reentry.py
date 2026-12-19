"""Observe signed 3.0.4 re-entry while an imported Linux profile owns the original YAML."""
from contextlib import contextmanager, ExitStack
import ctypes
import errno
import fcntl
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import time
from unittest.mock import patch


OPEN = 0x20
ACCESS = 0x01
WRITES = 0x02 | 0x04 | 0x08 | 0x40 | 0x80 | 0x100 | 0x200
INVALID = 0x400 | 0x800 | 0x2000 | 0x4000 | 0x8000
SCAN = 'Persistent reconciliation for uploadAll queued 0 changed file(s)'


def identity(path):
    item = path.stat()
    return [item.st_dev, item.st_ino]


def stamp(path):
    info = path.lstat()
    return dict(device=info.st_dev, inode=info.st_ino, size=info.st_size, mode=info.st_mode,
                links=info.st_nlink, mtimeNs=info.st_mtime_ns, ctimeNs=info.st_ctime_ns)


def defaults(text):
    line = ' '.join(text.lower().split())
    return 'configuration could not be loaded' in line and 'default values' in line


def refused_footer(display, xid):
    from retired_yaml import footer, words

    image, _ = footer(display, xid)
    if defaults(' '.join(r['text'] for r in words(image))):
        image.save('/qa/blocked-footer.png')
        return True
    return False


def summarize(data, name):
    offset = 0
    masks = []
    while offset < len(data):
        _, mask, _, size = struct.unpack_from('=iIII', data, offset)
        offset += 16
        if mask & INVALID or offset + size > len(data):
            raise RuntimeError('Lost original YAML observations')
        if data[offset:offset+size].rstrip(b'\0') == name:
            masks.append(mask)
        offset += size
    return dict(opened=any(m & OPEN for m in masks), read=any(m & ACCESS for m in masks),
                written=any(m & WRITES for m in masks), masks=masks)


@contextmanager
def observe(config, result):
    # Watch the directory so replacing the original inode is visible too.
    # No observer hashes or reads the YAML until the observation has ended.
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), 'inotify_init1')
    try:
        if libc.inotify_add_watch(fd, os.fsencode(config.parent), OPEN | ACCESS | WRITES | 0xc00) < 0:
            error = ctypes.get_errno()
            if error != errno.ENOSPC:
                raise OSError(error, 'inotify_add_watch')
            # The host may have exhausted the UID's watch quota. Require a
            # visible load failure instead of inferring denial from silence.
            result.update(observer='desktop', inotifyErrno=error)
            yield
            return
        result['observer'] = 'inotify'
        try:
            yield
        finally:
            data = bytearray()
            while True:
                try:
                    data += os.read(fd, 65536)
                except BlockingIOError:
                    break
            result.update(summarize(data, os.fsencode(config.name)))
    finally:
        os.close(fd)


def shared_denied(config):
    with config.open('rb') as other:
        try:
            fcntl.flock(other, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


@contextmanager
def model(config):
    with config.open('rb') as file:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield lambda: os.path.samestat(os.fstat(file.fileno()), config.stat())
        finally:
            fcntl.flock(file, fcntl.LOCK_UN)


def settings(draft, media, peer, key):
    return dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=key,
                allowInsecureHttp=True, batchIntervalSeconds=1,
                sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])


@contextmanager
def watching(root, config, rust, runtime, shipping, report):
    from retired_yaml import api
    from same_profile import worker
    from session import wait_for

    media = root/'rust-empty'
    media.mkdir()
    with api('unused-rust') as (peer, key), ExitStack() as stack:
        assert peer.server_port != shipping.server_port
        with patch.dict(os.environ, XDG_RUNTIME_DIR=str(runtime)):
            draft, = worker(rust, 'describe')
            saved, = worker(rust, 'save', draft=settings(draft, media, peer, key))
            reopened, = worker(rust, 'describe')
        for actual in (saved, reopened):
            assert actual['serverUrl'] == f'http://127.0.0.1:{peer.server_port}/api'
            source, = actual['sources']
            assert source['path'] == str(media) and source['mode'] == 'uploadAll'
        assert not any(media.iterdir())
        app = subprocess.Popen([*rust, 'watch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=stack.enter_context((root/'rust-watch.log').open('xb')),
                               env=dict(os.environ, XDG_RUNTIME_DIR=str(runtime)))
        def stop():
            try:
                pending, _ = app.communicate(b'stop\n' if app.poll() is None else None, timeout=30)
            except subprocess.TimeoutExpired:
                app.kill()
                app.wait(timeout=5)
                raise
            assert app.returncode == 0 and not peer.uploads and not any(media.iterdir())
            assert all(json.loads(row)['failed'] == 0 for row in pending.splitlines())
            report['watchExit'] = app.returncode
        stack.callback(stop)
        assert select.select([app.stdout], [], [], 20)[0] and app.poll() is None
        first = json.loads(app.stdout.readline())
        assert first['failed'] == first['uploaded'] == first['downloaded'] == 0
        proc = Path('/proc')/str(app.pid)
        assert (proc/'exe').samefile('/worker')

        def holds():
            assert app.poll() is None
            for file in (proc/'fd').iterdir():
                try:
                    if file.samefile(config):
                        lines = (proc/'fdinfo'/file.name).read_text().splitlines()
                        if any(line.startswith('lock:') and 'FLOCK' in line and 'WRITE' in line for line in lines):
                            return True
                except FileNotFoundError:
                    continue
            return False

        wait_for(holds, 4, 'The imported watcher did not hold an exclusive flock on the donor')
        with patch.dict(os.environ, XDG_RUNTIME_DIR=str(runtime)):
            explicit, = worker(rust, 'describe')
            selected, = worker(['/worker'], 'describe')
        # The first scan appends activity after the stopped profile was read.
        for observed in (reopened, explicit, selected):
            observed.pop('activity')
        assert explicit == selected == reopened
        assert holds() and shared_denied(config)
        report.update(watchPid=app.pid, separateSourceAndPeer=True, exclusiveFd=True,
                      selectedWhileLocked=True)
        yield holds


def verify(result, mode):
    assert result['mode'] == mode and result['importConfirmed'] is True and result['uploads'] == 0
    assert result['separateDatabases'] is True
    for stage in ('before', 'locked', 'released'):
        item = result[stage]
        denied = stage == 'locked'
        assert item['sharedDenied'] is denied and item['reconciled'] is not denied
        assert item['sameConfig'] and item['separateRuntime']
        assert item['stampBefore'] == item['stampAfter'] == result['originalStamp']
        if item['observer'] == 'inotify':
            assert item['opened'] is True and item['read'] is not denied and not item['written']
        else:
            assert item['observer'] == 'desktop' and item['inotifyErrno'] == errno.ENOSPC
            assert not {'read', 'written', 'opened', 'masks'}.intersection(item)
            if denied:
                assert item['defaultsOpened'] is True
        assert item['quit'] == 0
    assert result['locked']['requests'] == 0 and result['locked']['unchangedDatabase']
    assert result['locked']['heldThroughout'] is True
    if mode == 'worker':
        assert result['exclusiveFd'] and result['separateSourceAndPeer'] and result['watchExit'] == 0
        assert result['selectedWhileLocked'] is True
        assert result['sameReceiptWhileStopped'] is True and result['repeatRefusedWhileWatching'] is True


def trial(root, profile, launch, ref, pins, report):
    from flatpak_fixture import setup_command
    from observe_apphost import output
    from retired_yaml import api, files
    from run import sha
    from same_profile import worker
    from session import wait_for

    if not __debug__ or Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/run/user/0':
        raise RuntimeError('Run through the isolated shipping handover driver')
    mode = pins['legacyReentry']
    assert mode in ('model', 'worker') and sha(Path('/worker')) == pins['workerSha256']
    report.update(mode=mode)
    media, runtime = root/'media', Path('/tmp/portable-runtime')
    media.mkdir()
    runtime.mkdir(mode=0o700)
    assert not runtime.samefile(os.environ['XDG_RUNTIME_DIR'])
    profile.mkdir(mode=0o700, parents=True)
    config, state = profile/'config.yaml', profile/'sync-state.db'
    destination = root/'portable'
    rust = ['/worker', '--profile', str(destination)]

    with api('unused-signed') as (peer, key):
        seed = root/'seed'
        setup = ['/worker', '--profile', str(seed)]
        draft, = worker(setup, 'describe')
        worker(setup, 'save', draft=settings(draft, media, peer, key))
        config.write_bytes((seed/'active/config.yaml').read_bytes())
        original = identity(config), sha(config)
        report.update(configSha256=original[1], configIdentity=original[0], portableRuntime=identity(runtime),
                      originalStamp=stamp(config))

        def signed(index, label, owns=None):
            data = report[label] = {}
            log = Path('/qa')/f'desktop-{index}.log'
            seen = len(peer.requests)
            data['sharedDenied'] = shared_denied(config)
            assert data['sharedDenied'] == bool(owns)
            assert not any(media.iterdir()) and (not owns or owns())
            data['stampBefore'] = stamp(config)
            with observe(config, data), launch(profile, media) as (display, xid, session):
                proc = Path('/proc')/str(session['gui']['pid'])
                assert (proc/'root'/str(config).lstrip('/')).samefile(config)
                data['separateRuntime'] = session['directoryIdentity']['XDG_RUNTIME_DIR'] != identity(runtime)
                assert data['separateRuntime']
                if owns:
                    # The error appears below the ordinary buttons, moving Quit.
                    session['useVisibleFooter'] = True
                    if data['observer'] == 'desktop':
                        data['defaultsOpened'] = wait_for(lambda: refused_footer(display, xid), 18,
                                                         'Missing signed configuration load error')
                    else:
                        time.sleep(3)
                    assert owns()
                else:
                    wait_for(lambda: SCAN in log.read_text(errors='replace'), 25, 'No signed empty scan')
            data.update(quit=session['exit'], reconciled=SCAN in log.read_text(errors='replace'),
                        stampAfter=stamp(config) if config.exists() else None,
                        sameConfig=config.is_file() and (identity(config), sha(config)) == original,
                        requests=len(peer.requests)-seen)
            assert not any(media.iterdir()) and not peer.uploads

        signed(1, 'before')
        assert report['before']['reconciled'] and report['before']['sameConfig']
        setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', ref])
        assert not output(['flatpak', '--user', 'list', '--app', '--columns=ref'])
        with patch.dict(os.environ, XDG_RUNTIME_DIR=str(runtime)):
            receipt, = worker(rust, 'import-legacy', profile)
        record = receipt['importedProfile']
        assert not receipt['alreadyImported'] and record['destination'] == str(destination)
        assert json.loads((destination/'legacy-import.json').read_bytes()) == record
        assert not (destination/'active'/state.name).samefile(state)
        assert not (destination/'active'/config.name).samefile(config)
        assert (identity(config), sha(config)) == original
        report.update(importConfirmed=True, separateDatabases=True)
        if mode == 'worker':
            with patch.dict(os.environ, XDG_RUNTIME_DIR=str(runtime)):
                repeated, = worker(rust, 'import-legacy', profile)
            assert repeated['alreadyImported'] is True and repeated['importedProfile'] == record
            report['sameReceiptWhileStopped'] = True
        guard = model(config) if mode == 'model' else watching(root, config, rust, runtime, peer, report)
        with guard as owns:
            assert owns() and shared_denied(config)
            if mode == 'worker':
                original_files = files(profile)
                attempt = subprocess.run([*rust, 'import-legacy', profile], capture_output=True,
                                         timeout=30, env=dict(os.environ, XDG_RUNTIME_DIR=str(runtime)))
                assert attempt.returncode == 1 and not attempt.stdout
                reason = json.loads(attempt.stderr)['error']
                assert reason == ('The original settings are in use. Stop monitoring and close both '
                                  'applications before repeating the import.')
                assert owns() and files(profile) == original_files
                assert json.loads((destination/'legacy-import.json').read_bytes()) == record
                report['repeatRefusedWhileWatching'] = True
                report['repeatError'] = reason
            setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps',
                           '--no-related', '--bundle', '/original.flatpak'])
            assert output(['flatpak', '--user', 'info', '--show-commit', ref]) == pins['ostree']
            original_files = files(profile)
            signed(2, 'locked', owns)
            data = report['locked']
            data.update(heldThroughout=owns() and shared_denied(config),
                        unchangedDatabase=files(profile) == original_files)
        if not data['sameConfig'] or not data['unchangedDatabase']:
            raise RuntimeError('The signed application changed the original files while the lock was held')
        signed(3, 'released')
        report['uploads'] = len(peer.uploads)
        verify(report, mode)
