"""Verify the scope of a newly added uploadNew folder through the ordinary GNOME editor."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess

from gnome_logs import invoke
from native_watch import registered_inodes
from worker_flow import KEY


def verify(app, exe, profile, media, peer, url, expected, output, ui):
    child = media / 'child'
    child.mkdir()
    files = {}
    def arrive(relative):
        body = hashlib.sha256(relative.encode()).digest()
        (media / relative).write_bytes(body)
        files[body] = relative

    def posted():
        return sorted(files[body] for body in peer.uploads)

    def mappings():
        database = profile / 'active/sync-state.db'
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            return sorted(name for name, in db.execute('SELECT relative_path FROM sync_entries'))

    def saved_scope():
        source, = invoke(exe, profile, 'describe')['sources']
        assert source['mode'] == 'uploadNew' and source['path'] == str(media) and not source['deleteAfterUpload']
        return source['includeSubdirectories']

    def settled(unchanged):
        ui.control(f'0 uploaded  ·  0 downloaded  ·  {unchanged} unchanged  ·  0 pending  ·  0 failed', ('label',))

    recursive = expected == 'recursive-control'
    assert ui.checked() == recursive
    ui.type_field('Local folder', str(media))
    ui.click('Connection')
    ui.type_field('Immich API URL', url)
    ui.type_field('API key', KEY)
    ui.click('Allow an unencrypted HTTP connection')
    ui.click('Save changes')
    ui.control('Configuration saved', ('label',))
    assert saved_scope() == recursive
    ui.click('Overview')
    ui.click('Start watching')
    first = ui.wait(ui.worker_pid, 'new folder watcher')
    settled(0)
    ui.wait(lambda: media.stat().st_ino in registered_inodes(first), 'registered source root')
    assert (child.stat().st_ino in registered_inodes(first)) == recursive
    arrive('child/before-opt-in.jpg')
    arrive('root.jpg')
    initial = ['child/before-opt-in.jpg', 'root.jpg'] if recursive else ['root.jpg']
    ui.wait(lambda: mappings() == initial, 'uploaded arrivals under the original folder setting', 35)
    settled(len(initial))
    ui.snapshot('newFolderTransfers')
    ui.click('Stop watching')
    ui.control('Watching stopped', ('label',))
    assert posted() == initial and not ui.worker_pid()
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': os.environ['XDG_SESSION_TYPE'], 'initialIncludeSubdirectories': recursive,
              'initialUploads': posted(), 'initialMappings': mappings(), 'watcherPids': [first]}
    if not recursive:
        ui.click('Folders')
        assert not ui.checked()
        ui.click('Include subfolders')
        assert ui.checked()
        ui.click('Save changes')
        ui.control('Configuration saved', ('label',))
        assert saved_scope()
        ui.click('Overview')
        ui.click('Start watching')
        second = ui.wait(ui.worker_pid, 'watcher after enabling subfolders')
        assert second != first
        ui.wait(lambda: child.stat().st_ino in registered_inodes(second), 'registered child after opt-in')
        settled(2)
        arrive('child/after-opt-in.jpg')
        opted_in = sorted([*initial, 'child/after-opt-in.jpg'])
        ui.wait(lambda: mappings() == opted_in, 'new upload inside the opted-in folder', 35)
        assert posted() == opted_in
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        app = ui.relaunch()
        third = ui.wait(ui.worker_pid, 'restarted recursive watcher')
        assert third not in (first, second)
        settled(3)
        ui.click('Folders')
        assert ui.checked() and saved_scope()
        ui.snapshot('reopenedFolderScope')
        ui.click('Overview')
        arrive('child/after-restart.jpg')
        final = sorted([*opted_in, 'child/after-restart.jpg'])
        ui.wait(lambda: mappings() == final, 'new upload inside the child after restart', 35)
        assert posted() == final
        result.update(watcherPids=[first, second, third], explicitScopeAfterRestart=True,
                      uploadsAfterOptInAndRestart=posted(), mappingsAfterRestart=mappings())
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    assert all((media / name).read_bytes() == body for body, name in files.items())
    result['sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in (exe, exe.with_name('immich-folder-watch-worker'))}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
