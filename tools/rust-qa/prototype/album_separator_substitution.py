"""Replace a previous Linux album during migration and replay its actual receipt after commit."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import tempfile
import time

from album_separator import (
    DONOR_REVISION, FLAT, FLAT_PHOTO, LITERAL, LITERAL_PHOTO, albums, digest, native_id, setup,
)


def snapshot(folder):
    photo = folder / 'photo.jpg'
    stat = photo.stat()
    return dict(directoryId=native_id(folder), fileId=native_id(photo), size=stat.st_size,
                modifiedNs=stat.st_mtime_ns, sha256=digest(photo))


def wait_for_sqlite_writer(proc):
    tasks = Path(f'/proc/{proc.pid}/task')
    storage = next(t for t in tasks.iterdir() if (t / 'comm').read_text().strip() == 'ifw-sqlite')
    deadline = time.monotonic() + 5
    while proc.poll() is None and time.monotonic() < deadline:
        # The dedicated storage thread sleeps in SQLite's busy handler while
        # our separate connection owns the write reservation. An idle worker
        # waits for a job on a futex instead.
        channel = (storage / 'wchan').read_text().strip()
        if 'nanosleep' in channel:
            return channel
        time.sleep(0.0005)
    raise AssertionError('The storage thread never waited on the independent SQLite writer.')


def assert_idle(report):
    assert not any(report[k] for k in ('uploaded', 'downloaded', 'pending')), report


def seed(scan, profile, peer):
    baseline = scan()
    assert baseline['downloaded'] == 1 and not baseline['failed'] and peer.originals == ['first']
    rows, clock = albums.state(profile)
    assert list(rows) == [FLAT_PHOTO] and rows[FLAT_PHOTO][1] == 'first' and clock
    return rows, clock


def build_replacement(old, other, peer):
    original = snapshot(old)
    data = (old / 'photo.jpg').read_bytes()
    assert data == peer.assets['first']['bytes']
    other.mkdir()
    fake = other / 'photo.jpg'
    fake.write_bytes(bytes(b ^ 0xff for b in data))
    os.utime(fake, ns=(original['modifiedNs'], original['modifiedNs']))
    substitute = snapshot(other)
    for field in ('directoryId', 'fileId', 'sha256'):
        assert original[field] != substitute[field]
    for field in ('size', 'modifiedNs'):
        assert original[field] == substitute[field]
    return original, substitute


def scan_with_writer(worker, profile, peer, when_blocked):
    gate = peer.transfer_gate = albums.download_order.flow['TransferGate']()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    with subprocess.Popen([worker, '--profile', profile, 'scan'], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, env=env) as proc:
        try:
            assert gate.started['download'].wait(15), 'Worker never opened the original for comparison.'
            db = profile / 'active' / 'sync-state.db'
            with closing(sqlite3.connect(db, isolation_level=None, timeout=3)) as writer:
                writer.execute('BEGIN IMMEDIATE')
                gate.resume['download'].set()
                channel = wait_for_sqlite_writer(proc)
                assert writer.in_transaction
                observed = when_blocked()
                writer.rollback()
            stdout, stderr = proc.communicate(timeout=40)
        finally:
            gate.resume['download'].set()
            peer.transfer_gate = None
            if proc.poll() is None:
                proc.kill()
    assert albums.download_order.KEY not in stdout + stderr
    report = json.loads(stdout)
    assert proc.returncode == int(bool(report['failed'])), report
    return {k: report[k] for k in ('failed', 'uploaded', 'downloaded', 'pending', 'errors')}, channel, observed


def verify(worker, previous, area, control):
    with setup(previous, area) as (profile, mirror, peer, scan):
        rows, clock = seed(scan, profile, peer)
        old, new = mirror / FLAT, mirror / LITERAL
        parked, other = area / 'parked-original', area / 'independent-album'
        original, substitute = build_replacement(old, other, peer)
        exposed, absent = (new, old) if control else (old, new)

        def exchange():
            assert snapshot(exposed) == original and not absent.exists()
            assert albums.state(profile) == (rows, clock)
            exposed.rename(parked)
            other.rename(exposed)
            assert snapshot(exposed) == substitute and snapshot(parked) == original

        transition, channel, _ = scan_with_writer(worker, profile, peer, exchange)
        expected = ({LITERAL_PHOTO: rows[FLAT_PHOTO]} if control else rows, clock)
        assert albums.state(profile) == expected
        assert_idle(transition)
        assert bool(transition['failed']) != control, transition
        assert snapshot(parked) == original and snapshot(exposed) == substitute and not absent.exists()
        assert peer.originals == ['first', 'first'] and not peer.mutations

        restarted = scan(worker)
        assert_idle(restarted)
        assert bool(restarted['failed']) != control, restarted
        if not control:
            assert any('original directory' in error and FLAT in error for error in restarted['errors']), restarted
        assert albums.state(profile) == expected
        assert snapshot(parked) == original and snapshot(exposed) == substitute and not absent.exists()
        assert peer.originals == ['first', 'first'], peer.originals
        assert not peer.mutations and not peer.assets['first']['trashed'] and peer.assets['first']['album'] == 'literal'
        result = dict(oldBehaviorControl=control, original=original, replacement=substitute, donorRows=rows, donorClock=clock,
                      blockedWriter=dict(waitChannel=channel, directory=exposed.name, committedPath=FLAT_PHOTO),
                      afterWriterRelease=transition,
                      afterRestart=restarted, rowsWithReplacement=expected[0], requestsWithReplacement=list(peer.originals))
        if not control:
            exposed.rename(other)
            parked.rename(old)
            recovered = scan(worker)
            assert_idle(recovered)
            assert not recovered['failed'] and snapshot(new) == original and not old.exists()
            final = {LITERAL_PHOTO: rows[FLAT_PHOTO]}
            assert albums.state(profile) == (final, clock) and snapshot(other) == substitute
            requests = list(peer.originals)
            assert requests == ['first', 'first', 'first'], requests
            again = scan(worker)
            assert_idle(again)
            assert not again['failed'] and peer.originals == requests and not peer.mutations
            assert albums.state(profile) == (final, clock) and snapshot(new) == original and snapshot(other) == substitute
            result.update(afterRecovery=recovered, afterFinalRestart=again, finalFiles=snapshot(new), finalRows=final)
        return {**result, 'originalRequests': peer.originals, 'remoteMutations': peer.mutations}


def replay_after_commit(worker, previous, area):
    with setup(previous, area) as (profile, mirror, peer, scan):
        rows, clock = seed(scan, profile, peer)
        old, new = mirror / FLAT, mirror / LITERAL
        parked, other = area / 'parked-original', area / 'independent-album'
        original, substitute = build_replacement(old, other, peer)
        receipt = profile / 'linux-album-move-v1.pending'
        assert not receipt.exists()

        def capture():
            assert albums.state(profile) == (rows, clock) and snapshot(old) == original and not new.exists()
            return receipt.read_bytes(), (old / 'photo.jpg').stat().st_ctime_ns

        committed, channel, (saved, captured_ctime) = scan_with_writer(worker, profile, peer, capture)
        assert saved and not committed['failed'] and not receipt.exists()
        assert_idle(committed)
        final = {LITERAL_PHOTO: rows[FLAT_PHOTO]}
        assert albums.state(profile) == (final, clock) and snapshot(new) == original and not old.exists()
        assert peer.originals == ['first', 'first'] and not peer.mutations

        # Replay the product's exact receipt in the same generation. This models
        # interruption after the mapping commit but before the receipt is removed.
        with os.fdopen(os.open(receipt, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as file:
            file.write(saved)
            file.flush()
            os.fsync(file.fileno())
        receipt_id = native_id(receipt)
        new.rename(parked)
        other.rename(new)
        refused = scan(worker)
        assert_idle(refused)
        assert refused['failed'] and any('original directory' in error for error in refused['errors']), refused
        assert receipt.read_bytes() == saved and native_id(receipt) == receipt_id
        assert albums.state(profile) == (final, clock) and not old.exists()
        assert snapshot(new) == substitute and snapshot(parked) == original
        assert peer.originals == ['first', 'first'] and not peer.mutations

        photo = parked / 'photo.jpg'
        before = photo.stat()
        assert before.st_ctime_ns == captured_ctime
        mode = stat.S_IMODE(before.st_mode)
        changed_mode = mode ^ stat.S_IWUSR
        photo.chmod(changed_mode)
        assert stat.S_IMODE(photo.stat().st_mode) == changed_mode
        photo.chmod(mode)
        after = photo.stat()
        assert stat.S_IMODE(after.st_mode) == mode and after.st_ctime_ns != captured_ctime
        assert snapshot(parked) == original

        new.rename(other)
        parked.rename(new)
        recovered = scan(worker)
        assert_idle(recovered)
        assert not recovered['failed'] and not receipt.exists(), recovered
        assert albums.state(profile) == (final, clock) and not old.exists()
        assert snapshot(new) == original and snapshot(other) == substitute
        assert peer.originals == ['first', 'first'] and not peer.mutations
        assert not peer.assets['first']['trashed'] and peer.assets['first']['album'] == 'literal'
        return dict(method='Replayed the captured product receipt after its real SQLite commit in the same profile.',
                    receiptSha256=hashlib.sha256(saved).hexdigest(), receiptBytes=len(saved), waitChannel=channel,
                    afterRealCommit=committed, withReplacement=refused, afterRestoringOriginal=recovered,
                    permissionChange=dict(originalMode=oct(mode), temporaryMode=oct(changed_mode),
                                          restoredMode=oct(stat.S_IMODE(after.st_mode)), ctimeAtCaptureNs=captured_ctime,
                                          ctimeAfterRestoringModeNs=after.st_ctime_ns),
                    receiptRemovedAfterRecovery=True, rows=final, clock=clock, original=original,
                    replacement=substitute, originalRequests=peer.originals, remoteMutations=peer.mutations)


def staged_original(worker, previous, area):
    with setup(previous, area) as (profile, mirror, peer, scan):
        rows, clock = seed(scan, profile, peer)
        old, new = mirror / FLAT, mirror / LITERAL
        original = snapshot(old)
        receipt = profile / 'linux-album-move-v1.pending'
        outer = mirror / ('.ifw-internal-' + 'a1' * 16)
        inner = outer / ('.ifw-internal-' + 'b2' * 16)
        staged = inner / 'album'
        relative = staged.relative_to(mirror).as_posix()

        def place_in_staging():
            saved = receipt.read_bytes()
            assert albums.state(profile) == (rows, clock) and snapshot(old) == original and not new.exists()
            outer.mkdir(mode=0o700)
            inner.mkdir(mode=0o700)
            assert all(stat.S_IMODE(path.stat().st_mode) == 0o700 for path in (outer, inner))
            old.rename(staged)
            return saved, native_id(receipt)

        transition, channel, (saved, receipt_id) = scan_with_writer(worker, profile, peer, place_in_staging)
        assert_idle(transition)
        assert transition['failed'] and saved and albums.state(profile) == (rows, clock)
        assert receipt.read_bytes() == saved and native_id(receipt) == receipt_id
        assert not old.exists() and not new.exists() and snapshot(staged) == original

        refused = scan(worker)
        assert_idle(refused)
        assert refused['failed'] and any(relative in error and FLAT in error for error in refused['errors']), refused
        assert receipt.read_bytes() == saved and native_id(receipt) == receipt_id
        assert not old.exists() and not new.exists() and snapshot(staged) == original
        assert albums.state(profile) == (rows, clock) and not peer.mutations and peer.originals == ['first', 'first']

        staged.rename(old)
        restored = scan(worker)
        assert_idle(restored)
        assert not restored['failed'] and not receipt.exists() and not staged.exists()
        assert snapshot(new) == original and not old.exists()
        final = {LITERAL_PHOTO: rows[FLAT_PHOTO]}
        assert albums.state(profile) == (final, clock) and not peer.mutations and peer.originals == ['first'] * 3
        return dict(method='Moved the observed original into a private staging tree while the real receipt was pending.',
                    stagedRelativePath=relative, waitChannel=channel, receiptSha256=hashlib.sha256(saved).hexdigest(),
                    donorRows=rows, clock=clock, original=original, withStagedOriginal=refused,
                    afterReturningOriginal=restored, finalRows=final, originalRequests=peer.originals,
                    remoteMutations=peer.mutations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous-worker', type=Path, required=True, help='extracted c432f31 Linux worker')
    parser.add_argument('--control', action='store_true', help='observe the worker that renamed before reserving SQLite')
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    previous = args.previous_worker.resolve(strict=True)
    previous_sha = digest(previous)
    assert previous.with_name('REVISION.txt').read_text().strip() == DONOR_REVISION
    assert previous_sha + '  ' + previous.name in previous.with_name('SHA256SUMS').read_text().splitlines()
    with tempfile.TemporaryDirectory() as name:
        area = Path(name)
        result = dict(previousRevision=DONOR_REVISION, previousSha256=previous_sha, workerSha256=digest(worker))
        result.update(verify(worker, previous, area / 'writer', args.control))
        if not args.control:
            result['afterCommitReceiptReplay'] = replay_after_commit(worker, previous, area / 'replay')
            result['stagedOriginal'] = staged_original(worker, previous, area / 'staging')
        print(json.dumps(result, indent=2))
