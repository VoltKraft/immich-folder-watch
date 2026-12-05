"""Exercise native Linux album paths and upgrade a real flattened Rust mirror."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import duplicate_album_titles as albums
from reserved_album import settings

LITERAL, FLAT = r'Family\2026', 'Family_2026'
TITLES = {'literal': LITERAL, 'underscore': FLAT, 'slash': 'Trips/2026'}
LITERAL_PHOTO, FLAT_PHOTO = LITERAL + '/photo.jpg', FLAT + '/photo.jpg'
CONTROL = {'Trips_2026/trip.jpg': 'trip', 'root.jpg': 'root'}
BOTH = {LITERAL_PHOTO: 'first', FLAT_PHOTO: 'second', **CONTROL}
DONOR_REVISION = 'c432f31c25c6198d5c76bdd75f0068fec01ba49e'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def native_id(path):
    info = path.stat()
    assert info.st_ino
    return [info.st_dev, info.st_ino]


def local_files(mirror):
    return {f.relative_to(mirror).as_posix(): [native_id(f), digest(f)] for f in mirror.rglob('*.jpg')}


def add_neighbors(peer):
    peer.albums = dict(TITLES)
    peer.assets.update(second=albums.photo('underscore', 'photo.jpg', 'second'),
                       trip=albums.photo('slash', 'trip.jpg', 'trip'), root=albums.photo(None, 'root.jpg', 'root'))


class Peer(albums.Peer):
    def reject_mutation(self):
        if self.command == 'POST' and self.path == '/api/albums':
            album = json.loads(self.body())['albumName']
            self.server.mutations.append([self.command, self.path, album])
            return self.reply(409, {})
        return super().reject_mutation()


@contextmanager
def setup(worker, area):
    profile, mirror = area / 'profile', area / 'mirror'
    mirror.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    with albums.running_peer(Peer) as peer:
        peer.albums = {'literal': LITERAL}
        peer.assets = {'first': albums.photo('literal', 'photo.jpg', 'first')}
        settings(worker, profile, mirror, peer, env)

        def scan(binary=worker):
            child = subprocess.run([binary, '--profile', profile, 'scan'], capture_output=True, env=env, timeout=45)
            assert albums.download_order.KEY.encode() not in child.stdout + child.stderr
            report = json.loads(child.stdout)
            assert child.returncode == int(bool(report['failed'])), (child.returncode, report)
            return {k: report[k] for k in ('uploaded', 'downloaded', 'failed', 'pending', 'errors')}

        yield profile, mirror, peer, scan


def verify_rows(profile, mirror, peer, expected):
    rows, clock = albums.state(profile)
    assert {p: r[1] for p, r in rows.items()} == expected, (rows, expected)
    assert set(local_files(mirror)) == set(expected), list(mirror.rglob('*.jpg'))
    for path, key in expected.items():
        asset = peer.assets[key]
        assert (mirror / path).read_bytes() == asset['bytes'], (path, key)
        assert rows[path][2:6] == [peer.albums.get(asset['album'], ''), len(asset['bytes']),
                                    int(not key.startswith('uploaded-')), 0], (path, rows[path])
    assert all(not a['trashed'] for a in peer.assets.values())
    return {'rows': rows, 'clock': clock, 'files': local_files(mirror)}


def upload_then_restart(worker, profile, mirror, peer, scan):
    expected = dict(BOTH)
    changes = {}
    for album in ('literal', 'underscore'):
        name = f'from-{album}.jpg'
        path = TITLES[album] + '/' + name
        data = ('local photo for ' + album).encode()
        (mirror / path).write_bytes(data)
        peer.allowed_uploads[name] = (data, album)
        expected[path] = 'uploaded-' + name
        changes[name] = album
    before = len(peer.originals)
    sent = scan(worker)
    assert (sent['uploaded'], sent['downloaded'], sent['failed'], sent['pending']) == (2, 0, 0, 0), (sent, peer.mutations)
    assert len(peer.mutations) == 4, peer.mutations
    assert sorted(m[1] for m in peer.mutations if m[0] == 'POST') == sorted(changes), peer.mutations
    puts = [(m[1], m[2]['ids']) for m in peer.mutations if m[0] == 'PUT']
    assert sorted(puts) == sorted((f'/api/albums/{owner}/assets', ['uploaded-' + name]) for name, owner in changes.items()), puts
    assert all(peer.assets['uploaded-' + name]['album'] == owner for name, owner in changes.items())
    committed = verify_rows(profile, mirror, peer, expected)
    restarted = scan(worker)
    assert not any(restarted[k] for k in ('uploaded', 'downloaded', 'pending', 'failed')), restarted
    assert len(peer.originals) == before and len(peer.mutations) == 4, (peer.originals[before:], peer.mutations)
    assert verify_rows(profile, mirror, peer, expected) == committed
    return {'uploads': sent, 'restart': restarted, 'state': committed, 'mutations': list(peer.mutations)}


def fresh(worker, area, old):
    with setup(worker, area) as (profile, mirror, peer, scan):
        add_neighbors(peer)
        observed = scan()
        expected = CONTROL if old else BOTH
        assert bool(observed['failed']) == old and observed['downloaded'] == len(expected), observed
        assert Counter(peer.originals) == Counter(expected.values()) and not peer.mutations, (peer.originals, peer.mutations)
        initial = verify_rows(profile, mirror, peer, expected)
        result = {'firstScan': observed, 'initialState': initial, 'originals': list(peer.originals)}
        assert not (mirror / 'Trips').exists() and not (mirror / 'Family').exists()
        if old:
            return result
        assert native_id(mirror / LITERAL) != native_id(mirror / FLAT)
        result['localUploads'] = upload_then_restart(worker, profile, mirror, peer, scan)
        saved = albums.state(profile)
        regular_directories = {d.name for d in mirror.iterdir() if d.is_dir()}
        for owner, title in [('reserved-backslash', r'Other\.ifw-internal-test'), ('reserved-slash', 'Other/.ifw-internal-test')]:
            peer.albums = {**TITLES, owner: title}
            peer.assets[owner] = albums.photo(owner, 'hidden.jpg', owner)
            refused = scan()
            assert refused['failed'] and not any(refused[k] for k in ('downloaded', 'uploaded', 'pending')), refused
            assert albums.state(profile) == saved and len(peer.mutations) == 4
            assert Counter(peer.originals) == Counter(BOTH.values()), peer.originals
            assert local_files(mirror) == result['localUploads']['state']['files']
            assert {d.name for d in mirror.iterdir() if d.is_dir()} == regular_directories
            result[owner] = refused
            del peer.assets[owner]
        return result


def upgrade(previous, candidate, area, mode):
    with setup(previous, area) as (profile, mirror, peer, scan):
        seeded = scan()
        assert seeded['downloaded'] == 1 and not seeded['failed'] and peer.originals == ['first']
        donor = verify_rows(profile, mirror, peer, {FLAT_PHOTO: 'first'})
        previous_dir = native_id(mirror / FLAT)
        assert not (mirror / LITERAL).exists()
        add_neighbors(peer)
        if mode == 'untracked':
            (mirror / FLAT / 'new-local.jpg').write_bytes(b'independent local photo')
        elif mode == 'edited':
            # A different original can have the same size, timestamp and inode as the download.
            file = mirror / FLAT_PHOTO
            timestamp = file.stat()
            file.write_bytes(b'!' * timestamp.st_size)
            os.utime(file, ns=(timestamp.st_atime_ns, timestamp.st_mtime_ns))
        elif mode == 'occupied':
            (mirror / LITERAL).mkdir()
            (mirror / LITERAL / 'new-local.jpg').write_bytes(b'independent destination photo')
        elif mode == 'occupied-staging':
            # The donor leaves an empty private work directory after publishing a file.
            staging, = (mirror / FLAT).glob('.ifw-internal-*')
            assert staging.is_dir() and not list(staging.iterdir())
            (staging / 'held.jpg').write_bytes(b'pending recovery data')
        before = local_files(mirror)
        destination_id = native_id(mirror / LITERAL) if (mirror / LITERAL).exists() else None
        first = scan(candidate)
        first_requests = list(peer.originals)
        attempts = [first, scan(candidate)]
        assert not peer.mutations and all(not a['trashed'] for a in peer.assets.values()), (mode, attempts, peer.mutations)
        receipt = {'donor': donor, 'formerDirectoryId': previous_dir, 'scans': attempts,
                   'originalRequests': list(peer.originals), 'requestsOnReopen': peer.originals[len(first_requests):]}
        if mode == 'clean':
            assert not any(attempts[-1][k] for k in ('failed', 'uploaded', 'downloaded', 'pending')), attempts
            recovered = verify_rows(profile, mirror, peer, BOTH)
            assert recovered['rows'][LITERAL_PHOTO] == donor['rows'][FLAT_PHOTO]
            assert recovered['files'][LITERAL_PHOTO] == before[FLAT_PHOTO]
            assert native_id(mirror / LITERAL) == previous_dir != native_id(mirror / FLAT)
            assert peer.originals == first_requests, receipt
            assert Counter(first_requests) == Counter(['first', 'first', 'second', 'trip', 'root']), receipt
            receipt.update(recovered=recovered, localUploads=upload_then_restart(candidate, profile, mirror, peer, scan))
        else:
            assert all(r['failed'] and not r['uploaded'] for r in attempts), (mode, attempts)
            rows, clock = albums.state(profile)
            assert {p: r[1] for p, r in rows.items()} == {FLAT_PHOTO: 'first', **CONTROL}, (mode, rows)
            assert rows[FLAT_PHOTO] == donor['rows'][FLAT_PHOTO], (mode, rows)
            for path, asset in CONTROL.items():
                assert (mirror / path).read_bytes() == peer.assets[asset]['bytes']
            after = local_files(mirror)
            assert {p: v for p, v in after.items() if p not in CONTROL} == before, (mode, after, before)
            assert native_id(mirror / FLAT) == previous_dir
            assert (native_id(mirror / LITERAL) if (mirror / LITERAL).exists() else None) == destination_id
            assert 'second' not in peer.originals and not attempts[-1]['downloaded'], (mode, peer.originals)
            receipt.update(protectedFiles=after, destinationId=destination_id, rows=rows, clock=clock)
        return receipt


def transfer_history(previous, candidate, area):
    with setup(previous, area) as (profile, mirror, peer, scan):
        assert scan()['downloaded'] == 1
        name = 'already-uploaded.jpg'
        data = b'local historical upload'
        (mirror / FLAT / name).write_bytes(data)
        peer.allowed_uploads[name] = (data, 'literal')
        assert scan()['uploaded'] == 1 and peer.assets['uploaded-' + name]['album'] == 'literal'
        old_paths = {FLAT_PHOTO: 'first', FLAT + '/' + name: 'uploaded-' + name}
        before = verify_rows(profile, mirror, peer, old_paths)
        folder_id = native_id(mirror / FLAT)
        mutations = list(peer.mutations)
        assert len(mutations) == 2 and mutations[1] == ['PUT', '/api/albums/literal/assets', {'ids': ['uploaded-' + name]}]
        migrated = scan(candidate)
        assert not any(migrated[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), migrated
        new_paths = {LITERAL_PHOTO: 'first', LITERAL + '/' + name: 'uploaded-' + name}
        after = verify_rows(profile, mirror, peer, new_paths)
        assert Counter(peer.originals) == Counter(['first', 'first', 'uploaded-' + name]), peer.originals
        assert native_id(mirror / LITERAL) == folder_id and not (mirror / FLAT).exists()
        for field in ('rows', 'files'):
            assert {Path(p).name: v for p, v in before[field].items()} == {Path(p).name: v for p, v in after[field].items()}
        assert after['clock'] == before['clock']
        restart = scan(candidate)
        assert not any(restart[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), restart
        assert verify_rows(profile, mirror, peer, new_paths) == after
        assert len(peer.originals) == 3 and peer.mutations == mutations, (peer.originals, peer.mutations)
        return {'before': before, 'migrated': after, 'folderId': folder_id, 'originalRequests': peer.originals,
                'mutations': mutations, 'migrationReport': migrated, 'restart': restart}


def changed_membership(previous, candidate, area):
    with setup(previous, area) as (profile, mirror, peer, scan):
        assert scan()['downloaded'] == 1
        donor = verify_rows(profile, mirror, peer, {FLAT_PHOTO: 'first'})
        folder_id = native_id(mirror / FLAT)
        add_neighbors(peer)

        class ChangeAtOriginal:
            fired = False

            def hold(self, direction):
                if direction == 'download' and peer.originals[-1] == 'first' and not self.fired:
                    self.fired = True
                    peer.assets['first']['album'] = 'underscore'

        peer.transfer_gate = ChangeAtOriginal()
        attempts = []
        for _ in range(2):
            report = scan(candidate)
            attempts.append(report)
            assert peer.transfer_gate.fired and report['failed'] and not report['uploaded'], (report, peer.originals)
            rows, _ = albums.state(profile)
            assert {p: r[1] for p, r in rows.items()} == {FLAT_PHOTO: 'first', **CONTROL}, rows
            assert rows[FLAT_PHOTO] == donor['rows'][FLAT_PHOTO]
            assert local_files(mirror)[FLAT_PHOTO] == donor['files'][FLAT_PHOTO]
            assert native_id(mirror / FLAT) == folder_id and not (mirror / LITERAL).exists()
            assert not peer.mutations and not any(a['trashed'] for a in peer.assets.values())
        assert not attempts[-1]['downloaded'] and 'second' not in peer.originals
        return {'donor': donor, 'scans': attempts, 'originalRequests': peer.originals, 'formerDirectoryId': folder_id,
                'rows': rows, 'membershipAfterCompare': peer.assets['first']['album'], 'mutations': peer.mutations}


def busy_upgrade(previous, candidate, area):
    with setup(previous, area) as (profile, mirror, peer, scan):
        peer.assets['later'] = albums.photo('literal', 'later.jpg', 'later')
        assert scan()['downloaded'] == 2
        old_paths = {FLAT_PHOTO: 'first', FLAT + '/later.jpg': 'later'}
        donor = verify_rows(profile, mirror, peer, old_paths)
        folder_id = native_id(mirror / FLAT)
        reached, release = threading.Event(), threading.Event()

        class PauseAtFirstOriginal:
            def hold(self, direction):
                if direction == 'download' and not reached.is_set():
                    reached.set()
                    assert release.wait(20), 'Timed out waiting for the independent SQLite writer.'

        peer.transfer_gate = PauseAtFirstOriginal()
        db = profile / 'active' / 'sync-state.db'
        with ThreadPoolExecutor(max_workers=1) as executor:
            first = executor.submit(scan, candidate)
            try:
                assert reached.wait(15), 'Worker did not start verifying the saved original.'
                with closing(sqlite3.connect(db, isolation_level=None, timeout=3)) as writer:
                    writer.execute('BEGIN IMMEDIATE')
                    assert writer.in_transaction and (mirror / FLAT).is_dir() and not (mirror / LITERAL).exists()
                    release.set()
                    interrupted = first.result(timeout=40)
                    assert writer.in_transaction and interrupted['failed'] and not interrupted['downloaded'], interrupted
                    assert any('busy' in message.lower() for message in interrupted['errors']), interrupted
                    assert native_id(mirror / FLAT) == folder_id and not (mirror / LITERAL).exists()
                    locked = verify_rows(profile, mirror, peer, old_paths)
                    assert locked == donor and not peer.mutations
                    writer.rollback()
            finally:
                release.set()
        peer.transfer_gate = None
        new_paths = {LITERAL_PHOTO: 'first', LITERAL + '/later.jpg': 'later'}

        original_count = len(peer.originals)
        recovered = scan(candidate)
        assert not any(recovered[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), recovered
        state = verify_rows(profile, mirror, peer, new_paths)
        assert state['clock'] == donor['clock'] and native_id(mirror / LITERAL) == folder_id and not (mirror / FLAT).exists()
        for path, row in state['rows'].items():
            assert row == donor['rows'][FLAT + '/' + Path(path).name]
            assert state['files'][path] == donor['files'][FLAT + '/' + Path(path).name]
        assert sorted(peer.originals[original_count:]) == ['first', 'later'] and not peer.mutations
        final = scan(candidate)
        assert not any(final[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), final
        assert verify_rows(profile, mirror, peer, new_paths) == state and len(peer.originals) == original_count + 2
        return {'donor': donor, 'refusedWhileLocked': interrupted, 'stateWhileLocked': locked, 'recovery': recovered,
                'originalRequests': peer.originals, 'retainedFolderId': folder_id, 'state': state, 'finalRestart': final}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--previous-worker', type=Path, help='extracted c432f31 worker used to populate the previous mirror')
    inputs.add_argument('--old', action='store_true', help='reproduce the flattened path and same-directory collision')
    args = parser.parse_args()
    if not sys.platform.startswith('linux'):
        parser.error('This trial requires Linux filename semantics.')
    worker = args.worker.resolve(strict=True)
    previous = worker if args.old else args.previous_worker.resolve(strict=True)
    donor_sha = digest(previous)
    assert previous.with_name('REVISION.txt').read_text().strip() == DONOR_REVISION
    assert (donor_sha + '  ' + previous.name) in previous.with_name('SHA256SUMS').read_text().splitlines()
    with tempfile.TemporaryDirectory(prefix='ifw-album-separator-') as name:
        home = Path(name)
        result = {'workerSha256': digest(worker), 'previousWorkerSha256': donor_sha,
                  'previousRevision': DONOR_REVISION, 'oldControl': args.old,
                  'fresh': fresh(worker, home / 'fresh', args.old)}
        for mode in (('old-control',) if args.old else ('clean', 'untracked', 'edited', 'occupied', 'occupied-staging')):
            result[mode] = upgrade(previous, worker, home / mode, mode)
        if not args.old:
            result['previousTransfers'] = transfer_history(previous, worker, home / 'previous-transfers')
            result['membershipChangedDuringComparison'] = changed_membership(previous, worker, home / 'membership-change')
            result['busyUpgrade'] = busy_upgrade(previous, worker, home / 'busy')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
