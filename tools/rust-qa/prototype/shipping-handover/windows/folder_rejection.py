"""Observe Explorer after an invalid local source edit and a real refused Immich permission."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'windows_guest.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(PROTO))
import gnome_folder_selection as albums
import missing_named_album
import windows_editor
import windows_guest
import windows_tray


def trial(gui, home, previous):
    windows_guest.preflight()
    worker = gui.with_name(windows_guest.WORKER).resolve(strict=True)
    profile, media = home / 'profile', home / 'Local source'
    media.mkdir()
    photo, data = media / 'before.jpg', b'original before removing the last source'
    photo.write_bytes(data)
    file_id = photo.stat().st_ino

    class Peer(albums.FolderPeer):
        def reply(self, status, value):
            phase = 'remote' if (home / 'deny').exists() else 'local' if (home / 'applying-empty').exists() else 'startup'
            self.server.responses.append([phase, self.command, self.path, status])
            return super().reply(status, value)

        def do_POST(self):
            if self.path == '/api/assets' and (home / 'deny').exists():
                self.body()
                return self.reply(403, {})
            return super().do_POST()

    def run(action, draft=None):
        output = subprocess.run([worker, '--profile', profile, action], input=json.dumps(draft) if draft else '',
                                capture_output=True, encoding='utf-8', timeout=35, check=True)
        return json.loads(output.stdout)

    with missing_named_album.albums.running_peer(Peer) as peer:
        missing_named_album.initialize(peer)
        peer.albums, peer.responses = {'alpha':'Alpha'}, []
        peer.allowed_uploads = {photo.name: (data, 'alpha')}
        draft = run('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=albums.KEY,
                     allowInsecureHttp=True, batchIntervalSeconds=1,
                     sources=[dict(path=str(media),albumName='Alpha',mode='uploadAll',extensions=['.jpg'])])
        draft['localization']['language'] = 'en'
        saved = run('save', draft)
        config = profile / 'active/config.yaml'
        yaml = config.read_bytes()
        notice = 'Check the server connection, API key and permissions in Connection.'
        env = dict(os.environ, IFW_NOTICE_GUI=str(gui), IFW_NOTICE_PROFILE=str(profile), IFW_NOTICE_AREA=str(home),
                   IFW_NOTICE_SCRIPTS=str(HERE), IFW_SOURCE=str(media), IFW_NOTICE_OLD=str(int(previous)),
                   IFW_OBSERVE_NOTIFICATION='1', IFW_NOTICE_EXPECT=notice, IFW_NOTICE_MEDIA=str(photo),
                   IFW_NOTICE_TEST_KEY=albums.KEY)
        script = windows_editor.EDITOR_INPUT + windows_tray.TRAY_NATIVE + r'''
foreach($file in @('launch_controls.ps1','notification_surface.ps1','folder_rejection.ps1')) {
    . ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $env:IFW_NOTICE_SCRIPTS $file))))
}
'''
        ui = windows_guest.run_ps(script, env=env, timeout=160)
        assert photo.stat().st_ino == file_id and photo.read_bytes() == data
        digest = hashlib.sha256(data).hexdigest()
        asset = 'uploaded-' + photo.name
        assert peer.mutations == [['POST',photo.name,digest],['PUT','/api/albums/alpha/assets',[asset]]], peer.mutations
        assert peer.assets[asset]['bytes'] == data and peer.assets[asset]['album'] == 'alpha' and not peer.assets[asset]['trashed']
        assert run('describe')['revision'] == saved['revision'] and config.read_bytes() == yaml
        local = [r[1:] for r in peer.responses if r[0] == 'local']
        remote = [r[1:] for r in peer.responses if r[0] == 'remote']
        assert not local and ['POST','/api/assets',403] in remote, (local,remote)
        row, = albums.database(profile)[0]
        clock, = albums.database(profile)[1]
        assert row['asset_id'] == asset and clock == ui['initialClock'] and row['last_synchronized_at_utc'] == clock
        for name in ('local-rejection','remote-denial','shell-banner'):
            screenshot = base64.b64encode((home / (name+'.jpg')).read_bytes()).decode()
            print('IFW-PART ' + json.dumps({name: screenshot}), flush=True)
        return dict(previous=previous, ui=ui, localRequests=local, remoteRequests=remote, mutations=peer.mutations,
                    sourceSha256=digest,fileId=file_id,row=row,clock=clock,configSha256=hashlib.sha256(yaml).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--previous', action='store_true',help='Check the former false alarm on 3aa402b')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-empty-apply-') as name:
        print(json.dumps(trial(args.desktop.resolve(strict=True), Path(name), args.previous), indent=2))
