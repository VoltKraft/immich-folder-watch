"""Use the GNOME editor with a real Immich album whose title is reserved locally."""
import os
import re

from duplicate_names import state
from gnome_library_mirror import start_library
from gnome_named_mirror import digest, observe_transfers, publish
from immich_server import SERVER, png


def verify(app, ui, media, profile, api, token, key, case):
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    title = '.ifw-internal-test'
    held, healthy = (api.call('POST', '/albums', {'albumName': name}, headers)['id']
                     for name in (title, 'Family'))
    sources = {'Recovered/held.png': held, 'Family/family.png': healthy, 'root.png': None}
    expected, ids = {}, {}
    for path, album in sources.items():
        leaf = media.parent / path.split('/')[-1]
        expected[path] = png()
        leaf.write_bytes(expected[path])
        ids[path] = publish(api, token, album, leaf)
    assert len(set(ids.values())) == len(set(expected.values())) == 3

    def local(paths):
        rows, clock = state(profile)
        assert {k: v[1] for k, v in rows.items()} == {p: ids[p] for p in paths}
        assert {p.relative_to(media).as_posix() for p in media.rglob('*.png')} == set(paths)
        observed = {}
        for path in paths:
            file = media / path
            assert file.read_bytes() == expected[path]
            assert rows[path][2:6] == [file.parent.relative_to(media).name, len(expected[path]), 1, 0]
            observed[path] = file.stat()
        return rows, clock, observed

    def visible_report():
        for node in ui.nodes():
            if node.get_role_name() == 'label' and re.search(r'\b[1-9]\d* failed$', node.get_name()):
                return node.get_name()

    def library(**selection):
        page = api.call('POST', '/search/metadata', {'page': 1, **selection}, headers)['assets']
        assert not page.get('nextPage')
        return {r['id'] for r in page['items']}

    def server_state(held_title):
        assert {a['id']: a['albumName'] for a in api.call('GET', '/albums', headers=headers)} == {
            held: held_title, healthy: 'Family'}
        assert library() == set(ids.values()) and library(isNotInAlbum=True) == {ids['root.png']}
        for path, album in sources.items():
            if album:
                assert library(albumIds=[album]) == {ids[path]}
            assert api.call('GET', '/assets/' + ids[path] + '/original', headers=headers, raw=True) == expected[path]

    with observe_transfers(api) as (url, transfers, reads):
        chooser, watcher = start_library(ui, media, url, key)
        ui.click('Overview')
        first_status = ui.wait(visible_report, 'reported the reserved title in the library scan', 60)
        cause = None
        if case == 'reserved':
            def reported_title():
                return next((n.get_name() for n in ui.nodes() if n.get_role_name() == 'label'
                             and title in n.get_name() and 'rename the album' in n.get_name()), None)
            cause = ui.wait(reported_title, 'visible reserved album title and recovery instruction')
        admitted = [] if case == 'reserved-control' else ['Family/family.png', 'root.png']
        before, _, witnesses = local(admitted)
        assert not (media / title).exists()
        assert sorted(t['id'] for t in transfers) == sorted(ids[p] for p in admitted)
        server_state(title)
        ui.snapshot('reservedAlbum')
        api.call('PATCH', '/albums/' + held, {'albumName': 'Recovered'}, headers)
        ui.wait(lambda: len(state(profile)[0]) == 3, 'all three originals after correcting the album title', 90)
        assert ui.watcher() == watcher
        recovered, clock, files = local(sources)
        assert clock and all(recovered[p] == row and os.path.samestat(witnesses[p], files[p]) for p, row in before.items())
        assert sorted(transfers, key=lambda t: t['id']) == sorted((
            dict(method='GET', id=ids[p], sha256=digest(expected[p]), status=200) for p in sources), key=lambda t: t['id'])
        ui.click('Quit')
        assert app.wait(timeout=15) == 0
        mark = reads.count(held)
        reopened = ui.restart()
        after = ui.wait(ui.watcher, 'restarted the saved library mirror')
        assert app.pid != reopened.pid and watcher != after
        ui.click('Overview')
        ui.wait(lambda: reads.count(held) > mark, 'a new inventory on the second launch', 60)
        ui.control('0 uploaded  ·  0 downloaded  ·  3 unchanged  ·  0 pending  ·  0 failed', ('label',))
        ui.snapshot('reopenedLibrary')
        ui.click('Quit')
        assert reopened.wait(timeout=15) == 0
        rows, reopened_clock, final = local(sources)
        assert (rows, reopened_clock) == (recovered, clock) and len(transfers) == 3
        assert all(os.path.samestat(final[p], files[p]) for p in sources)
        server_state('Recovered')
    return dict(case=case, server=version, image=SERVER, chooser=chooser, firstScan=first_status, diagnosis=cause,
                duringRefusal=before, recoveredRows=rows, clockAfterRestart=clock, albumIds=[held, healthy],
                assetIds=ids, transfers=transfers, fileIdsAfterRestart={p: s.st_ino for p, s in final.items()},
                workerPids=[watcher, after], normalQuitExitCodes=[0, 0])
