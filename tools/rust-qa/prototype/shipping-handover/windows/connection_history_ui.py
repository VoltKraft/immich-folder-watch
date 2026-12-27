"""Reopen an ordinary Windows editor's saved connection history after a loopback outage."""
import argparse
from contextlib import closing, contextmanager
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading


HERE = Path(__file__).resolve().parent
PROTOTYPE = HERE.parents[1]
ROUTES = ('/api/server/ping', '/api/server-info/ping', '/api/server-info')


@contextmanager
def receiver(area, fixture):
    class Peer(fixture['Peer']):
        def do_GET(self):
            if self.path not in ROUTES:
                return super().do_GET()
            stage = next((name for name in ('restarted', 'recovered', 'outage')
                          if (area / name).is_file()), 'initial')
            authenticated = self.headers.get('x-api-key') == fixture['KEY']
            status = 503 if stage == 'outage' else 200
            with self.server.lock:
                self.server.probes.append(dict(stage=stage, path=self.path,
                                              status=status, authenticated=authenticated))
            self.respond(status, {} if status == 503 else {'res': 'pong'})

    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
        peer.uploads, peer.rejected_key_requests, peer.probes = [], 0, []
        peer.lock = threading.Lock()
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def observe(area, env, phase):
    ps = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    done = subprocess.run([ps, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                           '-File', area / 'observe.ps1'], env=dict(env, IFW_HISTORY_PHASE=phase),
                          capture_output=True, encoding='utf-8', errors='replace', timeout=200)
    if done.returncode:
        raise RuntimeError(f'{phase} editor observation failed: {done.stderr.strip()}')
    return json.loads(done.stdout)


def trial(editor, area, details=False):
    worker = editor.with_name('immich-folder-watch-worker.exe').resolve(strict=True)
    revision = editor.with_name('REVISION.txt').read_text(encoding='ascii').strip()
    profile, media = area / 'profile', area / 'empty inbox'
    media.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', IFW_EDITOR_PROFILE=str(profile),
               IFW_EDITOR_EXE=str(editor), IFW_HISTORY_AREA=str(area))
    fixture = runpy.run_path(str(PROTOTYPE / 'worker_flow.py'))
    host = runpy.run_path(str(PROTOTYPE / 'windows_editor.py'))['EDITOR_HOST']
    script = ("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
              + host + (HERE / 'connection_history_ui.ps1').read_text(encoding='ascii'))
    (area / 'observe.ps1').write_text(script, encoding='utf-8-sig')

    def invoke(verb, draft=None):
        run = subprocess.run([worker, '--profile', profile, verb], env=env, text=True, encoding='utf-8',
                             input=json.dumps(draft) if draft is not None else '', capture_output=True,
                             timeout=30, check=True)
        return json.loads(run.stdout)

    if details:
        sys.path.insert(0, str(PROTOTYPE))
        import connection_details
        observer = HERE / 'connection_details_ui.ps1'
        (area / observer.name).write_bytes(observer.read_bytes())
        with connection_details.receiver(area / 'recovered') as peer:
            connection_details.prepare(invoke, peer, media, 'en')
            ui = observe(area, dict(env, IFW_TEST_KEY=fixture['KEY'],
                                    IFW_PRIVATE_RESPONSE=connection_details.PRIVATE_BODY), 'overview')
            result = connection_details.verify(invoke, profile, peer, media, ui.pop('outage'), ui.pop('recovery'))
        result.update(sourceRevision=revision, windows=platform.version(), architecture=platform.machine(),
                      standardUser=True, language='en', ui=ui,
                      sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (editor, worker)})
        return result

    with receiver(area, fixture) as peer:
        draft = invoke('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                     apiKey=fixture['KEY'], batchIntervalSeconds=180,
                     logging=dict(draft['logging'], target='eventLog', level='information'),
                     localization=dict(draft['localization'], language='en'),
                     sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
        saved = invoke('save', draft)
        if saved['logging']['target'] != 'eventLog' or invoke('logs')['viewer']['target'] != 'activity':
            raise RuntimeError('This trial requires an unregistered Event Log and the private session viewer')
        first = observe(area, env, 'live')
        (area / 'originals.json').write_text(json.dumps(first['entries']), encoding='ascii')
        (area / 'restarted').touch()
        second = observe(area, env, 'restart')
        if (first['editorPid'] == second['editorPid'] or first['watcherPid'] == second['watcherPid']
                or first['entries'] != second['entries']):
            raise AssertionError('The reopened editor did not recover the original watcher history')
        probes = peer.probes.copy()
        failures = [p for p in probes if p['stage'] == 'outage']
        if [(p['path'], p['status'], p['authenticated']) for p in failures] != [(r, 503, True) for r in ROUTES]:
            raise AssertionError(f'Unexpected requests during the induced outage: {failures}')
        for stage in ('initial', 'recovered', 'restarted'):
            if not any(p == dict(stage=stage, path=ROUTES[0], status=200, authenticated=True) for p in probes):
                raise AssertionError(f'Missing authenticated healthy probe during {stage}')
        state = invoke('describe')
        if (peer.uploads or list(media.iterdir()) or state['lastSuccessfulSync'] is not None
                or state['revision'] != saved['revision']
                or not all(state['activity'].count(row) == 1 for row in first['entries'])):
            raise AssertionError('Unexpected transfer, profile change, or missing persisted connection history')
        with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
            mappings, clocks = db.execute('SELECT (SELECT count(*) FROM sync_entries),'
                                          ' (SELECT count(*) FROM sync_account_status)').fetchone()
        if mappings or clocks:
            raise AssertionError('Empty inbox acquired a transfer mapping or an account clock')
        return dict(sourceRevision=revision, windows=platform.version(), architecture=platform.machine(),
                    standardUser=True, sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                               for p in (editor, worker)},
                    first=first, reopened=second, probes=probes, uploadCount=len(peer.uploads),
                    mappings=mappings, accountClocks=clocks, lastSuccessfulSync=state['lastSuccessfulSync'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--connection-details', action='store_true')
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64'
            or ctypes.windll.shell32.IsUserAnAdmin()):
        parser.error('run this trial from a standard user desktop on Windows x64')
    editor = args.editor.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-history-ui-') as name:
        result = trial(editor, Path(name).resolve(), args.connection_details)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
