"""Reopen the ordinary GNOME editor after an independent client removes one album membership."""
import hashlib
import os
from pathlib import Path


def after_quit(ui, api, access, album, photo, sibling, before, mappings, inventory,
               transfers, reads, first_worker, *, recover):
    ui.wait(lambda: not Path('/proc', str(first_worker)).exists(), 'first watcher exited')
    original_stat, sibling_stat = photo.stat(), sibling.stat()
    original, control_bytes = photo.read_bytes(), sibling.read_bytes()
    target, = [r for r in before if r['relative_path'] == photo.name]
    control, = [r for r in before if r['relative_path'] == sibling.name]
    asset = target['asset_id']
    kept = [(sibling.name, control['asset_id'])]
    surviving = api.call('POST', '/albums', {'albumName': 'Surviving GNOME album'}, access)['id']
    assert surviving != album
    for method, album_id in [('PUT', surviving), ('DELETE', album)]:
        reply, = api.call(method, '/albums/' + album_id + '/assets', {'ids': [asset]}, access)
        assert reply['success'] and reply['id'] == asset
    assert inventory(album) == kept and inventory(surviving) == [(photo.name, asset)]

    workers = [first_worker]
    sessions = []
    initial_transfers = len(transfers)
    clock = ui.state()['lastSuccessfulSync']
    for stage in ('decision', 'restart'):
        read_count = reads.count(album)
        start = len(transfers)
        editor = ui.restart()
        pid = ui.wait(ui.watcher, 'new watcher for ' + stage)
        assert pid not in workers
        workers.append(pid)
        ui.click('Overview')
        ui.wait(lambda: reads.count(album) > read_count, 'read the changed album')
        expected_status = '0 failed' if recover else '1 failed'

        def decided():
            scan = next((n.get_name() for n in ui.nodes() if n.get_role_name() == 'label'
                         and '0 uploaded' in n.get_name() and '0 downloaded' in n.get_name()
                         and n.get_name().endswith(expected_status)), None)
            if (scan and photo.exists() != recover
                    and (not recover or '1 unchanged  ·  0 pending' in scan)):
                return scan

        scan = ui.wait(decided, 'completed the offline membership decision', 50)
        ui.snapshot('offlineMembership' + stage.capitalize())
        ui.click('Quit')
        assert editor.wait(timeout=12) == 0
        assert ui.state()['lastSuccessfulSync'] == clock
        current = mappings()
        assert len(current) == 2 and control in current
        mapped, = [r for r in current if r['asset_id'] == asset]
        assert mapped['rowid'] == target['rowid'] and mapped['status'] == int(recover)
        if not recover:
            assert current == before
        copies = list((photo.parent/'.ifw-internal-album-removals').glob('*/' + photo.name))
        assert len(copies) == int(recover)
        retained = copies[0] if recover else photo
        assert os.path.samestat(retained.stat(), original_stat) and retained.read_bytes() == original
        assert os.path.samestat(sibling.stat(), sibling_stat) and sibling.read_bytes() == control_bytes
        extra_reads = transfers[start:]
        assert all(t['method'] == 'GET' and t['id'] == asset and t['sha256'] == hashlib.sha256(original).hexdigest()
                   for t in extra_reads), extra_reads
        if recover and stage == 'decision':
            assert extra_reads, 'Expected verification of the active Immich original'
        if recover and stage == 'restart':
            assert not extra_reads and current == sessions[0]['rows']
        sessions.append(dict(stage=stage, overview=scan, worker=pid, rows=current,
                             relativeFile=str(retained.relative_to(photo.parent)), inode=retained.stat().st_ino))
    assert inventory(album) == kept and inventory(surviving) == [(photo.name, asset)]
    assert inventory() == sorted(kept + [(photo.name, asset)])
    assert api.call('GET', '/assets/' + asset + '/original', headers=access, raw=True) == original
    return dict(recovered=recover, album=album, survivingAlbum=surviving, asset=asset, siblingAsset=control['asset_id'],
                originalSha256=hashlib.sha256(original).hexdigest(), originalInode=original_stat.st_ino,
                before=before, sessions=sessions, workers=workers, accountClock=clock,
                requestsAfterOfflineChange=transfers[initial_transfers:])
