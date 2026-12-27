"""Observe the 257th asset through the worker started by the ordinary GNOME editor."""
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import threading

from gnome_logs import invoke
from large_folder_deletion import Peer, album, rows


def prepare(stack, exe, profile, media):
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), Peer))
    peer.albums = {album.ALBUM: album.TITLE}
    peer.assets = {album.photo(i): album.original(album.photo(i)) for i in range(album.BASE_COUNT)}
    peer.mutations, peer.originals, peer.pages, peer.details = [], [], [], []
    peer.wrong_original = None
    thread = threading.Thread(target=peer.serve_forever, daemon=True)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    draft = invoke(exe, profile, 'describe')
    draft.update(apiKey=album.flow['KEY'], serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                 allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                 fileReadyTimeoutSeconds=3, sources=[{'path': str(media), 'mode': 'sync',
                                                       'albumName': album.TITLE, 'extensions': ['.jpg']}])
    invoke(exe, profile, 'save', draft)
    return peer


def verify(app, exe, profile, media, peer, output, expectation, click, control, wait, worker_pid, snapshot):
    worker = exe.with_name('immich-folder-watch-worker')
    first = wait(worker_pid, 'watcher started by the ordinary editor')
    assert Path('/proc', str(first), 'exe').samefile(worker)
    base = album.BASE_COUNT
    wait(lambda: len(peer.originals) == base and len(rows(profile)) == base, 'first 256 mapped downloads', 120)
    target = album.photo(base)
    original = album.original(target)
    path = media / original['name']
    peer.assets = {**peer.assets, target: original}
    wait(lambda: path.is_file() and path.name in rows(profile), 'downloaded and mapped 257th photo', 45)
    initial = rows(profile)
    assert path.read_bytes() == original['bytes'] and len(initial) == base + 1 and not peer.mutations
    held = album.media_handles(first, media)
    if expectation == 'preserve':
        assert len(held) == base and path.name not in held
    control(f'0 uploaded  ·  0 downloaded  ·  {base+1} unchanged  ·  0 pending  ·  0 failed', ('label',))
    path.unlink()
    last_page = (album.ALBUM, 2)
    start = len(peer.pages)
    wait(lambda: peer.pages[start:].count(last_page) >= 3, 'independent inventories after local unlink', 45)
    label = f'0 uploaded  ·  0 downloaded  ·  {base} unchanged  ·  0 pending  ·  {int(expectation == "preserve")} failed'
    control(label, ('label',))
    snapshot('largeAlbumAfterUnlink')
    after = rows(profile)
    expected_requests = [] if expectation == 'preserve' else [['DELETE', '/api/assets', {'ids': [target], 'force': False}]]
    assert peer.mutations == expected_requests and original['trashed'] == (expectation == 'trash')
    assert set(initial) == set(after) and not path.exists()
    assert initial[path.name][:3] == after[path.name][:3] and after[path.name][3] == int(expectation == 'trash')
    assert bool(after[path.name][4]) == (expectation == 'trash')
    for asset, item in peer.assets.items():
        if asset != target:
            name = item['name']
            assert (media / name).read_bytes() == item['bytes'] and not item['trashed'] and initial[name] == after[name]
    click('Stop watching')
    control('Watching stopped', ('label',))
    assert worker_pid() is None
    click('Start watching')
    second = wait(worker_pid, 'restarted ordinary watcher')
    assert first != second and Path('/proc', str(second), 'exe').samefile(worker)
    control(label, ('label',))
    snapshot('largeAlbumAfterRestart')
    click('Quit')
    assert app.wait(timeout=12) == 0 and not path.exists() and rows(profile) == after and peer.mutations == expected_requests
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': 'Wayland', 'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (exe, worker)},
              'desktopPid': app.pid, 'watcherPids': [first, second], 'initialHandles': {'count': len(held), 'tail': path.name in held},
              'initialFiles': len(initial), 'otherOriginalsUnchanged': base, 'before': initial[path.name], 'after': after[path.name],
              'mutations': peer.mutations, 'trashed': original['trashed'], 'afterRestartLabel': label, 'normalQuit': True}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
