"""Fixed Windows Installer operations on one protected disposable system disk."""
import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import struct
import sys
import time
import traceback
import winreg


HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parent
STATE = RUNTIME/'msi-state'
BIN = Path(os.environ['ProgramFiles'])/'Immich Folder Watch Rust Prototype'
LINK = Path(os.environ['ProgramData'])/'Microsoft/Windows/Start Menu/Programs/Immich Folder Watch Rust Prototype.lnk'
SYSTEM = Path(os.environ['SystemRoot'])/'System32'
UI = Path('C:/ifw-ui')
CODES = {'old': '{05D4DFF1-D616-5CD2-880E-760E0CEC3676}', 'new': '{0E974178-92D9-51C6-A606-DB548D43B689}'}
VERSIONS = {'old': '0.1.1', 'new': '0.1.2'}
STAGES = ('install', 'repair', 'blocked', 'upgrade', 'uninstall')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def wait_file(path, timeout=800):
    until = time.monotonic() + timeout
    while not path.is_file():
        if time.monotonic() >= until:
            raise TimeoutError(str(path))
        time.sleep(0.5)


def evidence_disk():
    label = ctypes.create_unicode_buffer(256)
    filesystem = ctypes.create_unicode_buffer(256)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    roots = []
    for drive in 'DEFGHIJKLMNOPQRSTUVWXYZ':
        root = Path(drive + ':/')
        if kernel.GetDriveTypeW(str(root)) not in (2, 3):
            continue
        if kernel.GetVolumeInformationW(str(root), label, len(label), None, None, None, filesystem, len(filesystem)):
            if label.value == 'IFWMSIBUILD' and filesystem.value == 'FAT' and (root/'BOUND.ID').read_bytes() == (HERE/'BOUND.ID').read_bytes():
                roots.append(root)
    if len(roots) != 1:
        raise ValueError('Missing unique bound private FAT evidence disk.')
    return roots[0]


def products():
    active = {}
    for version, code in CODES.items():
        key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall' + '\\' + code
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, access=winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                name, _ = winreg.QueryValueEx(k, 'DisplayName')
                value, _ = winreg.QueryValueEx(k, 'DisplayVersion')
        except FileNotFoundError:
            continue
        if name != 'Immich Folder Watch Rust Prototype (x64)' or value != VERSIONS[version]:
            raise ValueError(f'Unexpected installer registration {code}: {name} {value}.')
        active[version] = {'productCode': code, 'name': name, 'version': value}
    return active


def verify_files(build):
    actual = {file.name: sha(file) for file in BIN.iterdir() if file.is_file()}
    if actual != build['files'] or not LINK.is_file():
        raise ValueError('Installed Program Files or the all-users Start Menu shortcut differ from the build.')
    return actual


def installed_check(build):
    """Query the registered version for this product and independently read its installed files."""
    code = build['productCode']
    version = ctypes.create_unicode_buffer(256)
    size = ctypes.c_uint(len(version))
    installer = ctypes.WinDLL(str(SYSTEM/'msi.dll'))
    query = installer.MsiGetProductInfoW
    query.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint))
    query.restype = ctypes.c_uint
    status = query(code, 'VersionString', version, ctypes.byref(size))
    if status or version.value != build['version']:
        raise ValueError(f'Windows Installer returned {status} and {version.value!r} for {code}.')
    check = HERE/'prototype_msi_installed.ps1'
    shell = SYSTEM/'WindowsPowerShell/v1.0/powershell.exe'
    result = subprocess.run([shell, '-NoLogo', '-NoProfile', '-NonInteractive', '-File', check],
                            cwd=STATE/'new', capture_output=True, timeout=60)
    message = result.stdout.decode('utf-8-sig', errors='replace').strip()
    if result.returncode or message != 'All twelve installed files match the verified build receipt.':
        raise RuntimeError(f'Installed file check failed: {result.stderr[-1200:]!r}')
    result = dict(scriptSha256=sha(check), productCode=code, versionString=version.value, message=message)
    if 'generatedImportSha256' in build.get('processGuard', {}):
        # Resolve both entries on the same host without invoking the function or recording addresses.
        named = ctypes.cast(installer.MsiSetPropertyW, ctypes.c_void_p).value
        if not named or named != ctypes.cast(installer[145], ctypes.c_void_p).value:
            raise ValueError('MsiSetPropertyW differs from the original guard export')
        result['msiExportMatched'] = True
    return result


def sole_worker_pid():
    """Observe all sessions, independently of the standard user's launch record."""
    names = ('immich-folder-watch-worker.exe', 'immich-folder-watch.exe', 'start-immich-folder-watch.exe')
    listing = subprocess.check_output([SYSTEM/'tasklist.exe', '/nh', '/fo', 'csv'], timeout=20)
    active = [(row[0].lower(), int(row[1])) for row in csv.reader(listing.decode('oem').splitlines())
              if row and row[0].lower() in names]
    if len(active) != 1 or active[0][0] != names[0]:
        raise ValueError(f'Expected only the original standalone watcher, found {active}.')
    return active[0][1]


def protected_result(name, result, volume):
    text = json.dumps(result, indent=2, sort_keys=True) + '\n'
    path = STATE/(name+'.json')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(text, encoding='utf-8')
    shutil.copyfile(temporary, volume/path.name)
    temporary.replace(path)


def event_provider(events, resource, build):
    registration = events['powershell']('registration')['rust']
    values = (registration or {}).get('values', {})
    clients = events['clients'](events['COMPONENT'])
    if build:
        assert clients == [build['productCode']]
        assert values == {'EventMessageFile': ['String', str(resource)], 'TypesSupported': ['DWord', 7]}
        formatted = events['format_from_installed_resource'](resource)
        assert formatted['sha256'] == build['eventMessages']['sha256']
    else:
        assert not clients and not values and not resource.exists()
        formatted = None
    return dict(clients=clients, values=values, formatted=formatted)


def build_generation(version, volume, update, *, prebuilt=False):
    target = STATE/version
    export = volume/version
    export.mkdir()
    if prebuilt or (update and version == 'old'):
        target.mkdir()
        for source, name in [(version+'.msi', 'prototype.msi'), (version+'-build.json', 'build.json')]:
            shutil.copyfile(HERE/source, target/name)
            shutil.copyfile(target/name, export/name)
    else:
        builder = 'build_event_update.py' if update else 'build.py'
        command = [sys.executable, '-IB', HERE/builder, HERE/(version+'.zip'), HERE/'wix.nupkg',
                   HERE/'util.nupkg', target]
        if update:
            command.extend(['--event-resource', HERE/'ImmichFolderWatchMessages.dll', HERE/'message-compiler.json'])
        log = STATE/(version+'-compiler.log')
        try:
            with log.open('wb') as stdout:
                subprocess.run(command, cwd=STATE, stdout=stdout, stderr=subprocess.STDOUT, check=True, timeout=850)
        finally:
            shutil.copyfile(log, export/'compiler.log')
            for name in ('prototype.msi', 'build.json', 'wix-1.log', 'wix-2.log',
                         'differing-build-1.msi', 'differing-build-2.msi'):
                if (target/name).is_file():
                    shutil.copyfile(target/name, export/name)
    facts = json.loads((target/'build.json').read_bytes())
    assert facts['productCode'] == CODES[version] and facts['version'] == VERSIONS[version]
    assert sha(target/'prototype.msi') == facts['sha256'] == facts['repeatedSha256']
    return facts


def observe_ucrt():
    # The isolated QA interpreter has a private runtime outside the product's DLL search path.
    for path in (SYSTEM/'vcruntime140.dll', BIN/'vcruntime140.dll', RUNTIME/'VC_redist.x64.exe',
                 RUNTIME/'install_vc_runtime.ps1', RUNTIME/'vc-runtime.json', UI/'install-vc-runtime.request'):
        if path.exists():
            raise ValueError(f'Unexpected VC runtime input on the clean desktop: {path}')
    registry = {}
    for name, view in [('64', winreg.KEY_WOW64_64KEY), ('32', winreg.KEY_WOW64_32KEY)]:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64',
                                0, winreg.KEY_READ | view) as key:
                registry[name] = winreg.QueryValueEx(key, 'Installed')[0]
        except FileNotFoundError:
            registry[name] = None
    if registry != {'32': None, '64': None}:
        raise ValueError('Unexpected VC runtime registration on the clean desktop.')
    dll = SYSTEM/'ucrtbase.dll'
    return dict(systemDll=str(dll), dllSha256=sha(dll), vcInstalled=False, registry=registry)


def advertising_script(build):
    """Run ADVERTISE into a new private script, without assigning the product."""
    from ctypes import wintypes as w
    package = STATE/'new/prototype.msi'
    script = STATE/'advertisement.aas'
    assert not script.exists() and sha(package) == build['sha256']
    installer = ctypes.WinDLL(str(SYSTEM/'msi.dll'))
    advertise = installer.MsiAdvertiseProductW
    advertise.argtypes = [w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, w.WORD]
    advertise.restype = w.UINT
    info = installer.MsiGetProductInfoFromScriptW
    info.argtypes = [w.LPCWSTR, w.LPWSTR, ctypes.POINTER(w.WORD), ctypes.POINTER(w.DWORD),
                     w.LPWSTR, ctypes.POINTER(w.DWORD), w.LPWSTR, ctypes.POINTER(w.DWORD)]
    info.restype = w.UINT
    status = advertise(str(package), str(script), None, 1033)
    if status:
        raise OSError(status, 'Windows Installer could not create the advertisement script')
    code = ctypes.create_unicode_buffer(39)
    name = ctypes.create_unicode_buffer(256)
    filename = ctypes.create_unicode_buffer(260)
    language, version = w.WORD(), w.DWORD()
    length, size = w.DWORD(len(name)), w.DWORD(len(filename))
    status = info(str(script), code, ctypes.byref(language), ctypes.byref(version),
                  name, ctypes.byref(length), filename, ctypes.byref(size))
    if status:
        raise OSError(status, 'Cannot read back the advertisement script')
    record = dict(productCode=code.value, language=language.value, version=version.value,
                  productName=name.value, package=filename.value, scriptBytes=script.stat().st_size,
                  scriptSha256=sha(script), msiSha256=sha(package))
    assert record['productCode'] == build['productCode'] and record['scriptBytes'] > 0
    assert not products() and not BIN.exists() and not LINK.exists()
    return record


def exercise(volume, *, update=False):
    candidate = (HERE/'candidate_msi_pair.py').is_file()
    if candidate:
        import runpy
        pair = runpy.run_path(str(HERE/'candidate_msi_pair.py'))
        originals = pair['verify_pair'](HERE)
        for generation, build in originals.items():
            CODES[generation] = build['productCode']
            VERSIONS[generation] = build['version']
    elif update:
        CODES.update(old='{9015D383-314B-5531-824A-48CD9A7CDEEC}', new='{AE770D0F-3583-512C-9B5A-12A7ED6CE2AE}')
        VERSIONS.update(old='0.1.3', new='0.1.4')
    system_ucrt = candidate and all(build.get('applicationTarget') == 'x86_64-pc-windows-gnullvm'
                                    for build in originals.values())
    if system_ucrt:
        wait_file(UI/'msi-install.request')
        runtime = observe_ucrt()
        protected_result('runtime', runtime, volume)
    else:
        runtime_receipt = RUNTIME/'vc-runtime.json'
        wait_file(runtime_receipt)
        runtime = json.loads(runtime_receipt.read_bytes())
        assert runtime['signature'] == 'Valid' and runtime['exitCode'] == 0
        shutil.copyfile(runtime_receipt, volume/'runtime.json')
    if update:
        import runpy
        events = runpy.run_path(str(HERE/'prototype_msi_events.py'))
        resource = Path(os.environ['CommonProgramFiles'])/'Immich Folder Watch'/events['DLL']
        event_provider(events, resource, None)
    facts = {generation: build_generation(generation, volume, update, prebuilt=candidate) for generation in CODES}
    if candidate:
        pair['verify_pair'](STATE, exported=True)
    assert not products() and not BIN.exists() and not LINK.exists()
    clean_digest = None
    if (HERE/'prototype_msi_clean.py').is_file():
        if not (candidate and system_ucrt and update):
            raise ValueError('Expected the prebuilt clean installation pair.')
        clean = runpy.run_path(str(HERE/'prototype_msi_clean.py'))
        clean_digest = clean['run'](globals(), volume, facts, events, resource, runtime)
    phases = (*STAGES[:-1], 'repair-update', 'uninstall') if update else STAGES
    if candidate and 'processGuard' in facts['new']:
        phases = ('install', 'repair', 'blocked', 'blocked-worker', 'upgrade', 'repair-update', 'uninstall')
    for stage in phases:
        if stage != 'install':
            wait_file(Path('C:/ifw-ui')/('msi-'+stage+'.request'))
        op, version = {'install':('/i','old'), 'repair':('/fa','old'), 'blocked':('/i','new'), 'blocked-worker':('/i','new'),
                       'upgrade':('/i','new'), 'repair-update':('/fa','new'), 'uninstall':('/x','new')}[stage]
        detail = {'stage': stage, 'before': products(), 'msiSha256': facts[version]['sha256'], 'actorSid': 'S-1-5-18'}
        if stage == 'install' and clean_digest is not None:
            detail['cleanSha256'] = clean_digest
        if stage == 'install' and candidate and facts['new']['revision'] in (
                '239ac522b75e520faef213caf4c8eb60f67006d4', '55eead6822509b025979cf925052a50540d51928'):
            detail['advertisement'] = advertising_script(facts['new'])
        if stage in ('repair', 'repair-update'):
            damaged = BIN/'immich-folder-watch-worker.exe'
            assert sha(damaged) == facts[version]['files'][damaged.name]
            damaged.unlink()
            assert not damaged.exists()
            detail['removedForRepair'] = damaged.name
            if update:
                assert sha(resource) == facts[version]['eventMessages']['sha256']
                resource.unlink()
                assert not resource.exists()
                detail['removedResourceForRepair'] = resource.name
        msi = STATE/version/'prototype.msi'
        log = STATE/(stage+'.log')
        if stage == 'blocked-worker':
            detail['workerPidBefore'] = sole_worker_pid()
        status = subprocess.run([SYSTEM/'msiexec.exe', op, msi, '/qn', '/norestart', '/l*v', log], cwd=STATE, timeout=240)
        shutil.copyfile(log, volume/log.name)
        detail['exitCode'] = status.returncode
        if stage == 'blocked-worker':
            detail['workerPidAfter'] = sole_worker_pid()
            assert detail['workerPidBefore'] == detail['workerPidAfter']
        if stage in ('blocked', 'blocked-worker'):
            assert status.returncode == 1603
            entries = log.read_bytes()
            msg = 'Quit the Rust prototype in every session before changing this installation.'
            assert msg.encode('utf-16le') in entries or msg.encode('ascii') in entries
            detail['refusal'] = msg
        elif status.returncode:
            raise RuntimeError(f'{stage} returned {status.returncode}.')
        after = products()
        expected = [] if stage == 'uninstall' else ['new' if stage in ('upgrade', 'repair-update') else 'old']
        assert sorted(after) == expected
        detail.update(after=after, shortcut=str(LINK), files=verify_files(facts[expected[0]]) if expected else {})
        if update:
            detail['eventProvider'] = event_provider(events, resource, facts[expected[0]] if expected else None)
        if candidate and stage in ('upgrade', 'repair-update') and (HERE/'prototype_msi_installed.ps1').is_file():
            detail['installedCheck'] = installed_check(facts['new'])
        if not expected:
            assert not BIN.exists() and not LINK.exists()
        if system_ucrt:
            assert observe_ucrt() == runtime
            detail['systemUcrtSha256'] = runtime['dllSha256']
        protected_result(stage, detail, volume)


def main():
    if os.environ['COMPUTERNAME'].upper() != 'IFW-DESKTOP-QA' or HERE != Path('C:/ifw-runtime/prototype-msi'):
        raise RuntimeError('Expected the provisioned local desktop and protected runtime.')
    if struct.calcsize('P') != 8 or not (STATE/'started.json').is_file():
        raise RuntimeError('Expected native x64 Python from the protected SYSTEM launcher.')
    volume = None
    try:
        identity = subprocess.check_output([SYSTEM/'whoami.exe', '/user', '/fo', 'csv', '/nh'])
        sid = next(csv.reader([identity.decode('oem').strip()]))[1]
        if sid != 'S-1-5-18':
            raise RuntimeError('Expected the provisioning identity on the disposable system disk.')
        # Retain the former decoder's result in the very same LocalSystem locale.
        try:
            identity.decode('utf-8')
            former_error_byte = None
        except UnicodeDecodeError as error:
            former_error_byte = identity[error.start]
        volume = evidence_disk()
        reboot = (HERE/'prototype_msi_reboot.py').is_file()
        if reboot and (HERE/'prototype_msi_clean.py').is_file():
            raise ValueError('Clean installation and reboot require separate trials.')
        prefix = 'resume-' if reboot and (STATE/'resume-started.json').is_file() else ''
        started = prefix + 'started.json'
        shutil.copyfile(STATE/started, volume/started)
        protected_result(prefix+'preflight', dict(actorSid=sid, utf8Mode=sys.flags.utf8_mode,
                                           previousUtf8ErrorByte=former_error_byte,
                                           programW6432Present=bool(os.environ.get('ProgramW6432')),
                                           nativeProgramFiles=str(BIN.parent)), volume)
        if reboot:
            import runpy
            runpy.run_path(str(HERE/'prototype_msi_reboot.py'))['run'](globals(), volume, resume=bool(prefix))
        elif (HERE/'service-portable.json').is_file():
            import runpy
            runpy.run_path(str(HERE/'service_migration_portable.py'))['system_trial'](globals(),volume)
        elif (HERE/'service-successor.json').is_file():
            import runpy
            runpy.run_path(str(HERE/'service_migration_candidate.py'))['system_trial'](globals(), volume)
        elif (HERE/'legacy-service.msi').is_file():
            import runpy
            runpy.run_path(str(HERE/'service_migration.py'))['system_trial'](globals(), volume)
        elif (HERE/'old.msi').is_file() or (HERE/'candidate_msi_pair.py').is_file():
            exercise(volume, update=True)
        elif (HERE/'NativeEventLog.wxs').is_file():
            import runpy
            runpy.run_path(str(HERE/'prototype_msi_events.py'))['system_trial'](globals(), volume)
        else:
            exercise(volume)
    except Exception:
        error = STATE/'error.txt'
        error.write_text(traceback.format_exc(), encoding='utf-8')
        if volume:
            shutil.copyfile(error, volume/'error.txt')
        raise


if __name__ == '__main__':
    main()
