"""Leave a problem unread on the real GNOME Shell and follow its replacement through both D-Bus hops."""
from hashlib import sha256
import json
import re
import subprocess
import time

import gnome_failure_notification as warnings
import missing_named_album as fixture


SERVICE = 'org.freedesktop.Notifications'
DBUS = 'org.freedesktop.DBus'
BODY = warnings.BODY


def observe(trace, editor, service, shell):
    calls, ids = [], {}
    for block in re.split(r'(?m)(?=^(?:method call|method return|error|signal) )', trace.read_text()):
        lines = block.splitlines()
        if not lines:
            continue
        header = lines[0]
        record = re.search(r'time=([\d.]+) sender=([^ ]+) -> destination=([^ ]+) serial=(\d+)', header)
        if not record:
            continue
        stamp, sender, target, serial = record.groups()
        if header.startswith('method return ') and (reply := re.search(r' reply_serial=(\d+)',header)):
            if len(lines) > 1 and (value := re.fullmatch(r'   uint32 (\d+)',lines[1])):
                ids[(target, int(reply[1]))] = (sender, int(value[1]))
        if (header.startswith('method call ') and 'member=Notify' in header and f'   string "{BODY}"' in lines
                and any(re.fullmatch(r'   int32 -?\d+', s) for s in lines)
                and (sender == editor or sender == service and target == shell)):
            replace = next(int(n[1]) for line in lines if (n := re.fullmatch(r'   uint32 (\d+)', line)))
            timeout = next(int(n[1]) for line in lines if (n := re.fullmatch(r'   int32 (-?\d+)', line)))
            calls.append(dict(time=float(stamp), sender=sender, target=target, serial=int(serial),
                              replaces=replace, timeout=timeout))
    for call in calls:
        answer = ids.get((call['sender'], call['serial']))
        if answer:
            call.update(replySender=answer[0], returnedId=answer[1])
    return calls


def visible_labels(pid):
    from gi.repository import Atspi, GLib

    try:
        desktop = Atspi.get_desktop(0)
        queue = [a for i in range(desktop.get_child_count()) if (a := desktop.get_child_at_index(i)) and a.get_process_id() == pid]
        labels = []
        while queue:
            node = queue.pop()
            node.clear_cache()
            if node.get_role_name() == 'label' and node.get_name() == BODY:
                rect = Atspi.Component.get_extents(node, Atspi.CoordType.SCREEN)
                x, y = rect.x + rect.width/2, rect.y + rect.height/2
                if rect.width > 0 and rect.height > 0 and 0 < x < 1024 and 0 < y < 768:
                    labels.append(dict(text=BODY, x=x, y=y, shellPid=pid))
            queue.extend(n for i in range(node.get_child_count()) if (n := node.get_child_at_index(i)))
        return labels
    except GLib.Error:
        return []


def verify(app, exe, profile, media, peer, shell_pid, output, ui):
    from gi.repository import Gio, GLib

    def owner(name):
        return bus.call_sync(DBUS, '/org/freedesktop/DBus', DBUS, 'GetNameOwner',
                             GLib.Variant('(s)', (name,)), None, Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]

    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    subprocess.run(['gsettings', 'set', 'org.gnome.desktop.session', 'idle-delay','0'], check=True)
    subprocess.run(['gdbus','call','--session','--dest',SERVICE,'--object-path','/org/freedesktop/Notifications',
                    '--method',SERVICE+'.GetServerInformation'], check=True, capture_output=True)
    service, shell = owner(SERVICE), owner('org.gnome.Shell')
    assert service != shell and ui.sender_pid(shell) == shell_pid
    trace = output/'shell-notify-replies.log'
    with trace.open('w') as stream:
        monitor = subprocess.Popen(['stdbuf','-oL','dbus-monitor','--session',
                                    f"type='method_call',interface='{SERVICE}',member='Notify'",
                                    f"type='method_return',sender='{service}'",
                                    f"type='method_return',sender='{shell}',destination='{service}'"],
                                   stdout=stream, stderr=subprocess.STDOUT)
        try:
            ui.wait(lambda: 'NameAcquired' in trace.read_text(), 'monitor for Notify and both native replies')
            watcher = ui.wait(ui.worker_pid, 'the original watcher')
            ui.wait(lambda: peer.album_reads, 'the initial healthy mirror')
            ui.click('Settings')
            ui.pointer(ui.control('Log target', ('combo box',)))
            ui.hide()
            fixture.hide(peer)
            notice = ui.wait(lambda: warnings.notice(output/'notifications.log', BODY, app.pid, media, ui),
                             'the first notification from the hidden editor', 45)
            editor = notice['sender']
            def finished(count):
                current = observe(trace, editor, service, shell)
                return current if len(current) == count and all('returnedId' in row for row in current) else None

            first = ui.wait(lambda: finished(2), 'replies to the first Notify at both hops')
            ui.key(0xffeb, True)
            ui.tap(ord('v'))
            ui.key(0xffeb, False)
            before = ui.wait(lambda: visible_labels(shell_pid), 'first active GNOME notification', 10)
            assert len(before) == 1
            ui.picture('before-interval')
            limit = time.monotonic() + 325
            second = None
            while time.monotonic() < limit and second is None:
                assert app.poll() is None and ui.worker_pid() == watcher and ui.hidden()
                second = finished(4)
                if second is None:
                    time.sleep(2)
            assert second is not None, observe(trace, editor, service, shell)
            assert first == second[:2]
            client = [r for r in second if r['sender'] == editor]
            forwarded = [r for r in second if r['sender'] == service]
            assert len(client) == len(forwarded) == 2
            notification_id = client[0]['returnedId']
            assert notification_id > 0 and 299 <= client[1]['time'] - client[0]['time'] < 330, second
            assert [(r['target'], r['replaces']) for r in client] == [(SERVICE,0), (service,notification_id)]
            assert [r['replaces'] for r in forwarded] == [0,notification_id]
            assert all(r['replySender'] == service for r in client)
            assert all(r['replySender'] == shell for r in forwarded)
            assert all(r['returnedId'] == notification_id and r['timeout'] == 0 for r in second)
            assert owner(SERVICE) == service and owner('org.gnome.Shell') == shell
            after = ui.wait(lambda: visible_labels(shell_pid), 'the active notification after replacement')
            assert len(after) == 1
            ui.picture('after-interval')
            log = output/'notifications.log'
            assert 'member=ActionInvoked' not in log.read_text()
            assert not re.search(r'destination=' + re.escape(editor) + r' [^\n]*member=NotificationClosed\n   uint32 '
                                 + str(notification_id) + r'\n', log.read_text())
            offset = log.stat().st_size
            ui.click_screen(after[0]['x'], after[0]['y'])
            pattern = r'destination=' + re.escape(editor) + r' [^\n]*member=ActionInvoked\n   uint32 (\d+)\n   string "default"'
            action = ui.wait(lambda: re.search(pattern,log.read_bytes()[offset:].decode()), 'original ID from the GNOME click')
            assert int(action[1]) == notification_id
            ui.control(fixture.ENGLISH, ('label',))
            fixture.publish(peer)
            photo = media/fixture.REMOTE_NAME
            ui.wait(lambda: photo.is_file() and fixture.albums.state(profile)[0], 'restored transfer by the original watcher', 45)
            state = fixture.albums.state(profile)
            fixture.albums.verify_files(media,peer,state[0],{fixture.REMOTE_NAME:fixture.REMOTE_ID})
            assert app.poll() is None and ui.worker_pid() == watcher and peer.originals == [fixture.REMOTE_ID]
            ui.click('Quit')
            assert app.wait(timeout=12) == 0
        finally:
            monitor.terminate()
            monitor.wait(timeout=5)
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (exe,exe.with_name('immich-folder-watch-worker'))},
                  shell=subprocess.check_output(['gnome-shell','--version'],text=True).strip(),
                  editorPid=app.pid, watcherPid=watcher, shellPid=shell_pid, editor=editor, notificationService=service,
                  shellOwner=shell, client=client, forwarded=forwarded, before=before, after=after,
                  elapsed=client[1]['time']-client[0]['time'], activatedId=int(action[1]), originalRequests=peer.originals)
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
