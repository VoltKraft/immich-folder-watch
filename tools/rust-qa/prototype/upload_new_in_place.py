"""Compare live uploadNew writes and metadata-only events on Linux with signed .NET 3.0.4."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlapping_uploads as shared
from native_watch_container import IMAGE
from upload_new_replacement import settled
from upload_queue_order import state, wait, worker_session


STAMP = 1_720_000_000_000_000_000
BEFORE = {'edited.jpg': b'AAAA', 'chmod.jpg': b'MODE', 'utime.jpg': b'TIME',
          'read.jpg': b'READ', 'opened-rw.jpg': b'OPEN', 'untouched.jpg': b'STAY',
          'external-unlink.jpg': b'LINK'}
ORIGINALS = {**BEFORE, 'edited.jpg': b'BBBB', 'arrival.jpg': b'NEW1',
             'after-events.jpg': b'NEW2', 'after-restart.jpg': b'NEW3'}
HERE = Path(__file__).resolve().parent


def identity(path):
    info = path.stat()
    return dict(device=info.st_dev, inode=info.st_ino, size=info.st_size, mtimeNs=info.st_mtime_ns)


def registered_child(command, directory):
    # worker_session directly spawns this command. Only stop a child of this test thread
    # after checking its full argv and its inotify registration for the source directory.
    argv = b'\0'.join(os.fsencode(arg) for arg in command) + b'\0'
    source = directory.stat()
    # fdinfo prints the kernel dev_t (20 minor bits), not libc's st_dev encoding.
    device = os.major(source.st_dev) << 20 | os.minor(source.st_dev)
    for pid in Path('/proc/thread-self/children').read_text().split():
        process = Path('/proc') / pid
        try:
            if (process / 'cmdline').read_bytes() != argv:
                continue
            for fd in (process / 'fdinfo').iterdir():
                for line in fd.read_text().splitlines():
                    if line.startswith('inotify wd:'):
                        fields = dict(item.split(':', 1) for item in line.split()[1:])
                        if int(fields['ino'], 16) == source.st_ino and int(fields['sdev'], 16) == device:
                            return dict(pid=int(pid), inode=source.st_ino, kernelDevice=device, mask=fields['mask'])
        except FileNotFoundError:
            continue
    return None


def make_changes(pid, media):
    # Kernel events accumulate while *all* watcher threads are stopped. Neither
    # watcher can sample the temporary mtime between the write and its restoration.
    os.kill(pid, signal.SIGSTOP)
    child, status = os.waitpid(pid, os.WUNTRACED)
    assert child == pid and os.WIFSTOPPED(status) and os.WSTOPSIG(status) == signal.SIGSTOP
    try:
        with (media / 'edited.jpg').open('r+b', buffering=0) as stream:
            assert stream.write(ORIGINALS['edited.jpg']) == len(BEFORE['edited.jpg'])
            os.utime(stream.fileno(), ns=(STAMP, STAMP))
        assert stat.S_IMODE((media / 'chmod.jpg').stat().st_mode) == 0o644
        (media / 'chmod.jpg').chmod(0o600)
        os.utime(media / 'utime.jpg', ns=(STAMP, STAMP))
        assert (media / 'read.jpg').read_bytes() == BEFORE['read.jpg']
        with (media / 'opened-rw.jpg').open('r+b'):
            pass
        # A name outside this inotify subscription shares the file identity.
        # Removing only that name updates ctime and the link count of the original.
        (media.parent / 'outside-link.jpg').unlink()
        (media / 'arrival.jpg').write_bytes(ORIGINALS['arrival.jpg'])
    finally:
        os.kill(pid, signal.SIGCONT)


def trial(root, *, shipping, expect_older):
    root.mkdir()
    media = root / 'Pictures'
    media.mkdir()
    profile = root / 'profile'
    worker = Path('/inputs/worker')
    for name, body in BEFORE.items():
        path = media / name
        path.write_bytes(body)
        path.chmod(0o644)
        os.utime(path, ns=(STAMP, STAMP))
    alias = root / 'outside-link.jpg'
    linked = media / 'external-unlink.jpg'
    os.link(linked, alias)
    assert linked.samefile(alias) and linked.stat().st_nlink == 2
    before = {name: identity(media / name) for name in BEFORE}
    old_ctime = {name: (media / name).stat().st_ctime_ns for name in BEFORE}
    env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root / 'config'),
               XDG_DATA_HOME=str(root / 'data'), XDG_STATE_HOME=str(root / 'state'), NO_PROXY='127.0.0.1')
    if shipping:
        oracle = Path('/inputs/oracle')
        db = root / 'shipping.db'
        command = [Path('/inputs/sdk/dotnet'), 'exec', '--runtimeconfig', oracle / 'immich-folder-watch.runtimeconfig.json',
                   '--depsfile', oracle / 'immich-folder-watch.deps.json', oracle / 'OverlapReference.dll',
                   profile / 'active/config.yaml', db, '--observe-queue']
    else:
        db = profile / 'active/sync-state.db'
        command = [worker, '--profile', profile, 'watch']
    changed = {'arrival.jpg'}
    if shipping or not expect_older:
        changed.update(('edited.jpg', 'chmod.jpg', 'utime.jpg'))

    def start_ready(observe, count):
        baseline = wait(lambda lines: settled(lines, count, shipping), observe, 'initial reconciliation', timeout=30)
        if not shipping:
            assert (baseline['nativeWatchSources'], baseline['periodicOnlySources']) == (1, 0), baseline
        return wait(lambda _: registered_child(command, media), observe, 'native watch on the selected folder', timeout=15)

    def committed(names, observe):
        def match(_):
            rows, clocks = state(db)
            return (rows, clocks) if names <= {r[1] for r in rows} else None
        return wait(match, observe, 'committed receipts for ' + str(sorted(names)), timeout=30)

    with shared.serving(desktop_checks=True) as peer:
        peer.originals = ORIGINALS
        draft = dict(shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                     allowInsecureHttp=True, apiKey=shared.KEY, maxBatchSize=1, batchIntervalSeconds=1,
                     sources=[dict(path=str(media), mode='uploadNew', includeSubdirectories=False, extensions=['.jpg'])])
        shared.call(worker, profile, 'save', draft)
        with worker_session(command, root, env, shipping) as observe:
            first = start_ready(observe, len(BEFORE))
            assert not state(db)[0] and not peer.posts
            make_changes(first['pid'], media)
            assert before == {name: identity(media / name) for name in BEFORE}
            after_ctime = {name: (media / name).stat().st_ctime_ns for name in BEFORE}
            assert not alias.exists() and linked.stat().st_nlink == 1
            assert after_ctime[linked.name] > old_ctime[linked.name]
            committed(changed, observe)
            # A second arrival *after* the earlier requests have committed exercises
            # another queue pass. A clean Stop also drains the released watcher's tasks.
            (media / 'after-events.jpg').write_bytes(ORIGINALS['after-events.jpg'])
            changed.add('after-events.jpg')
            committed(changed, observe)
        previous = state(db)
        assert Counter(peer.posts) == Counter(changed) and not peer.unexpected, (peer.posts, peer.unexpected)
        assert {(r[1], r[2]) for r in previous[0]} == {(name, 'id-' + name) for name in changed}
        with worker_session(command, root, env, shipping) as observe:
            second = start_ready(observe, len(BEFORE) + 2)
            assert state(db) == previous
            assert Counter(peer.posts) == Counter(changed)
            (media / 'after-restart.jpg').write_bytes(ORIGINALS['after-restart.jpg'])
            committed(changed | {'after-restart.jpg'}, observe)
        final, clocks = state(db)
        assert [r for r in final if r[1] != 'after-restart.jpg'] == previous[0] and len(final) == len(changed) + 1
        assert Counter(peer.posts) == Counter(changed | {'after-restart.jpg'}) and not peer.unexpected
        assert all((media / name).read_bytes() == ORIGINALS[name] for name in ORIGINALS)
        return dict(nativeRegistrations=[first, second], allThreadsStoppedDuringChanges=True,
                    baselineIdentities=before, identitiesAfterEvents={n: identity(media / n) for n in BEFORE},
                    ctimeBefore=old_ctime, ctimeAfter=after_ctime, externalLinkCount=[2, 1],
                    originalSha256={n: shared.digest(media / n) for n in ORIGINALS}, uploaded=peer.posts,
                    beforeRestart=dict(rows=previous[0], accountClock=previous[1]), afterRestart=dict(rows=final, accountClock=clocks),
                    repeatedUploads=0)


def compare(args):
    with tempfile.TemporaryDirectory(prefix='ifw-in-place-inputs-') as name:
        work = Path(name)
        payload = work / 'inputs'
        payload.mkdir(mode=0o755)
        sdk = args.sdk.resolve(strict=True)
        _, release = shared.compile_oracle(sdk, args.signed_package.resolve(strict=True), work / 'oracle')
        shutil.copytree(work / 'oracle', payload / 'oracle', symlinks=False)
        for directory in ('host/fxr/10.0.12', 'shared/Microsoft.NETCore.App/10.0.12'):
            shutil.copytree(sdk / directory, payload / 'sdk' / directory)
        shutil.copy2(sdk / 'dotnet', payload / 'sdk/dotnet')
        shutil.copyfile(args.worker, payload / 'worker')
        (payload / 'worker').chmod(0o555)
        for script in ('overlapping_uploads.py', 'upload_queue_order.py', 'upload_new_replacement.py',
                       'native_watch_container.py', Path(__file__).name):
            shutil.copyfile(HERE / script, payload / script)
        command = ['docker', 'run', '--rm', '--pull=never', '--network=none', '--read-only', '--user', '65532:65532',
                   '--cap-drop=ALL', '--security-opt=no-new-privileges', '--pids-limit=96', '--cpus=1', '--memory=512m',
                   '--env', 'HOME=/tmp', '--env', 'DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1',
                   '--tmpfs', '/tmp:rw,nodev,nosuid,noexec,size=128m,mode=1777', '--volume', f'{payload}:/inputs:ro,Z',
                   IMAGE, 'python', '-IB', '/inputs/' + Path(__file__).name, '--inside']
        if args.previous:
            command.append('--previous')
        raw = subprocess.check_output(command, timeout=150)
        return dict(image=IMAGE, workerSha256=shared.digest(payload / 'worker'), signedAssemblies=release,
                    **json.loads(raw))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path, nargs='?')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path, help='extracted signed .NET Linux 3.0.4 package')
    parser.add_argument('--previous', action='store_true', help='expect the older Rust worker to upload only new arrivals')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.inside:
        result = {k: trial(Path('/tmp') / k, shipping=(k == 'shipping'), expect_older=args.previous)
                  for k in ('shipping', 'rust')}
    else:
        if not (args.worker and args.sdk and args.signed_package):
            parser.error('Supply the packaged Linux worker, --sdk and --signed-package.')
        result = compare(args)
    text = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        print(text, end='')
