"""Run one private Windows desktop phase from its checked, read-only DVD."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import platform
import runpy
import sys
import traceback


DISC = Path(__file__).resolve().parent
SCRIPTS = DISC / 'tools/rust-qa/prototype/shipping-handover/windows'
BUNDLE = runpy.run_path(str(DISC / 'bundle.py'))
POWER = runpy.run_path(str(SCRIPTS / 'powercut_guest.py'))
TRIAL = POWER['TRIAL']
read, digest = BUNDLE['read'], BUNDLE['digest']


def preflight():
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64'
            or os.environ.get('COMPUTERNAME', '').lower() != 'ifw-desktop-qa'
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or ctypes.windll.shell32.IsUserAnAdmin() or os.environ.get('GITHUB_ACTIONS')
            or not os.environ.get('IFW_TEST_BOOT') or not __debug__):
        raise RuntimeError('Expected the disposable standard desktop.')
    state = TRIAL['WINDOWS']['run_ps'](r"""
    $session = (Get-Process -Id $PID).SessionId
    $disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
    @{hasNetworkAdapter=@(Get-NetAdapter -ErrorAction Stop).Count -gt 0
      hypervisor=(Get-CimInstance Win32_ComputerSystem).HypervisorPresent
      architecture=[Environment]::Is64BitProcess
      filesystem=$disk.FileSystem
      label=$disk.VolumeName
      console=($session -gt 0 -and @(Get-Process explorer | Where-Object SessionId -eq $session).Count -gt 0)
      account=[Security.Principal.WindowsIdentity]::GetCurrent().Name} | ConvertTo-Json -Compress
    """)
    assert (not state['hasNetworkAdapter'] and state['hypervisor'] and state['architecture'] and state['console']
            and state['filesystem'] == 'NTFS' and state['label'] == 'IFWDesktop'
            and state['account'].lower() == r'ifw-desktop-qa\ifw-ui')
    return state


def prepare(manifest, native):
    fresh = runpy.run_path(str(SCRIPTS / 'fresh_guided.py'))
    assert not any(path.exists() for path in (TRIAL['SOURCE'], TRIAL['AREA'], fresh['GUIDED']['REGISTRY'],
                                               fresh['GUIDED']['DEFAULT'], fresh['DEST']))
    installed = fresh['msi']('install')
    assert digest(DISC / 'powershell.zip') == fresh['PWSH']
    seed = TRIAL['seed'](installed_worker=DISC / BUNDLE['WORKER'], powershell_zip=DISC / 'powershell.zip')
    POWER['checked_seed'](seed)
    # The WPF window can exit before its last worker. The MSI observer refuses
    # to remove a running installation. Never terminate a process to force it.
    TRIAL['WINDOWS']['run_ps'](r"""
    $deadline = [DateTime]::UtcNow.AddSeconds(35)
    while (@(Get-Process ImmichFolderWatch,immich-folder-watch,immich-folder-watch-worker -ErrorAction SilentlyContinue).Count) {
        if ([DateTime]::UtcNow -gt $deadline) { throw 'The original writer is still running.' }
        Start-Sleep -Milliseconds 250
    }
    'true'
    """)
    removed = fresh['msi']('remove')
    assert not TRIAL['APP'].exists()
    POWER['checked_seed'](seed)
    POWER['emit'](dict(event='seeded', stage=manifest['stage'], revision=manifest['revision'],
                       boot=os.environ['IFW_TEST_BOOT'], manifestSha256=digest(DISC / 'manifest.json'),
                       seedSha256=digest(TRIAL['AREA'] / 'seed.json'), seed=seed, platform=native,
                       msi=dict(install=installed, remove=removed)))


def accepted_trial(context, seed, previous):
    # COM2 belongs to finish.ps1 on this guest. Keep the same wire protocol on COM3.
    spec = importlib.util.spec_from_file_location('accepted_trial', SCRIPTS / 'accepted_guest.py')
    relay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(relay)
    assert relay.PORT.count("'COM2'") == 1
    relay.PORT = relay.PORT.replace("'COM2'", "'COM3'")
    relay.trial(context, seed, previous)


def run():
    native = preflight()
    manifest = read(DISC / 'manifest.json')
    for name, value in manifest['files'].items():
        assert digest(DISC / name) == value
    if manifest['stage'] == 'prepare':
        prepare(manifest, native)
        return
    assert not TRIAL['APP'].exists()
    assert digest(TRIAL['WORKER']) == digest(DISC / BUNDLE['WORKER'])
    assert digest(TRIAL['AREA'] / 'seed.json') == manifest['seedSha256']

    def unpack():
        return BUNDLE['check'](DISC / 'prototype.zip', read(DISC / 'windows-package.json'),
                               manifest['revision'], manifest['packageSha256'], TRIAL['WORKER'].parent)

    POWER['run'](preflight=lambda: native, unpack_package=unpack, accepted_trial=accepted_trial)


if __name__ == '__main__':
    try:
        run()
    except Exception as exc:
        # Keep test keys, configuration values and untrusted command output off COM1.
        failure = dict(event='failure', kind=type(exc).__name__,
                       frames=[[Path(frame.filename).name, frame.lineno, frame.name]
                               for frame in traceback.extract_tb(exc.__traceback__)])
        for frame, _ in traceback.walk_tb(exc.__traceback__):
            if frame.f_code is TRIAL['invoke'].__code__ and frame.f_locals.get('action') == ('describe',):
                result = frame.f_locals.get('result')
                if result is not None and result.returncode:
                    failure['describe'] = BUNDLE['describe_failure'](TRIAL['DEST'], result.stderr)
                    failure['describe']['exit'] = result.returncode
        print(json.dumps(failure), flush=True)
        sys.exit(1)
