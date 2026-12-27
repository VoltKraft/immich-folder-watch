"""Compare content-coded Immich album inventories, cold downloads and incomplete inventories."""
import argparse
import base64
from contextlib import closing
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tarfile
import tempfile
import threading
import zipfile
import zlib

from download_order import KEY, Session

ALBUMS = [{'id': 'one', 'albumName': 'One'}]
ASSETS = [('first', 'remote.jpg', b'first synthetic original'), ('next', 'restart.jpg', b'original added at restart')]
CODINGS = ('gzip', 'deflate', 'br')
WORKER = 'immich-folder-watch-worker' + ('.exe' if os.name == 'nt' else '')


def payload(name):
    if name == 'albums':
        value = ALBUMS
    else:
        rows = [{'id': key, 'originalFileName': path, 'fileCreatedAt': '2025-01-02T03:04:05Z',
                 'fileModifiedAt': '2025-01-02T03:04:05Z'} for key, path, _ in ASSETS[:int(name)]]
        value = {'assets': {'items': rows, 'nextPage': None}}
    return json.dumps(value, separators=(',', ':')).encode('ascii')


# Fixed Brotli responses from the reference encoder, including an empty inventory.
# This lets the same standard-library fixture run from the x64 Windows guest DVD.
BROTLI = {
    'albums': 'iw+AW3siaWQiOiJvbmUiLCJhbGJ1bU5hbWUiOiJPbmUifV0D',
    '0': 'CxOAeyJhc3NldHMiOnsiaXRlbXMiOltdLCJuZXh0UGFnZSI6bnVsbH19Aw==',
    '1': 'G6MAAMTKuZRfXcJzRVdXBYD/LhM3OGAPsOYhWWTFgZ4HN1kiRCzeGZkGA7gCMTwzeoByhnUAwU8IQOR4PcbZdBC+8bz/4wEICUhDrME3tv9x8P4gLN8rKqqoaKmik2KQYmalw8k9rNMq81JAM4AhUMqEnAM=',
    '2': 'GyEBAMTKuZRfXcJzRVdXBYD/LhMdHrAXWCsNkkTCEAMqPqBfb5jiOCk2OYUyEJcghmdGD1DOsA4g+B0CKIp4PcbeVBC+8bz/4wEICNiGWINvbP/j4P1BGL6nqKiioqWKTopBipmFDif3sE6rGRcqIEQtZVD/CUohObUCoB0X4Rw=',
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(name, coding):
    data = payload(name)
    if coding == 'gzip':
        return gzip.compress(data, mtime=0)
    if coding == 'deflate':
        return zlib.compress(data)
    if coding == 'br':
        return base64.b64decode(BROTLI[name], validate=True)
    assert coding == 'identity'
    return data


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, body, *, status=200, coding='identity', kind='json'):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json' if kind == 'json' else 'application/octet-stream')
        if coding != 'identity':
            self.send_header('Content-Encoding', coding)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def metadata(self, name):
        peer = self.server
        accepted = self.headers.get('Accept-Encoding')
        coding = peer.coding
        if peer.mode == 'negotiated':
            # This server chooses identity unless the client advertises the coding.
            entries = {item.strip().lower() for item in (accepted or '').split(',')}
            if coding not in entries and '*' not in entries:
                coding = 'identity'
        data = encode(name, coding)
        if self.path == '/api/search/metadata' and peer.damage:
            # Keep the HTTP framing complete, damage only the encoded stream.
            if peer.damage == 'truncated':
                data = data[:-1]
            else:
                data = b'\xff\xff\xff\xff' + data
        peer.responses.append(dict(path=self.path, payload=name, accepted=accepted, coding=coding,
                                   damage=peer.damage if name != 'albums' else None, wireSha256=digest(data)))
        self.reply(data, coding=coding)

    def do_GET(self):
        peer = self.server
        if self.headers.get('x-api-key') != KEY:
            return self.reply(b'{}', status=401)
        if self.path in ('/api/server/ping', '/api/server-info/ping', '/api/server-info'):
            return self.reply(b'{"res":"pong"}')
        if self.path == '/api/albums':
            return self.metadata('albums')
        for key, _, content in ASSETS:
            if self.path == f'/api/assets/{key}/original':
                peer.originals.append(key)
                peer.original_requests.append(dict(asset=key, accepted=self.headers.get('Accept-Encoding'),
                                                   coding='identity', sha256=digest(content)))
                return self.reply(content, kind='original')
            if self.path == f'/api/assets/{key}':
                peer.details.append(key)
                return self.reply(json.dumps({'id': key, 'isTrashed': peer.trashed}).encode())
        self.reply(b'{}', status=404)

    def do_POST(self):
        if self.path != '/api/search/metadata':
            return self.unexpected_mutation()
        if self.headers.get('x-api-key') != KEY:
            return self.reply(b'{}', status=401)
        query = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert query['page'] == 1 and query['albumIds'] == ['one'], query
        self.metadata(str(self.server.count))

    def unexpected_mutation(self):
        self.server.mutations.append([self.command, self.path])
        self.reply(b'{}', status=409)

    do_PUT = do_PATCH = do_DELETE = unexpected_mutation


def open_worker(path, directory):
    """Use the actual native worker, or verify its manifest before extracting it from a package."""
    path = path.resolve(strict=True)
    if path.name == WORKER or (not path.name.endswith(('.zip', '.tar.gz')) and os.access(path, os.X_OK)):
        return path, {'workerSha256': digest(path.read_bytes())}
    target = 'windows-x64' if os.name == 'nt' else 'linux-x64'
    prefix = 'immich-folder-watch-' + target + '/'
    if os.name == 'nt':
        with zipfile.ZipFile(path) as archive:
            data, manifest, revision = [archive.read(prefix+n) for n in (WORKER, 'SHA256SUMS', 'REVISION.txt')]
    else:
        with tarfile.open(path, 'r:gz') as archive:
            data, manifest, revision = [archive.extractfile(prefix+n).read() for n in (WORKER, 'SHA256SUMS', 'REVISION.txt')]
    expected = [line.split('  ')[0] for line in manifest.decode().splitlines() if line.endswith('  '+WORKER)]
    assert expected == [digest(data)]
    worker = directory/WORKER
    worker.write_bytes(data)
    worker.chmod(0o700)
    return worker, {'workerSha256': expected[0], 'archiveSha256': digest(path.read_bytes()),
                    'revision': revision.decode('ascii').strip()}


def snapshot(media, database):
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT rowid, relative_path, asset_id, direction, status, last_synchronized_at_utc '
                          'FROM sync_entries ORDER BY rowid').fetchall()
    files = {path.name: {'sha256': digest(path.read_bytes()), 'fileId': str(path.stat().st_ino),
                         'mtimeNs': str(path.stat().st_mtime_ns)} for path in media.iterdir() if path.is_file()}
    return {'rows': rows, 'files': files}


def expected_files(state, n):
    assert [(r[1], r[2], r[3], r[4]) for r in state['rows']] == [(name, key, 1, 0) for key, name, _ in ASSETS[:n]], state
    assert {name: info['sha256'] for name, info in state['files'].items()} == {name: digest(b) for _, name, b in ASSETS[:n]}


def signed_host(sdk, package, output):
    # Use the actual AppHost's configured HttpClient. The overlap reference supplies another handler.
    assemblies = {'immich-folder-watch.dll': '026341cb1d2d8eb8aa8d3a64ba5107c3315397950ee37f4b497f11ad7c48aa59',
                  'ImmichFolderWatch.Core.dll': '22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03',
                  'ImmichFolderWatch.Immich.dll': '86230005a8a22b6c344fb596f4e98713635678cb1b584610ae371a03afe77c08'}
    assert all(digest((package/name).read_bytes()) == sha for name, sha in assemblies.items())
    output.mkdir()
    for item in package.iterdir():
        (output/item.name).symlink_to(item)
    refs = list((sdk/'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
    refs.extend(package/(name+'.dll') for name in ('immich-folder-watch', 'ImmichFolderWatch.Core',
                'ImmichFolderWatch.App.Shared', 'Microsoft.Extensions.Logging.Abstractions',
                'Microsoft.Extensions.Hosting.Abstractions', 'Microsoft.Extensions.Configuration.Abstractions'))
    dll = output/'AppHostProbe.dll'
    subprocess.run([sdk/'dotnet', sdk/'sdk/10.0.401/Roslyn/bincore/csc.dll', '-nologo','-nostdlib','-target:exe',
                    '-out:'+str(dll), *['-reference:'+str(p) for p in refs],
                    Path(__file__).with_name('dotnet')/'EncodedInventoryReference.cs'], check=True)
    return [sdk/'dotnet','exec','--runtimeconfig', output/'immich-folder-watch.runtimeconfig.json',
            '--depsfile',output/'immich-folder-watch.deps.json',dll], assemblies


def start_shipping(command, home, wanted):
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home/'config'), XDG_STATE_HOME=str(home/'state'),
               XDG_DATA_HOME=str(home/'data'), XDG_CACHE_HOME=str(home/'cache'), NO_PROXY='127.0.0.1',
               DOTNET_CLI_HOME=str(home), DOTNET_CLI_TELEMETRY_OPTOUT='1')
    run = subprocess.run([*command, home/'profile/active/config.yaml', home/'media'/wanted], cwd=home,
                         env=env, capture_output=True, timeout=50)
    assert run.returncode == 0, (run.returncode, run.stderr[-2000:])


def prepare(worker, home, peer, coding, mode):
    media = home/'media'
    session = Session(worker, home, peer, [media], selection=('One',))
    peer.coding, peer.mode, peer.count, peer.damage, peer.trashed = coding, mode, 1, None, False
    peer.responses, peer.mutations, peer.original_requests = [], [], []
    return session, media


def transfers(worker, home, peer, coding, mode, old, shipping=None):
    session, media = prepare(worker, home, peer, coding, mode)
    db = home/('config/immich-folder-watch/sync-state.db' if shipping else 'profile/active/sync-state.db')
    fails = old and coding != 'identity' and mode == 'static' and not shipping
    if shipping:
        start_shipping(shipping, home, ASSETS[0][1])
    else:
        report = session.call('scan', ok=not fails)[-1]
        if fails:
            assert report['failed'] and report['downloaded'] == 0 and not peer.originals
            expected_files(snapshot(media, db), 0)
            assert peer.responses and all(r['coding'] == coding for r in peer.responses)
            assert all(not r['accepted'] for r in peer.responses)
            return {'failure': report, 'replies': peer.responses, 'originals': peer.originals}
        assert report['downloaded'] == 1 and not report['failed']
    first = snapshot(media, db)
    expected_files(first, 1)
    assert peer.originals == [ASSETS[0][0]]
    # The second photo proves the restarted process observed a complete, newer inventory.
    peer.count = 2
    if shipping:
        start_shipping(shipping, home, ASSETS[1][1])
    else:
        reopened = session.call('scan')[-1]
        assert reopened['downloaded'] == 1 and not reopened['failed']
    after = snapshot(media, db)
    expected_files(after, 2)
    assert after['files'][ASSETS[0][1]] == first['files'][ASSETS[0][1]] and after['rows'][0] == first['rows'][0]
    if not shipping:
        repeated = session.call('scan')[-1]
        assert not any(repeated[k] for k in ('downloaded','uploaded','failed','pending'))
        assert snapshot(media, db) == after
    assert peer.originals == [k for k, _, _ in ASSETS] and not peer.mutations
    assert {r['path'] for r in peer.responses} == {'/api/albums','/api/search/metadata'}
    expected_coding = 'identity' if mode == 'negotiated' and old and not shipping else coding
    assert all(r['coding'] == expected_coding for r in peer.responses)
    for r in peer.responses:
        supported = {item.strip().lower() for item in (r['accepted'] or '').split(',')}
        if not old or shipping:
            assert set(CODINGS) <= supported, r
        else:
            assert not r['accepted'], r
    if not shipping and not old:
        assert all(r['accepted'] == 'identity' for r in peer.original_requests)
    return {'replies': peer.responses, 'originals': peer.originals, 'originalRequests': peer.original_requests,
            'first': first, 'afterRestart': after}


def invalid_inventory(worker, home, peer, coding):
    session, media = prepare(worker, home, peer, 'identity', 'static')
    assert session.call('scan')[-1]['downloaded'] == 1
    db = home/'profile/active/sync-state.db'
    before = snapshot(media, db)
    expected_files(before, 1)
    peer.count, peer.trashed = 0, True
    outcomes = {}
    for fault in ('truncated','corrupt'):
        # Only the search inventory is malformed. The same complete inventory below really removes the photo.
        peer.damage, peer.coding = fault, coding
        peer.responses.clear()
        report = session.call('scan', ok=False)[-1]
        assert report['failed'] and not report['downloaded'] and not report['uploaded'] and not peer.mutations
        retained = snapshot(media, db)
        assert retained == before
        responses = [r for r in peer.responses if r['path']=='/api/search/metadata']
        assert responses and all(r['payload']=='0' and r['coding']==coding and r['damage']==fault for r in responses)
        outcomes[fault] = {'report': report, 'replies': responses, 'retained': retained}
    peer.damage = None
    peer.responses.clear()
    final = session.call('scan')[-1]
    after = snapshot(media, db)
    assert final['failed'] == 0 and not after['files'] and not peer.mutations
    assert len(after['rows']) == 1 and after['rows'][0][:5] == (*before['rows'][0][:4], 1)
    assert ASSETS[0][0] in peer.details
    assert any(r['payload']=='0' and r['coding']==coding for r in peer.responses)
    outcomes['completeEmptyInventory'] = dict(report=final, after=after, replies=peer.responses,
                                             details=peer.details)
    return dict(before=before, cases=outcomes)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path, help='local native worker, Ubuntu x64 TAR or Windows x64 ZIP')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--old', action='store_true', help='expect the previous package to refuse encoded inventories')
    parser.add_argument('--sdk', type=Path, help='.NET 10.0.401 Linux SDK for the signed shipping comparison')
    parser.add_argument('--signed-package', type=Path, help='extracted signed .NET Linux 3.0.4 application')
    args = parser.parse_args(argv)
    if bool(args.sdk) != bool(args.signed_package) or args.sdk and os.name == 'nt':
        parser.error('Supply both --sdk and --signed-package for the Linux AppHost comparison')
    if args.output.exists():
        parser.error('Choose a new report path')
    with tempfile.TemporaryDirectory(prefix='ifw-encoding-') as tmp, ThreadingHTTPServer(('127.0.0.1',0),Peer) as peer:
        root = Path(tmp).resolve()
        worker, binding = open_worker(args.worker, root)
        result = dict(package=binding, old=args.old, rust={}, incomplete={}, signed={})
        command = None
        if args.sdk:
            command, result['assemblies'] = signed_host(args.sdk.resolve(), args.signed_package.resolve(), root/'signed-app')
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            for coding in ('identity', *CODINGS):
                for mode in ('static',) if coding == 'identity' else ('negotiated', 'static'):
                    case = f'{coding}-{mode}'
                    result['rust'][case] = transfers(worker, root/('rust-'+case), peer, coding, mode, args.old)
                    if command:
                        result['signed'][case] = transfers(worker, root/('signed-'+case), peer, coding, mode, False, command)
                # The identity control also exercises cleanup on the old package.
                if coding == 'identity' or not args.old:
                    result['incomplete'][coding] = invalid_inventory(worker, root/('invalid-'+coding), peer, coding)
        finally:
            peer.shutdown()
            thread.join()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write('\n')
    print(args.output, digest(args.output.read_bytes()))


if __name__ == '__main__':
    main()
