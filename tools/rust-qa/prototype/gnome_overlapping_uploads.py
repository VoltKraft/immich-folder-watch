"""Exercise child-first overlapping upload folders on the ordinary GNOME watcher."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

import overlapping_uploads as overlap


def prepare(stack, exe, profile, media):
    peer = stack.enter_context(overlap.serving(desktop_checks=True))
    sources = overlap.prepare(media, peer, True)
    worker = exe.with_name('immich-folder-watch-worker')
    settings = overlap.call(worker, profile, 'describe')
    overlap.call(worker, profile, 'save', dict(settings, sources=sources, apiKey=overlap.KEY,
                 serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                 maxAttempts=1, batchIntervalSeconds=1))
    return peer


def verify(app, exe, profile, media, peer, output, old, click, control, wait, worker_pid, snapshot):
    database = profile / 'active/sync-state.db'
    expected = overlap.expected_rows(True, old, False)
    worker = exe.with_name('immich-folder-watch-worker')
    first = wait(worker_pid, 'initial child-first watcher')
    assert Path('/proc', str(first), 'exe').samefile(worker)
    wait(lambda: overlap.rows(database) == expected, 'initial source-scoped mappings')
    control('Stop watching', ('button', 'push button'))
    snapshot('firstUpload')
    click('Stop watching')
    control('Watching stopped', ('label',))
    initial = overlap.verify(peer, database, True, old, False)
    peer.posts.clear()
    peer.puts.clear()
    click('Start watching')
    second = wait(worker_pid, 'restarted child-first watcher')
    assert second != first and Path('/proc', str(second), 'exe').samefile(worker)
    expected = overlap.expected_rows(True, old, True)
    wait(lambda: overlap.rows(database) == expected, 'reconciled album at the original source key')
    reopened = overlap.verify(peer, database, True, old, True)
    fresh = 'new-arrival.jpg'
    peer.originals[fresh] = hashlib.sha256(fresh.encode()).digest()
    (media / 'Pictures/Camera' / fresh).write_bytes(peer.originals[fresh])
    expected.append(('camera', fresh, 'Child', 'id-' + fresh))
    if old:
        expected.append(('pictures', 'Camera/' + fresh, 'Parent', 'id-' + fresh))
    wait(lambda: overlap.rows(database) == sorted(expected), 'new arrival under the two registered sources', 35)
    snapshot('newArrivalAfterRestart')
    click('Quit')
    assert app.wait(timeout=12) == 0
    assert peer.posts == [fresh] * (2 if old else 1), peer.posts
    assignments = [('Child', fresh)] + ([('Parent', fresh)] if old else [])
    assert Counter(entry for entry in peer.puts if entry[1] == fresh) == Counter(assignments)
    assert overlap.rows(database) == sorted(expected) and not peer.unexpected
    for name in (*overlap.FILES, 'Camera/' + fresh):
        assert (media / 'Pictures' / name).read_bytes() == peer.originals[Path(name).name]
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': 'Wayland', 'watcherPids': [first, second], 'initial': initial, 'reopened': reopened,
              'arrivalPosts': peer.posts, 'finalMembership': sorted(peer.membership), 'finalRows': overlap.rows(database),
              'sha256': {p.name: overlap.digest(p) for p in (exe, worker)}}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
