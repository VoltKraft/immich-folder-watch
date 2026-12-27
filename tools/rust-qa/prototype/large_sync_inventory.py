"""Reopen a named album mirror with one eligible JPEG after 100,000 excluded files."""
import argparse
import base64
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

# The Windows guest executes its read-only observer DVD with isolated Python.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_flow


COUNT = 100_000
# Two independently decodable, solid gray 3 x 3 JPEGs.
LOCAL = base64.b64decode(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYW'
    'ICwgIyYnKSopGR8tMC0oMCUoKSj/wAALCAADAAMBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACP/EABQQAQAAAAAAAAAA'
    'AAAAAAAAAAD/2gAIAQEAAD8AP7//2Q==')
REMOTE = base64.b64decode(
    '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYW'
    'ICwgIyYnKSopGR8tMC0oMCUoKSj/wAALCAADAAMBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAAB//EABQQAQAAAAAAAAAA'
    'AAAAAAAAAAD/2gAIAQEAAD8AVX//2Q==')


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Peer(sync_flow.Peer):
    def do_DELETE(self):
        self.server.delete_attempts.append(self.path)
        super().do_DELETE()

    def reply(self, code, value):
        if self.path == '/api/search/metadata' and code == 503:
            self.server.failed_pages += 1
        return super().reply(code, value)


@contextmanager
def receiver(handler=Peer):
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as peer:
        peer.albums = {sync_flow.COLLECTION: 'Summer'}
        peer.assets = {}
        peer.creates, peer.renames, peer.removals, peer.originals = [], [], [], []
        peer.uploads, peer.trash, peer.details, peer.delete_attempts = [], [], [], []
        peer.broken, peer.failed_pages = False, 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


class Session:
    def __init__(self, worker, profile, media, peer):
        self.profile = profile
        self.argv = [str(worker), '--profile', str(profile)]
        self.env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        self.env['NO_PROXY'] = '127.0.0.1'
        _, draft = self.call('describe')
        source = dict(path=str(media), mode='sync', albumName='Summer', extensions=['.jpg'])
        saved = self.call('save', dict(draft, sources=[source], allowInsecureHttp=True,
                          serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=sync_flow.KEY,
                          batchIntervalSeconds=1))[1]
        assert saved['sources'][0]['mode'] == 'sync'

    def call(self, operation, payload=None):
        proc = subprocess.run([*self.argv, operation], input=json.dumps(payload) if payload else None,
                              capture_output=True, text=True, env=self.env, timeout=180)
        assert sync_flow.KEY not in proc.stdout + proc.stderr
        if proc.returncode and not (operation == 'scan' and proc.stdout):
            raise AssertionError((operation, proc.returncode, proc.stderr))
        return proc.returncode, json.loads(proc.stdout)


def state(database):
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT relative_path, asset_id, direction, status, rowid, last_synchronized_at_utc '
                          'FROM sync_entries ORDER BY relative_path').fetchall()
        clocks = [row[0] for row in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
    return rows, clocks


def published(peer):
    peer.assets['remote-id'] = dict(name='remote.jpg', bytes=REMOTE, album=sync_flow.COLLECTION, trashed=False)


def checked_rows(database, expected):
    rows, clock = state(database)
    assert [r[:4] for r in rows] == expected and len(clock) == 1, (rows, clock)
    return rows, clock


def check_peer(peer):
    assert [r['album'] for r in peer.assets.values()] == [sync_flow.COLLECTION] * len(peer.assets)
    assert not peer.trash and not peer.delete_attempts and not peer.removals
    assert peer.assets['local-id']['bytes'] == LOCAL



def populate(media, excluded):
    media.mkdir()
    for i in range(excluded):
        (media/f'{i:05}.skip').touch(exist_ok=False)
    (media/'local.jpg').write_bytes(LOCAL)


def entry_count(media):
    with os.scandir(media) as names:
        return sum(1 for _ in names)


def deletion_guard(session, media, peer, database, established):
    from upload_new_stop import monitoring, stop, wait_report

    local, remote = media/'local.jpg', media/'remote.jpg'
    with monitoring(session.argv, session.env) as (watcher, reports):
        wait_report(reports, lambda r: not r['failed'] and r['unchanged'] == 2, 180)
        local.unlink()
        refused = wait_report(reports, lambda r: 'directory enumeration limit reached' in str(r['errors']), 180)
        assert not peer.delete_attempts and not peer.assets['local-id']['trashed'] and state(database) == established
        assert not local.exists() and remote.read_bytes() == REMOTE

        # A published download can leave an internal staging directory in
        # this same root. Count actual entries, including that directory.
        before = entry_count(media)
        assert before > COUNT
        for i in range(before - COUNT + 1):
            (media/f'{i:05}.skip').unlink()
        remaining = entry_count(media)
        assert remaining == COUNT - 1
        recovered = wait_report(reports, lambda r: peer.trash == ['local-id'] and not r['failed'], 180)
        assert stop(watcher) == 0
    rows, clock = state(database)
    assert rows[0][:5] == ('local.jpg', 'local-id', 0, 1, established[0][0][4])
    assert rows[1] == established[0][1] and clock == established[1]
    assert peer.delete_attempts == ['/api/assets'] and peer.trash == ['local-id'] and not peer.removals
    assert not local.exists() and remote.read_bytes() == REMOTE and not peer.assets['remote-id']['trashed']
    return dict(refused=refused, actualEntriesAtRefusal=before, remainingEntries=remaining, recovered=recovered,
                mappings=rows, trash=list(peer.trash), watcherPid=watcher.pid)


def trial(worker, home, previous, sdk, package):
    media = home/'mirror'
    populate(media, COUNT-1)
    local = media/'local.jpg'
    local_id = local.stat().st_ino
    assert entry_count(media) == COUNT
    expected = [('local.jpg', 'local-id', 0, 0)]
    with receiver() as peer:
        control = Session(worker, home/'boundary-profile', media, peer)
        code, control_scan = control.call('scan')
        assert code == 0 and control_scan['uploaded'] == 1 and not control_scan['failed'], control_scan
        assert peer.uploads == [LOCAL]
        checked_rows(control.profile/'active/sync-state.db', expected)
        check_peer(peer)

    (media/f'{COUNT-1:05}.skip').touch(exist_ok=False)
    assert entry_count(media) == COUNT+1
    with receiver() as peer:
        active = Session(worker, home/'large-profile', media, peer)
        database = active.profile/'active/sync-state.db'
        code, first = active.call('scan')
        report = dict(controlEntries=COUNT, controlScan=control_scan, initialEntries=COUNT+1, firstScan=first)
        if previous:
            assert code and first['failed'] and 'directory enumeration limit reached' in str(first['errors']), first
            assert not peer.uploads and not state(database)[0] and not peer.delete_attempts
        else:
            assert code == 0 and first['uploaded'] == 1 and first['failed'] == 0, first
            assert peer.uploads == [LOCAL]
            checked_rows(database, expected)
            published(peer)
            code, incoming = active.call('scan')
            remote = media/'remote.jpg'
            assert code == 0 and incoming['downloaded'] == 1 and incoming['failed'] == 0, incoming
            assert remote.read_bytes() == REMOTE and peer.originals == ['remote-id'] and peer.uploads == [LOCAL]
            expected = [*expected, ('remote.jpg', 'remote-id', 1, 0)]
            established = checked_rows(database, expected)
            remote_id = remote.stat().st_ino

            # Withhold the album's last inventory page while its original is absent
            # from the advertised page. A partial reply cannot authorize any removal.
            peer.broken = True
            code, incomplete = active.call('scan')
            assert code and incomplete['failed'] and peer.failed_pages > 0, incomplete
            assert remote.read_bytes() == REMOTE and state(database) == established
            peer.broken = False
            code, reopened = active.call('scan')
            assert code == 0 and reopened['uploaded'] == reopened['downloaded'] == reopened['failed'] == 0, reopened
            assert reopened['unchanged'] == 2 and state(database) == established
            assert (local.stat().st_ino, remote.stat().st_ino) == (local_id, remote_id)
            assert local.read_bytes() == LOCAL and remote.read_bytes() == REMOTE
            assert peer.originals == ['remote-id'] and peer.uploads == [LOCAL]
            check_peer(peer)
            report.update(download=incoming, incomplete=incomplete, reopened=reopened, mappings=established[0],
                          clock=established[1][0], uploadSha256=sha(LOCAL), downloadSha256=sha(REMOTE),
                          localFileIds=[local_id, remote_id], originals=list(peer.originals), deletes=list(peer.delete_attempts))
            report['localDeletion'] = deletion_guard(active, media, peer, database, established)

    if sdk:
        shipping_media = home/'shipping-mirror'
        populate(shipping_media, COUNT)
        assert entry_count(shipping_media) == COUNT+1
        report['shipping'] = shipping(worker, home, shipping_media, sdk, package)
    return report


def shipping(worker, home, media, sdk, package):
    from overlapping_uploads import Peer as UploadPeer, compile_oracle

    class SignedPeer(Peer):
        body = UploadPeer.body  # HttpClient can stream chunked multipart bodies.

    command, assemblies = compile_oracle(sdk, package, home/'shipping-reader')
    with receiver(SignedPeer) as peer:
        session = Session(worker, home/'shipping-settings', media, peer)
        config = session.profile/'active/config.yaml'
        database = home/'shipping.db'
        published(peer)
        with tempfile.TemporaryFile() as logs, subprocess.Popen([*command, config, database], env=session.env,
                stdin=subprocess.PIPE, stdout=logs, stderr=logs, text=True) as proc:
            try:
                end = time.monotonic() + 180
                while time.monotonic() < end and proc.poll() is None:
                    if database.exists() and peer.uploads == [LOCAL] and peer.originals == ['remote-id']:
                        rows, clocks = state(database)
                        if len(rows) == 2 and len(clocks) == 1 and peer.assets['local-id']['album'] == sync_flow.COLLECTION:
                            break
                    time.sleep(0.1)
                else:
                    logs.seek(0)
                    raise AssertionError(('Shipping transfers did not finish', proc.poll(), logs.read()[-2000:],
                                          len(peer.uploads), peer.originals))
                proc.communicate('stop\n', timeout=30)
                assert proc.returncode == 0
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        rows, clocks = checked_rows(database, [('local.jpg', 'local-id', 0, 0), ('remote.jpg', 'remote-id', 1, 0)])
        check_peer(peer)
        assert (media/'remote.jpg').read_bytes() == REMOTE and (media/'local.jpg').read_bytes() == LOCAL
        return dict(assemblies=assemblies, mappings=rows, clock=clocks[0], uploads=[sha(b) for b in peer.uploads],
                    originals=list(peer.originals), deletes=list(peer.delete_attempts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='require the former Rust refusal above 100,000 entries')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('pass the SDK and signed package together')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp:
        result = trial(worker, Path(tmp).resolve(), args.previous,
                       args.sdk and args.sdk.resolve(strict=True), args.signed_package and args.signed_package.resolve(strict=True))
    result.update(previous=args.previous, workerSha256=sha(worker.read_bytes()),
                  sourceRevision=worker.with_name('REVISION.txt').read_text().strip())
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
