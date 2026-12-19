"""Compare a live replacement and subsequent album pulls across tombstone expiry.

Run inside the private Linux namespace used by account_tombstones.py with
--sdk and --signed-package. The signed worker and the package each keep
their own watcher and API peer for the entire 60-second remaining interval.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from account_tombstones import ALBUMS, ASSET, private_environment, snapshot, stopped
from checkpoint import sha
from duplicate_album_titles import Peer, photo, running_peer, settings
from large_sync_inventory import LOCAL, REMOTE
from overlap_tombstone import donor_copy
from overlapping_uploads import Peer as ShippingPeer, compile_oracle


NAME = 'x.jpg'
NEW = 'uploaded-' + NAME


def now():
    return datetime.now(timezone.utc)


class AlbumPeer(Peer):
    # Both Content-Length and the signed worker's chunked multipart upload.
    body = ShippingPeer.body

    def do_PUT(self):
        self.server.assignment = now()
        super().do_PUT()

    def do_GET(self):
        if self.path.endswith('/original'):
            self.server.requests.append((self.path.split('/')[3], now()))
        super().do_GET()


def mappings(active, roots, account):
    """Read both sources and their account time in a single committed snapshot."""
    with closing(sqlite3.connect((active/'sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        db.row_factory = sqlite3.Row
        rows = list(db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid'))
        (clock,), = db.execute('SELECT last_successful_sync_utc FROM sync_account_status')
        for r in rows:
            assert r['account_scope'] == account and r['relative_path'] == NAME
            assert Path(r['source_path']) == roots[r['album_name']]
        return dict(clock=clock, rows=[{k: row[k] for k in ('rowid', 'asset_id', 'album_name',
                    'status', 'direction', 'last_synchronized_at_utc')} for row in rows])


def trial(home, worker, peer, order, shipping, late):
    env = private_environment(home)

    def call(*args, draft=None):
        p = subprocess.run([worker, *args], env=env, input=json.dumps(draft).encode() if draft else b'',
                           capture_output=True, timeout=30)
        assert not p.returncode, (args[0], p.returncode)
        return json.loads(p.stdout)

    seed = home/'seed'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    roots = {title: home/title for title in order}
    for path in roots.values():
        path.mkdir()
    peer.albums = ALBUMS.copy()
    peer.requests = []
    peer.assets = {ASSET: dict(photo('summer', NAME, ASSET), bytes=REMOTE)}
    initial = ('--profile', seed)
    draft = settings(call(*initial, 'describe'), roots['Summer'], peer)
    draft['sources'] = [dict(mode='sync', path=str(roots[s]), albumName=s, extensions=['.jpg']) for s in order]
    call(*initial, 'save', draft=draft)
    assert call(*initial, 'scan')['downloaded'] == 1
    source, target = roots['Summer']/NAME, roots['Winter']/NAME
    assert source.read_bytes() == REMOTE and peer.originals == [ASSET] and not peer.mutations
    source.rename(home/'former.jpg')
    peer.assets[ASSET]['album'] = None if late else 'winter'
    peer.originals.clear()
    peer.requests.clear()
    peer.events.clear()
    expiry = now() + timedelta(seconds=60)
    old, mark = donor_copy(seed/'active', donor, expiry)
    original = snapshot(donor)
    if shipping:
        active = home/'reference'
        shutil.copytree(donor, active)
        command = [*shipping, active/'config.yaml', active/'sync-state.db']
    else:
        offer = call('select-profile', '--offer-import')['importOffer']
        profile = Path(offer['destination'])
        result = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
        assert not result['alreadyImported']
        active = profile/'active'
        assert [s['albumName'] for s in call('describe')['sources']] == order
        command = [worker, 'watch']
    assert stopped(active) == ([old], mark)
    assert LOCAL != REMOTE
    source.write_bytes(LOCAL)
    inode = source.stat().st_ino
    peer.allowed_uploads = {NAME: (LOCAL, 'summer')}
    polls = []
    peer.after_listing = lambda key: polls.append((key, now()))
    label = 'shipping' if shipping else 'rust'

    def observation():
        state = mappings(active, roots, old['account_scope'])
        assert source.read_bytes() == LOCAL and source.stat().st_ino == inode
        assert not target.exists() or target.read_bytes() == REMOTE
        return dict(observed=now().isoformat(), originals=peer.originals.copy(), winter=target.exists(),
                    polls={k: sum(album == k for album, _ in polls) for k in ALBUMS}, **state)

    def two_pulls(since):
        return all(sum(album == key and stamp > since for album, stamp in polls) >= 2 for key in ALBUMS)

    with subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, text=True) as child:
        try:
            def wait_for(predicate, seconds):
                end = time.monotonic() + seconds
                while not predicate():
                    assert child.poll() is None and time.monotonic() < end, (
                        label, child.poll(), observation(), peer.mutations)
                    time.sleep(.1)
            wait_for(lambda: peer.assets.get(NEW, {}).get('album') == 'summer', 24)
            assigned = peer.assignment
            # A hidden original cannot be in the first download plan. Wait
            # for the replacement's row to commit before adding the old ID.
            if late:
                wait_for(lambda: any(r['asset_id'] == NEW and not r['status']
                                     for r in mappings(active, roots, old['account_scope'])['rows']), 8)
                assert not peer.requests and not target.exists()
                peer.assets[ASSET]['album'] = 'winter'
            visible = now() if late else assigned
            wait_for(lambda: two_pulls(visible), 32)
            before = observation()
            assert now() < expiry and child.poll() is None
            print(label, order, 'live', before['polls'], before['originals'], file=sys.stderr, flush=True)
            wait_for(lambda: two_pulls(expiry), 90)
            after = observation()
            assert child.poll() is None
            child.communicate('stop\n', timeout=18)
            assert child.returncode == 0, (label, child.returncode)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    assert snapshot(donor) == original and (home/'former.jpg').read_bytes() == REMOTE
    assert peer.assets[ASSET]['album'] == 'winter' and peer.assets[ASSET]['bytes'] == REMOTE
    assert peer.assets[NEW]['album'] == 'summer' and peer.assets[NEW]['bytes'] == LOCAL
    assert peer.mutations == [['POST', NAME, hashlib.sha256(LOCAL).hexdigest()],
                              ['PUT', '/api/albums/summer/assets', {'ids': [NEW]}]], peer.mutations
    assert peer.originals == [ASSET] and [key for key, stamp in peer.requests] == [ASSET]
    assert target.read_bytes() == REMOTE and source.read_bytes() == LOCAL and source.stat().st_ino == inode
    assert after['winter'] and after['originals'] == [ASSET]
    replacement, = [r for r in before['rows'] if r['album_name'] == 'Summer']
    assert replacement in after['rows'] and replacement['rowid'] == old['rowid']
    assert mark < replacement['last_synchronized_at_utc'] <= before['clock'] <= after['clock']
    assert {(r['album_name'], r['asset_id'], r['status'], r['direction']) for r in after['rows']} == {
        ('Summer', NEW, 0, 0), ('Winter', ASSET, 0, 1)}
    assert len(after['rows']) == 2 and mappings(active, roots, old['account_scope']) == {
        'rows': after['rows'], 'clock': after['clock']}
    requested = peer.requests[0][1]
    assert requested > visible and visible < expiry
    return dict(order=order, marked=mark, expires=expiry.isoformat(), assigned=assigned.isoformat(),
                publishedAfterMapping=visible.isoformat() if late else None,
                requested=requested.isoformat(), premature=requested < expiry,
                mutations=peer.mutations, pullsWithOldIdAfterAssignmentBeforeExpiry={
                    key: sum(album == key and visible < stamp < expiry for album, stamp in polls)
                    for key in ALBUMS},
                before=before, after=after, donorRetained=True, replacementInodePreserved=True,
                summerSha256=sha(source), winterSha256=sha(target))


def run(worker, order, command, late):
    with tempfile.TemporaryDirectory() as tmp, running_peer(AlbumPeer) as peer:
        return trial(Path(tmp), worker, peer, order, command, late)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--sdk', type=Path, required=True)
    parser.add_argument('--signed-package', type=Path, required=True)
    parser.add_argument('--control', action='store_true', help='Require an early original request from Rust.')
    parser.add_argument('--late', action='store_true', help='Publish the old ID after the replacement is mapped.')
    args = parser.parse_args()
    if not __debug__ or {n for _, n in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=sha(worker), control=args.control, cases=[])
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=4) as pool:
        signed, result['signedAssemblies'] = compile_oracle(
            args.sdk.resolve(), args.signed_package.resolve(), Path(tmp)/'observer')
        trials = [{label: pool.submit(run, worker, order, cmd, args.late)
                   for label, cmd in [('rust', None), ('shipping', signed)]}
                  for order in (['Summer', 'Winter'], ['Winter', 'Summer'])]
        result['cases'] = [{k: v.result() for k, v in pair.items()} for pair in trials]
    print(json.dumps(result, indent=2))
    for case in result['cases']:
        for label, data in case.items():
            early = label == 'rust' and args.control
            assert data['premature'] == early and data['before']['winter'] == early
            assert data['before']['originals'] == ([ASSET] if early else [])
            assert len(data['before']['rows']) == 1 + int(early)
            assert min(data['pullsWithOldIdAfterAssignmentBeforeExpiry'].values()) >= 2
