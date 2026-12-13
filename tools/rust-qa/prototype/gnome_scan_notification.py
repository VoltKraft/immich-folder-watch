"""Exercise --failure-notification pending-scan in gnome_desktop.py.

Use pending-scan-control on fea47882 to demonstrate the extra completion.
Both runs use the packaged desktop and worker with a private loopback peer.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import threading

from accepted_clock import state
from checkpoint import sha
from gnome_distinct_notifications import posted
from gnome_failure_notification import BODY, notice
from gnome_logs import invoke
from gnome_notification_delivery import COMPLETED
from gnome_scan import ScanLabels, packaged_revision, read_last_scan
from gnome_scan_revision import start_peer
from worker_flow import KEY, PHOTO


def prepare(stack, exe, profile, media):
    peer = start_peer(stack)
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY,
                 allowInsecureHttp=True, fileReadyTimeoutSeconds=3, maxBatchSize=1,
                 sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
    saved = invoke(exe, profile, 'save', draft)
    assert saved['fileReadyTimeoutSeconds'] == 3
    return peer


@contextmanager
def still_writing(photo):
    """Keep the original changing between readiness checks without causing a file-open error."""
    stopped = threading.Event()

    def append():
        with photo.open('ab', buffering=0) as handle:
            while not stopped.wait(.05):
                handle.write(b'.')

    with photo.open('xb') as handle:
        handle.write(PHOTO)
    with ThreadPoolExecutor(max_workers=1) as pool:
        writer = pool.submit(append)
        try:
            yield
        finally:
            stopped.set()
            writer.result()


def check_posts(events, *, control=False, recovered=False):
    """Count complete Notify calls, including a success that preceded the failure."""
    bodies = [event['body'] for event in events]
    counts = dict(completed=bodies.count(COMPLETED), failed=bodies.count(BODY))
    expected = [COMPLETED, BODY] if control else [BODY]
    if recovered:
        expected.append(COMPLETED)
    assert bodies == expected, counts
    return counts


def verify(app, exe, profile, media, peer, shell_pid, output, mode, ui):
    from gi.repository import GLib
    from types import SimpleNamespace

    control = mode == 'pending-scan-control'
    worker = exe.with_name('immich-folder-watch-worker')
    database = profile / 'active/sync-state.db'
    log = output / 'notifications.log'
    labels = ScanLabels()
    overview = SimpleNamespace(nodes=ui.nodes, access_error=GLib.Error)
    watcher = ui.wait(ui.worker_pid, 'initial watcher on the empty folder')
    ui.wait(lambda: read_last_scan(overview, labels, labels.worker()), 'empty baseline scan')
    ui.click('Stop watching')
    ui.control('Watching stopped', ('label',))
    assert ui.worker_pid() is None and not peer.uploads
    baseline = state(database)
    assert not baseline['sync_entries']

    def scan(expected, body):
        offset = log.stat().st_size
        ui.click('Scan once')
        pid = ui.wait(lambda: ui.worker_pid((b'scan',)), 'one-shot worker')
        assert (Path('/proc') / str(pid) / 'exe').samefile(worker)
        ui.wait(lambda: ui.worker_pid((b'scan',)) is None, 'one-shot worker exit')
        report = ui.wait(lambda: read_last_scan(overview, labels, expected), 'last manual scan')
        event = ui.wait(lambda: notice(log, body, app.pid, media, ui, offset),
                        'notification from the original desktop for this scan')
        assert event['actions'] == (['default', 'Open'] if body == BODY else [])
        return dict(workerPid=pid, report=report, notification=event)

    photo = media / 'still-writing.jpg'
    with still_writing(photo):
        pending = scan(labels.worker(pending=1), BODY)
    ui.control('scan ended with pending or failed files', ('label',))
    sender = pending['notification']['sender']
    first = posted(log, sender)
    pending['counts'] = check_posts(first, control=control)
    assert state(database) == baseline and not peer.uploads
    original = photo.read_bytes()
    assert len(original) > len(PHOTO)
    ui.picture('pending-scan')

    # A second, successful scan verifies delivery after the error. Count the
    # entire stream again after Quit so a delayed notification cannot be lost.
    recovery = scan(labels.worker(uploaded=1), COMPLETED)
    assert recovery['notification']['sender'] == sender
    assert peer.uploads == [original] and photo.read_bytes() == original
    ui.picture('completed-scan')
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    events = posted(log, sender)
    assert events[:len(first)] == first
    totals = check_posts(events, control=control, recovered=True)
    recovery['counts'] = {key: count - pending['counts'][key] for key, count in totals.items()}
    final = state(database)
    row, = final['sync_entries']
    clock, = final['sync_account_status']
    assert row['relative_path'] == photo.name and row['asset_id'] == hashlib.sha256(original).hexdigest()
    assert row['account_scope'] == clock['account_scope'] and row['status'] == 0
    result = dict(revision=packaged_revision(exe), workerSha256=sha(worker), desktopSha256=sha(exe),
                  control=control, shellPid=shell_pid, editorPid=app.pid, initialWatcher=watcher,
                  pending=pending, recovery=recovery, events=events, totals=totals,
                  uploadedSha256=row['asset_id'], accountClock=clock['last_successful_sync_utc'])
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
