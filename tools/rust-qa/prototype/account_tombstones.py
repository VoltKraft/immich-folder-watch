"""Reopen an account with an unexpired asset or path tombstone in another named mirror.

Use the Linux worker in a private loopback-only namespace. The optional signed
comparison starts the shipping worker on an independent copy of the same kind
of profile. Each case waits for the real expiry without changing either clock.
"""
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
import time

QA = Path(__file__).resolve().parent
sys.path[:0] = [str(QA), str(QA/'shipping-handover')]
from checkpoint import database, sha
from duplicate_album_titles import photo, running_peer, settings
from first_claim import private_environment, snapshot
from imported_tombstone import copy_database
from large_sync_inventory import REMOTE
from overlapping_uploads import compile_oracle


ASSET = 'remote-id'
NAME = 'remote.jpg'
ALBUMS = {'summer': 'Summer', 'winter': 'Winter'}


def stopped(folder):
    """Inspect an isolated copy so SQLite cannot create sidecars in the donor."""
    with tempfile.TemporaryDirectory() as tmp:
        copy_database(folder/'sync-state.db', Path(tmp))
        state = database(Path(tmp)/'sync-state.db')
    clock, = state['sync_account_status']
    return state['sync_entries'], clock['last_successful_sync_utc']


def shipping_scan(command, folder, env, peer):
    # The second scheduled pull proves the first pull completed, even when
    # suppression leaves no download or mapping write to wait for.
    with subprocess.Popen([*command, folder/'config.yaml', folder/'sync-state.db'],
                          env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) as child:
        try:
            end = time.monotonic() + 30
            while min(peer.events.count(('list', key)) for key in ALBUMS) < 2:
                assert child.poll() is None and time.monotonic() < end, peer.events
                time.sleep(.05)
            child.communicate('stop\n', timeout=15)
            assert child.returncode == 0
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def trial(home, worker, peer, order, *, control=False, shipping=None, scope='asset'):
    """Compare a shared ID, a shared absolute path or a basename alone."""
    assert scope in ('asset', 'nested', 'separate')
    env = private_environment(home)

    def call(*args, draft=None):
        run = subprocess.run([worker, *args], env=env, capture_output=True, timeout=40,
                             input=json.dumps(draft).encode() if draft else b'')
        assert run.returncode == 0, (args[0], run.returncode)
        return json.loads(run.stdout)

    seed = home/'seed'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)
    peer.albums = ALBUMS.copy()
    peer.assets = {ASSET: dict(photo('summer', NAME, ASSET), bytes=REMOTE)}
    roots = {'Summer': home/'Summer', 'Winter': home/'Winter'}
    if scope == 'nested':
        roots['Winter'] = roots['Summer']/'Winter'
    for root in roots.values():
        root.mkdir()
    initial = ('--profile', seed)
    draft = settings(call(*initial, 'describe'), home/'Summer', peer)
    draft['sources'] = [dict(mode='sync', path=str(roots[name]), albumName=name, extensions=['.jpg'])
                        for name in order]
    call(*initial, 'save', draft=draft)
    assert call(*initial, 'scan')['downloaded'] == 1
    source, target = roots['Summer']/NAME, roots['Winter']/NAME
    assert source.read_bytes() == REMOTE and peer.originals == [ASSET]
    source.rename(home/'former.jpg')
    peer.assets[ASSET]['album'] = 'winter'

    # Model a stopped .NET profile with the original 120-second interval.
    # Leave enough time for two scheduled pulls by the signed worker.
    expiry = datetime.now(timezone.utc) + timedelta(seconds=30 if shipping else 10)
    mark, expires = (t.strftime('%Y-%m-%dT%H:%M:%S.%f0+00:00')
                     for t in (expiry - timedelta(seconds=120), expiry))
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    with closing(sqlite3.connect(seed/'active/sync-state.db')) as db:
        with closing(sqlite3.connect(donor/'sync-state.db')) as copy:
            db.backup(copy)
            assert copy.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',)
            with copy:
                assert copy.execute('UPDATE sync_entries SET status=1, last_synchronized_at_utc=?, '
                                    'tombstone_expires_at_utc=? WHERE asset_id=? AND album_name=?',
                                    (mark, expires, ASSET, 'Summer')).rowcount == 1
                if scope != 'asset':
                    # Match CreateTombstoneEntry when the shipping watcher sees
                    # a deletion before an asset ID or fingerprint is available.
                    relative = 'Winter/' + NAME
                    assert copy.execute(
                        'UPDATE sync_entries SET relative_path=?, relative_path_key=?, asset_id=NULL, '
                        'file_size=0, last_write_time_utc=?, direction=0 WHERE status=1',
                        (relative, relative, '1970-01-01T00:00:00.0000000+00:00')).rowcount == 1
                assert copy.execute('UPDATE sync_account_status SET last_successful_sync_utc=?',
                                    (mark,)).rowcount == 1
    untouched = snapshot(donor)
    (old,), old_clock = stopped(donor)
    assert old_clock == mark and old['source_path'] == str(source.parent)
    assert old['status'] == 1 and old['tombstone_expires_at_utc'] == expires
    assert old['asset_id'] == (ASSET if scope == 'asset' else None)
    held_path = Path(old['source_path'])/old['relative_path']
    assert held_path.name == target.name and (held_path == target) == (scope == 'nested')
    if shipping:
        active = home/'reference'
        shutil.copytree(donor, active)
    else:
        offer = call('select-profile', '--offer-import')['importOffer']
        profile = Path(offer['destination'])
        result = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
        assert not result['alreadyImported']
        active = profile/'active'
        assert [s['albumName'] for s in call('describe')['sources']] == order
    assert stopped(active) == ([old], mark)

    reports = []
    completed = None
    for live in (True, False):
        if not live:
            time.sleep(max(0, (expiry - datetime.now(timezone.utc)).total_seconds()) + .1)
        for start in range(1 if shipping else 2):
            peer.originals.clear()
            peer.events.clear()
            expected = not live or control or scope == 'separate'
            download = expected and completed is None
            if shipping:
                shipping_scan(shipping, active, env, peer)
            else:
                report = call('scan')
                assert report['failed'] == report['pending'] == report['uploaded'] == 0, report
                assert report['downloaded'] == int(download), report
                assert report['unchanged'] == int(expected and not download), report
            observed = datetime.now(timezone.utc)
            assert (observed < expiry) == live, 'The process straddled expiry. Repeat the trial.'
            assert {key for kind, key in peer.events if kind == 'list'} == set(ALBUMS)
            assert peer.originals == ([ASSET] if download else []) and not peer.mutations
            assert snapshot(donor) == untouched and not source.exists()
            assert held_path == target or not held_path.exists()
            assert (home/'former.jpg').read_bytes() == REMOTE
            rows, clock = stopped(active)
            assert [r for r in rows if r['status']] == ([old] if live else [])
            current = [r for r in rows if not r['status']]
            if expected:
                row, = current
                assert row['asset_id'] == ASSET and row['album_name'] == 'Winter'
                assert row['source_path'] == str(target.parent) and row['relative_path'] == NAME
                assert row['direction'] == 1 and row['account_scope'] == old['account_scope']
                # The .NET worker samples the account clock after its mapping write.
                assert mark < row['last_synchronized_at_utc'] <= clock
                assert shipping or row['last_synchronized_at_utc'] == clock
                assert target.read_bytes() == REMOTE
                state = (row, clock, target.stat().st_ino)
                assert completed is None or completed == state
                completed = state
            else:
                assert not current and not target.exists() and clock == mark
            reports.append(dict(live=live, restart=bool(start), observed=observed.isoformat(),
                                requests=peer.events.copy(), originals=peer.originals.copy(),
                                mapped=[r['asset_id'] for r in current], clock=clock))
    details = {} if scope == 'asset' else dict(scope=scope, markedPath=str(held_path.relative_to(home)),
                                               targetPath=str(target.relative_to(home)), markedAssetId=old['asset_id'])
    return dict(order=order, marked=mark, expires=expires, donorRetained=True, **details,
                originalSha256=sha(target), observations=reports)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='Require the premature download at edbe2024.')
    parser.add_argument('--paths', action='store_true', help='Compare overlapping and separate roots without an asset ID.')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace with assertions enabled.')
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Pass both --sdk and --signed-package for the signed comparison.')
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=sha(worker), control=args.control)
    with tempfile.TemporaryDirectory() as directory:
        trials = {'rust': None}
        if args.sdk:
            trials['shipping'], result['signedAssemblies'] = compile_oracle(
                args.sdk.resolve(), args.signed_package.resolve(), Path(directory)/'observer')
        for label, command in trials.items():
            result[label] = []
            for scope in (('nested', 'separate') if args.paths else ('asset',)):
                for selection in (['Summer', 'Winter'], ['Winter', 'Summer']):
                    with tempfile.TemporaryDirectory() as tmp, running_peer() as server:
                        result[label].append(trial(Path(tmp), worker, server, selection,
                                                   control=args.control and not command, shipping=command, scope=scope))
    print(json.dumps(result, indent=2))
