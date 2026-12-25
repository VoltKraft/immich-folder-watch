"""Use the ordinary GNOME tray menu while the desktop checks its saved Immich permissions."""
from contextlib import ExitStack, closing, contextmanager
import hashlib
import json
import os
import select
import sqlite3
import subprocess
import sys
import threading

from gnome_logs import invoke
from worker_flow import KEY, PHOTO


@contextmanager
def hold_original(peer):
    peer.upload_started, peer.release_upload = threading.Event(), threading.Event()
    peer.hold_upload = True
    try:
        yield peer.upload_started
    finally:
        peer.hold_upload = False
        peer.release_upload.set()


@contextmanager
def tray_menu(pid, bus, call):
    from gi.repository import GLib
    from gnome_tray import Tooltip

    with closing(Tooltip(bus, pid)) as tooltip:
        menu, = call(tooltip.owner, '/StatusNotifierItem', 'org.freedesktop.DBus.Properties', 'Get',
                     GLib.Variant('(ss)', ('org.kde.StatusNotifierItem', 'Menu')))
        _, layout = call(tooltip.owner, menu, 'com.canonical.dbusmenu', 'GetLayout',
                         GLib.Variant('(iias)', (0, 1, ['label', 'enabled', 'visible'])))
        entries = {item[1]['label']: item[0] for item in layout[2] if item[1]['enabled'] and item[1]['visible']}
        assert set(entries) == {'Open GUI', 'Restart', 'Quit'}

        def click(label):
            call(tooltip.owner, menu, 'com.canonical.dbusmenu', 'Event',
                 GLib.Variant('(isvu)', (entries[label], 'clicked', GLib.Variant('s', ''), 0)))

        yield click, menu, entries


def prepare(exe, profile, media, peer, url, *, wal=False):
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=url, apiKey=KEY, allowInsecureHttp=True, batchIntervalSeconds=1,
                 maxBatchSize=1, sources=[dict(path=str(media), mode='uploadAll',
                                               albumName='Saved', extensions=['.jpg'])])
    invoke(exe, profile, 'save', draft)
    peer.albums = [dict(id='saved-album-id', albumName='Saved'), dict(id='draft-album-id', albumName='Edited')]
    if wal:
        invoke(exe, profile, 'scan')
        with closing(sqlite3.connect(profile / 'active/sync-state.db')) as db:
            assert db.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
    peer.permission_gate_timeout = 90
    peer.permission_gate = threading.Event(), threading.Event(), 200


def watch_counts(description):
    # The worker appends this diagnosis when the private session has no system journal.
    fallback = ' System log unavailable. Saved in this profile.'
    activity = [line.removesuffix(fallback) for line in description['activity']]
    return tuple(sum(line.endswith(f'Folder monitoring {state}.') for line in activity)
                 for state in ('started', 'stopped'))


def verify_wal(app, exe, profile, media, peer, output, ui, bus, call):
    """A failed ordinary stop must discard the queued tray restart."""
    entered, finish_check, _ = peer.permission_gate
    assert entered.wait(10)
    first, = ui.wait(lambda: ui.workers(b'watch'), 'original profile watcher')
    yaml = profile / 'active/config.yaml'
    saved = yaml.read_bytes()
    database = profile / 'active/sync-state.db'
    held = profile.parent / 'displaced'
    held.mkdir()
    pair = [database.with_name(database.name + suffix) for suffix in ('-wal', '-shm')]
    with tray_menu(app.pid, bus, call) as (click, _, _):
        with hold_original(peer) as posting:
            (media / 'draining.jpg').write_bytes(PHOTO)
            assert posting.wait(15) and ui.workers(b'watch') == [first]
            click('Restart')
            ui.control('Waiting for the current scan to finish…', ('label',))
            before = set((profile / 'backups').iterdir())
            for path in pair:
                path.rename(held / path.name)
        ui.wait(lambda: peer.assignments == ['synthetic-photo-id'], 'accepted upload')
        ui.control('could not confirm a clean shutdown of the active database', ('label',))
        assert not ui.workers(b'watch') and not finish_check.is_set()
        ui.snapshot('failedWatchClose')
        finish_check.set()
        ui.wait(lambda: not ui.workers(b'check'), 'saved check after failed stop')
        ui.control('Start watching', ('button',))
        assert not ui.workers(b'watch')
        click('Quit')
        assert app.wait(timeout=12) == 0
    assert set((profile / 'backups').iterdir()) == before and yaml.read_bytes() == saved
    for path in pair:
        assert not path.exists()
        (held / path.name).rename(path)
    assert watch_counts(invoke(exe, profile, 'describe')) == (1, 1)
    report = invoke(exe, profile, 'scan')
    assert report['unchanged'] == 1 and not any(report[k] for k in ('uploaded', 'failed', 'pending'))
    assert peer.uploads == [PHOTO]
    result = dict(editorPid=app.pid, initialWatcher=first, restartRefused=True, uploads=1,
                  watchStarts=1, watchStops=1, restoredUnchanged=report['unchanged'],
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (exe, exe.with_name('immich-folder-watch-worker'))})
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')


def busy_frame(editor, stack):
    # Only the disposable editor's main thread competes with the short
    # load. Its tray and controller threads must remain able to deliver
    # both the Quit command and the worker exit before the next frame.
    assert editor.poll() is None
    allowed = os.sched_getaffinity(editor.pid)
    assert len(allowed) >= 2
    cpu = max(allowed)
    load = stack.enter_context(subprocess.Popen([sys.executable, '-I', '-B', '-c', '''
import os, sys, time
os.sched_setaffinity(0, {int(sys.argv[1])})
until = time.monotonic() + 1
print("ready", flush=True)
while time.monotonic() < until:
    pass
''', str(cpu)], stdout=subprocess.PIPE))
    stack.callback(load.terminate)
    if not select.select([load.stdout], [], [], 4)[0]:
        raise TimeoutError('No ready signal from the private load process')
    assert load.stdout.readline() == b'ready\n'
    assert editor.poll() is None
    os.sched_setaffinity(editor.pid, {cpu})
    os.sched_setscheduler(editor.pid, os.SCHED_IDLE, os.sched_param(0))
    return load


def verify(app, exe, profile, media, peer, output, ui, bus, call, previous, *, busy=False):
    from gi.repository import Atspi

    entered, finish_check, _ = peer.permission_gate
    yaml = profile / 'active/config.yaml'
    saved = yaml.read_bytes()
    assert entered.wait(10), 'The startup permissions check did not reach the private peer'
    first, = ui.wait(lambda: ui.workers(b'watch'), 'original profile watcher')
    checker, = ui.workers(b'check')
    with tray_menu(app.pid, bus, call) as (menu_click, menu, entries):
        ui.click('Folders')
        ui.type_field('Immich album', 'Edited')
        ui.control('Unsaved changes', ('label',))
        with hold_original(peer) as posting:
            (media / 'draining.jpg').write_bytes(PHOTO)
            assert posting.wait(15), 'Missing the upload which holds the old watcher open'
            assert ui.workers(b'check') == [checker] and ui.workers(b'watch') == [first]
            menu_click('Restart')
            menu_click('Restart')
            if not previous:
                ui.control('Waiting for the current scan to finish…', ('label',))
            assert ui.workers(b'watch') == [first]
        ui.wait(lambda: peer.assignments == ['synthetic-photo-id'], 'first transfer and album assignment')
        if previous:
            current = first
        else:
            def replacement():
                watchers = ui.workers(b'watch')
                return watchers[0] if len(watchers) == 1 and watchers[0] != first else None
            current = ui.wait(replacement, 'one replacement watcher before the permission response')
        assert ui.workers(b'check') == [checker] and not finish_check.is_set()
        assert Atspi.Text.get_text(ui.control('Immich album', ('text', 'entry')), 0, -1) == 'Edited'
        ui.snapshot('draftAfterTrayRestart')
        peer.upload_receipt = {'id': 'second-photo-id'}
        second_body = PHOTO + b'-after-tray-restart'
        ui.click('Overview')
        with hold_original(peer) as posting:
            (media / 'after.jpg').write_bytes(second_body)
            assert posting.wait(15) and ui.workers(b'watch') == [current]
            menu_click('Restart')
            if not previous:
                ui.control('Waiting for the current scan to finish…', ('label',))
            ui.click('Stop watching')
        ui.wait(lambda: peer.assignments == ['synthetic-photo-id', 'second-photo-id'], 'second transfer')
        assert peer.uploads == [PHOTO, second_body]
        assert app.poll() is None and ui.workers(b'check') == [checker] and yaml.read_bytes() == saved
        ui.wait(lambda: not ui.workers(b'watch'), 'explicit Stop overriding the pending restart')
        assert ui.workers(b'check') == [checker]
        finish_check.set()
        ui.wait(lambda: not ui.workers(b'check'), 'the saved check to complete after Stop')
        ui.control('Start watching', ('button',))
        assert not ui.workers(b'watch')
        menu_click('Quit')
        ui.click('Discard and quit')
        assert app.wait(timeout=12) == 0 and yaml.read_bytes() == saved

    before_relaunch = watch_counts(invoke(exe, profile, 'describe'))
    expected = 1 if previous else 2
    assert before_relaunch == (expected, expected), ('before relaunch', before_relaunch)

    # On a fresh activation there is no draft to discard. Quit during drain must
    # reap the original watcher even when its pending restart and check overlap.
    entered, finish_check = threading.Event(), threading.Event()
    peer.permission_gate = entered, finish_check, 200
    reopened = ui.relaunch()
    with ExitStack() as stack:
        stack.callback(finish_check.set)
        assert entered.wait(12)
        final, = ui.wait(lambda: ui.workers(b'watch'), 'reopened watcher')
        final_check, = ui.workers(b'check')
        assert final not in (first, current) and final_check != checker
        with tray_menu(reopened.pid, bus, call) as (menu_click, _, _), hold_original(peer) as posting:
            third_body = PHOTO + b'-before-quit'
            peer.upload_receipt = {'id': 'last-photo-id'}
            (media / 'quitting.jpg').write_bytes(third_body)
            assert posting.wait(15)
            menu_click('Restart')
            if not previous:
                ui.control('Waiting for the current scan to finish…', ('label',))
            load = busy_frame(reopened, stack) if busy else None
            menu_click('Quit')
            assert reopened.poll() is None and ui.workers(b'watch') == [final]
            assert load is None or load.poll() is None
            finish_check.set()
        if load:
            assert load.wait(timeout=4) == 0
        assert reopened.wait(timeout=15) == 0

    description = invoke(exe, profile, 'describe')
    starts, stops = watch_counts(description)
    assert starts == stops == expected + 1, ('after Quit', before_relaunch, starts, stops)
    assert peer.assignments == ['synthetic-photo-id', 'second-photo-id', 'last-photo-id']
    assert peer.uploads == [PHOTO, second_body, third_body]
    assigned = [line.split()[1] for line in peer.http_log.read_text().splitlines()
                if line.startswith(('PUT /api/albums/saved-album-id/assets ', 'PUT /api/albums/draft-album-id/assets '))]
    assert assigned == ['/api/albums/saved-album-id/assets'] * 3
    assert saved == yaml.read_bytes()
    assert description['sources'][0]['albumName'] == 'Saved'
    with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT relative_path, asset_id FROM sync_entries ORDER BY relative_path').fetchall()
    assert rows == [('after.jpg', 'second-photo-id'), ('draining.jpg', 'synthetic-photo-id'), ('quitting.jpg', 'last-photo-id')]
    revision = json.loads(exe.with_name('compiler.json').read_bytes())['revision']
    result = dict(previous=previous, sourceRevision=revision,
                  desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                  protocol='Wayland', editorPid=app.pid, checkPid=checker, initialWatcher=first,
                  watcherBeforeCheckFinished=current, menuPath=menu, menuEntries=entries, restartClicksDuringFirstDrain=2,
                  beforeRelaunch=before_relaunch, busyFrame=busy, watchStarts=starts, watchStops=stops,
                  stopAndQuitBeforeTransferReply=True,
                  lastEditorPid=reopened.pid, lastWatcherPid=final, lastCheckPid=final_check, savedAlbum='Saved',
                  unsavedAlbum='Edited', assignments=assigned, mappings=rows,
                  configSha256=hashlib.sha256(saved).hexdigest(),
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (exe, exe.with_name('immich-folder-watch-worker'))})
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
