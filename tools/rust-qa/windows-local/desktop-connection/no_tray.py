"""Check background startup, ordinary reactivation and Quit on an Explorer-free guest desktop."""
import argparse
import ctypes
from ctypes import wintypes
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import time
import traceback

HERE = Path(__file__).resolve().parent
MODE = 'no-tray'
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
WORK = Path('C:/ifw-ui')
PRIVATE = r'IfwQa_[0-9a-f]{32}'
FIXTURE = 'rust/tests/fixtures/legacy/windows/config/defaults.written.yaml'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def check_package(revision, package, entries):
    runpy.run_path(str(HERE/'candidate_pair.py'))['check_package'](revision, package, entries)


def stage(job):
    qa = HERE.parents[1]
    clock = runpy.run_path(str(HERE/'clock_notifications.py'))
    files = {name: (HERE/name).read_bytes() for name in ('no_tray.py', 'no_tray.ps1')}
    files['windows_guest.py'] = next(data for name, data in clock['observer_sources']() if name == 'windows_guest.py')
    files['defaults.written.yaml'] = (qa.parents[1]/FIXTURE).read_bytes()
    # run.py derives ROOT from QA.parents[1] even when the DVD is mounted at the drive root.
    files['tools/rust-qa/windows_observer.py'] = (qa/'windows_observer.py').read_bytes()
    for name in ('run.py', 'job.py', 'worker.py', 'win32.py'):
        files['tools/rust-qa/windows-desktop/'+name] = (qa/'windows-desktop'/name).read_bytes()
    # Keep the second interpreter isolated just like the console supervisor.
    launcher = 'tools/rust-qa/windows-desktop/job.py'
    command = b'[sys.executable, "-B", str(worker)'
    require(files[launcher].count(command) == 1, 'Unexpected private desktop launcher.')
    files[launcher] = files[launcher].replace(command, b'[sys.executable, "-IB", str(worker)')
    (job/'tools/rust-qa/windows-desktop').mkdir(parents=True)
    for name, data in files.items():
        with (job/name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def empty_settings(data):
    require(data.count(b'language: auto') == 1 and b'apiKey: ""' in data
            and b'serverApiUrl: ""' in data and b'sources: []' in data, 'Expected empty Windows settings.')
    return data.replace(b'language: auto', b'language: en')


def verify(inputs, desktop, result):
    pair = {name: inputs['files']['app/'+name] for name in (GUI, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and result['sourceRevision'] == inputs['revision']
            and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == pair
            and result['standardUser'] is True and result['architecture'] == 'AMD64'
            and result['profilesRemoved'] is True and result['jobClosed'] is True
            and result['workerExit'] == 0 and not result.get('error'), 'Incomplete no-tray result.')
    native = runpy.run_path(str(HERE.parents[1]/'windows-desktop/win32.py'))
    created, cleanup, ui = result['created'], result['cleanup'], result['ui']
    name = created['requested']
    require(re.fullmatch(PRIVATE, name) and created['actual'] == result['afterSwitch']['inputDesktop'] == name
            and created['supervisorDesktop'] == result['afterSwitch']['threadDesktop'] == 'Default'
            and result['switchToFixture'] is True and cleanup['inputBeforeRestore'] == name
            and cleanup['inputAfterRestore'] == 'Default' and cleanup['switchBack'] is True
            and cleanup['namedClosed'] is True and cleanup['originalHandleClosed'] is True
            and result['explorerBefore'] == desktop['explorer'] == result['explorerAfter'] > 0,
            'Private desktop or restoration mismatch.')
    for state, expected in ((result['beforeSwitch'], 'Default'), (result['returnedDesktop'], 'Default'),
                            (ui['before'], name), (ui['after'], name)):
        require(native['ordinary_console'](state, expected) and state['session'] == desktop['session'],
                'Expected the unlocked standard console.')
    template = (HERE.parents[3]/FIXTURE).read_bytes()
    require(sha256(template).hexdigest() == inputs['files']['defaults.written.yaml']
            and ui['settingsBefore'] == ui['settingsAfter'] == sha256(empty_settings(template)).hexdigest()
            and ui['fileBefore'] == ui['fileAfter'] > 0, 'Settings changed during activation.')
    require(ui['observerPid'] == result['workerPid'] and ui['launch'] == '--background'
            and ui['editorPid'] > 0 and ui['peerPid'] > 0 and ui['editorPid'] != ui['peerPid']
            and ui['peerExit'] == ui['exit'] == 0 and ui['button'] == ui['quit'] == 'Quit'
            and ui['first']['hwnd'] == ui['minimized']['hwnd'] == ui['restored']['hwnd'] > 0,
            'Expected one editor, a second launch and visible Quit.')
    for phase in ('first', 'minimized', 'restored'):
        frame = ui[phase]
        require(frame['pid'] == ui['editorPid'] and frame['session'] == desktop['session']
                and frame['desktop'] == name and frame['tray'] is False and frame['visible'] is True
                and frame['iconic'] is (phase == 'minimized')
                and (phase == 'minimized' or frame['foreground'] is True),
                'Expected visible fallback and reactivation on the original private window.')


def observe(api, native, editor, name, area, ui):
    """Runs only in the bounded job on the new input desktop."""
    ui.update(observerPid=os.getpid(), before=api.context())
    require(native['ordinary_console'](ui['before'], name), 'Observer is not on the private input desktop.')
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user.FindWindowW.restype = wintypes.HWND
    user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    require(not user.FindWindowW('Shell_TrayWnd', None), 'Expected no notification area.')
    profile = area/'profile'
    options = dict(cwd=area, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    subprocess.run([editor.with_name(WORKER), '--profile', profile, 'describe'], **options, timeout=30, check=True)
    config = profile/'active/config.yaml'
    config.write_bytes(empty_settings((HERE/'defaults.written.yaml').read_bytes()))
    ui.update(fileBefore=config.stat().st_ino, settingsBefore=digest(config), launch='--background')
    command = [editor, '--profile', profile]
    app = subprocess.Popen([*command, ui['launch']], **options)
    ui['editorPid'] = app.pid

    def frame(iconic, original=None):
        end = time.monotonic() + 35
        while time.monotonic() < end and app.poll() is None:
            hwnd = original or api.foreground()
            pid = wintypes.DWORD()
            if (hwnd and api.owner(hwnd, ctypes.byref(pid)) and pid.value == app.pid
                    and api.visible(hwnd) and bool(api.iconic(hwnd)) == iconic
                    and (iconic or api.foreground() == hwnd)):
                observed = api.observed(hwnd, app.pid)['subject']
                return dict(hwnd=hwnd, pid=observed['pid'], session=observed['session'],
                            desktop=observed['threadDesktop'], visible=observed['visible'], iconic=observed['iconic'],
                            foreground=api.foreground() == hwnd, tray=bool(user.FindWindowW('Shell_TrayWnd', None)))
            time.sleep(.15)
        raise RuntimeError('Expected editor window state did not arrive.')

    ui['first'] = frame(False)
    hwnd = ui['first']['hwnd']
    require(not ui['first']['tray'] and ui['first']['desktop'] == name, 'Unexpected editor desktop.')

    def button(action):
        result = subprocess.run(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-File',
                                 HERE/'no_tray.ps1', str(app.pid), str(hwnd), action], cwd=area, timeout=35,
                                capture_output=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return result.stdout.decode('utf-8-sig').strip()

    ui['button'] = button('Inspect')
    # WM_SYSCOMMAND / SC_MINIMIZE. Only the normal second launch can restore the editor.
    require(user.PostMessageW(hwnd, 0x0112, 0xf020, 0), 'Could not minimize the editor.')
    ui['minimized'] = frame(True, hwnd)
    peer = subprocess.Popen(command, **options)
    ui.update(peerPid=peer.pid, peerExit=peer.wait(timeout=30))
    ui['restored'] = frame(False, hwnd)
    ui['quit'] = button('Invoke')
    ui.update(exit=app.wait(timeout=25), after=api.context(), fileAfter=config.stat().st_ino,
              settingsAfter=digest(config))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--desktop')
    args = parser.parse_args()
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and args.editor == WORK/'app'/GUI
            and not args.output.exists(), 'Expected an isolated Windows observer.')
    if args.desktop:
        require(re.fullmatch(PRIVATE, args.desktop) and args.output.parent.parent == WORK
                and args.output.parent.name.startswith('no-tray-') and args.output.name == 'ui.json',
                'Expected the private trial directory.')
    else:
        require(args.output == WORK/'result-1.json', 'Expected a fresh console trial.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name: digest(args.editor.parent/name) for name in (GUI, WORKER)}
    require(job['mode'] == MODE and job['packageExecutables'] == pair
            and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision'],
            'Unexpected guest input.')
    runpy.run_path(str(HERE/'windows_guest.py'))['preflight']()
    sys.path.insert(0, str(HERE/'tools/rust-qa/windows-desktop'))
    native = runpy.run_path(str(HERE/'tools/rust-qa/windows-desktop/run.py'))
    api = native['Desktop']()
    report = {}
    try:
        if args.desktop:
            observe(api, native, args.editor, args.desktop, args.output.parent, report)
        else:
            report.update(standardUser=True, architecture='AMD64', sourceRevision=job['sourceRevision'],
                          sha256=pair, packageSha256=job['packageSha256'], explorerBefore=api.window(api.shell())['pid'])
            with tempfile.TemporaryDirectory(dir=WORK, prefix='no-tray-') as tmp:
                root = Path(tmp)
                output = root/'ui.json'
                with native['named_input_desktop'](api, report) as name:
                    native['run_worker'](Path(__file__), [args.editor, '--output', output, '--desktop', name],
                                         name, root, report, timeout_seconds=300)
                report.update(returnedDesktop=api.context(), explorerAfter=api.window(api.shell())['pid'],
                              ui=json.loads(output.read_bytes()))
                require('error' not in report['ui'], 'Private observer failed.')
            report['profilesRemoved'] = not root.exists()
    except Exception as error:
        report['error'] = dict(kind=type(error).__name__, frames=[
            (Path(f.filename).name, f.lineno) for f in traceback.extract_tb(error.__traceback__)[-5:]])
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
