"""Verify unassigned photos and one album in both directions through the GNOME editor."""
from pathlib import Path
import os
import re
import stat
import uuid

from duplicate_names import state
from gnome_named_mirror import digest, observe_transfers, publish
from immich_server import SERVER, png


def start_library(ui, media, url, key):
    chooser = ui.choose(media, media)
    ui.select('Synchronization mode', 'Bidirectional sync')
    ui.tap(0xff1b)
    assert ui.text('Immich album') == ''
    ui.control('Immich albums sync to subfolders. Unassigned files sync in the selected folder.', ('label',))
    ui.snapshot('librarySource')
    ui.click('Connection')
    ui.type('Immich API URL', url)
    ui.type('API key', key)
    ui.click('Allow an unencrypted HTTP connection')
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))
    return chooser, ui.wait(ui.watcher, 'started the library mirror watcher')


def verify(app, ui, media, profile, api, token, key, activity_case=None, *, many_folders=False):
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    album = 'Family archive'
    album_id = api.call('POST', '/albums', {'albumName': album}, headers)['id']
    downloads = [Path('remote-root.png'), Path(album, 'remote-album.png')]
    uploads = [Path('local-root.png'), Path(album, 'local-album.png')]
    activity = None
    if activity_case:
        from gnome_transfer_logs import TransferLogTrial
        downloads = [Path('received.png'), Path(album, 'received.png')]
        uploads = [Path('camera.png'), Path(album, 'camera.png')]
        activity = TransferLogTrial(profile, album_id, activity_case)
    files = downloads + uploads
    contents = {path: png() for path in files}
    assert len({digest(b) for b in contents.values()}) == 4
    ids = {}
    for path in downloads:
        seed = media.parent / path.name
        seed.write_bytes(contents[path])
        ids[path] = publish(api, token, album_id if path.parent.name else None, seed,
                            device_asset_id=path.as_posix() if activity else None)

    def search(**filters):
        page = api.call('POST', '/search/metadata', {'page': 1, 'size': 100, **filters}, headers)['assets']
        assert page.get('nextPage') is None
        return {entry['id']: entry['originalFileName'] for entry in page['items']}

    def verify_server(selected):
        assert [(a['id'], a['albumName']) for a in api.call('GET', '/albums', headers=headers)] == [(album_id, album)]
        all_photos = search()
        members = search(albumIds=[album_id])
        unassigned = search(isNotInAlbum=True)
        assert all_photos == {ids[p]: p.name for p in selected}
        assert members == {ids[p]: p.name for p in selected if p.parent.name}
        assert unassigned == {ids[p]: p.name for p in selected if not p.parent.name}
        for path in selected:
            assert api.call('GET', '/assets/' + ids[path] + '/original', headers=headers, raw=True) == contents[path]
        return {'library': all_photos, 'album': members, 'unassigned': unassigned}

    def file_identities(selected):
        result = {}
        for path in selected:
            item = media / path
            info = item.stat()
            assert item.read_bytes() == contents[path], path
            result[path.as_posix()] = dict(device=info.st_dev, inode=info.st_ino,
                                           modifiedNs=info.st_mtime_ns, sha256=digest(contents[path]))
        return result

    assert not list(media.iterdir())
    directory_ids = {}
    if many_folders:
        for folder in [f'Event-{i:03d}' for i in range(512)] + [album]:
            path = media / folder
            path.mkdir()
            directory_ids[folder] = path.stat().st_ino
    verify_server(downloads)
    with observe_transfers(api, assigned=activity.assigned if activity else None) as (url, transfers, reads):
        chooser, worker = start_library(ui, media, url, key)
        ui.wait(lambda: all((media / p).is_file() for p in downloads), 'both remote originals in their folders', 55)
        ui.wait(lambda: len(state(profile)[0]) == 2, 'two committed downloads')
        download_files = file_identities(downloads)
        for path in uploads:
            (media / path).write_bytes(contents[path])
        local_files = file_identities(uploads)
        ui.wait(lambda: len(state(profile)[0]) == 4, 'four committed library mappings', 60)
        rows, clock = state(profile)
        assert set(rows) == {p.as_posix() for p in files} and clock, rows
        for path in files:
            row = rows[path.as_posix()]
            if path in uploads:
                ids[path] = str(uuid.UUID(row[1]))
            assert row[1:6] == [ids[path], path.parent.name, len(contents[path]), int(path in downloads), 0], row
        assert len(set(ids.values())) == 4
        expected = [{'method': 'GET', 'id': ids[p], 'sha256': digest(contents[p]), 'status': 200} for p in downloads]
        expected.extend({'method': 'POST', 'id': ids[p], 'result': 'created', 'name': p.name,
                         'sha256': digest(contents[p]), 'status': 201} for p in uploads)
        members = verify_server(files)
        saved = ui.state()
        source, = saved['sources']
        assert source['mode'] == 'sync' and not source['albumName'] and source['path'] == str(media)
        assert saved['lastSuccessfulSync'] == clock
        ui.click('Overview')
        ui.snapshot('libraryAfterTransfers')
        ui.click('Quit')
        assert app.wait(timeout=15) == 0
        first_requests = list(transfers)
        assert sorted(first_requests, key=lambda e: e['id']) == sorted(expected, key=lambda e: e['id']), first_requests
        if activity:
            activity.check_first_session(media, ids, downloads, uploads)
        album_reads = reads.count(album_id)
        assert album_reads > 0
        reopened = ui.restart()
        next_worker = ui.wait(ui.watcher, 'restarted library mirror watcher')
        ui.wait(lambda: reads.count(album_id) > album_reads, 'fresh server inventory on restart', 45)
        ui.click('Overview')
        scan = '0 uploaded  ·  0 downloaded  ·  4 unchanged  ·  0 pending  ·  0 failed'
        ui.wait(lambda: any(n.get_role_name() == 'label' and n.get_name() == scan for n in ui.nodes()), scan, 55)
        ui.snapshot('libraryAfterRestart')
        restored = ui.state()
        assert app.pid != reopened.pid and worker != next_worker
        assert saved['revision'] == restored['revision'] and saved['sources'] == restored['sources']
        assert restored['lastSuccessfulSync'] == clock
        if not activity:
            ui.click('Quit')
            assert reopened.wait(timeout=15) == 0
        assert transfers == first_requests
        assert state(profile) == (rows, clock) and verify_server(files) == members
        local = file_identities(files)
        assert local == {**download_files, **local_files}
        assert {p.relative_to(media) for p in media.rglob('*.png')} == set(files)
        checked = {}
        if many_folders:
            actual = {p.name: p.stat().st_ino for p in media.iterdir() if p.is_dir()}
            assert {name: actual.get(name) for name in directory_ids} == directory_ids
            staging = actual.keys() - directory_ids.keys()
            for name in staging:
                # The Linux download publisher keeps an owner-only container in each destination.
                directory = media / name
                info = directory.lstat()
                assert re.fullmatch(r'\.ifw-internal-[0-9a-f]{32}', name), name
                assert stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o700
                assert info.st_uid == os.geteuid() and not any(directory.iterdir())
            checked['emptyStagingDirectories'] = len(staging)
            checked['originalDirectoryCount'] = len(directory_ids)
        if activity:
            checked['transferActivity'] = activity.check_restarted(ui, media, api, headers, transfers, rows, clock)
            ui.click('Quit')
            assert reopened.wait(timeout=15) == 0
            activity.finish()
    return dict(server=version, serverImage=SERVER, albumName=album, albumId=album_id, chooser=chooser,
                transfers=first_requests, repeatedTransfers=0, mappings=rows, accountClock=clock,
                membersAfterRestart=members, originalsAfterRestart=local, reopenedScan=scan,
                albumReadsAfterRestart=reads.count(album_id) - album_reads, revision=saved['revision'],
                desktopPids=[app.pid, reopened.pid], workerPids=[worker, next_worker], normalExits=[0, 0], **checked)
