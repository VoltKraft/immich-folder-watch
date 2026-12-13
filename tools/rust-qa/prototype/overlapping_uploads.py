"""Check which upload source owns a file visible in a parent and a child folder."""
import argparse
from collections import Counter
from contextlib import closing, contextmanager
from email import policy
from email.parser import BytesParser
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading
import time


KEY = 'synthetic-overlap-only'
FILES = ('root.jpg', 'Camera/both.jpg', 'Camera/parent-only.png')
ALBUMS = {'parent': 'Parent', 'child': 'Child'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, value):
        raw = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def body(self):
        if self.headers.get('Transfer-Encoding', '').lower() != 'chunked':
            return self.rfile.read(int(self.headers.get('Content-Length', 0)))
        # The signed .NET HttpClient sends chunked multipart data.
        blocks = []
        while True:
            length = int(self.rfile.readline().partition(b';')[0], 16)
            if length == 0:
                assert self.rfile.readline() == b'\r\n'
                return b''.join(blocks)
            blocks.append(self.rfile.read(length))
            assert self.rfile.read(2) == b'\r\n'

    def request(self):
        peer = self.server
        body = self.body()
        if self.headers.get('x-api-key') != KEY and self.path != '/api/server/ping':
            return self.reply(403, {})
        if self.command == 'POST' and self.path == '/api/assets':
            message = BytesParser(policy=policy.default).parsebytes(
                b'Content-Type: ' + self.headers['Content-Type'].encode() + b'\r\n\r\n' + body)
            parts = [p for p in message.iter_parts() if p.get_param('name', header='content-disposition') == 'assetData']
            if not parts and peer.desktop_checks:
                return self.reply(400, {})
            part, = parts
            name = part.get_filename()
            if name not in peer.originals or part.get_payload(decode=True) != peer.originals[name]:
                peer.unexpected.append('unrecognized original')
                return self.reply(422, {})
            duplicate = name in peer.assets
            peer.assets.add(name)
            peer.posts.append(name)
            return self.reply(201, {'id': 'id-' + name, 'status': 'duplicate' if duplicate else 'created'})
        if self.command == 'GET' and self.path == '/api/albums':
            return self.reply(200, [{'id': key, 'albumName': title} for key, title in ALBUMS.items()])
        if self.command == 'GET' and self.path.startswith('/api/assets/id-'):
            name, _, suffix = self.path[len('/api/assets/id-'):].partition('/')
            if name in peer.assets and not suffix:
                return self.reply(200, {'id': 'id-' + name, 'isTrashed': False})
            if name in peer.assets and suffix == 'original':
                data = peer.originals[name]
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
        if self.command == 'PUT' and self.path in ('/api/albums/parent/assets', '/api/albums/child/assets'):
            album = ALBUMS[self.path.split('/')[3]]
            asset, = json.loads(body)['ids']
            name = asset.removeprefix('id-')
            assert name in peer.assets and asset == 'id-' + name
            peer.puts.append((album, name))
            peer.membership.add((album, name))
            return self.reply(200, [{'id': asset, 'success': True}])
        if self.command == 'GET' and self.path == '/api/server/ping':
            return self.reply(200, {'res': 'pong'})
        if peer.desktop_checks:
            if 'not-a-valid-id' in self.path:
                return self.reply(400, {})
            if (self.command, self.path, body) in {
                ('POST', '/api/albums', b'{}'), ('POST', '/api/search/metadata', b'{"isNotInAlbum":true,"size":1}'),
                ('DELETE', '/api/assets', b'{"ids":["not-a-valid-id"],"force":false}'),
            }:
                return self.reply(400, {})
        peer.unexpected.append((self.command, self.path))
        return self.reply(404, {})

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = request


@contextmanager
def serving(desktop_checks=False, handler=Peer, *, tls=None):
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as peer:
        if tls is not None:
            peer.socket = tls.wrap_socket(peer.socket, server_side=True)
        peer.originals = {Path(name).name: hashlib.sha256(name.encode()).digest() for name in FILES}
        peer.desktop_checks = desktop_checks
        peer.assets, peer.membership = set(), set()
        peer.posts, peer.puts, peer.unexpected = [], [], []
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def prepare(root, peer, child_first):
    media = root / 'Pictures'
    child = media / 'Camera'
    child.mkdir(parents=True)
    for name in FILES:
        (media / name).write_bytes(peer.originals[Path(name).name])
    parent_source = dict(path=str(media), mode='uploadAll', albumName='Parent', extensions=['.jpg', '.png'], includeSubdirectories=True)
    if child_first and os.name == 'nt':
        alternate = root / 'pictures' / child.name
        assert alternate.samefile(child) and str(alternate) != str(child)
        child = alternate
    child_source = dict(path=str(child), mode='uploadAll', albumName='Child', extensions=['.jpg'], includeSubdirectories=False)
    return [child_source, parent_source] if child_first else [parent_source, child_source]


def rows(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        data = db.execute('SELECT source_path, relative_path, album_name, asset_id FROM sync_entries')
        return sorted((Path(src).name.lower(), Path(rel).as_posix(), album, asset) for src, rel, album, asset in data)


def expected_rows(child_first, old, restart):
    entries = [('pictures', 'Camera/parent-only.png', 'Parent', 'id-parent-only.png'), ('pictures', 'root.jpg', 'Parent', 'id-root.jpg')]
    parent = ('pictures', 'Camera/both.jpg', 'Parent', 'id-both.jpg')
    child = ('camera', 'both.jpg', 'Child', 'id-both.jpg')
    winner, other = (child, parent) if child_first else (parent, child)
    if old:
        entries.extend([parent, child])
    else:
        entries.append((winner[0], winner[1], other[2] if restart else winner[2], winner[3]))
    return sorted(entries)


def verify(peer, database, child_first, old, restart):
    observed = rows(database)
    expected = expected_rows(child_first, old, restart)
    assert observed == expected, (observed, expected)
    admitted = [Path(name).name for name in FILES] + (['both.jpg'] if old else [])
    assert Counter(peer.posts) == Counter([] if restart else admitted), peer.posts
    assignments = {(r[2], Path(r[1]).name) for r in expected_rows(child_first, old, False)}
    if restart and not old:
        alternate = ('Parent' if child_first else 'Child', 'both.jpg')
        assert alternate in peer.puts and all(name == 'both.jpg' for _, name in peer.puts), peer.puts
        assignments.add(alternate)
    elif restart:
        assert not peer.puts, peer.puts
    else:
        assert Counter(peer.puts) == Counter(assignments), peer.puts
    assert peer.membership == assignments and not peer.unexpected, (peer.membership, assignments, peer.unexpected)
    return {'postedOriginals': list(peer.posts), 'albumAssignments': list(peer.puts), 'membership': sorted(peer.membership), 'rows': observed}


def call(worker, profile, action, draft=None):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    proc = subprocess.run([worker, '--profile', profile, action], input=json.dumps(draft) if draft is not None else '',
                          text=True, encoding='utf-8', capture_output=True, env=env, timeout=40)
    assert not proc.returncode, (action, proc.stderr, proc.stdout)
    return json.loads(proc.stdout)


def run_shipping(command, config, db, private, expected, peer, restart):
    env = dict(os.environ, HOME=str(private), XDG_CONFIG_HOME=str(private / 'config'), XDG_DATA_HOME=str(private / 'data'))
    proc = subprocess.Popen([*command, config, db], env=env, stdin=subprocess.PIPE, text=True)
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                # The released worker reconciles both sources twice at startup. The
                # first PUT already exposes the final album briefly before the next pass.
                complete = not restart or len(peer.puts) >= 3
                if complete and db.exists() and rows(db) == expected:
                    break
            except sqlite3.OperationalError:
                pass  # The shipping worker is still opening its schema.
            assert proc.poll() is None, 'Shipping worker stopped during startup'
            time.sleep(.05)
        else:
            raise AssertionError('The signed worker did not commit the expected mappings')
        proc.communicate('stop\n', timeout=15)
        assert proc.returncode == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def trial(worker, root, child_first, old, oracle=None):
    profile = root / 'profile'
    with serving() as peer:
        sources = prepare(root, peer, child_first)
        call(worker, profile, 'save', dict(call(worker, profile, 'describe'), sources=sources, apiKey=KEY,
             serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True, batchIntervalSeconds=1, maxAttempts=1))
        config = profile / 'active/config.yaml'
        saved = config.read_bytes()
        db = root / 'shipping.db' if oracle else profile / 'active/sync-state.db'
        observations = []
        for restart in (False, True):
            peer.posts.clear()
            peer.puts.clear()
            if oracle:
                run_shipping(oracle, config, db, root, expected_rows(child_first, False, restart), peer, restart)
            else:
                report = call(worker, profile, 'scan')
                assert not report['failed'] and report['uploaded'] == len(peer.posts), report
            observations.append(verify(peer, db, child_first, old, restart))
        if child_first and os.name == 'nt':
            configured = call(worker, profile, 'describe')['sources']
            spellings = [Path(configured[0]['path']).parent.name, Path(configured[1]['path']).name]
            assert spellings == ['pictures', 'Pictures'], spellings
            observations[0]['configuredParentSpellings'] = spellings
        assert config.read_bytes() == saved
        for name in FILES:
            assert (root / 'Pictures' / name).read_bytes() == peer.originals[Path(name).name]
        return observations


def removal_preferences(worker, root, first_removes, second_removes, old):
    profile, media = root / 'profile', root / 'Pictures'
    child = media / 'Camera'
    child.mkdir(parents=True)
    photo = child / 'photo.jpg'
    original = b'Only this overlapping synthetic photo.'
    photo.write_bytes(original)
    identity = photo.stat()
    sources = [dict(path=str(media), mode='uploadAll', extensions=['.jpg'], includeSubdirectories=True,
                    deleteAfterUpload=first_removes),
               dict(path=str(child), mode='uploadAll', extensions=['.jpg'], deleteAfterUpload=second_removes)]
    with serving() as peer:
        peer.originals = {photo.name: original}
        call(worker, profile, 'save', dict(call(worker, profile, 'describe'), sources=sources, apiKey=KEY,
             serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True, batchIntervalSeconds=1))
        first = call(worker, profile, 'scan')
        initial = rows(profile / 'active/sync-state.db')
        count = 2 if old and not first_removes else 1
        assert first['uploaded'] == count and not first['failed'] and not first['pending'], first
        restart = call(worker, profile, 'scan')
        assert not any(restart[key] for key in ('uploaded', 'failed', 'pending')), restart
        after = rows(profile / 'active/sync-state.db')
        assert len(peer.posts) == count and peer.posts == [photo.name] * count
        assert not peer.unexpected and not peer.puts
        if old or first_removes and second_removes:
            assert not photo.exists() and not after
        else:
            assert photo.read_bytes() == original and os.path.samestat(photo.stat(), identity)
            assert initial == after and [(src, rel, asset) for src, rel, _, asset in after] == [
                ('pictures', 'Camera/photo.jpg', 'id-photo.jpg')]
        return {'firstRemoves': first_removes, 'secondRemoves': second_removes, 'localOriginalPresent': photo.is_file(), 'postedOriginals': list(peer.posts),
                'firstRows': initial, 'rowsAfterRestart': after, 'unchangedAfterRestart': restart['unchanged']}


def compile_oracle(sdk, package, output, *, source='OverlapReference.cs'):
    release = {'ImmichFolderWatch.Core.dll': '22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03',
               'ImmichFolderWatch.Immich.dll': '86230005a8a22b6c344fb596f4e98713635678cb1b584610ae371a03afe77c08',
               'Microsoft.Data.Sqlite.dll': '18088975944ebf82225e4584991736be68c2b941ec19a748d7dd65df89872a3b'}
    assert all(digest(package / name) == expected for name, expected in release.items())
    output.mkdir()
    for item in package.iterdir():
        (output / item.name).symlink_to(item)
    refs = sorted(sdk.glob('packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0/*.dll'))
    refs.extend(package / (name + '.dll') for name in ['ImmichFolderWatch.Core', 'ImmichFolderWatch.Immich',
                'Microsoft.Extensions.Logging.Abstractions', 'Microsoft.Extensions.Hosting.Abstractions'])
    assembly = output / (Path(source).stem + '.dll')
    subprocess.run([sdk / 'dotnet', sdk / 'sdk/10.0.401/Roslyn/bincore/csc.dll', '-nologo', '-nostdlib', '-target:exe',
                    '-out:' + str(assembly), *['-reference:' + str(p) for p in refs],
                    Path(__file__).with_name('dotnet') / source], check=True)
    return ([sdk / 'dotnet', 'exec', '--runtimeconfig', output / 'immich-folder-watch.runtimeconfig.json',
             '--depsfile', output / 'immich-folder-watch.deps.json', assembly], release)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--old', action='store_true', help='verify the duplicate upload and redundant mapping on an older worker')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--sdk', type=Path, help='optional .NET SDK for the x64 signed Flatpak comparison')
    parser.add_argument('--signed-package', type=Path)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('--sdk and --signed-package must be supplied together')
    worker = args.worker.resolve(strict=True)
    result = {'workerSha256': digest(worker), 'oldWorker': args.old, 'cases': {}}
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        apps = [('rust', None)]
        if args.sdk:
            oracle, release = compile_oracle(args.sdk.resolve(), args.signed_package.resolve(), root / 'package')
            apps.append(('shipping', oracle))
            result['signedFlatpakAssemblies'] = release
        for app, oracle in apps:
            for child_first in (False, True):
                case = f"{app}-{'child-first' if child_first else 'parent-first'}"
                private = root / case
                private.mkdir()
                result['cases'][case] = trial(worker, private, child_first, args.old and not oracle, oracle)
        result['conflictingRemoval'] = {}
        for first_removes in (False, True):
            case = 'remove-first' if first_removes else 'keep-first'
            result['conflictingRemoval'][case] = removal_preferences(worker, root / case, first_removes, not first_removes, args.old)
        result['bothRemoveNewOriginal'] = removal_preferences(worker, root / 'both-remove', True, True, args.old)
    contents = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(contents, encoding='utf-8')
    else:
        print(contents, end='')


if __name__ == '__main__':
    main()
