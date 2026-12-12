"""Observe live and saved activity and a relative file-log destination on the GNOME desktop."""
import hashlib
import json
import os
import select
import subprocess
import time

from accepted_clock import state
from worker_flow import KEY, PHOTO


def invoke(exe, profile, action, draft=None):
    child = subprocess.run([exe.with_name('immich-folder-watch-worker'), '--profile', profile, action],
                           input=json.dumps(draft) if draft is not None else '', text=True,
                           capture_output=True, check=True, timeout=20)
    return json.loads(child.stdout)


def prepare(exe, profile, media, url, *, seed_photo=True):
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=url, apiKey=KEY, allowInsecureHttp=True,
                 sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}])
    draft['logging']['target'] = 'journald'
    invoke(exe, profile, 'save', draft)
    if seed_photo:
        (media / 'previous-session.jpg').write_bytes(PHOTO)


def viewer_contents(frame):
    """Read the session-log frame independently of the editor's overview and status bar."""
    from gi.repository import GLib

    try:
        nodes = [frame]
        labels = []
        can_close = False
        while nodes:
            item = nodes.pop()
            item.clear_cache()
            role, name = item.get_role_name(), item.get_name()
            if role == 'label':
                labels.append(name)
            elif role in ('button', 'push button') and name == 'Close log':
                can_close = True
            nodes.extend(item.get_child_at_index(i) for i in reversed(range(item.get_child_count())))
        return labels if can_close else None
    except GLib.Error:
        return None


def verify_connection_history(app, exe, profile, peer, output, ui):
    """Observe the outage and its recovery in one live window, then reopen the saved history."""
    first_desktop = app.pid
    first_worker = ui.wait(ui.worker_pid, 'the ordinary desktop watcher')
    ui.click('Connection')
    ui.click('Open logs')
    frame = ui.control('Session log', ('frame',))
    success = '[Information] Worker: Immich connectivity verified using endpoint server/ping.'
    error = '[Error] Worker: Immich fallback connectivity check failed for endpoint server-info with HTTP 503.'

    def matching(message):
        return [line for line in viewer_contents(frame) or [] if message in line]

    initial = ui.wait(lambda: matching(success), 'the initial successful check in the viewer')[-1]
    try:
        peer.tray_offline = True
        failed = ui.wait(lambda: matching(error), 'the failed fallback in the same viewer', 45)[-1]
    finally:
        peer.tray_offline = False
    warnings = []
    for route in ['server/ping', 'server-info/ping']:
        warning, = matching(f'[Warning] Worker: Ping check failed for endpoint {route} with HTTP 503.')
        warnings.append(warning)
    restored = ui.wait(lambda: [line for line in matching(success) if line > failed],
                       'the recovered connection in the same viewer', 45)[-1]
    assert ui.worker_pid() == first_worker and initial < failed < restored
    ui.snapshot('recoveredConnection')
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    app = ui.relaunch('desktop-reopened.log')
    second_worker = ui.wait(ui.worker_pid, 'the watcher after reopening the desktop')
    assert app.pid != first_desktop and first_worker != second_worker
    ui.click('Connection')
    ui.click('Open logs')
    frame = ui.control('Session log', ('frame',))
    history = [initial, *warnings, failed, restored]
    def reopened():
        lines = viewer_contents(frame) or []
        return all(lines.count(line) == 1 for line in history)
    ui.wait(reopened, 'the original connection history in the reopened viewer')
    ui.snapshot('reopenedConnectionHistory')
    ui.click('Quit')
    assert app.wait(timeout=12) == 0 and not peer.uploads
    state = invoke(exe, profile, 'describe')
    assert state['lastSuccessfulSync'] is None and all(state['activity'].count(line) == 1 for line in history)
    result = dict(gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                  protocol='Wayland', desktopPids=[first_desktop, app.pid], workerPids=[first_worker, second_worker],
                  reopenedEntries=history, uploadCount=len(peer.uploads), lastSuccessfulSync=state['lastSuccessfulSync'],
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (exe, exe.with_name('immich-folder-watch-worker'))})
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')


def visible_transfer(frame, item, close):
    """Measure the row against the visible log area in window coordinates."""
    from gi.repository import Atspi

    def bounds(node):
        area = Atspi.Component.get_extents(node, Atspi.CoordType.WINDOW)
        assert area.width > 0 and area.height > 0, (node.get_role_name(), area)
        return dict(x=area.x, y=area.y, width=area.width, height=area.height)

    window, button, row = bounds(frame), bounds(close), bounds(item)
    top = max(window['y'], button['y'] + button['height'])
    bottom = window['y'] + window['height']
    left, right = window['x'], window['x'] + window['width']
    parent = item.get_parent()
    while parent is not None and parent.path != frame.path:
        if parent.get_role_name() == 'scroll pane':
            pane = bounds(parent)
            top, bottom = max(top, pane['y']), min(bottom, pane['y'] + pane['height'])
            left, right = max(left, pane['x']), min(right, pane['x'] + pane['width'])
        parent = parent.get_parent()
    assert parent is not None and parent.path == frame.path
    assert left < row['x'] + row['width'] and row['x'] < right
    assert top <= row['y'] < row['y'] + row['height'] <= bottom, (top, bottom, row)
    assert row['y'] + row['height'] > (top + bottom) / 2, (top, bottom, row)
    return dict(frame=window, closeButton=button, row=row, viewportTop=top,
                viewportBottom=bottom, distanceFromBottom=bottom - row['y'] - row['height'])


def verify(app, exe, profile, media, peer, output, ui, expected):
    first = app.pid
    ui.control('1 uploaded', ('label',), prefix=True)
    ui.click('Quit')
    assert app.wait(timeout=12) == 0 and peer.uploads == [PHOTO]
    saved = invoke(exe, profile, 'describe')
    previous, = [line for line in saved['activity'] if 'Scan finished. Uploaded 1,' in line]
    assert KEY not in previous
    app = ui.relaunch('desktop-reopened.log')
    second = app.pid
    assert first != second
    ui.control('0 uploaded', ('label',), prefix=True)
    watching = ui.wait(ui.worker_pid, 'restarted monitoring process')
    config = profile / 'active/config.yaml'
    before = config.read_bytes()
    ui.click('Connection')
    edited = 'http://127.0.0.1:9/api'
    ui.type_field('Immich API URL', edited)
    ui.click('Open logs')
    ui.control('Close log', ('button',))
    ui.control(previous, ('label',))
    ui.snapshot('priorSessionLog')
    viewer = ui.control('Session log', ('frame',))
    viewer_path = viewer.path
    reader = None
    if expected == 'live':
        reader, = ui.wait(ui.log_readers, 'the open log reader')
    path = media / 'camera-while-reading.jpg'
    content = b'\xff\xd8ordinary upload while the session log is open\xff\xd9'
    asset = hashlib.sha256(content).hexdigest()
    peer.upload_receipt = {'id': asset, 'status': 'created'}
    path.write_bytes(content)
    activity_dir = profile / 'active/activity'
    message = f'[Information] Worker: Upload succeeded for {path} (Album: , AssetId: {asset}).'

    def matching_lines():
        return [s for daily in activity_dir.glob('immich-folder-watch-*.log')
                for s in daily.read_text().splitlines() if message in s]

    line, = ui.wait(matching_lines, 'timestamped transfer on disk while the log is open', 50)
    database = profile / 'active/sync-state.db'
    committed = state(database)
    row, = [r for r in committed['sync_entries'] if r['relative_path'] == path.name]
    assert row['asset_id'] == asset and row['source_path'] == str(media) and row['file_size'] == len(content)
    assert row['direction'] == row['status'] == 0
    assert row['last_synchronized_at_utc'] == committed['sync_account_status'][0]['last_successful_sync_utc']
    assert peer.uploads == [PHOTO, content]

    samples = []
    start = time.monotonic()
    first_visible = None
    geometry = None
    while True:
        labels = ui.wait(lambda:viewer_contents(viewer), 'the original open session-log frame', 4)
        assert labels.count(previous) == 1 and ui.worker_pid() == watching
        count = labels.count(line)
        elapsed = time.monotonic() - start
        samples.append(dict(secondsAfterDiskObservation=round(elapsed, 3), copies=count))
        if expected == 'snapshot-control':
            assert count == 0, samples
            if elapsed >= 7:
                break
        else:
            assert ui.log_readers() == [reader] and count in (0, 1), samples
            if first_visible is None:
                assert elapsed < 12, samples
                if count:
                    first_visible = elapsed
            else:
                assert count == 1, samples
                if elapsed - first_visible >= 2.5:
                    assert labels.index('Desktop messages') < labels.index('Worker activity')
                    assert labels.index('Worker activity') < labels.index(previous) < labels.index(line)
                    geometry = visible_transfer(viewer, ui.control(line, ('label',)),
                                                ui.control('Close log', ('button',)))
                    break
        time.sleep(0.35)
    assert ui.control('Session log', ('frame',)).path == viewer_path and matching_lines() == [line]
    ui.snapshot('newTransferWhileOpen')
    ui.click('Close log')
    ui.wait(lambda: not ui.log_readers(), 'the first log reader to stop')
    assert ui.displayed_url() == edited and ui.worker_pid() == watching and config.read_bytes() == before
    ui.click('Open logs')
    reopened = ui.control('Session log', ('frame',))
    next_reader = None
    if expected == 'live':
        next_reader, = ui.wait(ui.log_readers, 'the new log reader')
        assert next_reader != reader
    ui.wait(lambda: (viewer_contents(reopened) or []).count(line) == 1, 'one saved transfer after re-opening')
    assert (viewer_contents(reopened) or []).count(previous) == 1
    ui.snapshot('newTransferAfterReopening')
    ui.click('Close log')
    ui.wait(lambda: not ui.log_readers(), 'the second log reader to stop')
    assert ui.displayed_url() == edited and ui.worker_pid() == watching and config.read_bytes() == before
    ui.click('Quit')
    ui.click('Discard and quit')
    assert app.wait(timeout=12) == 0

    app = ui.relaunch('desktop-restarted.log')
    third = app.pid
    ui.control('0 uploaded', ('label',), prefix=True)
    restarted_watcher = ui.wait(ui.worker_pid, 'watcher after a fresh editor start')
    ui.click('Open logs')
    restarted = ui.control('Session log', ('frame',))
    ui.wait(lambda: (viewer_contents(restarted) or []).count(line) == 1, 'one saved transfer after restart')
    assert (viewer_contents(restarted) or []).count(previous) == 1
    ui.snapshot('newTransferAfterEditorRestart')
    shutdown = {}
    if expected == 'live':
        hidden_reader, = ui.wait(ui.log_readers, 'the reader before hiding the editor')
        with os.fdopen(os.pidfd_open(hidden_reader), 'rb') as child:
            ui.hide()
            ui.wait(lambda: select.select([child], [], [], 0)[0], 'the hidden reader to exit')
        assert not ui.log_readers() and app.poll() is None and ui.worker_pid() == restarted_watcher
        ui.show()
        shown = ui.control('Session log', ('frame',))
        ui.wait(lambda: (viewer_contents(shown) or []).count(line) == 1, 'the restored viewer and saved transfer')
        quit_reader, = ui.wait(ui.log_readers, 'the reader after restoring the editor')
        assert quit_reader != hidden_reader and ui.worker_pid() == restarted_watcher
        with os.fdopen(os.pidfd_open(quit_reader), 'rb') as child:
            ui.click('Quit')
            assert app.wait(timeout=12) == 0
            ui.wait(lambda: select.select([child], [], [], 0)[0], 'the reader to exit with the open viewer')
        shutdown = dict(readerBeforeHide=hidden_reader, readerAtQuit=quit_reader, bothExited=True)
    else:
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
    assert peer.uploads == [PHOTO, content] and state(database) == committed and config.read_bytes() == before

    relative = 'diagnostics from the saved profile'
    saved = invoke(exe, profile, 'describe')
    saved['logging'].update(target='file', logDirectory=relative)
    invoke(exe, profile, 'save', saved)
    assert invoke(exe, profile, 'describe')['logging']['logDirectory'] == relative
    folder = profile / 'active' / relative
    daily, = folder.glob('immich-folder-watch-*.log')
    assert 'Settings saved.' in daily.read_text() and KEY not in daily.read_text()
    app = ui.relaunch('desktop-file-log.log')
    fourth = app.pid
    ui.control('0 uploaded', ('label',), prefix=True)
    watcher = ui.wait(ui.worker_pid, 'monitoring with file logging')
    ui.click('Connection')
    ui.click('Open logs')
    uri = folder.as_uri()
    ui.wait(lambda: uri in [location.rstrip('/') for location in ui.open_locations()],
            'saved relative directory in the native file manager', 25)
    assert ui.worker_pid() == watcher and peer.uploads == [PHOTO, content] and not ui.log_readers()
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    assert matching_lines() == [line] and state(database) == committed
    assert invoke(exe, profile, 'describe')['activity'].count(line) == 1
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': 'Wayland', 'processes': [first, second, third, fourth], 'previousSessionLine': previous,
              'watcherWithUnsavedDraft': watching, 'unchangedSavedYamlSha256': hashlib.sha256(before).hexdigest(),
              'editedUrlPreserved': True, 'fileTargetWatcher': watcher, 'savedDirectorySpelling': relative,
              'fileManagerOpenedUri': uri, 'eachFileUploadedOnce': True, 'normalQuit': True,
              'case': expected, 'liveTransferLine': line, 'mapping': row, 'uploadedBodySha256': asset,
              'sessionLogFrame': viewer_path, 'liveObservations': samples, 'firstVisibleSeconds': first_visible,
              'liveReaderPids': [reader, next_reader] if expected == 'live' else [],
              'visibleTransferGeometry': geometry,
              'restartedWatcher': restarted_watcher, 'quitWithViewerOpen': shutdown,
              'copiesAfterReopening': 1, 'copiesInViewerAfterRestart': 1,
              'copiesOnDiskAfterRestart': 1,
              'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (exe, exe.with_name('immich-folder-watch-worker'))}}
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
