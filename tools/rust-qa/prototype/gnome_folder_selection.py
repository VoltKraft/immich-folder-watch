"""Preserve a selected folder through an ordinary editor reload and verify its next album assignment."""
from contextlib import contextmanager, closing
from hashlib import sha256
import json
import sqlite3

import missing_named_album as fixture


NAMES = ('from-a.jpg', 'from-b.jpg')
DATA = (b'private original from folder A', b'private original from folder B')
ALBUMS = ('Alpha', 'Beta', 'edited after reload')
KEY = fixture.albums.download_order.KEY


class FolderPeer(fixture.Peer):
    def do_PUT(self):
        for album in self.server.albums:
            if self.path != f'/api/albums/{album}/assets':
                continue
            ids = json.loads(self.body())['ids']
            if self.headers.get('x-api-key') != KEY or not ids or any(asset not in self.server.assets for asset in ids):
                return self.reply(400, {})
            self.server.mutations.append(['PUT', self.path, ids])
            for asset in ids:
                self.server.assets[asset]['album'] = album
            return self.reply(200, [dict(id=asset, success=True) for asset in ids])
        return super().do_PUT()


@contextmanager
def receiver():
    with fixture.albums.running_peer(FolderPeer) as peer:
        fixture.initialize(peer)
        peer.albums = dict(zip(('alpha', 'beta', 'edited'), ALBUMS))
        peer.allowed_uploads = {name:(data, None) for name, data in zip(NAMES, DATA)}
        yield peer


def verify_transfers(peer, expected_titles):
    assert set(peer.assets) == {'uploaded-' + name for name in NAMES}
    assert [row[0] for row in peer.mutations].count('POST') == 2
    assert [row[0] for row in peer.mutations].count('PUT') == 2
    assert len(peer.mutations) == 4 and len(expected_titles) == 2
    actual = {}
    for name, data, title in zip(NAMES, DATA, expected_titles):
        asset_id = 'uploaded-' + name
        asset = peer.assets[asset_id]
        album_id = asset['album']
        assert asset['bytes'] == data and peer.albums[album_id] == title
        digest = sha256(data).hexdigest()
        assert ['POST', name, digest] in peer.mutations
        assert ['PUT', f'/api/albums/{album_id}/assets', [asset_id]] in peer.mutations
        actual[name] = dict(assetId=asset_id, albumId=album_id, albumName=title, sha256=digest)
    return actual


def prepare(stack, exe, profile, media):
    from gnome_logs import invoke

    peer = stack.enter_context(receiver())
    folders = [media/'Folder A', media/'Folder B']
    for folder in folders:
        folder.mkdir()
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 batchIntervalSeconds=1, sources=[dict(path=str(folder), albumName=title, mode='uploadAll',
                 extensions=['.jpg']) for folder, title in zip(folders, ALBUMS)])
    invoke(exe, profile, 'save', draft)
    return peer


def database(profile):
    with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute('SELECT rowid,source_path,source_key,relative_path,asset_id,album_name,'
                 'file_size,direction,status,last_synchronized_at_utc FROM sync_entries ORDER BY relative_path')]
        clocks = [row[0] for row in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
    return rows, clocks


def verify(app, exe, profile, media, peer, previous, output, ui):
    from gnome_logs import invoke

    a, b = media/'Folder A', media/'Folder B'
    def displayed():
        return [ui.field('Local folder'), ui.field('Immich album')]
    def sources(draft):
        return [[s['path'], s['albumName']] for s in draft['sources']]

    paths = [str(a), str(b)]
    watcher = ui.wait(ui.worker_pid, 'initial watcher for both saved folders')
    ui.click('Folders')
    assert displayed() == [str(a), ALBUMS[0]]
    ui.click(str(b))
    assert displayed() == [str(b), ALBUMS[1]]
    ui.snapshot('selected-b')
    ui.click('Overview')
    ui.click('Stop watching')
    ui.control('Watching stopped', ('label',))
    assert ui.worker_pid() is None
    original = invoke(exe, profile, 'describe')
    assert sources(original) == [[p, t] for p, t in zip(paths, ALBUMS)]
    reordered = invoke(exe, profile, 'save', dict(original, sources=list(reversed(original['sources']))))
    assert sources(reordered) == list(reversed(sources(original))) and reordered['revision'] != original['revision']
    ui.click('Scan once')
    stale = 'Saved settings changed before the scan could start. Reload the profile.'
    ui.control(stale, ('label',))
    assert not peer.mutations
    ui.click('Folders')
    assert displayed() == [str(b), ALBUMS[1]]
    ui.click('Reload saved profile')
    ui.control('Profile opened', ('label',))
    choice = displayed()
    assert choice == ([str(a), ALBUMS[0]] if previous else [str(b), ALBUMS[1]]), choice
    ui.snapshot('after-reload')
    ui.type('Immich album', ALBUMS[2])
    ui.control('Unsaved changes', ('label',))
    assert displayed() == [choice[0], ALBUMS[2]]
    ui.click('Save changes')
    ui.control('Configuration saved', ('label',))
    saved = invoke(exe, profile, 'describe')
    titles = (ALBUMS[2], ALBUMS[1]) if previous else (ALBUMS[0], ALBUMS[2])
    assert sources(saved) == list(reversed([[p,t] for p,t in zip(paths,titles)]))
    assert saved['revision'] != reordered['revision'] and not peer.mutations and ui.worker_pid() is None
    shots = [folder / name for folder,name in zip((a,b), NAMES)]
    for photo, data in zip(shots, DATA):
        photo.write_bytes(data)
    inodes = [photo.stat().st_ino for photo in shots]
    ui.click('Overview')
    ui.click('Start watching')
    active = ui.wait(ui.worker_pid, 'watcher with the edited folder')
    assert active != watcher
    ui.wait(lambda: len(database(profile)[0]) == 2, 'two committed upload mappings', 45)
    transfers = verify_transfers(peer, titles)
    rows, clock = database(profile)
    assert len(set(row['source_key'] for row in rows)) == 2 and len(clock) == 1
    for row, folder, name, data, title in zip(rows, paths, NAMES, DATA, titles):
        assert [row['source_path'],row['relative_path'],row['asset_id'],row['album_name'],row['file_size'],
                row['direction'],row['status']] == [folder,name,transfers[name]['assetId'],title,len(data),0,0], row
    assert ui.worker_pid() == active and app.poll() is None
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    reopened = ui.relaunch()
    restarted = ui.wait(ui.worker_pid, 'cold-started watcher with the saved source order')
    assert reopened.pid != app.pid and restarted != active
    ui.control('0 uploaded  ·  0 downloaded  ·  2 unchanged  ·  0 pending  ·  0 failed', ('label',))
    ui.click('Folders')
    for folder, title in zip(paths, titles):
        ui.click(folder)
        assert displayed() == [folder, title]
    ui.click('Quit')
    assert reopened.wait(timeout=12) == 0
    assert database(profile) == (rows, clock) and verify_transfers(peer,titles) == transfers
    assert [photo.stat().st_ino for photo in shots] == inodes and tuple(photo.read_bytes() for photo in shots) == DATA
    assert invoke(exe, profile, 'describe')['revision'] == saved['revision']
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (exe,exe.with_name('immich-folder-watch-worker'))},
                  editorPids=[app.pid,reopened.pid], watcherPids=[watcher,active,restarted], previous=previous,
                  originalSources=sources(original), reorderedSources=sources(reordered), formerSelection=[str(b),ALBUMS[1]],
                  staleScanDiagnosis=stale, selectedAfterReload=choice, savedSources=sources(saved),
                  revisions=[d['revision'] for d in (original,reordered,saved)], serverOriginals=transfers,
                  mutations=peer.mutations, sourceMappings=rows, accountClock=clock, localInodes=inodes, repeatUploads=0)
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
