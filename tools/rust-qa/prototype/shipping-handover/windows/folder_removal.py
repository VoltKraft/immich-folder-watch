"""Remove a running Windows editor's second folder and follow its originals through restart."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'windows_guest.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(PROTO))
import gnome_folder_selection as albums
import windows_editor
import windows_guest
import windows_tray


def trial(gui, home):
    windows_guest.preflight()
    worker = gui.with_name(windows_guest.WORKER).resolve(strict=True)
    profile = home / 'profile'
    folders = [home / ('Camera ' + letter) for letter in 'AB']
    for folder in folders:
        folder.mkdir()
    names = [albums.NAMES, ('live-a.jpg', 'live-b.jpg'), ('restart-a.jpg', 'restart-b.jpg')]
    content = [albums.DATA, (b'live A original', b'live B original'),
               (b'cold A original', b'cold B original')]
    active = {albums.NAMES[0]: 0, albums.NAMES[1]: 1}
    files = {}

    def run(action, draft=None):
        output = subprocess.run([worker, '--profile', profile, action], input=json.dumps(draft) if draft else '',
                                capture_output=True, encoding='utf-8', timeout=35, check=True)
        return json.loads(output.stdout)

    def write_pair(index):
        for i in (1, 0):
            name = names[index][i]
            path = folders[i] / name
            data = content[index][i]
            peer.allowed_uploads[name] = (data, None)
            path.write_bytes(data)
            files[path] = (path.stat().st_ino, data)

    def verify(expected):
        rows, clock = albums.database(profile)
        assert len(clock) == 1 and clock[0]
        by_name = {row['relative_path']: row for row in rows}
        assert len(rows) == len(expected) and set(by_name) == set(expected), rows
        assert set(peer.assets) == {'uploaded-' + name for name in expected}, peer.mutations
        assert len(peer.mutations) == 2 * len(expected), peer.mutations
        for name, pos in expected.items():
            asset_id = 'uploaded-' + name
            asset = peer.assets[asset_id]
            folder = folders[pos]
            data = files[folder / name][1]
            album_id = ('alpha','beta')[pos]
            assert asset['bytes'] == data and asset['album'] == album_id and not asset['trashed']
            assert peer.mutations.count(['POST', name, hashlib.sha256(data).hexdigest()]) == 1
            assert peer.mutations.count(['PUT', f'/api/albums/{album_id}/assets', [asset_id]]) == 1
            row = by_name[name]
            assert [row['source_path'],row['asset_id'],row['album_name'],row['file_size'],row['direction'],row['status']] == [
                str(folder),asset_id,albums.ALBUMS[pos],len(data),0,0], row
        observed = {}
        for path, (file_id, data) in files.items():
            assert file_id and path.stat().st_ino == file_id and path.read_bytes() == data
            observed[path.name] = {'fileId':file_id,'sha256':hashlib.sha256(data).hexdigest()}
        return dict(rows=by_name, clock=clock[0], files=observed, mutations=list(peer.mutations))

    def require_profile(draft, positions):
        assert [(s['path'], s['albumName']) for s in draft['sources']] == [
            (str(folders[i]), albums.ALBUMS[i]) for i in positions]

    def wait_for_mapping(name):
        end = time.monotonic() + 30
        while time.monotonic() < end:
            rows, _ = albums.database(profile)
            if any(row['relative_path'] == name for row in rows):
                return
            time.sleep(.1)
        raise TimeoutError((name, rows, peer.mutations))

    def gate(name):
        end = time.monotonic() + 55
        while not (home / name).is_file():
            if ui.done():
                ui.result()
                raise RuntimeError(f'Editor exited before {name}')
            if time.monotonic() > end:
                raise TimeoutError(name)
            time.sleep(.08)

    with albums.receiver() as peer:
        draft = run('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=albums.KEY,
                     allowInsecureHttp=True, batchIntervalSeconds=1,
                     sources=[dict(path=str(folder), albumName=albums.ALBUMS[i], mode='uploadAll',extensions=['.jpg'])
                              for i, folder in enumerate(folders)])
        draft['localization']['language'] = 'en'
        before = run('save', draft)['revision']
        write_pair(0)
        env = dict(os.environ, IFW_NOTICE_GUI=str(gui), IFW_NOTICE_PROFILE=str(profile), IFW_NOTICE_AREA=str(home),
                   IFW_NOTICE_SCRIPTS=str(HERE), IFW_SOURCE_A=str(folders[0]), IFW_SOURCE_B=str(folders[1]))
        script = windows_editor.EDITOR_INPUT + windows_tray.TRAY_NATIVE + r'''
foreach($file in @('launch_controls.ps1','notification_surface.ps1','folder_removal.ps1')) {
    . ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $env:IFW_NOTICE_SCRIPTS $file))))
}
'''
        with ThreadPoolExecutor(max_workers=1) as pool:
            ui = pool.submit(windows_guest.run_ps, script, env=env, timeout=220)
            gate('initial')
            initial = verify(active)
            (home / 'allow-cancel').touch()
            for name in ('cancelled', 'draft-removal'):
                gate(name)
                saved = run('describe')
                require_profile(saved, (0,1))
                assert saved['revision'] == before and verify(active) == initial
                (home / ('checked-' + name)).touch()
            gate('applied')
            saved = run('describe')
            require_profile(saved, (0,))
            assert saved['revision'] != before and verify(active) == initial
            write_pair(1)
            active[names[1][0]] = 0
            wait_for_mapping(names[1][0])
            (home / 'live-files').touch()
            gate('live-settled')
            live = verify(active)
            assert all(live['rows'][k] == v for k,v in initial['rows'].items()) and live['clock'] > initial['clock']
            (home / 'allow-restart').touch()
            gate('cold-settled')
            assert run('describe')['revision'] == saved['revision'] and verify(active) == live
            write_pair(2)
            active[names[2][0]] = 0
            wait_for_mapping(names[2][0])
            (home / 'cold-files').touch()
            observed = ui.result()
        final = verify(active)
        assert all(final['rows'][k] == v for k,v in live['rows'].items()) and final['clock'] > live['clock']
        assert run('describe')['revision'] == saved['revision']
        screenshot = base64.b64encode((home / 'remove-confirmation.jpg').read_bytes()).decode()
        print('IFW-PART ' + json.dumps({'remove-confirmation': screenshot}), flush=True)
        return dict(ui=observed, before=before, saved=saved['revision'], initial=initial, live=live, afterRestart=final)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-folder-removal-') as name:
        print(json.dumps(trial(args.desktop.resolve(strict=True), Path(name)), indent=2))
