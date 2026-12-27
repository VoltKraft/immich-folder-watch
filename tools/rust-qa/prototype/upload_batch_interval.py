"""Measure upload admission and HTTP dispatch with a partial and full batch in the ordinary watcher."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlapping_uploads as shared
from upload_queue_order import state, worker_session

INTERVAL = 16
GROUP = ('batch-one.jpg', 'batch-two.jpg', 'batch-three.jpg')
SINGLE = 'first-photo.jpg'
TAIL = 'next-partial.jpg'
MANUAL = 'manual-scan.jpg'


class BatchPeer(shared.Peer):
    def do_GET(self):
        if (self.server.shipping_desktop and self.path == '/socket.io/?EIO=4&transport=polling'
                and self.headers.get('x-api-key') == shared.KEY):
            self.server.realtime_polls += 1
            return self.reply(404, {})
        return super().do_GET()

    def reply(self, status, value):
        if self.path == '/api/assets' and status == 201:
            self.server.receipts.append((self.server.posts[-1], time.monotonic()))
        return super().reply(status, value)


def wait(check, observe, description, timeout=INTERVAL + 14):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        reports = observe()
        if result := check(reports):
            return result
        time.sleep(.05)
    raise AssertionError((description, reports[-4:]))


def is_inventory(report, shipping, count):
    if shipping:
        return 'Persistent reconciliation for uploadAll queued 0 changed file(s)' in report
    return (report.get('unchanged') == count and report.get('pending') == report.get('failed') == 0)


def run(worker, root, *, previous=False, oracle=None, start=None, shipping_database=None):
    """The optional start(profile, database, env) context yields a live observation callable."""
    shipping = oracle is not None or shipping_database is not None
    native_worker = start is None and not shipping
    root.mkdir(exist_ok=True)
    assert not any(root.iterdir()), root
    media, profile = root / 'Pictures', root / 'profile'
    media.mkdir()
    database = (shipping_database or root / 'shipping.db') if shipping else profile / 'active/sync-state.db'
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), XDG_CONFIG_HOME=str(root/'config'), XDG_DATA_HOME=str(root/'data'),
               XDG_STATE_HOME=str(root/'state'), NO_PROXY='127.0.0.1')
    if start is None:
        def start(profile, database, env):
            command = ([*oracle, profile/'active/config.yaml', database, '--observe-queue']
                       if shipping else [worker, '--profile', profile, 'watch'])
            return worker_session(command, root, env, shipping)
    with shared.serving(desktop_checks=True, handler=BatchPeer) as peer:
        peer.receipts = []
        peer.shipping_desktop = shipping_database is not None
        peer.realtime_polls = 0
        peer.originals = {name:('Private batch original ' + name).encode() for name in (SINGLE, *GROUP, TAIL, MANUAL)}

        def add(name):
            # A rename supplies one complete original to the watcher.
            stage = root / (name + '.partial')
            stage.write_bytes(peer.originals[name])
            stage.rename(media / name)

        def received(name):
            return next((stamp for n,stamp in peer.receipts if n == name), None)

        def pending(lines, name):
            if shipping:
                return next((s for s in lines if 'Queued file ' in s and name + ' for upload' in s), None)
            return next((r for r in lines if r.get('pending') == 1 and not r['failed']), None)

        draft = dict(shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                     allowInsecureHttp=True, apiKey=shared.KEY, batchIntervalSeconds=INTERVAL, maxBatchSize=len(GROUP),
                     fileReadyTimeoutSeconds=3, sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
        saved = shared.call(worker, profile, 'save', draft)
        assert saved['batchIntervalSeconds'] == INTERVAL and saved['maxBatchSize'] == len(GROUP)
        launched = time.monotonic()
        with start(profile, database, env) as observe:
            ready = wait(lambda lines:next((r for r in lines if is_inventory(r, shipping, 0)), None), observe, 'idle watcher')
            if native_worker:
                assert ready['nativeWatchSources'] == 1, ready
            began = time.monotonic()
            add(SINGLE)
            admission = wait(lambda lines:pending(lines, SINGLE), observe, 'first photo visible in queue')
            assert not peer.receipts, (admission, peer.receipts)
            first = wait(lambda _:received(SINGLE), observe, 'partial batch reached server')
            assert (first - began < INTERVAL / 2 if previous else first - launched >= INTERVAL - .5), (first-began, admission)
            wait(lambda _:len(state(database)[0]) == 1, observe, 'first mapping')
            # Keep the second batch well away from the watcher's first interval boundary.
            time.sleep(3)
            group_began = time.monotonic()
            for name in GROUP:
                add(name)
            wait(lambda _: all(received(name) for name in GROUP), observe, 'full batch')
            group_end = max(received(n) for n in GROUP)
            assert group_end - first < INTERVAL - 1, (group_end-first, peer.receipts)
            wait(lambda _:len(state(database)[0]) == 1 + len(GROUP), observe, 'full batch mapped')
            before_tail = len(observe())
            add(TAIL)
            tail_admission = wait(lambda lines:pending(lines[before_tail:], TAIL), observe, 'new partial batch admitted')
            assert received(TAIL) is None
            tail = wait(lambda _:received(TAIL), observe, 'new partial batch after full flush')
            assert (tail - group_end < INTERVAL / 2 if previous else tail - group_end >= INTERVAL - .5), (tail-group_end, tail_admission)
            wait(lambda _:len(state(database)[0]) == 2 + len(GROUP), observe, 'last mapping')
        before = state(database)
        names = [SINGLE, *GROUP, TAIL]
        assert peer.posts[0] == SINGLE and set(peer.posts[1:-1]) == set(GROUP) and peer.posts[-1] == TAIL
        assert len(peer.posts) == len(names) and not peer.unexpected and not peer.puts, (
            'watcher requests', peer.posts, peer.unexpected, peer.puts)
        assert {(r[1], r[2]) for r in before[0]} == {(n,'id-'+n) for n in names}
        with start(profile, database, env) as observe:
            wait(lambda lines:any(is_inventory(r, shipping, len(names)) for r in lines), observe, 'cold inventory')
        assert state(database) == before and len(peer.posts) == len(names)
        manual = None
        if not shipping:
            add(MANUAL)
            begin_scan = time.monotonic()
            scan = shared.call(worker, profile, 'scan')
            manual = received(MANUAL) - begin_scan
            assert scan['uploaded'] == 1 and scan['failed'] == scan['pending'] == 0 and manual < INTERVAL / 2
            assert peer.posts[-1] == MANUAL and len(state(database)[0]) == len(names) + 1
        return dict(previous=previous, firstFromLaunch=first-launched, firstFromArrival=first-began,
                    firstQueue=admission, fullFromArrival=group_end-group_began, fullAfterFirst=group_end-first,
                    nextPartialFromFull=tail-group_end, nextQueue=tail_admission,
                    uploads=[dict(name=n, seconds=t-launched) for n,t in peer.receipts],
                    restartRows=before[0], accountClock=before[1], manualScanSeconds=manual,
                    realtimePolls=peer.realtime_polls)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect early partial batches from 0b2bb7c')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--shipping-only', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package) or args.shipping_only and not args.sdk:
        parser.error('Supply both the SDK and the signed Flatpak assemblies for the .NET comparison.')
    worker = args.worker.resolve(strict=True)
    evidence = dict(workerSha256=shared.digest(worker), intervalSeconds=INTERVAL, maxBatchSize=len(GROUP))
    with tempfile.TemporaryDirectory(prefix='ifw-batch-interval-') as name, ThreadPoolExecutor(2) as pool:
        root = Path(name)
        jobs = {}
        if not args.shipping_only:
            jobs['rust'] = pool.submit(run, worker, root/'Rust', previous=args.previous)
        if args.sdk:
            command, evidence['shippingAssemblies'] = shared.compile_oracle(args.sdk.resolve(), args.signed_package.resolve(), root/'oracle')
            jobs['shipping'] = pool.submit(run, worker, root/'Shipping', oracle=command)
        for engine, future in jobs.items():
            evidence[engine] = future.result()
    text = json.dumps(evidence, indent=2) + '\n'
    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
