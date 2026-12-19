"""Reopen a sealed import after one transient SQLite lock on a private Linux watcher.

Use the private namespace, worker, imports and compiled observer from
imported_interruption.py, binding that module too. Pass WORKER OBSERVER,
optionally --large for the 128 MiB freelist. Run the pre-fix worker with
--control to require four refusals after unlocking. Use --unlocked to
verify recovery without contention. By default the original watcher must
upload once after unlocking. Keep the two cold starts in every case.
"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import select
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import imported_interruption as interruption
import imported_tombstone as fixture


def seal(worker, env, observer, profile):
    injected = dict(env, LD_PRELOAD=str(observer), IFW_QA_WORKER=str(worker),
                    IFW_QA_DIRECTORY=str(profile/'backups'), IFW_QA_CUT='sealed')
    with subprocess.Popen([worker, 'scan'], env=injected, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
        try:
            interruption.wait_stopped(child, worker)
            assert interruption.locked(profile)
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)
        assert child.returncode == -signal.SIGKILL and not interruption.locked(profile)
    directory, = (profile/'backups').iterdir()
    return directory/'snapshot.db'


def monitor(worker, env, path, peer, options):
    started = time.monotonic()
    reports = []
    uploaded = 0
    with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True, timeout=0)) as gate:
        if not options.unlocked:
            # SQLite holds the lock without writing any page or creating a journal.
            gate.execute('BEGIN EXCLUSIVE')
            assert gate.in_transaction and not any(path.parent.glob(path.name + '-*'))
        with subprocess.Popen([worker, 'watch'], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, bufsize=0) as child:
            try:
                for attempt in range(12):
                    assert select.select([child.stdout], [], [], 30)[0], 'No report'
                    line = child.stdout.readline()
                    assert line and child.poll() is None
                    report = json.loads(line)
                    held = any(fixture.HOLD in e for e in report['errors'])
                    assert not report['downloaded']
                    reports.append(dict(seconds=round(time.monotonic() - started, 3), reads=peer.album_reads,
                                        locked=gate.in_transaction, held=held,
                                        **{k: report[k] for k in ('failed', 'pending', 'uploaded', 'unchanged')}))
                    if gate.in_transaction or options.control:
                        assert report['failed'] and held and not peer.uploads, reports
                        assert not report['uploaded'] and not report['pending']
                        if gate.in_transaction:
                            gate.rollback()
                            assert not gate.in_transaction
                            # An independent connection must already see the original mark.
                            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=0)) as db:
                                assert db.execute('SELECT status FROM sync_entries').fetchall() == [(1,)]
                        elif attempt == 4:
                            assert peer.album_reads >= reports[0]['reads'] + 3
                            break
                    else:
                        assert not report['failed'] and not held, reports
                        uploaded += report['uploaded']
                        assert uploaded <= 1
                        if uploaded == 1 and not report['uploaded'] and report['unchanged'] == 1:
                            assert not report['pending'] and peer.uploads == [fixture.flow.NEW]
                            break
                else:
                    raise AssertionError(reports)
                child.stdin.write(b'stop\n')
                assert child.wait(timeout=10) == 0
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
    return reports


class WatchVerified(Exception):
    """Stop the seed fixture before its ordinary first-upload assertions."""


def repeats(worker, env, database, peer):
    first = fixture.mapping(database)
    row, clock = first
    assert row[:5] == (fixture.NAME, 'local-id', 'Summer', 0, None) and clock > fixture.MARKED
    scans = []
    for _ in range(2):
        result = subprocess.run([worker, 'scan'], env=env, capture_output=True, check=True, timeout=40)
        report = json.loads(result.stdout)
        assert not any(report[k] for k in ('failed', 'pending', 'uploaded', 'downloaded'))
        assert report['unchanged'] == 1 and fixture.mapping(database) == first
        scans.append({k: report[k] for k in ('uploaded', 'unchanged', 'failed')})
    assert peer.uploads == [fixture.flow.NEW] and peer.originals == ['remote-id']
    assert peer.assets['remote-id']['trashed'] and peer.assets['local-id']['album'] == fixture.flow.COLLECTION
    assert not (peer.trash or peer.creates or peer.renames or peer.removals)
    return dict(scans=scans, uploadedBodies=len(peer.uploads))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('observer', type=Path)
    parser.add_argument('--large', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--control', action='store_true')
    mode.add_argument('--unlocked', action='store_true')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    worker, observer = args.worker.resolve(strict=True), args.observer.resolve(strict=True)
    evidence = dict(workerSha256=fixture.digest(worker), observerSha256=fixture.digest(observer),
                    control=args.control, unlocked=args.unlocked)
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp, fixture.album_peer() as peer:
        def probe(worker, env, profile, profile_id, receipt, peer, old):
            database = profile/'active/sync-state.db'
            history = fixture.stopped_history(database)
            size = database.stat().st_size
            assert (size > 128 * 1024**2) == args.large
            before = peer.album_reads
            path = seal(worker, env, observer, profile)
            assert peer.album_reads == before and not peer.uploads
            inputs = (profile, profile_id, receipt['sourceGeneration'], receipt['configSha256'], history, size)
            original = fixture.initial_seal(*inputs)
            evidence['watch'] = monitor(worker, env, path, peer, args)
            assert not interruption.locked(profile)
            assert fixture.initial_seal(*inputs) == original
            evidence['initialSeal'] = original[1]
            if args.control:
                assert fixture.current_history(database) == history and fixture.mapping(database) == old
                evidence['historyUnchangedAfterRefusals'] = True
                return
            evidence['coldRestart'] = repeats(worker, env, database, peer)
            assert fixture.initial_seal(*inputs) == original
            raise WatchVerified

        # The seed fixture normally checks for the first upload during the next
        # cold start. In the repaired case it must already have happened in watch.
        def protected():
            return (fixture.snapshot(Path(tmp)/'media'), fixture.snapshot(Path(tmp)/'.var/app'))

        def observe(*values):
            before = protected()
            try:
                probe(*values)
            finally:
                assert protected() == before

        try:
            result = fixture.trial(Path(tmp), worker, peer, save=False, extra_tick=False, control=False,
                                   intervention=None, interrupt=observe, wal=True, large=args.large)
            assert args.control
            evidence['coldRestart'] = result
        except WatchVerified:
            assert not args.control
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
