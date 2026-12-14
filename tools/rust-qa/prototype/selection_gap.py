"""Check an expired imported album mark across an intervening start on Linux x64."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from account_tombstones import ALBUMS, ASSET, private_environment, snapshot, stopped
from checkpoint import sha
from duplicate_album_titles import photo, running_peer, settings
from large_sync_inventory import LOCAL, REMOTE
from overlap_delete import source
from overlap_tombstone import CleanupPeer, Y, Y_DIGEST, Y_ID, donor_copy
from selection_guard import CONFLICT


def observe(home, worker, peer, tick, inbox_first, gap, library, alternate):
    env = private_environment(home)

    def call(*args, draft=None):
        p = subprocess.run([worker, *args], env=env, capture_output=True, timeout=40,
                           input=json.dumps(draft).encode() if draft else b'')
        assert p.returncode in (0, 1), (args[0], p.returncode)
        r = json.loads(p.stdout)
        assert p.returncode == int(bool(r.get('failed'))), (args[0], p.returncode)
        return r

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
    x.write_bytes(LOCAL)
    before = x.stat()
    peer.assets[ASSET].update(album=None, trashed=True)
    child = source(mirror, 'sync', '' if library else 'Winter')
    child['excludeFileNames'] = [y.name]
    sources = [child, source(inbox, 'uploadAll', remove=True)]
    if inbox_first:
        sources.reverse()
    initial = sources
    if gap == 'folder':
        initial = [source(home/'elsewhere', 'uploadAll')]
    elif gap == 'upload':
        initial = [dict(source(mirror, 'uploadAll'), excludeFileNames=[x.name])]
    elif gap in ('account', 'filter'):
        initial = [dict(source(mirror, 'sync', 'Summer'), excludeFileNames=[x.name])]
        alternate.albums, alternate.assets = ALBUMS.copy(), {}
    call('--profile', config, 'save', draft=dict(draft, sources=initial))
    expiry = datetime.now(timezone.utc) - timedelta(seconds=15)
    old, mark = donor_copy(seed/'active', donor, expiry)
    if tick:
        expires = expiry.strftime('%Y-%m-%dT%H:%M:%S.%f1+00:00')
        with closing(sqlite3.connect(donor/'sync-state.db')) as db, db:
            assert db.execute('UPDATE sync_entries SET tombstone_expires_at_utc=?', (expires,)).rowcount == 1
        (old,), clock = stopped(donor)
        assert old['tombstone_expires_at_utc'] == expires and clock == mark
    shutil.copyfile(config/'active/config.yaml', donor/'config.yaml')
    original = snapshot(donor)
    offer = call('select-profile', '--offer-import')['importOffer']
    profile = Path(offer['destination'])
    assert not call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])['alreadyImported']
    active = profile/'active'
    assert stopped(active) == ([old], mark)
    if gap != 'direct':
        if gap == 'account':
            call('save', draft=dict(call('describe'), apiKey=draft['apiKey'],
                                    serverUrl=f'http://127.0.0.1:{alternate.server_port}/api'))
        empty = call('scan')
        assert not empty['failed'] and not empty['uploaded'] and not peer.mutations and x.read_bytes() == LOCAL
        call('save', draft=dict(call('describe'), serverUrl=draft['serverUrl'],
                                apiKey=draft['apiKey'], sources=sources))
    kept = stopped(active)[0] == [old]
    saved = call('describe')['sources']
    assert [s['path'] for s in saved] == [s['path'] for s in sources]
    y.write_bytes(Y)
    peer.allowed_uploads = {x.name: (LOCAL, None if library else 'winter'), y.name: (Y, None)}
    peer.inbox_file, peer.before_cleanup = y, []
    peer.originals.clear()
    first = call('scan')
    assert not y.exists() and peer.before_cleanup == [True] and peer.assets[Y_ID]['bytes'] == Y
    assert not alternate.mutations and peer.assets[ASSET]['bytes'] == REMOTE and peer.assets[ASSET]['trashed']
    assert snapshot(donor) == original
    result = dict(tick=tick, inboxFirst=inbox_first, library=library, gap=gap, rowBeforeSwitch=kept,
                  kept=x.is_file(), uploads=[m[1] for m in peer.mutations if m[0] == 'POST'],
                  uploaded=first['uploaded'], independent=True, donorPreserved=True)
    if not kept:
        assert not x.exists() and peer.assets['uploaded-x.jpg']['bytes'] == LOCAL
        assert sorted(result['uploads']) == ['x.jpg'] * (1 if inbox_first else 2) + ['y.jpg']
        return result

    def check(report, uploaded):
        assert report['failed'] == len(report['errors']) == 1
        assert CONFLICT in report['errors'][0] and str(x) in report['errors'][0]
        assert report['uploaded'] == uploaded and report['downloaded'] == report['pending'] == 0
        assert x.read_bytes() == LOCAL and x.stat().st_ino == before.st_ino
        assert x.stat().st_mtime_ns == before.st_mtime_ns
        assert peer.mutations == [['POST', y.name, Y_DIGEST]] and peer.originals == [Y_ID]
        assert stopped(active) == ([old], report['lastSuccessfulSync'])
        assert snapshot(donor) == original

    check(first, 1)
    second = call('scan')
    check(second, 0)
    assert first['lastSuccessfulSync'] == second['lastSuccessfulSync'] > mark
    return dict(result, conflict=True, restarted=True, editedSha256=sha(x))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='Require the earlier failures at 7fb475ba.')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    worker = args.worker.resolve(strict=True)
    cases = []
    with running_peer(CleanupPeer) as alternate:
        for tick, gap in ((True, 'filter'), (False, 'filter'), (True, 'account'),
                          (True, 'upload'), (False, 'upload'),
                          (True, 'folder'), (False, 'folder'), (True, 'direct')):
            for lib in (True, False):
                for first in (False, True):
                    with tempfile.TemporaryDirectory() as d, running_peer(CleanupPeer) as peer:
                        result = observe(Path(d), worker, peer, tick, first, gap, lib, alternate)
                        expected = not (args.control and (gap in ('upload', 'filter') or (tick and gap != 'direct')))
                        assert result['kept'] == result['rowBeforeSwitch'] == expected, result
                        cases.append(result)
    print(json.dumps(dict(workerSha256=sha(worker), control=args.control, cases=cases), indent=2))
