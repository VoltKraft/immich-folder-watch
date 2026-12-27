"""Observe retries for one original while a later album downloads to a separate volume."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import download_free_space as space
import download_order
import missing_named_album


BLOCKED, HEALTHY = 'reserve-blocked', 'reserve-healthy'
BLOCKED_NAME, HEALTHY_NAME = 'blocked.jpg', 'later-arrival.jpg'
ORIGINALS = {BLOCKED: b'private original on the smaller drive', HEALTHY: b'later remote photo on a separate drive'}


class Peer(missing_named_album.Peer):
    def reply(self, status, value):
        if self.path in ('/api/assets/'+BLOCKED+'/original', '/api/assets/'+HEALTHY+'/original'):
            asset = self.path.split('/')[3]
            assert status == 200 and value == ORIGINALS[asset]
            super().reply(status, value)
            self.server.receipts.append(dict(assetId=asset, status=status, length=len(value),
                                            sha256=hashlib.sha256(value).hexdigest(), monotonic=time.monotonic()))
            return
        return super().reply(status, value)


@contextmanager
def serve():
    with missing_named_album.albums.running_peer(Peer) as peer:
        missing_named_album.initialize(peer)
        peer.receipts = []
        yield peer


def prepare(worker, home, blocked_media, healthy_media, peer, *, language='en', batch_seconds=12):
    session = download_order.Session(worker, home, peer, [blocked_media, healthy_media], batch=1)
    draft, = session.call('describe')
    draft['localization']['language'] = language
    draft['batchIntervalSeconds'] = batch_seconds
    saved, = session.call('save', payload=draft)
    assert (saved['maxBatchSize'], saved['batchIntervalSeconds']) == (1, batch_seconds)
    peer.assets = {BLOCKED: dict(download_order.asset('one', BLOCKED_NAME, 2019, 2019), bytes=ORIGINALS[BLOCKED])}
    return session


def publish_healthy(peer):
    assert HEALTHY not in peer.assets
    peer.assets = {**peer.assets, HEALTHY: dict(download_order.asset('two', HEALTHY_NAME, 2025, 2025),
                                               bytes=ORIGINALS[HEALTHY])}


def state(database, low, high):
    # A worker may publish the file between the directory listing and stat.
    # Require the staging tree to finish and inspect it again before recording.
    deadline = time.monotonic() + 2
    while True:
        try:
            smaller, larger = space.media_state(low), space.snapshot(database, high)
        except FileNotFoundError as error:
            if not error.filename or not Path(error.filename).name.startswith('.ifw-internal-'):
                raise
        else:
            staging = [name for item in (smaller, larger) for name in item['entries']
                       if '/' in name and name.startswith('.ifw-internal-')]
            if not staging:
                break
        if time.monotonic() >= deadline:
            raise AssertionError('The worker still has activity in the private staging tree')
        time.sleep(.025)
    for item in (smaller, larger):
        space.verify_directories(item)
    assert all(Path(row['source_path']) == {BLOCKED: low, HEALTHY: high}[row['asset_id']] for row in larger['mappings'])
    return dict(blockedFiles=smaller['files'], healthyFiles=larger['files'],
                mappings=larger['mappings'], clocks=larger['clocks'])


def verify_state(found, downloaded):
    rows = {r['asset_id']: r for r in found['mappings']}
    assert len(rows) == len(found['mappings']) and set(rows) == set(downloaded), found
    for asset, name, key in ((BLOCKED, BLOCKED_NAME, 'blockedFiles'), (HEALTHY, HEALTHY_NAME, 'healthyFiles')):
        if asset not in downloaded:
            assert not found[key], found
            continue
        file, = found[key].values()
        row = rows[asset]
        assert list(found[key]) == [name] and file['fileId']
        assert file['sha256'] == hashlib.sha256(ORIGINALS[asset]).hexdigest()
        assert row['relative_path'] == name and row['file_size'] == file['length'] == len(ORIGINALS[asset])
        assert row['direction'] == 1 and row['status'] == 0 and row['rowid'] and row['last_synchronized_at_utc']
    assert len(found['clocks']) == int(bool(downloaded)), found
    return rows


def wait(check, observe, description, timeout=35):
    end = time.monotonic() + timeout
    sample = {}
    while time.monotonic() < end:
        sample = observe()
        if result := check(sample):
            return result
        time.sleep(.08)
    raise AssertionError((description, sample))


def trial(worker, home, *, previous=False, start=None, oracle=None):
    """Use a private worker or an editor-supplied (watcher PID, current Overview) observer."""
    language = 'en'
    profile = home / 'profile'
    db = home / 'shipping.db' if oracle else profile / 'active/sync-state.db'
    low, high = home / 'low', home / 'high'
    if start is None:
        def start(profile, db, phase):
            if oracle:
                cmd = [*oracle, profile/'active/config.yaml', db, '--observe-queue']
            else:
                cmd = [worker, '--profile', profile, 'watch']
            return observing(cmd, home, phase, bool(oracle))
    with space.small_volume(low) as small, space.small_volume(high) as roomy, serve() as peer:
        high_capacity = roomy.grow()
        before = small.info()
        assert before['device'] != high_capacity['device']
        prepare(worker, home, low, high, peer, language=language, batch_seconds=1)
        cfg = space.digest(profile / 'active/config.yaml')
        with start(profile, db, 'first') as (pid, observe):
            def warned(sample):
                error = sample.get('syncError') or ''
                return sample if space.ENGLISH in error and (oracle or str(low / BLOCKED_NAME) in error) else None

            first = wait(lambda sample: peer.receipts and warned(sample), observe, 'current reserve warning')
            empty = state(db, low, high)
            verify_state(empty, [])
            assert all(r['assetId'] == BLOCKED for r in peer.receipts)
            first_at = peer.receipts[0]['monotonic']
            arrival = time.monotonic()
            publish_healthy(peer)
            # Ordinary directory events occur during the wait. Hosts at the inotify quota
            # still run the real one-second local scan. The files are outside both filters.
            next_hint = time.monotonic()
            hints = []
            rejected_until = first_at + 12.5
            blocked_warning, mapped, when_mapped = None, None, None
            healthy_path = high / HEALTHY_NAME
            while time.monotonic() < rejected_until or not mapped:
                assert time.monotonic() - first_at < 35, ('healthy download', peer.receipts)
                now = time.monotonic()
                if now >= next_hint:
                    marker = low / 'filter-event.txt'
                    marker.touch()
                    marker.unlink()
                    hints.append(now - first_at)
                    next_hint = now + .45
                sample = observe()
                if healthy_path.is_file() and not mapped:
                    current = state(db, low, high)
                    if len(current['mappings']) == 1:
                        verify_state(current, [HEALTHY])
                        mapped = current
                        when_mapped = time.monotonic() - first_at
                if mapped and warned(sample):
                    blocked_warning = sample
                time.sleep(.06)
            if not previous and not oracle:
                blocked_warning = wait(warned, observe, 'current reserve warning after the healthy mapping')
            while_low = list(peer.receipts)
            rejected = [r for r in while_low if r['assetId'] == BLOCKED]
            if previous or oracle:
                assert len(rejected) >= 2, while_low
            else:
                assert len(rejected) == 1, while_low
            assert len([r for r in while_low if r['assetId'] == HEALTHY]) == 1 and len(hints) >= 2
            assert not (low/BLOCKED_NAME).exists() and small.info()['freeBytes'] < space.RESERVE
            verify_state(state(db, low, high), [HEALTHY])
            restored_at = time.monotonic()
            after_grow = small.grow()

            def recovered(sample):
                if not (low/BLOCKED_NAME).is_file() or not oracle and sample.get('syncError'):
                    return None
                current = state(db, low, high)
                return current if len(current['mappings']) == 2 else None

            complete = wait(recovered, observe, 'automatic download in the same watcher', timeout=35)
            rows = verify_state(complete, [BLOCKED, HEALTHY])
            assert complete['healthyFiles'] == mapped['healthyFiles'] and rows[HEALTHY] == mapped['mappings'][0]
            accepted = list(peer.receipts)
            assert [r['assetId'] for r in accepted[len(while_low):]] == [BLOCKED], accepted
        prior_events = len(peer.events)
        with start(profile, db, 'restarted') as (pid2, observe):
            assert pid != pid2
            restart = wait(lambda sample: sample if ('list', 'two') in peer.events[prior_events:]
                           and (sample.get('startupReconciled') if oracle else sample.get('unchanged') == 2)
                           and not sample.get('syncError') else None, observe, 'clean cold inventory')
        assert state(db, low, high) == complete and peer.receipts == accepted
        assert space.digest(profile/'active/config.yaml') == cfg and not peer.mutations and not peer.uploads and not peer.trash
        receipts = [dict(assetId=r['assetId'], seconds=round(r['monotonic'] - first_at, 4), length=r['length'],
                         status=r['status'], sha256=r['sha256']) for r in accepted]
        return dict(batchSize=1, batchIntervalSeconds=1, lowVolume=before, highVolume=high_capacity, after=after_grow,
                    watcherPids=[pid,pid2], firstWarning=first, healthyArrival=arrival-first_at, hintsSeconds=hints,
                    healthyMapped=when_mapped, whileBlocked=mapped, warningAfterHealthy=blocked_warning,
                    rejectedOriginalRequests=len(rejected), spaceRestored=restored_at-first_at, receipts=receipts,
                    stateAfterRestart=complete, restarted=restart, repeatDownloads=0)


@contextmanager
def observing(command, home, phase, shipping):
    journal = home/(phase+'.log')
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home/'cfg'), XDG_STATE_HOME=str(home/'state'),
               XDG_DATA_HOME=str(home/'data'), NO_PROXY='127.0.0.1')
    with journal.open('wb') as stdout, (home/(phase+'.err')).open('wb') as errors:
        proc = subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=stdout, stderr=errors)
        try:
            def observe():
                assert proc.poll() is None, (proc.returncode, journal.read_text(errors='replace')[-1000:])
                lines = journal.read_bytes().split(b'\n')[:-1]
                if shipping:
                    messages = [s.decode('utf-8-sig', 'replace').rstrip() for s in lines]
                    failure = next((s for s in reversed(messages) if 'Downloading asset '+BLOCKED+' failed:' in s), None)
                    complete = sum('Persistent reconciliation for sync queued 0 changed file(s)' in s for s in messages) >= 4
                    return dict(syncError=failure, startupReconciled=complete)
                return json.loads(lines[-1]) if lines else {}
            yield proc.pid, observe
            proc.communicate(b'stop\n', timeout=25)
            assert proc.returncode == 0, (proc.returncode, (home/(phase+'.err')).read_text(errors='replace'))
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect repeated original requests from 27e52c1')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--private', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Supply both the SDK and the signed Flatpak assemblies')
    if not args.private:
        subprocess.run(space.namespaced([sys.executable, '-B', str(Path(__file__).resolve()), *sys.argv[1:], '--private']),
                       check=True)
        return
    worker = args.worker.resolve(strict=True)
    evidence = dict(workerSha256=space.digest(worker))
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-retry-', dir='/tmp') as tmp:
        area = Path(tmp)
        programs = [('rust', None)]
        if args.sdk:
            cmd, evidence['shippingAssemblies'] = space.compile_oracle(
                args.sdk.resolve(), args.signed_package.resolve(), area/'oracle')
            programs.append(('shipping', cmd))
        for name, cmd in programs:
            home = area/name
            home.mkdir()
            evidence[name] = trial(worker, home, previous=args.previous, oracle=cmd)
    encoded = json.dumps(evidence, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.write_text(encoded, encoding='utf-8')
    else:
        print(encoded, end='')


if __name__ == '__main__':
    main()
