"""Use the ordinary GNOME Stop and Start buttons with a periodic-only uploadNew source."""
import hashlib
import json
import subprocess
import time

import native_watch
import upload_new_final_inventory as final


def prepare(exe, work, peer):
    _, _, roots = final.configure(exe.with_name('immich-folder-watch-worker'), work, peer, 17)
    (roots[-1] / 'existing.jpg').write_bytes(final.BEFORE)
    return roots


def verify(app, exe, work, peer, roots, output, ui):
    def idle(count):
        ui.control(f'0 uploaded  ·  0 downloaded  ·  {count} unchanged  ·  0 pending', ('label',), prefix=True)

    def stop():
        ui.click('Stop watching')
        ui.control('Watching stopped', ('label',))
        assert ui.worker_pid() is None

    config = work / 'profile/active/config.yaml'
    config_hash = hashlib.sha256(config.read_bytes()).hexdigest()
    idle(1)
    first = ui.wait(ui.worker_pid, 'initial watcher')
    watched = native_watch.registered_inodes(first)
    assert all(p.stat().st_ino in watched for p in roots[:-1]) and roots[-1].stat().st_ino not in watched
    before = time.monotonic()
    arrival = roots[-1] / 'arrival.jpg'
    arrival.write_bytes(final.ARRIVAL)
    stop()
    stop_seconds = time.monotonic() - before
    assert stop_seconds < 120 and peer.uploads == [] and final.mappings(work) == []
    offline = roots[-1] / 'while-stopped.jpg'
    offline.write_bytes(b'created after the editor confirmed stop')
    ui.click('Start watching')
    second = ui.wait(ui.worker_pid, 'watcher restarted from the editor')
    assert second != first
    ui.control('1 uploaded', ('label',), prefix=True)
    ui.snapshot('resumedUpload')
    stop()
    assert peer.uploads == [final.ARRIVAL] and final.mappings(work) == [('arrival.jpg', 'synthetic-photo-id', 0, 0)]
    ui.click('Start watching')
    third = ui.wait(ui.worker_pid, 'confirmation watcher')
    assert third not in (first, second)
    idle(3)
    ui.click('Quit')
    assert app.wait(timeout=10) == 0
    assert hashlib.sha256(config.read_bytes()).hexdigest() == config_hash
    assert peer.uploads == [arrival.read_bytes()] and offline.read_bytes() == b'created after the editor confirmed stop'
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': 'Wayland', 'watchers': [first, second, third], 'nativeSources': 16, 'periodicOnlySources': 1,
              'localIntervalSeconds': 120, 'stopSeconds': round(stop_seconds, 3), 'uploadsBeforeRestart': 0,
              'matchingUploadsAfterTwoStarts': 1, 'profileConfigSha256': config_hash, 'originalSha256': final.digest(final.ARRIVAL),
              'soleMapping': final.mappings(work), 'normalQuit': True, 'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in (exe, exe.with_name('immich-folder-watch-worker'))}}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
