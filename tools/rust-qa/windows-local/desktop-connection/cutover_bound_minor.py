"""Run the pinned 3.0.6 MSI with its Rust client in the disposable Windows guest."""
import csv
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
STATE = HERE.parent/'msi-state'
USER = Path('C:/ifw-ui')
CLIENT = 'immich-folder-watch-upgrade.exe'
MSI_SHA = '770409aa34c6364c119dc86fbf08357cd4416ad88b7f75669cfb5d9a342cd62e'
PROBE = runpy.run_path(str(HERE/'cutover_directory_probe.py'))
EVENTS = runpy.run_path(str(HERE/'cutover_events.py'))


def seal(target, volume):
    builder = runpy.run_path(str(HERE/'seal_client.py'))
    assert builder['sha'](target/'prototype.msi') == MSI_SHA
    compiled = HERE/('minor-'+CLIENT)
    receipt = HERE/'minor-client-build.json'
    client = target/CLIENT
    result = builder['seal_client'](compiled, receipt, client, MSI_SHA)
    repeat = target/('repeat-'+CLIENT)
    again = builder['seal_client'](compiled, receipt, repeat, MSI_SHA)
    assert again == result
    (volume/'minor'/CLIENT).write_bytes(client.read_bytes())
    (volume/'minor/client.json').write_text(json.dumps(result, indent=2), encoding='utf-8')


def session():
    value = wintypes.DWORD()
    if not ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(value)):
        raise ctypes.WinError()
    return value.value


def batch():
    # The task is registered for the existing standard test account. All paths
    # are fixed private fixture locations. The ordinary worker receives its own profile.
    if os.environ.get('USERNAME','').lower() != 'ifw-ui':
        raise ValueError('Expected the disposable standard account.')
    sid = next(csv.reader([subprocess.check_output(['whoami','/user','/fo','csv','/nh']).decode('oem').strip()]))[1]
    profile = Path(os.environ['LOCALAPPDATA'])/'immich-folder-watch-imported'
    worker = Path(os.environ['ProgramFiles'])/'Immich Folder Watch Rust Successor/immich-folder-watch-worker.exe'
    (USER/'minor-batch-waiting').touch(exist_ok=False)
    deadline = time.monotonic() + 40
    marker = STATE/'minor-bound-start.ready'
    while not marker.is_file() and time.monotonic() < deadline:
        time.sleep(.005)
    if not marker.is_file():
        raise TimeoutError('The Rust client did not report its reservation.')
    attempt = subprocess.run([worker,'--profile',profile,'scan'],capture_output=True,timeout=20)
    observation = dict(session=session(),sid=sid,profile=str(profile),worker=str(worker),exit=attempt.returncode,
                       error=json.loads(attempt.stderr.splitlines()[-1])['error'] if attempt.returncode else None)
    (USER/'minor-batch-answer.json').write_text(json.dumps(observation),encoding='utf-8')


def batch_task(start):
    powershell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    if start:
        script = "Start-ScheduledTask -TaskName IFWMinorUpdateStandardBatch -ErrorAction Stop"
    else:
        script = "Unregister-ScheduledTask -TaskName IFWMinorUpdateStandardBatch -Confirm:$false -ErrorAction Stop"
    subprocess.run([powershell,'-NoProfile','-NonInteractive','-Command',script],check=True,timeout=30)


def invoke(name, directory, msi, volume, *, overlap=False):
    stage = 'minor-overlap' if overlap else name
    baseline = max((event['recordId'] for event in EVENTS['records'](EVENTS['installer_xml']())), default=0)
    args = [msi.parent/CLIENT, *(['--rollback-trial'] if name == 'minor-rollback' else []), msi]
    lines = []
    observed = None
    with subprocess.Popen(args, cwd=STATE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        for record in proc.stdout:
            line = record.decode('utf-8',errors='replace').rstrip()
            lines.append(line)
            if line.startswith('Reserved the registered Rust installation:'):
                assert line.split(': ',1)[1] == str(directory)
                observed = PROBE['worker_directory_open'](directory)
                if overlap:
                    (STATE/'minor-bound-start.ready').touch(exist_ok=False)
        status = proc.wait(timeout=60)
    if overlap:
        (STATE/'minor-bound-ended.ready').touch(exist_ok=False)
    receipt = dict(stage=stage,installerClientExit=status,output=lines,workerDirectoryError=observed,
                   previousEvent=baseline)
    (volume/(stage+'-client.json')).write_text(json.dumps(receipt,indent=2), encoding='utf-8')
    (volume/(stage+'-events.xml')).write_bytes(EVENTS['installer_xml']())
    assert observed == (None if name == 'minor-active' else 32), receipt
    return status


def overlap(directory, msi, volume, wait):
    record = dict(completed=False)
    try:
        missing = HERE.parent/'minor-batch-unavailable.txt'
        if missing.is_file():
            record['error'] = 'Batch task registration HRESULT '+missing.read_text()
            return
        batch_task(True)
        wait(USER/'minor-batch-waiting', timeout=30)
        status = invoke('minor-rollback',directory,msi,volume,overlap=True)
        record['clientExit'] = status
        wait(USER/'minor-batch-answer.json',timeout=30)
        wait(USER/'minor-editor-closed',timeout=45)
        record['completed'] = status == 1603
    except (OSError, TimeoutError, subprocess.SubprocessError) as error:
        record['error'] = str(error)
    finally:
        if not (HERE.parent/'minor-batch-unavailable.txt').is_file():
            try:
                batch_task(False)
            except subprocess.SubprocessError as error:
                record['cleanupError'] = str(error)
        data = json.dumps(record, indent=2)
        (STATE/'minor-bound-observation.json').write_text(data,encoding='utf-8')
        (volume/'minor-bound-observation.json').write_text(data,encoding='utf-8')


if __name__ == '__main__':
    batch()
