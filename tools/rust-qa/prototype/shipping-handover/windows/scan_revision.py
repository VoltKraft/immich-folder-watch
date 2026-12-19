"""Observe which saved source a Windows desktop scans after an external profile edit."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess

HERE = Path(__file__).resolve().parent
OLD = 'shown-original.png'
NEW = 'external-original.png'


def guest_trial(work, profile, server, spec, env, run_ps, describe):
    gui = Path(env['IFW_EDITOR_EXE'])
    worker = gui.with_name('immich-folder-watch-worker.exe')
    folders = [work / name for name in ('Displayed source', 'Externally saved source')]
    for folder in folders:
        folder.mkdir()
    script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT']
              + (HERE / 'launch_controls.ps1').read_text('ascii')
              + (HERE / 'scan_revision.ps1').read_text('ascii'))

    def save_source(path):
        draft = describe()
        draft.update(serverUrl=env['IFW_TRIAL_URL'], apiKey=env['IFW_TRIAL_KEY'], allowInsecureHttp=True,
                     batchIntervalSeconds=30, sources=[dict(path=str(path), mode='uploadAll', extensions=['.png'])])
        saved = subprocess.run([worker, '--profile', profile, 'save'], input=json.dumps(draft), capture_output=True,
                               encoding='utf-8', timeout=20, check=True)
        return json.loads(saved.stdout)['revision']

    def open_editor():
        return subprocess.Popen([gui, '--profile', profile], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ui(phase):
        args = dict(env, IFW_SCAN_PHASE=phase, IFW_SCAN_CASE=spec['scanRevision'], IFW_SCAN_A=str(folders[0]),
                    IFW_SCAN_B=str(folders[1]), IFW_EDITOR_PID=str(app.pid))
        return run_ps(script, env=args, timeout=100)

    evidence = {}
    files = [folders[0] / OLD, folders[1] / NEW]
    config = profile / 'active/config.yaml'
    db_uri = (profile / 'active/sync-state.db').as_uri() + '?mode=ro'

    def snapshot(phase, visible):
        state = describe()
        source, = state['sources']
        assert source['path'] == str(folders[1]) and state['revision'] == saved_b
        assert hashlib.sha256(config.read_bytes()).hexdigest() == saved_b
        with closing(sqlite3.connect(db_uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(r) for r in db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
        empty = phase == 'baseline' or spec['scanRevision'] == 'fixed' and phase in ('stale', 'reload')
        if empty:
            assert not rows and not state['lastSuccessfulSync']
        else:
            row, = rows
            assert row['source_path'] == str(folders[1]) and row['relative_path'] == NEW
            assert row['status'] == row['direction'] == 0 and state['lastSuccessfulSync']
        originals = {p.name: dict(id=p.stat().st_ino, sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files}
        assert all(v['id'] and v['sha256'] == spec['files'][n] for n, v in originals.items())
        snap = dict(revision=saved_b, rows=rows, clock=state['lastSuccessfulSync'], originals=originals)
        assert server.exchange(dict(check=phase, snapshot=snap)) == {'verified': phase}
        evidence[phase] = dict(ui=visible, snapshot=snap)

    saved_a = save_source(folders[0])
    app = open_editor()
    try:
        shown = ui('prepare')
        saved_b = save_source(folders[1])
        assert saved_a != saved_b
        for path in files:
            shutil.copyfile(HERE / path.name, path)
        snapshot('baseline', shown)
        snapshot('stale', ui('stale'))
        if spec['scanRevision'] == 'fixed':
            snapshot('reload', ui('reload'))
            snapshot('scan', ui('scan'))
        ui('quit')
        assert app.wait(timeout=10) == 0
        app = open_editor()
        restarted = ui('restart')
        ui('quit')
        assert app.wait(timeout=10) == 0 and restarted['editorPid'] != shown['editorPid']
        snapshot('restart', restarted)
    finally:
        if app.poll() is None:
            app.kill()
            app.wait(timeout=10)
    latest = 'scan' if spec['scanRevision'] == 'fixed' else 'stale'
    assert evidence[latest]['snapshot'] == evidence['restart']['snapshot']
    assert all(record['ui']['window'] == shown['window'] for phase, record in evidence.items() if phase != 'restart')
    assert all(record['snapshot']['originals'] == evidence['baseline']['snapshot']['originals']
               for record in evidence.values())
    return dict(scanCase=spec['scanRevision'], displayedRevision=saved_a, externallySavedRevision=saved_b,
                phases=evidence)


class ScanRevision:
    def __init__(self, api, key, out, case, inventory):
        self.api, self.key, self.out, self.case, self.inventory = api, key, out, case, inventory
        self.phases = ['baseline', 'stale'] + (['reload', 'scan'] if case == 'fixed' else []) + ['restart']
        self.seen_requests = 0

    def check(self, phase, snap, uploads, requests):
        calls = requests[self.seen_requests:]
        self.seen_requests = len(requests)
        assets = self.inventory(self.api, self.key)
        empty = phase == 'baseline' or self.case == 'fixed' and phase in ('stale', 'reload')
        if empty:
            assert not assets and not uploads and not snap['rows']
            if phase != 'baseline':
                assert not calls, calls
        else:
            asset, = assets
            upload, = uploads
            row, = snap['rows']
            assert asset['id'] == upload['id'] == row['asset_id'] and upload['status'] == 201
            assert asset['originalFileName'] == row['relative_path'] == NEW
            body = self.api.call('GET', '/assets/' + asset['id'] + '/original', headers={'x-api-key': self.key}, raw=True)
            assert body == (self.out / NEW).read_bytes() and body != (self.out / OLD).read_bytes()
        return dict(assets=[dict(id=a['id'], filename=a['originalFileName']) for a in assets],
                    requests=calls, totalOriginalUploads=len(uploads))
