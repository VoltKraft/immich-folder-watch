"""Reload an externally reordered source list, edit its selected album and compare two native uploads."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'windows_guest.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(PROTO))
import gnome_folder_selection as fixture
import windows_editor
import windows_guest
import windows_tray


def trial(gui, home, previous):
    windows_guest.preflight()
    worker = gui.with_name(windows_guest.WORKER).resolve(strict=True)
    profile = home / 'profile'
    folders = [home / ('Camera '+letter) for letter in 'AB']
    for folder in folders:
        folder.mkdir()

    def run(action, draft=None):
        output = subprocess.run([worker, '--profile', profile, action], input=json.dumps(draft) if draft else '',
                                capture_output=True, encoding='utf-8', timeout=35, check=True)
        return json.loads(output.stdout)

    def snapshot():
        db_path = profile / 'active/sync-state.db'
        with closing(sqlite3.connect(db_path.as_uri()+'?mode=ro', uri=True)) as db:
            mappings = db.execute('SELECT rowid,source_path,relative_path,album_name,asset_id,direction,status '
                                  'FROM sync_entries ORDER BY relative_path').fetchall()
            clocks = db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchall()
        return dict(mappings=mappings, clocks=clocks,
                    files=[{'fileId':p.stat().st_ino, 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in photos])

    script = windows_editor.EDITOR_INPUT + windows_tray.TRAY_NATIVE + r"""
foreach($file in @('launch_controls.ps1','notification_surface.ps1','folder_selection.ps1')) {
    . ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $env:IFW_NOTICE_SCRIPTS $file))))
}
"""
    with fixture.receiver() as peer:
        draft = run('describe')
        alpha, beta, edit = fixture.ALBUMS
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=fixture.KEY,
                     allowInsecureHttp=True, batchIntervalSeconds=1,
                     sources=[dict(path=str(folder), albumName=name, mode='uploadAll',extensions=['.jpg'])
                              for folder, name in zip(folders, (alpha, beta), strict=True)])
        draft['localization']['language'] = 'en'
        before = run('save', draft)['revision']
        photos = [folder / name for folder, name in zip(folders, fixture.NAMES, strict=True)]
        expected = (edit, beta) if previous else (alpha, edit)
        env = dict(os.environ, IFW_NOTICE_GUI=str(gui), IFW_NOTICE_PROFILE=str(profile), IFW_NOTICE_AREA=str(home),
                   IFW_NOTICE_SCRIPTS=str(HERE), IFW_NOTICE_OLD=str(int(previous)), IFW_SOURCE_A=str(folders[0]),
                   IFW_SOURCE_B=str(folders[1]), IFW_ALBUM_A=alpha, IFW_ALBUM_B=beta, IFW_ALBUM_EDIT=edit)
        def gate(name):
            end = time.monotonic() + 85
            while not (home / name).is_file():
                if ui.done():
                    ui.result()
                    raise RuntimeError(f'Editor exited before {name}')
                if time.monotonic() > end:
                    raise TimeoutError(name)
                time.sleep(.08)
        with ThreadPoolExecutor(max_workers=1) as pool:
            ui = pool.submit(windows_guest.run_ps, script, env=env, timeout=165)
            gate('selected-b')
            reordered = run('describe')
            assert [s['path'] for s in reordered['sources']] == list(map(str, folders))
            reordered['sources'].reverse()
            external = run('save', reordered)['revision']
            assert external != before
            (home / 'reordered').touch()
            gate('saved')
            saved = run('describe')
            assert saved['revision'] not in (before, external)
            assert [(s['path'], s['albumName']) for s in saved['sources']] == list(zip(map(str, reversed(folders)),reversed(expected),strict=True))
            for path, data in zip(photos, fixture.DATA, strict=True):
                path.write_bytes(data)
            (home / 'ready').touch()
            gate('transferred')
            inventory = fixture.verify_transfers(peer, expected)
            state = snapshot()
            for i, row in enumerate(state['mappings']):
                assert tuple(row[1:]) == (str(folders[i]), photos[i].name, expected[i], inventory[photos[i].name]['assetId'], 0, 0), row
            assert len(state['mappings']) == 2 and len(state['clocks']) == 1 and state['clocks'][0][0]
            (home / 'restart').touch()
            observed = ui.result()
        screenshot = base64.b64encode((home / 'selected-folder.jpg').read_bytes()).decode()
        print('IFW-PART ' + json.dumps({'selected-folder': screenshot}), flush=True)
        assert run('describe')['revision'] == saved['revision'] and snapshot() == state
        assert inventory == fixture.verify_transfers(peer, expected)
        return dict(previous=previous, ui=observed, before=before, external=external, saved=saved['revision'],
                    savedAlbums=[s['albumName'] for s in saved['sources']], inventory=inventory, state=state)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--previous', action='store_true', help='Check the former row-index selection in 2ed9f69')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-folder-order-') as name:
        print(json.dumps(trial(args.desktop.resolve(strict=True), Path(name), args.previous), indent=2))
