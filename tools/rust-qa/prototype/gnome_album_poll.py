"""Observe an unresolved local upload in the ordinary GNOME editor between album pulls."""
import hashlib
import io
import json
import subprocess
import threading
from http.server import ThreadingHTTPServer

import remote_poll


class EditorPeer(remote_poll.Peer):
    def do_GET(self):
        if self.path in remote_poll.REALTIME_HANDSHAKES or self.path == '/api/albums':
            return super().do_GET()
        return remote_poll.flow['Peer'].request(self)

    def do_POST(self):
        # A configured desktop also runs permission probes with an empty
        # multipart upload and an unfiltered metadata search on startup.
        original = self.rfile
        body = original.read(int(self.headers['Content-Length']))
        try:
            self.rfile = io.BytesIO(body)
            if self.path == '/api/assets' and b'assetData' in body:
                return super().do_POST()
            if self.path == '/api/search/metadata' and json.loads(body).get('albumIds') == ['test-album']:
                return super().do_POST()
            return remote_poll.flow['Peer'].request(self)
        finally:
            self.rfile = original


def prepare(stack, exe, profile, media):
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), EditorPeer))
    peer.uploads, peer.original_reads, peer.inventory, peer.inventory_times = [], [], [], []
    peer.upload_attempts, peer.socket_rejections = [], 0
    peer.added = threading.Event()
    peer.deny_upload = True
    thread = threading.Thread(target=peer.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    inbox, mirror = media / 'inbox', media / 'mirror'
    inbox.mkdir()
    mirror.mkdir()
    file = inbox / 'failed.jpg'
    file.write_bytes(remote_poll.LOCAL)
    worker = [str(exe.with_name('immich-folder-watch-worker')), '--profile', str(profile)]
    draft = json.loads(subprocess.check_output([*worker, 'describe'], text=True, timeout=15))
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                 apiKey=remote_poll.flow['KEY'], batchIntervalSeconds=remote_poll.BATCH_SECONDS, maxBatchSize=1,
                 sources=[dict(remote_poll.native['source'](mirror, False), mode='sync', albumName='Test album'),
                          remote_poll.native['source'](inbox, False)])
    subprocess.run([*worker, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True, timeout=15)
    return peer, file


def read_last_scan(ui, suffix):
    """Discard a partial AT-SPI traversal when the language or tab changes."""
    try:
        labels = (node.get_name() for node in ui.nodes() if node.get_role_name() == 'label')
        for label in labels:
            if label in ('Last scan', 'Letzter Durchlauf'):
                report = next(labels, '')
                return report if report.endswith(suffix) else None
    except ui.access_error:
        # ui.wait bounds retries. Each new traversal checks both processes.
        return None


def verify(app, exe, profile, peer, file, notify_log, output, ui):
    def last_scan_ending(suffix):
        return read_last_scan(ui, suffix)

    def durable_failures():
        return sum('failed.jpg' in line and '403' in line for p in (profile / 'active/activity').glob('*.log')
                   for line in p.read_text(encoding='utf-8').splitlines())

    watcher = ui.wait(ui.worker_pid, 'automatically started monitoring')
    ui.wait(lambda: peer.upload_attempts and durable_failures() == 1, 'one rejected local upload')
    english = ui.wait(lambda: last_scan_ending('Local errors awaiting recheck (1)'), 'English partial scan report')
    ui.snapshot('unresolvedEnglish')
    ui.click('Settings')
    ui.select('Language', 'Deutsch')
    ui.click('Übersicht')
    german = ui.wait(lambda: last_scan_ending('Lokale Fehler, erneute Prüfung ausstehend (1)'), 'German partial scan report')
    ui.snapshot('unresolvedGerman')
    assert english.startswith('0 uploaded') and german.startswith('0 uploaded')
    assert len(peer.upload_attempts) == 1 and durable_failures() == 1
    messages = notify_log.read_text()
    assert 'Synchronization needs attention' not in messages and 'Die Synchronisierung benötigt' not in messages
    assert 'Check the server connection' not in messages and 'Prüfe unter Verbindung' not in messages
    peer.deny_upload = False
    changed = remote_poll.LOCAL + b' after correction'
    inbox_watched = file.parent.stat().st_ino in remote_poll.native['registered_inodes'](watcher)
    file.write_bytes(changed)
    # A worker with no native filesystem subscription sees the edit on its next local scan.
    recovered = ui.wait(lambda: peer.uploads == [changed] and last_scan_ending('0 failed'),
                        'successful upload after correction', 18 if inbox_watched else remote_poll.BATCH_SECONDS + 15)
    ui.snapshot('recoveredGerman')
    assert len(peer.upload_attempts) == 2 and durable_failures() == 1 and ui.worker_pid() == watcher
    ui.click('Beenden')
    ui.click('Verwerfen und beenden')
    assert app.wait(timeout=10) == 0
    evidence = {'english': english, 'german': german, 'lastScanAfterRecovery': recovered,
                'inboxWatchedByInotify': inbox_watched, 'singleUploadFailureLogged': True,
                'noRepeatFailureNotification': True, 'sameWatcher': True, 'recovered': True,
                'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                'protocol': 'Wayland', 'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (exe, exe.with_name('immich-folder-watch-worker'))}}
    (output / 'result.json').write_text(json.dumps(evidence, indent=2) + '\n')
