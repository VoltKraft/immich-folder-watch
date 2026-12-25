"""Exercise two distinct Linux album directories through a real Immich and GNOME restart."""
from pathlib import Path
from uuid import UUID

from duplicate_names import state
from gnome_library_mirror import start_library
from gnome_named_mirror import digest, observe_transfers, publish
from immich_server import SERVER, png


def verify(app, ui, media, profile, api, token, key, case):
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    literal, underscore = r'Family\2026', 'Family_2026'
    albums = {name: api.call('POST', '/albums', {'albumName': name}, headers)['id']
              for name in (literal, underscore)}
    downloads = [Path('root.png'), Path(literal, 'first.png'), Path(underscore, 'second.png')]
    uploads = [Path(literal, 'local-first.png'), Path(underscore, 'local-second.png')]
    contents = {p: png() for p in downloads + uploads}
    assert len({digest(b) for b in contents.values()}) == len(contents)
    assets = {}
    for path in downloads:
        seed = media.parent / path.name
        seed.write_bytes(contents[path])
        assets[path] = publish(api, token, albums.get(path.parent.name), seed)

    def server_assets(**filters):
        result = api.call('POST', '/search/metadata', {'page': 1, **filters}, headers)['assets']
        assert not result.get('nextPage')
        return {r['id'] for r in result['items']}

    def check_members():
        assert server_assets() == set(assets.values())
        assert server_assets(isNotInAlbum=True) == {assets[downloads[0]]}
        assert {a['albumName']:a['id'] for a in api.call('GET', '/albums', headers=headers)} == albums
        for title, album_id in albums.items():
            assert server_assets(albumIds=[album_id]) == {v for p, v in assets.items() if p.parent.name == title}
        for p, asset in assets.items():
            assert api.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == contents[p]

    def check_local(paths):
        rows, clock = state(profile)
        assert {p.relative_to(media) for p in media.rglob('*.png')} == set(paths)
        assert set(rows) == {p.as_posix() for p in paths}
        identities = {}
        for path in paths:
            row = rows[path.as_posix()]
            if path in uploads:
                assets[path] = str(UUID(row[1]))
            assert row[1:6] == [assets[path], path.parent.name, len(contents[path]), int(path in downloads), 0]
            local = media / path
            assert local.read_bytes() == contents[path]
            st = local.stat()
            identities[path.as_posix()] = [st.st_dev, st.st_ino, st.st_mtime_ns]
        assert len(set(assets.values())) == len(assets)
        return rows, clock, identities

    control = case == 'separators-control'
    admitted = downloads[:1] if control else downloads
    with observe_transfers(api) as (url, transfers, reads):
        chooser, first_worker = start_library(ui, media, url, key)
        ui.click('Overview')
        ui.wait(lambda: len(state(profile)[0]) == len(admitted), 'first library download mappings', 60)
        if control:
            ui.wait(lambda: any(n.get_role_name() == 'label' and 'same local directory' in n.get_name()
                                for n in ui.nodes()), 'the conflicting album directories')
        initial = check_local(admitted)
        check_members()
        ui.snapshot('albumDirectories')
        final_paths = admitted.copy()
        if not control:
            assert (media / literal).stat().st_ino != (media / underscore).stat().st_ino
            for path in uploads:
                (media / path).write_bytes(contents[path])
            final_paths.extend(uploads)
            ui.wait(lambda: len(state(profile)[0]) == len(final_paths), 'two independently committed album uploads', 65)
        final = check_local(final_paths)
        assert all(final[2][p] == info and final[0][p] == initial[0][p] for p, info in initial[2].items())
        check_members()
        expected = [dict(method='GET', id=assets[p], sha256=digest(contents[p]), status=200) for p in admitted]
        if not control:
            expected += [dict(method='POST', id=assets[p], result='created', name=p.name,
                              sha256=digest(contents[p]), status=201) for p in uploads]
        assert sorted(transfers, key=lambda x:x['id']) == sorted(expected, key=lambda x:x['id'])
        ui.click('Quit')
        assert app.wait(timeout=15) == 0
        original_requests = list(transfers)
        before_reads = {album: reads.count(album) for album in albums.values()}
        reopened = ui.restart()
        second_worker = ui.wait(ui.watcher, 'restarted the saved library mirror')
        assert reopened.pid != app.pid and second_worker != first_worker
        ui.click('Overview')
        if not control:
            ui.wait(lambda: all(reads.count(a) > n for a, n in before_reads.items()), 'both album inventories after restart', 60)
        scan = f'0 uploaded  ·  0 downloaded  ·  {len(final_paths)} unchanged  ·  0 pending  ·  {int(control)} failed'
        ui.control(scan, ('label',))
        ui.snapshot('reopenedAlbumDirectories')
        ui.click('Quit')
        assert reopened.wait(timeout=15) == 0
        assert check_local(final_paths) == final and transfers == original_requests
        check_members()
    return dict(case=case, server=version, image=SERVER, chooser=chooser, albums=albums,
                assetIds={p.as_posix():v for p, v in assets.items()}, requests=original_requests, restartScan=scan,
                mappings=final[0], accountClock=final[1], fileIds=final[2], repeatedTransfers=0,
                workerPids=[first_worker, second_worker], normalExits=[0, 0])
