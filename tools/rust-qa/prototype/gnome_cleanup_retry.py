"""Observe the packaged GNOME watcher after the real filesystem denies inbox cleanup."""
from contextlib import ExitStack
import os
import threading
import time

from accepted_clock import identity, invoke, state
from cleanup_retry import clock
from gnome_named_mirror import digest, observe_transfers
from immich_server import png


def verify(app, ui, media, profile, worker, api, key, expected):
    from gi.repository import GLib

    assert os.geteuid() != 0
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    album = 'Desktop cleanup recovery'
    album_id = api.call('POST', '/albums', {'albumName': album}, headers)['id']
    photo = media / 'camera.png'
    content = png()
    database = profile / 'active/sync-state.db'
    label = 'Permanently delete local files after verified upload'
    assigned = []
    release = threading.Event()

    def after_assignment(target, ids):
        if target == album_id:
            asset, = ids
            assigned.append(asset)
            if len(assigned) == 1:
                media.chmod(0o500)
            else:
                assert release.wait(50), 'Retry held at the verified album assignment'

    def check_remote():
        for query in ({}, {'albumIds': [album_id]}):
            assets = api.call('POST', '/search/metadata', dict(page=1, **query), headers)['assets']
            assert not assets.get('nextPage')
            item, = assets['items']
            assert item['id'] == assigned[0] and item['originalFileName'] == photo.name
        assert api.call('GET', '/assets/' + assigned[0] + '/original', headers=headers, raw=True) == content

    def labels():
        try:
            return [n.get_name() for n in ui.nodes() if n.get_role_name() == 'label']
        except GLib.Error:
            # A recently closed desktop may disappear during AT-SPI enumeration.
            return []

    def summary(suffix):
        current = labels()
        return next((s for title, s in zip(current, current[1:]) if title == 'Last scan' and s.endswith(suffix)), None)

    def shown_clock():
        return next((s for s in labels() if s.startswith('Last successful sync: ')), None)

    with observe_transfers(api, assigned=after_assignment) as (url, transfers, _), ExitStack() as cleanup:
        cleanup.callback(media.chmod, 0o700)
        cleanup.callback(release.set)
        chooser = ui.choose(media, media)
        ui.select('Synchronization mode', 'Upload all files')
        ui.tap(0xff1b)
        ui.type('Immich album', album)
        ui.click(label)
        assert ui.checked(label)
        ui.click('Connection')
        ui.type('Immich API URL', url)
        ui.type('API key', key)
        ui.click('Allow an unencrypted HTTP connection')
        ui.click('Save and apply')
        ui.control('Connection verified and configuration applied', ('label',))
        ui.wait(ui.watcher, 'initial watcher on the empty inbox')
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        argv = [str(worker), '--profile', str(profile)]
        selected = invoke(argv, os.environ, 'describe')
        source, = selected['sources']
        assert source['deleteAfterUpload'] and source['path'] == str(media) and source['mode'] == 'uploadAll'
        selected = invoke(argv, os.environ, 'save', dict(selected, maxAttempts=1, batchIntervalSeconds=1))
        assert selected['maxAttempts'] == selected['batchIntervalSeconds'] == 1 and not selected['lastSuccessfulSync']
        desktop = ui.restart()
        first = ui.wait(ui.watcher, 'restarted desktop with the selected retry settings')
        ui.click('Overview')
        ui.control('0 uploaded', ('label',), prefix=True)
        photo.write_bytes(content)
        original = identity(photo)
        failed = ui.wait(lambda: summary('1 failed'), 'failed local removal on the overview', 45)
        assert not os.access(media, os.W_OK) and original == identity(photo)
        assert ui.watcher() == first
        failed_state = state(database)
        row, = failed_state['sync_entries']
        assert row['asset_id'] == assigned[0] and row['last_synchronized_at_utc'] == clock(failed_state)
        assert row['relative_path'] == photo.name and row['album_name'] == album
        if expected == 'recover':
            expected_clock = 'Last successful sync: ' + clock(failed_state)
            ui.wait(lambda:shown_clock() == expected_clock, 'the committed upload time while removal is blocked')
            failure_clock = expected_clock
        else:
            visible = ui.wait(lambda: labels() or None, 'the overview from the older watcher')
            assert 'Last scan' in visible and not any(s.startswith('Last successful sync: ') for s in visible)
            failure_clock = None
        ui.snapshot('failedCleanup')
        check_remote()
        media.chmod(0o700)
        restored = time.monotonic()
        release.set()
        if expected == 'stuck-control':
            def old_watcher_stays_failed():
                assert ui.watcher() == first and identity(photo) == original and len(transfers) == 2
                return time.monotonic() - restored >= 10 and summary('1 failed')
            ui.wait(old_watcher_stays_failed, 'ten seconds of continuous failure after restored access', 18)
            assert state(database) == failed_state
            ui.click('Quit')
            assert desktop.wait(timeout=12) == 0
            desktop = ui.restart()
            new = ui.wait(ui.watcher, 'the previous package recovering after restart')
            assert first != new
        else:
            new = first
        ui.wait(lambda:not photo.exists() and not state(database)['sync_entries'], 'verified removal', 45)
        recovered_after = time.monotonic() - restored
        recovered = state(database)
        assert clock(recovered) > clock(failed_state)
        ui.wait(lambda:shown_clock() == 'Last successful sync: ' + clock(recovered),
                'the recovered transfer time on the overview')
        healthy = ui.wait(lambda:summary('0 failed'), 'a healthy scan on the overview')
        assert ui.watcher() == new
        assert [r['method'] for r in transfers] == ['POST','GET','POST','GET'], transfers
        assert all(r['id'] == assigned[0] and r['sha256'] == digest(content) for r in transfers)
        assert [(r['result'], r['status']) for r in transfers if r['method'] == 'POST'] == [
            ('created', 201), ('duplicate', 200)]
        assert assigned == [row['asset_id']] * 2
        check_remote()
        ui.snapshot('cleanupRecovered')
        ui.click('Quit')
        assert desktop.wait(timeout=12) == 0
        again = ui.restart()
        final_worker = ui.wait(ui.watcher, 'the watcher after a quiet restart')
        quiet = '0 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed'
        ui.wait(lambda:summary('0 failed') == quiet, 'quiet first scan on the reopened overview')
        ui.control('Last successful sync: ' + clock(recovered), ('label',))
        assert final_worker != new
        assert state(database) == recovered and not photo.exists() and len(transfers) == 4
        check_remote()
        ui.click('Quit')
        assert again.wait(timeout=12) == 0
        return dict(case=expected, uid=os.geteuid(), maxAttempts=1, batchIntervalSeconds=1, chooser=chooser,
                    server=version, protocol='Wayland', workerPids=[first,new,final_worker], assetId=assigned[0],
                    albumId=album_id, albumAssignments=assigned, originalIdentity=original, failed=failed,
                    failedOverviewClock=failure_clock, failedState=failed_state, recoveryState=recovered,
                    secondsFromReleaseToCleanup=recovered_after, recoveredSummary=healthy, quietRestart=quiet,
                    transfers=transfers)
