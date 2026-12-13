"""Activate the real Explorer failure notification and check the existing editor and file."""
import argparse
import base64
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'windows_editor.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(PROTO))
import download_order
import missing_named_album
import windows_editor
import windows_guest
import windows_tray


ASSET = 'failure-notice-original'
NAME = 'private-camera.jpg'
DATA = b'private original from the synthetic notification album'
OLD = 'Synchronization needs attention. Open the activity log for details.'
CURRENT = 'Synchronization needs attention. Open Overview for details.'


def save_shell_observation(markers, statuses):
    evidence = {'statuses': statuses}
    for key, file in (('shell','shell.json'), ('callbacks','stderr')):
        if markers[file].is_file():
            evidence[key] = markers[file].read_text('utf-8-sig',errors='replace')
    for key, file in (('screenshotJpeg','shell.jpg'), ('centerJpeg','center.jpg')):
        if markers[file].is_file():
            evidence[key] = base64.b64encode(markers[file].read_bytes()).decode()
    print('IFW-PART '+json.dumps({'observer': evidence}),flush=True)


def trial(gui, home, previous):
    windows_guest.preflight()
    worker = gui.with_name('immich-folder-watch-worker.exe').resolve(strict=True)
    media, profile = home/'Private album', home/'profile'
    markers = {k:home/k for k in ('hidden','release','stderr','shell.jpg','center.jpg','shell.json')}
    error_path = media/NAME
    class Peer(missing_named_album.Peer):
        def do_POST(self):
            if self.path == '/api/search/metadata' and (home/'ready').exists():
                self.server.assets = {ASSET: dict(download_order.asset('one', NAME, 2025, 2025), bytes=DATA)}
            return super().do_POST()
        def do_GET(self):
            if self.path == f'/api/assets/{ASSET}/original':
                if self.headers.get('x-api-key') != download_order.KEY:
                    return self.reply(401, {})
                if not markers['release'].exists():
                    self.server.statuses.append(503)
                    return self.reply(503, {})
                self.server.statuses.append(200)
            return super().do_GET()

    # Keep the shared observers off the Windows command line.
    script = windows_editor.EDITOR_INPUT + windows_tray.TRAY_NATIVE + r"""
foreach($file in @('launch_controls.ps1','notification_surface.ps1','notification_action.ps1')) {
    . ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $env:IFW_NOTICE_SCRIPTS $file))))
}
"""
    with missing_named_album.albums.running_peer(Peer) as peer:
        missing_named_album.initialize(peer)
        peer.statuses = []
        session = download_order.Session(worker, home, peer, [media], selection=('One',), batch=1)
        draft, = session.call('describe')
        draft['localization']['language'] = 'en'
        saved, = session.call('save', payload=draft)
        assert saved['batchIntervalSeconds'] == 1
        config = (profile/'active/config.yaml').read_bytes()
        env = dict(os.environ, IFW_NOTICE_SCRIPTS=str(HERE), IFW_OBSERVE_NOTIFICATION='1', IFW_NOTICE_EXPECT=OLD if previous else CURRENT,
                   IFW_NOTICE_GUI=str(gui), IFW_NOTICE_PROFILE=str(profile), IFW_NOTICE_MEDIA=str(error_path),
                   IFW_NOTICE_AREA=str(home), IFW_NOTICE_OLD=str(int(previous)), IFW_NOTICE_TEST_KEY=download_order.KEY)
        settings = (HERE/'notification_settings.ps1').read_text('ascii')
        permitted = restored = None
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                running = pool.submit(windows_guest.run_ps, script, env=env, timeout=185)
                end = time.monotonic()+60
                while not markers['hidden'].exists():
                    if running.done():
                        running.result()
                    if time.monotonic() >= end:
                        raise TimeoutError('Editor did not hide from its Settings page')
                    time.sleep(.12)
                permitted = windows_guest.run_ps(settings, env=env, timeout=60)
                print('IFW-PART '+json.dumps({'switches': permitted}),flush=True)
                (home/'ready').touch()
                ui = running.result()
        except Exception:
            save_shell_observation(markers, peer.statuses)
            raise
        finally:
            if permitted:
                restored = windows_guest.run_ps(settings, env=dict(env, IFW_NOTICE_RESTORE=json.dumps(permitted['before'])), timeout=60)
                assert restored['after'] == permitted['before']
        clicked = ui['activatedByShellClick']
        if clicked:
            assert ui['message'] == env['IFW_NOTICE_EXPECT'] and ui['uiAfterActivation'] == ('Settings' if previous else 'Overview')
        else:
            assert ui['uiAfterActivation'] == 'Settings' and ui['nativeShown'] and 'message' not in ui
        assert len(peer.statuses) >= 3 and peer.statuses[-1] == 200 and set(peer.statuses[:-1]) == {503}, peer.statuses
        db = profile/'active/sync-state.db'
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as sql:
            row, = sql.execute('SELECT relative_path,asset_id,file_size,direction,status FROM sync_entries')
            assert row == (NAME, ASSET, len(DATA), 1, 0)
            clock, = sql.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchone()
            assert clock
        assert error_path.read_bytes() == DATA and config == (profile/'active/config.yaml').read_bytes()
        result = dict(previous=previous, ui=ui, notificationSettings=permitted, restoredSettings=restored, statuses=peer.statuses, row=row, transferClock=clock,
                    ntfsFileId=error_path.stat().st_ino, sha256=hashlib.sha256(DATA).hexdigest())
        save_shell_observation(markers, peer.statuses)
        if not clicked:
            print('IFW-PART '+json.dumps({'ordinaryReopen':result}),flush=True)
            raise RuntimeError('No matching physically visible failure notification; ordinary reopen and recovery verified')
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--previous', action='store_true', help='Expect the last tab on a46f9ad')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-notification-') as name:
        print(json.dumps(trial(args.desktop.resolve(strict=True), Path(name), args.previous), indent=2))
