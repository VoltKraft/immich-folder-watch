"""Verify which saved folder and server a manual GNOME scan can use."""
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import subprocess
import threading

from gnome_logs import invoke
from settings_races import ConnectionCounter
from unicode_filters import FilterPeer
from worker_flow import KEY


class ScanPeer(FilterPeer):
    def log_request(self, code='-', size='-'):
        self.server.requests.append((self.command, self.path.split('?')[0], code))


def start_peer(stack):
    peer = stack.enter_context(ConnectionCounter(('127.0.0.1', 0), ScanPeer))
    peer.requests, peer.uploads = [], []
    peer.connections = peer.rejected_key_requests = 0
    threading.Thread(target=peer.serve_forever, daemon=True).start()
    stack.callback(peer.shutdown)
    return peer


def prepare(stack, exe, profile, media):
    first, second = start_peer(stack), start_peer(stack)
    url = f'http://127.0.0.1:{first.server_port}/api'
    draft = invoke(exe, profile, 'describe')
    draft.update(serverUrl=url, apiKey=KEY, allowInsecureHttp=True,
                 sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}])
    invoke(exe, profile, 'save', draft)
    (media / 'already-saved.jpg').write_bytes(b'original from the first account')

    return first, second


def verify(app, exe, profile, media, first, second, expected, output, ui):
    def saved_state():
        db = profile / 'active/sync-state.db'
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as reader:
            reader.row_factory = sqlite3.Row
            reader.execute('BEGIN')
            return {table: [dict(row) for row in reader.execute(f'SELECT rowid,* FROM {table} ORDER BY rowid')]
                    for table in ('sync_entries', 'sync_account_status')}

    def shown(folder, url):
        ui.click('Folders')
        assert ui.field('Local folder') == str(folder)
        ui.click('Connection')
        assert ui.field('Immich API URL') == url
        ui.click('Overview')

    def request_counts():
        return [len(first.requests), len(second.requests)]

    def backup_files():
        root = profile / 'backups'
        return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file()}

    def require_transferred():
        state = saved_state()
        assert len(state['sync_entries']) == 2 and len(state['sync_account_status']) == 2, state
        old, new = state['sync_entries']
        assert old == original['sync_entries'][0]
        assert original['sync_account_status'][0] in state['sync_account_status']
        assert new['source_path'] == str(other) and new['relative_path'] == arrived.name, new
        assert new['account_scope'] != old['account_scope']
        assert new['asset_id'] == hashlib.sha256(arrived.read_bytes()).hexdigest()
        assert first.uploads == [prior.read_bytes()] and second.uploads == [arrived.read_bytes()]
        return state

    first_pid = app.pid
    prior = media / 'already-saved.jpg'
    ui.wait(ui.worker_pid, 'watching the initially displayed folder')
    ui.control('1 uploaded', ('label',), prefix=True)
    ui.click('Stop watching')
    ui.control('Watching stopped', ('label',))
    assert ui.worker_pid() is None
    original = saved_state()
    row, = original['sync_entries']
    assert (row['source_path'], row['relative_path'], row['asset_id']) == (str(media), prior.name, hashlib.sha256(prior.read_bytes()).hexdigest())
    source, = invoke(exe, profile, 'describe')['sources']
    assert source['path'] == str(media)
    first_url = f'http://127.0.0.1:{first.server_port}/api'
    second_url = f'http://127.0.0.1:{second.server_port}/api'
    other = media.parent / 'other-media'
    other.mkdir()
    pending, arrived = media / 'pending-in-first.jpg', other / 'only-in-second.jpg'
    pending.write_bytes(b'new original in first folder')
    arrived.write_bytes(b'new original in second folder')
    draft = invoke(exe, profile, 'describe')
    first_revision = draft['revision']
    draft.update(serverUrl=second_url, apiKey=KEY, sources=[dict(source, path=str(other))])
    changed = invoke(exe, profile, 'save', draft)
    assert changed['revision'] != first_revision and changed['hasApiKey']
    config = profile / 'active/config.yaml'
    saved_yaml = config.read_bytes()
    assert changed['revision'] == hashlib.sha256(saved_yaml).hexdigest()
    shown(media, first_url)
    counts = request_counts()
    connections = [first.connections, second.connections]
    backups = backup_files()
    assert backups
    assert counts[1] == 0 and not second.uploads
    ui.click('Scan once')
    refused = expected == 'reload'
    result = {'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
              'protocol': os.environ['XDG_SESSION_TYPE'], 'firstProcess': first_pid,
              'displayedSource': str(media), 'externallySavedSource': str(other),
              'displayedApi': first_url, 'externallySavedApi': second_url,
              'displayedRevision': first_revision, 'externallySavedRevision': changed['revision'],
              'beforeStaleClick': {'requestCounts': counts, 'tcpConnections': connections, 'database': original,
                                   'backupFiles': backups}, 'expectation': expected}
    if refused:
        error = 'Saved settings changed before the scan could start. Reload the profile.'
        ui.control(error, ('label',))
        ui.control('Sync error', ('label',))
        ui.snapshot('staleManualScan')
        assert [first.connections, second.connections] == connections and backup_files() == backups
        assert request_counts() == counts and saved_state() == original
        assert first.uploads == [prior.read_bytes()] and not second.uploads
        shown(media, first_url)
        ui.click('Reload saved profile')
        ui.control('Profile opened', ('label',))
        shown(other, second_url)
        ui.control('Start watching', ('button',))
        assert not ui.worker_pid() and request_counts() == counts and saved_state() == original
        assert [first.connections, second.connections] == connections and backup_files() == backups
        result['refusal'] = {'message': error, 'tcpConnections': 0, 'requests': 0, 'transfers': 0,
                             'overviewShowedSyncError': True,
                             'rowsClocksAndBackupFilesUnchanged': True,
                             'explicitReloadOpenedSecondFolderWithoutStartingAWatcher': True}
        ui.click('Scan once')
    ui.wait(lambda: second.uploads == [arrived.read_bytes()], 'only the second account received its new original')
    ui.control('1 uploaded', ('label',), prefix=True)
    if refused:
        ui.control('Inactive', ('label',))
    ui.wait(lambda: not ui.worker_pid((b'scan',)), 'manual scan completion')
    transferred = require_transferred()
    assert request_counts()[0] == counts[0] and config.read_bytes() == saved_yaml
    if not refused:
        shown(media, first_url)
    ui.snapshot('manualScanCompleted')
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    before_restart = request_counts()
    app = ui.relaunch()
    assert app.pid != first_pid
    ui.wait(ui.worker_pid, 'monitoring the saved second folder on restart')
    ui.control('0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed', ('label',))
    shown(other, second_url)
    ui.click('Quit')
    assert app.wait(timeout=12) == 0
    assert require_transferred() == transferred and config.read_bytes() == saved_yaml
    assert pending.read_bytes() == b'new original in first folder' and request_counts()[0] == counts[0]
    assert request_counts()[1] > before_restart[1], 'The restarted desktop did not reach the second server'
    result.update(restartedProcess=app.pid, finalDatabase=transferred, beforeRestartRequestCounts=before_restart,
                  finalRequestCounts=request_counts(), finalTcpConnections=[first.connections, second.connections],
                  postedOriginalNames=[[prior.name], [arrived.name]], pendingInFirstFolder=pending.name,
                  firstApiRequests=first.requests, secondApiRequests=second.requests, unchangedOnRestart=1,
                  sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (exe, exe.with_name('immich-folder-watch-worker'))})
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
