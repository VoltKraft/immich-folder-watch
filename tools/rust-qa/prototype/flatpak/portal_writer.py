"""Measure grant and backing-file lease behavior without removing either name."""
import errno
import fcntl
import os
from pathlib import Path
import signal

from gnome_trial import APP, OUT, REF, RUNTIME_DIR, command, sha, write


def probe(reader):
    """Reuse the pinned descriptor, then measure flock and the lease separately."""
    with open(f'/proc/self/fd/{reader.fileno()}', 'rb',
              opener=lambda name, flags: os.open(name, flags | os.O_NONBLOCK)) as held:
        assert os.path.samestat(os.fstat(reader.fileno()), os.fstat(held.fileno()))
        result = dict(flockErrno=None, leaseErrno=None, leaseGranted=False)
        try:
            fcntl.flock(held, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except OSError as error:
            assert error.errno in (errno.ENOSYS, errno.EOPNOTSUPP)
            result['flockErrno'] = error.errno
        # The worker stops at a failed flock. Test the lease independently
        # on that view as a provider diagnostic, never as removal authority.
        fcntl.fcntl(held, fcntl.F_SETSIG, signal.SIGURG)
        try:
            fcntl.fcntl(held, fcntl.F_SETLEASE, fcntl.F_RDLCK)
        except OSError as error:
            result['leaseErrno'] = error.errno
        else:
            fcntl.fcntl(held, fcntl.F_SETOWN, 0)
            assert fcntl.fcntl(held, fcntl.F_GETLEASE) == fcntl.F_RDLCK
            result['leaseGranted'] = True
        return result


def compare(grant, media, patched):
    """Pin the same grant inode seen in the installed app and open its host file for writing."""
    assert os.getuid() == 0 and Path.home() == Path('/tmp/home')
    assert media in (Path('/tmp/isolated camera'), Path.home()/'Portal camera')
    assert grant.parent.parent == RUNTIME_DIR/'doc' and grant.name == media.name
    assert command(['flatpak', '--user', 'info', '--file-access='+str(media), REF]) == 'hidden'
    source = media/'writer-control.txt'
    data = os.urandom(64)
    with source.open('xb') as output:
        output.write(data)
    expected = source.stat()
    app = RUNTIME_DIR/'doc/by-app'/APP/grant.parent.name/media.name/source.name
    daemon = sha(Path('/usr/libexec/xdg-document-portal'))
    assert not patched or patched == daemon
    with source.open('rb') as direct, app.open('rb') as selected:
        # Keep the FUSE inode pinned through stat inside the application's own mount.
        identity = os.fstat(selected.fileno())
        stat = command(['flatpak', 'run', '--user', '--command=stat', REF,
                        '-Lc', '%d %i', str(grant/source.name)])
        assert list(map(int, stat.split())) == [identity.st_dev, identity.st_ino]
        assert selected.read() == direct.read() == data
        result = dict(documentsBinary=daemon, appInodeVerified=True,
                      distinctInode=not os.path.samestat(expected, identity))
        def pair():
            return dict(direct=probe(direct), grant=probe(selected))
        result['before'] = pair()
        with source.open('r+b', buffering=0) as writer:
            assert os.path.samestat(expected, os.fstat(writer.fileno()))
            result['busy'] = pair()
            assert writer.read() == data
        result['after'] = pair()
        assert os.path.samestat(expected, source.stat()) and source.read_bytes() == data
        assert os.path.samestat(identity, app.stat()) and app.read_bytes() == data
        # The following history trial inventories every original in this private folder.
        # Retire only the probe created above while its two handles still pin the file.
        source.unlink()
    assert not os.path.lexists(source)
    assert result['before'] == result['after']
    assert result['before']['direct'] == dict(flockErrno=None, leaseErrno=None, leaseGranted=True)
    assert result['busy']['direct'] == dict(flockErrno=None, leaseErrno=errno.EAGAIN, leaseGranted=False)
    blocked = result['busy']['grant']
    assert (blocked['flockErrno'] is None) == bool(patched)
    if blocked['leaseGranted']:
        result['leaseOutcome'] = 'host-writer-missed'
    elif result['before']['grant']['leaseGranted'] and blocked['leaseErrno'] == errno.EAGAIN:
        result['leaseOutcome'] = 'host-writer-excluded'
    else:
        result['leaseOutcome'] = 'lease-unavailable'
    write(OUT/'writer.json', result)
    return result


def exercise(report, grant, media, pins):
    """Require a safe refusal during and after a host write, then test ordinary upload."""
    import json
    import shutil
    import subprocess
    from accepted_clock import ALBUM, FILENAME, KEY, ORIGINAL, ClockPeer, digest, running_peer, state
    from gnome_trial import PROGRAM
    assert Path.home() == Path('/tmp/home') and os.getuid() == 0
    data = Path.home()/'.var/app'/APP/'data'
    profile = data/'immich-folder-watch-prototype'
    database = profile/'active/sync-state.db'
    data.mkdir(parents=True, exist_ok=True)
    name = PROGRAM+'-worker'
    packaged = report['first']['images'][name]
    worker = '/app/bin/'+name
    if pins['developmentWorker']:
        # Run this binary under the installed app's permissions, keeping /app untouched.
        test = data/'development-worker'
        assert not test.exists()
        shutil.copyfile('/development-worker', test)
        test.chmod(0o700)
        worker = str(test)
    binary = command(['flatpak','run','--user','--command=sha256sum',REF,worker]).split()[0]
    assert binary == (pins['developmentWorker'] or packaged)
    trial = report['cleanup'] = dict(workerSha256=binary, packagedWorkerSha256=packaged,
                                     development=bool(pins['developmentWorker']),
                                     staleEditControl=pins['expectStaleEdit'])
    def invoke(verb, draft=None, status=0):
        cmd = ['flatpak', 'run', '--user', '--command='+worker, REF, verb]
        task = subprocess.run(cmd, input=json.dumps(draft) if draft else '', text=True,
                              capture_output=True, timeout=40)
        # Never retain the saved draft, worker stderr or the peer key.
        assert task.returncode == status, (verb, task.returncode)
        return json.loads(task.stdout)
    supported = bool(pins['patchedDocuments'])
    reason = 'Cannot verify writers through FUSE' if supported else 'shared file locks'
    photo = media/FILENAME
    with photo.open('xb') as first:
        first.write(ORIGINAL)
    identity = photo.stat()
    changed = ORIGINAL.replace(b'private', b'another')
    assert len(changed) == len(ORIGINAL) and changed != ORIGINAL
    class WriterPeer(ClockPeer):
        expected_photos = ((FILENAME, ORIGINAL), (FILENAME, changed))
    with running_peer(0, KEY, handler=WriterPeer) as peer:
        peer.release.set()
        source = dict(path=str(grant), mode='uploadAll', albumName=ALBUM,
                      extensions=['.jpg'], deleteAfterUpload=True)
        draft = invoke('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                     batchIntervalSeconds=1, maxAttempts=1, sources=[source])
        invoke('save', draft)
        assert invoke('describe')['sources'][0]['deleteAfterUpload'] is True
        def refused(label, uploads, content):
            scan = invoke('scan', status=1)
            trial[label] = {k:scan[k] for k in ('uploaded','failed','lastSuccessfulSync','errors')}
            assert scan['uploaded'] == uploads and scan['failed'] == 1
            assert any(reason in error and FILENAME in error for error in scan['errors'])
            assert os.path.samestat(identity, photo.stat()) and photo.read_bytes() == content
            assert (grant/FILENAME).read_bytes() == content
            snapshot = state(database)
            assert [r['asset_id'] for r in snapshot['sync_entries']] == ([digest(ORIGINAL)] if supported else [])
            if supported:
                row, = snapshot['sync_entries']
                account, = snapshot['sync_account_status']
                assert row['last_synchronized_at_utc'] == account['last_successful_sync_utc'] == scan['lastSuccessfulSync']
            return snapshot
        with photo.open('r+b', buffering=0) as writer:
            before = refused('writerOpen', int(supported), ORIGINAL)
            assert os.path.samestat(identity, os.fstat(writer.fileno())) and writer.read() == ORIGINAL
            writer.seek(0)
            assert writer.write(changed) == len(changed)
            os.fsync(writer.fileno())
        os.utime(photo, ns=(identity.st_atime_ns, identity.st_mtime_ns))
        assert photo.stat().st_mtime_ns == identity.st_mtime_ns
        assert refused('afterClose', 0, changed) == before
        trial.update(restoredMtime=True, retainedEditSha256=digest(changed))
        expected = [digest(ORIGINAL)] if supported else []
        assert [p['id'] for p in peer.posts] == peer.reads == peer.assignments == expected
        draft = invoke('describe')
        source, = draft['sources']
        if supported:
            source['deleteAfterUpload'] = False
        else:
            # The stock provider cannot even upload through the grant. Keep
            # that refusal separate from the independent ordinary control.
            folder = data/'independent'
            folder.mkdir()
            (folder/FILENAME).write_bytes(changed)
            draft['sources'] = [dict(source, path=str(folder), deleteAfterUpload=False)]
        invoke('save', draft)
        assert invoke('describe')['sources'][0]['deleteAfterUpload'] is False
        ordinary = invoke('scan')
        trial['firstOrdinaryScan'] = {k:ordinary[k] for k in ('uploaded','failed','unchanged')}
        if pins['expectStaleEdit']:
            assert supported and trial['firstOrdinaryScan'] == dict(uploaded=0, failed=0, unchanged=1)
            assert len(peer.posts) == 1 and state(database) == before
            # Existing mappings can use size and mtime. A newer mtime must
            # still produce a fresh ordinary upload through this same grant.
            os.utime(photo, ns=(identity.st_atime_ns, identity.st_mtime_ns + 5_000_000_000))
            ordinary = invoke('scan')
        assert ordinary['uploaded'] == 1 and not ordinary['failed'], 'Retained edit was not uploaded'
        quiet = invoke('scan')
        assert not any(quiet[k] for k in ('uploaded','downloaded','pending','failed'))
        assert os.path.samestat(identity, photo.stat()) and photo.read_bytes() == changed
        assert peer.reads == expected and not peer.unexpected
        expected.append(digest(changed))
        assert [p['id'] for p in peer.posts] == peer.assignments == expected
        assert peer.members == set(expected)
        row, = state(database)['sync_entries']
        assert row['asset_id'] == digest(changed) and row['relative_path'] == FILENAME
        assert all(peer.assets[asset][0] == body for asset, body in
                   [(digest(ORIGINAL), ORIGINAL), (digest(changed), changed)] if asset in expected)
        trial.update(originalRetained=True, ordinaryViaGrant=supported, quietRestart=True, uploads=expected)
