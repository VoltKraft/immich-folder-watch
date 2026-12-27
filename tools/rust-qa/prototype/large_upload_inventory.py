"""Observe uploadAll in an existing 100,001-entry local folder on either native x64 worker."""
import argparse
import base64
from contextlib import closing
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time

from upload_new_stop import AlbumPeer, flow, monitoring, wait_report


COUNT = 100_000
# An 8×8 grayscale JPEG generated from a solid test color.
JPEG = base64.b64decode(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRof'
    'Hh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAAIAAgBAREA/8QAFAAB'
    'AAAAAAAAAAAAAAAAAAAABf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8APf/Z')


def jpeg(index):
    # A JPEG comment gives each synthetic original distinct bytes, including on deduplicating servers.
    return JPEG[:2] + b'\xff\xfe\x00\x06' + index.to_bytes(4, 'big') + JPEG[2:]


def capacity(path):
    result = {'freeBytes': shutil.disk_usage(path).free}
    if os.name == 'posix':
        fs = os.statvfs(path)
        if fs.f_files:
            result['freeInodes'] = fs.f_favail
    return result


def available_memory():
    if os.name != 'nt':
        values = Path('/proc/meminfo').read_text().splitlines()
        return int(next(v for v in values if v.startswith('MemAvailable:')).split()[1]) * 1024
    import ctypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong),
                    ('totalPhysical', ctypes.c_ulonglong), ('freePhysical', ctypes.c_ulonglong),
                    ('remaining', ctypes.c_ulonglong * 5)]

    status = MemoryStatus()
    status.size = ctypes.sizeof(status)
    if not ctypes.WinDLL('kernel32', use_last_error=True).GlobalMemoryStatusEx(ctypes.byref(status)):
        raise ctypes.WinError(ctypes.get_last_error())
    return status.freePhysical


def peak_memory(process):
    if os.name != 'nt':
        values = Path(f'/proc/{process.pid}/status').read_text().splitlines()
        return int(next(v for v in values if v.startswith('VmHWM:')).split()[1]) * 1024
    import ctypes
    from ctypes import wintypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('faults', wintypes.DWORD),
                    ('peakWorkingSet', ctypes.c_size_t), ('remaining', ctypes.c_size_t * 7)]

    usage = ProcessMemoryCounters()
    usage.size = ctypes.sizeof(usage)
    counters = ctypes.WinDLL('kernel32', use_last_error=True).K32GetProcessMemoryInfo
    counters.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
    counters.restype = wintypes.BOOL
    if not counters(int(process._handle), ctypes.byref(usage), usage.size):
        raise ctypes.WinError(ctypes.get_last_error())
    return usage.peakWorkingSet


def mappings(profile):
    db = (profile/'active/sync-state.db').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(db, uri=True)) as sql:
        sql.row_factory = sqlite3.Row
        rows = [dict(row) for row in sql.execute(
            'SELECT rowid,source_path,relative_path,asset_id,album_name,file_size,direction,status,'
            'last_synchronized_at_utc FROM sync_entries ORDER BY rowid')]
        clocks = [row[0] for row in sql.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
    return rows, clocks


class Album(AlbumPeer):
    albums = {'alpha': 'Alpha'}


def one_shot(argv, env, timeout):
    started = time.monotonic()
    peak = 0
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        with subprocess.Popen([*argv, 'scan'], stdout=output, stderr=errors, env=env) as proc:
            while proc.poll() is None:
                try:
                    peak = max(peak, peak_memory(proc))
                    proc.wait(timeout=0.1)
                except subprocess.TimeoutExpired:
                    pass
                except (FileNotFoundError, ProcessLookupError, StopIteration):
                    pass  # The worker may finish between poll() and the native memory query.
                if time.monotonic() - started > timeout:
                    proc.kill()
                    raise TimeoutError('The manual inventory did not finish in time')
            output.seek(0)
            errors.seek(0)
            report = json.load(output)
            return dict(pid=proc.pid, exit=proc.returncode, waitSeconds=time.monotonic()-started,
                        peakWorkerBytesSampled=peak, availableSystemBytesAfter=available_memory(),
                        summary=report, stderr=errors.read().decode().strip())


def history_trial(profile, media, argv, env, invoke, saved, previous, peer, timeout):
    # One verified real transfer supplies the host-specific source, account and relative-key encoding.
    archive = media/'older'
    archive.mkdir()
    seed = archive/'seed.jpg'
    seed_data = jpeg(COUNT)
    seed.write_bytes(seed_data)
    stamp = 978307200
    os.utime(seed, (stamp, stamp))
    first = one_shot(argv, env, timeout)
    assert first['exit'] == 0 and first['summary']['uploaded'] == 1, first
    source, = saved['sources']
    stopped = invoke('save', dict(invoke('describe'), sources=[dict(source, includeSubdirectories=False)]))
    assert not stopped['sources'][0]['includeSubdirectories']
    database = profile/'active/sync-state.db'
    missing_name = 'zz-removed.jpg'
    fresh = media/'new-photo.jpg'
    fresh_data = jpeg(COUNT+1)
    with closing(sqlite3.connect(database)) as sql:
        sql.row_factory = sqlite3.Row
        seed_row, = sql.execute('SELECT * FROM sync_entries')
        assert seed_row['relative_path'] == str(seed.relative_to(media))
        assert seed_row['asset_id'] == sha256(seed_data).hexdigest()
        columns = seed_row.keys()
        file_prefix = seed_row['relative_path'][:-len(seed.name)]
        key_prefix = seed_row['relative_path_key'][:-len(seed.name)]
        uppercase = seed_row['relative_path_key'].endswith(seed.name.upper())
        assert uppercase or seed_row['relative_path_key'].endswith(seed.name)

        def historical_rows():
            for i in range(COUNT):
                name = missing_name if i == COUNT-1 else f'file-{i:06d}.jpg'
                path = archive/name
                data = jpeg(i)
                path.write_bytes(data)
                os.utime(path, (stamp, stamp))
                if i == COUNT-1:
                    path.unlink()
                row = dict(seed_row, relative_path=file_prefix+name,
                           relative_path_key=key_prefix+(name.upper() if uppercase else name),
                           asset_id=sha256(data).hexdigest())
                yield [row[key] for key in columns]

        with sql:
            sql.executemany(f'INSERT INTO sync_entries ({",".join(columns)}) '
                            f'VALUES ({",".join("?" for _ in columns)})', historical_rows())
    fresh.write_bytes(fresh_data)
    filled = capacity(media)

    def snapshot():
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as sql:
            digest = sha256()
            kept = 0
            for row in sql.execute('SELECT rowid,* FROM sync_entries WHERE relative_path NOT IN (?,?) ORDER BY rowid',
                                   (file_prefix+missing_name, fresh.name)):
                digest.update(json.dumps(row, separators=(',',':')).encode()+b'\n')
                kept += 1
            missing = sql.execute('SELECT count(*) FROM sync_entries WHERE relative_path=?',
                                  (file_prefix+missing_name,)).fetchone()[0]
            new = sql.execute('SELECT rowid,asset_id,album_name,file_size,direction,status FROM sync_entries '
                              'WHERE relative_path=?', (fresh.name,)).fetchall()
            clock, = sql.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchone()
        assert kept == COUNT and not (archive/missing_name).exists()
        samples = []
        for path, data in [(seed,seed_data),(archive/'file-050000.jpg',jpeg(50000)),
                           (archive/'file-099998.jpg',jpeg(99998)),(fresh,fresh_data)]:
            st = path.stat()
            assert path.read_bytes() == data
            samples.append([path.name, st.st_dev, st.st_ino, st.st_mtime_ns, sha256(data).hexdigest()])
        return dict(retainedRows=kept, retainedRowsSha256=digest.hexdigest(), removedPhotoRows=missing,
                    newPhotoRows=new, sampleFiles=samples, accountClock=clock)

    before = snapshot()
    assert before['removedPhotoRows'] == 1 and not before['newPhotoRows']
    result = one_shot(argv, env, timeout)
    after = snapshot()
    assert before['retainedRowsSha256'] == after['retainedRowsSha256'] and before['sampleFiles'] == after['sampleFiles']
    if previous:
        assert result['exit'] == 1 and result['summary']['failed'] == 1, result
        assert after == before, after
        assert len(result['summary']['errors']) == 1 and 'resource limit' in result['summary']['errors'][0], result
    else:
        assert result['exit'] == 0 and result['summary']['uploaded'] == 1 and not result['summary']['failed'], result
        assert not after['removedPhotoRows'] and after['accountClock'] > before['accountClock']
        new_row, = after['newPhotoRows']
        assert list(new_row[1:]) == [sha256(fresh_data).hexdigest(), 'Alpha', len(fresh_data), 0, 0]
    sent = [seed_data] if previous else [seed_data, fresh_data]
    assert peer.receipts == [(201,data) for data in sent]
    assert peer.assignments == [('alpha',sha256(data).hexdigest()) for data in sent]
    phases = [dict(phase='original-seed-transfer', **first), dict(phase='prepared-history', **before),
              dict(phase='scan-existing-history', **result, **after)]
    if not previous:
        restarted = one_shot(argv, env, timeout)
        assert restarted['pid'] != result['pid'] and restarted['exit'] == 0
        assert restarted['summary']['unchanged'] == 1 and not restarted['summary']['uploaded']
        assert not restarted['summary']['failed'] and snapshot() == after
        assert peer.receipts == [(201,data) for data in sent]
        assert peer.assignments == [('alpha',sha256(data).hexdigest()) for data in sent]
        phases.append(dict(phase='reopen-existing-history', **restarted, **after))
    return phases, filled


def trial(worker, area, case, previous, peer, timeout):
    profile, media = area/'profile', area/'media'
    media.mkdir()
    argv = [str(worker), '--profile', str(profile)]
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_DATA_HOME=str(area/'data'))

    def invoke(verb, draft=None):
        proc = subprocess.run([*argv,verb], env=env, input=json.dumps(draft) if draft else '',
                              text=True, capture_output=True, check=True, timeout=30)
        return json.loads(proc.stdout)

    config = dict(invoke('describe'), apiKey=flow['KEY'], serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                  allowInsecureHttp=True, maxBatchSize=1, batchIntervalSeconds=1, transferOrder='oldestFirst',
                  fileReadyTimeoutSeconds=1, sources=[dict(path=str(media), albumName='Alpha', mode='uploadAll',
                                                          includeSubdirectories=case=='history', extensions=['.jpg'])])
    saved = invoke('save', config)
    assert saved['maxBatchSize'] == 1 and saved['sources'][0]['mode'] == 'uploadAll'
    assert saved['fileReadyTimeoutSeconds'] == 1
    if case == 'history':
        return history_trial(profile, media, argv, env, invoke, saved, previous, peer, timeout)
    extension = '.jpg' if case == 'eligible' else '.txt'
    for i in range(COUNT):
        path = media/f'file-{i:06d}{extension}'
        with path.open('xb') as f:
            if case == 'eligible':
                f.write(jpeg(i))
    expected = []

    def arrive(name):
        path = media/name
        data = jpeg(COUNT + len(expected))
        path.write_bytes(data)
        st = path.stat()
        expected.append((name, data, [st.st_dev, st.st_ino]))

    arrive('selected.jpg')
    # The last-created photo must win the configured timestamp ordering, irrespective of native listing order.
    os.utime(media/'selected.jpg', (946684800, 946684800))
    with os.scandir(media) as entries:
        assert sum(1 for _ in entries) == COUNT + 1
    phases = []
    def state(photos):
        rows, clocks = mappings(profile)
        ids = [sha256(data).hexdigest() for _,data,_ in photos]
        assert peer.receipts == [(201,data) for _,data,_ in photos], [
            (status, sha256(body).hexdigest()) for status, body in peer.receipts]
        assert peer.assignments == [('alpha', asset) for asset in ids], peer.assignments
        assert len(rows) == len(photos) and len(clocks) == int(bool(photos)), (rows,clocks)
        for row, (name,data,identity), asset in zip(rows,photos,ids):
            st = (media/name).stat()
            assert [st.st_dev,st.st_ino] == identity and (media/name).read_bytes() == data
            assert [row[k] for k in ('relative_path','source_path','asset_id','album_name','file_size','direction','status')] == [
                name,str(media),asset,'Alpha',len(data),0,0], row
        return dict(mappings=rows, accountClock=clocks, submittedSha256=ids,
                    localIdentities={name:identity for name,_,identity in photos})

    def observe(label, process, reports, accept, *, blocked=False):
        started = time.monotonic()
        pending = []
        def matches(report):
            if not blocked:
                assert not report['failed'], report
            pending.append(report['pending'])
            return accept(report)
        report = wait_report(reports, matches, timeout=timeout)
        outcome = dict(phase=label, watcherPid=process.pid, waitSeconds=time.monotonic()-started,
                       peakWorkerBytes=peak_memory(process), availableSystemBytesAfter=available_memory(),
                       maxReportedPending=max(pending),
                       summary={k:report[k] for k in ('uploaded','downloaded','unchanged','pending','failed','errors')})
        outcome.update(state([] if blocked else expected))
        if phases and report['uploaded'] and phases[-1]['mappings']:
            previous_rows = phases[-1]['mappings']
            assert outcome['mappings'][:len(previous_rows)] == previous_rows
            assert outcome['accountClock'][0] > phases[-1]['accountClock'][0]
        phases.append(outcome)
        return outcome

    def stop(process):
        process.stdin.write('stop\n')
        process.stdin.flush()
        assert process.wait(timeout=timeout) == 0, process.stderr.read()

    created_capacity = capacity(area)
    if previous:
        with monitoring(argv, env) as (proc, reports):
            failed = observe('above-former-limit', proc, reports, lambda r:r['failed'], blocked=True)
            assert failed['summary']['errors'] == [f'{media}: directory enumeration limit reached'], failed
            stop(proc)
        if case == 'eligible':
            return phases, created_capacity
        (media/'file-099999.txt').unlink()

    with monitoring(argv,env) as (proc,reports):
        first = observe('at-former-limit' if previous else 'first-original', proc, reports, lambda r:r['uploaded'] == 1)
        if case == 'eligible':
            assert first['maxReportedPending'] == COUNT + 1 and first['summary']['pending'] == COUNT, first
        if case == 'filtered' and not previous:
            arrive('arrived-while-watching.jpg')
            observe('new-arrival', proc, reports, lambda r:r['uploaded'] == 1)
        stop(proc)
    state(expected)
    if case == 'filtered':
        before = phases[-1]
        with monitoring(argv,env) as (proc,reports):
            restarted = observe('cold-restart', proc, reports,
                                lambda r:r['pending'] == 0 and r['unchanged'] == len(expected))
            assert restarted['watcherPid'] != before['watcherPid']
            assert [restarted[k] for k in ('mappings','accountClock')] == [before[k] for k in ('mappings','accountClock')]
            if not previous:
                arrive('arrived-after-restart.jpg')
                observe('new-arrival-after-restart', proc, reports, lambda r:r['uploaded'] == 1)
            stop(proc)
        state(expected)
        if not previous:
            arrive('arrived-before-manual-scan.jpg')
            manual = one_shot(argv, env, timeout)
            report = manual['summary']
            assert manual['exit'] == 0 and report['uploaded'] == 1 and not report['failed'] and not report['pending'], manual
            finished = state(expected)
            assert finished['mappings'][:-1] == phases[-1]['mappings']
            assert finished['accountClock'] > phases[-1]['accountClock']
            phases.append(dict(phase='manual-scan-short-readiness-timeout', fileReadyTimeoutSeconds=1,
                               **manual, **finished))
    return phases, created_capacity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--case', choices=('filtered','eligible','history'), required=True)
    parser.add_argument('--previous', action='store_true', help='verify the 0892ad1 boundary and its control')
    parser.add_argument('--temp-root', type=Path, help='existing parent for the disposable test directory')
    parser.add_argument('--timeout-seconds', type=int, default=300,
                        help='time allowed for each observed scan or stop (default: 300)')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.timeout_seconds < 1:
        parser.error('--timeout-seconds must be positive')
    worker = args.worker.resolve(strict=True)
    parent = (args.temp_root or Path(tempfile.gettempdir())).resolve(strict=True)
    initial = capacity(parent)
    if initial['freeBytes'] < 1024**3 or ('freeInodes' in initial and initial['freeInodes'] < COUNT + 2048):
        raise SystemExit(f'Insufficient space for the synthetic inventory: {initial}')
    with tempfile.TemporaryDirectory(prefix='ifw-large-upload-', dir=parent) as tmp:
        with ThreadingHTTPServer(('127.0.0.1',0), Album) as peer:
            peer.receipts, peer.assignments, peer.reject = [], [], threading.Event()
            thread = threading.Thread(target=peer.serve_forever)
            thread.start()
            try:
                phases, filled = trial(worker,Path(tmp),args.case,args.previous,peer,args.timeout_seconds)
            finally:
                peer.shutdown()
                thread.join()
    assert not Path(tmp).exists()
    result = dict(sourceRevision=worker.with_name('REVISION.txt').read_text().strip(),
                  workerSha256=sha256(worker.read_bytes()).hexdigest(), case=args.case, previous=args.previous,
                  initialEntries=2 if args.case=='history' else COUNT+1, eligibleAtStart=COUNT+1 if args.case=='eligible' else 1,
                  existingHistoryRows=COUNT+1 if args.case=='history' else 0,
                  batchSize=1, transferOrder='oldestFirst', timeoutSeconds=args.timeout_seconds,
                  capacityBefore=initial, capacityWithFiles=filled,
                  capacityAfterCleanup=capacity(parent), tempRemoved=True, phases=phases)
    text = json.dumps(result, indent=2)+'\n'
    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
