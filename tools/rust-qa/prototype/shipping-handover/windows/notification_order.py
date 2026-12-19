"""Exercise both orders of persistent file and access warnings on the Windows desktop."""
import argparse
import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'windows_guest.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(PROTO))
import download_order
import missing_named_album
import windows_editor
import windows_guest
import windows_tray


ASSET = 'order-original'
NAME = 'private-camera.jpg'
DATA = b'Independent private photo for real Windows notification ordering.'
MESSAGES = {'access': 'Check the server connection, API key and permissions in Connection.',
            'sync': 'Synchronization needs attention. Open Overview for details.'}


def observe(gui, home, first, previous):
    worker = gui.with_name(windows_guest.WORKER).resolve(strict=True)
    media, profile = home / 'Private album', home / 'profile'

    class Peer(missing_named_album.Peer):
        def do_POST(self):
            if self.path == '/api/search/metadata' and (home / 'sync').exists():
                self.server.assets = {ASSET: dict(download_order.asset('one', NAME, 2025, 2025), bytes=DATA)}
            super().do_POST()

        def do_GET(self):
            if self.path == f'/api/assets/{ASSET}/original':
                if self.headers.get('x-api-key') != download_order.KEY:
                    return self.reply(401, {})
                available = (home / 'release').exists()
                self.server.original_statuses.append([time.monotonic(), 200 if available else 503])
                if not available:
                    return self.reply(503, {})
            super().do_GET()

        def do_PATCH(self):
            if self.path != '/api/albums/not-a-valid-id' or not (home / 'deny').exists():
                return super().do_PATCH()
            self.body()
            if self.headers.get('x-api-key') != download_order.KEY:
                return self.reply(401, {})
            if not self.server.denials:
                (home / 'waiting').touch()
                deadline = time.monotonic() + 30
                while not (home / 'dispatch').exists() and time.monotonic() < deadline:
                    time.sleep(.04)
                if not (home / 'dispatch').exists():
                    return self.reply(503, {})
            self.server.denials.append(time.monotonic())
            self.reply(403, {})

    script = windows_editor.EDITOR_INPUT + windows_tray.TRAY_NATIVE + r"""
foreach($file in @('launch_controls.ps1','notification_surface.ps1','notification_order.ps1')) {
    . ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $env:IFW_NOTICE_SCRIPTS $file))))
}
"""
    with missing_named_album.albums.running_peer(Peer) as peer:
        missing_named_album.initialize(peer)
        peer.denials, peer.original_statuses = [], []
        session = download_order.Session(worker, home, peer, [media], selection=('One',), batch=1)
        draft, = session.call('describe')
        draft['localization']['language'] = 'en'
        session.call('save', payload=draft)
        config = profile / 'active/config.yaml'
        saved = config.read_bytes()
        env = dict(os.environ, IFW_OBSERVE_NOTIFICATION='1', IFW_NOTICE_EXPECT=MESSAGES[first],
                   IFW_NOTICE_ACCESS=MESSAGES['access'], IFW_NOTICE_SYNC=MESSAGES['sync'], IFW_NOTICE_FIRST=first,
                   IFW_NOTICE_GUI=str(gui), IFW_NOTICE_PROFILE=str(profile), IFW_NOTICE_MEDIA=str(media/NAME),
                   IFW_NOTICE_OLD=str(int(previous)), IFW_NOTICE_TEST_KEY=download_order.KEY,
                   IFW_NOTICE_AREA=str(home), IFW_NOTICE_SCRIPTS=str(HERE))
        try:
            ui = windows_guest.run_ps(script, env=env, timeout=160)
        finally:
            def observed(name):
                path = home / name
                return path.read_text('utf-8-sig', errors='replace') if path.is_file() else ''
            traces = dict(callbacks=observed('stderr'), events=observed('events'), denials=peer.denials,
                          originals=peer.original_statuses)
            assert download_order.KEY not in json.dumps(traces)
            print('IFW-PART ' + json.dumps({first+'-events': traces}), flush=True)
            for kind in MESSAGES:
                image = home / (kind+'.jpg')
                if image.is_file():
                    print('IFW-PART ' + json.dumps({first+'-'+kind: base64.b64encode(image.read_bytes()).decode()}), flush=True)
        assert len(peer.denials) >= 2 and len(peer.original_statuses) >= 3
        assert [code for _, code in peer.original_statuses] == [503]*(len(peer.original_statuses)-1) + [200]
        assert config.read_bytes() == saved and (media/NAME).read_bytes() == DATA
        with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
            row, = db.execute('SELECT relative_path,asset_id,file_size,direction,status FROM sync_entries')
            clock, = db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchone()
        assert row == (NAME, ASSET, len(DATA), 1, 0) and clock
        assert ui['shown'] == (1 if previous else 2) and ui['quitExit'] == 0
        assert ui['popups'][0]['message'] == MESSAGES[first]
        if not previous:
            other = 'access' if first == 'sync' else 'sync'
            assert ui['popups'][1]['message'] == MESSAGES[other] and ui['secondsBetween'] < 300
        return dict(first=first, previous=previous, ui=ui, traces=traces, row=row, fileId=(media/NAME).stat().st_ino,
                    fileSha256=hashlib.sha256(DATA).hexdigest(), transferClock=clock)


def trial(gui, home, previous):
    windows_guest.preflight()
    settings = (HERE / 'notification_settings.ps1').read_text('ascii')
    switches = windows_guest.run_ps(settings, env=dict(os.environ), timeout=55)
    results = {}
    try:
        for first in ('access', 'sync'):
            folder = home / first
            folder.mkdir()
            results[first] = observe(gui, folder, first, previous)
            print('IFW-PART ' + json.dumps({first+'-result': results[first]}), flush=True)
    finally:
        restored = windows_guest.run_ps(settings, env=dict(os.environ, IFW_NOTICE_RESTORE=json.dumps(switches['before'])), timeout=55)
        assert restored['after'] == switches['before']
    return dict(orders=results, notificationSettings=switches, restored=restored['after'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--previous', action='store_true', help='Expect only the first warning on the 1d00741 control')
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-notice-order-') as name:
        print(json.dumps(trial(opts.desktop.resolve(strict=True), Path(name), opts.previous), indent=2))
