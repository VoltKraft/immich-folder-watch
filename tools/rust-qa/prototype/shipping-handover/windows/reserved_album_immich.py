"""Compare a reserved Immich album, independent downloads and their native Windows mappings."""
from contextlib import closing
import ctypes
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import threading
from uuid import UUID

HERE = Path(__file__).resolve().parent
BLOCKED = '.ifw-internal-test'
CORRECTED = 'Recovered album'
HEALTHY = 'Family album'
NAMES = ('root-original.png', 'album-original.png', 'waiting-original.png')
LAYOUT = (NAMES[0], HEALTHY + '/' + NAMES[1], CORRECTED + '/' + NAMES[2])


class ReservedAlbum:
    phases = ('reserved', 'restored', 'restart')

    def __init__(self, api, key, out, case, publish):
        self.api, self.out, self.case = api, out, case
        self.headers = {'x-api-key': key}
        self.albums = [api.call('POST', '/albums', {'albumName': title}, self.headers)['id']
                       for title in (HEALTHY, BLOCKED)]
        self.assets = [publish(api, key, out / name, parent)
                       for name, parent in zip(NAMES, [None, *self.albums], strict=True)]
        assert len(set(self.assets)) == 3 and len(set(self.albums)) == 2

    def check(self, phase, snap, uploads, requests):
        count = (0 if self.case == 'control' else 2) if phase == 'reserved' else 3
        assert set(snap['files']) == set(LAYOUT[:count])
        assert not uploads and not [(m, p) for m, p, status in requests
            if m != 'GET' and 200 <= status < 300 and (m, p) != ('POST', '/api/search/metadata')]
        downloads = sorted(p for m, p, status in requests if m == 'GET' and status == 200 and p.endswith('/original'))
        assert downloads == sorted('/api/assets/' + identifier + '/original' for identifier in self.assets[:count])
        expected = [HEALTHY, BLOCKED if phase == 'reserved' else CORRECTED]
        inventory = self.api.call('GET', '/albums', headers=self.headers)
        assert {a['id']: a['albumName'] for a in inventory} == dict(zip(self.albums, expected, strict=True))
        hashes = {}
        for i, (name, identifier, selection) in enumerate(zip(NAMES, self.assets,
                 ({'isNotInAlbum': True}, *({'albumIds': [a]} for a in self.albums)), strict=True)):
            assets = self.api.call('POST', '/search/metadata', {'page': 1, 'size': 100, **selection}, self.headers)['assets']
            only, = assets['items']
            assert not assets.get('nextPage') and only['id'] == identifier and only['originalFileName'] == name
            data = self.api.call('GET', '/assets/' + identifier + '/original', headers=self.headers, raw=True)
            assert data == (self.out / name).read_bytes()
            hashes[name] = hashlib.sha256(data).hexdigest()
            if i < count:
                row = snap['files'][LAYOUT[i]]
                assert (row['assetId'], row['sha256']) == (identifier, hashes[name])
        if phase == 'reserved':
            self.api.call('PATCH', '/albums/' + self.albums[1], {'albumName': CORRECTED}, self.headers)
        return dict(albumIds=self.albums, originalIds=self.assets, originalHashes=hashes, downloaded=downloads)


def guest_trial(work, folder, profile, server, spec, env, win, describe):
    worker = work / win['WORKER']
    original_folder, original_profile = folder, profile
    fresh_folder, fresh_profile = work / 'Fresh Windows Camera', work / 'fresh-profile'
    state = describe()
    state.update(serverUrl=env['IFW_TRIAL_URL'], apiKey=env['IFW_TRIAL_KEY'], allowInsecureHttp=True,
                 localization=dict(state['localization'], language='en'),
                 sources=[dict(path=str(folder), albumName='', mode='sync', extensions=['.png'])])
    subprocess.run([worker, '--profile', profile, 'save'], input=json.dumps(state).encode(),
                   capture_output=True, check=True, timeout=30)
    script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_HOST']
              + (HERE / 'launch_controls.ps1').read_text('ascii')
              + (HERE / 'reserved_album_immich.ps1').read_text('ascii'))
    case = spec.get('reservedAlbum', 'separators')
    if case == 'separators':
        separator = runpy.run_path(str(HERE / 'album_separator_immich.py'))
        plan, titles = separator['PHASES'], separator['TITLES']
    else:
        initial = 0 if case == 'control' else 2
        plan = (('reserved', initial, initial, 1, LAYOUT[:initial]),
                ('restored', 3-initial, 3, 0, LAYOUT), ('restart', 0, 3, 0, LAYOUT))
        titles = {rel: rel.split('/')[0] if '/' in rel else '' for rel in LAYOUT}
    sessions = []
    for phase, new, eligible, failed, paths in plan:
        old = case == 'separators' and phase in ('seed', 'oldConflict')
        if case == 'separators' and phase in ('fresh', 'seed', 'collision'):
            for exe in (win['GUI'], win['WORKER']):
                shutil.copyfile(HERE / (('previous-' if old else '') + exe), work / exe)
        if phase == 'fresh':
            fresh_folder.mkdir()
            draft = json.loads(subprocess.check_output([worker, '--profile', fresh_profile, 'describe'], timeout=20))
            draft.update(serverUrl=state['serverUrl'], apiKey=state['apiKey'], allowInsecureHttp=True, batchIntervalSeconds=1,
                         localization=state['localization'], sources=[dict(state['sources'][0], path=str(fresh_folder))])
            subprocess.run([worker, '--profile', fresh_profile, 'save'], input=json.dumps(draft).encode(),
                           capture_output=True, check=True, timeout=30)
        fresh = phase in ('fresh', 'freshRestart')
        folder, profile = (fresh_folder, fresh_profile) if fresh else (original_folder, original_profile)
        for exe in (win['GUI'], win['WORKER']):
            assert hashlib.sha256((work / exe).read_bytes()).hexdigest() == spec['files'][('previous-' if old else '') + exe]
        ui = win['run_ps'](script, env=dict(env, IFW_EDITOR_PROFILE=str(profile), IFW_ALBUM_PHASE=phase, IFW_ALBUM_COUNT=str(new),
                           IFW_ALBUM_ELIGIBLE=str(eligible), IFW_ALBUM_FAILED=str(failed)), timeout=90)
        assert ui['exit'] == 0
        state = json.loads(subprocess.check_output([worker, '--profile', profile, 'describe'], timeout=20))
        source, = state['sources']
        assert (source['path'], source['mode'], source['albumName']) == (str(folder), 'sync', '')
        with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = {Path(r['relative_path']).as_posix():dict(r) for r in db.execute('SELECT rowid, * FROM sync_entries')}
        assert {p.relative_to(folder).as_posix() for p in folder.rglob('*.png')} == set(rows) == set(paths)
        assert not (folder / BLOCKED).exists()
        files = {}
        for rel, row in rows.items():
            path = folder / rel
            st = path.stat()
            assert row['album_name'] == titles[rel] and row['source_path'] == str(folder)
            assert row['direction'] == 1 and row['status'] == 0 and st.st_ino and st.st_size == row['file_size']
            files[rel] = dict(assetId=str(UUID(row['asset_id'])), fileId=st.st_ino, volume=st.st_dev,
                              sha256=hashlib.sha256(path.read_bytes()).hexdigest(), mtimeNs=st.st_mtime_ns)
        if case == 'separators':
            assert not (folder / 'Family').exists()
            old_path = folder / separator['FIRST']
            assert old_path.samefile(folder / old_path.relative_to(folder).as_posix().upper())
            for rel in (p for p in paths if '/' in p):
                directory = (folder / rel).parent.stat()
                files[rel]['directoryId'] = [directory.st_dev, directory.st_ino]
            if separator['SECOND'] in files:
                assert files[separator['FIRST']]['directoryId'] != files[separator['SECOND']]['directoryId']
        snap = dict(files=files, rows=rows, revision=state['revision'], clock=state['lastSuccessfulSync'])
        if sessions and phase == 'seed':
            prior_original = sessions[-1]['snapshot']['files'][separator['FIRST']]
            assert files[separator['FIRST']]['fileId'] != prior_original['fileId']
            assert files[separator['FIRST']]['assetId'] == prior_original['assetId']
        elif sessions:
            prior = sessions[-1]['snapshot']
            assert prior['revision'] == snap['revision']
            assert all(files[r] == old and rows[r] == prior['rows'][r] for r, old in prior['files'].items())
            if phase in ('freshRestart', 'oldConflict', 'collisionRestart', 'restart'):
                assert snap == prior
        assert server.exchange(dict(check=phase, snapshot=snap)) == {'verified': phase}
        sessions.append(dict(phase=phase, revision=(spec['previous'] if old else spec)['revision'], ui=ui, snapshot=snap))
    for key in ('editorPid', 'workerPid'):
        assert len({session['ui'][key] for session in sessions}) == len(plan)

    checks = [('reservedAlbum', 'reserved_album.py', ['--old'] if case == 'control' else [])]
    if case == 'fixed':
        checks.extend([('duplicateAlbum', 'duplicate_album_titles.py', ['--case', 'existing']),
                       ('reservedFilename', 'remote_filenames.py', []),
                       ('longFilename', 'remote_filenames.py', ['--new-album']),
                       ('fallbackFilename', 'remote_filenames.py', ['--original-path'])])
    elif case == 'separators':
        checks = [('fileMoves', 'file_moves.py', []), ('largeFolderMoves', 'large_folder_moves.py', ['--guards'])]
    results = {}
    # All editors have exited. Keep the disposable console available to the
    # power button while the remaining native worker checks have no UI.
    finished = threading.Event()
    def keep_console_awake():
        while not finished.is_set():
            ctypes.windll.user32.keybd_event(0x7E, 0, 0, 0)  # F15
            ctypes.windll.user32.keybd_event(0x7E, 0, 2, 0)
            finished.wait(30)
    awake = threading.Thread(target=keep_console_awake)
    awake.start()
    try:
        for label, script_name, flags in checks:
            child = subprocess.run([sys.executable, '-X', 'utf8', '-IB', __file__, script_name, worker, *flags],
                                   cwd=work, capture_output=True, encoding='utf-8', timeout=540)
            if child.returncode:
                raise RuntimeError(label + ': ' + child.stderr[-2500:])
            results[label] = json.loads(child.stdout)
    finally:
        finished.set()
        awake.join()
    return dict(reservedCase=case, desktopSessions=sessions, workerTrials=results)


if __name__ == '__main__':
    # Isolated embedded Python does not add the read-only DVD to sys.path.
    sys.path.insert(0, str(HERE))
    script = sys.argv.pop(1)
    if script not in ('reserved_album.py', 'duplicate_album_titles.py', 'remote_filenames.py', 'file_moves.py', 'large_folder_moves.py'):
        raise ValueError('Unknown Windows worker trial')
    runpy.run_path(str(HERE / script), run_name='__main__')
