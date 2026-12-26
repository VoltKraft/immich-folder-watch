"""Install two authenticated private packages on the disposable SYSTEM test disk."""
import csv
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import threading
import traceback
import winreg


if not __debug__:
    raise RuntimeError('The cutover observer requires Python assertions.')


HERE = Path(__file__).resolve().parent
S = runpy.run_path(str(HERE/'msi_support.py'))
EVENTS = runpy.run_path(str(HERE/'cutover_events.py'))
STATE = HERE.parent/'msi-state'
BIN = Path(os.environ['ProgramFiles'])
WPF = BIN/'Immich Folder Watch/bin/ImmichFolderWatch.exe'
SUCCESSOR = BIN/'Immich Folder Watch Rust Successor'
OLD_CODE = '{50554B02-DB63-4388-A959-8F0B25856F5A}'
NEW_CODE = '{49CDD0D7-6CB8-57BF-9755-A302B1363355}'
WPF_SHA = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
SYSTEM = Path(os.environ['SystemRoot'])/'System32'
CLIENT = 'immich-folder-watch-upgrade.exe'
MSI = ctypes.WinDLL('msi')
MSI.MsiQueryProductStateW.argtypes = [wintypes.LPCWSTR]
MSI.MsiQueryProductStateW.restype = ctypes.c_int
MSI.MsiGetComponentPathExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                       wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
MSI.MsiGetComponentPathExW.restype = ctypes.c_int
WPF_COMPONENT = '{60DA48D0-8717-5313-82A1-051AF3056A20}'
WORKER_COMPONENT = '{F052FE0B-7DAC-59E6-994A-150688FA69DE}'


def states():
    return [MSI.MsiQueryProductStateW(code) for code in (OLD_CODE,NEW_CODE)]


def trial_checks(build, installed):
    """Recheck the system CRT, advertised shortcut, machine key path and shared event provider."""
    runtime = S['observe_ucrt']()
    assert runtime == json.loads((STATE/'runtime.json').read_bytes())
    assert not (SUCCESSOR/'vcruntime140.dll').exists()
    link = Path(os.environ['ProgramData'])/'Microsoft/Windows/Start Menu/Programs'/f'{SUCCESSOR.name}.lnk'
    assert link.is_file() == installed
    events = runpy.run_path(str(HERE/'prototype_msi_events.py'))
    resource = Path(os.environ['CommonProgramFiles'])/'Immich Folder Watch'/events['DLL']
    product = dict(productCode=NEW_CODE, eventMessages=build['eventMessages']) if installed else None
    provider = S['event_provider'](events, resource, product)
    assert events['clients'](WORKER_COMPONENT) == ([NEW_CODE] if installed else [])
    worker = None
    if installed:
        size = wintypes.DWORD(32768)
        path = ctypes.create_unicode_buffer(size.value)
        status = MSI.MsiGetComponentPathExW(NEW_CODE, WORKER_COMPONENT, None, 4, path, ctypes.byref(size))
        assert status == 3 and Path(path.value) == SUCCESSOR/'immich-folder-watch-worker.exe'
        worker = path.value
        assert S['sha'](Path(worker)) == build['files']['immich-folder-watch-worker.exe']
        key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall' + '\\' + NEW_CODE
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as handle:
            assert winreg.QueryValueEx(handle, 'DisplayName')[0] == 'Immich Folder Watch Rust Successor Trial (x64)'
            assert winreg.QueryValueEx(handle, 'DisplayVersion')[0] == '3.0.5'
    else:
        assert not SUCCESSOR.exists()
    return dict(systemUcrtSha256=runtime['dllSha256'], shortcutPresent=installed,
                eventProvider=provider, workerPath=worker)


def image():
    chars = wintypes.DWORD(32768)
    registered = ctypes.create_unicode_buffer(chars.value)
    status = MSI.MsiGetComponentPathExW(OLD_CODE, WPF_COMPONENT, None, 4, registered, ctypes.byref(chars))
    assert status == 3 and Path(registered.value) == WPF, (status, registered.value)
    stat = WPF.stat()
    digest = S['sha'](WPF)
    assert stat.st_ino and digest == WPF_SHA
    return dict(path=str(WPF), component=WPF_COMPONENT, registeredPath=registered.value,
                volume=stat.st_dev, fileId=stat.st_ino, sha256=digest)


def installer_logs():
    windows = Path(os.environ['SystemRoot'])
    directories = {Path(os.environ['TEMP']), Path(os.environ['TMP']), windows/'Temp',
                   windows/'System32/config/systemprofile/AppData/Local/Temp'}
    timestamps = {}
    for directory in directories:
        for path in directory.glob('MSI*.log'):
            stat = path.stat()
            timestamps[path] = (stat.st_size, stat.st_mtime_ns)
    return timestamps


def rollback_trial(client, msi, volume):
    # This SYSTEM task runs only in the blank disposable guest. Enable Windows
    # Installer's own verbose log for this call and restore its previous setting.
    key_path = r'SOFTWARE\Policies\Microsoft\Windows\Installer'
    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
        try:
            previous = winreg.QueryValueEx(key, 'Logging')
        except FileNotFoundError:
            previous = None
        before = installer_logs()
        event_baseline = max((x['recordId'] for x in EVENTS['records'](EVENTS['installer_xml']())), default=0)
        winreg.SetValueEx(key, 'Logging', 0, winreg.REG_SZ, 'voicewarmupx')
        try:
            result = invoke_client(client, msi, rollback=True)
        finally:
            if previous is None:
                winreg.DeleteValue(key, 'Logging')
            else:
                winreg.SetValueEx(key, 'Logging', 0, previous[1], previous[0])
    observations = []
    raw_events = EVENTS['installer_xml']()
    (volume/'rollback-events.xml').write_bytes(raw_events)
    result['eventBaseline'] = event_baseline
    result['rollbackEvents'] = EVENTS['rollback_events'](raw_events, event_baseline)
    result['verboseLog'] = False
    for path, stamp in installer_logs().items():
        if before.get(path) == stamp:
            continue
        raw = path.read_bytes()
        encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'mbcs'
        log = raw.decode(encoding, errors='replace')
        removal = log.find('RemoveExistingProducts. Return value 1.')
        executed = log.find('InstallExecute. Return value 1.', removal + 1)
        failure = log.find('Requested private successor rollback after InstallExecute.', executed + 1)
        if 0 <= removal < executed < failure:
            (volume/'rollback.log').write_bytes(raw)
            result['verboseLog'] = True
            break
        observations.append(dict(file=path.name, removal=removal, execute=executed, failure=failure))
        if NEW_CODE.casefold() in log.casefold():
            (volume/'rollback-unconfirmed.log').write_bytes(raw)
    if result['verboseLog'] or result['rollbackEvents']:
        result['rollbackAction'] = 'TrialFailure after InstallExecute'
        return result
    raise RuntimeError(f'The rollback action was absent from the native installer logs: {result}, {observations}')


def check_image_sharing():
    # An ordinary read asks for all sharing, so a successful short observation
    # cannot prevent InstallRemove or replacement. Never execute a late WPF process.
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = [wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,
                          wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    open_file.restype = wintypes.HANDLE
    handle = open_file(str(WPF),0x80000000,7,None,3,0,None)
    if handle != ctypes.c_void_p(-1).value:
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle(handle)
        return 0
    return ctypes.get_last_error()


def invoke_client(client, msi, *, rollback=False):
    args = [client, *(['--rollback-trial'] if rollback else []), msi]
    log = []
    observed = None
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=STATE) as process:
        def watch():
            nonlocal observed
            for record in process.stdout:
                line = record.decode('utf-8', errors='replace').rstrip()
                log.append(line)
                if observed is None and line.startswith('Held WPF component:'):
                    observed = check_image_sharing()
        reader = threading.Thread(target=watch)
        reader.start()
        try:
            status = process.wait(timeout=300)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            reader.join(timeout=10)
        if reader.is_alive():
            raise TimeoutError('Native installer log did not close.')
    return dict(exitCode=status, output=log, sharingViolation=observed==32, readOpenError=observed)


def msiexec(msi, log):
    command = [SYSTEM/'msiexec.exe','/i',msi,'/qn','/norestart','/l*v',log]
    return subprocess.run(command, cwd=STATE, timeout=360).returncode


def return_to_shipping(released, build, volume, *, rust=False):
    S['wait_file'](Path('C:/ifw-ui/msi-downgrade.request'))
    assert states() == [-1, 5] and not WPF.exists()
    downgrade_log = STATE/'downgrade.log'
    code = msiexec(released, downgrade_log)
    shutil.copyfile(downgrade_log, volume/downgrade_log.name)
    raw = downgrade_log.read_bytes()
    log = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'mbcs', errors='replace')
    matches = [line for line in log.splitlines() if 'WIX_DOWNGRADE_DETECTED' in line and NEW_CODE in line.upper()]
    installed = {f.name:S['sha'](f) for f in SUCCESSOR.iterdir() if f.is_file()}
    assert code == 1603 and matches and states() == [-1, 5] and not WPF.exists() and installed == build['files']
    S['protected_result']('downgrade', dict(actorSid='S-1-5-18', stage='downgrade', exitCode=code,
                          detected=matches, productStates=states(), oldFilePresent=False, files=installed,
                          **(trial_checks(build, True) if rust else {})), volume)
    if (HERE/'minor.zip').is_file():
        runpy.run_path(str(HERE/'cutover_minor_system.py'))['update'](HERE, STATE, volume, SUCCESSOR, build, S)
    S['wait_file'](Path('C:/ifw-ui/msi-return.request'))
    removal = STATE/'successor-uninstall.log'
    code = subprocess.run([SYSTEM/'msiexec.exe','/x',NEW_CODE,'/qn','/norestart','/l*v',removal],
                          cwd=STATE, timeout=300).returncode
    shutil.copyfile(removal, volume/removal.name)
    after_removal = states()
    assert code == 0 and after_removal == [-1, -1] and not SUCCESSOR.exists()
    if rust:
        trial_checks(build, False)
    reinstall = STATE/'shipping-return.log'
    code = msiexec(released, reinstall)
    shutil.copyfile(reinstall, volume/reinstall.name)
    assert code == 0 and states() == [5, -1]
    S['protected_result']('return', dict(actorSid='S-1-5-18', stage='return', exitCode=code,
                          afterRemoval=after_removal, productStates=states(), image=image(),
                          releaseSha256=S['sha'](released), **(trial_checks(build, False) if rust else {})), volume)


def run(volume):
    rust = (HERE/'successor.msi').is_file()
    if rust:
        if not (HERE/'installed-profile').is_file() or any(
                (HERE/name).exists() for name in ('minor.zip', 'wix.nupkg', 'util.nupkg')):
            raise ValueError('Use the Rust-built WPF rehearsal alone.')
        S['wait_file'](Path('C:/ifw-ui/msi-install.request'))
        S['protected_result']('runtime', S['observe_ucrt'](), volume)
    else:
        runtime = HERE.parent/'vc-runtime.json'
        S['wait_file'](runtime)
        assert json.loads(runtime.read_bytes())['signature']=='Valid'
        shutil.copyfile(runtime,volume/'runtime.json')
    assert states()==[-1,-1] and not WPF.exists() and not SUCCESSOR.exists()
    released = HERE/'release.msi'
    assert S['sha'](released)=='419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
    log = STATE/'shipping-install.log'
    code = msiexec(released,log)
    shutil.copyfile(log,volume/log.name)
    assert code==0 and states()==[5,-1]
    initial = image()
    # Do not let the standard account select any inputs for the privileged builder.
    candidate = STATE/'candidate'
    (volume/'candidate').mkdir()
    log = STATE/'compile.log'
    try:
        if rust:
            log.write_text('Binding the prebuilt private successor twice on Windows.\n', encoding='ascii')
            runpy.run_path(str(HERE/'seal_client.py'))['bind_successor'](HERE, candidate)
        elif (HERE/'minor.zip').is_file():
            candidate.mkdir()
            for name in ('prototype.msi',CLIENT,'build.json','wix-1.log','wix-2.log'):
                shutil.copyfile(HERE/('prior-'+name), candidate/name)
            log.write_text('Using the archived 3.0.5 MSI and its original build receipt.\n', encoding='ascii')
            runpy.run_path(str(HERE/'cutover_minor_system.py'))['build_target'](HERE, STATE, volume)
        else:
            args = [sys.executable,'-X','utf8','-IB',HERE/'build.py',HERE/'new.zip',HERE/'wix.nupkg',
                    HERE/'util.nupkg',candidate,'--shipping-successor','--client',HERE/CLIENT,
                    '--compiler-receipt',HERE/'client-build.json']
            with log.open('wb') as stream:
                subprocess.run(args,cwd=STATE,stdout=stream,stderr=subprocess.STDOUT,timeout=850,check=True)
    finally:
        shutil.copyfile(log,volume/log.name)
        exports = ('prototype.msi', CLIENT, 'build.json')
        for name in (exports if rust else exports + ('wix-1.log', 'wix-2.log')):
            if (candidate/name).is_file():
                shutil.copyfile(candidate/name,volume/'candidate'/name)
    build = json.loads((candidate/'build.json').read_bytes())
    msi = candidate/'prototype.msi'
    client = candidate/CLIENT
    assert build['sha256']==build['repeatedSha256']==S['sha'](msi)
    direct_log = STATE/'direct.log'
    direct = msiexec(msi,direct_log)
    shutil.copyfile(direct_log, volume/direct_log.name)
    assert direct==1603 and states()==[5,-1] and image()==initial
    S['protected_result']('install',dict(actorSid='S-1-5-18', stage='install', exitCode=0, oldImage=initial,releaseSha256=S['sha'](released),
                                         productStates=states(),directExitCode=direct,
                                         candidateSha256=build['sha256'],clientSha256=S['sha'](client),
                                         **(trial_checks(build, False) if rust else {})),volume)
    for name in ('mismatch','active','rollback','commit'):
        S['wait_file'](Path('C:/ifw-ui')/('msi-'+name+'.request'))
        assert states()==[5,-1] and image()==initial
        if name == 'rollback':
            result = rollback_trial(client, msi, volume)
        else:
            result = invoke_client(client, released if name == 'mismatch' else msi)
        result.update(actorSid='S-1-5-18', stage=name, before=initial, productStates=states(),oldFilePresent=WPF.is_file())
        if name in ('mismatch','active'):
            assert result['exitCode']==1 and not result['sharingViolation'] and states()==[5,-1], result
            assert not any('Installing guarded MSI:' in line for line in result['output']), result
            assert image()==initial
        elif name=='rollback':
            result['after']=image()
            assert result['exitCode']==1603 and result['sharingViolation'] and result['after']==initial, result
            assert states()==[5,-1] and not SUCCESSOR.exists()
        else:
            assert result['exitCode']==0 and result['sharingViolation'] and not WPF.exists() and states()==[-1,5], result
            result['files']={p.name:S['sha'](p) for p in SUCCESSOR.iterdir() if p.is_file()}
            assert result['files']==build['files']
        if rust:
            result.update(trial_checks(build, name == 'commit'))
        S['protected_result'](name,result,volume)
    if (HERE/'installed-profile').is_file():
        return_to_shipping(released, build, volume, rust=rust)


def main():
    sid = next(csv.reader([subprocess.check_output([SYSTEM/'whoami.exe','/user','/fo','csv','/nh']).decode('oem').strip()]))[1]
    if (sid!='S-1-5-18' or os.environ.get('COMPUTERNAME')!='IFW-DESKTOP-QA'
            or HERE!=Path('C:/ifw-runtime/prototype-msi') or not (STATE/'started.json').is_file()):
        raise RuntimeError('The disposable desktop provisioning identity is required.')
    volume=S['evidence_disk']()
    shutil.copyfile(STATE/'started.json',volume/'started.json')
    try:
        run(volume)
    except Exception:
        (STATE/'error.txt').write_text(traceback.format_exc(),encoding='utf-8')
        shutil.copyfile(STATE/'error.txt',volume/'error.txt')
        raise


if __name__=='__main__':
    main()
