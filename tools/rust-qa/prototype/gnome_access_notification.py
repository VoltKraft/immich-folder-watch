"""Open the current permission diagnosis by clicking its real GNOME Shell notification."""
from hashlib import sha256
import json
import re
import time

import gnome_failure_notification as warnings
import gnome_missing_album
import missing_named_album as fixture


BODY = 'Check the server connection, API key and permissions in Connection.'


class PermissionPeer(fixture.Peer):
    def do_PATCH(self):
        if self.path == '/api/albums/not-a-valid-id' and self.server.deny_update:
            self.body()
            self.server.denied += 1
            return self.reply(403, {})
        return super().do_PATCH()


def prepare(stack, exe, profile, media):
    peer = gnome_missing_album.prepare(stack, exe, profile, media, 'external', PermissionPeer)
    peer.deny_update, peer.denied = False, 0
    peer.albums[fixture.REMOTE_ALBUM] = fixture.TITLE
    return peer


def verify(app, exe, profile, media, peer, shell_pid, output, ui):
    log = output/'notifications.log'
    saved = profile/'active/config.yaml'
    original = saved.read_bytes()
    watcher = ui.wait(ui.worker_pid, 'the original watcher')
    ui.wait(lambda: peer.album_reads, 'the healthy named mirror')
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
    received = ui.wait(lambda: warnings.notice(log, BODY, app.pid, media, ui), 'the permission warning')
    assert received['actions'] == ['default', 'Open'] and peer.denied == 1
    ui.click('Settings')
    ui.pointer(ui.control('Log directory', ('entry', 'text')))
    ui.hide()
    assert ui.hidden() and ui.worker_pid() == watcher
    ui.key(0xffeb, True)
    ui.tap(ord('v'))
    ui.key(0xffeb, False)
    time.sleep(.45)
    actor = ui.wait(lambda: warnings.find_shell_notice(shell_pid, BODY, output), 'visible permission notification', 8)
    assert BODY in actor['name']
    offset = log.stat().st_size
    ui.click_screen(actor['x'], actor['y'])
    signal = r'(?m)^signal [^\n]*destination=' + re.escape(received['sender']) + r' [^\n]*member=ActionInvoked\n   uint32 (\d+)\n   string "default"'
    clicked = ui.wait(lambda: re.search(signal, log.read_bytes()[offset:].decode()), 'the permission default action')
    ui.control('Immich API URL', ('entry', 'text'))
    ui.control('Connection check failed', ('label',), prefix=True)
    denial = 'Update albums is not permitted for this API key.'
    if not any(n.get_name() == denial for n in ui.nodes()):
        ui.click('Last permission check')
    ui.control(denial, ('label',))
    ui.picture('connection-after-click')
    ui.click('Settings')
    ui.control('Log directory', ('entry', 'text'))
    ui.control('Unsaved changes', ('label',))
    assert saved.read_bytes() == original and ui.worker_pid() == watcher
    ui.click('Quit')
    ui.click('Discard and quit')
    assert app.wait(timeout=12) == 0
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(), desktopSha256=sha256(exe.read_bytes()).hexdigest(),
                  editorPid=app.pid, watcherPid=watcher, shellActor=actor, notification=received, notificationId=int(clicked[1]),
                  deniedRequests=peer.denied, diagnosis=denial, unsavedLogTargetRetained=True, savedConfigSha256=sha256(original).hexdigest())
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
