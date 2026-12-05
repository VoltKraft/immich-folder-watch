"""Click a synchronization warning on the notification list of the private GNOME Shell."""
from hashlib import sha256
import json
import re
import subprocess
import time

import gnome_missing_album
import missing_named_album as fixture


OLD = 'Synchronization needs attention. Open the activity log for details.'
BODY = 'Synchronization needs attention. Open Overview for details.'
POLICY = 'Allow an unencrypted HTTP connection'


def prepare(stack, exe, profile, media):
    peer = gnome_missing_album.prepare(stack, exe, profile, media, 'external')
    peer.albums = {**peer.albums, fixture.REMOTE_ALBUM: fixture.TITLE}
    return peer


def notice(log, body, editor, media, ui, offset=0):
    with log.open('rb') as trace:
        trace.seek(offset)
        messages = trace.read().decode()
    for entry in re.split(r'(?m)(?=^(?:method call|signal|error) )', messages):
        if not entry.startswith('method call ') or 'destination=org.freedesktop.Notifications ' not in entry.splitlines()[0]:
            continue
        strings = re.findall(r'(?m)^   string "([^"]*)"$', entry)
        if len(strings) != 4 or strings[3] != body or not re.search(r'(?m)^   int32 -?\d+$', entry):
            continue
        assert all(value not in entry for value in (str(media), fixture.TITLE, fixture.albums.download_order.KEY,
                                                    'http://','https://'))
        assert strings == ['Immich Folder Watch', 'folder-pictures', 'Immich Folder Watch', body]
        actions = re.search(r'(?ms)^   array \[\n(.*?)^   \]', entry)
        if not actions:
            continue
        sender = re.search(r'\bsender=([^ ]+)', entry)[1]
        assert ui.sender_pid(sender) == editor
        return dict(sender=sender, editorPid=editor, title=strings[2], body=body,
                    actions=re.findall(r'string "([^"]*)"', actions[1]))
    return None


def find_shell_notice(pid, body, output):
    from gi.repository import Atspi, GLib

    root = Atspi.get_desktop(0)
    apps = [root.get_child_at_index(i) for i in range(root.get_child_count())]
    queue = [a for a in apps if a and a.get_process_id() == pid]
    tree = []
    try:
        while queue and len(tree) < 6500:
            node = queue.pop(0)
            node.clear_cache()
            name, role = node.get_name(), node.get_role_name()
            tree.append([role, name])
            if body in name or (body.startswith('Synchronization needs attention.')
                                and name.startswith('Synchronization needs attention.')):
                rect = Atspi.Component.get_extents(node, Atspi.CoordType.SCREEN)
                x, y = rect.x + rect.width/2, rect.y + rect.height/2
                if 0 < x < 1024 and 0 < y < 768 and rect.width > 0 and rect.height > 0:
                    return dict(name=name, role=role, x=x, y=y, shellPid=pid)
            queue.extend(child for i in range(node.get_child_count()) if (child := node.get_child_at_index(i)))
    except GLib.Error:
        return None
    (output/'shell-list.json').write_text(json.dumps(tree, indent=2)+'\n')
    return None


def verify(app, exe, profile, media, peer, shell_pid, output, mode, ui):
    from gi.repository import Atspi, GLib

    previous = mode == 'previous'
    body = OLD if previous else BODY
    log = output/'notifications.log'
    config = profile/'active/config.yaml'
    initial_config = config.read_bytes()
    def permits_http():
        return ui.control(POLICY, ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED)

    def overview():
        try:
            labels = [n.get_name() for n in ui.nodes() if n.get_role_name() == 'label']
            if 'Activity log' in labels:
                return labels[:labels.index('Activity log')]
        except GLib.Error:
            pass
        return []

    def healthy():
        labels = overview()
        return labels if 'Inactive' in labels and 'Sync error' not in labels else None

    editor = app.pid
    watcher = ui.wait(ui.worker_pid, 'the original monitoring worker')
    ui.wait(lambda: peer.album_reads and healthy(), 'healthy initial inventory')
    assert not notice(log, body, editor, media, ui)
    ui.click('Connection')
    assert permits_http()
    ui.click(POLICY)
    ui.control('Unsaved changes', ('label',))
    assert not permits_http() and config.read_bytes() == initial_config
    ui.pointer(ui.control('Immich API URL', ('entry','text')))
    ui.hide()
    assert ui.hidden() and app.poll() is None and ui.worker_pid() == watcher
    reads = peer.album_reads
    fixture.hide(peer)
    received = ui.wait(lambda: notice(log, body, editor, media, ui), 'a failure notification from the hidden editor', 45)
    ui.wait(lambda: peer.album_reads - reads >= 2, 'two inventories while the album stays unavailable', 30)
    assert received['actions'] == ([] if previous else ['default','Open']), received
    assert app.poll() is None and ui.worker_pid() == watcher and ui.hidden()
    failed_reads = peer.album_reads - reads

    # Super+V opens GNOME's real notification list. The coordinates come from the Shell's own actor.
    ui.key(0xffeb, True)
    ui.tap(ord('v'))
    ui.key(0xffeb, False)
    time.sleep(.45)
    ui.picture('notification-list')
    actor = ui.wait(lambda: find_shell_notice(shell_pid, body, output), 'visible GNOME notification body', 8)
    (output/'clicked-actor.json').write_text(json.dumps(actor, indent=2)+'\n')
    offset = log.stat().st_size
    ui.click_screen(actor['x'], actor['y'])
    def signal(name, arguments):
        incremental = log.read_bytes()[offset:].decode()
        return re.search(r'(?m)^signal [^\n]*destination=' + re.escape(received['sender'])
                         + r' [^\n]*member=' + name + r'\n   uint32 (\d+)\n   ' + arguments, incremental)

    if previous:
        closed = ui.wait(lambda: signal('NotificationClosed', 'uint32 2'), 'GNOME Shell dismissed the old notification')
        time.sleep(2)
        assert ui.hidden() and 'member=ActionInvoked' not in log.read_text()
        notification_id = int(closed[1])
        # The old notification dismissed without bringing the editor back.
        ui.tap(0xff1b)
        ui.open_existing()
        assert not permits_http()
        ui.click('Overview')
    else:
        activated = ui.wait(lambda: signal('ActionInvoked', 'string "default"'),
                            'GNOME Shell delivered the default action to the issuing editor')
        notification_id = int(activated[1])
    details = ui.wait(lambda: (shown if fixture.ENGLISH in (shown := overview()) and 'Sync error' in shown else None),
                      'missing album reason on the current Overview')
    ui.picture('active-overview')
    assert app.poll() is None and ui.worker_pid() == watcher and config.read_bytes() == initial_config
    ui.click('Connection')
    assert not permits_http()
    ui.control('Unsaved changes', ('label',))
    ui.click('Overview')
    fixture.publish(peer)
    photo = media/fixture.REMOTE_NAME
    payload = peer.assets[fixture.REMOTE_ID]['bytes']
    ui.wait(lambda: photo.is_file() and healthy(), 'automatic transfer after restoring the remote album', 45)
    saved = fixture.albums.state(profile)
    fixture.albums.verify_files(media, peer, saved[0], {fixture.REMOTE_NAME:fixture.REMOTE_ID})
    inode = photo.stat().st_ino
    assert photo.read_bytes() == payload and app.poll() is None and ui.worker_pid() == watcher
    ui.click('Quit')
    ui.click('Discard and quit')
    assert app.wait(timeout=12) == 0
    restored = ui.relaunch()
    next_watcher = ui.wait(ui.worker_pid, 'a new watcher after cold start')
    assert next_watcher != watcher and restored.pid != editor
    ui.wait(lambda: any('1 unchanged' in line for line in (healthy() or [])), 'unchanged original after cold start')
    manual = None
    if not previous:
        ui.click('Stop watching')
        ui.control('Watching stopped', ('label',))
        assert ui.worker_pid() is None

        def scan_once():
            earlier = peer.album_reads
            ui.click('Scan once')
            ui.wait(lambda: peer.album_reads > earlier and ui.worker_pid((b'scan',)) is None
                    and ui.control('Scan once', ('button',)).get_state_set().contains(Atspi.StateType.ENABLED),
                    'finished one-off inventory and re-enabled Scan once')

        fixture.hide(peer)
        scan_once()
        shown = ui.wait(lambda: (labels if 'Sync error' in (labels := overview()) else None),
                        'completed manual scan with a current error')
        manual = dict(overview=shown, reason=shown[shown.index('Sync error') + 1])
        (output/'reported-scan-overview.json').write_text(json.dumps(manual, indent=2)+'\n')
        assert manual['reason'] == fixture.ENGLISH, manual
        fixture.publish(peer)
        scan_once()
        ui.wait(lambda: any('1 unchanged' in line for line in (healthy() or [])), 'next healthy manual scan')
    ui.click('Quit')
    assert restored.wait(timeout=12) == 0
    assert peer.originals == [fixture.REMOTE_ID] and not peer.mutations
    assert photo.stat().st_ino == inode and photo.read_bytes() == payload
    assert saved == fixture.albums.state(profile) and config.read_bytes() == initial_config
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (exe,exe.with_name('immich-folder-watch-worker'))},
                  desktop=subprocess.check_output(['gnome-shell','--version'],text=True).strip(),
                  mode=mode, editorPids=[editor,restored.pid], watcherPids=[watcher,next_watcher],
                  hiddenBeforeClick=True, clickedActor=actor, notification=received, notificationId=notification_id,
                  missingInventories=failed_reads, manualScan=manual,
                  openedByNotification=not previous, overview=details, unsavedDraftRetained=True,
                  configurationSha256=sha256(initial_config).hexdigest(), downloadedSha256=sha256(payload).hexdigest(),
                  originalRequests=peer.originals, mappings=saved[0], clock=saved[1], fileInode=inode,
                  repeatDownloads=0)
    (output/'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
