"""Configure three folder modes in the native GNOME editor and pause, resume and reopen them."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import subprocess
import time

from gnome_named_mirror import observe_transfers
from immich_server import SERVER


MODES = {'all': ('uploadAll', 'Upload all files'), 'new': ('uploadNew', 'Upload new files'),
         'mirror': ('sync', 'Bidirectional sync')}


def configure(ui, folders, titles, url, key):
    for role, folder in folders.items():
        if role != 'all':
            ui.click('Add folder')
            ui.type('Local folder', str(folder))
        ui.tap(0xff1b)
        ui.select('Synchronization mode', MODES[role][1])
        ui.tap(0xff1b)
        ui.type('Immich album', titles[role])
        assert ui.text('Immich album') == titles[role]
    ui.click('Connection')
    ui.type('Immich API URL', url)
    ui.type('API key', key)
    ui.click('Allow an unencrypted HTTP connection')
    ui.click('Save and apply')
    ui.control('Connection verified and configuration applied', ('label',))
    ui.click('Overview')


def database(profile):
    uri = (profile/'active/sync-state.db').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(row) for row in conn.execute('select rowid, source_path, relative_path, asset_id, album_name, '
                    'file_size, direction, status, last_synchronized_at_utc from sync_entries order by rowid')]
        clocks = [dict(row) for row in conn.execute('select account_scope,last_successful_sync_utc from sync_account_status')]
        return {'rows': rows, 'clocks': clocks}


def identities(paths, bodies):
    result = {}
    for name, path in paths.items():
        st = path.stat()
        assert path.read_bytes() == bodies[name], name
        result[name] = dict(device=st.st_dev, inode=st.st_ino, mtimeNs=st.st_mtime_ns,
                            sha256=hashlib.sha256(bodies[name]).hexdigest())
    return result


def settled(ui):
    from gi.repository import GLib
    def idle():
        try:
            for node in ui.nodes():
                value = node.get_name() or ''
                if (node.get_role_name() == 'label' and value.startswith('0 uploaded  ·  0 downloaded  ·  ')
                        and value.endswith(' unchanged  ·  0 pending  ·  0 failed')):
                    return value
        except GLib.Error:
            # AT-SPI can remove a transient peer between enumeration and label lookup.
            return None
    return ui.wait(idle, 'completed watcher inventory with zero outstanding transfers', 50)


def verify(app, ui, media, profile, api, token, key):
    from three_modes import ALBUMS, PHOTOS, Scenario, original
    work = media.parent / 'three-mode-origin'
    work.mkdir()
    version = api.call('GET', '/server/version', headers={'x-api-key': key})
    assert tuple(version[field] for field in ('major', 'minor', 'patch')) == (3, 4, 2)
    remote = Scenario(api, token, key, work)
    remote.prepare()
    folders = {'all': media, 'new': media.parent/'New camera inbox', 'mirror': media.parent/'Album mirror'}
    for folder in (folders['new'], folders['mirror']):
        folder.mkdir()
    bodies = {name: original(name) for name in PHOTOS}
    paths = {name: folders[name.split('-')[0]]/name for name in PHOTOS}
    # GNOME 46 can complete a typed directory to its only child, which is
    # a file. Choose the empty directory first. Both initial photos must
    # already exist when Save and apply starts the first inventory.
    chooser = ui.choose(folders['all'], folders['all'])
    for name in ('all-initial.png', 'new-initial.png'):
        paths[name].write_bytes(bodies[name])
    watched_sources = {str(folders[role]): (mode[0], ALBUMS[role]) for role, mode in MODES.items()}
    results = {}

    def recorded(expected):
        return {r['relative_path'] for r in database(profile)['rows']} == set(expected)

    def snapshot(phase):
        db = database(profile)
        state = ui.state()
        assert {s['path']: (s['mode'], s['albumName']) for s in state['sources']} == watched_sources
        assert len(state['sources']) == 3 and state['hasApiKey']
        files = identities({name: path for name, path in paths.items() if path.exists()}, bodies)
        assert set(files) == {path.name for folder in folders.values() for path in folder.glob('*.png')}
        rows = {}
        for row in db['rows']:
            name = row['relative_path']
            role = name.split('-')[0]
            assert name not in rows and row['source_path'] == str(folders[role]) and row['album_name'] == ALBUMS[role]
            assert row['file_size'] == len(bodies[name]) and row['direction'] == int(role == 'mirror') and row['status'] == 0
            rows[name] = {**row, 'assetId': row['asset_id'], 'sha256': files[name]['sha256']}
        clock, = db['clocks']
        assert clock['last_successful_sync_utc'] == state['lastSuccessfulSync'] and state['lastSuccessfulSync']
        observed = {'files': files, 'rows': rows, 'clock': state['lastSuccessfulSync'], 'revision': state['revision']}
        checked = remote.verify(phase, observed)
        results[phase] = {'local': observed, 'server': checked, 'transfers': list(transfers)}
        return observed

    def verify_requests(expected, state):
        actual = []
        for entry in transfers:
            matches = [name for name, row in state['rows'].items() if row['assetId'] == entry['id']]
            assert len(matches) == 1, entry
            name, = matches
            method = 'GET' if name.startswith('mirror-') else 'POST'
            assert entry['method'] == method and entry['sha256'] == state['files'][name]['sha256']
            if method == 'POST':
                assert entry['name'] == name and entry['result'] == 'created' and entry['status'] == 201
            else:
                assert entry['status'] == 200
            actual.append(name)
        assert sorted(actual) == sorted(expected), (actual, expected)

    initial = {'all-initial.png', 'mirror-initial.png'}
    resumed = initial | {'all-paused.png', 'mirror-paused.png'}
    live = resumed | {'new-live.png'}
    with observe_transfers(api) as (url, transfers, reads):
        configure(ui, folders, ALBUMS, url, key)
        first = ui.wait(ui.watcher, 'started all three configured sources')
        ui.wait(lambda: recorded(initial), 'first Upload all and mirror transfer', 60)
        settled(ui)
        before = snapshot('initial')
        verify_requests(initial, before)
        ui.snapshot('threeModesConfigured')
        ui.click('Stop watching')
        ui.control('Watching stopped', ('label',))
        ui.wait(lambda: not ui.watcher(), 'stopped the first worker')
        assert snapshot('stopped') == before
        for name in ('all-paused.png', 'new-paused.png'):
            paths[name].write_bytes(bodies[name])
        remote.publish_paused()
        start = time.monotonic()
        time.sleep(2)
        assert ui.watcher() is None
        paused = snapshot('paused')
        assert (paused['rows'], paused['clock'], len(transfers)) == (before['rows'], before['clock'], 2)
        paused_seconds = time.monotonic() - start
        ui.snapshot('threeModesPaused')
        ui.click('Start watching')
        second = ui.wait(ui.watcher, 'restarted the three-source worker')
        ui.wait(lambda: recorded(resumed), 'Upload all catches up and the named mirror receives its new original', 60)
        settled(ui)
        after = snapshot('resumed')
        assert after['clock'] > before['clock'] and all(after['files'][n] == v for n, v in paused['files'].items())
        verify_requests(resumed, after)
        paths['new-live.png'].write_bytes(bodies['new-live.png'])
        ui.wait(lambda: recorded(live), 'new photo uploaded after active monitoring resumed', 65)
        settled(ui)
        running = snapshot('live')
        assert running['clock'] > after['clock']
        verify_requests(live, running)
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        read_count = len(reads)
        reopened = ui.restart()
        third = ui.wait(ui.watcher, 'started saved profile again')
        ui.wait(lambda: len(reads) > read_count, 'a new inventory of the configured Immich album', 40)
        idle = settled(ui)
        again = snapshot('restart')
        assert again == running
        verify_requests(live, again)
        assert len(set((first, second, third))) == 3
        ui.snapshot('threeModesRestarted')
        ui.click('Quit')
        assert reopened.wait(timeout=12) == 0
    return {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
            'protocol': 'Wayland', 'server': version, 'serverImage': SERVER, 'chooser': chooser,
            'sources': watched_sources, 'phases': results,
            'watchedPids': [first, second, third], 'editorPids': [app.pid, reopened.pid], 'normalExits': [0, 0],
            'observedPauseSeconds': paused_seconds, 'restartInventoryReads': len(reads)-read_count,
            'restartOverview': idle, 'sourceRevision': Path(app.args[0]).resolve().with_name('REVISION.txt').read_text().strip()}
