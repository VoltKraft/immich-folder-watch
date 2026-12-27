"""Exercise minimized Close, Explorer Restart and a pending check during Quit."""
import argparse
from contextlib import closing
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import re
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
sys.path.insert(0, str(QA))
from worker_flow import KEY, PHOTO, Peer
from windows_editor import EDITOR_HOST
from windows_tray import TRAY_NATIVE, TRAY_CONTROLS

SECOND_PHOTO = PHOTO + b'-after-restart'
SECOND_ID = 'after-restart-id'
SYSTEM_LOG_FALLBACK = ' System log unavailable. Saved in this profile.'


class RestartPeer(Peer):
    def gate(self, name):
        area = self.server.area
        (area / (name + '-entered')).touch()
        deadline = time.monotonic() + 100
        while not (area / (name + '-release')).exists():
            if time.monotonic() > deadline:
                raise TimeoutError('Timed out waiting for the desktop to release ' + name)
            time.sleep(.05)

    def do_PATCH(self):
        if self.path == '/api/albums/not-a-valid-id' and self.headers.get('x-api-key') == KEY:
            self.gate('check')
            self.server.check_releases.append('PATCH')
        super().do_PATCH()

    def do_GET(self):
        if self.path == '/api/albums' and self.headers.get('x-api-key') == KEY:
            return self.respond(200, [dict(id='saved-id', albumName='Saved'), dict(id='draft-id', albumName='edited')])
        super().do_GET()

    def do_PUT(self):
        if self.path in ('/api/albums/saved-id/assets', '/api/albums/draft-id/assets') and self.headers.get('x-api-key') == KEY:
            ids = json.loads(self.rfile.read(int(self.headers['content-length'])))['ids']
            self.server.assignments.append((self.path, ids))
            if ids == [SECOND_ID]:
                (self.server.area / 'second-assigned').touch()
            return self.respond(200, [dict(id=value, success=True) for value in ids])
        super().do_PUT()

    def accept_original(self, original):
        if original == SECOND_PHOTO:
            self.server.uploads.append(original)
            return self.respond(201, {'id': SECOND_ID})
        self.gate('upload')
        return super().accept_original(original)


def verify(result, *, version=3):
    """Explicit older versions replay the observations available at the time."""
    if type(version) is not int or version not in (1, 2, 3):
        raise ValueError('Unknown tray receipt version')
    if ('menuQuit' in result) != (version == 3):
        raise ValueError('Unexpected or missing native Quit phase')
    ui = result['ui']
    if (ui['initialWatcher'] == ui['replacementWatcher'] or ui['restartClicks'] != 2 or not ui['savedCheckStillRunning']
            or ui['draft'] != 'edited' or ui['quitExit'] != 0 or not ui['pausedAfterCheck']
            or result['assignments'] != [['/api/albums/saved-id/assets', [i]] for i in ('synthetic-photo-id', SECOND_ID)]
            or result['mappings'] != [['next.jpg', SECOND_ID], ['sample.jpg', 'synthetic-photo-id']]
            or result['uploadedSha256'] != [hashlib.sha256(p).hexdigest() for p in (PHOTO, SECOND_PHOTO)]
            or result['watchStarts'] != 2 or result['watchStops'] != 2):
        # The guest discards this synthetic profile after the run. Preserve the observed
        # counts, mappings, hashes and UI results in the diagnostic sent to the host.
        raise ValueError('The Explorer restart observations differed: ' + json.dumps(result, sort_keys=True))
    if version == 1:
        if any(key in result for key in ('trayVersion', 'pendingQuit', 'checkReleases')) or 'minimizedClose' in ui:
            raise ValueError('A current report cannot be replayed as a restart-only receipt')
        return
    if type(result.get('trayVersion')) is not int or result['trayVersion'] != version:
        raise ValueError('Missing minimized Close and pending Quit evidence')
    close = ui['minimizedClose']
    if (ui['savedCheckStillRunning'] is not True or ui['pausedAfterCheck'] is not True
            or ui['menuLabel'] != 'Restart' or result['checkReleases'] != ['PATCH']
            or type(close['hwnd']) is not int or close['hwnd'] <= 0
            or close['reopenedHwnd'] != close['hwnd'] or close['pid'] != ui['editorPid']
            or close['message'] != 'WM_CLOSE' or close['menuLabel'] != 'Open GUI'
            or not (close['draftBefore'] == close['draftAfter'] == ui['draft'])
            or not (close['hiddenWatcher'] == close['reopenedWatcher'] == ui['initialWatcher'])
            or close['checker'] != ui['checker']
            or any(close[key] is not True for key in ('minimizedAtClose', 'hiddenDuringUpload', 'restored',
                                                       'foreground', 'keyboardFocus'))):
        raise ValueError('The original minimized editor, draft, focus or worker did not survive Close and Open')
    pending = result['pendingQuit']
    verify_pending(result, pending)
    if 'secondaryOpen' in pending['ui'] or 'menuLabel' in pending['ui']:
        raise ValueError('The editor Quit phase cannot use the tray')
    if version == 3:
        menu = result['menuQuit']
        verify_pending(result, menu)
        if menu['yamlSha256'] == pending['yamlSha256'] or menu['ui']['editorPid'] == pending['ui']['editorPid']:
            raise ValueError('Expected another private profile and editor for native Quit')
        verify_secondary(menu['ui'])


def verify_secondary(ui):
    activation = ui['secondaryOpen']
    pids = [ui[key] for key in ('editorPid', 'checker', 'watcher', 'explorerPid')]
    pids.extend(activation[key] for key in ('quietPid', 'secondaryPid'))
    if (ui['menuLabel'] != 'Quit'
            or any(type(pid) is not int or pid <= 0 for pid in pids) or len(set(pids)) != len(pids)
            or any(type(activation[key]) is not int or activation[key] != 0 for key in ('quietExit', 'secondaryExit'))
            or any(type(activation[key]) is not int or activation[key] <= 0
                   for key in ('hwnd', 'reopenedHwnd', 'pid', 'hiddenWatcher', 'checker'))
            or activation['hwnd'] != activation['reopenedHwnd'] or activation['pid'] != ui['editorPid']
            or activation['hiddenWatcher'] != ui['watcher'] or activation['checker'] != ui['checker']
            or activation['hiddenAfterBackground'] is not True or activation['restored'] is not True):
        raise ValueError('Missing retained editor across background launch, ordinary launch and native Quit')


def verify_pending(result, pending):
    ui = result['ui']
    quit_ui = pending['ui']
    if (any(pending[key] != result[key] for key in ('sourceRevision', 'architecture', 'sha256'))
            or type(ui['sessionId']) is not int or ui['sessionId'] <= 0
            or any(row['standardUser'] is not True or not re.fullmatch('[a-f0-9]{64}', row['yamlSha256'])
                   for row in (result, pending))
            or pending['yamlSha256'] == result['yamlSha256']
            or pending['checkReleases'] != ['PATCH']
            or any(type(pending[key]) is not int or pending[key] != 1 for key in ('watchStarts', 'watchStops'))
            or type(quit_ui['sessionId']) is not int
            or any(pending[key] != [] for key in ('assignments', 'mappings', 'uploadedSha256'))
            or any(quit_ui[key] != ui[key] for key in ('sessionId', 'explorerPid'))
            or quit_ui['editorPid'] == ui['editorPid']
            or any(quit_ui[key] is not True for key in ('watcherStoppedBeforeRelease', 'editorWaiting', 'checkerWaiting'))
            or any(type(quit_ui[key]) is not int or quit_ui[key] != 0 for key in ('watcherExit', 'checkerExit', 'quitExit'))):
        raise ValueError('The editor did not drain its pending check in the original console session')
    for data, roles in ((ui, ('editorPid', 'checker', 'initialWatcher', 'replacementWatcher', 'explorerPid')),
                        (quit_ui, ('editorPid', 'checker', 'watcher', 'explorerPid'))):
        pids = [data[role] for role in roles]
        if len(set(pids)) != len(roles) or any(type(pid) is not int or pid <= 0 for pid in pids):
            raise ValueError('Missing distinct editor, shell and worker identities')


def observer_script():
    return ("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
            + TRAY_NATIVE + TRAY_CONTROLS + EDITOR_HOST + (HERE/'tray_restart.ps1').read_text(encoding='ascii'))


def observe(editor, area, phase):
    worker = editor.with_name('immich-folder-watch-worker.exe')
    revision = editor.with_name('REVISION.txt').read_text().strip()
    media, profile = area/'photos', area/'profile'
    media.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(editor),
               IFW_RESTART_AREA=str(area), IFW_RESTART_PHASE=phase)

    def invoke(verb, draft=None):
        return json.loads(subprocess.run([worker, '--profile', profile, verb], env=env, text=True, encoding='utf-8',
                          input=json.dumps(draft) if draft is not None else '', capture_output=True, check=True, timeout=30).stdout)

    (area/'photo-input').write_bytes(PHOTO)
    (area/'second-photo-input').write_bytes(SECOND_PHOTO)
    with ThreadingHTTPServer(('127.0.0.1', 0), RestartPeer) as peer:
        peer.area, peer.uploads, peer.assignments, peer.rejected_key_requests = area, [], [], 0
        peer.check_releases = []
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            draft = invoke('describe')
            draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                         localization=dict(draft['localization'], language='en'), maxBatchSize=1, batchIntervalSeconds=1,
                         sources=[dict(path=str(media), albumName='Saved', mode='uploadAll', extensions=['.jpg'])])
            saved = invoke('save',draft)
            yaml = (profile/'active/config.yaml').read_bytes()
            observer = area/'observe.ps1'
            observer.write_text(observer_script(), encoding='utf-8-sig')
            done = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',observer],
                                  env=env, capture_output=True, timeout=180 if phase == 'restart' else 90)
            if done.returncode:
                raise RuntimeError(phase + ': ' + done.stderr.decode('utf-8','replace')[-3200:])
            ui = json.loads(done.stdout.decode('utf-8-sig'))
        finally:
            for name in ('check','upload'):
                (area/(name+'-release')).touch()
            peer.shutdown()
            thread.join()
        if yaml != (profile/'active/config.yaml').read_bytes() or saved['revision'] != invoke('describe')['revision']:
            raise ValueError('The private settings changed during ' + phase)
        with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
            mappings = [list(row) for row in db.execute('select relative_path, asset_id from sync_entries order by relative_path')]
        lines = [line.removesuffix(SYSTEM_LOG_FALLBACK) for line in invoke('logs')['activity']]
        result = dict(sourceRevision=revision, architecture=platform.machine(), standardUser=True, ui=ui,
                      sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (worker,editor)},
                      assignments=[[route, ids] for route, ids in peer.assignments], mappings=mappings,
                      uploadedSha256=[hashlib.sha256(data).hexdigest() for data in peer.uploads],
                      yamlSha256=hashlib.sha256(yaml).hexdigest(), checkReleases=peer.check_releases,
                      watchStarts=sum(s.endswith('Folder monitoring started.') for s in lines),
                      watchStops=sum(s.endswith('Folder monitoring stopped.') for s in lines))
        return result


def trial(editor, area):
    result = observe(editor, area, 'restart')
    second = area / 'pending-quit'
    second.mkdir()
    third = area / 'menu-quit'
    third.mkdir()
    result.update(trayVersion=3, pendingQuit=observe(editor, second, 'pending-quit'),
                  menuQuit=observe(editor, third, 'menu-quit'))
    verify(result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--consumer', action='store_true')
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64' or ctypes.sizeof(ctypes.c_void_p) != 8
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui' or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA'
            or args.output.parent != Path('C:/ifw-ui') or ctypes.windll.shell32.IsUserAnAdmin()):
        parser.error('Run in the local standard-user Windows x64 test session')
    editor = args.editor.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-tray-restart-') as name:
        result = trial(editor, Path(name).resolve())
    if args.consumer:
        result['jobNotebook'] = runpy.run_path(str(QA.parent/'desktop-consumer/windows_trial.py'))['run'](editor)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
