"""Change an existing named mirror to a second Immich album through the packaged GNOME editor."""
import subprocess

from album_selection_change import rows
from cold_album_membership import fingerprint
from gnome_named_mirror import digest, observe_transfers, publish
from immich_server import SERVER, png


def prepare_shared_photo(api, login, donor):
    headers = {'Authorization': 'Bearer ' + login}
    titles = ('Original album', 'Second album')
    albums = [api.call('POST', '/albums', {'albumName': title}, headers)['id'] for title in titles]
    assert albums[0] != albums[1]
    asset = publish(api, login, albums[0], donor)
    added, = api.call('PUT', '/albums/' + albums[1] + '/assets', {'ids': [asset]}, headers)
    assert added.get('success') and added['id'] == asset
    return dict(zip(titles, albums)), asset


def check_memberships(api, key, donor, asset, albums):
    access = {'x-api-key': key}
    result = {}
    for album in (None, *albums):
        query = {'page': 1, 'size': 100}
        if album:
            query['albumIds'] = [album]
        page = api.call('POST', '/search/metadata', query, access)['assets']
        members = [(item['id'], item['originalFileName']) for item in page['items']]
        assert page.get('nextPage') is None and members == [(asset, donor.name)]
        result[album or 'library'] = members
    assert api.call('GET', '/assets/' + asset + '/original', headers=access, raw=True) == donor.read_bytes()
    return result


def verify(app, ui, media, profile, api, login, key):
    donor = media.parent/'shared-photo.png'
    donor.write_bytes(png())
    album_ids, asset = prepare_shared_photo(api, login, donor)
    titles, albums = tuple(album_ids), tuple(album_ids.values())
    photo = media/donor.name
    database = profile/'active/sync-state.db'

    def memberships():
        return check_memberships(api, key, donor, asset, albums)

    def mapped(title):
        mapped = rows(database)
        if len(mapped) == 1 and mapped[0]['album_name'] == title:
            return mapped[0]
        return None

    version = api.call('GET', '/server/version', headers={'x-api-key': key})
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    initial_members = memberships()
    assignments = []
    with observe_transfers(api, lambda album, ids: assignments.append((album, ids))) as (url, requests, reads):
        ui.choose(media, media)
        ui.select('Synchronization mode', 'Bidirectional sync')
        ui.type('Immich album', titles[0])
        ui.click('Connection')
        ui.type('Immich API URL', url)
        ui.type('API key', key)
        ui.click('Allow an unencrypted HTTP connection')
        ui.click('Save and apply')
        ui.control('Connection verified and configuration applied', ('label',))
        first = ui.wait(ui.watcher, 'initial named mirror watcher')
        original = ui.wait(lambda: photo.is_file() and mapped(titles[0]), 'album A original and SQL row', 45)
        identity = fingerprint(photo)
        assert identity['sha256'] == digest(donor.read_bytes()) and original['asset_id'] == asset
        assert original['relative_path'] == photo.name and original['direction'] == 1 and original['status'] == 0
        initial = ui.state()
        initial_source, = initial['sources']
        assert initial_source['path'] == str(media) and initial_source['mode'] == 'sync'
        assert initial_source['albumName'] == titles[0]
        first_requests = list(requests)
        expected = dict(method='GET', id=asset, sha256=identity['sha256'], status=200)
        assert first_requests == [expected] and reads.count(albums[0]) > 0
        ui.click('Folders')
        ui.click(str(media))
        assert ui.text('Immich album') == titles[0]
        ui.type('Immich album', titles[1])
        ui.control('Unsaved changes', ('label',))
        ui.snapshot('selectedSecondAlbum')
        ui.click('Connection')
        ui.click('Save and apply')
        ui.control('Connection verified and configuration applied', ('label',))
        def new_watcher():
            pid = ui.watcher()
            return pid if pid != first else None
        second = ui.wait(new_watcher, 'watcher after live apply')
        changed = ui.wait(lambda: mapped(titles[1]), 'same asset mapped to album B', 50)
        assert changed == dict(original, album_name=titles[1]) and fingerprint(photo) == identity
        current = ui.state()
        selected, = current['sources']
        assert selected == dict(initial_source, albumName=titles[1]) and initial['revision'] != current['revision']
        assert current['lastSuccessfulSync'] and current['lastSuccessfulSync'] == initial['lastSuccessfulSync']
        assert memberships() == initial_members and requests == [expected, expected] and not assignments
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        before_restart = reads.count(albums[1])
        reopened = ui.restart()
        third = ui.wait(ui.watcher, 'watcher after the ordinary desktop restart')
        assert reopened.pid != app.pid and len({first, second, third}) == 3
        ui.wait(lambda: reads.count(albums[1]) > before_restart, 'new watcher reads album B')
        ui.click('Overview')
        overview = '0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed'
        ui.control(overview, ('label',))
        ui.snapshot('reopenedOverview')
        ui.click('Folders')
        ui.click(str(media))
        assert ui.text('Immich album') == titles[1]
        ui.snapshot('reopenedSecondAlbum')
        ui.click('Quit')
        assert reopened.wait(timeout=12) == 0
        last = ui.state()
        assert last['revision'] == current['revision'] and last['sources'] == [selected]
        assert last['lastSuccessfulSync'] == initial['lastSuccessfulSync'] and rows(database) == [changed]
        assert fingerprint(photo) == identity and memberships() == initial_members
        assert requests == [expected, expected] and not assignments
    return dict(desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                server=version, serverImage=SERVER, albumIds=dict(zip(titles, albums)), assetId=asset,
                original=original, afterApply=changed, afterRestart=rows(database), originalFile=identity,
                membersAfterRestart=initial_members, requests=requests, assignments=assignments,
                firstSessionRequests=first_requests, originalRequestsAfterRestart=0, uploads=0,
                restartOverview=overview, lastSuccessfulSync=last['lastSuccessfulSync'],
                revisions=[initial['revision'], current['revision'], last['revision']],
                editorPids=[app.pid, reopened.pid], workerPids=[first, second, third], normalExits=[0, 0])
