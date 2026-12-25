"""Verify live queue admission, equal file times and a due upload retry through cold restart."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlapping_uploads as shared


ORDERS = ('oldestFirst', 'newestFirst')
RETRY = 'original-retry.jpg'
TIED = ('z-arrived-first.jpg', 'a-arrived-second.jpg')
BACKLOG = tuple(f'queued-{i:02}.jpg' for i in range(24))
NAMES = (RETRY, *BACKLOG, *TIED)
STAMP_NS = 1_600_000_000_000_000_000
BACKOFF_MS = 15_000


class QueuePeer(shared.Peer):
    def reply(self, status, value):
        peer = self.server
        if status == 201 and self.path == '/api/assets':
            # The common peer has already parsed the real multipart body and matched every byte.
            name = peer.posts[-1]
            if name == RETRY and len(peer.posts) == 1:
                peer.assets.remove(name)
                status, value = 503, {'message': 'Temporary refusal'}
            peer.receipts.append(dict(filename=name, status=status, reply=value,
                                      seconds=time.monotonic() - peer.begin,
                                      sha256=hashlib.sha256(peer.originals[name]).hexdigest()))
            if name == BACKLOG[-1]:
                # The next selection must take place while the rejected original is already due.
                eligible = peer.begin + peer.receipts[0]['seconds'] + BACKOFF_MS / 1000 + 2
                time.sleep(max(0, eligible - time.monotonic()))
        return super().reply(status, value)


def publish(media, name, stamp, original):
    staged = media.parent / (name + '.staging')
    staged.write_bytes(original)
    os.utime(staged, ns=(stamp, stamp))
    staged.rename(media / name)
    assert (media / name).stat().st_mtime_ns == stamp


def identities(media):
    return {name: dict(fileId=(media / name).stat().st_ino, mtimeNs=(media / name).stat().st_mtime_ns,
                       sha256=shared.digest(media / name)) for name in NAMES}


def state(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as sql:
        sql.execute('BEGIN')
        rows = sql.execute('SELECT rowid, relative_path, asset_id, file_size, last_write_time_utc, '
                           'last_synchronized_at_utc, direction, status FROM sync_entries ORDER BY rowid').fetchall()
        clocks = sql.execute('SELECT account_scope, last_successful_sync_utc FROM sync_account_status').fetchall()
        return rows, clocks


def wait(check, observe, description, timeout=90):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        observations = observe()
        if result := check(observations):
            return result
        time.sleep(.06)
    raise AssertionError((description, observations[-5:]))


def admission(observations, name, total, shipping):
    for sample in observations:
        if shipping:
            if 'Queued file ' in sample and name + ' for upload' in sample:
                return sample
        else:
            operation = sample.get('operation')
            if operation and operation['direction'] == 'upload' and operation['total'] == total:
                return sample
    return None


def clean_inventory(observations, shipping):
    for entry in observations:
        if shipping:
            if 'Persistent reconciliation for uploadAll queued 0 changed file(s)' in entry:
                return entry
        elif entry.get('unchanged') == len(NAMES) and all(entry.get(k) == 0 for k in ('uploaded', 'failed', 'pending')):
            return entry
    return None


@contextmanager
def worker_session(command, home, env, shipping):
    # Reopen the log to collect complete, flushed records while the observer is alive.
    with tempfile.TemporaryFile(dir=home) as errors, tempfile.NamedTemporaryFile(
            dir=home, delete=False) as journal:
        path = Path(journal.name)
        proc = subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=journal, stderr=errors)

        def observe():
            assert proc.poll() is None, (proc.returncode, path.read_text(errors='replace')[-1800:])
            lines = path.read_bytes().split(b'\n')[:-1]
            if shipping:
                return [line.decode('utf-8-sig', 'replace').rstrip() for line in lines]
            return [json.loads(line) for line in lines]

        # Keep the exact, still unreaped child available to the inotify
        # observers even on kernels without /proc/thread-self/children.
        observe.pid = proc.pid
        try:
            yield observe
            proc.communicate(b'stop\n', timeout=30)
            errors.seek(0)
            assert proc.returncode == 0, (proc.returncode, errors.read().decode(errors='replace')[-2000:])
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdin.close()
    path.unlink()


def trial(worker, home, order, *, previous=False, start=None, shipping=False, shipping_database=None):
    """Run on a fresh isolated directory; start(profile, db, env) yields a live observation callable."""
    assert order in ORDERS and not any(home.iterdir())
    profile, media = home / 'profile', home / 'Pictures'
    media.mkdir()
    database = (shipping_database or home / 'shipping.db') if shipping else profile / 'active/sync-state.db'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / 'config'), XDG_DATA_HOME=str(home / 'data'),
               XDG_STATE_HOME=str(home / 'state'), NO_PROXY='127.0.0.1')
    if start is None:
        assert not shipping
        def start(profile, database, env):
            return worker_session([worker, '--profile', profile, 'watch', '--progress'], home, env, False)
    with shared.serving(desktop_checks=True, handler=QueuePeer) as peer:
        peer.originals = {n: ('Private queue photo ' + n).encode() for n in NAMES}
        peer.begin, peer.receipts = time.monotonic(), []
        sign = 1 if order == 'oldestFirst' else -1
        initial = (RETRY, *BACKLOG)
        for i, name in enumerate(initial):
            publish(media, name, STAMP_NS - (len(initial) - i) * sign * 10**9, peer.originals[name])
        config = dict(shared.call(worker, profile, 'describe'),
                      apiKey=shared.KEY, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                      allowInsecureHttp=True, sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])],
                      maxBatchSize=1, batchIntervalSeconds=2, baseDelayMilliseconds=BACKOFF_MS, maxAttempts=3,
                      transferOrder=order, fileReadyTimeoutSeconds=3)
        saved = shared.call(worker, profile, 'save', config)
        assert all(saved[k] == config[k] for k in ('transferOrder', 'maxAttempts', 'maxBatchSize',
                                                   'baseDelayMilliseconds', 'batchIntervalSeconds'))
        admissions = []
        with start(profile, database, env) as observe:
            wait(lambda _: peer.receipts, observe, 'first upload')
            first = peer.receipts[0]
            assert (first['filename'], first['status']) == (RETRY, 503), first
            for i, name in enumerate(TIED, 1):
                publish(media, name, STAMP_NS, peer.originals[name])
                arrived = time.monotonic() - peer.begin
                sample = wait(lambda observations: admission(observations, name, len(initial) + i, shipping),
                              observe, 'separate queue admission of ' + name)
                admitted = time.monotonic() - peer.begin
                # A due retry would also raise Rust's progress total. Exclude that interpretation.
                assert shipping or admitted - first['seconds'] < BACKOFF_MS / 1000, (first, name, sample, admitted)
                assert peer.posts[-1] in initial and not set(peer.posts).intersection(TIED), peer.posts
                admissions.append(dict(filename=name, arrived=arrived, admitted=admitted, sample=sample,
                                       precedingRequest=peer.posts[-1], receipts=len(peer.posts)))
            files = identities(media)
            wait(lambda _: len(peer.posts) >= len(NAMES) + 1 and len(state(database)[0]) == len(NAMES),
                 observe, 'all first attempts and the retry committed')
            before = state(database)
        ties = list(reversed(TIED)) if previous and not shipping else list(TIED)
        assert peer.posts == [*initial, *ties, RETRY], (peer.posts, admissions)
        assert peer.assets == set(NAMES) and not peer.unexpected and not peer.puts, (peer.unexpected, peer.puts)
        assert all(r['status'] == 201 and r['reply'] == {'id': 'id-' + r['filename'], 'status': 'created'}
                   for r in peer.receipts[1:]), peer.receipts
        assert peer.receipts[-3]['seconds'] - first['seconds'] > BACKOFF_MS / 1000 + 1, peer.receipts[-3:]
        rows, clocks = before
        assert len(clocks) == 1 and clocks[0][1]
        assert {r[1] for r in rows} == set(NAMES)
        for _, name, asset, size, mtime, synchronized, direction, status in rows:
            assert asset == 'id-' + name and size == len(peer.originals[name]) and mtime and synchronized
            assert int(datetime.fromisoformat(mtime).timestamp()) * 10**9 == files[name]['mtimeNs']
            assert direction == status == 0
            assert files[name]['fileId'] and files[name]['sha256'] == hashlib.sha256(peer.originals[name]).hexdigest()
        assert rows[-1][1] == RETRY and files[TIED[0]]['mtimeNs'] == files[TIED[1]]['mtimeNs'] == STAMP_NS
        count = len(peer.posts)
        with start(profile, database, env) as observe:
            restart = wait(lambda observations: clean_inventory(observations, shipping), observe, 'cold inventory')
        assert state(database) == before and identities(media) == files and len(peer.posts) == count
        return dict(order=order, batchSize=1, retryDelayMs=BACKOFF_MS, admissions=admissions,
                    receipts=peer.receipts, mappings=rows, accountClock=clocks[0][1], originalFiles=files,
                    restart=restart, repeatUploads=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect the reversed ties from f881c67')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Supply the SDK and signed Flatpak package together')
    worker = args.worker.resolve(strict=True)
    evidence = dict(workerSha256=shared.digest(worker), trials={})
    with tempfile.TemporaryDirectory(prefix='ifw-queue-') as name, ThreadPoolExecutor(max_workers=4) as pool:
        root = Path(name)
        programs = [('rust', None)]
        if args.sdk:
            command, evidence['shippingAssemblies'] = shared.compile_oracle(
                args.sdk.resolve(), args.signed_package.resolve(), root / 'oracle')
            def oracle(profile, database, env):
                return worker_session([*command, profile / 'active/config.yaml', database, '--observe-queue'],
                                      database.parent, env, True)
            programs.append(('shipping', oracle))
        futures = {}
        for engine, start in programs:
            for order in ORDERS:
                key = engine + '-' + order
                home = root / key
                home.mkdir()
                futures[key] = pool.submit(trial, worker, home, order, previous=args.previous, start=start,
                                           shipping=engine == 'shipping')
        evidence['trials'] = {key: f.result() for key, f in futures.items()}
    encoded = json.dumps(evidence, indent=2) + '\n'
    if args.output:
        args.output.write_text(encoded, encoding='utf-8')
    else:
        print(encoded, end='')


if __name__ == '__main__':
    main()
