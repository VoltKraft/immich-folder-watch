"""Verify Windows receives an ordinary photo from an album containing a Linux basename."""
from contextlib import closing
import hashlib
from pathlib import Path
import shutil
import sqlite3
import sys
from uuid import UUID

ORIGINAL = 'windows-camera.png'
LITERAL = r'Roll One\Slide Two.png'
LEAF = 'Slide Two.png'
REGULAR = 'regular-sibling.png'


class FilenameAlbum:
    def __init__(self, api, key, out, baseline, publish, case, request_offset):
        self.api = api
        self.headers = {'x-api-key': key}
        self.album = baseline['albumId']
        self.files = {ORIGINAL: out / 'sample.png', LITERAL: out / LITERAL, REGULAR: out / REGULAR}
        self.ids = {ORIGINAL: baseline['assetId']}
        for name in (LITERAL, REGULAR):
            self.ids[name] = publish(api, key, self.files[name], self.album)
        assert len(set(self.ids.values())) == 3
        self.case = case
        self.offset = request_offset
        self.sessions = []
        self.read_server()

    def read_server(self):
        album, = self.api.call('GET', '/albums', headers=self.headers)
        assert (album['id'], album['albumName']) == (self.album, 'Windows Camera')
        for selection in ({}, {'albumIds': [self.album]}):
            assets = self.api.call('POST', '/search/metadata', {'page': 1, 'size': 100, **selection}, self.headers)['assets']
            assert assets.get('nextPage') is None and len(assets['items']) == 3
            assert {a['originalFileName']: str(UUID(a['id'])) for a in assets['items']} == self.ids
        for name, asset_id in self.ids.items():
            assert self.api.call('GET', '/assets/' + asset_id + '/original', headers=self.headers, raw=True) == self.files[name].read_bytes()

    def check(self, snapshot, requests):
        self.read_server()
        names = {ORIGINAL: ORIGINAL, REGULAR: REGULAR}
        if self.case != 'fixed':
            names[LEAF] = LITERAL
        files = snapshot['files']
        assert set(files) == set(names)
        for local, remote in names.items():
            assert files[local]['assetId'] == self.ids[remote]
            assert files[local]['sha256'] == hashlib.sha256(self.files[remote].read_bytes()).hexdigest()
        session = requests[self.offset:]
        searches = session.count(['POST', '/api/search/metadata', 200])
        assert searches
        self.sessions.append(dict(firstRequest=self.offset, requestCount=len(session), searches=searches,
                                  originalDownloads=[p for method, p, status in session
                                                     if method == 'GET' and status == 200 and p.endswith('/original')]))
        self.offset = len(requests)
        expected = [self.ids[n] for n in names.values() if n != ORIGINAL]
        downloads = sorted((p, s) for method, p, s in requests if method == 'GET' and p.endswith('/original')
                           and (p, s) != ('/api/assets/not-a-valid-id/original', 400))
        assert downloads == sorted((f'/api/assets/{i}/original', 200) for i in expected)
        return dict(albumId=self.album, serverOriginals=self.ids, downloaded=downloads)


def guest_trial(profile, folder, server, spec, script, env, run_ps, describe, baseline):
    db_uri = (profile / 'active/sync-state.db').as_uri() + '?mode=ro'

    def inventory():
        with closing(sqlite3.connect(db_uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            return {r['relative_path']: dict(r) for r in db.execute('SELECT rowid, * FROM sync_entries')}

    original_rows = inventory()
    assert set(original_rows) == {ORIGINAL}
    old = (folder / ORIGINAL).stat()
    assert old.st_ino == baseline['fileId']
    case = spec['filenameCase']
    names = {ORIGINAL, REGULAR} | ({LEAF} if case != 'fixed' else set())
    sessions = []
    phases = ['filename', 'filename-restart']
    if case == 'upgrade':
        phases.extend(('filename-upgrade', 'filename-upgrade-restart'))
    for phase in phases:
        upgraded = phase.startswith('filename-upgrade')
        if phase == 'filename-upgrade':
            for name in ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe'):
                source = Path(__file__).with_name(name)
                target = Path(env['IFW_EDITOR_EXE']).with_name(name)
                assert hashlib.sha256(target.read_bytes()).hexdigest() == spec['files']['previous-' + name]
                shutil.copyfile(source, target)
                assert hashlib.sha256(target.read_bytes()).hexdigest() == spec['files'][name]
        old_pair = case == 'control' or case == 'upgrade' and not upgraded
        ui = run_ps(script, env=dict(env, IFW_TRIAL_PHASE=phase, IFW_FILENAME_CASE='control' if old_pair else case,
                                     IFW_TRIAL_SCOPE='hints'), timeout=160)
        assert ui['exit'] == 0
        rows = inventory()
        assert rows[ORIGINAL] == original_rows[ORIGINAL]
        assert set(rows) == {p.name for p in folder.iterdir()} == names
        assert not (folder / 'Roll One').exists() and all((folder / name).is_file() for name in names)
        files = {}
        for name, row in rows.items():
            path = folder / name
            st = path.stat()
            assert st.st_ino and st.st_size == row['file_size']
            assert (row['source_path'], row['album_name'], row['direction'], row['status']) == (
                str(folder), folder.name, int(name != ORIGINAL), 0)
            files[name] = dict(assetId=row['asset_id'], sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                               fileId=st.st_ino, volume=st.st_dev, modifiedNs=st.st_mtime_ns)
        assert files[ORIGINAL] == dict(assetId=baseline['assetId'], sha256=baseline['sha256'], fileId=old.st_ino,
                                      volume=old.st_dev, modifiedNs=old.st_mtime_ns)
        state = describe()
        source, = state['sources']
        assert (source['path'], source['mode'], source['albumName']) == (str(folder), 'sync', folder.name)
        assert state['lastSuccessfulSync'] > baseline['clock']
        snap = dict(rows=rows, files=files, revision=state['revision'], clock=state['lastSuccessfulSync'])
        assert server.exchange(dict(check=phase, snapshot=snap)) == {'verified': phase}
        revision = spec['previous']['revision'] if case == 'upgrade' and not upgraded else spec['revision']
        sessions.append(dict(ui=ui, snapshot=snap, binaryRevision=revision))
    for first, again in zip(sessions, sessions[1:]):
        assert again['snapshot'] == first['snapshot']
        assert all(again['ui'][k] != first['ui'][k] for k in ('editorPid', 'workerPid'))
    return sessions


if __name__ == '__main__':
    # The guest's isolated embedded Python does not add the test DVD to sys.path.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from remote_filenames import main
    main()
