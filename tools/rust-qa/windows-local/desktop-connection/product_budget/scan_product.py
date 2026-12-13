"""PID-bound product scan recording and compact, independently replayable ETW evidence."""
import base64
from contextlib import ExitStack
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import re
import subprocess
import time
import zlib


SOURCE = 'windows-inventory/StreamDecoder.cs'
SELFTEST_SHA = '01809ef44b782c5f8c863d725e0d0e223d0715b8f4ef5ec5f7ace34c4afb1e44'
# The original windows-inventory/scan.py gives each reconciliation its own deadline.
PASS_SECONDS = 480
MAX_REQUESTS = 16000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compile_reader(qa, area, digest):
    compiler = Path(r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe')
    source, exe = qa / SOURCE, area / 'StreamDecoder.exe'
    build = subprocess.run([compiler, '/nologo', '/noconfig', '/langversion:5', '/optimize+', '/platform:x64',
                            '/out:' + str(exe), '/r:System.dll', source], cwd=area, capture_output=True,
                           timeout=40, creationflags=subprocess.CREATE_NO_WINDOW)
    require(build.returncode == 0, 'Decoder build: ' + (build.stdout + build.stderr).decode(errors='replace')[:400])
    test = subprocess.run([exe, '--selftest'], capture_output=True, timeout=30, cwd=area,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    signature = hashlib.sha256(test.stdout.replace(b'\r\n', b'\n')).hexdigest()
    require(test.returncode == 0 and signature == SELFTEST_SHA,
            'Decoder self-test failed: ' + test.stderr.decode(errors='replace')[:300])
    return exe, dict(sourceSha256=digest(source), binarySha256=digest(exe), compilerSha256=digest(compiler),
                     selfTestSha256=signature)


def make_tree(root):
    media = root / 'files'
    media.mkdir()
    names = hashlib.sha256()
    for d in range(100):
        folder = media / f'd{d:04d}'
        folder.mkdir()
        for i in range(1000):
            name = f'f{i:04d}.jpg'
            (folder / name).touch(exist_ok=False)
            names.update(f'{folder.name}/{name}\n'.encode('ascii'))
    return dict(directories=100, files=100000, fileBytes=0, orderedPathsSha256=names.hexdigest())


def pack(text):
    # Store batch clock differences to keep all six ledgers within the serial limit.
    previous = 0
    rows = []
    for line in text.splitlines(keepends=True):
        if line.startswith('B '):
            _, sweep, begin, end, size = line.split()
            delta = f'@{sweep} {int(begin) - previous} {int(end) - int(begin)} {size}\n'
            require(line == f'B {sweep} {begin} {end} {size}\n', 'Noncanonical file observer batch')
            previous = int(end)
            rows.append(delta)
        else:
            require(not line.startswith('@'), 'Unexpected scan record')
            rows.append(line)
    return base64.b64encode(zlib.compress(''.join(rows).encode('ascii'), 6)).decode('ascii')


def unpack(blob):
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(base64.b64decode(blob, validate=True), 1 << 20)
    except zlib.error as error:
        raise ValueError('Damaged inventory ledger') from error
    require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail, 'Unexpected scan evidence length')
    previous = 0
    rows = []
    for line in raw.decode('ascii').splitlines(keepends=True):
        if line.startswith('@'):
            sweep, gap, span, size = line[1:].split()
            begin = previous + int(gap)
            previous = begin + int(span)
            rows.append(f'B {sweep} {begin} {previous} {size}\n')
        else:
            rows.append(line)
    return ''.join(rows)


def validate(scan, subject, hz, coverage, p95):
    rust = subject == 'rust'
    pid = scan['inventoryPid']
    require(type(pid) is int and pid > 0 and scan['guiPid'] > 0 and (pid != scan['guiPid']) == rust
            and scan['inventoryCreation100ns'] > 0 and scan['unchangedWorker'] is True
            and 0 < scan['etlBytes'] <= 3072 * 1024**2 and re.fullmatch('[a-f0-9]{64}', scan['etlSha256']),
            'Invalid process or trace identity')
    require(min(scan['rootWindowEvents'][event] for event in ('show', 'hide')) >= 5,
            'Independent HWND transitions missing during the active scan')
    text = unpack(scan['ledger'])
    require(hashlib.sha256(text.encode('ascii')).hexdigest() == scan['ledgerSha256'], 'Scan evidence changed')
    ready, original = scan['recordingSummary']
    counters = original.split()
    require(ready == f'READY {pid} {subject}' and len(counters) == 9 and counters[0] == 'COUNTS'
            and counters[1:3] == text.splitlines()[1].split()[1:3]
            and all(value == '0' for value in counters[3:8])
            and int(counters[8]) == (100000 if rust else 0), 'Unexpected native operation counts or ordering')
    requests = []
    for i, line in enumerate(unpack(scan['requests']).splitlines()):
        issued, response, hwnd = map(int, line.split())
        requests.append(dict(action='reopen' if i % 2 else 'close', issuedQpc=issued, responseQpc=response, hwnd=hwnd))
    first, second = scan['completedQpc']
    require(0 < scan['startupQpc'] < first < second and requests
            and scan['startupQpc'] < requests[0]['issuedQpc'] and requests[-1]['responseQpc'] <= first,
            'Invalid first-pass requests')
    if rust:
        # D is the first data batch on each live cursor. E is the required EOF after its 1,000 leases.
        eof, starts, plain = {}, {}, []
        for line in text.splitlines():
            if line.startswith('E '):
                sweep, directory, tick = map(int, line.split()[1:])
                require((sweep, directory) not in eof, 'Duplicate streaming end marker')
                eof[sweep, directory] = tick
            else:
                plain.append(line)
                if line.startswith('D '):
                    sweep, directory, tick, count = map(int, line.split()[1:])
                    starts[sweep, directory] = tick
        text = '\n'.join(plain)
        require(eof.keys() == starts.keys() and len(eof) == 200, 'Incomplete streaming end markers')
        previous = 0
        for sweep, upper in enumerate((first, second)):
            for start, end in sorted((starts[sweep, i], eof[sweep, i]) for i in range(100)):
                require(previous <= start < end <= upper, 'Overlapping or partial streaming enumeration')
                previous = end
        require(min(starts[1, i] for i in range(100)) > first, 'Second pass preceded the observation boundary')
    else:
        require(scan['reconciliations'] == 2, 'Missing the two WPF reconciliation records')
    qualified = coverage(text, requests, first, second, hz, pid, subject)
    if rust:
        for index, row in enumerate(qualified['passes']):
            row['firstDirectoryDataQpc'] = row.pop('firstDirectoryCompletedQpc')
            row['lastDirectoryCompletedQpc'] = max(eof[index, i] for i in range(100))
            require(row['lastFileQpc'] <= row['lastDirectoryCompletedQpc'], 'File completed after final directory')
    accepted = qualified.pop('eligibleResponses')
    values = {}
    for action in ('close', 'reopen'):
        latencies = [(r['responseQpc'] - r['issuedQpc']) * 1000 / hz for r in accepted if r['action'] == action]
        values[f'scan_{action}_p95_ms'] = p95(latencies)
        qualified[action + 'Responses'] = len(latencies)
    return values, qualified


def other_operations(api, native, handle):
    read = native.bind(api.kernel, 'GetProcessIoCounters', ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
    counters = (ctypes.c_ulonglong * 6)()
    native.checked(read(handle, ctypes.byref(counters)))
    return counters[2]


def wpf_log(logs):
    return ''.join(path.read_text(encoding='utf-8', errors='replace') for path in sorted(logs.glob('*.log')))


def log_diagnostics(scan, logs, media):
    """Classify failed observations without returning settings or application log contents."""
    rows = wpf_log(logs)
    evidence = dict(logFiles=len(list(logs.glob('*.log'))), characters=len(rows),
                    watcherStarted='Folder watcher started with 1 source(s).' in rows,
                    scanFailed='Initial scan failed for source' in rows,
                    reconciliationMentions=rows.count('Persistent reconciliation for '),
                    unterminated=bool(rows and not rows.endswith('\n')))
    if not evidence['scanFailed']:
        evidence['matchingReconciliations'] = scan.completion_count(rows, 'wpf', media)
    return evidence


def trace_diagnostics(etl, log):
    """Partial recorder counts are diagnostic only. Never hand these to coverage()."""
    files = [0, 0]
    complete = [0, 0]
    rows = log.read_text(encoding='ascii').splitlines()
    for row in rows:
        if row.startswith('D '):
            _, sweep, directory, tick, count = row.split()
            files[int(sweep)] += int(count)
            complete[int(sweep)] += int(count) == 1000
    return dict(etlBytes=etl.stat().st_size, summary=rows[:2], files=files, completeDirectories=complete)


def wait_quiet(api, native, handle, baseline, until, check_alive, respond=None):
    """Choose capture boundaries only. The ETL must separately prove every file in both passes."""
    def cpu():
        times = [wintypes.FILETIME() for _ in range(4)]
        native.checked(api.times(handle, *map(ctypes.byref, times)))
        return sum((t.dwHighDateTime << 32) + t.dwLowDateTime for t in times[2:])

    last = baseline
    quiet = time.monotonic()
    initial_cpu = cpu()
    while True:
        check_alive()
        now = time.monotonic()
        total = other_operations(api, native, handle)
        if now >= until:
            raise TimeoutError(f'No complete quiet interval, other operations {baseline} to {total}')
        active = cpu()
        if total - last > 32 or active - initial_cpu > 1_000_000:  # CPU-bound bookkeeping after a large pass
            quiet = now
            initial_cpu = active
        if total - baseline >= 100000 and now - quiet >= 1.6:
            return total
        last = total
        if respond is not None:
            respond()
        else:
            time.sleep(.025)


def capture(o, modules, api, client, reader, subject, image, area, endpoint, sid, result):
    rec, native, fixture, scan = modules
    area.mkdir()
    media = area.parent / 'files'
    rust = subject == 'rust'
    env = dict(os.environ, TEMP=str(area), TMP=str(area), HTTP_PROXY=endpoint, HTTPS_PROXY=endpoint,
               ALL_PROXY=endpoint, NO_PROXY='localhost,127.0.0.1,::1', DOTNET_CLI_TELEMETRY_OPTOUT='1')
    command = [image]
    with ExitStack() as stack:
        if rust:
            profile, logs = area / 'profile', area / 'logs'
            o.configure(image.with_name(o.WORKER), profile, media, logs, endpoint, env, interval=5)
            command.extend(['--profile', profile])
        else:
            api.ensure_no_primary(sid)
            profile = stack.enter_context(native.owned_wpf_profile(
                media, endpoint, *o.known_folders(native), directory_waits=o.waits))
            logs = profile / 'engine-logs'
        proc, job, started = o.launch(stack, api, native, command, area, env, suspended=not rust)
        windows = fixture.Windows(proc.pid)
        stack.callback(windows.close)
        target, handle = proc.pid, int(proc._handle)
        if rust:
            def watcher():
                rec.wait_running(proc)
                if not any('Folder monitoring started.' in p.read_text(encoding='utf-8', errors='replace')
                           for p in logs.glob('*.log')):
                    return None
                entries = api.processes()
                children = [pid for pid in api.job_pids(job)
                            if pid in entries and entries[pid][0] == proc.pid and entries[pid][1].lower() == o.WORKER]
                return children[0] if len(children) == 1 else None
            target = rec.await_value(watcher, 'No packaged watch process', delay=.05)
            handle = api.open_job_member(job, target)
            stack.callback(api.close, handle)
        identity = api.process_identity(handle)
        result.update(guiPid=proc.pid, inventoryPid=target, inventoryCreation100ns=identity, startupQpc=started)
        require(api.machine(handle) == api.machine(int(proc._handle)) == (0x8664, 0x8664), 'Emulated scan subject')

        def alive():
            rec.wait_running(proc)
            require(target in api.job_pids(job), 'The inventory process exited')

        def visible(state):
            def poll():
                rec.wait_running(proc)
                hwnd = windows.visible()
                return hwnd if state else not hwnd
            return rec.await_value(poll, 'No HWND transition during inventory')

        if rust:
            result['phase'] = 'baseline'
            visible(True)
            reopen = o.rust_open(native, api, windows, proc.pid, sid, stack)
            baseline = wait_quiet(api, native, handle, 0, time.monotonic() + PASS_SECONDS, alive)
            result['baselineOperations'] = baseline
        else:
            def reopen():
                api.activate_wpf(sid, proc.pid)
        result['phase'] = 'attach'
        requests = []

        def partial(etl):
            result['diagnosticTrace'] = trace_diagnostics(etl, area / 'files.log')

        trace_scope = stack.enter_context(ExitStack())
        finish = trace_scope.enter_context(client.recording(subject, target, area, media, diagnostics=partial))

        def on_error(error_type, error, tb):
            if error_type is not None and 'completedQpc' not in result:
                details = result['observationFailure'] = dict(requestCount=len(requests), passLimitSeconds=PASS_SECONDS)
                try:
                    details.update(qpc=api.clock(), otherOperations=other_operations(api, native, handle))
                    if not rust:
                        details['wpf'] = log_diagnostics(scan, logs, media)
                except Exception as diagnostic:
                    error.add_note('Inventory diagnostic: ' + str(diagnostic)[:200])

        stack.push(on_error)
        if not rust:
            api.resume_owned_process(proc.pid)
        window = visible(True)
        deadline = time.monotonic() + PASS_SECONDS

        def respond():
            nonlocal window
            require(time.monotonic() < deadline, 'First inventory exceeded its observation deadline')
            require(len(requests) < MAX_REQUESTS, 'First inventory reached the response limit')
            issued = api.clock()
            if len(requests) % 2:
                reopen()
                window = visible(True)
            else:
                windows.close_window(window)
                visible(False)
            requests.append((issued, api.clock(), int(window)))
            time.sleep(scan.INTERVAL)

        def reconciliations():
            alive()
            return scan.completion_count(wpf_log(logs), 'wpf', media)

        result['phase'] = 'first inventory'
        if rust:
            baseline = wait_quiet(api, native, handle, baseline, deadline, alive, respond)
        else:
            while not reconciliations():
                respond()
        first = api.clock()
        result['firstCompletedQpc'] = first
        result['phase'] = 'second inventory'
        if rust:
            wait_quiet(api, native, handle, baseline, time.monotonic() + PASS_SECONDS, alive)
        else:
            result['reconciliations'] = rec.await_value(lambda: (n if (n := reconciliations()) >= 2 else None),
                                                        'Missing WPF second reconciliation', timeout=PASS_SECONDS, delay=.025)
        result['completedQpc'] = [first, api.clock()]
        result['phase'] = 'trace finalization'
        etl = finish()
        try:
            alive()
            api.verify_job_member(job, target, handle)
            require(api.process_identity(handle) == identity and
                    (not rust or api.processes().get(target, (0, ''))[0] == proc.pid), 'Inventory PID changed')
            result['unchangedWorker'] = True
            windows.pump()
            roots = {r[2] for r in requests}
            result['rootWindowEvents'] = {name: sum(e['root'] and e['hwnd'] in roots and e['event'] == name
                                                    for e in windows.events) for name in ('show', 'hide')}
            result['requests'] = pack(''.join(f'{begin} {end} {hwnd}\n' for begin, end, hwnd in requests))
            result.update(etlBytes=etl.stat().st_size, etlSha256=o.digest(etl))
            trace = (area / 'files.log').read_text(encoding='ascii')
            result['recordingSummary'] = trace.splitlines()[:2]
            require(trace.startswith(f'READY {target} {subject}\n') and trace.rstrip().endswith('\nCOMPLETE'),
                    'Incomplete original ETW session')
            if rust:
                result['phase'] = 'streaming decode'
                decoded = subprocess.run([reader, str(target), etl, media], cwd=area, capture_output=True,
                                         timeout=240, creationflags=subprocess.CREATE_NO_WINDOW)
                require(decoded.returncode == 0, decoded.stderr.decode(errors='replace')[:500])
                trace = decoded.stdout.decode('ascii').replace('\r\n', '\n')
            result.update(ledger=pack(trace), ledgerSha256=hashlib.sha256(trace.encode('ascii')).hexdigest())
        finally:
            trace_scope.close()
        result['phase'] = 'qualification'
        metrics, result['coverage'] = validate(result, subject, api.frequency, scan.coverage, rec.p95)
        result['phase'] = 'qualified'
        return metrics
