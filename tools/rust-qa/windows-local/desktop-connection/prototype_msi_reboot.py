"""Opt-in SYSTEM trial. Test an unmodified private upgrade with a read-held revision file."""
from contextlib import contextmanager
import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time

if not __debug__:
    raise RuntimeError('The reboot observer requires assertions.')

OLD = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
NEW = '239ac522b75e520faef213caf4c8eb60f67006d4'
RUST_2930 = '55eead6822509b025979cf925052a50540d51928'
# Only these two directed upgrades may request a reboot. Both the SYSTEM
# task and the host also authenticate the complete media with candidate_msi_pair.
PREDECESSORS = {NEW: OLD, RUST_2930: NEW}
INSTALLERS = {
    OLD: ('0.2.2526', 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff'),
    NEW: ('0.2.2862', '34c296b611f10e4cd5551d2b04776bc1ab99b871397ab57d5f800da540f0e41a'),
    RUST_2930: ('0.2.2930', '822b32190f066393737042d21202a3510afa72ab3b15262a9cccc8fbbef755c2'),
}
FAMILY = '5cc2816a-e16b-505c-9063-12526abf607f'
REVISION = 'REVISION.txt'
SYSTEM = 'S-1-5-18'


def require_pair(builds):
    """Call only after verification of the full MSI and receipt hashes."""
    old, new = builds['old']['revision'], builds['new']['revision']
    if new not in PREDECESSORS or old != PREDECESSORS[new]:
        raise ValueError('The reboot trial requires 2526 to 2862 or 2862 to 2930.')
    for row in (builds['old'], builds['new']):
        if ((row['version'], row.get('sha256')) != INSTALLERS[row['revision']] or row['upgradeCode'] != FAMILY
                or row.get('applicationTarget') != 'x86_64-pc-windows-gnullvm'):
            raise ValueError('Expected the pinned system UCRT installer.')
    if any(builds['old'][k] == builds['new'][k] for k in ('productCode', 'packageCode')):
        raise ValueError('The upgrade identities must differ.')
    if builds['old']['files'][REVISION] == builds['new']['files'][REVISION]:
        raise ValueError('The revision marker must change.')


def boot_id(system):
    query = '(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToFileTimeUtc()'
    return int(subprocess.check_output([system/'WindowsPowerShell/v1.0/powershell.exe',
                                       '-NoProfile', '-NonInteractive', '-Command', query], timeout=30))


def pending(root, resource):
    """Read only installer-scoped delayed operations. Keep unrelated paths out of evidence."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager') as key:
        try:
            values, kind = winreg.QueryValueEx(key, 'PendingFileRenameOperations')
        except FileNotFoundError:
            return []
    assert kind == winreg.REG_MULTI_SZ
    return [p for p in values if str(root).casefold() + '\\' in p.casefold()
            or p.casefold().endswith(str(resource).casefold())]


def quiet(system):
    raw = subprocess.check_output([system/'tasklist.exe', '/nh', '/fo', 'csv'], timeout=20)
    images = {row[0].lower() for row in csv.reader(raw.decode('oem').splitlines()) if row}
    assert images.isdisjoint({'immich-folder-watch-worker.exe', 'immich-folder-watch.exe',
                              'start-immich-folder-watch.exe'})


@contextmanager
def hold_revision(root, digest):
    """Keep only GENERIC_READ, FILE_SHARE_READ and OPEN_EXISTING on the old plain text file."""
    import msvcrt
    from ctypes import wintypes as w
    path = root/REVISION
    assert path.is_file() and not path.is_symlink() and not root.is_junction()
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    create.restype = w.HANDLE
    handle = create(str(path), 0x80000000, 1, None, 3, 0x00200000, None)
    if handle == w.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except Exception:
        kernel.CloseHandle(w.HANDLE(handle))
        raise
    with os.fdopen(fd, 'rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == digest
        assert os.path.samestat(os.fstat(stream.fileno()), path.stat())
        yield dict(name=REVISION, sha256=digest, access='read', share='read')


def transaction(events, baseline, source):
    """Wait briefly for the concluding MsiInstaller event for this specific MSI."""
    def ids(code):
        return [r['recordId'] for r in rows if r['code'] == code and r['data']
                and r['data'][0].casefold() == str(source).casefold()]
    until = time.monotonic() + 8
    while True:
        rows = [r for r in events['records'](events['installer_xml']()) if r['recordId'] > baseline]
        if ids(1042) or time.monotonic() >= until:
            break
        time.sleep(0.25)
    return dict(baseline=baseline, starts=ids(1040), ends=ids(1042),
                inUse=[r['recordId'] for r in rows if r['code'] == 1025])


def require_restart(row):
    """A successful installation or mere queued rename does not justify a reboot."""
    assert row['stage'] == 'upgrade' and row['actorSid'] == SYSTEM and row['exitCode'] == 3010
    assert row['before'].keys() == {'old'} and row['after'].keys() == {'new'}
    assert not row['pendingBefore'] and row['boot'] > 0
    events = row['events']
    start, = events['starts']
    end, = events['ends']
    assert 0 < events['baseline'] < start < end


def install(api, volume, stage, build):
    source = api['STATE']/('old' if stage == 'install' else 'new')/'prototype.msi'
    assert api['sha'](source) == build['sha256']
    log = api['STATE']/(stage+'.log')
    op = '/x' if stage == 'uninstall' else '/i'
    command = [api['SYSTEM']/'msiexec.exe', op, source, '/qn', '/norestart', '/l*v', log]
    status = subprocess.run(command, cwd=api['STATE'], timeout=240)
    shutil.copyfile(log, volume/log.name)
    return dict(exitCode=status.returncode, logSha256=api['sha'](log))


def exercise(api, volume, facts, events, resource, boot, runtime):
    root, state, ui = api['BIN'], api['STATE'], api['UI']
    assert not api['products']() and not root.exists() and not api['LINK'].exists()
    assert not pending(root, resource) and not (ui/'msi-reboot-ready').exists()
    api['event_provider'](events, resource, None)
    ad = api['advertising_script'](facts['new'])
    assert not api['products']() and not root.exists() and not api['LINK'].exists()
    result = install(api, volume, 'install', facts['old'])
    assert result['exitCode'] == 0 and api['products']().keys() == {'old'}
    api['protected_result']('install', dict(**result, stage='install', actorSid=SYSTEM, boot=boot,
                            advertisement=ad, after=api['products'](), msiSha256=facts['old']['sha256'],
                            files=api['verify_files'](facts['old']), systemUcrtSha256=runtime['dllSha256'],
                            eventProvider=api['event_provider'](events, resource, facts['old'])), volume)
    api['wait_file'](ui/'msi-upgrade.request')
    quiet(api['SYSTEM'])
    api['verify_files'](facts['old'])
    before = api['products']()
    queued = pending(root, resource)
    assert before.keys() == {'old'} and not queued and api['observe_ucrt']() == runtime
    log = runpy.run_path(str(api['HERE']/'cutover_events.py'))
    baseline = max(r['recordId'] for r in log['records'](log['installer_xml']()))
    with hold_revision(root, facts['old']['files'][REVISION]) as held:
        result = install(api, volume, 'upgrade', facts['new'])
    marker = root/REVISION
    row = dict(**result, stage='upgrade', actorSid=SYSTEM, boot=boot, msiSha256=facts['new']['sha256'],
               before=before, after=api['products'](), held=held, pendingBefore=queued,
               pendingAfter=pending(root, resource), systemUcrtSha256=runtime['dllSha256'],
               revisionAfter=api['sha'](marker) if marker.is_file() else None,
               events=transaction(log, baseline, state/'new/prototype.msi'))
    api['protected_result']('upgrade', row, volume)
    restart_if_required(api, row, runtime)


def restart_if_required(api, row, runtime):
    """Only the disposable SYSTEM task may request one reboot after COM1 delivery."""
    if row['exitCode'] != 3010:
        return
    require_restart(row)
    marker = api['UI']/'msi-reboot-ready'
    api['wait_file'](marker, timeout=180)
    assert marker.is_file() and not marker.is_symlink() and marker.stat().st_size == 0
    # The standard user's COM1 sender has finished. Give the desktop task time to close.
    time.sleep(5)
    quiet(api['SYSTEM'])
    assert api['observe_ucrt']() == runtime and api['products']() == row['after']
    subprocess.run([api['SYSTEM']/'shutdown.exe', '/r', '/t', '0'], check=True, timeout=20)


def resume_trial(api, volume, facts, events, resource, boot, runtime):
    """Recheck the installed product before the first post-restart shortcut launch."""
    state = api['STATE']
    prior = json.loads((state/'upgrade.json').read_bytes())
    require_restart(prior)
    assert boot > prior['boot'] and prior['after'] == api['products']()
    assert prior['msiSha256'] == facts['new']['sha256']
    assert runtime == json.loads((state/'runtime.json').read_bytes())
    assert not pending(api['BIN'], resource)
    quiet(api['SYSTEM'])
    row = dict(stage='resume', actorSid=SYSTEM, boot=boot, after=api['products'](), pending=[],
               systemUcrtSha256=runtime['dllSha256'], files=api['verify_files'](facts['new']),
               installedCheck=api['installed_check'](facts['new']),
               eventProvider=api['event_provider'](events, resource, facts['new']))
    api['protected_result']('resume', row, volume)
    api['wait_file'](api['UI']/'msi-uninstall.request')
    quiet(api['SYSTEM'])
    api['verify_files'](facts['new'])
    result = install(api, volume, 'uninstall', facts['new'])
    assert not result['exitCode'] and not api['products']() and not api['LINK'].exists()
    assert not api['BIN'].exists() and not pending(api['BIN'], resource) and api['observe_ucrt']() == runtime
    api['protected_result']('uninstall', dict(**result, stage='uninstall', actorSid=SYSTEM, boot=boot,
                            msiSha256=facts['new']['sha256'], after={}, files={}, pending=[],
                            systemUcrtSha256=runtime['dllSha256'],
                            eventProvider=api['event_provider'](events, resource, None)), volume)


def run(api, volume, *, resume):
    """Enter from the protected x64 launcher on each of the two logons."""
    here = api['HERE']
    pair = runpy.run_path(str(here/'candidate_msi_pair.py'))
    facts = pair['verify_pair'](here)
    require_pair(facts)
    for key, build in facts.items():
        api['CODES'][key] = build['productCode']
        api['VERSIONS'][key] = build['version']
    boot = boot_id(api['SYSTEM'])
    events = runpy.run_path(str(here/'prototype_msi_events.py'))
    resource = Path(os.environ['CommonProgramFiles'])/'Immich Folder Watch'/events['DLL']
    if not resume:
        api['wait_file'](api['UI']/'msi-install.request')
        for key in facts:
            api['build_generation'](key, volume, True, prebuilt=True)
    assert pair['verify_pair'](api['STATE'], exported=True) == facts
    runtime = api['observe_ucrt']()
    if not resume:
        api['protected_result']('runtime', runtime, volume)
    (resume_trial if resume else exercise)(api, volume, facts, events, resource, boot, runtime)
