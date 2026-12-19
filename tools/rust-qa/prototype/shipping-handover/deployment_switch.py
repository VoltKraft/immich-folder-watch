"""Observe the old deployment's live kernel lock across a private Flatpak update."""
from contextlib import closing, contextmanager
import errno
import fcntl
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import threading

from flatpak_fixture import setup_command
from observe_apphost import output
from run import APP, sha
from session import wait_for


OUT = Path('/qa')
REPO = Path('/tmp/release-switch-repo')
REF = f'app/{APP}/x86_64/master'
REMOTE = 'offline-switch-test'


def install_original():
    setup_command(['ostree', f'--repo={REPO}', 'init', '--mode=archive'])
    setup_command(['flatpak', 'build-import-bundle', str(REPO), '/original.flatpak'])
    setup_command(['flatpak', '--user', 'remote-add', '--no-gpg-verify', REMOTE, REPO.as_uri()])
    setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', REMOTE, REF])


def stage_candidate(old_files):
    stage = Path('/tmp/switch-build')
    (stage / 'files/bin').mkdir(parents=True)
    (stage / 'export').mkdir()
    metadata = (old_files.parent / 'metadata').read_text()
    command = 'command=immich-folder-watch\n'
    assert metadata.count(command) == 1 and APP in metadata
    (stage / 'metadata').write_text(metadata.replace(command, 'command=immich-folder-watch-worker\n'))
    shutil.copy2('/worker', stage / 'files/bin/immich-folder-watch-worker')
    setup_command(['flatpak', 'build-export', '--disable-sandbox', '--arch=x86_64', str(REPO), str(stage), 'master'])
    return output(['ostree', f'--repo={REPO}', 'rev-parse', REF])


@contextmanager
def generation_lock(fd):
    command = ['unshare', '--user', '--map-user=1000', '--map-group=1000', 'setpriv', '--no-new-privs',
               sys.executable, '-B', '/prototype/shipping-handover/deployment_lock.py', str(fd)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          pass_fds=(fd,), text=True) as child:
        line = child.stdout.readline()
        if not line:
            raise RuntimeError('Standard-user deployment observer failed: ' + child.stderr.read())
        try:
            yield json.loads(line)
        finally:
            child.stdin.write('release\n')
            child.stdin.flush()
            assert child.wait(timeout=5) == 0, child.stderr.read()


def identity(fd):
    st = os.fstat(fd)
    return {'device': st.st_dev, 'inode': st.st_ino, 'owner': st.st_uid, 'mode': oct(st.st_mode & 0o777)}


def blocked_launch(command, log):
    process = subprocess.run(command, capture_output=True, text=True, timeout=12)
    (OUT / log).write_text(process.stderr)
    assert process.returncode != 0 and '/app/.ref' in process.stderr and os.strerror(errno.EAGAIN) in process.stderr, process.stderr
    return process.returncode


def run_new_worker(command, profile):
    assert not profile.exists()
    reply = json.loads(subprocess.check_output([*command, '--profile', str(profile), 'describe'], timeout=15))
    assert Path(reply['profile']) == profile and (profile / 'active/config.yaml').is_file() and reply['sources'] == []


def run(root, profile, launch, exe, pins, desktop):
    fixture = runpy.run_path('/prototype/worker_flow.py')
    media = root / 'media'
    media.mkdir()
    seed = root / 'seed'
    seed_args = ['/worker', '--profile', str(seed)]
    def worker(action, draft=None):
        return json.loads(subprocess.run([*seed_args, action], text=True, input=json.dumps(draft) if draft else None,
                                         check=True, capture_output=True, timeout=15).stdout)

    def rows():
        with closing(sqlite3.connect((profile / 'sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
            return db.execute('SELECT relative_path, status FROM sync_entries ORDER BY relative_path').fetchall()

    def query_old(fd):
        with generation_lock(fd) as state:
            assert state['errno'] in (errno.EACCES, errno.EAGAIN) and state['conflictingLockType'] == fcntl.F_RDLCK, state
            return state

    old_files = exe.parents[2]
    old_marker = old_files / '.ref'
    base = old_files.parent.parent
    assert base.joinpath('active').resolve(strict=True) == old_files.parent
    result = {'oldCommit': pins['ostree'], 'flatpak': output(['flatpak', '--version']),
              'bubblewrap': output(['bwrap', '--version']), 'installedRef': REF}
    desktop['deploymentSwitch'] = result
    candidate_commit = stage_candidate(old_files)
    assert candidate_commit != pins['ostree']
    result['newCommit'] = candidate_commit
    with ThreadingHTTPServer(('127.0.0.1', 0), fixture['Peer']) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            settings = worker('describe')
            worker('save', dict(settings, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=fixture['KEY'],
                                allowInsecureHttp=True, batchIntervalSeconds=1, sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}]))
            worker('scan')
            profile.mkdir(parents=True)
            for name in ('config.yaml', 'sync-state.db'):
                shutil.copy2(seed / 'active' / name, profile / name)
            initial = {k: sha(profile / k) for k in ('config.yaml', 'sync-state.db')}
            assert not rows()
            # Retain an FD for the positively identified predecessor before changing the active symlink.
            fd = os.open(old_marker, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            try:
                result['oldMarker'] = identity(fd)
                command = ['flatpak', 'run', '--user', '--arch=x86_64', '--branch=master', APP]
                alt = profile.parent / 'alternate-runtime'
                alt.mkdir(mode=0o700)
                with generation_lock(fd) as held_lock:
                    assert held_lock['errno'] is None
                    result['beforeFirstLaunch'] = held_lock
                    result['priorLaunchExcluded'] = []
                    for suffix, arguments in [('ordinary', command), ('alternate', [*command[:-1], '--env=XDG_RUNTIME_DIR=' + str(alt), APP])]:
                        exit_code = blocked_launch(arguments, 'blocked-' + suffix + '-launch.log')
                        assert {k: sha(profile / k) for k in initial} == initial and not peer.uploads
                        result['priorLaunchExcluded'].append({'launch': suffix, 'exit': exit_code})
                (media / 'before.jpg').write_bytes(b'original before Flatpak update')
                with launch(profile, media):
                    wait_for(lambda: rows() == [('before.jpg', 0)] and peer.uploads == [b'original before Flatpak update'],
                             30, 'original installed sync before update')
                    session = desktop['desktopSessions'][-1]
                    pid = session['gui']['pid']
                    assert os.path.samestat(os.stat(f'/proc/{pid}/root/app/.ref'), os.fstat(fd))
                    result['oldRunning'] = query_old(fd)
                    assert result['oldRunning']['conflictingOwnerPid'] == session['sandbox']['pid'] == session['gui']['parent']
                    setup_command(['flatpak', '--user', 'update', '--noninteractive', '--no-deps', '--no-related', REF])
                    active = base.joinpath('active').resolve(strict=True)
                    assert active.name == candidate_commit and output(['flatpak', '--user', 'info', '--show-commit', REF]) == candidate_commit
                    assert sha(active / 'files/bin/immich-folder-watch-worker') == pins['workerSha256']
                    assert sha(Path(f'/proc/{pid}/exe')) == desktop['apphost']
                    assert os.path.samestat(os.stat(f'/proc/{pid}/root/app/.ref'), os.fstat(fd))
                    result['oldRunningAfterAtomicUpdate'] = query_old(fd)
                    assert result['oldRunningAfterAtomicUpdate']['conflictingOwnerPid'] == session['sandbox']['pid']
                    newfd = os.open(active / 'files/.ref', os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
                    try:
                        result['newMarker'] = identity(newfd)
                        assert not os.path.samestat(os.fstat(fd), os.fstat(newfd))
                        with generation_lock(newfd) as locked_current:
                            result['currentDeploymentOnlyLock'] = locked_current
                            assert locked_current['errno'] is None
                            assert query_old(fd)['conflictingOwnerPid'] == session['sandbox']['pid']
                    finally:
                        os.close(newfd)
                    run_new_worker(command, profile.parent / 'separate-prototype')
                    assert query_old(fd)['conflictingOwnerPid'] == result['oldRunning']['conflictingOwnerPid']
                    (media / 'after.jpg').write_bytes(b'original after Flatpak update')
                    wait_for(lambda: rows() == [('after.jpg', 0), ('before.jpg', 0)] and peer.uploads == [b'original before Flatpak update', b'original after Flatpak update'],
                             30, 'old shipping worker sync after new deployment launch')
                    result['newRustStartedOnSeparateProfile'] = True
                    result['oldWorkerRowsAfterNewLaunch'] = rows()
                    result['oldProfileConfigSha256'] = sha(profile / 'config.yaml')
                    assert result['oldProfileConfigSha256'] == initial['config.yaml']
                with generation_lock(fd) as drained:
                    result['oldGenerationAfterQuit'] = drained
                    assert drained['errno'] is None
                # Reinstall the predecessor through Flatpak's transaction. Select the actual
                # resulting .ref rather than trusting a commit ID to name the earlier inode.
                update = ['flatpak', '--user', 'update', '--noninteractive', '--no-deps', '--no-related']
                setup_command([*update, '--commit=' + pins['ostree'], REF])
                reverted = (base / 'active').resolve(strict=True)
                assert reverted.name == pins['ostree']
                assert sha(reverted / 'files/lib/immich-folder-watch/immich-folder-watch') == desktop['apphost']
                restored_fd = os.open(reverted / 'files/.ref', os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
                try:
                    result['redeployedOldMarker'] = identity(restored_fd)
                    result['sameMarkerOnDowngrade'] = os.path.samestat(os.fstat(restored_fd), os.fstat(fd))
                    with generation_lock(restored_fd) as before_switch:
                        assert before_switch['errno'] is None
                        result['continuousPredecessorLease'] = before_switch
                        blocked_launch(command, 'blocked-before-update.log')
                        setup_command([*update, REF])
                        assert (base / 'active').resolve(strict=True).name == candidate_commit
                        run_new_worker(command, profile.parent / 'separate-after-guarded-update')
                        with generation_lock(restored_fd) as competing:
                            assert competing['errno'] in (errno.EACCES, errno.EAGAIN)
                            assert competing['conflictingLockType'] == fcntl.F_WRLCK
                            result['predecessorStillExclusiveAfterRustStart'] = competing
                        assert rows() == [tuple(row) for row in result['oldWorkerRowsAfterNewLaunch']]
                        assert sha(profile / 'config.yaml') == initial['config.yaml'] and len(peer.uploads) == 2
                    with generation_lock(restored_fd) as released:
                        assert released['errno'] is None
                        result['predecessorReleased'] = released
                finally:
                    os.close(restored_fd)
            finally:
                os.close(fd)
        finally:
            peer.shutdown()
            thread.join()
    return result
