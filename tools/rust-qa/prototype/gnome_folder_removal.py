"""Remove a synchronized source in the ordinary editor and observe both folders through restart."""
from collections import Counter
from hashlib import sha256
import json
import time

from gnome_folder_selection import ALBUMS, DATA, NAMES, database
from gnome_logs import invoke


def undo(app, exe, profile, media, peer, output, ui, previous):
    """Send real Ctrl+Z to the album field inherited by the surviving row."""
    from gi.repository import Atspi

    album = 'Immich album'
    marker = 'aardvark album'
    peer.albums['retired-album'] = marker
    ui.wait(ui.worker_pid, 'watcher with both folders')
    ui.click('Folders')
    assert ui.field('Local folder') == str(media / 'Folder A') and ui.field(album) == ALBUMS[0]
    ui.type(album, marker)
    time.sleep(1.2)
    ui.click('Remove from watched folders')
    ui.click('Remove folder')
    assert ui.field('Local folder') == str(media / 'Folder B') and ui.field(album) == ALBUMS[1]
    ui.type(album, 'bravo album')
    time.sleep(1.2)
    assert ui.control(album, ('entry', 'text')).get_state_set().contains(Atspi.StateType.FOCUSED)
    values = []
    for _ in range(18):
        ui.key(0xffe3, True)
        ui.tap(ord('z'))
        ui.key(0xffe3, False)
        time.sleep(.15)
        value = ui.field(album)
        values.append(value)
        if value in (marker, ALBUMS[0]) or len(values) >= 4 and len(set(values[-4:])) == 1:
            break
    ui.snapshot('remaining-folder-after-undo')
    crossed = any(value in (marker, ALBUMS[0]) or value.startswith('aard') for value in values)
    assert ui.field('Local folder') == str(media / 'Folder B')
    saved = invoke(exe, profile, 'describe')
    assert [s['albumName'] for s in saved['sources']] == list(ALBUMS[:2])
    assert values[-1] != 'bravo album' and crossed == previous, values
    expected_title = marker if previous else ALBUMS[1]
    assert values[-1] == expected_title, values
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))
    after_apply = invoke(exe, profile, 'describe')
    assert [[s['path'], s['albumName']] for s in after_apply['sources']] == [[str(media/'Folder B'), expected_title]]
    name, data = 'after-undo.jpg', b'B original after undoing its album edit'
    album_id = 'retired-album' if previous else 'beta'
    peer.allowed_uploads[name] = (data, album_id)
    original = media/'Folder B'/name
    original.write_bytes(data)
    ui.wait(lambda: len(database(profile)[0]) == 1, 'upload using the saved album after Undo', 45)
    (row,), clock = database(profile)
    asset = peer.assets[row['asset_id']]
    assert row['asset_id'] == 'uploaded-' + name and row['album_name'] == expected_title and row['source_path'] == str(original.parent)
    assert original.read_bytes() == asset['bytes'] == data and asset['album'] == album_id
    assert peer.mutations == [['POST', name, sha256(data).hexdigest()], ['PUT', f'/api/albums/{album_id}/assets', [row['asset_id']]]]
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name: sha256(p.read_bytes()).hexdigest()
                                    for p in (exe, exe.with_name('immich-folder-watch-worker'))},
                  removedAlbum=marker, survivingAlbum=ALBUMS[1], editedSurvivingAlbum='bravo album',
                  afterEachUndo=values, restoredRemovedAlbum=crossed, storedAlbum=expected_title,
                  originalSha256=sha256(data).hexdigest(), remoteId=row['asset_id'], remoteAlbumId=album_id,
                  albumAssignment=peer.mutations[-1], mapping=row, accountClock=clock)
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')


def verify(app, exe, profile, media, peer, output, ui):
    a, b = media / 'Folder A', media / 'Folder B'
    photos = {}
    expected_uploads = {}

    def create(folder, name, data, should_upload):
        path = folder / name
        album_id = 'alpha' if folder == a else 'beta'
        # A wrongly watched B could succeed at this peer and would be visible in its receipts.
        peer.allowed_uploads[name] = (data, album_id)
        path.write_bytes(data)
        stat = path.stat()
        photos[name] = (path, data, [stat.st_dev, stat.st_ino])
        if should_upload:
            expected_uploads[name] = album_id

    def check_files():
        files = {}
        for name, (path, data, identity) in photos.items():
            st = path.stat()
            assert [st.st_dev, st.st_ino] == identity and path.read_bytes() == data
            files[name] = dict(path=str(path), identity=identity, sha256=sha256(data).hexdigest())
        return files

    def check_state():
        files = check_files()
        rows, clocks = database(profile)
        assert len(clocks) == 1 and clocks[0]
        assert {row['relative_path'] for row in rows} == set(expected_uploads)
        assert len(rows) == len(expected_uploads)
        assert set(peer.assets) == {'uploaded-' + name for name in expected_uploads}
        assert len(peer.mutations) == 2 * len(rows), peer.mutations
        assert Counter(m[0] for m in peer.mutations) == {'POST': len(rows), 'PUT': len(rows)}
        for row in rows:
            name, asset_id = row['relative_path'], row['asset_id']
            path, data, _ = photos[name]
            album_id = expected_uploads[name]
            assert asset_id == 'uploaded-' + name and row['source_path'] == str(path.parent)
            assert row['album_name'] == peer.albums[album_id] and row['file_size'] == len(data)
            assert row['direction'] == row['status'] == 0
            asset = peer.assets[asset_id]
            assert (asset['album'], asset['bytes'], asset['trashed']) == (album_id, data, False)
            assert ['POST', name, files[name]['sha256']] in peer.mutations
            assert ['PUT', f'/api/albums/{album_id}/assets', [asset_id]] in peer.mutations
        return dict(mappings=rows, clock=clocks[0], mutations=list(peer.mutations), localFiles=files)

    def wait_for_mappings():
        ui.wait(lambda: len(database(profile)[0]) >= len(expected_uploads), 'committed album uploads', 45)
        return check_state()

    def settled(unchanged):
        ui.control(f'0 uploaded  ·  0 downloaded  ·  {unchanged} unchanged  ·  0 pending  ·  0 failed', ('label',))

    def last_sync(state):
        ui.control('Last successful sync: ' + state['clock'], ('label',))

    def sources(draft):
        return [[s['path'], s['albumName']] for s in draft['sources']]

    def selected(folder, title):
        assert (ui.field('Local folder'), ui.field('Immich album')) == (str(folder), title)

    first = ui.wait(ui.worker_pid, 'watcher with both folders')
    for folder, name, data in zip((a, b), NAMES, DATA):
        create(folder, name, data, True)
    original = wait_for_mappings()
    initial_settings = invoke(exe, profile, 'describe')
    assert sources(initial_settings) == [[str(a), ALBUMS[0]], [str(b), ALBUMS[1]]]
    last_sync(original)
    ui.click('Folders')
    ui.click(str(b))
    selected(b, ALBUMS[1])
    ui.click('Remove from watched folders')
    ui.control('Remove watched folder?', ('label',))
    ui.snapshot('remove-confirmation')
    ui.click('Keep folder')
    selected(b, ALBUMS[1])
    assert ui.worker_pid() == first
    assert invoke(exe, profile, 'describe')['revision'] == initial_settings['revision']
    assert check_state() == original

    ui.click('Remove from watched folders')
    ui.click('Remove folder')
    ui.control('Unsaved changes', ('label',))
    selected(a, ALBUMS[0])
    ui.click('Overview')
    ui.control('Monitoring uses the saved settings.', ('label',))
    ui.control('Watched folders: 2', ('label',))
    ui.click('Folders')
    selected(a, ALBUMS[0])
    assert ui.worker_pid() == first
    assert invoke(exe, profile, 'describe')['revision'] == initial_settings['revision']
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))
    def replaced_watcher():
        pid = ui.worker_pid()
        return pid if pid != first else None
    second = ui.wait(replaced_watcher, 'new watcher for the remaining folder')
    saved = invoke(exe, profile, 'describe')
    assert sources(saved) == [[str(a), ALBUMS[0]]] and saved['revision'] != initial_settings['revision']
    assert saved['lastSuccessfulSync'] == original['clock']
    ui.click('Overview')
    ui.control('Watched folders: 1', ('label',))
    settled(1)
    last_sync(original)
    after_apply = check_state()
    assert after_apply == original
    ui.snapshot('overview-after-removal')

    create(b, 'removed-live.jpg', b'new B photo after removing B', False)
    create(a, 'retained-live.jpg', b'new A photo with only A watched', True)
    live = wait_for_mappings()
    assert live['clock'] > original['clock']
    settled(2)
    last_sync(live)
    assert ui.worker_pid() == second
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    reopened = ui.relaunch()
    third = ui.wait(ui.worker_pid, 'cold-started watcher after removal')
    assert third not in (first, second) and reopened.pid != app.pid
    settled(2)
    last_sync(live)
    assert check_state() == live
    current = invoke(exe, profile, 'describe')
    assert current['revision'] == saved['revision'] and sources(current) == sources(saved)
    ui.click('Folders')
    selected(a, ALBUMS[0])
    ui.snapshot('folders-after-restart')
    ui.click('Overview')
    create(b, 'removed-reopened.jpg', b'new B photo after restart', False)
    create(a, 'retained-reopened.jpg', b'new A photo after restart', True)
    final = wait_for_mappings()
    assert final['clock'] > live['clock']
    settled(3)
    last_sync(final)
    assert ui.worker_pid() == third
    ui.snapshot('overview-after-restart')
    ui.click('Quit')
    assert reopened.wait(timeout=12) == 0
    assert check_state() == final
    initial_rows = {row['relative_path']: row for row in original['mappings']}
    assert {row['relative_path']: row for row in final['mappings'] if row['relative_path'] in initial_rows} == initial_rows
    evidence = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                    executableSha256={p.name: sha256(p.read_bytes()).hexdigest()
                                      for p in (exe, exe.with_name('immich-folder-watch-worker'))},
                    editorPids=[app.pid, reopened.pid], watcherPids=[first, second, third],
                    settingsRevisions=[initial_settings['revision'], saved['revision']],
                    initialSources=sources(initial_settings), appliedSources=sources(saved),
                    restartedSources=sources(current), original=original,
                    afterCancellationUnchanged=True, afterApply=after_apply, beforeRestart=live,
                    restartedBeforeNewArrivalsUnchanged=True, final=final)
    (output / 'result.json').write_text(json.dumps(evidence, indent=2) + '\n')
