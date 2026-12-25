"""Read the packaged GNOME watcher's transfer clock across a refused upload mapping."""
from contextlib import closing
import os
import signal
import sqlite3
import threading

from accepted_clock import clear_mapping_refusal, set_mapping_refusal
from gnome_named_mirror import digest, observe_transfers
from immich_server import png


def history(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute('BEGIN')
        rows = [dict(row) for row in db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
        clock, = db.execute('SELECT account_scope, last_successful_sync_utc FROM sync_account_status')
        return dict(rows=rows, account=clock[0], clock=clock[1])


def verify(app, ui, media, profile, api, key, expected):
    database = profile / 'active/sync-state.db'
    album = 'Upload recovery'
    headers = {'x-api-key': key}
    album_id = api.call('POST', '/albums', {'albumName': album}, headers)['id']
    seed, arrival = media / 'previous.png', media / 'new-arrival.png'
    originals = {p.name: png() for p in (seed, arrival)}
    installed, armed = threading.Event(), threading.Event()
    accepted = []

    def after_assignment(target, ids):
        if armed.is_set() and not installed.is_set():
            assert target == album_id and len(ids) == 1
            set_mapping_refusal(database)
            accepted.extend(ids)
            installed.set()

    def check_remote(expected_ids):
        for query in ({}, {'albumIds': [album_id]}):
            result = api.call('POST', '/search/metadata', dict(page=1, **query), headers)['assets']
            assert not result.get('nextPage') and len(result['items']) == len(expected_ids)
            assert {a['originalFileName']: a['id'] for a in result['items']} == expected_ids
        for name, asset in expected_ids.items():
            assert api.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == originals[name]
            assert (media / name).read_bytes() == originals[name]

    def file_ids():
        return {p.name: (p.stat().st_dev, p.stat().st_ino) for p in (seed, arrival)}

    def scan_with_error():
        for item in ui.nodes():
            name = item.get_name()
            if item.get_role_name() == 'label' and name.startswith('0 uploaded') and name.endswith('1 failed'):
                return name
        return None

    with observe_transfers(api, assigned=after_assignment) as (url, transfers, _):
        chooser = ui.choose(media, media)
        ui.select('Synchronization mode', 'Upload all files')
        ui.type('Immich album', album)
        ui.click('Connection')
        ui.type('Immich API URL', url)
        ui.type('API key', key)
        ui.click('Allow an unencrypted HTTP connection')
        ui.click('Save and apply')
        ui.control('Connection verified and configuration applied', ('label',))
        ui.click('Overview')
        first = ui.wait(ui.watcher, 'initial packaged watcher')
        seed.write_bytes(originals[seed.name])
        ui.control('1 uploaded', ('label',), prefix=True)
        before = history(database)
        first_row, = before['rows']
        assert first_row['relative_path'] == seed.name and first_row['last_synchronized_at_utc'] == before['clock']
        expected_ids = {seed.name: first_row['asset_id']}
        check_remote(expected_ids)
        armed.set()
        arrival.write_bytes(originals[arrival.name])
        initial_ids = file_ids()
        assert installed.wait(40), 'New original did not reach its Immich album'
        failed_scan = ui.wait(scan_with_error, 'the refused mapping on the overview', 45)
        intermediate = history(database)
        assert intermediate['rows'] == before['rows'] and intermediate['account'] == before['account']
        if expected == 'separate-control':
            assert intermediate['clock'] > before['clock'], intermediate
        else:
            assert intermediate['clock'] == before['clock'], intermediate
        assert ui.watcher() == first
        with os.fdopen(os.pidfd_open(first), 'rb', closefd=True) as watcher:
            signal.pidfd_send_signal(watcher.fileno(), signal.SIGKILL)
        ui.wait(lambda: ui.watcher() is None, 'watcher exit')
        assert history(database) == intermediate
        assert len(accepted) == 1
        expected_ids[arrival.name] = accepted[0]
        check_remote(expected_ids)
        assert initial_ids == file_ids()
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        clear_mapping_refusal(database)
        resumed = ui.restart()
        second = ui.wait(ui.watcher, 'watcher after removing the mapping refusal')
        ui.control('1 uploaded', ('label',), prefix=True)
        recovered = history(database)
        previous, current = recovered['rows']
        assert previous == first_row and current['relative_path'] == arrival.name
        assert current['asset_id'] == accepted[0] and current['direction'] == current['status'] == 0
        assert current['album_name'] == album and current['last_synchronized_at_utc'] == recovered['clock']
        assert recovered['account'] == before['account'] and recovered['clock'] > intermediate['clock']
        check_remote(expected_ids)
        ui.click('Quit')
        assert resumed.wait(timeout=12) == 0
        again = ui.restart()
        third = ui.wait(ui.watcher, 'final watcher')
        summary = '0 uploaded  ·  0 downloaded  ·  2 unchanged  ·  0 pending  ·  0 failed'
        ui.control(summary, ('label',))
        ui.snapshot('reopenedAfterUpload')
        ui.click('Quit')
        assert again.wait(timeout=12) == 0
        assert len({first, second, third}) == 3 and history(database) == recovered and initial_ids == file_ids()
        check_remote(expected_ids)
        assert [(r['name'], r['result'], r['id'], r['status'], r['sha256']) for r in transfers] == [
            (p.name, result, expected_ids[p.name], status, digest(originals[p.name])) for p, result, status in
            ((seed, 'created', 201), (arrival, 'created', 201), (arrival, 'duplicate', 200))]
        return dict(case=expected, server=api.call('GET', '/server/version', headers=headers), chooser=chooser,
                    interruption='worker SIGKILL after refused mapping', before=before, afterRefusal=intermediate,
                    refusedScan=failed_scan, afterRecovery=recovered, afterRestart=summary, fileIds=initial_ids,
                    albumId=album_id, albumMembers=expected_ids, transfers=transfers, workerPids=[first, second, third])
