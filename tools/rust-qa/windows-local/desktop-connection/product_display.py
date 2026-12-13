"""Move one packaged editor between two measured RDP monitors in a disposable Windows guest."""
import argparse
import ctypes
from functools import cache
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import platform
import re
import runpy
import secrets
import shutil
import sys
import time

HERE = Path(__file__).resolve().parent
WORK = Path('C:/ifw-ui')
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
FIRST, SECOND = 'mmmmmmmm', 'iiiiiiii'
FIXTURE = 'rust/tests/fixtures/legacy/windows/config/defaults.written.yaml'


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def stage(job):
    """Stage only fixed observer scripts, desktop helpers and an empty Windows profile template."""
    qa = HERE.parents[1]
    files = {}
    sources = [HERE/name for name in ('product_display.py', 'product_display_guest.py', 'product_display_ui.ps1')]
    sources += [qa/'windows-desktop/win32.py', qa/'windows-display/topology.py', qa/'prototype/windows_editor.py',
                qa/'prototype/shipping-handover/windows/launch_controls.ps1',
                qa/'prototype/shipping-handover/windows/settings_controls.ps1', qa.parents[1]/FIXTURE]
    for source in sources:
        name = source.name
        with source.open('rb') as src, (job/name).open('xb') as dest:
            shutil.copyfileobj(src, dest)
        files[name] = digest(job/name)
    return files


def client(monitor, root, desktop, password):
    """Keep local RDP open through the measured result and the supervisor's guest shutdown."""
    return runpy.run_path(str(HERE/'product_display_client.py'))['client'](monitor, root, desktop, password)


@cache
def service_observer():
    return runpy.run_path(str(HERE/'service_rdp.py'))


def failure_before_shutdown(client_exit, observer_failed, requested):
    if observer_failed:
        return 'The mixed-DPI observer failed.'
    return service_observer()['failure_before_shutdown'](client_exit, False, requested)


def contains(outer, inner):
    return (len(outer) == len(inner) == 4 and all(type(n) is int for n in outer+inner)
            and outer[0] <= inner[0] < inner[2] <= outer[2] and outer[1] <= inner[1] < inner[3] <= outer[3])


def size(rect):
    return rect[2]-rect[0], rect[3]-rect[1]


def verify_frame(frame, monitor, remote, before, after):
    """Require a focused edit with visible pixel changes confined to the same owned field."""
    session = remote['session']
    field = frame['field']
    if (frame['pid'] != remote['pid'] or frame['hwnd'] != remote['hwnd'] or frame['session'] != session
            or frame['monitor'] != monitor['handle'] or frame['dpi'] != monitor['dpi']
            or frame['foreground'] is not True or frame['visible'] is not True or frame['cloaked'] != 0
            or frame['perMonitorV2'] is not True or frame['iconic'] is not False
            or not contains(monitor['bounds'], monitor['work']) or not contains(monitor['work'], frame['outer'])
            or not contains(frame['outer'], frame['client']) or not contains(frame['client'], field['rect'])
            or field['pid'] != frame['pid'] or field['hwnd'] != frame['hwnd'] or field['session'] != session
            or field['name'] != 'Immich API URL' or field['role'] != 'ControlType.Edit'
            or field['focusedBefore'] is not True or field['focusedAfter'] is not True
            or field['before'] != before or field['after'] != after
            or not contains(field['rect'], field['crop']) or field['owned'] is not True):
        raise ValueError('The visible editor, focused field or monitor geometry changed')
    width, height = size(field['crop'])
    if [a-b for a,b in zip(field['crop'], field['rect'])] != [2,2,-2,-2]:
        raise ValueError('The measured region differs from the focused URL field')
    pixels, cols, rows = (field[key] for key in ('pixels', 'columns', 'rows'))
    scale = monitor['dpi']//96
    if (not all(type(n) is int for n in (pixels, cols, rows))
            or not 12*scale <= cols <= width or not 4*scale <= rows <= height
            or not max(rows,cols) <= pixels <= rows*cols
            or not all(re.fullmatch('[a-f0-9]{64}', field[key]) for key in ('beforeSha256','afterSha256'))
            or field['beforeSha256'] == field['afterSha256']):
        raise ValueError('No qualifying change in the rendered URL field')


def verify(inputs, desktop, result):
    """Independently verify guest evidence against the package, listener and client observations."""
    pair = {name: inputs['files']['app/'+name] for name in (GUI, WORKER)}
    client_info = desktop['displayClient']
    cert = desktop['rdpCertificateSha256'].lower()
    if (not re.fullmatch('[a-f0-9]{64}', cert) or client_info['certificateSha256'] != cert
            or client_info['monitors'] != 2 or len(client_info['sdl']) != 2
            or {m['density']*m['contentScale'] for m in client_info['sdl']} != {1,2}
            or any(min(m.values()) <= 0 for m in client_info['sdl'])):
        raise ValueError('Missing the pinned, independently scaled SDL monitor pair')
    remote = result['remote']
    expected = (HERE.parents[3]/FIXTURE).read_bytes()
    if (inputs['trial'] != 'product-display' or result['sourceRevision'] != inputs['revision']
            or result['sha256'] != pair or result['architecture'] != 'AMD64' or result['standardUser'] is not True
            or remote['sha256'] != pair or remote['revision'] != inputs['revision']
            or inputs['files']['defaults.written.yaml'] != sha256(expected).hexdigest()
            or remote['configSha256'] != sha256(expected.replace(b'language: auto', b'language: en')).hexdigest()
            or remote['configUnchanged'] is not True or type(remote['quitExit']) is not int or remote['quitExit'] != 0
            or remote['profileRemoved'] is not True or remote['pid'] <= 0 or remote['hwnd'] <= 0):
        raise ValueError('Wrong display package or incomplete draft discard')
    if (result['console'] != desktop['session'] or remote['console'] != result['console']
            or remote['session'] == result['console'] or remote['session'] <= 0
            or remote['protocol'] != 2 or remote['state'] != 0 or remote['activeInput'] is not True
            or remote['admin'] is not False or remote['sid'] != desktop['sid']
            or remote['explorer'] <= 0 or remote['explorer'] == desktop['explorer']):
        raise ValueError('Missing the separate active standard RDP session')
    low, high = remote['monitors']
    if (remote['monitorsAfter'] != remote['monitors'] or low['handle'] == high['handle']
            or not all(re.fullmatch('0x[1-9a-f][0-9a-f]*', item['handle']) for item in (low, high))
            or low['primary'] is not True or high['primary'] is not False
            or low['dpi'] != 96 or high['dpi'] != 192 or size(low['bounds']) != (1600,1000)
            or size(high['bounds']) != (2560,1600) or low['bounds'][2] != high['bounds'][0]):
        raise ValueError('Missing the two active Windows monitor bounds and measured DPIs')
    source, moved = remote['frames']
    verify_frame(source, low, remote, FIRST, SECOND)
    verify_frame(moved, high, remote, SECOND, FIRST)
    for initial, final in ((source['client'], moved['client']), (source['field']['rect'], moved['field']['rect'])):
        for a,b in zip(size(initial), size(final)):
            if abs(b-2*a) > max(4, .05*a):
                raise ValueError('Physical client or editor dimensions did not scale with the window DPI')


def console(exe, output, manifest, pair):
    if (exe != WORK/'app'/GUI or output != WORK/'result-1.json' or output.exists()
            or manifest['packageExecutables'] != pair):
        raise ValueError('Unexpected packaged editor, console output or trial media')
    api = runpy.run_path(str(HERE/'win32.py'))['Desktop']()
    protocol = runpy.run_path(str(HERE/'topology.py'))['protocol']
    session = api.pid_session(os.getpid())
    if not session or session != api.active() or protocol(api, session).get('code') != 0:
        raise RuntimeError('Expected the original Windows console')
    request, response = WORK/'display-request.json', WORK/'display-response.json'
    if request.exists() or response.exists():
        raise FileExistsError('This trial requires a fresh guest')
    nonce = secrets.token_hex(16)
    with request.with_suffix('.partial').open('x') as stream:
        json.dump(dict(nonce=nonce, console=session), stream)
    request.with_suffix('.partial').rename(request)
    deadline = time.monotonic()+300
    while not response.is_file() and time.monotonic() < deadline:
        time.sleep(.15)
    if not response.is_file() or response.stat().st_size > 65536:
        raise RuntimeError('Missing the compact display result')
    data = json.loads(response.read_bytes())
    if data['nonce'] != nonce or 'error' in data:
        raise RuntimeError('RDP display observation failed: '+str(data.get('error', 'nonce mismatch'))[:500])
    if session != api.active() or api.session_state(session)['connectionState'] != 0:
        raise RuntimeError('Console disconnected during display observation')
    with output.open('x') as stream:
        json.dump(dict(console=session, sourceRevision=manifest['sourceRevision'], sha256=pair,
                       architecture='AMD64', standardUser=True, remote=data['remote']), stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--output', type=Path)
    choice.add_argument('--remote', action='store_true')
    args = parser.parse_args()
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.sizeof(ctypes.c_void_p) != 8
            or os.environ.get('USERNAME','').lower() != 'ifw-ui' or os.environ.get('GITHUB_ACTIONS')
            or os.environ.get('COMPUTERNAME','').upper() != 'IFW-DESKTOP-QA'
            or ctypes.windll.shell32.IsUserAnAdmin() or ctypes.windll.kernel32.GetDriveTypeW(str(HERE)) != 5
            or args.exe.resolve(strict=True) != WORK/'app'/GUI):
        raise RuntimeError('Use the private standard-user x64 desktop and job DVD')
    sys.path.insert(0, str(HERE))
    manifest = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name:digest(args.exe.with_name(name)) for name in (GUI,WORKER)}
    if (manifest['mode'] != 'product-display' or pair != manifest['packageExecutables']
            or args.exe.with_name('REVISION.txt').read_text().strip() != manifest['sourceRevision']):
        raise ValueError('Expected the original product and matching display observer')
    if args.remote:
        from product_display_guest import observe
        observe(args.exe, manifest['sourceRevision'], pair)
    else:
        console(args.exe, args.output, manifest, pair)


if __name__ == '__main__':
    main()
