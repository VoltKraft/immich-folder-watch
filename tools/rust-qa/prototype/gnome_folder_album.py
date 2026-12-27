"""Follow folder-derived and user-selected albums from the GNOME editor to Immich."""
from contextlib import closing
import hashlib
import sqlite3

from immich_server import png


def verify(app, ui, expected, media, profile, api, api_key, assets):
    first = media.parent / 'First camera folder'
    blank = media.parent / 'Album cleared'
    custom = media.parent / 'Album chosen'
    for folder in (first, blank, custom):
        folder.mkdir()
    suggested = first.name if expected == 'suggested' else ''
    headers = {'x-api-key': api_key}

    def album(value):
        observed = ui.text('Immich album')
        assert observed == value, (observed, value)

    def mode(option):
        ui.tap(0xff1b)
        ui.select('Synchronization mode', option)
        ui.tap(0xff1b)

    # Select and replace a real directory before saving. Keep the first suggestion.
    first_pick = ui.choose(first, first)
    album(suggested)
    second_pick = ui.choose(media, media)
    album(suggested)
    mode('Upload all files')

    # A user can clear a suggestion and choose a different directory.
    ui.click('Add folder')
    ui.type('Local folder', str(first))
    ui.click('Connection')
    ui.click('Folders')
    album(suggested)
    mode('Bidirectional sync')
    album('')
    mode('Upload all files')
    album('')
    ui.type('Immich album', 'Temporary album')
    ui.type('Immich album', '')
    ui.type('Local folder', str(blank))
    ui.click('Connection')
    ui.click('Folders')
    album('')

    # Naming an album explicitly before entering a path must survive sync and upload mode.
    manual = 'Manually chosen'
    ui.click('Add folder')
    ui.type('Immich album', manual)
    ui.type('Local folder', str(custom))
    mode('Bidirectional sync')
    album(manual)
    mode('Upload all files')
    album(manual)
    ui.snapshot('folderAlbumDraft')
    ui.click('Connection')
    ui.type('Immich API URL', api.url)
    ui.type('API key', api_key)
    ui.click('Allow an unencrypted HTTP connection')
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))

    sources = {str(media): suggested, str(blank): '', str(custom): manual}
    def persisted():
        state = ui.state()
        saved = {s['path']: s['albumName'] for s in state['sources'] if s['mode'] == 'uploadAll'}
        assert saved == sources and len(state['sources']) == len(saved), saved
        return state
    first_state = persisted()
    first_worker = ui.wait(ui.watcher, 'started album watcher')
    originals = {folder / name: png() for folder, name in ((media, 'camera.png'), (blank, 'library.png'),
                                                           (custom, 'selected.png'))}
    for path, body in originals.items():
        path.write_bytes(body)
    def mapped():
        db = profile/'active/sync-state.db'
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as reader:
            return dict(reader.execute('SELECT relative_path,asset_id FROM sync_entries'))
    ui.wait(lambda: len(mapped()) == len(originals), 'three mapped uploads in their configured albums', 60)
    captured = mapped()
    assert set(captured) == {p.name for p in originals} and len(set(captured.values())) == 3
    expected_members = {sources[str(p.parent)]: [captured[p.name]] for p in originals if sources[str(p.parent)]}
    def remote():
        inventory = assets()
        rows = {r['originalFileName']: r['id'] for r in inventory}
        assert rows == captured and len(inventory) == len(captured)
        members = {}
        for record in api.call('GET', '/albums', headers=headers):
            page = api.call('POST', '/search/metadata', {'albumIds': [record['id']], 'page': 1}, headers)['assets']
            assert page.get('nextPage') is None
            assert record['albumName'] not in members
            members[record['albumName']] = sorted(asset['id'] for asset in page['items'])
        assert members == expected_members, (members, expected_members)
        for path, body in originals.items():
            received = api.call('GET', '/assets/' + captured[path.name] + '/original', headers=headers, raw=True)
            assert received == body == path.read_bytes()
        return members
    remote()
    clock = persisted()['lastSuccessfulSync']
    assert clock
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    reopened = ui.restart()
    second_worker = ui.wait(ui.watcher, 'watcher reopened the saved albums')
    ui.control('0 uploaded  ·  0 downloaded  ·  3 unchanged  ·  0 pending  ·  0 failed', ('label',))
    ui.click('Folders')
    for path, name in sources.items():
        ui.click(path)
        album(name)
    ui.snapshot('reopenedFolderAlbums')
    reopened_state = persisted()
    assert reopened_state['revision'] == first_state['revision'] and reopened_state['lastSuccessfulSync'] == clock
    assert second_worker != first_worker and reopened.pid != app.pid
    ui.click('Quit')
    assert reopened.wait(timeout=12) == 0 and mapped() == captured
    return dict(server=api.call('GET', '/server/version', headers=headers), firstSelection=first_pick,
                secondSelection=second_pick, expected=expected, savedAlbums=sources,
                membershipsAfterRestart=remote(), assetIds=captured, clock=clock,
                sha256={p.name: hashlib.sha256(body).hexdigest() for p, body in originals.items()},
                guiPids=[app.pid, reopened.pid], workerPids=[first_worker, second_worker],
                revision=reopened_state['revision'], reopenedUnchanged=3)
