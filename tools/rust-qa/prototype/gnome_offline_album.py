"""Reopen the ordinary GNOME editor after an independent client removes one album membership."""
import hashlib
import json
import os
from pathlib import Path
from contextlib import closing
import shutil
import sqlite3
import subprocess
import tempfile

from gnome_scan import ScanLabels, read_last_scan


def recovered_scan(ui):
    """Require the current scan of the surviving original after the editor restarts."""
    language = ScanLabels()
    return read_last_scan(ui, language, language.worker(unchanged=1))


def after_quit(ui, api, access, album, photo, sibling, before, mappings, inventory,
               transfers, reads, first_worker, *, case, assignments, interrupt_worker=None):
    reassigned = case == 'interrupted-removal-control'
    recover = case not in ('interrupted-removal-control', 'offline-removal-control')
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
    initial_assignments = len(assignments)
    clock = ui.state()['lastSuccessfulSync']
    interruption = None
    if interrupt_worker:
        from offline_membership_interruption import interrupt
        worker, profile = interrupt_worker
        database = profile / 'active' / 'sync-state.db'
        hot = case in ('hot-journal', 'hot-journal-control')
        at_journal = hot or case in ('interrupted-journal', 'interrupted-journal-control')
        with tempfile.TemporaryDirectory() as work:
            trace = interrupt(Path(work), [str(worker), '--profile', str(profile)], os.environ.copy(),
                              journal_after_rename=(photo.name, database) if at_journal else None,
                              at_database_sync=hot)
        recovered = list((photo.parent/'.ifw-internal-album-removals').glob('*/' + photo.name))
        journal = None
        if at_journal:
            retained, = recovered
            assert not photo.exists()
            journal_bytes = database.with_suffix('.db-journal').read_bytes()
            assert len(journal_bytes) > 512
            assert int.from_bytes(journal_bytes[16:20], 'big') > 0
            journal = dict(header=journal_bytes[:28].hex(), bytes=len(journal_bytes),
                           sha256=hashlib.sha256(journal_bytes).hexdigest(),
                           databaseSha256=hashlib.sha256(database.read_bytes()).hexdigest())
            if hot:
                # Reading the live hot family with SQLite could recover it before the product runs.
                assert journal_bytes[:8] == bytes.fromhex('d9d505f920a163d7')
                with tempfile.TemporaryDirectory() as scratch:
                    copy = Path(scratch) / database.name
                    shutil.copyfile(database, copy)
                    shutil.copyfile(database.with_suffix('.db-journal'), copy.with_suffix('.db-journal'))
                    with closing(sqlite3.connect(copy)) as reference:
                        assert reference.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
                        reference.row_factory = sqlite3.Row
                        rows = [dict(row) for row in reference.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
                    journal['rolledBackDatabaseSha256'] = hashlib.sha256(copy.read_bytes()).hexdigest()
                    assert journal['rolledBackDatabaseSha256'] != journal['databaseSha256']
            else:
                assert journal_bytes[:12] == bytes(12)
                rows = mappings()
            assert rows == before
        else:
            assert not recovered
            retained = photo
            rows = mappings()
        assert os.path.samestat(retained.stat(), original_stat) and retained.read_bytes() == original
        assert inventory(album) == kept and len(assignments) == initial_assignments
        assert all(t['method'] == 'GET' and t['id'] == asset for t in transfers[initial_transfers:])
        interruption = dict(trace=trace, rows=rows, requests=transfers[initial_transfers:],
                            localInode=retained.stat().st_ino, journal=journal)
        if case == 'hot-journal':
            pending = ui.state()
            assert pending['historyRecoveryPending'] and pending['lastSuccessfulSync'] is None
            assert hashlib.sha256(database.read_bytes()).hexdigest() == journal['databaseSha256']
            assert database.with_suffix('.db-journal').read_bytes() == journal_bytes
            interruption['passiveReadDeferred'] = True
        if case in ('interrupted-journal-control', 'hot-journal-control'):
            refusals = []
            observed = len(transfers)
            for _ in range(2):
                result = subprocess.run([worker, '--profile', profile, 'scan'], capture_output=True,
                                        text=True, timeout=30, stdin=subprocess.DEVNULL)
                assert result.returncode == 1 and not result.stdout
                assert json.loads(result.stderr) == {'error': 'the database journal requires inspection'}
                assert hashlib.sha256(database.read_bytes()).hexdigest() == journal['databaseSha256']
                assert database.with_suffix('.db-journal').read_bytes() == journal_bytes
                assert len(transfers) == observed and len(assignments) == initial_assignments
                refusals.append(json.loads(result.stderr))
            return dict(interruption=interruption, refusals=refusals, before=before, asset=asset,
                        siblingAsset=control['asset_id'], accountClock=clock)
    if reassigned:
        assert interruption and next(r for r in interruption['rows'] if r['asset_id'] == asset)['status'] == 1
    for stage in ('decision', 'restart'):
        read_count = reads.count(album)
        start = len(transfers)
        editor = ui.restart()
        pid = ui.wait(ui.watcher, 'new watcher for ' + stage)
        assert pid not in workers
        workers.append(pid)
        ui.click('Overview')
        ui.wait(lambda: reads.count(album) > read_count, 'read the changed album')
        expected_status = '1 failed' if case == 'offline-removal-control' else '0 failed'

        def decided():
            if recover:
                return None if photo.exists() else recovered_scan(ui)
            # Older controls either reassign the asset or leave a failed scan.
            try:
                labels = [n.get_name() for n in ui.nodes() if n.get_role_name() == 'label']
            except ui.access_error:
                return None
            if reassigned:
                if len(assignments) == initial_assignments:
                    return None
                return next((label for label in labels if label.endswith('0 pending  ·  0 failed')
                             and ('1 uploaded' in label or '2 unchanged' in label)), None)
            if not photo.exists():
                return None
            return next((label for label in labels if '0 uploaded' in label and '0 downloaded' in label
                         and label.endswith(expected_status)), None)

        scan = ui.wait(decided, 'completed the offline membership decision', 50)
        if case == 'hot-journal':
            assert clock
            ui.wait(lambda: ui.control('Last successful sync: ' + clock, ('label',)),
                    'restored transfer time in the open editor')
        ui.snapshot('offlineMembership' + stage.capitalize())
        ui.click('Quit')
        assert editor.wait(timeout=12) == 0
        state = ui.state()
        assert (state['lastSuccessfulSync'] != clock) == reassigned
        if case == 'hot-journal':
            assert not state['historyRecoveryPending']
        current = mappings()
        assert len(current) == 2 and control in current
        mapped, = [r for r in current if r['asset_id'] == asset]
        assert mapped['rowid'] == target['rowid'] and mapped['status'] == int(recover)
        if case == 'offline-removal-control':
            assert current == before
        copies = list((photo.parent/'.ifw-internal-album-removals').glob('*/' + photo.name))
        assert len(copies) == int(recover)
        retained = copies[0] if recover else photo
        assert os.path.samestat(retained.stat(), original_stat) and retained.read_bytes() == original
        assert os.path.samestat(sibling.stat(), sibling_stat) and sibling.read_bytes() == control_bytes
        extra_reads = transfers[start:]
        if reassigned and stage == 'decision':
            sent, = extra_reads
            assert sent['method'] == 'POST' and sent['id'] == asset and sent['result'] == 'duplicate'
            assert sent['sha256'] == hashlib.sha256(original).hexdigest()
        else:
            assert all(t['method'] == 'GET' and t['id'] == asset and t['sha256'] == hashlib.sha256(original).hexdigest()
                       for t in extra_reads), extra_reads
        if recover and stage == 'decision' and not interrupt_worker:
            assert extra_reads, 'Expected verification of the active Immich original'
        if (recover or reassigned) and stage == 'restart':
            assert not extra_reads and current == sessions[0]['rows']
        sessions.append(dict(stage=stage, overview=scan, worker=pid, rows=current, requests=extra_reads,
                             relativeFile=str(retained.relative_to(photo.parent)), inode=retained.stat().st_ino))
    assert inventory(album) == (sorted(kept + [(photo.name, asset)]) if reassigned else kept)
    assert inventory(surviving) == [(photo.name, asset)]
    assert assignments[initial_assignments:] == ([(album, [asset])] if reassigned else [])
    assert inventory() == sorted(kept + [(photo.name, asset)])
    assert api.call('GET', '/assets/' + asset + '/original', headers=access, raw=True) == original
    return dict(recovered=recover, reassigned=reassigned, assignments=assignments[initial_assignments:], album=album, survivingAlbum=surviving, asset=asset, siblingAsset=control['asset_id'],
                originalSha256=hashlib.sha256(original).hexdigest(), originalInode=original_stat.st_ino,
                before=before, sessions=sessions, workers=workers, accountClock=clock,
                requestsAfterOfflineChange=transfers[initial_transfers:], interruption=interruption)
