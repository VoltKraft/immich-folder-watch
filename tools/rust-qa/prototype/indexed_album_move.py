"""Rename an owned album remotely in the watcher that received all 257 originals."""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from album_rename_conflict import history
from large_album_rename import AFTER, BEFORE, RenamePeer, identity
from reserved_album import albums
from upload_new_stop import monitoring, stop, wait_report


COUNT = 257
TAIL = 'photo-257'
REFUSAL = 'could not verify or publish the album directory move'
STOP_ERROR = 'storage worker reported unsuccessful writes'


class Peer(RenamePeer):
    """Page the inventory and allow only the initial album creation."""

    do_PATCH = albums.Peer.reject_mutation

    def do_POST(self):
        if self.path != '/api/search/metadata':
            return super().do_POST()
        if self.headers.get('x-api-key') != albums.download_order.KEY:
            return self.reply(401, {})
        query = json.loads(self.body())
        page, size = query['page'], query['size']
        if page < 1 or size < 1 or not (query.get('isNotInAlbum') or query.get('albumIds') == [albums.LEFT]):
            return self.reply(400, {})
        album = None if query.get('isNotInAlbum') else albums.LEFT
        rows = [dict(id=asset, originalFileName=item['name'], fileCreatedAt=item['created'],
                     fileModifiedAt=item['modified']) for asset, item in self.server.assets.items()
                if item['album'] == album and not item['trashed']]
        start = (page - 1) * size
        self.server.pages.append((album, page))
        self.reply(200, dict(assets=dict(items=rows[start:start + size],
                                         nextPage=str(page + 1) if start + size < len(rows) else None)))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def inspect(media, folder, assets):
    directory = media/folder
    assert {path for path in media.iterdir() if not path.name.startswith('.ifw-internal-')} == {directory}
    files = {path.name for path in directory.iterdir() if path.is_file()}
    assert files == {item['name'] for item in assets.values()}
    identities = {}
    for asset, item in assets.items():
        path = directory/item['name']
        assert path.read_bytes() == item['bytes'], asset
        identities[asset] = identity(path)
    assert len({tuple(value) for value in identities.values()}) == COUNT
    return identity(directory), identities


@contextmanager
def obstruct(media, child):
    """Make publication fail at the filesystem, leaving the mappings eligible."""
    if os.name == 'nt':
        # The CRT reader does not share delete access on this NTFS child.
        with child.open('rb') as handle:
            yield 'child-reader'
            assert os.path.samestat(os.fstat(handle.fileno()), child.stat())
    else:
        mode = stat.S_IMODE(media.stat().st_mode)
        try:
            media.chmod(mode & ~0o222)
            assert not os.access(media, os.W_OK), 'Run --hold as an unprivileged user'
            yield 'read-only-parent'
        finally:
            media.chmod(mode)


def trial(worker, home, peer, hold, previous):
    media, profile = home/'mirror', home/'profile'
    media.mkdir()
    peer.owned, peer.albums, peer.assets, peer.pages = True, {}, {}, []
    argv = [str(worker), '--profile', str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    database = profile/'active/sync-state.db'
    stages = {}

    def call(action, draft=None):
        result = subprocess.run([*argv, action], input=json.dumps(draft).encode() if draft else None,
                                capture_output=True, check=True, env=env, timeout=120)
        return json.loads(result.stdout)

    def verify(label, folder, title, expected, ownership, report):
        rows, leases, clock = history(database)
        assert rows == expected and clock == baseline_clock, (label, digest(rows), digest(expected), clock)
        assert leases == ownership, (label, leases, ownership, report)
        assert peer.albums == {albums.LEFT: title}
        assert peer.mutations == [['POST', '/api/albums', {'albumName': BEFORE}]], peer.mutations
        assert peer.originals == received
        assert inspect(media, folder, peer.assets) == identities
        stages[label] = dict(folder=folder, title=title, leases=leases, mappingSha256=digest(rows),
                             albumReads=peer.album_reads, report=report)

    call('save', dict(albums.settings(call('describe'), media, peer), maxBatchSize=100))
    with monitoring(argv, env) as (proc, reports):
        def settle(count, refused=False):
            # Cross two new inventories so a queued report cannot stand for a retry.
            start = peer.album_reads
            report = wait_report(reports, lambda r: peer.album_reads >= start + 2 and
                                 (r['failed'] or (not refused and r['unchanged'] == count)), timeout=180)
            assert not any(report[k] for k in ('uploaded', 'downloaded', 'pending')), report
            assert report['nativeWatchSources'] == 1 and not report['periodicOnlySources'], report
            if refused:
                assert report['failed'] == 1 and REFUSAL in report['syncError'], report
            else:
                assert not report['failed'], report
            return report

        warm = wait_report(reports, lambda r: peer.album_reads or r['failed'])
        assert not warm['failed'], warm
        (media/BEFORE).mkdir()
        settle(1)
        assert peer.originals == [albums.FIRST]
        keys = (f'photo-{i:03d}' for i in range(2, COUNT))
        peer.assets = {**peer.assets, **{k: albums.photo(albums.LEFT, k + '.jpg', k) for k in keys}}
        settle(COUNT - 1)
        assert len(peer.originals) == COUNT - 1 and (albums.LEFT, 2) in peer.pages
        peer.assets = {**peer.assets, TAIL: albums.photo(albums.LEFT, TAIL + '.jpg', TAIL)}
        before = settle(COUNT)
        received = list(peer.originals)
        assert len(received) == COUNT and set(received) == set(peer.assets) and received[-1] == TAIL
        baseline, held, baseline_clock = history(database)
        assert set(baseline) == set(received) and len(baseline_clock) == 1
        assert baseline[TAIL][0] == max(row[0] for row in baseline.values())
        first = baseline[albums.FIRST]
        key = str.upper if first[5] == first[4].upper() else str
        assert [row[1:] for row in held] == [(first[1], first[3], key(BEFORE), albums.LEFT)], held
        moved = {}
        for asset, row in baseline.items():
            name = peer.assets[asset]['name']
            assert Path(row[2]) == media and row[1:4] == first[1:4]
            assert row[4] == str(Path(BEFORE)/name) and row[5] == key(row[4])
            assert row[7] == BEFORE and row[10:12] == (1, 0)
            target = str(Path(AFTER)/name)
            moved[asset] = (*row[:4], target, key(target), asset, AFTER, *row[8:])
        identities = inspect(media, BEFORE, peer.assets)
        verify('before', BEFORE, BEFORE, baseline, held, before)
        verify('stable', BEFORE, BEFORE, baseline, held, settle(COUNT))

        with obstruct(media, media/BEFORE/(TAIL + '.jpg')) if hold else nullcontext() as obstruction:
            peer.albums = {albums.LEFT: AFTER}
            if hold or previous:
                for label in ('refused', 'retry'):
                    verify(label, BEFORE, AFTER, baseline, [] if previous else held, settle(COUNT, refused=True))

        # On NTFS the old watcher blocks its own move even without an external
        # reader. On Linux it finishes after release but cannot restore its lease.
        blocked = previous and not hold
        if not blocked:
            renamed = settle(COUNT)
            ownership = history(database)[1]
            expected = [] if previous else [(first[1], first[3], key(AFTER), albums.LEFT)]
            assert [row[1:] for row in ownership] == expected, ownership
            verify('renamed', AFTER, AFTER, moved, ownership, renamed)
            verify('settled', AFTER, AFTER, moved, ownership, settle(COUNT))
        # A refused publication counts as a failed write for the full storage
        # session, including after a later successful move in the same process.
        code = stop(proc)
        diagnostic = proc.stderr.read().strip()
        if hold or previous:
            assert code == 1 and json.loads(diagnostic) == {'error': STOP_ERROR}, (code, diagnostic)
        else:
            assert code == 0 and not diagnostic, (code, diagnostic)
    if blocked:
        assert history(database) == (baseline, [], baseline_clock)
    else:
        assert history(database) == (moved, ownership, baseline_clock)
        reopened = call('scan')
        assert reopened['unchanged'] == COUNT
        assert not any(reopened[k] for k in ('failed', 'pending', 'uploaded', 'downloaded')), reopened
        # Ownership is process-local. Only the new worker should retire the lease.
        verify('reopened', AFTER, AFTER, moved, [], reopened)
    return dict(count=COUNT, previous=previous, obstruction=obstruction, stages=stages, directoryId=identities[0],
                stopExit=code, stopError=STOP_ERROR if diagnostic else None,
                fileIdsSha256=digest(identities[1]), rowIdsSha256=digest({k: r[0] for k, r in baseline.items()}),
                tail=dict(asset=TAIL, rowId=baseline[TAIL][0], identity=identities[1][TAIL]),
                originals=len(received), mutations=peer.mutations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--hold', action='store_true', help='refuse two moves and then release the obstruction')
    parser.add_argument('--previous', action='store_true', help='require the lost ownership observed on 0b717dbc')
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.previous:
        if os.name == 'nt' and args.hold:
            parser.error('On NTFS use --previous without --hold to observe the old worker blocking its own move')
        if os.name != 'nt' and not args.hold:
            parser.error('On Linux use --previous with --hold to observe the lost lease')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp, albums.running_peer(Peer) as server:
        report = trial(worker, Path(tmp).resolve(), server, args.hold, args.previous)
    report['workerSha256'] = hashlib.sha256(worker.read_bytes()).hexdigest()
    encoded = json.dumps(report, indent=2)
    if args.output:
        with args.output.open('x', encoding='utf-8') as output:
            print(encoded, file=output)
    else:
        print(encoded)
