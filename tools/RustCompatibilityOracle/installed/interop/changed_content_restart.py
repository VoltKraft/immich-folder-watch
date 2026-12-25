"""Record equal-length offline edits against the original installed worker and its existing SQLite database."""

from collections import defaultdict
from contextlib import closing, ExitStack
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default
import hashlib
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import select
import sqlite3
import struct
import subprocess
import threading
import zlib

from shipping_upload import TEST_KEY, UploadPeer, rows


def require(condition, message):
    if not condition:
        raise ValueError(message)


def png(rgb):
    def chunk(name, data):
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))

    header = struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(bytes([0, *rgb]), 0))
            + chunk(b'IEND', b''))


EDITED = 'edited.png'
CONTROL = 'control.png'
INITIAL_NS = 1706933106000000000
ORIGINAL = {EDITED: (png((21, 82, 45)), '85a783ae-f459-41e9-ad2a-9f1fdc123742', INITIAL_NS),
            CONTROL: (png((12, 24, 96)), '8bfca50a-44e9-40e7-b427-b8d0181dabbb', INITIAL_NS)}
RESTARTED = {**ORIGINAL, EDITED: (png((99, 42, 18)), '07902e81-208e-4989-ac89-f3a61debaef2', INITIAL_NS + 60_000_000_000)}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def legacy_id(path, content, ns):
    ticks = 621355968000000000 + ns // 100
    return digest(f'{path}|{len(content)}|{ticks}|{digest(content).upper()}'.encode())


def fields(content_type, body):
    message = BytesParser(policy=default).parsebytes(b'Content-Type: ' + content_type.encode('ascii') + b'\r\n\r\n' + body)
    result = {}
    for part in message.iter_parts():
        name = part.get_param('name', header='Content-Disposition')
        require(name and name not in result, 'Missing or duplicate multipart field')
        result[name] = part.get_payload(decode=True)
    return result


class LegacyPeer(UploadPeer):
    def reply(self, status, content):
        # The stock worker first attempts a modern upload, then rewinds the file on a legacy challenge.
        if status == 201:
            post = self.post_record
            parts = fields(post['contentType'], (self.server.output / post['bodyFile']).read_bytes())
            if 'deviceAssetId' not in parts:
                status, content = 422, {'message': ['deviceAssetId must be a string', 'deviceId must be a string']}
        super().reply(status, content)


def verify_posts(posts, phase, fixtures, media, out):
    uploads = defaultdict(list)
    for post in posts:
        if post['phase'] != phase:
            continue
        body = (out / post['bodyFile']).read_bytes()
        require(len(body) == post['declaredBytes'] == post['bytesRead'] and digest(body) == post['bodySha256'],
                'Raw multipart body is incomplete')
        if post['kind'] == 'permission-probe' and post['status'] == 400:
            continue
        require(post['kind'] == 'matched-image' and post['filename'] in fixtures, 'Unexpected asset request')
        name = post['filename']
        data, _, ns = fixtures[name]
        parts = fields(post['contentType'], body)
        require(parts['assetData'] == data and parts['filename'].decode() == name, 'Incorrect media payload or filename')
        require(datetime.fromisoformat(parts['fileModifiedAt'].decode()) == datetime.fromtimestamp(ns // 10**9, timezone.utc),
                'Multipart modification time differs')
        pair = (parts.get('deviceAssetId'), parts.get('deviceId'))
        expected = legacy_id(media / name, data, ns).encode()
        require((post['status'], pair) in [(422, (None, None)), (201, (expected, b'immich-folder-watch'))],
                'Unexpected change to the normal or legacy multipart request')
        uploads[name].append(post['status'])
    expected_names = set(fixtures) if phase == 'original' else {EDITED}
    require(set(uploads) == expected_names and all(pair == [422, 201] for pair in uploads.values()),
            'Expected exactly one successful legacy retry per changed file')


def snapshot(database, output):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as source, closing(sqlite3.connect(output)) as dest:
        source.backup(dest)
        require(dest.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',) and
                dest.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'Failed to retain standalone SQLite state')
        dest.row_factory = sqlite3.Row
        entries = [dict(row) for row in dest.execute('SELECT rowid,* FROM sync_entries ORDER BY relative_path')]
        histories = list(dest.execute('SELECT * FROM sync_account_status'))
    require(len(entries) == 2 and len(histories) == 1 and
            all(e['account_scope'] == histories[0]['account_scope'] for e in entries), 'Unexpected durable identity set')
    return {r['relative_path']: r for r in entries}, histories[0]['last_successful_sync_utc']


def verify_snapshots(first, second):
    for launch, fixtures in ((first, ORIGINAL), (second, RESTARTED)):
        entries = launch['entries']
        require(entries.keys() == fixtures.keys(), 'Unexpected files in the post-Quit database')
        for name, (data, asset_id, ns) in fixtures.items():
            row = entries[name]
            seconds, fraction = divmod(ns, 10**9)
            prefix = datetime.fromtimestamp(seconds, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
            expected_mtime = f'{prefix}.{fraction // 100:07d}+00:00'
            require(row['last_write_time_utc'] == expected_mtime, f'Wrong post-Quit modification time for {name}')
            require((row['asset_id'], row['file_size'], row['direction'], row['status']) == (asset_id, len(data), 0, 0),
                    f'Wrong post-Quit upload mapping for {name}')
    before, after = first['entries'][EDITED], second['entries'][EDITED]
    keys = ('rowid', 'account_scope', 'source_key', 'relative_path_key', 'source_path', 'relative_path')
    require(all(before[key] == after[key] for key in keys), 'The edited file changed its durable identity')
    require(before['last_synchronized_at_utc'] < after['last_synchronized_at_utc'] <= second['lastSync']
            and before['last_synchronized_at_utc'] <= first['lastSync'] < second['lastSync'],
            'The edit did not advance both the file and account synchronization history')
    require(first['entries'][CONTROL] == second['entries'][CONTROL], 'The unchanged file mapping was altered')


def phase_files(phase, fixtures, media, out):
    observed = {}
    for name, (data, asset, ns) in fixtures.items():
        file = media / name
        if phase == 'original' or name == EDITED:
            file.write_bytes(data)
            os.utime(file, ns=(ns, ns))
            (out / (name if name == CONTROL else f'{phase}-{name}')).write_bytes(data)
        stat = file.stat()
        require(file.read_bytes() == data and stat.st_mtime_ns == ns, 'Synthetic media fingerprint differs')
        observed[name] = dict(size=len(data), mtimeNs=ns, inode=stat.st_ino, assetId=asset, sha256=digest(data))
    return observed


def completed_scan(process, log, scan, database, expected):
    from session import check_alive

    check_alive(process, log)
    if scan not in log.read_text() or sorted(rows(database)) != sorted(expected):
        return False
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        history = db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchone()
        last_entry, = db.execute('SELECT MAX(last_synchronized_at_utc) FROM sync_entries').fetchone()
    return history and history[0] >= last_entry


def launch(phase, display, inputs, report, out, media, database, fixtures):
    from observe import quit_footer, window, witness
    from run import APP
    from session import check_alive, checked_start, wait_for

    log = out / f'{phase}.log'
    expected = [(str(media), name, asset, len(data), 0, 0) for name, (data, asset, _) in fixtures.items()]
    count = len(fixtures) if phase == 'original' else 1
    scan = f'Persistent reconciliation for uploadAll queued {count} changed file(s) from {media}.'
    with ExitStack() as trial:
        process = checked_start(trial, ['flatpak', 'run', '--user', '--branch=master', APP], log)
        xid = wait_for(lambda: check_alive(process, log) or display.visible(), 20, 'The signed GUI did not start')
        app = witness(process, window(display, xid), inputs, report, out, phase)
        descriptor = os.pidfd_open(app['gui']['pid'])
        trial.callback(os.close, descriptor)
        lifetime = select.poll()
        lifetime.register(descriptor, select.POLLIN)
        wait_for(lambda: completed_scan(process, log, scan, database, expected), 30,
                 'The expected durable shipping rows or completed reconciliation did not appear')
        app['reconciliation'] = scan
        read_offset = log.stat().st_size
        app['quitAt'] = quit_footer(display, xid)
        app['exit'] = process.wait(timeout=15)
        app['originalExited'] = bool(lifetime.poll(1000))
        require(app['exit'] == 0 and app['originalExited'] and
                b'Folder watch worker received shutdown signal.' in log.read_bytes()[read_offset:],
                'Original installed worker did not acknowledge Quit and exit')
    app['instancesExited'] = wait_for(lambda: not subprocess.check_output(
        ['flatpak', 'ps', '--columns=application'], text=True, timeout=4).strip(), 5, 'A signed process survived Quit')
    entries, history = snapshot(database, out / f'{phase}.db')
    stat = database.stat()
    app.update(databaseIdentity=[stat.st_dev, stat.st_ino], entries=entries, lastSync=history)
    return app


def run(display, inputs, report, out):
    from run import APP

    profile = Path('/tmp/home/.var/app') / APP
    config = profile / 'config/immich-folder-watch/config.yaml'
    database = config.with_name('sync-state.db')
    media = profile / 'data/restart-media'
    require(out == Path('/qa') and Path.home() == Path('/tmp/home') and not config.exists() and not database.exists()
            and not Path('/proc/net/route').read_text().splitlines()[1:], 'A fresh private offline test profile is required')
    details = report['changedContentRestart'] = dict(media=str(media), launches={}, assetPosts=[], fixtures={})
    config.parent.mkdir(parents=True, exist_ok=True)
    media.mkdir(parents=True)
    with ExitStack() as stack:
        server = ThreadingHTTPServer(('127.0.0.1', 0), LegacyPeer)
        server.daemon_threads = False
        server.output, server.posts, server.post_lock = out, details['assetPosts'], threading.Lock()
        server.received, server.release = threading.Event(), threading.Event()
        server.release.set()
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        stack.callback(server.server_close)
        stack.callback(thread.join)
        stack.callback(server.shutdown)
        config.write_text(f'''immich:
  serverApiUrl: "http://127.0.0.1:{server.server_port}/api"
  apiKey: "{TEST_KEY}"
  allowInsecureHttp: true
watch:
  sources:
    - path: "{media}"
      syncMode: "uploadAll"
      deleteAfterUpload: false
      extensions: [".png"]
  batchIntervalSeconds: 1
logging:
  target: "journald"
''')
        (out / 'synthetic.yaml').write_bytes(config.read_bytes())
        for phase, fixtures in [('original', ORIGINAL), ('restarted', RESTARTED)]:
            server.phase, server.uploads = phase, []
            server.assets = {name: (data, asset) for name, (data, asset, _) in fixtures.items()}
            details['fixtures'][phase] = phase_files(phase, fixtures, media, out)
            details['launches'][phase] = launch(phase, display, inputs, report, out, media, database, fixtures)
            require(config.read_bytes() == (out / 'synthetic.yaml').read_bytes(), 'The installed profile configuration changed')
    for phase, fixtures in [('original', ORIGINAL), ('restarted', RESTARTED)]:
        verify_posts(details['assetPosts'], phase, fixtures, media, out)
    first, second = details['launches']['original'], details['launches']['restarted']
    require(first['instance'] != second['instance'] and first['gui']['pid'] != second['gui']['pid'] and
            first['databaseIdentity'] == second['databaseIdentity'] and first['directoryIdentity'] == second['directoryIdentity'],
            'Expected two fresh ordinary processes on the same original database and directories')
    verify_snapshots(first, second)
    original, restarted = details['fixtures']['original'], details['fixtures']['restarted']
    require(original[CONTROL] == restarted[CONTROL] and original[EDITED]['inode'] == restarted[EDITED]['inode']
            and original[EDITED]['size'] == restarted[EDITED]['size'] and original[EDITED]['sha256'] != restarted[EDITED]['sha256']
            and original[EDITED]['mtimeNs'] < restarted[EDITED]['mtimeNs'], 'Expected an equal-length, in-place edit of one file')
    details['passed'] = True
