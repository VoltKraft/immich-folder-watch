"""Exercise a local deletion or remote album unassignment on the ordinary NTFS desktop."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import http.client
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import subprocess
import threading
import time


HERE = Path(__file__).resolve().parent
ALBUM_TRIAL = runpy.run_path(str(HERE / 'large_folder_deletion.py'))
album = ALBUM_TRIAL['album']
rows = ALBUM_TRIAL['rows']


DESKTOP = (HERE / 'windows_watch_cycle.ps1').read_text(encoding='ascii')


def trial(gui, worker, area, expected, *, album_unassigned=False):
    gui, worker = Path(gui).resolve(strict=True), Path(worker).resolve(strict=True)
    outcomes = ('preserve', 'recover') if album_unassigned else ('preserve', 'trash')
    if worker != gui.with_name('immich-folder-watch-worker.exe') or expected not in outcomes:
        raise ValueError('Expected the matching portable executables and a known album outcome')
    area.mkdir()
    media, profile = area / 'media', area / 'profile'
    media.mkdir()
    argv = [worker, '--profile', profile]
    env = dict(os.environ, IFW_LARGE_GUI=str(gui), IFW_LARGE_PROFILE=str(profile),
               IFW_LARGE_ROOT=str(area), IFW_LARGE_FAILURES=str(int(expected == 'preserve')))
    host = runpy.run_path(str(HERE / 'windows_guest.py'))
    controls = (HERE / 'launch_controls.ps1').read_text(encoding='ascii')
    script = runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT'] + controls + DESKTOP
    with ThreadingHTTPServer(('127.0.0.1', 0), ALBUM_TRIAL['Peer']) as peer:
        peer.albums = {album.ALBUM: album.TITLE}
        peer.assets = {album.photo(i): album.original(album.photo(i)) for i in range(album.BASE_COUNT)}
        peer.originals, peer.mutations, peer.details, peer.pages = [], [], [], []
        peer.wrong_original = None
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            draft = json.loads(subprocess.check_output([*argv, 'describe'], timeout=30))
            draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=album.flow['KEY'],
                         allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                         fileReadyTimeoutSeconds=3, localization=dict(draft['localization'], language='en'),
                         sources=[dict(path=str(media), mode='sync', albumName=album.TITLE, extensions=['.jpg'])])
            subprocess.run([*argv, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True, timeout=30)
            with ThreadPoolExecutor(1) as pool:
                gui_result = pool.submit(host['run_ps'], script, env=env, timeout=280)

                def wait(condition, description, timeout):
                    deadline = time.monotonic() + timeout
                    while not condition():
                        if gui_result.done():
                            gui_result.result()
                            raise RuntimeError('Editor exited before ' + description)
                        if time.monotonic() >= deadline:
                            raise TimeoutError(description)
                        time.sleep(.1)

                try:
                    wait(lambda: len(peer.originals) == album.BASE_COUNT and len(rows(profile)) == album.BASE_COUNT,
                         'first 256 files', 180)
                    (area / 'ready').touch()
                    wait((area / 'add').is_file, 'first complete scan in the visible editor', 30)
                    target = album.photo(album.BASE_COUNT)
                    original = album.original(target)
                    peer.assets = dict(peer.assets, **{target: original})
                    wait((area / 'remove').is_file, 'tail mapping in the visible editor', 60)
                    before = rows(profile)
                    path = media / original['name']
                    assert len(before) == 257 and path.read_bytes() == original['bytes'] and not peer.mutations
                    page_start = len(peer.pages)
                    if album_unassigned:
                        local_files = runpy.run_path(str(HERE / 'large_album_unassign.py'))['local_files']
                        confirmed = path.stat()
                        original['album'] = None
                    else:
                        path.unlink()
                    wait(lambda: peer.pages[page_start:].count((album.ALBUM, 2)) >= 3,
                         'three post-removal inventory pages', 85)
                    if album_unassigned:
                        recovery = local_files(media, path.name, confirmed, original['bytes'], expected == 'recover')
                    (area / 'observed').touch()
                    wait((area / 'restarted').is_file, 'new watcher after the Stop and Start buttons', 90)
                    restart_page = len(peer.pages)
                    wait(lambda: peer.pages[restart_page:].count((album.ALBUM, 2)) >= 3,
                         'three new inventory pages from the restarted watcher', 85)
                    (area / 'restart-observed').touch()
                    result = gui_result.result()
                finally:
                    (area / 'cancel').touch()
            after = rows(profile)
            requested = [['DELETE', '/api/assets', {'ids': [target], 'force': False}]] if expected == 'trash' else []
            assert peer.mutations == requested and original['trashed'] == (expected == 'trash'), (
                peer.mutations, requested, after.get(path.name), result)
            assert before.keys() == after.keys() and before[path.name][:3] == after[path.name][:3]
            assert after[path.name][3] == int(expected != 'preserve') and bool(after[path.name][4]) == (expected != 'preserve')
            if album_unassigned:
                assert recovery == local_files(media, path.name, confirmed, original['bytes'], expected == 'recover')
                assert original['album'] is None
                with closing(http.client.HTTPConnection('127.0.0.1', peer.server_port, timeout=5)) as conn:
                    conn.request('GET', f'/api/assets/{target}/original', headers={'x-api-key': album.flow['KEY']})
                    response = conn.getresponse()
                    assert response.status == 200 and response.read() == original['bytes']
                result.update(recoveryFile=recovery, localFileId=confirmed.st_ino, originalActive=True,
                              remoteOriginalSha256=hashlib.sha256(original['bytes']).hexdigest())
            else:
                assert not path.exists()
            for asset, item in peer.assets.items():
                if asset != target:
                    assert before[item['name']] == after[item['name']] and not item['trashed']
                    assert (media / item['name']).read_bytes() == item['bytes']
            return dict(result, initialCount=len(before), unaffectedOriginals=album.BASE_COUNT,
                        restartInventoryPages=peer.pages[restart_page:].count((album.ALBUM, 2)),
                        targetBefore=before[path.name], targetAfter=after[path.name], requests=peer.mutations,
                        binaries={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (gui, worker)})
        finally:
            peer.shutdown()
            server.join()
