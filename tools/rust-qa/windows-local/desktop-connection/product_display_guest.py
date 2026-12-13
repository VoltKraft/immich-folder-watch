"""Standard RDP-session side of the private Windows display trial."""
import ctypes as c
from ctypes import wintypes as w
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent


def ui_script(folder):
    """Assemble the packaged editor helpers in the same order used by the local parser."""
    return '\n'.join([runpy.run_path(str(folder/'windows_editor.py'))['EDITOR_INPUT'],
                      *((folder/name).read_text(encoding='ascii') for name in
                        ('launch_controls.ps1', 'settings_controls.ps1', 'product_display_ui.ps1'))])


def wait_for(read, seconds=15):
    until = time.monotonic()+seconds
    while time.monotonic() < until:
        result = read()
        if result:
            return result
        time.sleep(.15)
    raise RuntimeError('No matching product window or display pair')


def observe(exe, revision, pair):
    """Use physical coordinates throughout. Only move the held editor, never resize it."""
    from topology import Topology, active_input, physical_coordinates, protocol, contains
    from win32 import Desktop, check

    api, display = Desktop(), Topology()
    identity = json.loads(os.environ['IFW_DISPLAY_IDENTITY'])
    session = identity['session']
    console = int(os.environ['IFW_DISPLAY_CONSOLE'])
    work = Path('C:/ifw-ui')
    phase = 'active RDP desktop'

    def active():
        context = api.context()
        return (context['session'] == session != console and api.active() == console
                and active_input(context, protocol(api, session)) and protocol(api, session)['code'] == 2
                and api.session_state(console)['connectionState'] == 0)

    def monitors():
        inventory = display.inventory(api)
        rows = sorted(inventory['monitors'], key=lambda row: row['dpi'])
        if (inventory['monitorCountMetric'] == 2 and not inventory['nonaddressable']
                and [row['dpi'] for row in rows] == [96,192]):
            return rows

    def layout(target):
        if app.poll() is not None or not active() or not api.visible(hwnd) or api.foreground() != hwnd:
            raise RuntimeError('Lost foreground editor')
        if display.from_window(hwnd, 0) != int(target['handle'],16) or api.dpi(hwnd) != target['dpi']:
            return None
        row = api.observed(hwnd, app.pid)['subject']
        if not contains(target['work'], row['rect']):
            return None
        return dict(pid=row['pid'], hwnd=hwnd, session=row['session'], foreground=True, visible=row['visible'],
                    iconic=row['iconic'], cloaked=row['dwmCloaked'], monitor=target['handle'], dpi=row['dpi'],
                    perMonitorV2=bool(display.equal_context(display.get_context(hwnd), -4)),
                    outer=row['rect'], client=row['clientScreenRect'])

    def ui(action, window):
        env.update(IFW_DISPLAY_ACTION=action, IFW_DISPLAY_PID=str(app.pid), IFW_DISPLAY_HWND=str(window))
        proc = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-File', script],
                              env=env, cwd=area, capture_output=True, timeout=50,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        if proc.returncode:
            raise RuntimeError('UI Automation failed')
        result = json.loads(proc.stdout.decode('utf-8-sig'))
        if 'errorLine' in result:
            raise RuntimeError('UI line '+str(int(result['errorLine'])))
        return result

    try:
        if identity['admin'] is not False or identity['protocol'] != 2 or identity['state'] != 0:
            raise RuntimeError('Invalid RDP identity')
        wait_for(active)
        with physical_coordinates(api), tempfile.TemporaryDirectory(dir=work, prefix='display-') as name:
            area = Path(name)
            phase = 'Windows 96 and 192 DPI enumeration'
            pair_monitors = wait_for(monitors, 35)
            phase = 'private profile'
            env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
            profile = area/'profile'
            env.update(IFW_EDITOR_EXE=str(exe), HTTPS_PROXY='http://127.0.0.1:1')
            subprocess.run([exe.with_name('immich-folder-watch-worker.exe'), '--profile', profile, 'describe'],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
                           timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
            config = profile/'active/config.yaml'
            template = (HERE/'defaults.written.yaml').read_bytes()
            if template.count(b'language: auto') != 1 or b'apiKey: ""' not in template or b'sources: []' not in template:
                raise ValueError('Expected empty display settings')
            original = template.replace(b'language: auto', b'language: en')
            config.write_bytes(original)
            file_id = config.stat().st_ino
            script = area/'ui.ps1'
            script.write_text(ui_script(HERE), encoding='utf-8-sig')
            phase = 'editor startup and URL focus'
            app = subprocess.Popen([exe,'--profile',profile], cwd=area, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                hwnd = ui('prime', 0)['hwnd']
                frames = []
                for action, target in zip(('source','destination'), pair_monitors, strict=True):
                    phase = action+' physical layout'
                    if app.poll() is not None or not active() or api.foreground() != hwnd:
                        raise RuntimeError('Original editor not in foreground')
                    current = api.observed(hwnd, app.pid)['subject']
                    if current['session'] != session or not current['visible'] or current['iconic']:
                        raise RuntimeError('Window changed before move')
                    work_rect = target['work']
                    scale = target['dpi']/current['dpi']
                    pos = [work_rect[i]+round((work_rect[i+2]-work_rect[i]-
                                              scale*(current['rect'][i+2]-current['rect'][i]))/2) for i in (0,1)]
                    owner = w.DWORD()
                    if not api.owner(hwnd, c.byref(owner)) or owner.value != app.pid or app.poll() is not None:
                        raise RuntimeError('Wrong owner before move')
                    # NOSIZE | NOZORDER | NOACTIVATE | NOOWNERZORDER
                    check(api.position(hwnd, None, *pos, 0, 0, 0x215), 'SetWindowPos')
                    frame = wait_for(lambda: layout(target))
                    phase = action+' field observation'
                    field = ui(action, hwnd)
                    if frame != layout(target):
                        raise RuntimeError('Geometry changed during field observation')
                    frames.append(dict(frame, field=field))
                phase = 'post-move inventory'
                after = monitors()
                if after != pair_monitors or not active():
                    raise RuntimeError('Monitor or session changed')
                phase = 'discard and Quit'
                ui('quit', hwnd)
                if app.wait(timeout=12) != 0 or config.stat().st_ino != file_id or config.read_bytes() != original:
                    raise RuntimeError('Editor did not discard normally')
            finally:
                if app.poll() is None:
                    app.kill()
                    app.wait(timeout=10)
        print(json.dumps(dict(identity, console=console, activeInput=active(), revision=revision, sha256=pair,
                              pid=app.pid, hwnd=hwnd, monitors=pair_monitors, monitorsAfter=after, frames=frames,
                              configUnchanged=True, configSha256=sha256(original).hexdigest(),
                              profileRemoved=not area.exists(), quitExit=app.returncode)))
    except Exception as error:
        detail = str(error) if isinstance(error, RuntimeError) and str(error).startswith('UI line ') else type(error).__name__
        print(json.dumps(dict(error=phase+' '+detail)))
