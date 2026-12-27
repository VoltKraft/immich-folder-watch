"""Use the ordinary GNOME editor to observe deletion alongside two independent upload modes."""
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import threading

from gnome_logs import invoke
import mixed_mode_delete as mixed


def prepare(stack, exe, profile, root):
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), mixed.Peer))
    mixed.initialize(peer)
    thread = threading.Thread(target=peer.serve_forever, daemon=True)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    invoke(exe, profile, 'save', mixed.settings(invoke(exe, profile, 'describe'), root, peer))
    (root / mixed.ALL / mixed.ALL_NAME).write_bytes(mixed.ALL_BYTES)
    return peer


def verify(app, exe, profile, root, peer, output, expectation, click, control, wait, worker_pid, snapshot):
    worker = exe.with_name('immich-folder-watch-worker')
    first = wait(worker_pid, 'watcher started by the ordinary editor')
    assert Path('/proc', str(first), 'exe').samefile(worker)
    target, neighbor = peer.assets[mixed.TARGET], peer.assets[mixed.NEIGHBOR]
    path = root / mixed.MIRROR / mixed.FILENAME
    wait(lambda: path.is_file() and (mixed.ALL, mixed.ALL_NAME) in mixed.rows(profile)
         and (mixed.MIRROR, neighbor['name']) in mixed.rows(profile), 'two mirror downloads and existing uploadAll original', 90)
    (root / mixed.NEW / mixed.NEW_NAME).write_bytes(mixed.NEW_BYTES)
    wait(lambda: (mixed.NEW, mixed.NEW_NAME) in mixed.rows(profile), 'arrival uploaded by uploadNew', 45)
    control('0 uploaded  ·  0 downloaded  ·  4 unchanged  ·  0 pending  ·  0 failed', ('label',))
    before = mixed.rows(profile)
    assert path.read_bytes() == target['bytes']
    kept = [(mixed.NEW, mixed.NEW_NAME, mixed.NEW_BYTES), (mixed.ALL, mixed.ALL_NAME, mixed.ALL_BYTES),
            (mixed.MIRROR, neighbor['name'], neighbor['bytes'])]
    assert len({r[1] for r in before.values()}) == len(before) == 4
    assert len(peer.mutations) == 2 and all(r[0] == 'POST' and r[-1] == 'created' for r in peer.mutations)
    mark = len(peer.mutations)
    page = len(peer.pages)
    path.unlink()
    wait(lambda: peer.pages[page:].count((mixed.album.ALBUM, 1)) >= 6, 'inventories after mirror unlink', 45)
    trash = expectation == 'trash'
    label = f'0 uploaded  ·  0 downloaded  ·  3 unchanged  ·  0 pending  ·  {int(not trash)} failed'
    control(label, ('label',))
    snapshot('mixedFoldersAfterDelete')
    after = mixed.rows(profile)
    mixed.mapping_change(before, after, trash)
    assert peer.mutations[mark:] == ([mixed.TRASH] if trash else []) and target['trashed'] == trash
    click('Stop watching')
    control('Watching stopped', ('label',))
    assert worker_pid() is None
    click('Start watching')
    second = wait(worker_pid, 'restarted ordinary watcher')
    assert first != second and Path('/proc', str(second), 'exe').samefile(worker)
    start = len(peer.pages)
    wait(lambda: peer.pages[start:].count((mixed.album.ALBUM, 1)) >= 3, 'three new complete mirror inventories', 45)
    count = peer.pages[start:].count((mixed.album.ALBUM, 1))
    assert worker_pid() == second
    control(label, ('label',))
    snapshot('mixedFoldersAfterRestart')
    click('Quit')
    assert app.wait(timeout=12) == 0 and not path.exists()
    assert mixed.rows(profile) == after and peer.mutations[mark:] == ([mixed.TRASH] if trash else [])
    for folder, name, content in kept:
        asset = after[folder, name][1]
        assert not peer.assets[asset]['trashed'] and (root / folder / name).read_bytes() == peer.assets[asset]['bytes'] == content
    result = dict(desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(), protocol='Wayland',
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (exe, worker)},
                  editorPid=app.pid, watcherPids=[first, second], freshInventoriesAfterRestart=count, afterRestartLabel=label,
                  previousUploads=peer.mutations[:mark], mutationsAfterUnlink=peer.mutations[mark:], remoteTrashed=target['trashed'],
                  targetBefore=before[mixed.MIRROR, mixed.FILENAME], targetAfter=after[mixed.MIRROR, mixed.FILENAME],
                  activeOriginals={name: after[folder,name][1] for folder,name,_ in kept}, normalQuit=True)
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
