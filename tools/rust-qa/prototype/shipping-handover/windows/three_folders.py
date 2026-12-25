"""Check the three saved folder modes on a fresh Windows desktop with a real Immich server."""
import argparse
from contextlib import closing
import ctypes
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
GUEST = runpy.run_path(str(HERE/'real_immich_guest.py'))
MODES = {'all': ('uploadAll', 'QA All'), 'new': ('uploadNew', 'QA New'), 'mirror': ('sync', 'QA Mirror')}
INITIAL = {'all-initial.png', 'mirror-initial.png'}
RESUMED = INITIAL | {'all-paused.png', 'mirror-paused.png'}
LIVE = RESUMED | {'new-live.png'}
MAPPED = dict(initial=INITIAL, stopped=INITIAL, paused=INITIAL, resumed=RESUMED, live=LIVE, restart=LIVE)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def database(profile):
    with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        rows = [dict(r) for r in db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
        clocks = [r[0] for r in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
    return rows, clocks


def snapshot(profile, folders, worker, env, photos, phase):
    end = time.monotonic() + 85
    while True:
        rows, clocks = database(profile)
        names = {r['relative_path'] for r in rows}
        if names == MAPPED[phase] and len(rows) == len(names) and len(clocks) == 1 and clocks[0]:
            break
        if not names.issubset(MAPPED[phase]) or time.monotonic() >= end:
            raise RuntimeError(f'{phase} mapping mismatch, actual {sorted(names)}, expected {sorted(MAPPED[phase])}')
        time.sleep(.2)
    raw = subprocess.check_output([worker, '--profile', profile, 'describe'], env=env, timeout=30)
    state = json.loads(raw)
    assert state['lastSuccessfulSync'] == clocks[0] and state['serverUrl'] == env['IFW_TRIAL_URL'] and state['hasApiKey']
    settings = [{k: s[k] for k in ('path', 'mode', 'albumName')} for s in state['sources']]
    assert settings == [dict(path=str(folder), mode=MODES[k][0], albumName=MODES[k][1]) for k, folder in folders.items()], settings
    files, mapped = {}, {}
    for role, folder in folders.items():
        for path in folder.glob('*.png'):
            assert path.name.split('-')[0] == role and path.name not in files
            st = path.stat()
            digest = sha(path)
            assert digest == photos[path.name] and st.st_ino
            files[path.name] = dict(sha256=digest, fileId=st.st_ino, bytes=st.st_size, mtimeNs=st.st_mtime_ns)
    assert len({f['fileId'] for f in files.values()}) == len(files)
    expected = set(names) | {'new-initial.png'}
    if phase not in ('initial', 'stopped'):
        expected.update(('all-paused.png', 'new-paused.png'))
    assert set(files) == expected, (phase, set(files), expected)
    for row in rows:
        name = row['relative_path']
        role = name.split('-')[0]
        assert row['source_path'] == str(folders[role]) and row['album_name'] == MODES[role][1]
        assert row['asset_id'] and (row['direction'], row['status']) == (int(role == 'mirror'), 0)
        assert row['file_size'] == files[name]['bytes'] and row['last_synchronized_at_utc']
        mapped[name] = dict(**row, assetId=row['asset_id'], sha256=files[name]['sha256'], fileId=files[name]['fileId'])
    return dict(rows=mapped, files=files, clock=clocks[0], configRevision=state['revision'], settings=settings)


def trial(work, server, spec, editor, worker, disc):
    folders = {role: work / title for role, title in [('all', 'All inbox'), ('new', 'New inbox'), ('mirror', 'Album mirror')]}
    data = work/'Local App Data'
    profile = data/'immich-folder-watch-prototype'
    for folder in (*folders.values(), data):
        folder.mkdir()
    def add(name):
        source = disc/name
        assert sha(source) == spec['photoSha256'][name]
        dest = folders[name.split('-')[0]]/name
        assert not dest.exists()
        shutil.copyfile(source, dest)
    add('all-initial.png')
    add('new-initial.png')

    url = f'http://127.0.0.1:{server.server_port}/api'
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(LOCALAPPDATA=str(data), NO_PROXY='127.0.0.1', IFW_MODE_AREA=str(work), IFW_EDITOR_PROFILE=str(profile),
               IFW_EDITOR_EXE=str(editor), IFW_TRIAL_URL=url, IFW_TRIAL_KEY=GUEST['MARKER'],
               IFW_TRIAL_PHOTO=str(folders['all']/'all-initial.png'), IFW_FIRST_FUNCTIONS_ONLY='1',
               IFW_FIRST_CONTROLS=str(HERE/'first_immich_controls.ps1'),
               **{'IFW_MODE_'+k.upper():str(v) for k,v in folders.items()})
    if 'runtimeControl' in spec:
        env['IFW_PORTABLE_LAUNCHER'] = str(editor.with_name('Start-Immich-Folder-Watch.exe'))
    relocation = 'portableUpdate' in spec
    if relocation:
        old = Path(shutil.copytree(Path(r'C:\ifw-ui\runtime-control'), work/'Original portable version'))
        assert (old/'REVISION.txt').read_text('ascii').strip() == spec['portableUpdate']['controlRevision']
        assert {k:sha(old/k) for k in spec['portableUpdate']['controlExecutables']} == spec['portableUpdate']['controlExecutables']
        env.update(IFW_UPDATE_EDITOR=str(editor), IFW_PORTABLE_UPDATE=str(HERE/'portable_update.ps1'))
    script = work/'observe.ps1'
    controls = runpy.run_path(str(PROTO/'windows_editor.py'))['EDITOR_INPUT']
    script.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
                      + controls + (HERE/'launch_controls.ps1').read_text('ascii')
                      + (HERE/'three_folders.ps1').read_text('utf-8'), encoding='utf-8-sig')

    routes, inventories, results, sessions = [], [], {}, []
    def forwarded(method, fullpath, request, reply):
        route = urlsplit(fullpath).path
        routes.append((method, route, reply['status']))
        if method == 'POST' and route == '/api/search/metadata' and 200 <= reply['status'] < 300:
            inventories.extend(json.loads(request).get('albumIds', []))
    server.after_forward = forwarded
    pause_seconds, published = None, None
    def verify_host(stage):
        assert server.exchange(dict(check=stage, snapshot=results[stage])) == {'verified':stage}, stage
    phases = ('initial', 'stopped', 'paused', 'resumed')
    sessions_to_run = [('configure', (*phases, 'live')), ('restart', ('restart',))]
    if relocation:
        sessions_to_run = [('configure', phases), ('update', ()), ('login', ('live',)), ('restart', ('restart',))]
    runtime = spec.get('portableUpdate', spec.get('runtimeControl', {}))
    for session, steps in sessions_to_run:
        app = old/editor.name if relocation and session == 'configure' else editor
        env['IFW_SYSTEM_UCRT'] = '1' if app == editor and runtime.get('systemUcrt') else '0'
        if relocation:
            env.update(IFW_EDITOR_EXE=str(app), IFW_PORTABLE_LAUNCHER=str(app.with_name('Start-Immich-Folder-Watch.exe')))
        reads = len(inventories)
        out, err = work/(session+'.out'), work/(session+'.err')
        with out.open('wb') as stdout, err.open('wb') as stderr, subprocess.Popen(
                ['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',script],
                stdout=stdout, stderr=stderr, cwd=work, env=dict(env, IFW_TRIAL_PHASE=session)) as observer:
            try:
                for phase in steps:
                    end = time.monotonic() + 130
                    while not (work/(phase+'.request')).exists():
                        if observer.poll() is not None or time.monotonic() >= end:
                            raise RuntimeError(f'{phase} UI observation failed: {err.read_text("utf-8",errors="replace")[-2400:]}')
                        time.sleep(.2)
                    if phase == 'paused':
                        quiet = len(routes)
                        add('all-paused.png')
                        add('new-paused.png')
                        published = server.exchange({'publishRemote': True})['assetId']
                        started = time.monotonic()
                        time.sleep(3)
                        pause_seconds = time.monotonic() - started
                        assert len(routes) == quiet, routes[quiet:]
                    if phase == 'live':
                        add('new-live.png')
                    results[phase] = snapshot(profile, folders, app.with_name(worker.name), env, spec['photoSha256'], phase)
                    if phase != 'restart':
                        verify_host(phase)
                    ack = work/(phase+'.pending')
                    ack.write_text(json.dumps({'clock': results[phase]['clock']}), encoding='ascii')
                    ack.replace(work/(phase+'.json'))
                observer.wait(timeout=120 if session == 'update' else 55)
                if observer.returncode:
                    raise RuntimeError(f'{session} UI failed: {err.read_text("utf-8",errors="replace")[-2400:]}')
            finally:
                if observer.poll() is None:
                    # Release a waiting observer so its finally block closes its test-owned editor.
                    for phase in steps:
                        path = work/(phase+'.json')
                        if not path.exists():
                            path.write_text('{"clock":"missing test checkpoint"}', encoding='ascii')
                    try:
                        observer.wait(timeout=35)
                    except subprocess.TimeoutExpired:
                        observer.kill()
        sessions.append(json.loads(out.read_bytes()))
        if session == 'restart':
            assert len(inventories) > reads, 'Restart did not read the mirror album'
            verify_host('restart')
    verify_processes(sessions)
    assert results['initial'] == results['stopped']
    assert results['stopped']['rows'] == results['paused']['rows']
    assert results['stopped']['clock'] == results['paused']['clock'] < results['resumed']['clock'] < results['live']['clock']
    assert results['live'] == results['restart']
    assert results['resumed']['rows']['mirror-paused.png']['assetId'] == published
    for left, right in zip(results.values(), list(results.values())[1:]):
        assert left['settings'] == right['settings'] and left['configRevision'] == right['configRevision']
        assert all(right['rows'][k] == v for k,v in left['rows'].items())
        assert all(right['files'][k] == v for k,v in left['files'].items())
    return dict(observations=results, sessions=sessions, publishedWhileStopped=published,
                observedPauseSeconds=pause_seconds, restartInventoryReads=len(inventories)-reads)


def verify_processes(sessions, *, allow_legacy=False):
    # Older sealed media recorded only PIDs. Keep their original stricter PID check.
    legacy = allow_legacy and all(
        'editorStart' not in session and 'workerStarts' not in session for session in sessions)

    def identity(pid, start):
        assert type(pid) is int and pid > 0
        if not legacy:
            assert start.endswith('Z')
            datetime.fromisoformat(start)
        return pid, start

    editors = set()
    workers = set()
    for index, session in enumerate(sessions):
        assert type(session['exit']) is int and session['exit'] == 0
        ids = session['workerPids']
        starts = [None] * len(ids) if legacy else session['workerStarts']
        assert len(ids) == len(starts) == (2 if index == 0 else 1)
        editors.add(identity(session['editorPid'], None if legacy else session['editorStart']))
        for pid, start in zip(ids, starts):
            assert pid != session['editorPid']
            workers.add(identity(pid, start))
    assert len(editors) == len(sessions) and len(workers) == len(sessions) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui'):
        parser.error('Run in the dedicated standard Windows x64 desktop session.')
    editor = args.editor.resolve(strict=True)
    worker = editor.with_name('immich-folder-watch-worker.exe')
    disc = Path(HERE.anchor)
    spec = json.loads((disc/'manifest.json').read_bytes())
    revision = editor.with_name('REVISION.txt').read_text('ascii').strip()
    digests = {exe.name:sha(exe) for exe in (editor, worker)}
    assert spec['mode'] == 'three-folders' and spec['sourceRevision'] == revision and spec['packageExecutables'] == digests
    prereq = None
    if 'runtimeControl' in spec:
        runtime = runpy.run_path(str(HERE/'portable_runtime.py'))
        if spec['runtimeControl'].get('systemUcrt'):
            prereq = dict(before=runtime['observe_ucrt'](editor, spec))
        else:
            prereq = runtime['install_after_cancel'](editor, spec)
    if 'portableUpdate' in spec:
        prereq = runpy.run_path(str(HERE/'portable_runtime.py'))['install'](spec['portableUpdate'])
    with GUEST['bridge'](fresh=True) as server:
        if 'portableUpdate' in spec:
            # The next Windows login opens this same profile on the disposable NTFS disk.
            work = Path(tempfile.mkdtemp(prefix='ifw-portable-update-', dir=args.output.parent))
            report = trial(work, server, spec, editor, worker, disc)
            if spec['portableUpdate'].get('checkLoginPeer'):
                report['loginPeerPort'] = server.server_port
            report['profile'] = str(work/'Local App Data/immich-folder-watch-prototype')
        else:
            with tempfile.TemporaryDirectory(prefix='ifw-three-modes-') as name:
                report = trial(Path(name).resolve(), server, spec, editor, worker, disc)
    if 'portableUpdate' in spec and 'consumerSha256' in spec:
        # Keep the application directory identical to the extracted product ZIP.
        try:
            with tempfile.TemporaryDirectory(prefix='paired-notebook-') as name:
                pair = Path(name)
                for binary in (editor, worker, args.output.parent/'job-notebook.exe'):
                    dest = pair/binary.name
                    shutil.copyfile(binary, dest)
                    expected = spec['consumerSha256'] if binary.name == 'job-notebook.exe' else digests[binary.name]
                    assert sha(dest) == expected
                consumer = runpy.run_path(str(PROTO.parent/'desktop-consumer/windows_trial.py'))
                report['jobNotebook'] = dict(passed=True, report=consumer['run'](pair/editor.name))
        except Exception as error:
            report['jobNotebook'] = dict(passed=False, error=str(error))
    if spec.get('runtimeControl', {}).get('systemUcrt'):
        prereq['after'] = runtime['observe_ucrt'](editor, spec)
    if prereq is not None:
        report['runtimePrerequisite'] = prereq
    report.update(sourceRevision=revision, packageSha256=spec['packageSha256'], sha256=digests,
                  standardUser=True, architecture=platform.machine())
    args.output.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
