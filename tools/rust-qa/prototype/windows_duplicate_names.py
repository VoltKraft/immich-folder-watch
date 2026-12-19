"""Observe the ordinary Windows desktop and native filename equivalence on a private NTFS mirror."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import duplicate_names as names


def configure(worker, area, peer, order='oldestFirst'):
    area.mkdir()
    folder = area / 'mirror'
    folder.mkdir()
    profile = area / 'profile'
    argv = [worker, '--profile', profile]
    draft = names.settings(json.loads(subprocess.check_output([*argv, 'describe'], timeout=20)), folder, peer, order)
    draft['localization']['language'] = 'en'
    subprocess.run([*argv, 'save'], input=json.dumps(draft), encoding='utf-8', capture_output=True, check=True, timeout=30)
    return folder, profile, argv


def active_originals(peer):
    result = {}
    for key in (names.A, names.B):
        record = peer.assets[key]
        assert record['album'] == names.ALBUM and not record['trashed']
        with closing(HTTPConnection('127.0.0.1', peer.server_port, timeout=10)) as connection:
            connection.request('GET', f'/api/assets/{key}/original', headers={'x-api-key': names.download_order.KEY})
            response = connection.getresponse()
            raw = response.read()
            assert response.status == 200 and raw == record['bytes']
            result[key] = names.digest(raw)
    assert result[names.A] != result[names.B] and not peer.mutations
    return result


def files(folder, rows, peer):
    assert set(p.name for p in folder.iterdir() if p.is_file()) == set(rows)
    result = {}
    for name, row in rows.items():
        path = folder / name
        raw = path.read_bytes()
        assert raw == peer.assets[row[1]]['bytes'] and row[2:6] == [names.TITLE, len(raw), 1, 0]
        result[name] = dict(asset=row[1], fileId=path.stat().st_ino, sha256=names.digest(raw))
    return result


def case_variants(worker, area, expectation):
    """Check both configured orders against two NTFS spellings for one filename."""
    if sys.platform != 'win32' or expectation not in ('select', 'refuse'):
        raise ValueError('Expected the NTFS test guest and a known outcome')
    area.mkdir()
    results = {}
    for order, winner in [('oldestFirst', names.A), ('newestFirst', names.B)]:
        with names.running_peer() as peer:
            peer.assets[names.B]['name'] = names.NAME.lower()
            folder, profile, argv = configure(worker, area / order, peer, order)
            chosen = peer.assets[winner]['name']
            refused = expectation == 'refuse'
            def scan():
                process = subprocess.run([*argv, 'scan'], encoding='utf-8', capture_output=True, timeout=50)
                result = json.loads(process.stdout)
                assert process.returncode == int(refused) and result['failed'] == 2 * refused
                assert not (result['uploaded'] or result['pending'])
                return result
            first = scan()
            rows, clock = names.state(profile)
            before = files(folder, rows, peer)
            assert first['downloaded'] == len(rows) and clock
            expected = {names.CONTROL_NAME: names.CONTROL}
            if not refused:
                expected[chosen] = winner
                assert (folder / names.NAME).samefile(folder / names.NAME.lower())
            assert {k: v[1] for k, v in rows.items()} == expected
            assert Counter(peer.requests) == Counter(expected.values())
            requests = list(peer.requests)
            peer.assets = dict(reversed(peer.assets.items()))
            again = scan()
            assert not again['downloaded'] and peer.requests == requests
            assert names.state(profile) == (rows, clock) and files(folder, rows, peer) == before
            results[order] = dict(first=first, restart=again, localFiles=before, rows=rows, accountClock=clock,
                                  requests=requests, originalHashes=active_originals(peer))
    return results


def desktop(gui, worker, area, expectation):
    gui, worker = Path(gui).resolve(strict=True), Path(worker).resolve(strict=True)
    if worker != gui.with_name('immich-folder-watch-worker.exe') or expectation not in ('select', 'refuse'):
        raise ValueError('Expected the matching package executables and a known outcome')
    host = runpy.run_path(str(HERE / 'windows_guest.py'))
    controls = (HERE / 'launch_controls.ps1').read_text(encoding='ascii')
    script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT'] + controls
              + (HERE / 'windows_watch_cycle.ps1').read_text(encoding='ascii'))
    with names.running_peer() as peer:
        all_assets = peer.assets
        peer.assets = {names.CONTROL: all_assets[names.CONTROL]}
        folder, profile, _ = configure(worker, area, peer)
        control = folder / names.CONTROL_NAME
        refused = expectation == 'refuse'
        failures = str(2 * refused)
        env = dict(os.environ, IFW_LARGE_GUI=str(gui), IFW_LARGE_PROFILE=str(profile), IFW_LARGE_ROOT=str(area),
                   IFW_LARGE_MODE='duplicate original names', IFW_LARGE_COUNTS='1,1,1' if refused else '1,2,2',
                   IFW_LARGE_MIDDLE_FAILURES=failures, IFW_LARGE_FAILURES=failures)
        with ThreadPoolExecutor(1) as pool:
            result = pool.submit(host['run_ps'], script, env=env, timeout=260)
            def wait(predicate, description):
                limit = time.monotonic() + 85
                while not predicate():
                    if result.done():
                        result.result()
                        raise RuntimeError('Editor exited before ' + description)
                    if time.monotonic() > limit:
                        raise TimeoutError(description)
                    time.sleep(.1)
            try:
                wait(lambda: control.is_file() and names.CONTROL_NAME in names.state(profile)[0], 'initial transfer')
                (area / 'ready').touch()
                wait((area / 'add').is_file, 'first complete scan on the isolated album')
                initial, _ = names.state(profile)
                initial_files = files(folder, initial, peer)
                assert len(initial) == 1 and peer.requests == [names.CONTROL]
                peer.assets = all_assets
                wait((area / 'remove').is_file, 'scan with both camera originals')
                rows, clock = names.state(profile)
                before = files(folder, rows, peer)
                assert clock and rows[names.CONTROL_NAME] == initial[names.CONTROL_NAME]
                assert before[names.CONTROL_NAME] == initial_files[names.CONTROL_NAME]
                expected = [names.CONTROL] if refused else [names.CONTROL, names.A]
                assert peer.requests == expected and len(rows) == len(expected), (rows, peer.requests)
                peer.assets = dict(reversed(peer.assets.items()))
                mark = len(peer.pages)
                wait(lambda: peer.pages[mark:].count(3) >= 3, 'three complete inventories after reordering')
                (area / 'observed').touch()
                wait((area / 'restarted').is_file, 'new watcher after the physical Stop and Start')
                mark = len(peer.pages)
                wait(lambda: peer.pages[mark:].count(3) >= 3, 'three complete inventories from the new watcher')
                (area / 'restart-observed').touch()
                gui_state = result.result()
            finally:
                (area / 'cancel').touch()
        assert peer.requests == expected and names.state(profile) == (rows, clock)
        assert before == files(folder, rows, peer) and not peer.mutations
        return dict(gui_state, initialFiles=initial_files, localFiles=before, accountClock=clock, rows=rows,
                    restartInventories=peer.pages[mark:].count(3), restartTransfers=0, workerRequests=expected,
                    originalHashes=active_originals(peer), binaries={p.name:names.digest(p.read_bytes()) for p in (gui,worker)})
