"""Detach a live named mirror, recover its first row and transfer another photo."""
from contextlib import closing, ExitStack
import errno
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from volume import Drive, digest, identity, lock_errno, mount_id, require_absent


ORIGINAL = 'first.jpg'
NEXT = 'arrival.jpg'
PHOTOS = {name: b'\xff\xd8\xff\xe0\x00\x04\xff\xffsynthetic ' + name.encode() + b'\xff\xd9' for name in (ORIGINAL, NEXT)}
ALBUM = 'named-camera'


def documents(stack, export, expected_provider, evidence):
    from gi.repository import Gio, GLib
    from flatpak import gnome_trial
    from unittest.mock import patch

    # Grant only the synthetic parent. The FUSE root stays mounted and the
    # watched Camera child vanishes when its own filesystem goes offline.
    runtime = Path(os.environ['XDG_RUNTIME_DIR'])
    with patch.object(gnome_trial, 'RUNTIME_DIR', runtime):
        view = gnome_trial.grant_directory(export)
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    name = 'org.freedesktop.portal.Documents'
    obj = '/org/freedesktop/portal/documents'
    token = view.parent.name
    assert view.parent.parent == runtime/'doc' and token not in ('', '.', '..', 'by-app')
    stack.callback(bus.call_sync, name, obj, name, 'Delete', GLib.Variant('(s)', (token,)),
                   None, Gio.DBusCallFlags.NONE, 5000, None)
    dbus = 'org.freedesktop.DBus'
    pid, = bus.call_sync(dbus, '/org/freedesktop/DBus', dbus, 'GetConnectionUnixProcessID',
                         GLib.Variant('(s)', (name,)), None, Gio.DBusCallFlags.NONE, 5000, None).unpack()
    provider = digest(Path(f'/proc/{pid}/exe'))
    assert provider == expected_provider and mount_id(view) != mount_id(export)
    evidence.update(documentsSha256=provider, grantMountId=mount_id(view), permissions=['read', 'write'])
    return view


def history(profile):
    active = profile/'active'
    db = active/'sync-state.db'
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as sql:
        sql.row_factory = sqlite3.Row
        sql.execute('BEGIN')
        rows = [dict(row) for row in sql.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]
        clocks = [dict(row) for row in sql.execute('SELECT rowid, * FROM sync_account_status ORDER BY rowid')]
    return dict(rows=rows, clocks=clocks, database=identity(db), config=digest(active/'config.yaml'))


def verify_history(state, source, expected):
    assert [row['relative_path'] for row in state['rows']] == expected
    assert len(state['clocks']) == int(bool(expected))
    for row in state['rows']:
        name = row['relative_path']
        assert row['asset_id'] == 'uploaded-' + name and row['file_size'] == len(PHOTOS[name])
        assert row['source_path'] == row['source_key'] == str(source) and row['album_name'] == 'Camera'
        assert row['direction'] == row['status'] == 0 and row['tombstone_expires_at_utc'] is None
        assert row['account_scope'] == state['clocks'][0]['account_scope']


def verify_peer(peer, expected):
    mutations = []
    for name in expected:
        identifier = 'uploaded-' + name
        asset = peer.assets[identifier]
        assert asset['album'] == ALBUM and asset['bytes'] == PHOTOS[name] and not asset['trashed']
        mutations.extend([['POST', name, hashlib.sha256(PHOTOS[name]).hexdigest()],
                          ['PUT', f'/api/albums/{ALBUM}/assets', {'ids': [identifier]}]])
    assert set(peer.assets) == {'uploaded-' + name for name in expected}
    assert peer.mutations == mutations and not peer.originals
    assert peer.albums == {ALBUM: 'Camera'}


def observe(exe, work, output, mode, launch, click, nodes, worker_pid, wait, stale_node, control,
            *, evidence, expected_provider):
    import gnome_missing_album
    from gnome_logs import invoke
    from gnome_scan import ScanLabels

    drive = Drive(work)
    profile = work/'mount-profile'
    worker = exe.with_name('immich-folder-watch-worker')
    original = drive.camera/ORIGINAL
    original.write_bytes(PHOTOS[ORIGINAL])
    stock = mode == 'stock-38'
    expected = [] if stock else [ORIGINAL]
    files = {ORIGINAL: identity(original)}
    evidence.update(originalDirectory=identity(drive.camera), phases={}, workers=[], mountIds=[])
    scan = ScanLabels()
    with ExitStack() as stack:
        evidence['mountIds'].append(stack.enter_context(drive.mounted()))
        view = documents(stack, drive.export, expected_provider, evidence) if expected_provider else drive.export
        source = view/'slot'/'Camera'
        assert lock_errno(original) == 0
        observed_errno = lock_errno(source/ORIGINAL)
        assert observed_errno == (errno.ENOSYS if stock else 0)
        evidence.update(savedPath=str(source), grantFlockErrno=observed_errno)
        peer = gnome_missing_album.prepare(stack, exe, profile, source, 'external')
        peer.albums = {ALBUM: 'Camera'}
        peer.allowed_uploads = {name: (data, ALBUM) for name, data in PHOTOS.items()}
        saved = invoke(exe, profile, 'describe')['sources']
        assert len(saved) == 1 and saved[0]['path'] == str(source) and saved[0]['mode'] == 'sync'
        config = digest(profile/'active/config.yaml')

        def start(phase):
            app = launch(profile, 'desktop-' + phase + '.log')
            pid = wait(worker_pid, 'ordinary watcher for ' + phase)
            assert Path(f'/proc/{pid}/exe').samefile(worker) and pid not in evidence['workers']
            evidence['workers'].append(pid)
            return app

        def checkpoint(phase, *, offline=False):
            def ready():
                assert app.poll() is None and worker_pid() == evidence['workers'][-1]
                try:
                    labels = [node.get_name() for node in nodes() if node.get_role_name() == 'label']
                except stale_node:
                    return None
                if 'Activity log' not in labels:
                    return None
                current = labels[:labels.index('Activity log')]
                if offline or stock:
                    if 'Sync error' not in current:
                        return None
                    error = current[current.index('Sync error') + 1:][:1]
                    if not error or 'Camera' not in error[0]:
                        return None
                    if offline:
                        return current if 'os error 2)' in error[0] or 'No such file' in error[0] else None
                    return current if 'os error 38' in error[0] and 'shared file locks' in error[0] else None
                if 'Sync error' not in current and 'Inactive' in current and scan.match(
                        current, scan.worker(unchanged=len(expected))):
                    return current
                return None

            overview = wait(ready, 'current Overview for ' + phase, 35)
            state = history(profile)
            assert state['config'] == config
            verify_history(state, source, expected)
            verify_peer(peer, expected)
            assert identity(drive.camera) == evidence['originalDirectory']
            if offline:
                require_absent(source)
                require_absent(drive.slot/'Camera')
                assert not list(drive.slot.iterdir()) and not list((view/'slot').iterdir())
            for name, file_id in files.items():
                assert identity(drive.camera/name) == file_id and (drive.camera/name).read_bytes() == PHOTOS[name]
                if not offline:
                    assert (source/name).read_bytes() == PHOTOS[name]
            evidence['phases'][phase] = dict(state=state, overview=overview, identities=dict(files),
                                             mutations=list(peer.mutations), originalReads=list(peer.originals))
            (output/(phase + '.json')).write_text(json.dumps(evidence['phases'][phase], indent=2) + '\n')
            return state

        app = start('initial')
        before = checkpoint('mounted')
        drive.detach()
        require_absent(source)
        assert checkpoint('offline', offline=True) == before
        evidence['mountIds'].append(drive.attach())
        assert len(set(evidence['mountIds'])) == 2 and lock_errno(source/ORIGINAL) == observed_errno
        assert checkpoint('restored') == before
        if not stock:
            arrival = drive.camera/NEXT
            arrival.write_bytes(PHOTOS[NEXT])
            files[NEXT] = identity(arrival)
            expected.append(NEXT)
            after = checkpoint('arrival')
            assert after['rows'][:1] == before['rows'] and after['database'] == before['database']
            assert after['clocks'][0]['last_successful_sync_utc'] > before['clocks'][0]['last_successful_sync_utc']
        else:
            after = before
        click('Quit')
        assert app.wait(timeout=15) == 0
        app = start('restart')
        assert checkpoint('reopened') == after
        click('Quit')
        assert app.wait(timeout=15) == 0
        assert history(profile) == after and invoke(exe, profile, 'describe')['sources'] == saved
        verify_peer(peer, expected)
        evidence.update(uploads=len(expected), negativeControl=stock, repeatTransfers=0, originalReads=len(peer.originals))
    evidence.update(finished=True, finalDetach=drive.bound is None)
