"""Observe an active asset leaving a large album on the ordinary GNOME editor."""
import hashlib
import json
from pathlib import Path
import subprocess

from large_album_unassign import album, local_files, mapping_change, rows


def verify(app, exe, profile, media, peer, output, expectation, click, control, wait, worker_pid, snapshot):
    worker = exe.with_name('immich-folder-watch-worker')
    first = wait(worker_pid, 'watcher started by the ordinary editor')
    assert Path('/proc', str(first), 'exe').samefile(worker)
    base = album.BASE_COUNT
    wait(lambda: len(peer.originals) == base and len(rows(profile)) == base, 'first 256 mapped downloads', 120)
    target = album.photo(base)
    original = album.original(target)
    name = original['name']
    peer.assets = {**peer.assets, target: original}
    control(f'0 uploaded  ·  0 downloaded  ·  {base+1} unchanged  ·  0 pending  ·  0 failed', ('label',))
    initial = rows(profile)
    assert initial[name] == (base + 1, target, album.TITLE, 0, None), initial[name]
    start = (media / name).stat()
    held = album.media_handles(first, media)
    assert len(held) == base and name not in held and len(initial) == base + 1 and not peer.mutations
    assert all((media / a['name']).read_bytes() == a['bytes'] for a in peer.assets.values())
    page = len(peer.pages)
    original['album'] = None
    wait(lambda: peer.pages[page:].count((album.ALBUM, 2)) >= 5, 'five inventories after the membership change', 45)
    recovered = expectation == 'recover'
    label = f'0 uploaded  ·  0 downloaded  ·  {base} unchanged  ·  0 pending  ·  {int(not recovered)} failed'
    control(label, ('label',))
    snapshot('largeAlbumMembershipChanged')
    after = rows(profile)
    mapping_change(initial, after, name, recovered)
    stored = local_files(media, name, start, original['bytes'], recovered)
    assert all((media / a['name']).read_bytes() == a['bytes'] and a['album'] == album.ALBUM
               for k, a in peer.assets.items() if k != target)
    click('Stop watching')
    control('Watching stopped', ('label',))
    assert worker_pid() is None
    click('Start watching')
    second = wait(worker_pid, 'restarted ordinary watcher')
    assert first != second and Path('/proc', str(second), 'exe').samefile(worker)
    restart_page = len(peer.pages)
    wait(lambda: peer.pages[restart_page:].count((album.ALBUM, 2)) >= 3,
         'three fresh album inventories from the restarted watcher', 45)
    restart_reads = peer.pages[restart_page:].count((album.ALBUM, 2))
    assert worker_pid() == second
    control(label, ('label',))
    snapshot('largeAlbumMembershipRestart')
    click('Quit')
    assert app.wait(timeout=12) == 0 and not peer.mutations and rows(profile) == after
    assert not original['trashed'] and original['album'] is None
    assert local_files(media, name, start, original['bytes'], recovered) == stored
    result = dict(desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(), protocol='Wayland',
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (exe, worker)}, editorPid=app.pid,
                  watcherPids=[first, second], restartPageTwoRequests=restart_reads,
                  initiallyHeld=name in held, totalHeld=len(held), afterRestartLabel=label,
                  before=initial[name], after=after[name], recoveryFile=stored, otherOriginalsUnchanged=base,
                  activeRemoteOriginal=True, remoteAlbum=original['album'], mutations=peer.mutations, normalQuit=True)
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
