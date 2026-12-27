"""Observe colliding album titles on a native NTFS mirror from the normal Windows editor."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import duplicate_album_titles as albums


def file_receipts(folder, expected, peer, rows):
    albums.verify_files(folder, peer, rows, expected)
    assert {p.relative_to(folder).as_posix() for p in folder.rglob('*.jpg')} == set(expected)
    return {path: dict(asset=key, fileId=(folder / path).stat().st_ino,
                       sha256=sha256((folder / path).read_bytes()).hexdigest()) for path,key in expected.items()}


def desktop(gui, worker, area, expected):
    gui, worker = Path(gui).resolve(strict=True), Path(worker).resolve(strict=True)
    if worker != gui.with_name('immich-folder-watch-worker.exe') or expected not in ('block','isolate'):
        raise ValueError('Expected the paired Windows executables and a known album-title outcome')
    area.mkdir()
    folder = area / 'mirror'
    folder.mkdir()
    profile = area / 'profile'
    host = runpy.run_path(str(HERE / 'windows_guest.py'))
    controls = (HERE / 'launch_controls.ps1').read_text(encoding='ascii')
    script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT'] + controls
              + (HERE / 'windows_watch_cycle.ps1').read_text(encoding='ascii'))
    isolated = expected == 'isolate'
    unchanged = 2 if isolated else 0
    env = dict(os.environ, IFW_LARGE_GUI=str(gui), IFW_LARGE_PROFILE=str(profile), IFW_LARGE_ROOT=str(area),
               IFW_LARGE_MODE='duplicate album titles', IFW_LARGE_COUNTS=f'1,{unchanged},{unchanged}',
               IFW_LARGE_MIDDLE_FAILURES='1', IFW_LARGE_FAILURES='1', IFW_RESOLVED_COUNT='4')
    with albums.running_peer() as peer:
        argv = [worker, '--profile', profile]
        draft = albums.settings(json.loads(subprocess.check_output([*argv, 'describe'], timeout=20)), folder, peer)
        draft['localization']['language'] = 'en'
        subprocess.run([*argv, 'save'], input=json.dumps(draft), encoding='utf-8', capture_output=True, check=True, timeout=30)
        with ThreadPoolExecutor(1) as pool:
            result = pool.submit(host['run_ps'], script, env=env, timeout=300)

            def wait(predicate, label):
                limit = time.monotonic() + 85
                while not predicate():
                    if result.done():
                        result.result()
                        raise RuntimeError('Editor exited before ' + label)
                    if time.monotonic() >= limit:
                        raise TimeoutError(label)
                    time.sleep(.1)

            def confirm_reads():
                mark = peer.album_reads
                wait(lambda: peer.album_reads >= mark + 3, 'three new complete album-list reads')
                return peer.album_reads - mark

            try:
                first_path = folder / 'Holiday' / 'first.jpg'
                wait(lambda: first_path.is_file() and set(albums.state(profile)[0]) == set(albums.BEFORE),
                     'first original and its committed mapping')
                (area / 'ready').touch()
                wait((area / 'add').is_file, 'first complete scan of the editor')
                first_rows, first_clock = albums.state(profile)
                first_files = file_receipts(folder, albums.BEFORE, peer, first_rows)
                assert first_clock and peer.originals == [albums.FIRST]
                alternate = folder / 'holiday' / 'FIRST.JPG'
                assert first_path.samefile(alternate)
                albums.introduce_conflict(peer)
                wait((area / 'remove').is_file, 'visible conflict while the independent folders are scanned')
                expected_files = {**albums.BEFORE, **(albums.UNRELATED if isolated else {})}
                before, clock = albums.state(profile)
                files = file_receipts(folder, expected_files, peer, before)
                assert before['Holiday/first.jpg'] == first_rows['Holiday/first.jpg']
                assert files['Holiday/first.jpg'] == first_files['Holiday/first.jpg']
                assert Counter(peer.originals) == Counter(expected_files.values()) and not peer.mutations
                requests = peer.originals.copy()
                peer.albums = dict(reversed(peer.albums.items()))
                confirm_reads()
                (area / 'observed').touch()
                wait((area / 'restarted').is_file, 'new watcher after the physical Stop and Start')
                fresh_reads = confirm_reads()
                assert albums.state(profile) == (before, clock) and peer.originals == requests
                assert file_receipts(folder, expected_files, peer, before) == files
                (area / 'restart-observed').touch()
                wait((area / 'resolve').is_file, 'visible scan of the restarted worker')
                albums.resolve_conflict(peer)
                wait(lambda: set(albums.state(profile)[0]) == set(albums.ALL), 'all four mappings after the album rename')
                confirm_reads()
                (area / 'resolved').touch()
                visible = result.result()
            finally:
                (area / 'cancel').touch()
        rows, resolved_clock = albums.state(profile)
        resolved_files = file_receipts(folder, albums.ALL, peer, rows)
        assert first_path.samefile(alternate) and alternate.stat().st_ino == first_files['Holiday/first.jpg']['fileId']
        assert all(rows[name] == row and resolved_files[name] == files[name] for name,row in before.items())
        assert Counter(peer.originals) == Counter(albums.ALL.values()) and not peer.mutations
        assert all(not row['trashed'] for row in peer.assets.values())
        return dict(visible, collisionRows=before, collisionClock=clock, collisionFiles=files, restartTransfers=0,
                    restartAlbumReads=fresh_reads, collisionRequests=requests, resolvedRequests=peer.originals[len(requests):],
                    resolvedRows=rows, resolvedFiles=resolved_files, resolvedClock=resolved_clock, mutations=peer.mutations,
                    alternateNtfsSpelling=alternate.relative_to(folder).as_posix(), originalFileId=alternate.stat().st_ino,
                    activeOriginalHashes={k:sha256(row['bytes']).hexdigest() for k,row in peer.assets.items()},
                    binaries={p.name:sha256(p.read_bytes()).hexdigest() for p in (gui,worker)})
