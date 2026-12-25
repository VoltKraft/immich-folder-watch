"""Observe queue admissions in the installed WPF desktop using its ordinary daily log."""
from contextlib import contextmanager
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE if (HERE / 'upload_queue_order.py').is_file() else HERE.parents[1]))
import upload_queue_order as fixture
import windows_guest

APP = Path(r'C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe')
PROVISION = Path(r'C:\Program Files\IFW-Handover-QA\installed.json')
SEED_SHA = '358b2cfa535c7e5d716782667771bbd42e81b2227ecdb5abaea1fbafd6510f6a'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def created(process):
    times = ctypes.WinDLL('kernel32', use_last_error=True).GetProcessTimes
    times.argtypes = [wintypes.HANDLE, *([ctypes.POINTER(wintypes.FILETIME)] * 4)]
    stamps = [wintypes.FILETIME() for _ in range(4)]
    if not times(int(process._handle), *(ctypes.byref(stamp) for stamp in stamps)):
        raise ctypes.WinError(ctypes.get_last_error())
    return stamps[0].dwHighDateTime << 32 | stamps[0].dwLowDateTime


def trial(worker, area, seed, order, *, record_runtime_exit=False, report_session=None):
    state = windows_guest.preflight()
    local = Path(os.environ['LOCALAPPDATA'])
    live = local / 'Immich Folder Watch'
    assert live == Path(r'C:\Users\ifw-test\AppData\Local\Immich Folder Watch')
    donor = local / 'IFW-QA/portable-import-test'
    pwsh = donor / 'powershell/pwsh.exe'
    quit_script = donor / 'tools/rust-qa/prototype/shipping-handover/windows/quit.ps1'
    installation = json.loads(PROVISION.read_bytes())
    assert installation['installExit'] == 0 and installation['msiSha256'] == '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
    assert installation['exeSha256'] == digest(APP) == 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
    assert pwsh.is_file() and digest(quit_script) == digest(HERE / 'quit.ps1')
    assert digest(seed) == SEED_SHA
    baseline = json.loads(seed.read_bytes())['result']['result']['files']

    def fingerprint():
        return {p.name: [p.stat().st_ino, digest(p)] for p in live.iterdir()
                if p.name == 'config.yaml' or p.name.startswith('sync-state.db')}

    assert fingerprint() == baseline
    native = windows_guest.run_ps('''
        @{sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;
          wpf=@(Get-Process ImmichFolderWatch -ErrorAction SilentlyContinue).Count} | ConvertTo-Json -Compress
    ''')
    assert native['sid'] == installation['sid'] and native['wpf'] == 0
    area.mkdir()
    home, logs = area / 'queue', area / 'logs'
    home.mkdir()
    logs.mkdir()
    sessions = []

    @contextmanager
    def launch(profile, database, env):
        assert database == live / 'sync-state.db'
        if not sessions:
            draft = fixture.shared.call(worker, profile, 'describe')
            draft['logging'] = dict(draft['logging'], target='file', logDirectory=str(logs), level='Information')
            fixture.shared.call(worker, profile, 'save', draft)
            shutil.copyfile(profile / 'active/config.yaml', live / 'config.yaml')
        # A previous session may have appended to today's same daily file.
        offsets = {p: p.stat().st_size for p in logs.glob('immich-folder-watch-*.log')}
        process = subprocess.Popen([APP], cwd=APP.parent, env=env)
        try:
            birth = created(process)
        except BaseException:
            process.terminate()
            process.wait(timeout=10)
            raise
        def lines():
            return [line for p in sorted(logs.glob('immich-folder-watch-*.log'))
                    for line in p.read_bytes()[offsets.get(p, 0):].decode('utf-8-sig', 'replace').splitlines()]
        def observe():
            assert process.poll() is None, (process.returncode, lines()[-5:])
            return lines()
        try:
            yield observe
            mappings, clocks = fixture.state(database)
            before_quit = dict(pid=process.pid, created=birth, committedMappings=mappings, accountClock=clocks,
                               queueLog=[s for s in lines() if 'Queued file ' in s or 'Upload succeeded for' in s])
            if report_session:
                report_session(f'{len(sessions) + 1}-before-quit', before_quit)
        finally:
            receipt = area / f'quit-{len(sessions)}.json'
            reports = {}
            try:
                # The installed handover lets the finished transfer settle before selecting Quit.
                time.sleep(6)
                close = subprocess.run([pwsh, '-NoProfile', '-NonInteractive', '-STA', '-ExecutionPolicy', 'RemoteSigned',
                                        '-File', quit_script, '-ProcessId', str(process.pid), '-Created', str(birth),
                                        '-Evidence', receipt], capture_output=True, timeout=50)
                if close.returncode:
                    raise RuntimeError(close.stderr.decode('utf-8', 'replace')[-1600:])
                code = process.wait(timeout=35)
                if code:
                    reports = windows_guest.run_ps('''
                        $events = @(Get-WinEvent -FilterHashtable @{LogName='Application';StartTime=(Get-Date).AddMinutes(-2)} -ErrorAction SilentlyContinue |
                            Where-Object {$_.ProviderName -in '.NET Runtime','Application Error' -and $_.Message -match 'ImmichFolderWatch.exe'} |
                            Select-Object -First 2 | ForEach-Object {$_.Message})
                        @{events=$events} | ConvertTo-Json -Compress
                    ''')
                    matching = any('ImmichFolderWatch.exe' in text and '0xc0000006' in text.lower()
                                   and f'0x{process.pid:x}' in text.lower() for text in reports['events'])
                    if not record_runtime_exit or code != 0xc0000006 or not matching:
                        raise RuntimeError(f'Installed WPF Quit returned {code:#x}. {reports} Last log entries: {lines()[-4:]}')
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
            quit = json.loads(receipt.read_bytes())
            assert quit['created'] == birth and quit['pid'] == process.pid
            rows, clocks = fixture.state(database)
            session = dict(quit=quit, exitCode=code, windowsEvents=reports.get('events', []),
                           queueLog=[s for s in lines() if 'Queued file ' in s or 'Upload succeeded for' in s],
                           committedMappings=rows, accountClock=clocks)
            sessions.append(session)
            if report_session:
                report_session(len(sessions), session)

    parked = local / 'IFW-QA' / ('wpf-queue-seed-' + order)
    if parked.exists():
        raise FileExistsError(parked)
    live.rename(parked)
    try:
        live.mkdir()
        observed = fixture.trial(worker, home, order, shipping=True, start=launch,
                                 shipping_database=live / 'sync-state.db')
    finally:
        if live.exists():
            live.rename(area / 'observed-wpf-profile')
        parked.rename(live)
    assert fingerprint() == baseline and len(sessions) == 2 and sessions[0]['quit']['created'] < sessions[1]['quit']['created']
    return dict(observed=observed, sessions=sessions, installed=installation,
                seedRestored=True, platform=state)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('seed', type=Path, help='Original synthetic WPF seed receipt')
    parser.add_argument('--record-runtime-exit', action='store_true',
                        help='Record WPF exit 0xc0000006 and its matching Windows event, then compare the reopened profile')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='wpf-queue-order-') as name:
        results = {order: trial(args.worker.resolve(strict=True), Path(name) / order,
                                args.seed.resolve(strict=True), order,
                                record_runtime_exit=args.record_runtime_exit) for order in fixture.ORDERS}
    print(json.dumps(results, indent=2))
