"""Verify an unnamed Windows mirror against all originals in a disposable Immich account."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from uuid import UUID


ALBUM = 'Window Archive'
REMOTE = ('remote-root.png', 'remote-album.png')
LOCAL = ('local-root.png', 'local-album.png')
LAYOUT = {name: (ALBUM + '/' if name.endswith('-album.png') else '') + name for name in (*REMOTE, *LOCAL)}


class LibraryMirror:
    """Keep the independent server originals and compare the two Windows sessions."""

    def __init__(self, api, key, out, publish):
        self.api = api
        self.headers = {'x-api-key': key}
        self.out = out
        self.request_offset = 0
        album = api.call('POST', '/albums', {'albumName': ALBUM}, self.headers)
        self.album_id = str(UUID(album['id']))
        self.seed_ids = {name: publish(api, key, out / name, parent)
                         for name, parent in zip(REMOTE, (None, self.album_id), strict=True)}
        assert self.members() == sorted(self.seed_ids.items())
        assert self.members(albumIds=[self.album_id]) == [(REMOTE[1], self.seed_ids[REMOTE[1]])]
        assert self.members(isNotInAlbum=True) == [(REMOTE[0], self.seed_ids[REMOTE[0]])]

    def members(self, **filters):
        page = self.api.call('POST', '/search/metadata', {'page': 1, 'size': 100, **filters},
                             self.headers)['assets']
        assert page.get('nextPage') is None
        return sorted((entry['originalFileName'], str(UUID(entry['id']))) for entry in page['items'])

    def check(self, snapshot, uploads, requests):
        session = requests[self.request_offset:]
        assert ['GET', '/api/albums', 200] in session and ['POST', '/api/search/metadata', 200] in session
        self.request_offset = len(requests)
        files = snapshot['files']
        assert set(files) == set(LAYOUT.values())
        ids = {name: str(UUID(files[rel]['assetId'])) for name, rel in LAYOUT.items()}
        assert len(set(ids.values())) == 4 and all(ids[name] == value for name, value in self.seed_ids.items())
        assert self.members() == sorted(ids.items())
        album, = self.api.call('GET', '/albums', headers=self.headers)
        assert (album['id'], album['albumName']) == (self.album_id, ALBUM)
        in_album = sorted((name, ids[name]) for name in ('remote-album.png', 'local-album.png'))
        unassigned = sorted((name, ids[name]) for name in ('remote-root.png', 'local-root.png'))
        assert self.members(albumIds=[self.album_id]) == in_album
        assert self.members(isNotInAlbum=True) == unassigned
        for name, asset_id in ids.items():
            path = self.out / name
            body = self.api.call('GET', '/assets/' + asset_id + '/original', headers=self.headers, raw=True)
            assert body == path.read_bytes()
            assert hashlib.sha256(body).hexdigest() == files[LAYOUT[name]]['sha256']
        assert sorted((row['id'], row['status']) for row in uploads) == sorted((ids[name], 201) for name in LOCAL)
        downloads = sorted((p, status) for method, p, status in requests if method == 'GET' and p.endswith('/original')
                           and (p, status) != ('/api/assets/not-a-valid-id/original', 400))
        assert downloads == sorted((f'/api/assets/{ids[name]}/original', 200) for name in REMOTE)
        return dict(albumId=self.album_id, assetIds=ids, albumMembers=in_album, unassigned=unassigned,
                    originalsReadByDesktop=downloads, uploadsByDesktop=list(uploads))


def guest_trial(profile, folder, server, spec, script, env, run_ps, describe):
    """Compare each normal desktop process with the current NTFS files and private SQLite profile."""
    config = profile / 'active/config.yaml'
    db_uri = (profile / 'active/sync-state.db').as_uri() + '?mode=ro'
    assert not list(folder.iterdir())
    sessions = []
    for phase in ('library', 'library-restart'):
        ui = run_ps(script, env=dict(env, IFW_TRIAL_PHASE=phase, IFW_LIBRARY_ALBUM=ALBUM), timeout=180)
        assert ui['exit'] == 0
        state = describe()
        source, = state['sources']
        assert source['mode'] == 'sync' and not source['albumName'] and source['path'] == str(folder)
        assert state['serverUrl'] == env['IFW_TRIAL_URL'] and state['hasApiKey'] and state['lastSuccessfulSync']
        with closing(sqlite3.connect(db_uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(row) for row in db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
            clock, = db.execute('SELECT account_scope, last_successful_sync_utc FROM sync_account_status')
        assert len(rows) == 4 and len({row['account_scope'] for row in rows}) == 1
        assert tuple(clock) == (rows[0]['account_scope'], state['lastSuccessfulSync'])
        files = {}
        for row in rows:
            rel = Path(row['relative_path']).as_posix()
            assert rel in LAYOUT.values() and row['source_path'] == str(folder)
            path = folder / rel
            assert row['album_name'] == (ALBUM if '/' in rel else '')
            assert row['direction'] == int(path.name in REMOTE) and row['status'] == 0
            stat = path.stat()
            assert stat.st_size == row['file_size'] and stat.st_ino
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if path.name in LOCAL:
                assert digest == spec['files'][path.name]
            files[rel] = dict(assetId=row['asset_id'], fileId=stat.st_ino, volume=stat.st_dev,
                              mtime=stat.st_mtime_ns, sha256=digest)
        assert {p.relative_to(folder).as_posix() for p in folder.rglob('*.png')} == set(files) == set(LAYOUT.values())
        assert len({(f['volume'], f['fileId']) for f in files.values()}) == 4
        if phase == 'library':
            assert [v.lower() for v in ui['receivedHashes']] == [files[LAYOUT[name]]['sha256'] for name in REMOTE]
        snap = dict(files=files, rows=rows, revision=state['revision'], clock=state['lastSuccessfulSync'],
                    yamlSha256=hashlib.sha256(config.read_bytes()).hexdigest())
        assert server.exchange(dict(check=phase, snapshot=snap)) == {'verified': phase}
        sessions.append(dict(ui=ui, snapshot=snap))
    first, after = sessions
    assert first['snapshot'] == after['snapshot']
    assert first['ui']['initialScope'] == after['ui']['reopenedScope']
    assert all(first['ui'][k] != after['ui'][k] for k in ('editorPid', 'workerPid'))
    return {'libraryObservations': sessions}
