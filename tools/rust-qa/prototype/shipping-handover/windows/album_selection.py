"""Verify an existing NTFS mirror after applying another Immich album in the ordinary Windows editor."""
import argparse
import base64
from contextlib import closing
import ctypes
from datetime import datetime
import hashlib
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
import time
from urllib.parse import urlsplit
from uuid import UUID


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
TITLES = ('Original album', 'Second album')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def ntfs(path):
    name = ctypes.create_unicode_buffer(32)
    if not ctypes.windll.kernel32.GetVolumeInformationW(
            path.anchor, None, 0, None, None, None, name, len(name)):
        raise ctypes.WinError()
    assert name.value == 'NTFS', name.value
    return name.value


def history(database):
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True, timeout=1)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        mapped = [dict(r) for r in db.execute('SELECT rowid, * FROM sync_entries')]
        clocks = [r[0] for r in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
    return mapped, clocks


def read_fixture(server):
    fixture = server.exchange({'albumSelection': 'fixture'})
    assert set(fixture['albums']) == set(TITLES) and len(set(fixture['albums'].values())) == 2
    for identifier in [*fixture['albums'].values(), fixture['assetId']]:
        assert str(UUID(identifier)) == identifier
    assert fixture['filename'] == 'shared-photo.png' and re.fullmatch('[a-f0-9]{64}', fixture['sha256'])
    return fixture


def verify_sessions(sessions):
    def identity(pid, start):
        assert type(pid) is int and pid > 0 and start.endswith('Z')
        datetime.fromisoformat(start)
        return pid, start
    editors, workers = set(), set()
    for session, steps in zip(sessions, ({'initial','applied'}, {'restart'}), strict=True):
        assert type(session['exit']) is int and session['exit'] == 0
        assert set(session['workers']) == set(session['workerStarts']) == steps
        editors.add(identity(session['editorPid'], session['editorStart']))
        workers.update(identity(pid,session['workerStarts'][stage]) for stage,pid in session['workers'].items())
    assert len(editors) == 2 and len(workers) == 3


def exercise(editor, worker, server, marker, work):
    fixture = read_fixture(server)
    profile, folder, data = work/'profile', work/'Album mirror', work/'Local App Data'
    folder.mkdir()
    profile.mkdir()
    data.mkdir()
    filesystem = ntfs(folder)
    photo = folder/fixture['filename']
    database = profile/'active/sync-state.db'
    url = f'http://127.0.0.1:{server.server_port}/api'
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', LOCALAPPDATA=str(data), IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(editor),
               IFW_TRIAL_PHOTO=str(photo), IFW_SELECTION_AREA=str(work), IFW_FIRST_FUNCTIONS_ONLY='1',
               IFW_FIRST_CONTROLS=str(HERE/'first_immich_controls.ps1'))
    def command(action, value=None):
        body = json.dumps(value).encode() if value is not None else None
        return json.loads(subprocess.run([worker, '--profile', profile, action], input=body,
                                         capture_output=True, check=True, timeout=30, env=env).stdout)

    draft = command('describe')
    draft.update(serverUrl=url, apiKey=marker, allowInsecureHttp=True,
                 localization=dict(draft['localization'], language='en'),
                 sources=[dict(path=str(folder), albumName=TITLES[0], mode='sync', extensions=['.png'])])
    saved = command('save', draft)
    assert saved['sources'][0]['albumName'] == TITLES[0] and not photo.exists()
    requests, uploads, mutations = [], [], []

    def forwarded(method, fullpath, body, reply):
        path, status = urlsplit(fullpath).path, reply['status']
        record = dict(method=method, path=path, status=status)
        if method == 'GET' and path.endswith('/original') and 200 <= status < 300:
            data = base64.b64decode(reply['body'], validate=True)
            record.update(originalSha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        if method == 'POST' and path == '/api/search/metadata' and 200 <= status < 300:
            record['albums'] = json.loads(body).get('albumIds', [])
        if method == 'POST' and path == '/api/assets' and b'name="assetData"' in body:
            uploads.append(record)
        if method != 'GET' and 200 <= status < 300 and (method, path) != ('POST','/api/search/metadata'):
            mutations.append(record)
        requests.append(record)

    server.after_forward = forwarded
    source = runpy.run_path(str(PROTO/'windows_editor.py'))['EDITOR_HOST']
    script = work/'observe.ps1'
    script.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
                      + source + (HERE/'launch_controls.ps1').read_text('ascii')
                      + (HERE/'album_selection.ps1').read_text('ascii'), encoding='utf-8-sig')
    checks, sessions = {}, []
    def confirm(stage, count):
        reply = server.exchange({'albumSelection':stage, 'assetId':fixture['assetId'], 'sha256':fixture['sha256']})
        assert reply == {'verified':stage, 'originalReads':count}
        return reply

    def checkpoint(stage, proc, start):
        title = TITLES[int(stage != 'initial')]
        expected_reads = 1 if stage == 'initial' else 2
        end = time.monotonic() + 85
        while time.monotonic() < end:
            if proc.poll() is not None:
                raise RuntimeError(f'Editor observer exited before the {stage} checkpoint')
            if (work/(stage+'.request')).is_file() and photo.is_file():
                mapped, clocks = history(database)
                if (len(mapped) == 1 and mapped[0]['album_name'] == title and len(clocks) == 1 and clocks[0]
                        and any(fixture['albums'][title] in r.get('albums', []) for r in requests[start:])):
                    break
            time.sleep(.15)
        else:
            raise RuntimeError(f'Timed out waiting for the {stage} editor, original, inventory and SQLite row')
        row, = mapped
        clock, = clocks
        stat = photo.stat()
        file = dict(fileId=str(stat.st_ino), device=stat.st_dev, mtimeNs=str(stat.st_mtime_ns),
                    bytes=stat.st_size, sha256=sha(photo))
        assert stat.st_ino and file['sha256'] == fixture['sha256'] and row['file_size'] == stat.st_size
        assert (row['relative_path'],row['asset_id'],row['direction'],row['status']) == (photo.name,fixture['assetId'],1,0)
        assert row['source_path'] == str(folder) and row['last_synchronized_at_utc'] == clock
        state = command('describe')
        selected, = state['sources']
        assert selected['mode'] == 'sync' and selected['path'] == str(folder) and selected['albumName'] == title
        assert state['lastSuccessfulSync'] == clock and state['serverUrl'] == url and state['hasApiKey']
        originals = [r for r in requests if 'originalSha256' in r]
        assert len(originals) == expected_reads and not uploads and not mutations
        assert all(r['path'] == '/api/assets/'+fixture['assetId']+'/original'
                   and r['originalSha256'] == file['sha256'] and r['bytes'] == file['bytes'] for r in originals)
        if stage != 'initial':
            first = checks['initial']
            assert row == dict(first['row'], album_name=TITLES[1]) and file == first['file'] and clock == first['clock']
            assert selected == dict(first['source'], albumName=TITLES[1]) and state['revision'] != first['revision']
        if stage == 'restart':
            assert state['revision'] == checks['applied']['revision']
        checks[stage] = dict(row=row, file=file, clock=clock, revision=state['revision'], source=selected,
                             originalReads=len(originals))
        if stage != 'restart':
            checks[stage]['host'] = confirm(stage, expected_reads)
        (work/(stage+'.ack')).touch()

    for session, steps in (('change', ('initial', 'applied')), ('restart', ('restart',))):
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as err:
            run = ['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(script)]
            start = len(requests)
            proc = subprocess.Popen(run, stdout=output, stderr=err, env=dict(env, IFW_TRIAL_PHASE=session))
            try:
                for stage in steps:
                    checkpoint(stage, proc, start)
                status = proc.wait(timeout=45)
                if status:
                    raise RuntimeError(f'Editor observer returned {status} in {session}')
            except BaseException as error:
                (work/'abort').touch(exist_ok=True)
                try:
                    proc.wait(timeout=35)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=10)
                err.seek(0)
                details = err.read().decode('utf-8', 'replace')[-1800:].replace(marker,'[masked]')
                raise RuntimeError(f'{session}: {error}. {details}') from error
            output.seek(0)
            sessions.append(json.load(output))
    verify_sessions(sessions)
    assert sum('originalSha256' in r for r in requests) == 2 and not uploads and not mutations
    final = checks['restart']
    assert history(database) == ([final['row']], [final['clock']]) and sha(photo) == final['file']['sha256']
    # This last acknowledgement releases the upstream. Keep the port available until both
    # the editor and its watcher have exited and every original request has been counted.
    final['host'] = confirm('restart', 2)
    return dict(fixture=fixture, filesystem=filesystem, checks=checks, sessions=sessions, requests=requests,
                uploads=uploads, successfulMutations=mutations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('USERNAME','').lower() != 'ifw-ui'):
        parser.error('Use the dedicated standard Windows x64 desktop.')
    editor = args.editor.resolve(strict=True)
    worker = editor.with_name('immich-folder-watch-worker.exe')
    spec = json.loads((Path(HERE.anchor)/'manifest.json').read_bytes())
    revision = editor.with_name('REVISION.txt').read_text('ascii').strip()
    digests = {exe.name:sha(exe) for exe in (editor, worker)}
    assert spec['mode'] == 'album-selection' and spec['sourceRevision'] == revision and spec['packageExecutables'] == digests
    guest = runpy.run_path(str(HERE/'real_immich_guest.py'))
    with guest['bridge'](fresh=True) as server, tempfile.TemporaryDirectory(prefix='ifw-album-selection-') as name:
        result = exercise(editor, worker, server, guest['MARKER'], Path(name).resolve())
    result.update(sourceRevision=revision, packageSha256=spec['packageSha256'], sha256=digests,
                  standardUser=True, architecture=platform.machine())
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
