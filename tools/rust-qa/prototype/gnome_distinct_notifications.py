"""Receive simultaneous access and sync problems in the ordinary GNOME Shell notification list."""
from hashlib import sha256
import json
import re
import subprocess
import time

import gnome_access_notification as access
import gnome_failure_notification as warnings
import missing_named_album as fixture


BODIES = {'access': access.BODY, 'sync': warnings.BODY}
DENIAL = 'Update albums is not permitted for this API key.'


def posted(log, sender):
    result = []
    for row in re.split(r'(?m)(?=^(?:method call|signal|error) )', log.read_text()):
        header = row.splitlines()[0] if row else ''
        if (header.startswith('method call ') and f'sender={sender} -> destination=' in header
                and 'member=Notify' in header):
            fields = re.findall(r'(?m)^   string "([^"]*)"$', row)
            if len(fields) == 4 and re.search(r'(?m)^   int32 -?\d+$', row):
                result.append({'body': fields[3], 'busTime':float(re.search(r'time=(\d+\.\d+)', header)[1])})
    return result


def verify(app, exe, profile, media, peer, shell_pid, output, mode, ui):
    from gi.repository import GLib

    previous = mode.endswith('-control')
    order = ['sync', 'access'] if mode.startswith('sync-') else ['access', 'sync']
    log = output/'notifications.log'
    config = profile/'active/config.yaml'
    original = config.read_bytes()
    watcher = ui.wait(ui.worker_pid, 'the first watcher')
    started = time.monotonic()

    def labels():
        try:
            values = [n.get_name() for n in ui.nodes() if n.get_role_name() == 'label']
            return values[:values.index('Activity log')] if 'Activity log' in values else []
        except GLib.Error:
            return []

    def diagnosis(kind):
        if kind == 'sync':
            return ui.wait(lambda: fixture.ENGLISH in labels() and 'Sync error' in labels(), 'current missing-album reason')
        ui.control('Connection check failed', ('label',), prefix=True)
        if not any(n.get_name() == DENIAL for n in ui.nodes()):
            ui.click('Last permission check')
        ui.control(DENIAL, ('label',))

    def provoke(kind):
        if kind == 'access':
            ui.click('Connection')
            calls = peer.denied
            peer.deny_update = True
            ui.click('Check edited connection')
            ui.wait(lambda: peer.denied == calls + 1, 'a fresh denied album-update probe')
        else:
            ui.click('Overview')
            runs = peer.album_reads
            fixture.hide(peer)
            ui.wait(lambda: peer.album_reads >= runs + 3, 'three reads while the named album is unavailable', 45)
        diagnosis(kind)

    ui.wait(lambda: 'Inactive' in labels() and peer.album_reads, 'initial healthy mirror')
    ui.click('Connection')
    ui.control('Connection check passed', ('label',), prefix=True)
    ui.click('Settings')
    ui.select('Log target', 'Log file')
    ui.control('Log directory', ('entry', 'text'))
    ui.control('Unsaved changes', ('label',))

    received = {}
    for kind in order:
        provoke(kind)
        if not previous or kind == order[0]:
            received[kind] = ui.wait(lambda: warnings.notice(log, BODIES[kind], app.pid, media, ui),
                                     f'{kind} Notify from the running editor', 30)
            assert received[kind]['actions'] == ['default', 'Open']
    provoke('access')
    start_reads = peer.album_reads
    repeat_reads = ui.wait(lambda: peer.album_reads - start_reads if peer.album_reads >= start_reads + 3 else None,
                           'repeated inventories reporting the same missing album', 45)
    assert peer.denied == 2 and ui.worker_pid() == watcher and config.read_bytes() == original
    elapsed = time.monotonic() - started
    assert elapsed < 300
    sender = received[order[0]]['sender']
    observed = posted(log, sender)
    wanted = order[:1] if previous else order
    assert [row['body'] for row in observed] == [BODIES[k] for k in wanted], observed
    assert all(n['sender'] == sender for n in received.values())

    clicks = {}
    for kind in reversed(wanted):
        ui.click('Settings')
        ui.pointer(ui.control('Log directory', ('entry', 'text')))
        ui.hide()
        assert ui.hidden() and app.poll() is None and ui.worker_pid() == watcher
        ui.key(0xffeb, True)
        ui.tap(ord('v'))
        ui.key(0xffeb, False)
        time.sleep(.45)
        body = BODIES[kind]
        actor = ui.wait(lambda: warnings.find_shell_notice(shell_pid, body, output),
                        'the Shell actor for the ' + kind + ' warning', 10)
        assert body in actor['name']
        ui.picture('shell-' + kind)
        offset = log.stat().st_size
        ui.click_screen(actor['x'], actor['y'])
        pattern = (r'(?m)^signal [^\n]*destination=' + re.escape(sender)
                   + r' [^\n]*member=ActionInvoked\n   uint32 (\d+)\n   string "default"')
        def action():
            return re.search(pattern, log.read_bytes()[offset:].decode())
        pointer_actors = [actor]
        # A collapsed group can consume the first click to expand its individual notifications.
        time.sleep(.65)
        if not action() and ui.hidden():
            expanded = ui.wait(lambda: warnings.find_shell_notice(shell_pid, body, output),
                               'the expanded notification for ' + kind, 5)
            assert body in expanded['name']
            pointer_actors.append(expanded)
            ui.click_screen(expanded['x'], expanded['y'])
        signal = ui.wait(action, 'shell default action for ' + kind)
        diagnosis(kind)
        # With another warning in the group, Shell can leave its calendar overlay above the reopened window.
        ui.tap(0xff1b)
        time.sleep(.25)
        ui.picture('opened-' + kind)
        clicks[kind] = dict(actors=pointer_actors, id=int(signal[1]), view='Connection' if kind == 'access' else 'Overview',
                            detail=DENIAL if kind == 'access' else fixture.ENGLISH)
        if kind == 'sync' and not previous:
            ui.click('View connection check')
            diagnosis('access')
            clicks[kind]['connectionLinkDetail'] = DENIAL
    assert len({c['id'] for c in clicks.values()}) == len(wanted)
    ui.click('Settings')
    ui.control('Log directory', ('entry', 'text'))
    ui.control('Unsaved changes', ('label',))
    peer.deny_update = False
    ui.click('Connection')
    ui.click('Check edited connection')
    ui.control('Connection check passed', ('label',), prefix=True)
    ui.click('Overview')
    diagnosis('sync')
    assert not any(n.get_name() == 'View connection check' for n in ui.nodes())
    fixture.publish(peer)
    photo = media/fixture.REMOTE_NAME
    def healthy():
        shown = labels()
        return 'Inactive' in shown and 'Sync error' not in shown and shown
    ui.wait(lambda: photo.is_file() and healthy(), 'the same watcher recovered the original', 45)
    saved = fixture.albums.state(profile)
    fixture.albums.verify_files(media, peer, saved[0], {fixture.REMOTE_NAME: fixture.REMOTE_ID})
    inode = photo.stat().st_ino
    payload = peer.assets[fixture.REMOTE_ID]['bytes']
    assert photo.read_bytes() == payload and config.read_bytes() == original and ui.worker_pid() == watcher
    assert posted(log, sender) == observed
    ui.click('Quit')
    ui.click('Discard and quit')
    assert app.wait(timeout=12) == 0
    reopened = ui.relaunch()
    restarted_watcher = ui.wait(ui.worker_pid, 'a cold-started watcher')
    assert reopened.pid != app.pid and restarted_watcher != watcher
    ui.wait(lambda: any('1 unchanged' in s for s in (healthy() or [])), 'no repeat transfer after restart')
    ui.click('Quit')
    assert reopened.wait(timeout=12) == 0
    assert fixture.albums.state(profile) == saved and config.read_bytes() == original
    assert photo.stat().st_ino == inode and photo.read_bytes() == payload
    assert peer.originals == [fixture.REMOTE_ID] and not peer.mutations
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (exe,exe.with_name('immich-folder-watch-worker'))},
                  shell=subprocess.check_output(['gnome-shell','--version'],text=True).strip(), previous=previous,
                  order=order, editorPids=[app.pid,reopened.pid], watcherPids=[watcher,restarted_watcher], posts=observed,
                  received=received, clicks=clicks, deniedRequests=peer.denied, repeatedAlbumReads=repeat_reads,
                  observedSeconds=elapsed, configurationSha256=sha256(original).hexdigest(),
                  retainedDraft=True, accessRecoveredBeforeAlbum=True, originalRequests=peer.originals,
                  mapping=saved[0], clock=saved[1],
                  inode=inode, originalSha256=sha256(payload).hexdigest())
    (output/'result.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
