"""Distinguish a local folder validation error from a refused Immich upload permission."""
from hashlib import sha256
import json
import time

from gnome_access_notification import BODY
from gnome_failure_notification import notice
from gnome_folder_selection import FolderPeer, KEY, database
from gnome_logs import invoke
import missing_named_album as fixture


class Peer(FolderPeer):
    def reply(self, status, value):
        self.server.responses.append([self.command, self.path, status])
        return super().reply(status, value)

    def do_POST(self):
        if self.path == '/api/assets' and self.server.deny_upload:
            self.body()
            return self.reply(403, {})
        return super().do_POST()


def prepare(stack, exe, profile, media):
    peer = stack.enter_context(fixture.albums.running_peer(Peer))
    fixture.initialize(peer)
    peer.responses, peer.deny_upload = [], False
    peer.albums = {'alpha':'Alpha'}
    data = b'original before removal of the final source'
    peer.allowed_uploads = {'before.jpg': (data, 'alpha')}
    (media/'before.jpg').write_bytes(data)
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 batchIntervalSeconds=1, sources=[dict(path=str(media), albumName='Alpha', mode='uploadAll',
                                                        extensions=['.jpg'])])
    invoke(exe, profile, 'save', draft)
    return peer


def verify(app, exe, profile, media, peer, output, ui, previous):
    from gi.repository import GLib

    log = output/'notifications.log'
    watcher = ui.wait(ui.worker_pid, 'watcher with a single saved folder')
    ui.wait(lambda: len(database(profile)[0]) == 1, 'original upload and mapping', 45)
    saved = (profile/'active/config.yaml').read_bytes()
    before = database(profile)
    digest = sha256((media/'before.jpg').read_bytes()).hexdigest()
    delivery = list(peer.mutations)
    assert len(before[0]) == len(before[1]) == 1 and before[0][0]['asset_id'] == 'uploaded-before.jpg'
    ui.click('Connection')
    ui.control('Connection check passed', ('label',), prefix=True)
    assert not notice(log, BODY, app.pid, media, ui)
    ui.click('Folders')
    ui.click('Remove from watched folders')
    ui.click('Remove folder')
    ui.control('No folders configured', ('label',))
    ui.control('Unsaved changes', ('label',))
    offset = log.stat().st_size
    first = len(peer.responses)
    started = time.monotonic()
    ui.click('Save and apply')
    def reason():
        try:
            return next((n.get_name() for n in ui.nodes() if n.get_role_name() == 'label' and
                         'watch.sources must contain at least one source.' in n.get_name()), None)
        except GLib.Error:
            return None
    diagnosis = ui.wait(reason, 'local folder validation reason')
    ui.snapshot('rejected-empty-folders')
    time.sleep(1)
    local_notice = notice(log, BODY, app.pid, media, ui, offset)
    local_requests = peer.responses[first:]
    assert not local_requests and bool(local_notice) == previous, (local_requests, local_notice)
    assert ui.worker_pid() == watcher and saved == (profile/'active/config.yaml').read_bytes()
    assert database(profile) == before and list(peer.mutations) == delivery

    ui.click('Add folder')
    ui.type('Local folder', str(media))
    ui.click('Connection')
    peer.deny_upload = True
    first = len(peer.responses)
    prior = log.stat().st_size
    ui.click('Save and apply')
    ui.wait(lambda: ['POST','/api/assets',403] in peer.responses[first:], 'HTTP 403 on a real permission probe')
    ui.control('Immich did not accept', ('label',), prefix=True)
    ui.snapshot('refused-upload-permission')
    if previous:
        time.sleep(1)
        remote_notice = notice(log, BODY, app.pid, media, ui, prior)
        assert not remote_notice
    else:
        remote_notice = ui.wait(lambda: notice(log, BODY, app.pid, media, ui, prior), 'access notification after HTTP 403')
        assert remote_notice['actions'] == ['default', 'Open']
    elapsed = time.monotonic() - started
    assert elapsed < 300
    assert ui.worker_pid() == watcher and saved == (profile/'active/config.yaml').read_bytes()
    assert database(profile) == before and list(peer.mutations) == delivery
    assert sha256((media/'before.jpg').read_bytes()).hexdigest() == digest
    ui.click('Quit')
    ui.click('Discard and quit')
    assert app.wait(timeout=12) == 0
    result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                  executableSha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (exe,exe.with_name('immich-folder-watch-worker'))},
                  editorPid=app.pid, watcherPid=watcher, elapsedSeconds=elapsed,
                  localValidation=diagnosis, localHttpResponses=local_requests, localAccessNotification=local_notice,
                  serverHttpResponses=peer.responses[first:], deniedAccessNotification=remote_notice,
                  preservedYamlSha256=sha256(saved).hexdigest(), preservedOriginalSha256=digest,
                  preservedRows=before[0], preservedAccountClock=before[1])
    (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
