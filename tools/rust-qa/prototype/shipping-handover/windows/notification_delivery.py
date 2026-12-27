"""Verify a native Shell rejection while a private NTFS mirror and editor stay open."""
import argparse
import base64
from contextlib import closing
from hashlib import sha256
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


NAME = 'continued.jpg'
ASSET = 'independent-during-delivery-failure'
DATA = b'Independent original while Windows notifications are unavailable.'
BODY = 'Check the server connection, API key and permissions in Connection.'


def trial(gui, home, previous):
    windows_guest.preflight()
    worker = gui.with_name(windows_guest.WORKER).resolve(strict=True)
    media, profile = home/'Pictures', home/'profile'

    class Peer(missing_named_album.Peer):
        def do_PATCH(self):
            if (self.path != '/api/albums/not-a-valid-id' or not (home/'begin-check').is_file()
                    or self.server.denials and not (home/'check-again').is_file()):
                return super().do_PATCH()
            self.body()
            if self.headers.get('x-api-key') != download_order.KEY:
                return self.reply(401, {})
            if not self.server.denials:
                (home/'waiting-for-shell').touch()
                limit = time.monotonic() + 35
                while not (home/'return-denial').is_file() and time.monotonic() < limit:
                    time.sleep(.025)
                if not (home/'return-denial').is_file():
                    return self.reply(503, {})
            self.server.denials.append(time.monotonic())
            self.reply(403, {})

        def do_POST(self):
            if self.path == '/api/search/metadata' and (home/'publish-photo').is_file():
                self.server.assets = {ASSET: dict(download_order.asset('one', NAME, 2025, 2025), bytes=DATA)}
            return super().do_POST()

    script = windows_editor.EDITOR_INPUT + windows_tray.TRAY_NATIVE + r"""
foreach($name in @('launch_controls.ps1','notification_surface.ps1','notification_delivery.ps1')){
    $scriptFile=Join-Path $env:IFW_NOTICE_SCRIPTS $name
    . ([ScriptBlock]::Create([IO.File]::ReadAllText($scriptFile)))
}
"""
    with missing_named_album.albums.running_peer(Peer) as peer:
        missing_named_album.initialize(peer)
        peer.denials = []
        session = download_order.Session(worker, home, peer, [media], selection=('One',), batch=1)
        draft, = session.call('describe')
        draft['localization']['language'] = 'en'
        draft['logging'].update(target='file', logDirectory='logs')
        session.call('save', payload=draft)
        yaml = profile/'active/config.yaml'
        before = yaml.read_bytes()
        env = dict(os.environ, IFW_OBSERVE_NOTIFICATION='1', IFW_NOTICE_EXPECT=BODY,
                   IFW_NOTICE_GUI=str(gui), IFW_NOTICE_PROFILE=str(profile), IFW_NOTICE_MEDIA=str(media/NAME),
                   IFW_NOTICE_AREA=str(home), IFW_NOTICE_OLD=str(int(previous)), IFW_NOTICE_TEST_KEY=download_order.KEY,
                   IFW_NOTICE_SCRIPTS=str(HERE), IFW_NOTICE_OS_SETTINGS=str(HERE/'notification_settings.ps1'))
        try:
            ui = windows_guest.run_ps(script, env=env, timeout=465)
        finally:
            trace = (home/'events').read_text('utf-8-sig',errors='replace') if (home/'events').is_file() else ''
            stderr = (home/'stderr').read_text('utf-8-sig',errors='replace') if (home/'stderr').is_file() else ''
            evidence = {'events':trace, 'callbacks':stderr, 'denials':peer.denials, 'originals':peer.originals}
            after_restart = home / 'stderr-second'
            if after_restart.is_file():
                evidence['callbacksAfterRestart'] = after_restart.read_text('utf-8-sig', errors='replace')
            assert download_order.KEY not in json.dumps(evidence)
            print('IFW-PART '+json.dumps({'deliveryEvents':evidence}),flush=True)
            for name in ('delivery-guidance','accepted-notification','restored-warning'):
                path = home/(name+'.jpg')
                if path.exists():
                    print('IFW-PART '+json.dumps({name:base64.b64encode(path.read_bytes()).decode()}),flush=True)
        assert before == yaml.read_bytes() and ui['draft'] == 'staged' and ui['quitExit'] == 0
        assert ui['knownShellRefusal'] and ui['watcherPreserved'] and ui['deliveryBanner'] != previous
        assert peer.originals == [ASSET] and len(peer.denials) == (1 if previous else 2)
        if not previous:
            assert ui['visibleAcceptedWarning'] and ui['diagnosis']['nextBody'] == BODY
            assert ui['diagnosis']['acceptedBody'] == 'Your requested scan has finished.'
        assert (media/NAME).read_bytes() == DATA
        with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
            row, = db.execute('SELECT relative_path,asset_id,file_size,direction,status FROM sync_entries')
            assert row == (NAME, ASSET, len(DATA), 1, 0)
            clock, = db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchone()
            assert clock
        return dict(previous=previous, ui=ui, evidence=evidence, row=row, clock=clock,
                    fileId=(media/NAME).stat().st_ino, fileSha256=sha256(DATA).hexdigest(),
                    configSha256=sha256(before).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--previous', action='store_true', help='Check the former stderr-only behavior on 49c8737')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-delivery-') as name:
        print(json.dumps(trial(args.desktop.resolve(strict=True), Path(name), args.previous), indent=2))
