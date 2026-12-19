"""Reopen an interrupted Summer removal in an empty album or library root.

Run on Linux x64 in a private loopback-only namespace with GDB. The previous
worker (5ec834d) leaves a genuine two-minute tombstone before the local move.
Compare two starts on each side of its expiry, in both source orders.
"""
import argparse
from contextlib import ExitStack
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from account_tombstones import ALBUMS, ASSET, private_environment, stopped
from checkpoint import sha
from duplicate_album_titles import photo, running_peer, settings
from large_sync_inventory import LOCAL, REMOTE
from offline_membership_interruption import RECOVERY, interrupt
from overlap_delete import source
from overlap_tombstone import CleanupPeer, Y, Y_DIGEST, Y_ID
from selection_guard import CONFLICT, now


def prepare(home, peer, worker, previous, inbox_first, control, library):
    profile, inbox = home/'profile', home/'inbox'
    active, mirror = profile/'active', inbox/'Winter'
    x, y = mirror/'x.jpg', inbox/'y.jpg'
    env = private_environment(home)

    def call(command, verb, draft=None):
        run = subprocess.run([command, '--profile', profile, verb], env=env, capture_output=True,
                             input=json.dumps(draft).encode() if draft else b'', timeout=40)
        assert run.returncode in (0, 1), (verb, run.returncode)
        report = json.loads(run.stdout)
        assert run.returncode == int(bool(report.get('failed'))), (verb, run.returncode)
        return report

    peer.albums = ALBUMS.copy()
    peer.assets = {ASSET: dict(photo('summer', x.name, ASSET), bytes=REMOTE)}
    draft = settings(call(previous, 'describe'), mirror, peer)
    call(previous, 'save', dict(draft, sources=[source(mirror, 'sync', 'Summer')]))
    assert call(previous, 'scan')['downloaded'] == 1
    assert peer.originals == [ASSET] and x.read_bytes() == REMOTE
    inode = x.stat().st_ino
    (prior,), clock = stopped(active)
    assert prior['status'] == 0 and prior['asset_id'] == ASSET
    peer.assets[ASSET]['album'] = None
    trace = interrupt(home, [previous, '--profile', profile], env)
    (marked,), stamp = stopped(active)
    assert stamp == clock and marked['status'] == 1 and marked['album_name'] == 'Summer'
    assert marked['asset_id'] == ASSET and marked['relative_path'] == x.name
    assert marked['source_path'] == str(mirror)
    expiry = datetime.fromisoformat(marked['tombstone_expires_at_utc'])
    assert expiry - datetime.fromisoformat(marked['last_synchronized_at_utc']) == timedelta(seconds=120)
    pending, = profile.glob('*.pending')
    assert pending.name.startswith('album-members-') and not (mirror/RECOVERY).exists()
    assert x.stat().st_ino == inode and x.read_bytes() == REMOTE and not peer.mutations
    x.write_bytes(LOCAL)
    identity = x.stat()
    y.write_bytes(Y)
    destination = '' if library else 'Winter'
    child_source = source(mirror, 'sync', destination)
    if library:
        # Leave the root unlisted and keep the independent upload out of the
        # mirror on the next scan. Neither file should be downloaded.
        peer.assets[ASSET]['trashed'] = True
        child_source['excludeFileNames'] = [y.name]
    sources = [child_source, source(inbox, 'uploadAll', remove=True)]
    if inbox_first:
        sources.reverse()
    call(worker, 'save', dict(call(worker, 'describe'), sources=sources))
    saved = call(worker, 'describe')['sources']
    assert [s['path'] for s in saved] == [s['path'] for s in sources]
    parent, child = saved if inbox_first else reversed(saved)
    assert parent['mode'] == 'uploadAll' and parent['includeSubdirectories'] and parent['deleteAfterUpload']
    assert child['mode'] == 'sync' and (child['albumName'] or '') == destination
    if library:
        assert child['excludeFileNames'] == [y.name]
    assert stopped(active) == ([marked], clock)
    # Accept both files so an API rejection cannot hide a local cleanup.
    peer.allowed_uploads = {x.name: (LOCAL, None if library else 'winter'), y.name: (Y, None)}
    peer.inbox_file, peer.before_cleanup = y, []
    observations = []
    result = dict(inboxFirst=inbox_first, interrupted=trace, pending=pending.name, previousClock=clock,
                  previousRow=marked, editedSha256=sha(x), observations=observations)

    def scan(live, restart):
        peer.originals.clear()
        peer.events.clear()
        report = call(worker, 'scan')
        observed = now()
        assert (observed < expiry) == live, 'Scan straddled expiry. Repeat the trial.'
        rows, current = stopped(active)
        listed = {k for kind, k in peer.events if kind == 'list'}
        assert listed == ({None, 'summer', 'winter'} if library else {'winter'})
        assert report['downloaded'] == report['pending'] == 0
        assert report['lastSuccessfulSync'] == current and current > clock
        assert peer.before_cleanup == [True] and not y.exists() and peer.assets[Y_ID]['bytes'] == Y
        assert peer.assets[ASSET]['bytes'] == REMOTE and peer.assets[ASSET]['album'] is None
        assert {k for k, a in peer.assets.items() if a['trashed']} == ({ASSET} if library else set())
        expected = [['POST', y.name, Y_DIGEST]]
        if control and (not library or not live):
            assert not restart and not x.exists() and peer.assets['uploaded-x.jpg']['bytes'] == LOCAL
            count = 1 if inbox_first else 2
            expected += [['POST', x.name, hashlib.sha256(LOCAL).hexdigest()]] * count
            assert report['uploaded'] == count + int(not library) and report['failed'] == int(inbox_first)
            assert sorted(peer.originals) == (['uploaded-x.jpg'] if library else ['uploaded-x.jpg', Y_ID])
            if inbox_first:
                assert rows == ([] if library else [marked]) and 'os error 2' in report['errors'][0]
            else:
                if not library:
                    expected.append(['PUT', '/api/albums/winter/assets', {'ids': ['uploaded-x.jpg']}])
                row, = rows
                assert row['asset_id'] == 'uploaded-x.jpg' and row['album_name'] == destination
        else:
            assert x.read_bytes() == LOCAL and x.stat().st_ino == inode
            assert x.stat().st_mtime_ns == identity.st_mtime_ns and not (mirror/RECOVERY).exists()
            assert rows == [marked] and set(peer.assets) == {ASSET, Y_ID}
            assert not observations or current == observations[0]['clock']
            assert report['uploaded'] == int(not observations)
            assert peer.originals == ([] if observations else [Y_ID])
            assert report['failed'] == len(report['errors']) == int(not live), report
            if not live:
                assert CONFLICT in report['errors'][0] and str(x) in report['errors'][0], report
        assert sorted(peer.mutations) == sorted(expected), peer.mutations
        observations.append(dict(live=live, restart=restart, observed=observed.isoformat(), clock=current,
                                 originals=peer.originals.copy(), uploaded=report['uploaded'],
                                 errors=report['errors'], keptEditedFile=x.exists(), previousRowRetained=rows == [marked]))
        result['mutations'] = peer.mutations.copy()

    return expiry, scan, result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', type=Path, required=True, help='Linux x64 worker from 5ec834d.')
    parser.add_argument('--library', action='store_true', help='Switch to the whole library with the old asset in trash.')
    parser.add_argument('--control', action='store_true', help='Require the cleanup failure at 98a2b39f (album) or 11ed12c4 (library).')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    previous = args.previous.resolve(strict=True)
    # Keep both profiles open to share the two-minute wait without changing clocks or saved rows.
    with ExitStack() as stack:
        trials = []
        for first in (False, True):
            root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            peer = stack.enter_context(running_peer(CleanupPeer))
            trials.append(prepare(root, peer, worker, previous, first, args.control, args.library))
        for _, scan, _ in trials:
            scan(True, False)
            if not args.control or args.library:
                scan(True, True)
        if not args.control or args.library:
            until = max(expiry for expiry, _, _ in trials)
            time.sleep(max(0, (until - now()).total_seconds()) + .1)
            for _, scan, _ in trials:
                scan(False, False)
                if not args.control:
                    scan(False, True)
    print(json.dumps(dict(workerSha256=sha(worker), previousSha256=sha(previous), control=args.control,
                          library=args.library, cases=[result for _, _, result in trials]), indent=2))
