"""Verify an imported deletion holds a nested mirror's photo against parent inbox cleanup.

Run the Linux worker in a private loopback-only Bubblewrap session. A second
photo tests ordinary upload, original verification and removal in the same scan.
Each trial crosses an actual expiry and compares two starts on either side.
"""
import argparse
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
from overlap_delete import source


Y_ID = 'uploaded-y.jpg'
# The inbox photo has its own JPEG comment so all three byte comparisons differ.
Y = LOCAL[:2] + b'\xff\xfe\x00\x03y' + LOCAL[2:]
Y_DIGEST = hashlib.sha256(Y).hexdigest()


class CleanupPeer(Peer):
    """Observe y.jpg before the worker receives the original used for removal."""

    def do_GET(self):
        if self.path == f'/api/assets/{Y_ID}/original':
            self.server.before_cleanup.append(self.server.inbox_file.read_bytes() == Y)
        super().do_GET()


def donor_copy(seed, donor, expiry):
    """Model the shipping worker's 120-second tombstone in a stopped copy."""
    donor.mkdir(mode=0o700, parents=True)
    mark, expires = (t.strftime('%Y-%m-%dT%H:%M:%S.%f0+00:00')
                     for t in (expiry - timedelta(seconds=120), expiry))
    shutil.copyfile(seed/'config.yaml', donor/'config.yaml')
    with closing(sqlite3.connect(seed/'sync-state.db')) as db:
        with closing(sqlite3.connect(donor/'sync-state.db')) as copy:
            db.backup(copy)
            assert copy.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',)
            with copy:
                assert copy.execute('UPDATE sync_entries SET status=1, last_synchronized_at_utc=?, '
                                    'tombstone_expires_at_utc=? WHERE asset_id=? AND album_name=?',
                                    (mark, expires, ASSET, 'Summer')).rowcount == 1
                assert copy.execute('UPDATE sync_account_status SET last_successful_sync_utc=?',
                                    (mark,)).rowcount == 1
    (old,), clock = stopped(donor)
    assert clock == mark and old['asset_id'] == ASSET and old['relative_path'] == 'x.jpg'
    assert old['status'] == 1 and old['tombstone_expires_at_utc'] == expires
    return old, clock


def trial(home, worker, peer, *, inbox_first, edited):
    env = private_environment(home)

    def call(*args, draft=None, conflict=False):
        run = subprocess.run([worker, *args], env=env, capture_output=True, timeout=40,
                             input=json.dumps(draft).encode() if draft else b'')
        assert run.returncode == int(conflict), (args[0], run.returncode, peer.mutations)
        return json.loads(run.stdout)

    seed = home/'seed'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    inbox, mirror, other = home/'inbox', home/'inbox/Winter', home/'Summer'
    peer.albums = ALBUMS.copy()
    peer.assets = {ASSET: dict(photo('summer', 'x.jpg', ASSET), bytes=REMOTE)}
    sources = [source(other, 'sync', 'Summer'), source(mirror, 'sync', 'Winter'),
               source(inbox, 'uploadAll', remove=True)]
    if inbox_first:
        sources.reverse()
    initial = ('--profile', seed)
    draft = settings(call(*initial, 'describe'), other, peer)
    call(*initial, 'save', draft=dict(draft, sources=sources))
    assert call(*initial, 'scan')['downloaded'] == 1
    assert peer.originals == [ASSET] and not peer.mutations
    (other/'x.jpg').rename(home/'former.jpg')
    peer.assets[ASSET]['album'] = 'winter'
    expiry = datetime.now(timezone.utc) + timedelta(seconds=10)
    old, mark = donor_copy(seed/'active', donor, expiry)
    original = snapshot(donor)
    offer = call('select-profile', '--offer-import')['importOffer']
    profile = Path(offer['destination'])
    result = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
    assert not result['alreadyImported']
    active = profile/'active'
    assert stopped(active) == ([old], mark)
    saved = call('describe')['sources']
    assert [s['path'] for s in saved] == [s['path'] for s in sources]
    parent = saved[0 if inbox_first else -1]
    assert parent['mode'] == 'uploadAll' and parent['includeSubdirectories'] and parent['deleteAfterUpload']

    x, y = mirror/'x.jpg', inbox/'y.jpg'
    local = LOCAL if edited else REMOTE
    x.write_bytes(local)
    y.write_bytes(Y)
    identity = x.stat()
    # Accept both files so server refusal cannot conceal an incorrect upload.
    peer.allowed_uploads = {'x.jpg': (local, 'winter'), 'y.jpg': (Y, None)}
    peer.inbox_file, peer.before_cleanup = y, []
    observations = []
    transferred = adopted = None
    for live in (True, False):
        if not live:
            time.sleep(max(0, (expiry - datetime.now(timezone.utc)).total_seconds()) + .1)
        for start in range(2):
            peer.originals.clear()
            peer.events.clear()
            conflict = edited and not live
            report = call('scan', conflict=conflict)
            now = datetime.now(timezone.utc)
            assert (now < expiry) == live, 'The process straddled expiry. Repeat the trial.'
            assert report['downloaded'] == report['pending'] == 0, report
            assert report['uploaded'] == int(live and not start) and report['failed'] == int(conflict), report
            assert report['unchanged'] == int(not live and not edited), report
            assert {key for kind, key in peer.events if kind == 'list'} == set(ALBUMS)
            assert peer.mutations == [['POST', 'y.jpg', Y_DIGEST]], peer.mutations
            assert peer.before_cleanup == [True] and not y.exists()
            assert peer.assets[Y_ID]['bytes'] == Y and peer.assets[ASSET]['bytes'] == REMOTE
            assert not any(a['trashed'] for a in peer.assets.values())
            assert x.stat().st_ino == identity.st_ino and x.read_bytes() == local
            assert snapshot(donor) == original and (home/'former.jpg').read_bytes() == REMOTE
            assert not (other/'x.jpg').exists()
            rows, clock = stopped(active)
            if transferred is None:
                assert mark < clock < old['tombstone_expires_at_utc']
                transferred = clock
            assert clock == transferred == report['lastSuccessfulSync']
            if live:
                assert x.stat().st_mtime_ns == identity.st_mtime_ns and rows == [old]
                assert peer.originals == ([] if start else [Y_ID])
            elif conflict:
                assert not rows and peer.originals and set(peer.originals) == {ASSET}
                assert any('local and remote originals have different contents' in e for e in report['errors'])
            else:
                assert peer.originals == ([] if start else [ASSET])
                row, = rows
                assert row['asset_id'] == ASSET and row['album_name'] == 'Winter'
                assert row['source_path'] == str(mirror) and row['relative_path'] == x.name
                assert row['status'] == 0 and row['direction'] == 1 and row['account_scope'] == old['account_scope']
                assert adopted is None or row == adopted
                adopted = row
            observations.append(dict(live=live, restart=bool(start), observed=now.isoformat(), clock=clock,
                                     originals=peer.originals.copy(), uploaded=report['uploaded'],
                                     unchanged=report['unchanged'], conflicts=report['failed'],
                                     mappings=[[r['album_name'], r['asset_id'], r['status']] for r in rows]))
    return dict(inboxFirst=inbox_first, edited=edited, marked=mark, expires=old['tombstone_expires_at_utc'],
                localSha256=sha(x), remoteSha256=sha(home/'former.jpg'), originalIdentityRetained=True,
                verifiedBeforeCleanup=Y_DIGEST, donorRetained=True, observations=observations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    cases = []
    for changed in (False, True):
        for first in (False, True):
            with tempfile.TemporaryDirectory() as tmp, running_peer(CleanupPeer) as server:
                cases.append(trial(Path(tmp), worker, server, inbox_first=first, edited=changed))
    print(json.dumps(dict(workerSha256=sha(worker), cases=cases), indent=2))
