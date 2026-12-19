"""Follow a new transfer in the open Windows session log, then open both registered destinations."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
from uuid import UUID

DISC = Path(__file__).resolve().parent


def trial(work, profile, folder, server, spec, env, win, describe):
    worker = work / win['WORKER']
    photo = Path(env['IFW_TRIAL_PHOTO'])
    private = profile / 'active/activity'
    occupied = work / 'unavailable log destination'
    occupied_bytes = b'private test file occupying the requested log directory'
    occupied.write_bytes(occupied_bytes)
    occupied_id = occupied.stat().st_ino
    external = work / 'session log files'
    external.mkdir()
    script = (runpy.run_path(str(DISC / 'windows_editor.py'))['EDITOR_HOST']
              + (DISC / 'live_activity.ps1').read_text('ascii')
              + (DISC / 'open_logs.ps1').read_text('ascii'))

    def command(action, payload=None):
        completed = subprocess.run([worker, '--profile', profile, action],
                                   input=json.dumps(payload) if payload else None, capture_output=True,
                                   encoding='utf-8', timeout=30, check=True)
        return json.loads(completed.stdout)

    def save(target, directory):
        draft = describe()
        command('save', dict(draft, serverUrl=env['IFW_TRIAL_URL'], apiKey=env['IFW_TRIAL_KEY'],
                             allowInsecureHttp=True, batchIntervalSeconds=1, fileReadyTimeoutSeconds=2,
                             localization=dict(draft['localization'], language='en'),
                             logging=dict(draft['logging'], target=target, logDirectory=str(directory), level='Information'),
                             sources=[dict(path=str(folder), albumName=folder.name, mode='uploadAll', extensions=['.png'])]))
        return command('logs')['viewer']

    def open_ui(phase):
        return win['run_ps'](script, env=dict(env, IFW_LOG_CASE=phase, IFW_NAV_NAME='Connection', IFW_OPEN_NAME='Open logs',
                                   IFW_CLOSE_LOG='Close log', IFW_QUIT_NAME='Quit', IFW_PRIVATE_ACTIVITY=str(private),
                                   IFW_LOG_DIRECTORY=str(external), IFW_LIVE_PYTHON=sys.executable), timeout=150)

    def snapshot():
        with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
            row, = db.execute('SELECT source_path, relative_path, album_name, asset_id, direction, status FROM sync_entries')
        assert row[:3] == (str(folder), photo.name, folder.name) and row[4:] == (0, 0)
        data = photo.read_bytes()
        assert data == (DISC / 'sample.png').read_bytes() and photo.stat().st_ino
        state = dict(assetId=str(UUID(row[3])), filename=row[1], album=row[2], fileId=photo.stat().st_ino,
                     clock=describe()['lastSuccessfulSync'], sha256=hashlib.sha256(data).hexdigest())
        assert state['clock']
        return state

    assert save('file', occupied) == {'target': 'activity'}
    initial = command('logs')['activity']
    assert initial[-1].endswith('Configured log directory unavailable. Saved in this profile.')
    live = open_ui('live-' + spec['liveLogs'])
    first = snapshot()
    suffix = f"[Information] Worker: Upload succeeded for {photo} (Album: {folder.name}, AssetId: {first['assetId']})."
    line = live['observedLine']
    assert line.endswith(suffix + ' Configured log directory unavailable. Saved in this profile.')
    assert live['mappedIdWhileOpen'] == first['assetId']
    assert live['reopenedLine'] == line, ('Reopened row differed', live['reopenedLine'], line)
    assert line not in initial, 'Future transfer was present before creating the photo'
    after = command('logs')['activity']
    disk = [row for day in sorted(private.glob('*.log')) for row in day.read_text('utf-8').splitlines()]
    names = [row for row in after if 'Upload succeeded' in row]
    assert disk.count(line) == 1, ('Recorded transfer count', disk.count(line), len(disk))
    assert after.count(line) == 1, ('Worker transfer count', after.count(line), len(after), len(disk), names, line)
    live['savedFileMatches'] = disk.count(line)
    live['workerHistoryMatches'] = after.count(line)
    live['historyRowsRead'] = len(after)
    assert env['IFW_TRIAL_KEY'] not in line and live['whileOpen'] == (spec['liveLogs'] == 'fixed')
    assert occupied.stat().st_ino == occupied_id and occupied.read_bytes() == occupied_bytes
    assert server.exchange(dict(check='upload', snapshot=first, liveLog=live)) == {'verified': 'upload'}
    assert save('file', external) == {'target': 'file', 'directory': str(external)}
    file_ui = open_ui('explorer')
    assert Path(file_ui['directory']).samefile(external) and file_ui['watcherPreserved']
    external_file, = external.glob('immich-folder-watch-rust-*.log')
    assert 'Worker: Settings saved.' in external_file.read_text('utf-8')
    assert save('eventLog', external) == {'target': 'eventLog'}
    event_ui = open_ui('event')
    assert event_ui['watcherPreserved'] and event_ui['target'] == 'eventLog'
    second = snapshot()
    assert first == second and len({live['pid'], file_ui['pid'], event_ui['pid']}) == 3
    assert server.exchange(dict(check='restart', snapshot=second)) == {'verified': 'restart'}
    result = dict(live=live, file=file_ui, event=event_ui, snapshot=first, configuredFileLog=external_file.name)
    if spec['liveLogs'] == 'fixed':
        observe = runpy.run_path(str(DISC / 'windows_file_error.py'))['desktop']
        result['fileErrorDesktop'] = observe(work / win['GUI'], worker, work / 'file-error')
    return result
