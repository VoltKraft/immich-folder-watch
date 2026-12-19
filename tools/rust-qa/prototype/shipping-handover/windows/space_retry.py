"""Observe two ordinary Windows download folders while one NTFS volume stays below reserve."""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_space
import reserve_retry

BATCH = 12


def wait_for(check, description, timeout):
    end = time.monotonic() + timeout
    while True:
        if result := check():
            return result
        if time.monotonic() >= end:
            raise TimeoutError(description)
        time.sleep(.1)


def received(peer, asset):
    return [r for r in list(peer.receipts) if r['assetId'] == asset]


def check_receipts(receipts):
    for r in receipts:
        original = reserve_retry.ORIGINALS[r['assetId']]
        assert r['status'] == 200 and r['length'] == len(original)
        assert r['sha256'] == hashlib.sha256(original).hexdigest()


def saved(database, paths, expected):
    state = reserve_retry.state(database, paths[reserve_retry.BLOCKED].parent,
                                paths[reserve_retry.HEALTHY].parent)
    reserve_retry.verify_state(state, expected)
    return state


def ready(database, path, asset):
    if not path.is_file():
        return False
    # The published file can still be held with exclusive Windows sharing until its mapping commits.
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as sql:
        return sql.execute('SELECT 1 FROM sync_entries WHERE asset_id=? AND status=0', (asset,)).fetchone() is not None


def trial(gui, worker, area, marker, language, previous):
    free_space.windows_guest.preflight()
    root, volume = free_space.locate(marker)
    assert area.anchor.casefold() != str(root).casefold()
    assert free_space.capacity(area)['available'] > free_space.fixture.RESERVE + 4096
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-', dir=root) as temporary, reserve_retry.serve() as peer:
        scratch = Path(temporary)
        blocked, healthy = scratch/'Pictures', area/'Independent'
        filler, space = free_space.fill(root, scratch)
        reserve_retry.prepare(worker, area, blocked, healthy, peer, language=language, batch_seconds=BATCH)
        profile = area/'profile'
        database = profile/'active/sync-state.db'
        config = (profile/'active/config.yaml').read_bytes()
        low, good = reserve_retry.BLOCKED, reserve_retry.HEALTHY
        paths = {low: blocked/reserve_retry.BLOCKED_NAME, good: healthy/reserve_retry.HEALTHY_NAME}
        message = free_space.fixture.GERMAN if language == 'de' else free_space.fixture.ENGLISH_GUIDANCE
        expected = f'{paths[low]}: {message}'
        with free_space.desktop(gui, profile, expected, language, previous) as observe:
            warning = observe('hint')
            assert warning['hint'] == expected and warning['counts']['failed'] == 1, warning
            denied = free_space.completed_failure(database, blocked)
            assert not paths[good].exists() and not received(peer, good)
            initial_reads = received(peer, low)
            assert initial_reads
            published = time.monotonic()
            reserve_retry.publish_healthy(peer)
            # A local event in the independent watched folder requests a fresh inventory.
            hint = healthy/'wake.tmp'
            hint.touch(exist_ok=False)
            hint.unlink()
            waiting_ui = None
            if not previous:
                wait_for(lambda: ready(database, paths[good], good), 'Healthy source did not make progress', BATCH - 1)
                waiting_ui = observe('hint')
                assert waiting_ui['hint'] == expected
                assert all(waiting_ui[k] == warning[k] for k in ('window', 'editorPid', 'watcherPid'))
            time.sleep(max(0, published + BATCH + 2 - time.monotonic()))
            before_release = list(peer.receipts)
            low_reads = received(peer, low)
            assert low_reads and not paths[low].exists()
            check_receipts(before_release)
            if previous:
                assert len(low_reads) >= 5 and min(b['monotonic']-a['monotonic'] for a,b in zip(low_reads, low_reads[1:])) < 1
            else:
                assert len(low_reads) == 1, low_reads
                good_read, = received(peer, good)
                assert 0 <= good_read['monotonic'] - published < BATCH - 1
            # Only the healthy source may have advanced the account clock.
            got_healthy = ready(database, paths[good], good)
            pending = None if previous else saved(database, paths, {good})
            released = time.monotonic()
            filler.unlink()
            space['restored'] = free_space.capacity(root)
            assert space['restored']['available'] > free_space.fixture.RESERVE + len(reserve_retry.ORIGINALS[low])
            wait_for(lambda: all(ready(database, path, asset) for asset,path in paths.items()),
                     'Originals did not recover automatically on the same watch', 100)
            recovered_ui = observe('quiet')
            assert all(warning[k] == recovered_ui[k] for k in ('window', 'editorPid', 'watcherPid'))
            recovered = saved(database, paths, set(paths))
            if pending:
                assert recovered['healthyFiles'] == pending['healthyFiles']
                assert pending['mappings'][0] in recovered['mappings']
                assert recovered['clocks'][0]['last_successful_sync_utc'] > pending['clocks'][0]['last_successful_sync_utc']
        receipts = list(peer.receipts)
        check_receipts(receipts)
        assert len(received(peer, good)) == 1
        if not previous:
            first, retry = received(peer, low)
            assert retry['monotonic'] >= released and retry['monotonic'] - first['monotonic'] >= 10
        reads = len(peer.events)
        with free_space.desktop(gui, profile, expected, language, previous) as observe:
            restart = observe('quiet', '2 unchanged')
            assert all(restart[k] != recovered_ui[k] for k in ('editorPid', 'watcherPid'))
        assert len(peer.events) > reads and list(peer.receipts) == receipts and not peer.mutations
        assert saved(database, paths, set(paths)) == recovered
        assert (profile/'active/config.yaml').read_bytes() == config
        return dict(previous=previous, language=language, volume=volume, space=space, batchSeconds=BATCH,
                    warning=warning, waitingUi=waiting_ui, recoveredUi=recovered_ui, restart=restart, denied=denied, pending=pending,
                    recovered=recovered, beforeRelease=before_release, receipts=receipts, published=published,
                    released=released, healthyCommittedBeforeRelease=got_healthy)


@contextmanager
def watch(session):
    with subprocess.Popen([*session.argv, 'watch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, env=session.env) as worker:
        rows = []
        def capture():
            for line in worker.stdout:
                rows.append(json.loads(line))
        reader = threading.Thread(target=capture, daemon=True)
        reader.start()
        try:
            yield rows
            worker.stdin.write('stop\n')
            worker.stdin.flush()
            worker.stdin.close()
            assert worker.wait(timeout=12) == 0, worker.stderr.read()
        finally:
            if worker.poll() is None:
                worker.kill()
                worker.wait(timeout=10)
            reader.join(5)


def periodic(worker, area, marker, previous=False):
    """Keep the low volume at source 17 to exclude its own native filesystem hints."""
    root, volume = free_space.locate(marker)
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-', dir=root) as temporary, reserve_retry.serve() as peer:
        scratch = Path(temporary)
        blocked, healthy = scratch/'Pictures', area/'Independent'
        filler, space = free_space.fill(root, scratch)
        session = reserve_retry.prepare(worker, area, blocked, healthy, peer, batch_seconds=BATCH)
        draft, = session.call('describe')
        low_source, healthy_source = draft['sources']
        others = []
        for i in range(15):
            folder = area/f'empty-{i:02}'
            folder.mkdir()
            others.append(dict(path=str(folder), mode='uploadAll', extensions=['.jpg']))
        draft['sources'] = [healthy_source, *others, low_source]
        session.call('save', payload=draft)
        with watch(session) as reports:
            first = wait_for(lambda: next((r for r in list(reports) if r.get('failed') == 1), None),
                             'The periodic source did not report its initial failure', 30)
            assert (first['nativeWatchSources'], first['periodicOnlySources']) == (16, 1)
            database = area/'profile/active/sync-state.db'
            denied = free_space.completed_failure(database, blocked)
            time.sleep(4)
            assert len(received(peer, reserve_retry.BLOCKED)) == 1
            time.sleep(BATCH - 4 + 2)
            before_release = list(peer.receipts)
            if previous:
                assert len(before_release) >= 2, before_release
            else:
                assert len(before_release) == 1, before_release
            released = time.monotonic()
            filler.unlink()
            space['restored'] = free_space.capacity(root)
            assert space['restored']['available'] > free_space.fixture.RESERVE
            finished = wait_for(lambda: next((r for r in list(reports) if r.get('downloaded') == 1), None),
                                'Periodic inventory did not resume the download', BATCH * 3)
            assert (finished['nativeWatchSources'], finished['periodicOnlySources']) == (16, 1)
            assert not finished['failed'] and finished['lastSuccessfulSync']
            assert (blocked/reserve_retry.BLOCKED_NAME).read_bytes() == reserve_retry.ORIGINALS[reserve_retry.BLOCKED]
        receipts = list(peer.receipts)
        check_receipts(receipts)
        assert receipts[:-1] == before_release and receipts[-1]['monotonic'] >= released
        assert all(r['assetId'] == reserve_retry.BLOCKED for r in receipts)
        assert not peer.mutations
        return dict(volume=volume, space=space, batchSeconds=BATCH, first=first, finished=finished,
                    denied=denied, receipts=receipts, beforeRelease=before_release, released=released)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('marker', type=Path)
    parser.add_argument('--language', choices=['en', 'de'], default='en')
    parser.add_argument('--previous', action='store_true', help='Expect the immediate retries of 27e52c1')
    parser.add_argument('--periodic', action='store_true', help='Check source 17 with the packaged worker')
    args = parser.parse_args()
    gui = args.desktop.resolve(strict=True)
    worker = gui.with_name('immich-folder-watch-worker.exe').resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-retry-') as name:
        marker = json.loads(args.marker.read_bytes())
        result = (periodic(worker, Path(name), marker, args.previous) if args.periodic
                  else trial(gui, worker, Path(name), marker, args.language, args.previous))
        print(json.dumps(result, indent=2))
