"""Check upload batching for identical and nested sources in both configuration orders."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlapping_uploads as shared
from upload_batch_interval import BatchPeer, INTERVAL, wait
from upload_queue_order import worker_session


PHOTOS = ('first.jpg', 'second.jpg')


def checkpoints(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        return db.execute('SELECT asset_id, rowid, last_synchronized_at_utc FROM sync_entries '
                          'ORDER BY asset_id, rowid').fetchall()


def check_mappings(rows, names, nested, album_first, previous, shipping):
    # The signed worker keeps the source whose event won admission. In Rust
    # the first configured source owns the row. Preserve the named album.
    assignments = []
    assert len(rows) == len(names) * (2 if previous and nested else 1), rows
    for name in names:
        parent = ('pictures', 'Child/' + name if nested else name)
        child = ('child', name) if nested else parent
        found = [(src, rel, album) for src, rel, album, asset in rows if asset == 'id-' + name]
        if shipping:
            assert found in [[(*parent, '')], [(*child, 'Child')]], rows
            if found[0][2]:
                assignments.append(('Child', name))
        else:
            if previous and nested:
                assert found == [(*child, 'Child'), (*parent, '')], rows
            else:
                owner = child if album_first else parent
                assert found == [(*owner, '' if previous and album_first else 'Child')], rows
            assignments.append(('Child', name))
    return assignments


def run(worker, root, *, child_mode, album_first, count, previous=False, oracle=None):
    """Use a fresh watch deadline and a fresh mapping database for each batch."""
    shipping = oracle is not None
    profile, media = root / 'profile', root / 'Pictures'
    nested = child_mode is not None
    inbox = media/'Child' if nested else media
    inbox.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), XDG_CONFIG_HOME=str(root/'config'), XDG_DATA_HOME=str(root/'data'),
               XDG_STATE_HOME=str(root/'state'), NO_PROXY='127.0.0.1')
    database = root / 'shipping.db' if shipping else profile / 'active/sync-state.db'
    command = ([*oracle, profile/'active/config.yaml', database, '--observe-queue']
               if shipping else [worker, '--profile', profile, 'watch'])
    names = PHOTOS[:count]
    posts = sorted(names * (2 if previous and nested else 1))
    with shared.serving(desktop_checks=True, handler=BatchPeer) as peer:
        peer.receipts = []
        peer.shipping_desktop = False
        peer.originals = {name:('Private overlap original ' + name).encode() for name in names}
        for name in names:
            (root/name).write_bytes(peer.originals[name])
        source = dict(path=str(media), mode='uploadNew', extensions=['.jpg'])
        sources = [dict(source, includeSubdirectories=nested),
                   dict(source, path=str(inbox), mode=child_mode or 'uploadNew', albumName='Child')]
        if album_first:
            sources.reverse()
        draft = dict(shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                     allowInsecureHttp=True, apiKey=shared.KEY, batchIntervalSeconds=INTERVAL,
                     maxBatchSize=2, fileReadyTimeoutSeconds=3, sources=sources)
        saved = shared.call(worker, profile, 'save', draft)
        assert saved['batchIntervalSeconds'] == INTERVAL and saved['maxBatchSize'] == 2
        assert [s['albumName'] or '' for s in saved['sources']] == [s.get('albumName', '') for s in sources]

        launched = time.monotonic()
        with worker_session(command, root, env, shipping) as observe:
            if shipping:
                def initial(lines):
                    return sum('Persistent reconciliation for ' in line and 'queued 0 changed file(s)' in line
                               for line in lines) >= 2
                wait(initial, observe, 'both initial inventories')
            else:
                first = wait(lambda lines: lines and lines[0], observe, 'empty watch inventory')
                assert first['nativeWatchSources'] == 2 and first['periodicOnlySources'] == 0, first
                assert first['pending'] == first['uploaded'] == first['failed'] == 0, first
            arrived = time.monotonic()
            assert arrived - launched < INTERVAL / 4 and not peer.posts
            for name in names:
                (root/name).rename(inbox/name)
            if shipping:
                wait(lambda lines: sum('Upload succeeded for ' in line for line in lines) >= count,
                     observe, 'shipping batch')
            else:
                def finished(lines):
                    assert all(not r['failed'] for r in lines), lines
                    return sum(r['uploaded'] for r in lines) >= len(posts) and lines[-1]['pending'] == 0
                wait(finished, observe, 'watch batch and remaining mappings')
            reports = observe()

        assert sorted(peer.posts) == posts and not peer.unexpected, (
            root.name, peer.posts, peer.unexpected, shared.rows(database),
            [(name, round(t - arrived, 3)) for name, t in peer.receipts])
        assert len(peer.receipts) == len(posts)
        mapped = shared.rows(database)
        assignments = check_mappings(mapped, names, nested, album_first, previous, shipping)
        assert sorted(peer.puts) == assignments and peer.membership == set(assignments), peer.puts
        first_http, last_http = peer.receipts[0][1], peer.receipts[-1][1]
        if count == 1 and not previous:
            assert INTERVAL - .5 <= first_http - launched < INTERVAL + 6, (first_http - launched, reports)
        else:
            assert last_http - launched < INTERVAL - 1, (last_http - launched, reports)
        restart = saved_rows = None
        if shipping:
            queued = [r for r in reports if 'Queued file ' in r]
            assert len(queued) == count and all(any(name + ' for upload' in r for r in queued) for name in names)
            assert sum(f'Uploading batch with {count} file(s)' in r for r in reports) == 1, reports
            pending = None
        else:
            assert sum(r['uploaded'] for r in reports) == len(posts), reports
            pending = [r['pending'] for r in reports]
            # Readiness is evaluated for both sources. Only the subsequent
            # stable wait for a partial batch should report one pending upload.
            before = pending[:next(i for i, r in enumerate(reports) if r['uploaded'])]
            assert any(before) and (count == 2 or before[-1] == (2 if previous else 1)), reports
            if not previous:
                assert [r['uploaded'] for r in reports if r['uploaded']] == [count], reports
            saved_rows = checkpoints(database)
            scan = shared.call(worker, profile, 'scan')
            assert scan['uploaded'] == scan['pending'] == scan['failed'] == 0, scan
            assert shared.rows(database) == mapped and sorted(peer.posts) == posts, (
                root.name, mapped, shared.rows(database), peer.posts)
            assert peer.membership == set(assignments) and not peer.unexpected
            reopened = checkpoints(database)
            if not previous:
                assert sorted(peer.puts) == assignments, peer.puts
                assert reopened == saved_rows, (saved_rows, reopened)
            restart = dict(uploaded=scan['uploaded'], pending=scan['pending'], failed=scan['failed'],
                           mappings=shared.rows(database), posts=sorted(peer.posts),
                           checkpoints=reopened, assignments=sorted(peer.puts))
        assert all((inbox/name).read_bytes() == peer.originals[name] for name in names)
        return dict(childMode=child_mode, albumFirst=album_first, originals=count,
                    uploadsByReport=None if shipping else [r['uploaded'] for r in reports],
                    pending=pending, firstFromLaunch=first_http-launched, arrivalFromLaunch=arrived-launched,
                    nativeWatchSources=None if shipping else first['nativeWatchSources'], restart=restart,
                    uploads=[dict(name=n, secondsFromArrival=t-arrived) for n, t in peer.receipts],
                    watchAssignments=assignments, mappings=mapped, checkpoints=saved_rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect the early partial flush of 98cc6afe')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--work-root', type=Path, help='Create trial directories on the checked test volume.')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not __debug__ or bool(args.sdk) != bool(args.signed_package):
        parser.error('Enable assertions and supply both SDK and signed package for the optional .NET comparison.')
    worker = args.worker.resolve(strict=True)
    evidence = dict(workerSha256=shared.digest(worker), intervalSeconds=INTERVAL, maxBatchSize=2, previous=args.previous)
    with tempfile.TemporaryDirectory(prefix='ifw-overlap-batch-', dir=args.work_root) as name:
        root = Path(name)
        engines = {'rust': None}
        if args.sdk:
            engines['shipping'], evidence['shippingAssemblies'] = shared.compile_oracle(
                args.sdk.resolve(), args.signed_package.resolve(), root/'oracle')
        with ThreadPoolExecutor(2) as pool:
            for engine, oracle in engines.items():
                jobs = [
                    pool.submit(run, worker, root/f'{engine}-{mode}-{first}-{count}', child_mode=mode,
                                album_first=first, count=count, previous=args.previous and oracle is None, oracle=oracle)
                    for mode in (None, 'uploadNew', 'uploadAll') for count in (1, 2) for first in (False, True)]
                evidence[engine] = [job.result() for job in jobs]
    text = json.dumps(evidence, indent=2) + '\n'
    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
