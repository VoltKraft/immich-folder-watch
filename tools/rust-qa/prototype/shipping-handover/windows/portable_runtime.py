"""Observe the system UCRT on a clean desktop or the prerequisite dialog of older MSVC packages."""
import ctypes
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import time


START = 'Start-Immich-Folder-Watch.exe'
PAIR = ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe')
QA = Path(r'C:\ifw-runtime')
AREA = Path(r'C:\ifw-ui')
UCRT = PureWindowsPath(r'C:\Windows\System32\ucrtbase.dll')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def registry_runtime():
    import winreg
    result = {}
    for name, view in [('64', winreg.KEY_WOW64_64KEY), ('32', winreg.KEY_WOW64_32KEY)]:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64',
                                0, winreg.KEY_READ | view) as key:
                result[name] = winreg.QueryValueEx(key, 'Installed')[0]
        except FileNotFoundError:
            result[name] = None
    return result


def observe_ucrt(editor, spec):
    launcher = sha(editor.with_name(START))
    assert launcher == spec['runtimeControl']['launcherSha256']
    assert {name: sha(editor.with_name(name)) for name in PAIR} == spec['packageExecutables']
    paths = [Path(p) for p in os.environ['PATH'].split(os.pathsep) if p]
    assert all(p.is_absolute() and not p.is_relative_to(QA) for p in paths), paths
    system = Path(os.environ['SystemRoot'])/'System32'
    assert not any((p/'vcruntime140.dll').exists() for p in [*paths, system, Path.cwd(), editor.parent])
    assert not list(editor.parent.glob('*.dll'))
    assert not any(p.exists() for p in (QA/'VC_redist.x64.exe', QA/'vc-runtime.json', AREA/'install-vc-runtime.request'))
    registry = registry_runtime()
    assert registry == {'32': None, '64': None}
    dll = system/'ucrtbase.dll'
    return dict(systemDll=str(dll), dllSha256=sha(dll), launcherSha256=launcher, registry=registry, vcInstalled=False)


def verify_images(session, editor, dll=UCRT):
    editor = PureWindowsPath(editor)
    expected = [(session['editorPid'], editor)]
    expected.extend((pid, editor.with_name(PAIR[1])) for pid in session['workerPids'])
    assert len(expected) >= 2
    for image, (pid, exe) in zip(session['runtimeImages'], expected, strict=True):
        assert image['pid'] == pid and PureWindowsPath(image['exe']) == exe
        assert PureWindowsPath(image['runtime']) == dll


def before_install(editor, spec):
    control = spec['runtimeControl']
    launcher = editor.with_name(START)
    old = AREA/'runtime-control'
    assert sha(launcher) == control['launcherSha256']
    assert {name:sha(old/name) for name in PAIR} == control['controlExecutables']
    product_path = os.environ['PATH']
    paths = [Path(p) for p in product_path.split(os.pathsep) if p]
    assert all(p.is_absolute() and not p.is_relative_to(QA) for p in paths), paths
    receipt = AREA/'runtime-dialog.json'
    if receipt.exists():
        prior = json.loads(receipt.read_bytes())
        assert prior['control'] == control and prior['path'] == product_path
        return prior
    work = AREA/'Runtime first launch'
    work.mkdir(exist_ok=True)
    os_dll = Path(os.environ['SystemRoot'])/'System32/vcruntime140.dll'
    assert not os_dll.exists() and not any(registry_runtime().values()), 'Expected the original Windows runtime state'
    assert not any((p/'vcruntime140.dll').exists() for p in [*paths, work, old, editor.parent])
    assert not list(editor.parent.glob('*.dll')) and not list(old.glob('*.dll'))
    env = dict(os.environ, LOCALAPPDATA=str(work/'App Data'))
    Path(env['LOCALAPPDATA']).mkdir(exist_ok=True)
    downloads = Path.home()/'Downloads'
    def download_files():
        return sorted((str(p.relative_to(downloads)), p.stat().st_size, p.stat().st_mtime_ns)
                      for p in downloads.glob('*'))
    original_downloads = download_files()
    errors = {}
    # Suppress the loader's system error box only for the two controls.
    kernel = ctypes.windll.kernel32
    saved = kernel.GetErrorMode()
    kernel.SetErrorMode(saved | 0x0001 | 0x0002)
    try:
        for name in PAIR:
            with subprocess.Popen([old/name], cwd=work, env=env) as process:
                try:
                    status = process.wait(12) & 0xFFFFFFFF
                except subprocess.TimeoutExpired:
                    process.kill()
                    raise
            assert status == 0xC0000135, (name, hex(status))
            errors[name] = hex(status)
    finally:
        kernel.SetErrorMode(saved)
    script = Path(__file__).with_name('runtime_dialog.ps1')
    powershell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    raw = subprocess.check_output([powershell,'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                   '-File',script,'-Launcher',launcher], cwd=work, env=env, timeout=60)
    dialog = json.loads(raw)
    assert not list(Path(env['LOCALAPPDATA']).glob('immich-folder-watch*')) and download_files() == original_downloads
    opened = subprocess.check_output([powershell,'-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                      '-File',script,'-Launcher',launcher,'-Action','Open'], cwd=work, env=env, timeout=70)
    landing = json.loads(opened)
    assert landing['destination'] in (None, 'https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist')
    record = dict(control=control, path=product_path, workingDirectory=str(work), controlExit=errors,
                  dialog=dialog, openDownloadPage=landing, systemDllBefore=False, registryBefore=registry_runtime(), downloadFolderUnchanged=True,
                  privateProfileAbsent=True)
    receipt.write_text(json.dumps(record, indent=2)+'\n')
    return record


def install_after_cancel(editor, spec):
    missing = before_install(editor, spec)
    return dict(missing=missing, installer=install(spec['runtimeControl']), registryAfter=registry_runtime())


def install(control):
    (AREA/'install-vc-runtime.request').touch()
    result = QA/'vc-runtime.json'
    error = QA/'vc-runtime-error.txt'
    deadline = time.monotonic() + 180
    while not result.exists():
        if error.exists():
            raise RuntimeError(error.read_text())
        if time.monotonic() >= deadline:
            raise TimeoutError('No protected system installer receipt.')
        time.sleep(.25)
    installer = json.loads(result.read_bytes())
    assert installer['sha256'] == control['redistributableSha256'] and installer['signature'] == 'Valid'
    assert installer['exitCode'] == 0 and installer['actorSid'] == 'S-1-5-18'
    assert sha(Path(installer['systemDll'])) == installer['dllSha256'].lower() and any(registry_runtime().values())
    return installer


def verify(inputs, result):
    control = inputs['runtimeControl']
    observation = result['runtimePrerequisite']
    assert all(s['portableLaunch']['exit'] == 0 and s['portableLaunch']['pid'] != s['editorPid']
               and s['portableLaunch']['editor'].lower().endswith('\\immich-folder-watch.exe') for s in result['sessions'])
    assert [s['portableLaunch']['explicitProfile'] for s in result['sessions']] == [True, False]
    if control.get('systemUcrt'):
        before = observation['before']
        assert observation == dict(before=before, after=before) and before['vcInstalled'] is False
        assert before['launcherSha256'] == control['launcherSha256']
        assert before['registry'] == {'32': None, '64': None}
        assert PureWindowsPath(before['systemDll']) == UCRT
        assert re.fullmatch('[0-9a-f]{64}', before['dllSha256'])
        editor = PureWindowsPath(r'C:\ifw-ui\Portable application')/PAIR[0]
        for session in result['sessions']:
            assert PureWindowsPath(session['portableLaunch']['editor']) == editor
            verify_images(session, editor)
        return
    missing = observation['missing']
    assert missing['control'] == control and missing['controlExit'] == {n:'0xc0000135' for n in PAIR}
    assert missing['systemDllBefore'] is False and not any(missing['registryBefore'].values())
    assert missing['downloadFolderUnchanged'] and missing['privateProfileAbsent'] and missing['dialog']['exit'] == 2
    assert missing['dialog']['title'] == 'Immich Folder Watch' and 'x64' in missing['dialog']['message'].lower()
    assert 'visual c++' in missing['dialog']['message'].lower()
    opened = missing['openDownloadPage']
    if opened['method'] == 'not observed':
        assert opened['destination'] is None
    else:
        assert opened['method'] in ('browser command line', 'browser address field', 'launcher fallback dialog')
        assert opened['destination'] == 'https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist'
    installed = observation['installer']
    assert installed['signature'] == 'Valid' and installed['sha256'] == control['redistributableSha256']
    assert installed['actorSid'] == 'S-1-5-18' and installed['exitCode'] == 0 and any(observation['registryAfter'].values())
    images = [image for s in result['sessions'] for image in s['runtimeImages']]
    assert len(images) == 5 and all(image['runtime'].lower() == installed['systemDll'].lower() for image in images)
