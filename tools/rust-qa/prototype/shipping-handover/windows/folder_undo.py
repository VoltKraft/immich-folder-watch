"""Undo an album edit after removing its former neighbor and verify the resulting Windows upload."""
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


def trial(gui, home, previous):
    windows_guest.preflight()
    worker = gui.with_name(windows_guest.WORKER).resolve(strict=True)
    profile = home / 'profile'
    folders = [home / ('Folder '+letter) for letter in 'AB']
    for folder in folders:
        folder.mkdir()

    def run(action, draft=None):
        output = subprocess.run([worker, '--profile', profile, action], input=json.dumps(draft) if draft else '',
                                capture_output=True, encoding='utf-8', timeout=35, check=True)
        return json.loads(output.stdout)

    def gate(name):
        end = time.monotonic() + 55
        while not (home / name).is_file():
            if ui.done():
                ui.result()
                raise RuntimeError(f'Editor exited before {name}')
            if time.monotonic() > end:
                raise TimeoutError(name)
            time.sleep(.1)

    edited_a = 'aardvark album'
    expected = edited_a if previous else 'Beta'
    album_id = 'retired' if previous else 'beta'
    with albums.receiver() as peer:
        peer.albums['retired'] = edited_a
        draft = run('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=albums.KEY,
                     allowInsecureHttp=True, batchIntervalSeconds=1,
                     sources=[dict(path=str(folder), albumName=albums.ALBUMS[i], mode='uploadAll',extensions=['.jpg'])
                              for i, folder in enumerate(folders)])
        draft['localization']['language'] = 'en'
        before = run('save', draft)['revision']
        env = dict(os.environ, IFW_NOTICE_GUI=str(gui), IFW_NOTICE_PROFILE=str(profile), IFW_NOTICE_AREA=str(home),
                   IFW_NOTICE_SCRIPTS=str(HERE), IFW_SOURCE_A=str(folders[0]), IFW_SOURCE_B=str(folders[1]),
                   IFW_ALBUM_EXPECT=expected, IFW_NOTICE_OLD=str(int(previous)))
        script = windows_editor.EDITOR_INPUT + windows_tray.TRAY_NATIVE + r'''
foreach($file in @('launch_controls.ps1','notification_surface.ps1','folder_undo.ps1')) {
    . ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $env:IFW_NOTICE_SCRIPTS $file))))
}
'''
        with ThreadPoolExecutor(max_workers=1) as pool:
            ui = pool.submit(windows_guest.run_ps, script, env=env, timeout=160)
            gate('applied')
            saved = run('describe')
            assert saved['revision'] != before and [(s['path'],s['albumName']) for s in saved['sources']] == [(str(folders[1]),expected)]
            photo, data = folders[1] / 'after-undo.jpg', b'B original after undoing its album edit'
            peer.allowed_uploads[photo.name] = (data, album_id)
            photo.write_bytes(data)
            stat = photo.stat()
            end = time.monotonic() + 30
            while time.monotonic() < end:
                rows, clock = albums.database(profile)
                if rows:
                    break
                time.sleep(.1)
            row, = rows
            asset = 'uploaded-' + photo.name
            digest = hashlib.sha256(data).hexdigest()
            assert [row['source_path'],row['album_name'],row['asset_id'],row['relative_path']] == [str(folders[1]),expected,asset,photo.name]
            assert len(clock) == 1 and clock[0] and row['file_size'] == len(data)
            (home / 'mapped').touch()
            observed = ui.result()
        assert albums.database(profile) == (rows,clock) and run('describe')['revision'] == saved['revision']
        assert photo.stat().st_ino == stat.st_ino and photo.read_bytes() == data and peer.assets[asset]['bytes'] == data
        assert peer.assets[asset]['album'] == album_id and not peer.assets[asset]['trashed'] and set(peer.assets) == {asset}
        assert peer.mutations == [['POST',photo.name,digest],['PUT',f'/api/albums/{album_id}/assets',[asset]]], peer.mutations
        screenshot = base64.b64encode((home / 'after-undo.jpg').read_bytes()).decode()
        print('IFW-PART ' + json.dumps({'after-undo': screenshot}), flush=True)
        return dict(previous=previous, ui=observed, before=before, saved=saved['revision'], row=row, clock=clock[0],
                    fileId=stat.st_ino,sha256=digest,album=album_id,requests=peer.mutations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--previous', action='store_true', help='Verify the former cross-folder undo on 3aa402b')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-folder-undo-') as name:
        print(json.dumps(trial(args.desktop.resolve(strict=True), Path(name), args.previous), indent=2))
