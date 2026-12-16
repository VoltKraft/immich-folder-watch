"""Compare installed WPF with the packaged Rust editor on a disposable standard-user console."""
import argparse
from contextlib import ExitStack
import ctypes
from ctypes import wintypes
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import socket
from statistics import median
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace
import uuid


HERE = Path(__file__).resolve().parent
QA = HERE / 'qa' if (HERE / 'qa').is_dir() else HERE.parents[2]
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
WPF = 'ImmichFolderWatch.exe'
PRESENTATION = 'WGPU_DX12_PRESENTATION_SYSTEM'
VISUAL_MARKER = 'dx12-visual.diagnostic'
LATENCY = 'WGPU_DX12_USE_FRAME_LATENCY_WAITABLE_OBJECT'
VISUAL_OVERRIDE = {PRESENTATION: 'Visual'}
VISUAL_MODES = {'1': VISUAL_OVERRIDE, 'dont-wait': VISUAL_OVERRIDE | {LATENCY: 'DontWait'}}
REPORT_LIMIT = 2 * 1024**2
SCANS = SimpleNamespace(**runpy.run_path(str(HERE / 'scan_product.py')))
METRICS_SHA = '2948799951833951e4b4def079c31854df09a48ce9d568f9ae553e3ce94f4093'
HELPERS = ('windows-local/performance_guest.py', 'windows-desktop/win32.py', 'observe-windows-gui.py',
           'windows_observer.py', 'windows-performance/metrics.py', 'windows-performance/native.py',
           'windows-performance/run.py', 'windows-performance/build.py', 'windows-inventory/subject.py',
           'windows-inventory/scan.py', SCANS.SOURCE)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def encoded(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True, allow_nan=False).encode()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def rules():
    path = QA / 'windows-performance/metrics.py'
    check(digest(path) == METRICS_SHA, 'The predeclared RW-02 metrics changed')
    return SimpleNamespace(**runpy.run_path(str(path)))


def reference():
    return SimpleNamespace(**runpy.run_path(str(QA / 'windows-local/performance_guest.py')))


def stage(job):
    """Host only. Reproduce the original ETW input verification, including both compiler revisions."""
    rules()
    artifacts = QA.parents[1] / 'artifacts/rust'
    root = job / 'product_budget'
    root.mkdir()
    reference().prepare(SimpleNamespace(
        msi=artifacts / 'legacy-installer-inputs/v3.0.4/immich-folder-watch-3.0.4-win-x64.msi',
        file_archive=artifacts / 'hosted-msi-interop/45902089309/x64-Rust.zip',
        present_archive=artifacts / 'hosted-windows-transitions/45979619561/windows-x64.zip',
        output=root / 'etw'))
    for name in ('observer.py', 'scan_product.py', 'etw_client.py'):
        shutil.copyfile(HERE / name, root / name)
    if 'IFW_QA_DX12_VISUAL' in os.environ:
        mode = os.environ['IFW_QA_DX12_VISUAL']
        check(mode in VISUAL_MODES, 'Unexpected DX12 diagnostic option')
        (root / VISUAL_MARKER).write_bytes(encoded(VISUAL_MODES[mode]))
    for name in HELPERS:
        target = root / 'qa' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(QA / name, target)
    return {path.relative_to(job).as_posix(): digest(path) for path in root.rglob('*') if path.is_file()}


def evidence(row, subject, hz, policy, admitted):
    """Derive each value again from the native clocks, job samples and positive controls."""
    def positive(number):
        return type(number) is int and number > 0

    start, visible = row['startupQpc']
    pid = row['pid']
    members = row['members']
    check(positive(hz) and positive(pid) and positive(start) and positive(visible) and start < visible
          and positive(row['initialHwnd']) and row['watcherReady'] is True, 'Missing first visible window or watcher')
    check(members[str(pid)]['image'].lower() == (GUI if subject == 'rust' else WPF).lower()
          and all(positive(member['creation100ns']) for member in members.values()), 'Invalid process identity')
    required = {str(pid)}
    if subject == 'rust':
        worker = members[str(row['workerPid'])]
        check(worker['parent'] == pid and worker['image'].lower() == WORKER, 'Missing the GUI-owned packaged worker')
        required.add(str(row['workerPid']))
    else:
        check(positive(row['reconciliations']) and row['reconciliations'] >= 2,
              'The WPF watcher did not finish its initial reconciliations')
    metrics = {'startup_ms': (visible - start) * 1000 / hz}
    previous = visible
    requests = row['requests']
    check(len(requests) == 2 * (2 + policy.SWITCHES), 'Missing calibration or measured responses')
    for i, (action, begin, end, hwnd) in enumerate(requests):
        check(action == ('reopen' if i % 2 else 'close') and positive(hwnd)
              and positive(begin) and positive(end) and previous <= begin < end, 'Invalid HWND response timeline')
        previous = end
    check(len(row['calibration']) == 2, 'Missing reopen calibrations')
    for (begin, end), i in zip(row['calibration'], (1, 3)):
        check(begin == requests[i][1] and requests[i][2] + .75 * hz <= end <= requests[i + 1][1],
              'Invalid deliberate reopen calibration')
    for offset, action in enumerate(('close', 'reopen')):
        elapsed = [(end - begin) * 1000 / hz for _, begin, end, _ in requests[4 + offset::2]]
        metrics[f'idle_{action}_p95_ms'] = policy.p95(elapsed)
    control = row['presentation']
    if 'reason' not in control:
        check(admitted is True and len(control['reopenControls']) == 2
              and all(positive(count) for count in control['reopenControls'])
              and control['providers'] and set(control['providers']) <= {'DXGI', 'D3D9'},
              'No PID-filtered presentation positive controls')
    else:
        check(bool(control['reason']), 'Missing presentation diagnosis')
    for offset, name in enumerate(('visible', 'hidden')):
        phase = row[name]
        start, end = phase['span']
        seconds = (end - start) / hz
        samples = phase['job']
        settled = (row['calibration'][0][1] if offset == 0 else requests[2][2]) + policy.SETTLE_SECONDS * hz
        check(settled <= start < end <= requests[offset + 2][1]
              and seconds >= policy.IDLE_SECONDS and len(samples) >= 2, 'Incomplete settled idle interval')
        previous_cpu = samples[0][0]
        memory = []
        for cpu, working in samples:
            check(type(cpu) is int and cpu >= previous_cpu >= 0 and required <= working.keys() <= members.keys()
                  and all(positive(size) for size in working.values()), 'Incomplete job membership or CPU samples')
            previous_cpu = cpu
            memory.append(sum(working.values()) / 1048576)
        metrics[name + '_working_set_mib'] = median(memory[1:])
        metrics[name + '_cpu_one_core_pct'] = (samples[-1][0] / 1e7 - samples[0][0] / 1e7) * 100 / seconds
        if 'reason' not in control:
            count = control['idleCounts'][name]
            check(type(count) is int and count >= 0, 'Invalid presentation count')
            metrics[name + '_present_per_second'] = count * hz / (end - start)
    return metrics


def freeze(rows, policy):
    summary = policy.summarize(rows)
    return dict(reference=summary, maximums=policy.budgets(summary), metricsSha256=METRICS_SHA,
                rawTrialsSha256=sha256(encoded(rows)).hexdigest())


def comparison(report, policy):
    trials = report['trials']
    fixed = freeze(trials['wpf'], policy)
    check(encoded(report['budget']) == encoded(fixed) and report['budgetSha256'] == sha256(encoded(fixed)).hexdigest(),
          'The frozen WPF budget changed')
    rows = policy.comparison(fixed['maximums'], policy.summarize(trials['rust']))
    missing = [key for key, row in rows.items() if row['passed'] is None]
    over = [key for key, row in rows.items() if row['passed'] is False]
    return dict(comparison=rows, missing=missing, overBudget=over,
                status='over-budget' if over else 'partial' if missing else 'within-limits')


def verify(inputs, desktop, result):
    """Host only. The supervisor archives the original COM1 payload even when this raises."""
    if result.get('status') == 'error':
        raise RuntimeError(f"Native measurement error: {result.get('error', 'unknown')}")
    marker = 'product_budget/' + VISUAL_MARKER
    diagnostic = marker in inputs['files']
    if diagnostic:
        override = result.get('diagnostic')
        check(override in VISUAL_MODES.values()
              and inputs['files'][marker] == sha256(encoded(override)).hexdigest(), 'Different DX12 diagnostic')
    else:
        check('diagnostic' not in result, 'Unexpected DX12 diagnostic')
    policy = rules()
    expected = {name: inputs['files']['app/' + name] for name in (GUI, WORKER)}
    check(inputs['trial'] == 'product-budget' and result['sourceRevision'] == inputs['revision']
          and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == expected
          and result['standardUser'] is True and result['architecture'].upper() == 'AMD64'
          and desktop['user'].lower() == 'ifw-ui' and desktop['administrator'] is False and desktop['fs'] == 'NTFS'
          and result['reference'] == reference().observer_receipt() and result['cleanupConfirmed'] is True,
          'Different product, observer or guest')
    for wait in result.get('cleanupWaits', []):
        kind = wait.get('entryType', 'directory')
        check(kind in ('file', 'directory') and wait['initialWin32Error'] == (5 if kind == 'file' else 145)
              and wait['dispositionAccepted'] is True
              and type(wait['retries']) is int and wait['retries'] > 0 and wait['fileId'] > 0,
              'Unconfirmed cleanup of a held entry')
    for wait in result.get('processWaits', []):
        subject, number, phase = wait['phase'].split('-')
        row = result['trials'][subject][int(number)]
        if phase == 'idle':
            expected_pids = {str(pid): member['image'].lower() for pid, member in row['members'].items()}
        else:
            check(phase == 'scan', 'Unknown process wait phase')
            expected_pids = {str(row['scan']['guiPid']): GUI if subject == 'rust' else WPF.lower()}
            if subject == 'rust':
                expected_pids[str(row['scan']['inventoryPid'])] = WORKER
        check(wait['gone'] is True and type(wait['retries']) is int and wait['retries'] > 0
              and wait['subjects'] and wait['subjects'].items() <= expected_pids.items(),
              'Unconfirmed process disappearance')
    ordinary = runpy.run_path(str(QA / 'windows-desktop/win32.py'))['ordinary_console']
    check(all(ordinary(result[key], 'Default') and result[key]['session'] == desktop['session']
              for key in ('console', 'returnedConsole')), 'The measurement console changed')
    admitted = result['etw']['present']['admitted']
    check(type(admitted) is bool and type(result['etw']['files']['admitted']) is bool,
          'Missing ETW admission results')
    live = 'etwControllerSha256' in inputs
    if live:
        info = result['controller']
        pins = {name: item['sha256'] for name, item in reference().OBSERVER_INPUTS.items()}
        check(info['controllerSha256'] == inputs['etwControllerSha256'] and info['session'] == 0
              and info['controllerSid'] == 'S-1-5-18' and info['standardSid'] == desktop['sid']
              and type(info['pid']) is int and info['pid'] > 0 and info['observers'] == pins,
              'The separate ETW controller identity differs')
        admitted = True
        # Replay the original readers while keeping their short module names local to this check.
        from unittest.mock import patch
        with patch.dict(sys.modules), patch.object(sys, 'path', sys.path.copy()):
            for name in ('native', 'scan', 'build', 'metrics', 'win32', 'subject', 'windows_observer'):
                sys.modules.pop(name, None)
            modules, _ = load_modules()
            coverage = modules[3].coverage
            present_counts = modules[0].present_counts
    if 'scanUnavailable' in result:
        check(result['scanUnavailable'], 'Missing diagnosis for unavailable scan measurements')
    else:
        check(live and result['workload'] == dict(directories=100, files=100000, fileBytes=0,
              orderedPathsSha256='985d0383e6e21eed7ca61ebfccd8314b6b09d5ebb3998df8d8bbef21d39c8969')
              and result['decoder']['selfTestSha256'] == SCANS.SELFTEST_SHA
              and result['decoder']['sourceSha256'] == digest(QA / SCANS.SOURCE)
              == inputs['files']['product_budget/qa/' + SCANS.SOURCE],
              'Different native inventory or decoder')
    last = 0
    for subject in ('wpf', 'rust'):
        for row in result['trials'][subject]:
            check(row['startupQpc'][0] > last, 'Overlapping or reordered launches')
            last = row['requests'][-1][2]
            metrics = evidence(row, subject, result['frequency'], policy, admitted)
            if live:
                trace = SCANS.unpack(row['trace'])
                spans = {name: row[name]['span'] for name in ('visible', 'hidden')}
                _, events = present_counts(trace, spans, row['calibration'], result['frequency'])
                check(trace.splitlines()[0] == 'READY' and trace.splitlines()[-1] == 'COMPLETE'
                      and sha256(trace.encode('ascii')).hexdigest() == row['traceSha256']
                      and encoded(events) == encoded(row['presentation']), 'Different presentation evidence')
            if 'scanUnavailable' not in result:
                scan = row['scan']
                check(scan['startupQpc'] > last, 'Overlapping inventory observation')
                last = scan['completedQpc'][1]
                if 'error' not in scan:
                    values, observed = SCANS.validate(scan, subject, result['frequency'], coverage, policy.p95)
                    check(observed == scan['coverage'] and scan['phase'] == 'qualified', 'Different inventory evidence')
                    metrics.update(values)
            check(encoded(metrics) == encoded(row['metrics']), 'Reported values do not match the job samples')
    expected = comparison(result, policy)
    check(encoded({key: result[key] for key in expected}) == encoded(expected), 'Incorrect budget verdict')
    if diagnostic:
        raise RuntimeError(f"DX12 diagnostic only ({result['status']}). Cannot qualify a package.")
    if result['status'] != 'within-limits':
        raise RuntimeError(f"Product budget {result['status']}, missing {result['missing']}, over {result['overBudget']}")


def known_folders(native):
    home = Path(r'C:\Users\ifw-ui')
    local = native.known_folder('f1b32785-6fba-4fcf-9d55-7b8e7f157091')
    startup = native.known_folder('b97d20bb-f46a-4c97-ba10-5e3608430854')
    check(local == home / 'AppData/Local' and local.resolve(strict=True) == local
          and startup == home / 'AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup'
          and startup.resolve(strict=True) == startup, 'Unexpected standard-account Known Folders')
    paths = local / 'Immich Folder Watch', startup / 'Immich Folder Watch.lnk'
    for path in paths:
        native.absent(path)
    return paths


def single_worker(api, job, parent):
    """Wait for startup helpers to drain before choosing the watch process."""
    entries = api.processes()
    children = [pid for pid in api.job_pids(job)
                if pid in entries and entries[pid][0] == parent and entries[pid][1].lower() == WORKER]
    return children[0] if len(children) == 1 else None


def configure(worker, profile, media, logs, endpoint, env, *, interval=None):
    def invoke(verb, draft=None):
        run = subprocess.run([worker, '--profile', profile, verb], env=env, cwd=media.parent, timeout=40, check=True,
                             input=encoded(draft) if draft else b'', capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return json.loads(run.stdout)
    draft = invoke('describe')
    if interval is not None:
        draft['batchIntervalSeconds'] = interval
    draft.update(serverUrl=endpoint + '/api', allowInsecureHttp=True, apiKey='synthetic-benchmark',
                 sources=[dict(path=str(media), mode='uploadNew', includeSubdirectories=True, extensions=['.jpg'])])
    draft['logging'].update(level='Information', target='file', logDirectory=str(logs))
    saved = invoke('save', draft)
    source, = saved['sources']
    check(source['mode'] == 'uploadNew' and source['includeSubdirectories'] is True
          and Path(source['path']) == media and saved['serverUrl'] == endpoint + '/api'
          and (interval is None or saved['batchIntervalSeconds'] == interval),
          'The private Rust profile did not save the requested watcher')


def rust_open(native, api, windows, pid, sid, stack):
    """Bind the primary's own session-local Open event through its hidden tray receiver."""
    user = ctypes.WinDLL('user32', use_last_error=True)
    find = native.bind(user, 'FindWindowExW', wintypes.HWND, wintypes.HWND, wintypes.HWND,
                       wintypes.LPCWSTR, wintypes.LPCWSTR)
    receiver = find(None, None, 'ImmichFolderWatch.Prototype.Tray', None)
    owner = wintypes.DWORD()
    title = ctypes.create_unicode_buffer(256)
    check(receiver and windows.owner(receiver, ctypes.byref(owner)) and owner.value == pid
          and windows.caption(receiver, title, len(title)) and title.value.startswith(f'ImmichFolderWatch.Prototype.{sid}.'),
          'The measured primary does not own the Rust tray receiver')
    lookup = native.bind(api.kernel, 'OpenEventW', wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    signal = native.bind(api.kernel, 'SetEvent', wintypes.BOOL, wintypes.HANDLE)
    event = native.checked(lookup(2, False, 'Local\\' + title.value))
    stack.callback(api.close, event)
    return lambda: native.checked(signal(event))


def visual_override(marker):
    payload = marker.read_bytes()
    for override in VISUAL_MODES.values():
        if payload == encoded(override):
            return override
    raise ValueError('Different DX12 diagnostic')


def launch_environment(image, env, marker):
    check(PRESENTATION not in env and LATENCY not in env, 'Unexpected inherited DX12 presentation setting')
    if Path(image).name == GUI and marker.is_file():
        return env | visual_override(marker)
    return env


def launch(stack, api, native, command, area, env, *, suspended=False):
    """Start suspended so even the real non-instrumented editor's earliest child is included."""
    job = api.new_job()
    stack.callback(api.close, job)
    log = stack.enter_context((area / 'process.log').open('wb'))
    env = launch_environment(command[0], env, HERE / VISUAL_MARKER)
    started = api.clock()
    proc = subprocess.Popen(command, cwd=area, env=env, stdin=subprocess.DEVNULL, stdout=log,
                            stderr=subprocess.STDOUT, creationflags=4)

    def cleanup():
        # As for the historical WPF observer, end only this owned job after the timed observations.
        try:
            if api.active_job_processes(job):
                native.checked(api.terminate_job(job, 1))
            if proc.poll() is None and not api.active_job_processes(job):
                proc.kill()
            proc.wait(timeout=10)
            check(api.wait_job_empty(job, 10), 'Trial job did not drain')
            # NTFS can still refuse the first DELETE open of sync-state.db
            # after job exit. Allow outstanding closes to settle before the
            # first lookup. Never retry a failed lookup by name.
            time.sleep(1)
        except Exception as error:
            raise native.CleanupUnconfirmed('Could not confirm process tree removal') from error

    stack.callback(cleanup)
    api.assign_suspended(job, proc, command[0])
    if not suspended:
        api.resume_owned_process(proc.pid)
    return proc, job, started


def trial(modules, api, subject, image, area, endpoint, sid, client, waits):
    rec, native, fixture, scan = modules
    rust = subject == 'rust'
    area.mkdir()
    media = area / 'empty'
    media.mkdir()
    env = dict(os.environ, TEMP=str(area), TMP=str(area), HTTP_PROXY=endpoint, HTTPS_PROXY=endpoint,
               ALL_PROXY=endpoint, NO_PROXY='localhost,127.0.0.1,::1', DOTNET_CLI_TELEMETRY_OPTOUT='1')
    command = [image]
    with ExitStack() as stack:
        if rust:
            profile = area / 'profile'
            logs = area / 'logs'
            configure(image.with_name(WORKER), profile, media, logs, endpoint, env)
            command.extend(['--profile', profile])
        else:
            api.ensure_no_primary(sid)
            profile = stack.enter_context(native.owned_wpf_profile(
                media, endpoint, *known_folders(native), directory_waits=waits))
            logs = profile / 'engine-logs'
        proc, job, started = launch(stack, api, native, command, area, env)
        windows = fixture.Windows(proc.pid)
        stack.callback(windows.close)

        def visible(state):
            def poll():
                rec.wait_running(proc)
                hwnd = windows.visible()
                return hwnd if state else not hwnd
            return rec.await_value(poll, f'{subject} did not become visible={state}')

        first = visible(True)
        row = dict(pid=proc.pid, initialHwnd=first, startupQpc=[started, api.clock()], requests=[])
        required = {proc.pid: int(proc._handle)}

        def ready():
            rec.wait_running(proc)
            text = ''.join(path.read_text(encoding='utf-8', errors='replace') for path in logs.glob('*.log'))
            if rust:
                if 'Folder monitoring started.' not in text or not (profile / 'active/sync-state.db').is_file():
                    return False
                worker = single_worker(api, job, proc.pid)
                if worker is None:
                    return False
                row['workerPid'] = worker
                return True
            row['reconciliations'] = scan.completion_count(text, 'wpf', media)
            return ('Folder watcher started with 1 source(s).' in text and (profile / 'sync-state.db').is_file()
                    and row['reconciliations'] >= 2)

        row['watcherReady'] = rec.await_value(ready, f'{subject} did not start its synthetic watcher', delay=.05)
        if rust:
            worker = row['workerPid']
            required[worker] = api.open_job_member(job, worker)
            stack.callback(api.close, required[worker])
            reopen = rust_open(native, api, windows, proc.pid, sid, stack)
        else:
            def reopen():
                api.activate_wpf(sid, proc.pid)
        check(all(api.machine(handle) == (0x8664, 0x8664) for handle in required.values()), 'Emulated subject')
        tree = rec.SubjectTree(api, stack, job, required)
        finish = stack.enter_context(client.recording('present', proc.pid, area))
        trace = area / 'present.log'

        def transition(action):
            issued = api.clock()
            if action == 'close':
                hwnd = visible(True)
                windows.close_window(hwnd)
                visible(False)
            else:
                reopen()
                hwnd = visible(True)
            row['requests'].append([action, issued, api.clock(), hwnd])
            return issued

        def wait_interval(seconds):
            deadline = api.clock() + seconds * api.frequency
            while (remaining := deadline - api.clock()) > 0:
                time.sleep(remaining / api.frequency)

        def calibrate():
            tick = transition('reopen')
            wait_interval(.75)
            return [tick, api.clock()]

        spans = {}
        transition('close')
        controls = [calibrate()]
        for name in ('visible', 'hidden'):
            if name == 'hidden':
                transition('close')
            wait_interval(rec.SETTLE_SECONDS)
            spans[name], sample = rec.sample_idle(api, proc, tree, windows, name == 'visible')
            row[name] = dict(span=spans[name], job=[[s['cpu100ns'], {str(pid): size for pid, size in s['workingSetBytes'].items()}]
                                                  for s in sample['jobSamples']])
        controls.append(calibrate())
        for _ in range(rec.SWITCHES):
            for action in ('close', 'reopen'):
                transition(action)
                time.sleep(.1)
        finish()
        row['calibration'] = controls
        row['members'] = {str(pid): record for pid, record in tree.records.items()}
        _, row['presentation'] = rec.present_counts(trace.read_text(errors='replace'), spans, controls, api.frequency)
        row['trace'] = SCANS.pack(trace.read_bytes().decode('ascii'))
        row['traceSha256'] = digest(trace)
        row['metrics'] = evidence(row, subject, api.frequency, rec, True)
        rec.wait_running(proc)
        for pid, handle in required.items():
            api.verify_job_member(job, pid, handle)
        return row


def load_modules():
    sys.path[:0] = [str(QA / name) for name in ('windows-performance', 'windows-desktop', 'windows-inventory', '')]
    import native
    import scan
    import win32
    rec = SimpleNamespace(**runpy.run_path(str(QA / 'windows-performance/run.py')))
    fixture = rec.load_windows_fixture()
    fixture.TITLE = 'Immich Folder Watch'
    return (rec, native, fixture, scan), win32


def check_quiet_console(api, desktop, win32, sid, report, previous):
    """Wait only for the last drained job to disappear from Toolhelp snapshots."""
    started = time.monotonic()
    retry = None
    while True:
        context = desktop.context()
        if not win32.ordinary_console(context, 'Default') or context['session'] != report['console']['session']:
            report['unexpectedConsole'] = context
            raise ValueError('The original ordinary console is no longer unlocked and active')
        subjects = {pid: name.lower() for pid, (_, name) in api.processes().items()
                    if name.lower() in (WPF.lower(), GUI, WORKER)}
        if not subjects:
            api.ensure_no_primary(sid)
            if retry is not None:
                retry['gone'] = True
            return
        if not subjects.items() <= previous.items():
            report['unexpectedSubjects'] = subjects
            raise ValueError('A subject outside the previous job is present')
        if retry is None:
            retry = dict(subjects=subjects, phase=report['phase'], retries=0, gone=False)
            report.setdefault('processWaits', []).append(retry)
        check(time.monotonic() - started < 5, 'The previous job is still visible in the process list')
        retry['retries'] += 1
        time.sleep(.05)


def measure(editor, work, report):
    policy = rules()
    ref = reference()
    modules, win32 = load_modules()
    rec, native = modules[:2]
    desktop, api = win32.Desktop(), native.Win32()
    sid = native.sid()
    report.update(console=desktop.context(), frequency=api.frequency, trials={'wpf': [], 'rust': []})
    previous = {}

    def idle_console():
        known_folders(native)
        check_quiet_console(api, desktop, win32, sid, report, previous)
        previous.clear()

    idle_console()
    wpf, report['installedProduct'] = ref.installed_app()
    receipt = json.loads((HERE / 'etw/observers.json').read_bytes())
    check(receipt['observers'] == {key: dict(row, sources=receipt['observers'][key]['sources'])
                                   for key, row in ref.OBSERVER_INPUTS.items()}, 'Different ETW observer receipt')
    report['reference'] = receipt
    with ExitStack() as stack:
        pins = {wpf: ref.WPF, **{editor.with_name(name): h for name, h in report['sha256'].items()},
                **{HERE / 'etw' / name: row['sha256'] for name, row in ref.OBSERVER_INPUTS.items()}}
        for path, expected in pins.items():
            stack.enter_context(native.pin_path(api, path, False))
            check(digest(path) == expected and rec.pe_machine(path) == 0x8664, 'Different pinned native image')
        report['cleanupWaits'] = []
        area = stack.enter_context(native.owned_directory(api, work, 'ifw-rw02-' + uuid.uuid4().hex,
                                                         directory_waits=report['cleanupWaits'],
                                                         file_waits=report['cleanupWaits']))
        offline = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_STREAM))
        offline.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        offline.bind(('127.0.0.1', 0))
        endpoint = f'http://127.0.0.1:{offline.getsockname()[1]}'
        present = HERE / 'etw/present.exe'
        report['etw'] = dict(present=ref.probe_trace(present, area / 'probe-present', True),
                             files=ref.probe_trace(HERE / 'etw/file-observer.exe', area / 'probe-files', False))
        client = SimpleNamespace(**runpy.run_path(str(HERE / 'etw_client.py')))
        report['controller'] = client.connect()
        def close_client(error_type, error, tb):
            try:
                client.close()
            except Exception as cleanup:
                if error_type is None:
                    raise
                report['controllerCleanupError'] = str(cleanup)[:300]
        stack.push(close_client)
        check(report['controller']['standardSid'] == sid, 'Controller selected another desktop account')
        observer = SimpleNamespace(configure=configure, known_folders=known_folders, launch=launch,
                                   WORKER=WORKER, single_worker=single_worker,
                                   waits=report['cleanupWaits'],
                                   rust_open=rust_open, digest=digest)
        try:
            check(shutil.disk_usage(area).free >= 4 * 1024**3, 'Less than 4 GiB available for inventory ETL')
            reader, report['decoder'] = SCANS.compile_reader(QA, area, digest)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            report['scanUnavailable'] = f'{type(error).__name__}: {error}'[:500]
        else:
            stack.enter_context(native.pin_path(api, reader, False))
            report['workload'] = SCANS.make_tree(area)
            stack.enter_context(native.pin_path(api, area / 'files', True))
        budget = area / 'reference-budget.json'
        for subject, image in (('wpf', wpf), ('rust', editor)):
            rows = report['trials'][subject]
            for number in range(policy.TRIALS):
                idle_console()
                report['phase'] = f'{subject}-{number}-idle'
                rows.append(trial(modules, api, subject, image, area / report['phase'], endpoint, sid, client,
                                  report['cleanupWaits']))
                previous.update({int(pid): item['image'].lower() for pid, item in rows[-1]['members'].items()})
                if 'scanUnavailable' not in report:
                    idle_console()
                    report['phase'] = f'{subject}-{number}-scan'
                    scan = rows[-1]['scan'] = {}
                    try:
                        values = SCANS.capture(observer, modules, api, client, reader, subject, image,
                                               area / report['phase'], endpoint, sid, scan)
                        rows[-1]['metrics'].update(values)
                    except (ValueError, subprocess.TimeoutExpired) as error:
                        if scan.get('phase') not in ('streaming decode', 'qualification') or native.CleanupUnconfirmed.in_chain(error):
                            raise
                        scan['error'] = f'{type(error).__name__}: {error}'[:500]
                    previous[scan['guiPid']] = image.name.lower()
                    if subject == 'rust':
                        previous[scan['inventoryPid']] = WORKER
            if subject == 'wpf':
                report['budget'] = freeze(rows, policy)
                budget.write_bytes(encoded(report['budget']))
                report['budgetSha256'] = digest(budget)
        check(digest(budget) == report['budgetSha256'], 'The fixed budget changed during the Rust trials')
        report.update(comparison(report, policy))
    idle_console()
    report.update(returnedConsole=desktop.context(), cleanupConfirmed=True, phase='complete')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    check(os.name == 'nt' and platform.machine().upper() == 'AMD64' and not ctypes.windll.shell32.IsUserAnAdmin()
          and os.environ.get('COMPUTERNAME', '').upper() == 'IFW-DESKTOP-QA' and os.getlogin().lower() == 'ifw-ui'
          and not os.getenv('GITHUB_ACTIONS') and not os.getenv('RUNNER_ENVIRONMENT')
          and args.editor == work / 'app' / GUI and args.editor.resolve(strict=True) == args.editor
          and args.output == work / 'result-1.json' and not os.path.lexists(args.output),
          'Requires a fresh disposable standard-user console')
    job = json.loads((HERE.parent / 'manifest.json').read_bytes())
    pair = {name: digest(args.editor.with_name(name)) for name in (GUI, WORKER)}
    check(job['mode'] == 'product-budget' and pair == job['packageExecutables']
          and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision'],
          'Unexpected packaged application pair')
    report = dict(sourceRevision=job['sourceRevision'], packageSha256=job['packageSha256'], sha256=pair,
                  standardUser=True, architecture=platform.machine(), cleanupConfirmed=False)
    if (HERE / VISUAL_MARKER).is_file():
        report['diagnostic'] = visual_override(HERE / VISUAL_MARKER)
    try:
        measure(args.editor, work, report)
    except Exception as error:
        report.update(status='error', error=f'{type(error).__name__}: {error}'[:500],
                      notes=[str(note)[:250] for note in getattr(error, '__notes__', ())[:4]],
                      location=[f'{Path(f.filename).name}:{f.lineno}' for f in traceback.extract_tb(error.__traceback__)[-6:]])
        if error.__context__ is not None:
            earlier = error.__context__
            report['priorError'] = f'{type(earlier).__name__}: {earlier}'[:500]
    payload = encoded(report)
    if len(payload) > REPORT_LIMIT:
        report.update(status='error', error=f'{len(payload)} bytes exceed the COM1 evidence limit')
        for rows in report.get('trials', {}).values():
            for row in rows:
                for field in ('ledger', 'requests'):
                    row.get('scan', {}).pop(field, None)
        payload = encoded(report)
    check(len(payload) <= REPORT_LIMIT, 'Diagnostic result exceeds the COM1 evidence limit')
    with args.output.open('xb') as output:
        output.write(payload)


if __name__ == '__main__':
    main()
