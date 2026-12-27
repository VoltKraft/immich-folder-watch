"""Interrupt the ordinary x64 worker's first profile setup and check its next launch."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from worker_flow import KEY, PHOTO, Peer


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def environment(area):
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_DATA_HOME=str(area/'data'),
               XDG_STATE_HOME=str(area/'state'), NO_PROXY='127.0.0.1')
    return env


def call(worker, profile, area, verb, *args, draft=None, ok=True, extra_env=None):
    run = subprocess.run([worker, '--profile', profile, verb, *args], env={**environment(area), **(extra_env or {})},
                         input=json.dumps(draft) if draft is not None else '', text=True, capture_output=True, timeout=30)
    assert KEY not in run.stdout + run.stderr
    if ok:
        assert run.returncode == 0, (verb, run.stderr)
        return json.loads(run.stdout)
    assert run.returncode != 0 and not run.stdout, (verb, run.returncode, run.stdout)
    return json.loads(run.stderr)['error']


def tree(profile):
    result = {}
    for path in [profile, *sorted(profile.rglob('*'))]:
        st = path.stat()
        entry = dict(identity=[st.st_dev, st.st_ino])
        if path.is_file():
            entry.update(size=st.st_size, sha256=digest(path))
        result[path.relative_to(profile).as_posix()] = entry
    return result


def passive(worker, profile, area):
    before = tree(profile)
    selected = call(worker, profile, area, 'select-profile')
    assert Path(selected['path']) == profile
    refused = call(worker, profile, area, 'logs', ok=False)
    assert tree(profile) == before
    return dict(selection=selected['selection'], logsRefusal=refused)


def state(database):
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as sql:
        assert sql.execute('PRAGMA quick_check').fetchall() == [('ok',)]
        rows = sql.execute('SELECT rowid, relative_path, asset_id, file_size FROM sync_entries').fetchall()
        clocks = sql.execute('SELECT account_scope, last_successful_sync_utc FROM sync_account_status').fetchall()
    return rows, clocks


def usable(worker, profile, area, *, first_worker=None):
    """Use a restarted fresh profile for a new upload and reopen its exact mapping and clock."""
    area.mkdir(mode=0o700, parents=True, exist_ok=True)
    worker, profile = worker.resolve(strict=True), profile.resolve(strict=True)
    first_worker = first_worker or worker
    first = call(first_worker, profile, area, 'describe')
    assert first['sources'] == [] and not first['hasApiKey'] and not first['lastSuccessfulSync']
    again = call(first_worker, profile, area, 'describe')
    assert again['revision'] == first['revision']
    media = area/'photos'
    media.mkdir()
    (media/'first.jpg').write_bytes(PHOTO)
    db = profile/'active/sync-state.db'
    assert state(db) == ([], [])
    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            draft = dict(first, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                         sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
            saved = call(first_worker, profile, area, 'save', draft=draft)
            uploaded = call(first_worker, profile, area, 'scan')
            assert (uploaded['uploaded'], uploaded['failed'], uploaded['pending']) == (1, 0, 0), uploaded
            before = state(db)
            row, = before[0]
            clock, = before[1]
            assert row[1:] == ('first.jpg', 'synthetic-photo-id', len(PHOTO))
            reopened = call(worker, profile, area, 'describe')
            assert reopened['revision'] == saved['revision'] and reopened['lastSuccessfulSync'] == clock[1]
            second = call(worker, profile, area, 'scan')
            assert (second['uploaded'], second['unchanged'], second['failed']) == (0, 1, 0), second
            assert state(db) == before and peer.uploads == [PHOTO]
            return dict(assetId=row[2], rowId=row[0], accountClock=clock[1], originalSha256=hashlib.sha256(PHOTO).hexdigest(),
                        resumedUploads=1, repeatUploads=0, unchangedAfterRestart=1)
        finally:
            peer.shutdown()
            thread.join()


def occupied(worker, area):
    area.mkdir()
    unrelated = area/'occupied'
    unrelated.mkdir(mode=0o700)
    (unrelated/'note.txt').write_text('Synthetic existing folder.\n', encoding='utf-8')
    occupied_error = refused_unchanged(worker, unrelated, area)
    lock_refusals = {}
    for label, body in [('empty', b''), ('populated', b'Independent application lock.\n')]:
        existing = area / ('independent-lock-' + label)
        existing.mkdir(mode=0o700)
        (existing / 'writer.lock').write_bytes(body)
        lock_refusals[label] = refused_unchanged(worker, existing, area)
    completed = area/'acknowledged'
    call(worker, completed, area, 'describe')
    (completed/'prototype-v1').unlink()
    marker_error = refused_unchanged(worker, completed, area)
    return dict(unrelated=occupied_error, independentWriterLock=lock_refusals, lostMarker=marker_error)


def interrupt_process(worker, profile, area, *, sealed=False):
    """Stop only a new test child after its database appears and before marker publication."""
    assert not profile.exists()
    witness = profile/'active/sync-state.db'
    for attempt in range(1, 13):
        with subprocess.Popen([worker, '--profile', profile, 'describe'], env=environment(area), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            try:
                end = time.monotonic() + 15
                while child.poll() is None:
                    try:
                        size = witness.stat().st_size
                    except FileNotFoundError:
                        size = -1
                    if size >= (1 if sealed else 0):
                        child.kill()
                        break
                    if time.monotonic() >= end:
                        raise TimeoutError('First startup did not reach its database')
                stdout, stderr = child.communicate(timeout=10)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
        if (profile/'prototype-v1').exists():
            # A very fast launch can finish before the parent is scheduled.
            profile.rename(area / f'{profile.name}-completed-{attempt}')
            continue
        assert child.returncode != 0 and not stdout and not stderr and witness.is_file(), (child.returncode, stderr)
        contents = tree(profile)
        if sealed:
            assert any(n.startswith('ifw-first-start-sealed-') for n in contents), contents
        return dict(attempt=attempt, interruptedTree=contents)
    raise RuntimeError('No interrupted first start observed in 12 private launches')


def interrupt_linux(worker, profile, work, *, before_lock=False):
    """Interrupt a fresh setup at its first root flush or after the initial YAML and SQLite writes."""
    assert sys.platform == 'linux' and not profile.exists()
    active = profile / 'active'
    if before_lock:
        profile.mkdir(mode=0o700)
        directory, witness = profile, profile
    else:
        directory, witness = active, active / 'config.yaml'
    source = Path(__file__).parent/'shipping-handover/import_flush.c'
    compiler = shutil.which('cc')
    if not compiler:
        raise RuntimeError('Building the Linux directory-flush probe requires a C compiler')
    with tempfile.TemporaryDirectory(dir=work, prefix='flush-') as name:
        library = Path(name)/'flush.so'
        subprocess.run([compiler, '-shared', '-fPIC', '-o', library, source], check=True,
                       env={**os.environ, 'CCACHE_DISABLE':'1'})
        selectors = dict(IFW_TEST_FLUSH_DIRECTORY=str(directory.resolve()), IFW_TEST_FLUSH_WITNESS=str(witness.resolve()))
        if not before_lock:
            selectors['IFW_TEST_FLUSH_NONEMPTY'] = '1'
        refusal = call(worker, profile, work, 'describe', ok=False, extra_env=dict(
            LD_PRELOAD=str(library.resolve()), LC_ALL='C', **selectors))
    assert 'os error 5' in refusal and not (profile/'prototype-v1').exists(), refusal
    if before_lock:
        receipt, = profile.iterdir()
        assert receipt.name.startswith('ifw-first-start-') and receipt.is_file() and receipt.stat().st_size == 0
    else:
        assert (active/'config.yaml').stat().st_size > 0 and (active/'sync-state.db').stat().st_size > 0
    return dict(refusal=refusal, flushDirectory=directory.relative_to(profile).as_posix(),
                witness=witness.relative_to(profile).as_posix(), probeSourceSha256=digest(source),
                interruptedTree=tree(profile))


def refused_unchanged(worker, profile, area):
    before = tree(profile)
    refusal = call(worker, profile, area, 'describe', ok=False)
    assert tree(profile) == before
    return refusal


def short_database_write(worker, first_worker, area):
    """Leave a real 8 KiB prefix of the first database and resume that same file."""
    profile = area/'short-write'
    database = profile/'active/sync-state.db'
    limit = 8192
    result = subprocess.run(['prlimit', f'--fsize={limit}:{limit}', '--', first_worker, '--profile', profile, 'describe'],
                            stdin=subprocess.DEVNULL, env=environment(area), capture_output=True, timeout=30)
    assert result.returncode != 0 and not result.stdout and not (profile/'prototype-v1').exists()
    before = tree(profile)
    assert any(n.startswith('ifw-first-start-sealed-') for n in before) and database.stat().st_size == limit, before
    prefix = database.read_bytes()
    # A same-file content change during the interruption must be reported.
    # Preserve the complete prefix before making and reversing the one-byte edit.
    position = len(prefix) - 1
    with database.open('r+b') as handle:
        handle.seek(position)
        handle.write(bytes([prefix[position] ^ 1]))
    changed = refused_unchanged(worker, profile, area)
    with database.open('r+b') as handle:
        handle.seek(position)
        handle.write(prefix[position:])
    assert tree(profile) == before
    call(worker, profile, area, 'describe')
    with database.open('rb') as original:
        assert original.read(limit) == prefix
    assert database.stat().st_size > limit
    assert tree(profile)['active/sync-state.db']['identity'] == before['active/sync-state.db']['identity']
    return dict(limitBytes=limit, interrupted=before['active/sync-state.db'], exitCode=result.returncode,
                changedPrefixRefusal=changed, completedBytes=database.stat().st_size,
                reopened=usable(worker, profile, area/'short-write-transfer'))


def rebind_control(worker, profile, area):
    """An independently replaced database must be refused even when it contains identical bytes."""
    path = profile/'active/sync-state.db'
    original = area/'retained-first-database'
    path.rename(original)
    shutil.copyfile(original, path)
    assert not os.path.samestat(original.stat(), path.stat()) and digest(path) == digest(original)
    refusal = refused_unchanged(worker, profile, area)
    path.unlink()
    original.rename(path)
    return refusal


def trial(worker, previous, area, *, initialized_by=None):
    """Run the previous worker's interrupted start, the candidate recovery and the refusal controls."""
    worker, previous = worker.resolve(strict=True), previous.resolve(strict=True)
    first_worker = initialized_by.resolve(strict=True) if initialized_by else worker
    area.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert not any(area.iterdir())
    area = area.resolve()
    old = area/'older'
    prior = interrupt_process(previous, old, area)
    prior['previousRefusal'] = refused_unchanged(previous, old, area)
    prior['candidateRefusal'] = refused_unchanged(worker, old, area)
    fresh = area/'current'
    recovered = interrupt_process(first_worker, fresh, area, sealed=True)
    recovered['passive'] = passive(worker, fresh, area)
    recovered['substitutedDatabaseRefusal'] = rebind_control(worker, fresh, area)
    recovered['reopened'] = usable(worker, fresh, area/'current-transfer')
    ordinary = area/'acknowledged-older'
    call(previous, ordinary, area, 'describe')
    result = dict(workerSha256=digest(worker), previousSha256=digest(previous), initializationWorkerSha256=digest(first_worker),
                  previousInterrupted=prior, candidateInterrupted=recovered,
                  previousCompleted=usable(worker, ordinary, area/'older-transfer', first_worker=previous),
                  otherProfiles=occupied(worker, area/'controls'))
    if sys.platform == 'linux':
        early = area / 'receipt-only'
        result['receiptBeforeLock'] = interrupt_linux(first_worker, early, area, before_lock=True)
        result['receiptBeforeLock']['reopened'] = usable(worker, early, area/'receipt-transfer')
        result['partialDatabase'] = short_database_write(worker, first_worker, area)
        for name, image in [('oldFlush', previous), ('currentFlush', first_worker)]:
            p = area/name
            cut = interrupt_linux(image, p, area)
            cut['passive'] = passive(worker, p, area)
            if name == 'oldFlush':
                cut['previousRefusal'] = refused_unchanged(previous, p, area)
                cut['candidateRefusal'] = refused_unchanged(worker, p, area)
            else:
                before = tree(p)
                cut['reopened'] = usable(worker, p, area/'flush-transfer')
                assert tree(p)['active/sync-state.db']['identity'] == before['active/sync-state.db']['identity']
            result[name] = cut
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--previous', type=Path, help='older package which refuses the interrupted first start')
    modes.add_argument('--baseline-only', action='store_true', help='observe the earlier worker alone on Linux')
    parser.add_argument('--initialized-by', type=Path, help='start the interrupted setup with another build supporting sealed setup')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.initialized_by and args.baseline_only:
        parser.error('--initialized-by requires --previous')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-first-start-') as name:
        area = Path(name)
        if args.baseline_only:
            p = area/'older'
            result = interrupt_linux(worker, p, area)
            result.update(workerSha256=digest(worker), passive=passive(worker, p, area),
                          coldRefusal=refused_unchanged(worker, p, area))
        else:
            result = trial(worker, args.previous, area, initialized_by=args.initialized_by)
    data = json.dumps(result, indent=2)+'\n'
    if args.output:
        args.output.write_text(data, encoding='utf-8')
    else:
        sys.stdout.write(data)


if __name__ == '__main__':
    main()
