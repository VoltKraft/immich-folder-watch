"""Retry a real OS cleanup failure with the ordinary packaged watcher and a loopback peer."""
import argparse
from contextlib import contextmanager, ExitStack
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accepted_clock import ALBUM, ALBUM_ID, KEY, FILENAME, ORIGINAL, ClockPeer, digest, identity, invoke, running_peer, state
from upload_new_stop import monitoring, stop, wait_report


REPLACEMENT = ORIGINAL.replace(b'private', b'another')
ORIGINAL_ID = digest(ORIGINAL)
REPLACEMENT_ID = digest(REPLACEMENT)
REPLACEMENT_CASES = ('replace-during-verification', 'identical-replacement')


class CleanupPeer(ClockPeer):
    expected_photos = ((FILENAME, ORIGINAL), (FILENAME, REPLACEMENT))

    def check_duplicate(self, saved, submitted):
        if self.server.case == 'identical-replacement' and len(self.server.posts) == 2:
            # A different file can have its own creation time while Immich recognizes its bytes.
            saved_data, saved_meta = saved
            data, meta = submitted
            assert data == saved_data and dict(saved_meta, fileCreatedAt=meta['fileCreatedAt']) == meta
        else:
            super().check_duplicate(saved, submitted)

    def respond(self, code, payload):
        peer = self.server
        barrier = None
        if self.command == 'GET' and self.path == f'/api/assets/{ORIGINAL_ID}/original' and code == 200:
            assert payload == ORIGINAL and ORIGINAL_ID in peer.members
            if len(peer.reads) == 1 and peer.case != 'unlocked':
                barrier = 'first-original'
            elif len(peer.reads) == 2 and peer.case in REPLACEMENT_CASES:
                barrier = 'old-retry-original'
        elif (self.command == 'POST' and self.path == '/api/assets' and code in (200, 201)
              and peer.case in REPLACEMENT_CASES and len(peer.posts) == 3):
            barrier = 'replacement-upload'
        if barrier:
            reached, release = peer.barriers[barrier]
            reached.set()
            assert release.wait(50), barrier
        return super().respond(code, payload)


@contextmanager
def serve(case):
    with running_peer(0, KEY, handler=CleanupPeer) as peer:
        peer.release.set()
        peer.case = case
        peer.barriers = {name: (threading.Event(), threading.Event())
                         for name in ('first-original', 'old-retry-original', 'replacement-upload')}
        try:
            yield peer
        finally:
            for _, release in peer.barriers.values():
                release.set()


@contextmanager
def deny_directory_write(photo):
    directory = photo.parent
    mode = directory.stat().st_mode & 0o777
    directory.chmod(0o500)
    try:
        assert not os.access(directory, os.W_OK), 'Run as an ordinary account that obeys directory permissions'
        yield
    finally:
        directory.chmod(mode)


def clock(snapshot):
    account, = snapshot['sync_account_status']
    return account['last_successful_sync_utc']


def run_trial(worker, root, *, deny_delete, case, expected='recover', mode='uploadAll'):
    """The native hook denies unlink until the first failed batch has been observed."""
    assert case in ('unlocked', 'restore', *REPLACEMENT_CASES)
    assert expected in ('recover', 'stuck-control') and (expected == 'recover' or case == 'restore')
    assert mode in ('uploadAll', 'uploadNew')
    root.mkdir(exist_ok=True)
    media, profile = root / 'Inbox', root / 'profile'
    media.mkdir()
    photo = media / FILENAME
    database = profile / 'active/sync-state.db'
    argv = [str(worker.resolve()), '--profile', str(profile)]
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1')
    if os.name == 'posix':
        env.update(HOME=str(root), XDG_CONFIG_HOME=str(root/'xdg-config'), XDG_DATA_HOME=str(root/'xdg-data'))
    diagnostics = {}
    with serve(case) as peer:
        invoke(argv, env, 'save', dict(invoke(argv, env, 'describe'),
               serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
               apiKey=KEY, batchIntervalSeconds=1, maxAttempts=1,
               sources=[dict(path=str(media), mode=mode, albumName=ALBUM,
                             extensions=['.jpg'], deleteAfterUpload=True)]))
        settings = invoke(argv, env, 'describe')
        assert settings['batchIntervalSeconds'] == settings['maxAttempts'] == 1
        assert settings['sources'][0]['deleteAfterUpload'] and settings['sources'][0]['mode'] == mode
        with monitoring(argv, env) as (proc, stream), ExitStack() as barriers:
            for _, release in peer.barriers.values():
                barriers.callback(release.set)
            initial = wait_report(stream, lambda r:r['pending'] == r['failed'] == 0)
            assert initial['nativeWatchSources'] == 1 and initial['nativeWatchRegistrations'] >= 1, initial
            assert not initial['nativeWatchWarnings'], initial
            photo.write_bytes(ORIGINAL)
            old_identity = identity(photo)
            if case != 'unlocked':
                reached, release = peer.barriers['first-original']
                assert reached.wait(35), 'New file did not reach original verification'
                with deny_delete(photo):
                    release.set()
                    first = wait_report(stream, lambda r:r['failed'] == 1)
                    assert any(str(photo) in err for err in first['errors']), first
                    first_state = state(database)
                    row, = first_state['sync_entries']
                    assert row['asset_id'] == ORIGINAL_ID and row['album_name'] == ALBUM
                    assert row['last_synchronized_at_utc'] == clock(first_state)
                    assert row['file_size'] == len(ORIGINAL) and row['direction'] == row['status'] == 0
                    assert identity(photo) == old_identity and peer.members == {ORIGINAL_ID}
                    if expected == 'recover':
                        assert first['uploaded'] == 1 and first['lastSuccessfulSync'] == clock(first_state), first
                    else:
                        assert first['uploaded'] == 0 and first['lastSuccessfulSync'] is None
                    diagnostics.update(firstFailure=first, pendingState=first_state)
                restored = time.monotonic()
                if expected == 'stuck-control':
                    observed = []
                    while time.monotonic() - restored < 10:
                        event = wait_report(stream, lambda r:True, timeout=5)
                        observed.append(event)
                        assert event['failed'] == 1 and event['lastSuccessfulSync'] is None
                    assert len(peer.posts) == 1 and identity(photo) == old_identity
                    assert state(database) == first_state
                    diagnostics.update(stuckReports=len(observed), secondsAfterRelease=time.monotonic()-restored)
                elif case in REPLACEMENT_CASES:
                    reached, release = peer.barriers['old-retry-original']
                    assert reached.wait(40), 'The same watcher did not reverify the original after release'
                    assert proc.poll() is None and identity(photo) == old_identity
                    moved, incoming = root / 'retained-original.jpg', root / 'independent-file.jpg'
                    incoming.write_bytes(ORIGINAL if case == 'identical-replacement' else REPLACEMENT)
                    os.utime(incoming, ns=(photo.stat().st_atime_ns, old_identity[2]))
                    replacement = identity(incoming)
                    assert len(ORIGINAL) == len(REPLACEMENT) and old_identity[2] == replacement[2]
                    assert old_identity[:2] != replacement[:2]
                    photo.rename(moved)
                    incoming.rename(photo)
                    assert identity(photo) == replacement and identity(moved) == old_identity
                    release.set()
                    submitted, approve = peer.barriers['replacement-upload']
                    assert submitted.wait(40), 'The replacement needs its own confirmed upload'
                    assert identity(photo) == replacement and identity(moved) == old_identity
                    assert state(database) == first_state and peer.members == {ORIGINAL_ID}
                    diagnostics.update(replacementBeforeOwnReply=replacement, retainedOriginal=old_identity)
                    approve.set()
            if expected == 'recover':
                recovered = wait_report(stream, lambda r:r['uploaded'] >= 1 and not r['failed']
                                        and not photo.exists(), timeout=45)
                assert not recovered['errors'] and recovered['lastSuccessfulSync'] == clock(state(database))
                if case != 'unlocked':
                    assert clock(state(database)) > clock(first_state)
                    diagnostics['secondsAfterRelease'] = time.monotonic() - restored
                if case in REPLACEMENT_CASES:
                    assert identity(moved) == old_identity
                assert not state(database)['sync_entries']
                diagnostics.update(recovered=recovered, beforeRestart=state(database))
            assert proc.poll() is None and stop(proc) == 0
        with monitoring(argv, env) as (new_proc, stream):
            if expected == 'stuck-control':
                restarted = wait_report(stream, lambda r:r['uploaded'] == 1 and not r['failed'])
                assert restarted['lastSuccessfulSync'] == clock(state(database))
            settled = wait_report(stream, lambda r:not any(r[k] for k in ('uploaded','downloaded','pending','failed')))
            assert not settled['errors'] and not photo.exists()
            assert not state(database)['sync_entries'] and settled['lastSuccessfulSync'] == clock(state(database))
            assert stop(new_proc) == 0
        assert new_proc.pid != proc.pid
        ids = [ORIGINAL_ID] if case == 'unlocked' else [ORIGINAL_ID, ORIGINAL_ID]
        codes = [201] if case == 'unlocked' else [201, 200]
        if case in REPLACEMENT_CASES:
            ids.append(ORIGINAL_ID if case == 'identical-replacement' else REPLACEMENT_ID)
            codes.append(200 if case == 'identical-replacement' else 201)
            assert identity(moved) == old_identity
        assert [p['httpStatus'] for p in peer.posts] == codes
        assert [p['id'] for p in peer.posts] == [p['originalSha256'] for p in peer.posts] == ids
        # A retry interrupted by a filename replacement must finish verification
        # before assigning albums. Only the replacement's own upload can resume.
        assignments = [ids[0], ids[2]] if case in REPLACEMENT_CASES else ids
        assert peer.assignments == assignments, (case, peer.assignments, assignments)
        assert peer.reads == ids and peer.members == set(peer.assets) == set(ids)
        assert all(peer.assets[aid][0] == data for aid, data in
                   [(ORIGINAL_ID, ORIGINAL), (REPLACEMENT_ID, REPLACEMENT)] if aid in peer.assets)
        assert not peer.unexpected
        final = state(database)
        if expected == 'recover':
            assert final == diagnostics['beforeRestart']
        return dict(case=case, expected=expected, mode=mode, workerPids=[proc.pid, new_proc.pid],
                    initial=initial, originalIdentity=old_identity, **diagnostics, quietRestart=settled,
                    final=final, posts=peer.posts, originalReads=peer.reads, albumAssignments=peer.assignments, albumId=ALBUM_ID,
                    albumMembers=sorted(peer.members), remainingFile=photo.exists())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expected', default='recover', choices=('recover','stuck-control'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if os.name != 'posix' or os.geteuid() == 0:
        parser.error('Use an unprivileged Linux account for this directory-permission trial')
    cases = [('restore','uploadAll')] if args.expected == 'stuck-control' else [
        ('unlocked','uploadAll'), ('restore','uploadAll'), ('replace-during-verification','uploadAll'),
        ('identical-replacement','uploadAll'), ('restore','uploadNew')]
    results = []
    for case, mode in cases:
        with tempfile.TemporaryDirectory(prefix='ifw-cleanup-retry-') as tmp:
            results.append(run_trial(args.worker, Path(tmp), deny_delete=deny_directory_write,
                                     case=case, expected=args.expected, mode=mode))
    report = json.dumps(dict(workerSha256=digest(args.worker.read_bytes()), uid=os.geteuid(), cases=results),
                        indent=2) + '\n'
    if args.output:
        with args.output.open('x') as out:
            out.write(report)
    else:
        print(report, end='')


if __name__ == '__main__':
    main()
