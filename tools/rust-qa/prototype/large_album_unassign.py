"""Remove an early or late album membership while the packaged worker watches 257 originals."""
import argparse
from contextlib import ExitStack
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from large_folder_deletion import album, rows

RECOVERY = '.ifw-internal-album-removals'
CASES = ('early', 'tail', 'edit', 'replacement', 'recreated-album', 'cold', 'held-writer')
NEW_ALBUM = 'recreated-large-album'


class Peer(album.Peer):
    def do_POST(self):
        if self.path != '/api/search/metadata' or NEW_ALBUM not in self.server.albums:
            return super().do_POST()
        query = json.loads(self.body())
        if self.headers.get('x-api-key') != album.flow['KEY']:
            return self.reply(401, {})
        selected = query.get('albumIds')
        if selected and selected != [NEW_ALBUM]:
            return self.reply(404, {})
        chosen = None if query.get('isNotInAlbum') else selected[0]
        page, size = query['page'], query['size']
        items = [{'id': key, 'originalFileName': value['name'], 'fileModifiedAt': album.flow['MODIFIED'],
                  'fileCreatedAt': album.flow['CREATED']} for key, value in self.server.assets.items()
                 if value['album'] == chosen and not value['trashed']]
        end = page * size
        self.server.pages.append((chosen, page))
        return self.reply(200, {'assets': {'items': items[end-size:end], 'nextPage': str(page+1) if end < len(items) else None}})

    def do_GET(self):
        if self.path == '/api/assets/' + self.server.target + '/original' and self.server.after_hash:
            self.server.after_download, self.server.after_hash = self.server.after_hash, None
        if self.path == '/api/albums' and self.server.after_download:
            action, self.server.after_download = self.server.after_download, None
            action()
        if self.path == '/api/assets/' + self.server.target and self.server.before_detail:
            action, self.server.before_detail = self.server.before_detail, None
            action()
        return super().do_GET()


def local_files(media, name, stat_before, expected_bytes, recovered):
    original = media / name
    copies = list((media / RECOVERY).glob('*/' + name))
    assert len(copies) == int(recovered) and original.exists() != recovered, (name, recovered, copies)
    held = copies[0] if recovered else original
    assert os.path.samestat(stat_before, held.stat()) and held.read_bytes() == expected_bytes
    if recovered:
        assert re.fullmatch(r"[a-f0-9]{32}(?:[a-f0-9]{32})?", held.parent.name)
        return str(held.relative_to(media))
    return None


def mapping_change(initial, after, name, recovered):
    assert set(initial) == set(after)
    assert all(after[n] == row for n, row in initial.items() if n != name)
    before, row = initial[name], after[name]
    assert before[3:] == (0, None)
    if recovered:
        assert before[:3] == row[:3] and row[3] == 1 and row[4]
    else:
        assert row == before


def errors_relative_to(folder, report):
    return [message.removeprefix(str(folder) + os.sep) for message in report['errors']]


def trial(worker, area, peer, case, preserve):
    profile, media = area / 'profile', area / '257 photos'
    media.mkdir()
    target = album.photo(0 if case == 'early' else album.BASE_COUNT)
    tail = album.photo(album.BASE_COUNT)
    name = album.original(target)['name']
    path = media / name
    argv = [str(worker), '--profile', str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    def call(command, draft=None, status=0):
        run = subprocess.run([*argv, command], input=json.dumps(draft) if draft else None,
                             encoding='utf-8', capture_output=True, timeout=60, env=env)
        assert album.flow['KEY'] not in run.stdout + run.stderr
        assert run.returncode == status, (command, run.returncode, run.stdout, run.stderr)
        return json.loads(run.stdout)
    call('save', dict(call('describe'), apiKey=album.flow['KEY'], serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                      allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                      fileReadyTimeoutSeconds=3, sources=[dict(path=str(media), mode='sync', albumName=album.TITLE,
                                                              extensions=['.jpg'])]))
    peer.target, peer.wrong_original, peer.before_detail = target, None, None
    peer.after_hash = peer.after_download = None
    peer.albums = {album.ALBUM: album.TITLE}
    peer.mutations, peer.originals, peer.pages, peer.details = [], [], [], []
    peer.assets = {album.photo(i): album.original(album.photo(i)) for i in range(album.BASE_COUNT)}
    recovered = case == 'early' or (case in ('tail', 'held-writer', 'cold') and not preserve)
    with ExitStack() as sessions:
        def watch():
            return sessions.enter_context(album.watch['monitoring'](argv, env))
        proc, reports = watch()
        def ready(count):
            return album.watch['wait_report'](reports, lambda r: not (r['failed'] or r['pending'])
                                               and len(rows(profile)) == count, timeout=240)
        def inventory(count, selected_album=album.ALBUM):
            start = len(peer.pages)
            return album.watch['wait_report'](reports, lambda r: peer.pages[start:].count((selected_album, 2)) >= count,
                                              timeout=120)
        ready(album.BASE_COUNT)
        peer.assets = {**peer.assets, tail: album.original(tail)}
        ready(album.BASE_COUNT + 1)
        assert inventory(3)['unchanged'] == album.BASE_COUNT + 1
        initial = rows(profile)
        row = peer.assets[target]
        assert not peer.mutations and len(initial) == len(peer.assets) == 257
        expected_rowid = 1 if case == 'early' else album.BASE_COUNT + 1
        assert initial[name] == (expected_rowid, target, album.TITLE, 0, None), initial[name]
        assert all((media / a['name']).read_bytes() == a['bytes'] for a in peer.assets.values())
        initial_stat = path.stat()
        expected_stat, expected_content = initial_stat, row['bytes']
        replacement_metadata = {}
        held = album.media_handles(proc.pid, media)
        if held is not None:
            assert len(held) == album.BASE_COUNT and (name in held) == (case == 'early')
        # The detail response is held until the edit finishes. This puts the change
        # after confirmed membership loss and before evaluating the local original.
        original_link, replacement = area / 'old-original.jpg', area / 'new-copy.jpg'
        if case == 'edit':
            expected_content = b'X' * len(row['bytes'])
            def edit():
                path.write_bytes(expected_content)
                os.utime(path, ns=(initial_stat.st_atime_ns, initial_stat.st_mtime_ns))
            peer.before_detail = edit
        elif case == 'replacement':
            shutil.copy2(path, replacement)
            expected_stat = replacement.stat()
            assert not os.path.samestat(initial_stat, expected_stat)
            def stamp(stat):
                return {'size': stat.st_size, 'mtimeNs': stat.st_mtime_ns}
            replacement_metadata['original'] = stamp(initial_stat)
            replacement_metadata['beforeSwap'] = stamp(expected_stat)
            assert replacement_metadata['beforeSwap'] == replacement_metadata['original']
            def replace():
                path.replace(original_link)
                replacement.replace(path)
                replacement_metadata['afterSwap'] = stamp(path.stat())
            peer.before_detail = replace
        elif case == 'held-writer':
            from album_unassign import open_shared_writer
            writer = sessions.enter_context(open_shared_writer(path))
            def edit_after_hash():
                writer.seek(0)
                writer.write(b'E' * len(row['bytes']))
                os.fsync(writer.fileno())
                os.utime(path, ns=(initial_stat.st_atime_ns, initial_stat.st_mtime_ns))
            peer.after_hash = edit_after_hash
        original_reads = len(peer.originals)
        detail_reads = len(peer.details)
        if case == 'cold':
            assert album.watch['stop'](proc) == 0
        selected_album = album.ALBUM
        if case == 'recreated-album':
            selected_album = NEW_ALBUM
            peer.albums = {NEW_ALBUM: album.TITLE}
            for item in peer.assets.values():
                item['album'] = NEW_ALBUM
        row['album'] = None
        if case == 'cold':
            proc, reports = watch()
        observed = inventory(5, selected_album)
        assert peer.before_detail is None and target in peer.details[detail_reads:]
        assert observed['failed'] == int(not recovered) and not observed['pending'], observed
        if case == 'held-writer' and recovered:
            assert peer.after_hash is None and peer.after_download is None
            expected_content = b'E' * len(row['bytes'])
        stored = local_files(media, name, expected_stat, expected_content, recovered)
        if case == 'held-writer' and recovered:
            expected_content = b'W' * len(row['bytes'])
            writer.seek(0)
            writer.write(expected_content)
            os.fsync(writer.fileno())
            assert local_files(media, name, expected_stat, expected_content, recovered) == stored
        if case == 'replacement':
            assert replacement_metadata['afterSwap'] == replacement_metadata['original']
            assert stamp(path.stat()) == replacement_metadata['original']
            assert os.path.samestat(original_link.stat(), initial_stat) and original_link.read_bytes() == row['bytes']
        after = rows(profile)
        mapping_change(initial, after, name, recovered)
        assert not row['trashed'] and row['album'] is None and not peer.mutations
        assert all((media / a['name']).read_bytes() == a['bytes'] and a['album'] == selected_album and not a['trashed']
                   for k, a in peer.assets.items() if k != target)
        assert album.watch['stop'](proc) == 0
    restart = call('scan', status=int(not recovered))
    assert restart['failed'] == int(not recovered) and restart['unchanged'] == album.BASE_COUNT
    assert not (restart['uploaded'] or restart['downloaded'] or restart['pending'] or peer.mutations)
    assert rows(profile) == after and local_files(media, name, expected_stat, expected_content, recovered) == stored
    result = dict(asset=target, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), platform=platform.platform(),
                initiallyHeld=name in held if held is not None else None, initial=initial[name], after=after[name],
                recoveryFile=stored, localFileId=expected_stat.st_ino, initialFileId=initial_stat.st_ino,
                originalSha256=hashlib.sha256(row['bytes']).hexdigest(), localSha256=hashlib.sha256(expected_content).hexdigest(),
                mutations=peer.mutations, remoteActive=True, remoteAlbum=row['album'], otherOriginalsUnchanged=album.BASE_COUNT,
                originalReads=peer.originals[original_reads:], liveErrors=errors_relative_to(media, observed),
                restart=errors_relative_to(media, restart))
    if replacement_metadata:
        result['replacementMetadata'] = replacement_metadata
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--case', choices=CASES)
    parser.add_argument('--expect-tail-preserved', action='store_true', help='check the earlier 256-file limit')
    args = parser.parse_args()
    result = {}
    for selected in ([args.case] if args.case else CASES):
        with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer, tempfile.TemporaryDirectory() as area:
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                result[selected] = trial(args.worker.resolve(strict=True), Path(area), peer, selected,
                                         args.expect_tail_preserved)
            except Exception:
                print(json.dumps({**result, 'failedCase': selected}, indent=2), flush=True)
                raise
            finally:
                peer.shutdown()
                thread.join()
    print(json.dumps(result, indent=2))
