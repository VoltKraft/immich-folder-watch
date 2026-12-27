"""Exercise two distinct Immich originals selecting one local filename in a named mirror."""
import argparse
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_order

A, B, CONTROL = 'camera-a', 'camera-b', 'control'
NAME, CONTROL_NAME = 'IMG_0001.jpg', 'IMG_0002.jpg'
ALBUM, TITLE = 'one', 'One'
CASES = ('oldest', 'newest', 'tie', 'tie-reverse', 'missing', 'modified', 'failure', 'fallback',
         'mapped', 'occupied', 'occupied-identical', 'case-fold')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assets():
    # Deliberately return the newer camera first and give both colliders equal lengths.
    result = {}
    for key, name, year in ((B, NAME, 2025), (A, NAME, 2024), (CONTROL, CONTROL_NAME, 2026)):
        result[key] = dict(download_order.asset(ALBUM, name, year, 2023), bytes=('private original ' + key).encode())
    return result


class Peer(download_order.OrderedPeer):
    def do_POST(self):
        if self.path != '/api/search/metadata':
            self.server.mutations.append([self.command, self.path])
            return self.reply(409, {})
        if self.headers.get('x-api-key') != download_order.KEY:
            return self.reply(401, {})
        query = json.loads(self.body())
        if query.get('albumIds') != [ALBUM]:
            return self.reply(400, {})
        page = query['page']
        assert page > 0
        members = [(key, row) for key, row in self.server.assets.items() if row['album'] == ALBUM and not row['trashed']]
        # Put each camera on a different response page, including for equal timestamps.
        items = [dict(id=key, originalFileName=row['name'], fileCreatedAt=row['created'], fileModifiedAt=row['modified'])
                 for key, row in members[page-1:page]]
        self.server.pages.append(page)
        return self.reply(200, {'assets': {'items': items, 'nextPage': str(page+1) if page < len(members) else None}})

    def do_GET(self):
        if self.path.endswith('/original'):
            key = self.path.split('/')[3]
            self.server.requests.append(key)
            if key in self.server.unreadable:
                return self.reply(503, {})
        return super().do_GET()

    def mutation(self):
        self.body()
        self.server.mutations.append([self.command, self.path])
        self.reply(409, {})

    do_PUT = do_PATCH = do_DELETE = mutation


def initialize(peer):
    peer.albums = {ALBUM: TITLE}
    peer.assets = assets()
    peer.events, peer.originals, peer.details, peer.requests, peer.pages, peer.mutations = [], [], [], [], [], []
    peer.unreadable = set()


@contextmanager
def running_peer():
    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
        initialize(peer)
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def settings(draft, root, peer, order='oldestFirst'):
    return dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=download_order.KEY,
                allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=10, maxAttempts=1,
                transferOrder=order, sources=[dict(path=str(root), mode='sync', albumName=TITLE, extensions=['.jpg'])])


def state(profile):
    with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
        rows = {name: list(fields) for name, *fields in db.execute('SELECT relative_path, rowid, asset_id, album_name, '
                'file_size, direction, status, last_write_time_utc, last_synchronized_at_utc, tombstone_expires_at_utc '
                'FROM sync_entries ORDER BY rowid')}
        clock = db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchall()
        assert len(clock) <= 1
    return rows, clock[0][0] if clock else None


def trial(worker, area, peer, case, refusal):
    profile, mirror = area / 'profile', area / 'mirror'
    mirror.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    path = mirror / NAME
    evidence = {}

    def call(command, draft=None):
        result = subprocess.run([worker, '--profile', profile, command], input=json.dumps(draft) if draft else None,
                                capture_output=True, encoding='utf-8', timeout=60, env=env)
        assert download_order.KEY not in result.stdout + result.stderr and result.returncode in (0, 1), result.stderr
        output = json.loads(result.stdout)
        if command == 'scan':
            assert bool(result.returncode) == bool(output['failed'])
        else:
            assert result.returncode == 0
        return output

    def scan(stage):
        mark = len(peer.requests)
        report = call('scan')
        rows, clock = state(profile)
        assert not report['uploaded'] and not report['pending'] and not peer.mutations and all(not row['trashed'] for row in peer.assets.values())
        receipts = peer.requests[mark:]
        evidence[stage] = dict(report={k: report[k] for k in ('downloaded','unchanged','pending','failed','uploaded')},
                               requests=receipts, rows=rows, accountClock=clock,
                               files={p.name:digest(p.read_bytes()) for p in mirror.iterdir() if p.is_file()})
        return report, rows, clock, receipts

    order = 'newestFirst' if case in ('newest','tie-reverse','missing') else 'oldestFirst'
    selected = B if case in ('newest','tie','mapped') else A
    if case.startswith('tie'):
        for key in (A,B):
            peer.assets[key]['created'] = download_order.day(2024)
        if case == 'tie-reverse':
            peer.assets = dict(reversed(peer.assets.items()))
    if case == 'missing':
        peer.assets[B].update(created=None, modified=None)
    if case == 'modified':
        peer.assets[A].update(created=None, modified=download_order.day(1990))
    if case == 'mapped':
        peer.assets[A]['album'] = None
    if case in ('failure','fallback'):
        peer.unreadable.add(A)
    if case == 'case-fold':
        peer.assets[B]['name'] = NAME.lower()
    occupied = peer.assets[A]['bytes'] if case == 'occupied-identical' else b'unrelated synthetic bytes'
    if case.startswith('occupied'):
        path.write_bytes(occupied)
        same = path.stat()
    call('save', settings(call('describe'), mirror, peer, order))
    first, rows, clock, receipts = scan('first')
    assert clock and rows[CONTROL_NAME][1:6] == [CONTROL,TITLE,len(peer.assets[CONTROL]['bytes']),1,0]
    assert (mirror / CONTROL_NAME).read_bytes() == peer.assets[CONTROL]['bytes'] and receipts.count(CONTROL) == 1
    control_id = (mirror / CONTROL_NAME).stat()
    if case == 'case-fold' and os.name != 'nt':
        expected = {NAME: A, NAME.lower(): B, CONTROL_NAME: CONTROL}
        assert first['downloaded'] == 3 and not first['failed'] and {n:r[1] for n,r in rows.items()} == expected
        identities = {n:(mirror/n).stat().st_ino for n in expected}
        assert len(set(identities.values())) == 3 and sorted(receipts) == sorted(expected.values())
        peer.assets = dict(reversed(peer.assets.items()))
        restart, after, later, requests = scan('restartCaseSensitive')
        assert not requests and not (restart['failed'] or restart['downloaded']) and (after,later) == (rows,clock)
        assert all((mirror/n).stat().st_ino == identities[n] and (mirror/n).read_bytes() == peer.assets[key]['bytes']
                   for n,key in expected.items())
        return dict(evidence, distinctCaseSensitivePaths=identities)
    first_blocked = refusal and case != 'mapped'
    if first_blocked or case in ('failure','fallback') or case.startswith('occupied'):
        assert first['failed'] and first['downloaded'] == 1 and NAME not in rows
        if case.startswith('occupied'):
            assert path.read_bytes() == occupied and os.path.samestat(same, path.stat())
        else:
            assert not path.exists()
        if first_blocked:
            assert [r for r in receipts if r != CONTROL] == []
        if case in ('failure','fallback') and not first_blocked:
            assert A in receipts and B not in receipts, receipts
        second, again, later, requests = scan('restartBeforeResolution')
        assert second['failed'] and not second['downloaded'] and (again, later) == (rows, clock)
        if case in ('failure','fallback') and not refusal:
            assert A in requests and B not in requests
        if case.startswith('occupied'):
            assert path.read_bytes() == occupied and os.path.samestat(same, path.stat())
        if (first_blocked and case != 'fallback') or case.startswith('occupied'):
            assert not peer.mutations
            return evidence
        if case == 'failure':
            peer.unreadable.clear()
        if case == 'fallback':
            peer.assets[A]['album'] = None
            selected = B
        report, rows, clock, requests = scan('resolved')
        assert report['downloaded'] == 1 and not report['failed'] and requests == [selected], (report, requests)
    else:
        assert first['downloaded'] == 2 and not first['failed'] and receipts.count(selected) == 1, (first, receipts)
        assert [r for r in receipts if r != CONTROL] == [selected]
    assert set(rows) == {NAME,CONTROL_NAME} and rows[NAME][1:6] == [selected,TITLE,len(peer.assets[selected]['bytes']),1,0]
    assert path.read_bytes() == peer.assets[selected]['bytes']
    identity = path.stat()
    if case == 'mapped':
        peer.assets[A]['album'] = ALBUM
    peer.assets = dict(reversed(peer.assets.items()))
    report, next_rows, next_clock, requests = scan('restartReordered')
    assert not report['failed'] and not report['downloaded'] and not requests and (rows, clock) == (next_rows, next_clock)
    assert os.path.samestat(identity, path.stat()) and path.read_bytes() == peer.assets[selected]['bytes']
    if case == 'mapped':
        peer.assets[A]['album'] = None
        report, next_rows, next_clock, requests = scan('otherMemberRemoved')
        assert not report['failed'] and not report['downloaded'] and not requests and (rows,clock) == (next_rows,next_clock)
        assert os.path.samestat(identity,path.stat()) and peer.assets[A]['bytes'] != path.read_bytes() == peer.assets[B]['bytes']
    assert os.path.samestat(control_id,(mirror / CONTROL_NAME).stat())
    evidence.update(winner=selected, preservedFileId=identity.st_ino)
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--case', choices=CASES)
    parser.add_argument('--expect-refusal', action='store_true', help='check the earlier refusal of an unmapped collision')
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    result = {'workerSha256': digest(worker.read_bytes()), 'cases': {}}
    for case in ([args.case] if args.case else CASES):
        with running_peer() as peer, tempfile.TemporaryDirectory() as work:
            try:
                result['cases'][case] = trial(worker, Path(work), peer, case, args.expect_refusal)
            except Exception:
                print(json.dumps({**result, 'failedCase':case, 'requests':peer.requests, 'mutations':peer.mutations}, indent=2), flush=True)
                raise
    print(json.dumps(result, indent=2))
