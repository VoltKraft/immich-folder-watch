"""Check an overlapping cleanup inbox after a named mirror switches albums.

Run inside a private Linux namespace with only loopback available. The old
and new albums contain distinct photos at the same name. The parent must
clean up the independent photo while the edited mirror file remains.
An empty name must become downloadable without restarting after expiry.
"""
import argparse
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from account_tombstones import ALBUMS, ASSET, private_environment, snapshot, stopped
from checkpoint import sha
from duplicate_album_titles import photo, running_peer, settings
from imported_tombstone import copy_database
from large_sync_inventory import LOCAL, REMOTE
from overlap_delete import source
from overlap_tombstone import CleanupPeer, Y, Y_DIGEST, Y_ID, donor_copy


NEW = 'winter-id'
WINTER = REMOTE[:2] + b'\xff\xfe\x00\x03w' + REMOTE[2:]
CONFLICT = 'local mapping belongs to the previous sync selection; both originals retained'


def now():
    return datetime.now(timezone.utc)


class Observer(CleanupPeer):
    def do_GET(self):
        if self.path == f'/api/assets/{NEW}/original':
            self.server.request_times.append(now())
        super().do_GET()


def await_expiry(worker, env, peer, expiry, x, control):
    """Keep a single watcher through two complete inventory intervals after expiry."""
    polls = []
    with ExitStack() as stack:
        log = stack.enter_context(tempfile.TemporaryFile())
        # The listing callback runs before the API reply. Stopping there
        # could interrupt that scan and legitimately defer inbox cleanup.
        def reported():
            return os.fstat(log.fileno()).st_size

        peer.after_listing = lambda key: polls.append((key, now(), reported()))
        stack.callback(setattr, peer, 'after_listing', None)
        proc = stack.enter_context(subprocess.Popen(
            [worker, 'watch'], stdin=subprocess.PIPE, stdout=log, stderr=subprocess.PIPE,
            text=True, env=env))
        try:
            end = time.monotonic() + 55
            while sum(t >= expiry for _, t, _ in polls) < 3 or reported() == polls[-1][2]:
                assert proc.poll() is None and time.monotonic() < end, polls
                time.sleep(.025)
            proc.communicate('stop\n', timeout=18)
            assert proc.returncode == 0, proc.returncode
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        log.seek(0)
        reports = [json.loads(line) for line in log]
    assert {key for key, _, _ in polls} == {'winter'}
    assert sum(t < expiry for _, t, _ in polls) >= 2
    assert not peer.mutations and all(t >= expiry for t in peer.request_times)
    assert peer.originals == ([] if control else [NEW]), peer.originals
    assert len(peer.request_times) == int(not control)
    assert x.exists() != control
    conflicts = sum(any(CONFLICT in e for e in report.get('errors', [])) for report in reports)
    assert reports and bool(conflicts) == control
    if not control:
        assert all(not r.get('failed') for r in reports)
    return dict(polls=[t.isoformat() for _, t, _ in polls], conflicts=conflicts,
                originals=peer.originals.copy(), requests=[t.isoformat() for t in peer.request_times])


def trial(home, worker, peer, *, inbox_first, tombstone, occupied, control):
    env = private_environment(home)

    def call(*args, draft=None):
        run = subprocess.run([worker, *args], env=env, input=json.dumps(draft).encode() if draft else b'',
                             capture_output=True, timeout=40)
        assert run.returncode in (0, 1), (args[0], run.returncode)
        response = json.loads(run.stdout)
        assert run.returncode == int(bool(response.get('failed'))), (args[0], run.returncode)
        return response

    seed, config = home/'seed', home/'config'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    inbox, mirror = home/'inbox', home/'inbox/Winter'
    x, y = mirror/'x.jpg', inbox/'y.jpg'
    peer.albums = ALBUMS.copy()
    peer.assets = {ASSET: dict(photo('summer', x.name, ASSET), bytes=REMOTE)}
    draft = settings(call('--profile', seed, 'describe'), mirror, peer)
    call('--profile', seed, 'save', draft=dict(draft, sources=[source(mirror, 'sync', 'Summer')]))
    assert call('--profile', seed, 'scan')['downloaded'] == 1
    assert peer.originals == [ASSET] and x.read_bytes() == REMOTE and not peer.mutations
    x.rename(home/'former.jpg')
    sources = [source(mirror, 'sync', 'Winter'), source(inbox, 'uploadAll', remove=True)]
    if inbox_first:
        sources.reverse()
    call('--profile', config, 'save', draft=dict(draft, sources=sources))
    expiry = now() + timedelta(seconds=20)
    if tombstone:
        old, mark = donor_copy(seed/'active', donor, expiry)
    else:
        donor.mkdir(parents=True, mode=0o700)
        copy_database(seed/'active/sync-state.db', donor)
        (old,), mark = stopped(donor)
        assert old['status'] == 0 and old['asset_id'] == ASSET
    shutil.copyfile(config/'active/config.yaml', donor/'config.yaml')
    original = snapshot(donor)
    offer = call('select-profile', '--offer-import')['importOffer']
    profile = Path(offer['destination'])
    result = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
    assert not result['alreadyImported']
    active = profile/'active'
    assert stopped(active) == ([old], mark)
    saved = call('describe')['sources']
    assert [s['path'] for s in saved] == [s['path'] for s in sources]
    parent, child = saved if inbox_first else reversed(saved)
    assert parent['mode'] == 'uploadAll' and parent['includeSubdirectories'] and parent['deleteAfterUpload']
    assert child['mode'] == 'sync' and child['albumName'] == 'Winter'
    peer.assets[NEW] = dict(photo('winter', x.name, NEW), bytes=WINTER)
    peer.allowed_uploads = {x.name: (LOCAL, 'winter'), y.name: (Y, None)}
    peer.inbox_file, peer.before_cleanup = y, []
    peer.request_times = []
    peer.originals.clear()
    peer.events.clear()
    if occupied:
        x.write_bytes(LOCAL)
        y.write_bytes(Y)
        stat = x.stat()
        report = call('scan')
        rows, clock = stopped(active)
        assert not tombstone or now() < expiry
        assert rows == [old] and clock == report['lastSuccessfulSync'] and clock > mark
        assert {k for kind, k in peer.events if kind == 'list'} == {'winter'}
        conflict = any(CONFLICT in e for e in report['errors'])
        assert conflict == (control or not tombstone), report
        assert report['failed'] == int(conflict) and report['uploaded'] == 1 + int(control)
        assert report['downloaded'] == report['pending'] == 0
        expected = [['POST', y.name, Y_DIGEST]]
        if control:
            expected.append(['POST', x.name, hashlib.sha256(LOCAL).hexdigest()])
        assert sorted(peer.mutations) == sorted(expected)
        assert sorted(peer.originals) == sorted('uploaded-' + name for _, name, _ in expected)
        assert peer.before_cleanup == [True] and not y.exists() and peer.assets[Y_ID]['bytes'] == Y
        assert x.exists() != control
        if control:
            assert peer.assets['uploaded-x.jpg']['bytes'] == LOCAL
        else:
            assert x.read_bytes() == LOCAL and x.stat().st_ino == stat.st_ino
            assert x.stat().st_mtime_ns == stat.st_mtime_ns
        result = dict(reportedRetained=conflict, keptEditedFile=x.exists(), independentFileRemoved=True,
                      editedSha256=hashlib.sha256(LOCAL).hexdigest(),
                      originals=peer.originals.copy(), posts=peer.mutations, clock=clock)
    else:
        result = await_expiry(worker, env, peer, expiry, x, control)
        rows, clock = stopped(active)
        if control:
            assert (rows, clock) == ([old], mark)
        else:
            assert x.read_bytes() == WINTER
            stat = x.stat()
        peer.originals.clear()
        restarted = call('scan')
        assert restarted['downloaded'] == int(control) and peer.originals == ([NEW] if control else [])
        assert restarted['uploaded'] == restarted['failed'] == restarted['pending'] == 0 and not peer.mutations
        (current,), stamp = stopped(active)
        assert x.read_bytes() == WINTER and stamp == restarted['lastSuccessfulSync']
        assert datetime.fromisoformat(stamp) >= expiry and current['account_scope'] == old['account_scope']
        assert current['source_path'] == str(mirror)
        assert current['asset_id'] == NEW and current['album_name'] == 'Winter'
        assert current['status'] == 0 and current['direction'] == 1 and current['relative_path'] == x.name
        if not control:
            assert stamp == clock and [current] == rows and x.stat().st_ino == stat.st_ino
            assert x.stat().st_mtime_ns == stat.st_mtime_ns
        result.update(restartOriginals=peer.originals.copy(), restartClock=stamp, restartAsset=current['asset_id'],
                      winterSha256=sha(x), restartRowId=current['rowid'])
    assert snapshot(donor) == original and (home/'former.jpg').read_bytes() == REMOTE
    assert all(not a['trashed'] for a in peer.assets.values())
    assert peer.assets[ASSET]['bytes'] == REMOTE and peer.assets[NEW]['bytes'] == WINTER
    return dict(inboxFirst=inbox_first, previousStatus=old['status'], occupied=occupied,
                expires=old['tombstone_expires_at_utc'], donorRetained=True, **result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='Require both failures observed in f20c4f99.')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    cases = []
    for tombstone, occupied in ((False, True), (True, True), (True, False)):
        for first in (False, True):
            with tempfile.TemporaryDirectory() as tmp, running_peer(Observer) as server:
                cases.append(trial(Path(tmp), worker, server, inbox_first=first, tombstone=tombstone,
                                   occupied=occupied, control=args.control))
    print(json.dumps(dict(workerSha256=sha(worker), control=args.control, cases=cases), indent=2))
