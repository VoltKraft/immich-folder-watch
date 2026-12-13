"""Observe missing named-album recovery from the ordinary GNOME Overview."""
import hashlib
import json
from pathlib import Path
import subprocess

import duplicate_album_titles as albums
import missing_named_album as fixture
from gnome_logs import invoke
from gnome_scan import ScanLabels, packaged_revision



def prepare(stack, exe, profile, media, mode, peer_type=fixture.Peer):
    peer = stack.enter_context(albums.running_peer(peer_type))
    fixture.initialize(peer)
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=albums.download_order.KEY,
                 allowInsecureHttp=True, batchIntervalSeconds=1,
                 sources=[{'path': str(media), 'mode': 'sync', 'albumName': fixture.TITLE, 'extensions': ['.jpg']}])
    draft['localization']['language'] = 'de' if mode == 'upload' else 'en'
    invoke(exe, profile, 'save', draft)
    return peer


def worker_scan(exe, profile, old):
    run = subprocess.run([exe.with_name('immich-folder-watch-worker'), '--profile', profile, 'scan', '--progress'],
                         capture_output=True, text=True, timeout=25)
    events = [json.loads(line) for line in run.stdout.splitlines()]
    summary = events[-1]
    assert summary['downloaded'] == summary['uploaded'] == summary['pending'] == 0, events
    if old:
        assert run.returncode == 0 and summary['failed'] == 0 and summary['syncError'] is None, events
    else:
        assert run.returncode == 1 and summary['failed'] == 1 and summary['syncError'] == fixture.ENGLISH, events
    return summary


def verify(app, exe, profile, media, peer, output, mode, initial, relaunch, ui):
    from gi.repository import GLib

    german = mode == 'upload'
    scan = ScanLabels(german, packaged_revision(exe))
    message = fixture.GERMAN if german else fixture.ENGLISH
    heading = 'Synchronisationsfehler' if german else 'Sync error'
    quit_button = 'Beenden' if german else 'Quit'

    def labels():
        def current():
            try:
                return [n.get_name() for n in ui.nodes() if n.get_role_name() == 'label']
            except GLib.Error:
                # AT-SPI can retire a node while an updated report replaces the Overview.
                return None
        return ui.wait(current, 'accessible Overview labels')

    def missing():
        shown = labels()
        return message if message in shown and heading in shown else None

    def idle(*expected):
        shown = labels()
        if ('Inaktiv' if german else 'Inactive') in shown and heading not in shown and message not in shown:
            return shown if scan.match(shown, *expected) else None

    def cold_start():
        nonlocal app
        ui.click(quit_button)
        assert app.wait(timeout=12) == 0
        app = relaunch()
        editors.append(app.pid)
        pids.append(ui.wait(ui.worker_pid, 'watcher after cold restart'))
        assert editors[0] != editors[-1] and pids[0] != pids[-1]
        assert Path(f'/proc/{pids[-1]}/exe').samefile(worker)

    events = {}
    worker = exe.with_name('immich-folder-watch-worker')
    editors = [app.pid]
    pids = [ui.wait(ui.worker_pid, 'named mirror watcher')]
    assert Path(f'/proc/{pids[0]}/exe').samefile(worker)
    ui.wait(lambda: peer.album_reads > 1, 'album listing by the desktop watcher')
    if mode == 'previous':
        events['missing'] = ui.wait(lambda: idle(scan.worker()), 'successful empty scan without a diagnostic')
        ui.snapshot('missingAlbumPrevious')
    else:
        events['missing'] = ui.wait(missing, 'name and recovery instructions on Overview')
        ui.snapshot('missingAlbum')
    assert albums.state(profile) == ({}, None) and not list(media.iterdir())
    assert not peer.originals and not peer.mutations, (peer.originals, peer.mutations)
    if mode == 'external':
        fixture.publish(peer)
        name, asset, data = fixture.REMOTE_NAME, fixture.REMOTE_ID, peer.assets[fixture.REMOTE_ID]['bytes']
    elif mode == 'upload':
        name, asset, data = fixture.LOCAL_NAME, fixture.LOCAL_ID, fixture.LOCAL_BYTES
        (media/name).write_bytes(data)
    if mode != 'previous':
        path = media/name
        def mapped():
            return albums.state(profile)[0].get(name, [0, None])[1] == asset
        transferred = scan.worker(downloaded=1) if mode == 'external' else scan.worker(uploaded=1)
        events['recovered'] = ui.wait(lambda: mapped() and idle(transferred, scan.worker(unchanged=1)),
                                      'mapped photo and cleared Overview error', 55)
        assert ui.worker_pid() == pids[0] and path.read_bytes() == data
        assert peer.assets[asset]['bytes'] == data and not peer.assets[asset]['trashed']
        saved = albums.state(profile)
        file_id = path.stat().st_ino
        original_requests = list(peer.originals)
        mutations = list(peer.mutations)
        if mode == 'external':
            assert original_requests == [asset] and not mutations
        else:
            assert peer.created == [fixture.CREATED_ALBUM] and peer.assets[asset]['album'] == fixture.CREATED_ALBUM
            assert mutations == [['POST', name, hashlib.sha256(data).hexdigest()], ['CREATE', fixture.TITLE],
                                 ['PUT', f'/api/albums/{fixture.CREATED_ALBUM}/assets', {'ids': [asset]}]], mutations
        ui.snapshot('recoveredAlbum')
        if mode == 'external':
            fixture.hide(peer)
            events['missingWithMapping'] = ui.wait(missing, 'missing album with a saved mapping', 55)
            ui.snapshot('missingAlbumWithMapping')
            assert ui.worker_pid() == pids[0] and albums.state(profile) == saved and path.stat().st_ino == file_id
        cold_start()
        if mode == 'external':
            events['reopenedWhileMissing'] = ui.wait(missing, 'missing album after restarting the editor')
            assert path.read_bytes() == data and path.stat().st_ino == file_id and albums.state(profile) == saved
            fixture.publish(peer)
        events['reopenedHealthy'] = ui.wait(lambda: idle(scan.worker(unchanged=1)),
                                           'healthy existing photo after restart', 55)
        ui.snapshot('reopenedAlbum')
        assert ui.worker_pid() == pids[-1]
        assert albums.state(profile) == saved and path.stat().st_ino == file_id and path.read_bytes() == data
        assert peer.originals == original_requests and peer.mutations == mutations
        events.update(row=saved[0][name], accountClock=saved[1], fileId=file_id)
    ui.click(quit_button)
    assert app.wait(timeout=12) == 0
    result = dict(gnome=subprocess.check_output(['gnome-shell','--version'],text=True).strip(), protocol='Wayland',
                  revision=scan.revision, case=mode, initialWorkerScan=initial,
                  editorPids=editors, watcherPids=pids, overview=events, albumQueries=peer.album_reads,
                  originalRequests=peer.originals, serverMutations=peer.mutations,
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (exe, worker)})
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
