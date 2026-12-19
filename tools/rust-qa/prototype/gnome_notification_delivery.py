"""Refuse and restore Notifications.Notify on the isolated session bus of a real GNOME Shell."""
from hashlib import sha256
import json
import re
import subprocess
import time

import gnome_access_notification as access
import gnome_failure_notification as warnings
import missing_named_album as fixture


TITLE = 'Desktop notification could not be sent'
GUIDANCE = 'Check your desktop notification settings. You can read the latest status in Overview.'
COMPLETED = 'Your requested scan has finished.'
DENIAL = 'Update albums is not permitted for this API key.'


def bus_policy(work, refuse):
    path = work/'notification-session.conf'
    rule = ('<policy context="default"><deny send_destination="org.freedesktop.Notifications" '
            'send_interface="org.freedesktop.Notifications" send_member="Notify"/></policy>') if refuse else ''
    path.write_text('<busconfig><include>/usr/share/dbus-1/session.conf</include>' + rule + '</busconfig>\n')
    return path


def verify(app, exe, profile, media, peer, shell_pid, output, previous, ui):
    from gi.repository import GLib

    def current():
        try:
            labels = [node.get_name() for node in ui.nodes() if node.get_role_name() == 'label']
            if 'Activity log' in labels:
                return labels[:labels.index('Activity log')]
        except GLib.Error:
            pass
        return []

    def observation():
        labels = current()
        if 'Inactive' in labels and 'Sync error' not in labels and (TITLE in labels) == (not previous):
            if (GUIDANCE in labels) == (not previous):
                return labels
        return None

    def denied():
        rows = (output/'notifications.log').read_text().splitlines()
        for header, body in zip(rows, rows[1:]):
            if (header.startswith('error ') and 'org.freedesktop.DBus.Error.AccessDenied' in header
                    and 'org.freedesktop.Notifications' in body and 'Notify' in body):
                sender = re.search(r'destination=([^ ]+)', header)[1]
                if ui.sender_pid(sender) == app.pid:
                    return {'destination': sender, 'editorPid': app.pid, 'reply': header}
        return None

    config = profile/'active/config.yaml'
    original = config.read_bytes()
    watcher = ui.wait(ui.worker_pid, 'the original watcher')
    ui.wait(lambda: peer.album_reads and 'Inactive' in current(), 'a healthy initial inventory')
    ui.click('Connection')
    ui.control('Connection check passed', ('label',), prefix=True)
    ui.click('Settings')
    ui.select('Log target', 'Log file')
    ui.control('Log directory', ('entry', 'text'))
    ui.control('Unsaved changes', ('label',))
    ui.click('Connection')
    peer.deny_update = True
    ui.click('Check edited connection')
    ui.control('Connection check failed', ('label',), prefix=True)
    refusal = ui.wait(denied, 'D-Bus AccessDenied for this editor’s Notify')
    request = ui.wait(lambda: warnings.notice(output/'notifications.log', access.BODY, app.pid, media, ui),
                      'the rejected generic access warning')
    assert request['sender'] == refusal['destination'] and request['actions'] == ['default', 'Open']
    assert peer.denied == 1
    if not any(n.get_name() == DENIAL for n in ui.nodes()):
        ui.click('Last permission check')
    ui.control(DENIAL, ('label',))
    ui.pointer(ui.control('Immich API URL', ('entry', 'text')))
    ui.hide()
    assert ui.hidden() and ui.worker_pid() == watcher
    ui.open_existing()
    ui.control('Immich API URL', ('entry', 'text'))
    if not previous:
        ui.control(TITLE, ('label',))
        ui.control(GUIDANCE, ('label',))
        ui.control('Connection check failed', ('label',), prefix=True)
        assert any('album.update' in node.get_name() for node in ui.nodes())
    ui.click('Overview')
    before = ui.wait(observation, 'current Overview after a rejected notification')
    ui.picture('reopened-overview')
    assert config.read_bytes() == original and ui.worker_pid() == watcher

    fixture.publish(peer)
    photo = media/fixture.REMOTE_NAME
    ui.wait(lambda: photo.is_file() and fixture.albums.state(profile)[0], 'another original on the same watcher', 45)
    state = fixture.albums.state(profile)
    fixture.albums.verify_files(media, peer, state[0], {fixture.REMOTE_NAME: fixture.REMOTE_ID})
    inode = photo.stat().st_ino
    payload = peer.assets[fixture.REMOTE_ID]['bytes']
    assert photo.read_bytes() == payload
    retained = ui.wait(observation, 'the delivery status after a healthy transfer')
    assert ui.worker_pid() == watcher and app.poll() is None
    ui.click('Settings')
    ui.control('Log directory', ('entry', 'text'))
    ui.control('Unsaved changes', ('label',))
    if not previous:
        ui.control(TITLE, ('label',))
    assert config.read_bytes() == original

    # Restore only Notify. Changing bus policy keeps the real Shell, editor and their D-Bus connections alive.
    bus_policy(profile.parent, False)
    subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.DBus',
                    '--object-path', '/org/freedesktop/DBus', '--method', 'org.freedesktop.DBus.ReloadConfig'],
                   capture_output=True, check=True)
    peer.deny_update = False
    ui.click('Overview')
    ui.click('Stop watching')
    ui.control('Watching stopped', ('label',))
    assert ui.worker_pid() is None
    ui.click('Settings')
    ui.select('Log target', 'Journal')
    ui.click('Save changes')
    ui.wait(lambda: not any(node.get_name() == 'Unsaved changes' for node in ui.nodes()),
            'saved original logging selection')
    assert config.read_bytes() == original
    ui.click('Overview')
    if not previous:
        ui.control(TITLE, ('label',))
    ui.click('Scan once')
    receiver = ui.wait(lambda: warnings.notice(output/'notifications.log', COMPLETED, app.pid, media, ui),
                       'successful manual scan posts a new notification')
    assert receiver['actions'] == [] and receiver['sender'] == refusal['destination']
    def recovered():
        labels = current()
        if (any('1 unchanged' in line for line in labels) and 'Sync error' not in labels
                and TITLE not in labels and GUIDANCE not in labels):
            return labels
        return None
    healthy = ui.wait(recovered, 'delivery warning cleared on the scanned original')
    ui.key(0xffeb, True)
    ui.tap(ord('v'))
    ui.key(0xffeb, False)
    time.sleep(.45)
    actor = ui.wait(lambda: warnings.find_shell_notice(shell_pid, COMPLETED, output), 'visible GNOME completion', 10)
    assert COMPLETED in actor['name']
    ui.picture('shell-accepted')
    ui.tap(0xff1b)
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    log = output/'notifications.log'
    offset = log.stat().st_size
    reopened = ui.relaunch()
    next_watcher = ui.wait(ui.worker_pid, 'cold-started watcher after restoring notifications')
    assert next_watcher != watcher and reopened.pid != app.pid
    ui.wait(recovered, 'unchanged original after cold start')
    ui.click('Connection')
    ui.control('Connection check passed', ('label',), prefix=True)
    peer.deny_update = True
    ui.click('Check saved connection')
    ui.control('Connection check failed', ('label',), prefix=True)
    restored_warning = ui.wait(lambda: warnings.notice(log, access.BODY, reopened.pid, media, ui, offset),
                               'new access warning on the restored bus')
    assert restored_warning['actions'] == ['default', 'Open'] and peer.denied == 2
    ui.key(0xffeb, True)
    ui.tap(ord('v'))
    ui.key(0xffeb, False)
    time.sleep(.45)
    restored_actor = ui.wait(lambda: warnings.find_shell_notice(shell_pid, access.BODY, output),
                             'GNOME Shell displayed the recovered access warning', 10)
    assert access.BODY in restored_actor['name']
    ui.picture('shell-accepted-warning')
    ui.tap(0xff1b)
    ui.click('Quit')
    assert reopened.wait(timeout=12) == 0
    assert photo.stat().st_ino == inode and photo.read_bytes() == payload
    assert peer.originals == [fixture.REMOTE_ID] and not peer.mutations
    assert fixture.albums.state(profile) == state and config.read_bytes() == original
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name: sha256(p.read_bytes()).hexdigest() for p in (exe, exe.with_name('immich-folder-watch-worker'))},
                  shell=subprocess.check_output(['gnome-shell','--version'],text=True).strip(), previous=previous,
                  editorPid=app.pid, watcherPidDuringRefusalAndTransfer=watcher, request=request, rejection=refusal,
                  accessDiagnosis=DENIAL, overviewAfterReopen=before, overviewAfterTransfer=retained,
                  unsavedDraftRetained=True, configurationSha256=sha256(original).hexdigest(),
                  accepted=receiver, shellActor=actor, overviewAfterAcceptance=healthy,
                  restartedWatcher=next_watcher, restoredWarning=restored_warning, restoredShellActor=restored_actor,
                  originalRequests=peer.originals, mappings=state[0], clock=state[1], fileInode=inode,
                  originalSha256=sha256(payload).hexdigest())
    (output/'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
