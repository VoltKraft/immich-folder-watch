"""One private Mutter display pair for the restricted local product RDP comparison."""
from contextlib import contextmanager, ExitStack
import ctypes as c
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
RDP = runpy.run_path(str(HERE/'service_rdp.py'))
CONNECTOR = re.compile(r'Virtual-\d+|Meta-\d+')


def display_modes():
    """Query SDL on a disposable process's Wayland connection, never the host session."""
    if (os.environ.get('WAYLAND_DISPLAY') != 'ifw-rdp' or os.environ.get('SDL_VIDEO_DRIVER') != 'wayland'
            or 'DISPLAY' in os.environ or not (Path(os.environ['XDG_RUNTIME_DIR'])/'ifw-rdp').is_socket()):
        raise RuntimeError('Expected the private display socket')
    sdl = c.CDLL('libSDL3.so.0')
    class Mode(c.Structure):
        _fields_ = [('id', c.c_uint32), ('format', c.c_uint32), ('width', c.c_int),
                    ('height', c.c_int), ('density', c.c_float)]
    sdl.SDL_Init.argtypes = [c.c_uint32]
    sdl.SDL_Init.restype = c.c_bool
    sdl.SDL_GetDisplays.argtypes = [c.POINTER(c.c_int)]
    sdl.SDL_GetDisplays.restype = c.POINTER(c.c_uint32)
    sdl.SDL_GetDesktopDisplayMode.argtypes = [c.c_uint32]
    sdl.SDL_GetDesktopDisplayMode.restype = c.POINTER(Mode)
    sdl.SDL_GetDisplayContentScale.argtypes = [c.c_uint32]
    sdl.SDL_GetDisplayContentScale.restype = c.c_float
    sdl.SDL_free.argtypes = [c.c_void_p]
    sdl.SDL_free.restype = sdl.SDL_Quit.restype = None
    if not sdl.SDL_Init(0x20):
        raise RuntimeError('SDL3 could not open the private monitor pair')
    count = c.c_int()
    ids = sdl.SDL_GetDisplays(c.byref(count))
    try:
        if not ids or count.value != 2 or ids[0] == ids[1]:
            raise RuntimeError('Expected two SDL3 displays')
        result = []
        for index in range(count.value):
            mode = sdl.SDL_GetDesktopDisplayMode(ids[index]).contents
            result.append(dict(width=mode.width, height=mode.height, density=mode.density,
                               contentScale=sdl.SDL_GetDisplayContentScale(ids[index])))
        return result
    finally:
        sdl.SDL_free(ids)
        sdl.SDL_Quit()


def isolated_environment(home):
    home.mkdir(mode=0o700)
    env = dict(PATH='/usr/bin:/bin', HOME=str(home), LANG='C.UTF-8', LC_ALL='C.UTF-8',
               WAYLAND_DISPLAY='ifw-rdp', SDL_VIDEO_DRIVER='wayland', SDL_VIDEODRIVER='wayland',
               SDL_AUDIO_DRIVER='dummy', SDL_AUDIODRIVER='dummy', NO_AT_BRIDGE='1',
               GSETTINGS_BACKEND='memory', GIO_USE_VFS='local', LIBGL_ALWAYS_SOFTWARE='1')
    for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'TMPDIR'):
        child = home/key.lower()
        child.mkdir(mode=0o700)
        env[key] = str(child)
    return env


@contextmanager
def process(args, env, *, login=False):
    with subprocess.Popen(args, env=env, cwd=env['HOME'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          stdin=subprocess.PIPE if login else subprocess.DEVNULL) as child:
        try:
            yield child
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()


def connectors(listing):
    names = set(CONNECTOR.findall(listing))
    if len(names) != 2:
        raise ValueError('Expected exactly two private Mutter outputs')
    for monitor in listing.split('Monitor '):
        match = CONNECTOR.search(monitor)
        if '1600x1000' in monitor and match:
            first = match.group()
            return first, (names - {first}).pop()
    raise ValueError('Missing the smaller primary output')


def topology(stack, home):
    """Use a private session bus without service activation and configure only its compositor."""
    env = isolated_environment(home)
    path = home/'bus'
    if not re.fullmatch(r'/[A-Za-z0-9._/-]+', str(path)) or len(str(home)) > 75:
        raise ValueError('Use a short private host scratch path')
    address = 'unix:path='+str(path)
    config = home/'dbus.conf'
    config.write_text('<busconfig><type>session</type><listen>'+address+'</listen>'
                      '<policy context="default"><allow own="*"/><allow send_destination="*"/>'
                      '<allow receive_sender="*"/></policy></busconfig>')
    env.update(DBUS_SESSION_BUS_ADDRESS=address, DBUS_SYSTEM_BUS_ADDRESS=address)
    bus = stack.enter_context(process(['dbus-daemon', '--nofork', '--config-file='+str(config)], env))
    for _ in range(50):
        if bus.poll() is not None:
            raise RuntimeError('Failed to start the private display bus')
        if path.is_socket():
            break
        time.sleep(.1)
    else:
        raise RuntimeError('Private display bus unavailable')
    shell = stack.enter_context(process(['mutter', '--headless', '--wayland', '--no-x11',
                                         '--wayland-display=ifw-rdp', '--virtual-monitor=1600x1000',
                                         '--virtual-monitor=2560x1600'], env))

    def local(args, *, check=True):
        return subprocess.run(args, cwd=home, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=15, check=check)

    deadline = time.monotonic()+22
    while time.monotonic() < deadline:
        if shell.poll() is not None or bus.poll() is not None:
            raise RuntimeError('Private Mutter or display bus exited')
        if (Path(env['XDG_RUNTIME_DIR'])/'ifw-rdp').is_socket():
            probe = local(['gdctl','show'], check=False)
            if probe.returncode == 0 and len(set(CONNECTOR.findall(probe.stdout))) == 2:
                break
        time.sleep(.25)
    else:
        raise RuntimeError('Missing the private Mutter display pair')
    first, second = connectors(local(['gdctl','show','-m']).stdout)
    local(['gdctl','set','-l','logical','-L','--primary','--scale','1','-M',first,
           '-L','--scale','2','--right-of',first,'-M',second])
    modes = json.loads(local([sys.executable,'-IB',str(Path(__file__).resolve()),'--sdl']).stdout)
    if len(modes) != 2 or {row['density'] * row['contentScale'] for row in modes} != {1., 2.}:
        raise RuntimeError('SDL3 did not see both monitor scales')
    listing = local(['sdl-freerdp','-clipboard','/list:monitor'])
    if 'listing 2 monitors:' not in listing.stdout+listing.stderr:
        raise RuntimeError('FreeRDP did not enumerate both monitors')
    return env, modes


@contextmanager
def client(monitor, root, desktop, password):
    """Keep the loopback forwarding rule and both virtual outputs alive until shutdown."""
    fingerprint = desktop['rdpCertificateSha256']
    if not re.fullmatch(r'[0-9a-fA-F]{64}', fingerprint) or not re.fullmatch(r'[a-zA-Z0-9]+', password or ''):
        raise ValueError('Missing listener certificate or disposable login')
    with ExitStack() as stack:
        env, modes = topology(stack, root/'display')
        port = RDP['forward'](monitor)
        try:
            args = ['sdl-freerdp', f'/v:127.0.0.1:{port}', '/u:ifw-ui', '/d:IFW-DESKTOP-QA',
                    '/from-stdin:force', '/cert:fingerprint:sha256:'+fingerprint.lower(),
                    '-sdl-connection-dialog', '-clipboard', '/multimon', '/f',
                    '/tune:FreeRDP_HasMonitorAttributes:true', '+dynamic-resolution']
            with process(args, env, login=True) as child:
                child.stdin.write(password.encode('ascii')+b'\n')
                child.stdin.close()
                desktop['displayClient'] = dict(sdl=modes, monitors=2, certificateSha256=fingerprint.lower())
                yield child
        finally:
            try:
                monitor.call('human-monitor-command', {'command-line': f'hostfwd_remove ifwrdp tcp:127.0.0.1:{port}'})
            except (EOFError, OSError):
                pass  # Guest shutdown releases the listener.


if __name__ == '__main__' and sys.argv[1:] == ['--sdl']:
    print(json.dumps(display_modes()))
