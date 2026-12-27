"""Verify uploadNew arrivals and an orderly stop after a folder grows beyond 100,000 entries."""
import argparse
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time

from large_upload_inventory import Album, COUNT, capacity, jpeg, mappings, peak_memory
from upload_new_stop import flow, monitoring, wait_report


def fixture(worker, area, peer, final_scan):
    roots = [area / f'source-{number:02}' for number in range(1, 18 if final_scan else 2)]
    for root in roots:
        root.mkdir()
    media = roots[-1]
    for index in range(COUNT - 1):
        (media / f'excluded-{index:06d}.txt').touch(exist_ok=False)
    (media / 'existing.jpg').write_bytes(jpeg(0))
    with os.scandir(media) as entries:
        assert sum(1 for _ in entries) == COUNT
    profile = area / 'profile'
    argv = [str(worker), '--profile', str(profile)]
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_DATA_HOME=str(area/'data'))

    def call(verb, draft=None):
        proc = subprocess.run([*argv, verb], env=env, input=json.dumps(draft) if draft else '',
                              capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
        return json.loads(proc.stdout)

    sources = [dict(path=str(root), mode='uploadNew', albumName='Alpha', extensions=['.jpg'],
                    includeSubdirectories=False) for root in roots]
    interval = 120 if final_scan else 1
    saved = call('save', dict(call('describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                              apiKey=flow['KEY'], allowInsecureHttp=True, sources=sources,
                              batchIntervalSeconds=interval, maxBatchSize=1, fileReadyTimeoutSeconds=3))
    assert saved['batchIntervalSeconds'] == interval and saved['maxBatchSize'] == 1
    assert [(s['path'], s['mode']) for s in saved['sources']] == [(str(p),'uploadNew') for p in roots]
    return argv, env, media, profile


def photo(path):
    st = path.stat()
    return dict(identity=[st.st_dev, st.st_ino], bytes=st.st_size, modifiedNs=st.st_mtime_ns,
                sha256=sha256(path.read_bytes()).hexdigest())


def check_transfers(peer, profile, media, expected):
    rows, clocks = mappings(profile)
    submitted = [sha256(data).hexdigest() for _,data in expected]
    assert peer.receipts == [(201,data) for _,data in expected], [(code, sha256(body).hexdigest()) for code,body in peer.receipts]
    assert peer.assignments == [('alpha', asset) for asset in submitted], peer.assignments
    assert len(rows) == len(expected) and len(clocks) == int(bool(expected)), (rows,clocks)
    for row,(name,data),asset in zip(rows,expected,submitted):
        assert (media/name).read_bytes() == data
        assert [row[k] for k in ('relative_path','source_path','asset_id','album_name','file_size','direction','status')] == [
            name,str(media),asset,'Alpha',len(data),0,0], row
    return dict(mappings=rows, accountClock=clocks, submittedSha256=submitted)


def trial(worker, area, peer, final_scan, previous, timeout):
    argv, env, media, profile = fixture(worker, area, peer, final_scan)
    interval = 120 if final_scan else 1
    original = photo(media/'existing.jpg')
    phases = []

    def observation(label, proc, reports, match, *, refusal=False):
        started = time.monotonic()

        def matches(report):
            if not refusal:
                assert not report['failed'], report
            return match(report)

        report = wait_report(reports, matches, timeout=timeout)
        phases.append(dict(phase=label, pid=proc.pid, waitSeconds=time.monotonic()-started,
                           peakWorkerBytes=peak_memory(proc),
                           summary={k:report[k] for k in ('uploaded','downloaded','unchanged','pending','failed','errors',
                                                         'nativeWatchSources','periodicOnlySources')}))
        return report

    def stop(label, proc, status):
        started = time.monotonic()
        proc.stdin.write('stop\n')
        proc.stdin.flush()
        code = proc.wait(timeout=timeout)
        reason = proc.stderr.read().strip()
        phases.append(dict(phase=label, pid=proc.pid, exit=code, stderr=reason, waitSeconds=time.monotonic()-started))
        assert code == status, (code,reason)
        if status:
            assert 'Could not preserve all pending uploads before stopping' in reason
            assert 'directory enumeration limit reached' in reason
        else:
            assert not reason, reason

    name = 'at-shutdown.jpg' if final_scan else 'while-running.jpg'
    data = jpeg(1)
    expected = [(name, data)]
    with monitoring(argv, env) as (proc, reports):
        baseline = observation('existing-photo-ignored', proc, reports,
                               lambda r:r['unchanged'] == 1 and not r['pending'])
        assert not baseline['uploaded'] and photo(media/'existing.jpg') == original
        if final_scan:
            # The product allocates native subscriptions to the first sixteen sources.
            assert (baseline['nativeWatchSources'],baseline['periodicOnlySources']) == (16,1), baseline
        baseline_at = time.monotonic()
        phases[-1].update(check_transfers(peer, profile, media, []))
        (media/name).write_bytes(data)
        arrival = photo(media/name)
        if final_scan:
            for index,other in enumerate(('replaced.jpg','edited.jpg','removed.jpg'), 2):
                (media/other).write_bytes(jpeg(index))
            delay = time.monotonic()-baseline_at
            assert delay < interval
            stop('stop-before-next-periodic-scan', proc, int(previous))
            phases[-1].update(secondsFromBaselineToStopRequest=delay,
                              **check_transfers(peer, profile, media, []))
        elif previous:
            failed = observation('new-photo-above-old-limit', proc, reports, lambda r:r['failed'], refusal=True)
            assert failed['errors'] == [f'{media}: directory enumeration limit reached'] and not failed['uploaded'], failed
            stop('stop-above-old-limit', proc, 1)
            phases[-1].update(check_transfers(peer, profile, media, []))
        else:
            observation('arrival-in-same-watcher', proc, reports, lambda r:r['uploaded'] == 1 and not r['pending'])
            phases[-1].update(check_transfers(peer, profile, media, expected))
            stop('normal-stop-above-old-limit', proc, 0)
    if final_scan:
        # Join the stdout reader first. Absence of another regular report excludes an intervening inventory.
        tail = []
        while not reports.empty():
            item = reports.get_nowait()
            if item is not None:
                tail.append(item)
        assert not tail, tail
        phases[-1]['additionalWatchReports'] = len(tail)
    if previous:
        return phases
    before_restart = check_transfers(peer, profile, media, [] if final_scan else expected)
    protected = {'existing.jpg': original, name: arrival}
    if final_scan:
        for index,other in enumerate(('replaced.jpg','edited.jpg'), 5):
            path = media/other
            before = path.stat()
            new_bytes = jpeg(index)
            assert before.st_size == len(new_bytes) and path.read_bytes() != new_bytes
            if other == 'replaced.jpg':
                replacement = area/'replacement.jpg'
                replacement.write_bytes(new_bytes)
                assert not replacement.samefile(path)
                replacement.replace(path)
            else:
                path.write_bytes(new_bytes)
            os.utime(path, ns=(before.st_atime_ns,before.st_mtime_ns))
            assert os.path.samestat(before,path.stat()) == (other == 'edited.jpg')
            assert path.stat().st_mtime_ns == before.st_mtime_ns
            protected[other] = photo(path)
        (media/'removed.jpg').unlink()
    (media/'offline.jpg').write_bytes(jpeg(7))
    protected['offline.jpg'] = photo(media/'offline.jpg')
    with monitoring(argv, env) as (reopened, reports):
        assert reopened.pid != proc.pid
        if final_scan:
            accepted = observation('captured-original-resumed', reopened, reports, lambda r:r['uploaded'] == 1)
            # With a one-file batch the resumed transfer can precede classification
            # of the other files already present when this new worker started.
            if accepted['pending']:
                observation('other-existing-photos-settled', reopened, reports, lambda r:not r['pending'])
        else:
            observation('reopen-after-live-upload', reopened, reports,
                        lambda r:not r['pending'] and not r['uploaded'] and r['unchanged'] == len(protected))
        restored = check_transfers(peer, profile, media, expected)
        if not final_scan:
            assert restored == before_restart
        phases[-1].update(restored)
        stop('normal-stop-after-reopen', reopened, 0)
    with monitoring(argv, env) as (cold, reports):
        assert cold.pid != reopened.pid
        observation('cold-restart-no-duplicates', cold, reports,
                    lambda r:not r['pending'] and not r['uploaded'] and r['unchanged'] == len(protected))
        assert check_transfers(peer, profile, media, expected) == restored
        phases[-1].update(restored)
        stop('final-stop', cold, 0)
    assert all(photo(media/file) == old for file,old in protected.items())
    assert not (media/'removed.jpg').exists()
    assert check_transfers(peer, profile, media, expected) == restored
    phases[-1]['localFilesAfterRestart'] = protected
    return phases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--case', choices=('watch','stop'), required=True)
    parser.add_argument('--previous', action='store_true', help='observe the confirmed f44b0ae failure')
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--timeout-seconds', type=int, default=300)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    parent = (args.temp_root or Path(tempfile.gettempdir())).resolve(strict=True)
    before = capacity(parent)
    if args.timeout_seconds <= 0 or before['freeBytes'] < 1024**3 or before.get('freeInodes',COUNT+2048) < COUNT+2048:
        parser.error('A positive timeout, 1 GiB free and 102,048 available inodes (where reported) are required')
    with tempfile.TemporaryDirectory(prefix='ifw-large-upload-new-',dir=parent) as tmp:
        with ThreadingHTTPServer(('127.0.0.1',0), Album) as peer:
            peer.receipts, peer.assignments, peer.reject = [], [], threading.Event()
            thread = threading.Thread(target=peer.serve_forever)
            thread.start()
            try:
                phases = trial(worker,Path(tmp),peer,args.case=='stop',args.previous,args.timeout_seconds)
            finally:
                peer.shutdown()
                thread.join()
    assert not Path(tmp).exists()
    with worker.open('rb') as exe:
        digest = sha256()
        for block in iter(lambda:exe.read(1024*1024), b''):
            digest.update(block)
    result = dict(sourceRevision=worker.with_name('REVISION.txt').read_text().strip(), workerSha256=digest.hexdigest(),
                  case=args.case, previous=args.previous, initialEntries=COUNT, excludedFiles=COUNT-1,
                  batchIntervalSeconds=120 if args.case=='stop' else 1, capacityBefore=before,
                  capacityAfterCleanup=capacity(parent), tempRemoved=True, phases=phases)
    text = json.dumps(result, indent=2)+'\n'
    if args.output:
        args.output.write_text(text, encoding='utf-8')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
