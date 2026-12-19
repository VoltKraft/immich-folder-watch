"""Drive a mixed sync, uploadNew and uploadAll profile through the native Windows editor."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import threading
import time


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mixed_mode_delete as mixed


def trial(gui, worker, area, expected):
    gui, worker = Path(gui).resolve(strict=True), Path(worker).resolve(strict=True)
    if worker != gui.with_name('immich-folder-watch-worker.exe') or expected not in ('preserve', 'trash'):
        raise ValueError('Expected the matching portable executables and a known mixed-profile outcome')
    area.mkdir()
    profile = area / 'profile'
    env = dict(os.environ, IFW_LARGE_GUI=str(gui), IFW_LARGE_PROFILE=str(profile),
               IFW_LARGE_ROOT=str(area), IFW_LARGE_MODE='mixed folder modes', IFW_LARGE_COUNTS='3,4,3',
               IFW_LARGE_FAILURES=str(int(expected == 'preserve')))
    host = runpy.run_path(str(HERE / 'windows_guest.py'))
    controls = (HERE / 'launch_controls.ps1').read_text(encoding='ascii')
    script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT'] + controls
              + (HERE / 'windows_watch_cycle.ps1').read_text(encoding='ascii'))
    with ThreadingHTTPServer(('127.0.0.1', 0), mixed.Peer) as peer:
        mixed.initialize(peer)
        mirror = area / mixed.MIRROR / mixed.FILENAME
        key = (mixed.MIRROR, mixed.FILENAME)
        neighbor = peer.assets[mixed.NEIGHBOR]
        neighbor_key = (mixed.MIRROR, neighbor['name'])
        work = {(mixed.NEW, mixed.NEW_NAME): mixed.NEW_BYTES, (mixed.ALL, mixed.ALL_NAME): mixed.ALL_BYTES}
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            args = [worker, '--profile', profile]
            draft = mixed.settings(json.loads(subprocess.check_output([*args, 'describe'], timeout=20)), area, peer)
            draft['localization']['language'] = 'en'
            subprocess.run([*args, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True, timeout=30)
            (area / mixed.ALL / mixed.ALL_NAME).write_bytes(mixed.ALL_BYTES)
            with ThreadPoolExecutor(1) as pool:
                gui_result = pool.submit(host['run_ps'], script, env=env, timeout=260)

                def wait(condition, description, timeout=65):
                    deadline = time.monotonic() + timeout
                    while not condition():
                        if gui_result.done():
                            gui_result.result()
                            raise RuntimeError('Editor exited before ' + description)
                        if time.monotonic() >= deadline:
                            raise TimeoutError(description)
                        time.sleep(.1)

                def inventories():
                    return peer.pages.count((mixed.album.ALBUM, 1))

                try:
                    wait(lambda: mirror.exists() and mixed.TARGET in peer.originals and
                         {key, neighbor_key, (mixed.ALL, mixed.ALL_NAME)} <= mixed.rows(profile).keys(),
                         'initial download and mapping from the visible editor')
                    assert mirror.read_bytes() == peer.assets[mixed.TARGET]['bytes']
                    (area / 'ready').touch()
                    wait((area / 'add').is_file, 'first complete scan of the editor')
                    (area / mixed.NEW / mixed.NEW_NAME).write_bytes(mixed.NEW_BYTES)
                    wait((area / 'remove').is_file, 'stable GUI summary for both inbox uploads')
                    before = mixed.rows(profile)
                    assert set(before) == {key, neighbor_key, *work}
                    sent = list(peer.mutations)
                    assert len(sent) == 2 and all(r[0] == 'POST' and r[1] == '/api/assets' for r in sent), sent
                    assert len({r[1] for r in before.values()}) == 4
                    survivors = {neighbor_key: neighbor['bytes'], **work}
                    files_before = {alias: (area / alias[0] / alias[1]).stat() for alias in survivors}
                    for alias, data in work.items():
                        assert peer.assets[before[alias][1]]['bytes'] == data
                    start = inventories()
                    mirror.unlink()
                    wait(lambda: inventories() >= start + 3, 'three new mixed-profile inventories after unlink')
                    original_requests = list(peer.originals)
                    (area / 'observed').touch()
                    wait((area / 'restarted').is_file, 'new watcher from physical Stop and Start')
                    start = inventories()
                    wait(lambda: inventories() >= start + 3, 'three fresh inventories from the restarted watcher')
                    (area / 'restart-observed').touch()
                    gui_state = gui_result.result()
                finally:
                    (area / 'cancel').touch()
            after = mixed.rows(profile)
            assert not mirror.exists() and before.keys() == after.keys()
            trashed = expected == 'trash'
            assert peer.assets[mixed.TARGET]['trashed'] == trashed
            mixed.mapping_change(before, after, trashed)
            assert peer.mutations == sent + ([mixed.TRASH] if trashed else []), peer.mutations
            assert peer.originals == original_requests
            verified = {}
            for alias, data in survivors.items():
                local = area / alias[0] / alias[1]
                assert os.path.samestat(files_before[alias], local.stat()) and local.read_bytes() == data
                assert before[alias] == after[alias]
                remote = peer.assets[after[alias][1]]
                assert remote['bytes'] == data and not remote['trashed']
                verified['/'.join(alias)] = dict(asset=after[alias][1], fileId=files_before[alias].st_ino,
                                                  sha256=sha256(data).hexdigest())
            return dict(gui_state, target=mixed.TARGET, targetBefore=before[key], targetAfter=after[key], remoteTrash=trashed,
                        mutations=peer.mutations, inboxAssetIds=[after[key][1] for key in work],
                        survivingFiles=verified, restartInventories=inventories() - start, restartTransfers=0,
                        binaries={p.name: sha256(p.read_bytes()).hexdigest() for p in (gui, worker)})
        finally:
            peer.shutdown()
            server.join()


def ntfs_aliases(worker, area, expected):
    """Keep the original while an upload root has a junction or an outside hard link."""
    if sys.platform != 'win32':
        raise ValueError('This observation requires the native NTFS guest')
    area.mkdir()
    observations = {}
    for kind in ('hard-link', 'junction'):
        root = area / kind
        root.mkdir()
        with ThreadingHTTPServer(('127.0.0.1', 0), mixed.Peer) as peer:
            mixed.initialize(peer)
            server = threading.Thread(target=peer.serve_forever, daemon=True)
            server.start()
            try:
                observations[kind] = ntfs_alias(worker, root, peer, kind, expected == 'trash')
            finally:
                peer.shutdown()
                server.join()
    return observations


def ntfs_alias(worker, root, peer, kind, can_trash):
    profile = root / 'profile'
    argv = [str(worker), '--profile', str(profile)]
    draft = mixed.settings(json.loads(subprocess.check_output([*argv, 'describe'], timeout=20)), root, peer)
    subprocess.run([*argv, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True, timeout=30)
    outside = root / 'outside'
    outside.mkdir()
    archive = (root / mixed.NEW if kind == 'hard-link' else outside) / 'unrelated.jpg'
    data = b'Unrelated private bytes with a distinct length.'
    archive.write_bytes(data)
    original_info = archive.stat()
    target = root / mixed.MIRROR / mixed.FILENAME
    key = (mixed.MIRROR, mixed.FILENAME)
    link = (outside / 'external-name.jpg') if kind == 'hard-link' else (root / mixed.ALL / 'redirect')
    env = dict(os.environ, NO_PROXY='127.0.0.1')
    with mixed.album.watch['monitoring'](argv, env) as (proc, reports):
        def inventories(count):
            mark = len(peer.pages)
            return mixed.album.watch['wait_report'](
                reports, lambda r: peer.pages[mark:].count((mixed.album.ALBUM, 1)) >= count, timeout=65)
        mixed.album.watch['wait_report'](reports, lambda r: target.is_file() and len(mixed.rows(profile)) == 2
                                       and not (r['failed'] or r['pending']), timeout=70)
        assert not inventories(3)['failed'] and not peer.mutations
        before = mixed.rows(profile)
        if kind == 'hard-link':
            os.link(archive, link)
            assert link.samefile(archive) and link.stat().st_nlink == 2
        else:
            subprocess.run(['cmd.exe','/d','/c','mklink','/J',str(link),str(outside)], capture_output=True, check=True)
            assert os.path.isjunction(link) and (link / archive.name).samefile(archive)
        assert target.read_bytes() == peer.assets[mixed.TARGET]['bytes']
        target.unlink()
        observed = inventories(6)
        assert observed['failed'] and not peer.mutations and not peer.assets[mixed.TARGET]['trashed']
        during = mixed.rows(profile)
        assert during == before and not target.exists() and archive.read_bytes() == data
        if kind == 'hard-link':
            assert os.path.samestat(original_info, link.stat()) and link.read_bytes() == data
            link.unlink()
            assert archive.stat().st_nlink == 1
        else:
            assert os.path.isjunction(link)
            link.rmdir()
            assert outside.exists()
        settled = inventories(6)
        assert not target.exists() and bool(settled['failed']) != can_trash
        assert mixed.album.watch['stop'](proc) == 0
    after = mixed.rows(profile)
    mixed.mapping_change(before, after, can_trash)
    restart = subprocess.run([*argv, 'scan'], capture_output=True, text=True, timeout=40)
    summary = json.loads(restart.stdout)
    assert restart.returncode == summary['failed'] == int(not can_trash)
    assert not (summary['pending'] or summary['uploaded'] or summary['downloaded'])
    assert mixed.rows(profile) == after and peer.assets[mixed.TARGET]['trashed'] == can_trash
    assert peer.mutations == ([mixed.TRASH] if can_trash else []), peer.mutations
    assert os.path.samestat(original_info, archive.stat()) and archive.read_bytes() == data
    return dict(blockedWhilePresent=True, requestsWhilePresent=[], before=before[key], during=during[key],
                after=after[key], requestsAfterRemoval=peer.mutations, restartTransfers=0, unrelatedFileId=original_info.st_ino,
                unrelatedSha256=sha256(data).hexdigest())
