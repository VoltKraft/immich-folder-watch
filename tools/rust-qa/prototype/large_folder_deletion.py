"""Observe the recoverable trash of a live album's 257th photo on native x64 workers."""
import argparse
from contextlib import ExitStack, closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import large_folder_moves as album


class Peer(album.Peer):
    def do_GET(self):
        if self.path == '/api/albums' and getattr(self.server, 'withhold_inventory', False):
            self.server.withheld_inventories += 1
            return self.reply(503, {})
        return super().do_GET()

    def do_DELETE(self):
        body = json.loads(self.body())
        self.server.mutations.append([self.command, self.path, body])
        if self.headers.get('x-api-key') != album.flow['KEY']:
            return self.reply(401, {})
        target = album.photo(album.BASE_COUNT)
        if self.path != '/api/assets' or body != {'ids': [target], 'force': False}:
            return self.reply(409, {})
        self.server.assets[target]['trashed'] = True
        self.reply(200, {})


def rows(profile):
    with closing(sqlite3.connect(profile / 'active' / 'sync-state.db')) as db:
        return {name: (rowid, asset, album_name, status, expires) for name, rowid, asset, album_name, status, expires
                in db.execute('SELECT relative_path,rowid,asset_id,album_name,status,tombstone_expires_at_utc '
                              'FROM sync_entries')}


def trial(worker, area, peer, expect_preserved, delete_after_move=False, replace_before_move=False, restored_content=False):
    profile = area / 'profile'
    media = area / 'media'
    media.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    argv = [str(worker), '--profile', str(profile)]

    def call(command, payload=None, allowed=(0,)):
        run = subprocess.run([*argv, command], input=json.dumps(payload) if payload else None,
                             encoding='utf-8', capture_output=True, timeout=30, env=env)
        assert album.flow['KEY'] not in run.stdout + run.stderr
        assert run.returncode in allowed, (command, run.returncode, run.stderr)
        return json.loads(run.stdout)

    source = {'path': str(media), 'mode': 'sync', 'albumName': album.TITLE, 'extensions': ['.jpg']}
    call('save', dict(call('describe'), apiKey=album.flow['KEY'], serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                      allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                      fileReadyTimeoutSeconds=3, sources=[source]))
    peer.albums = {album.ALBUM: album.TITLE}
    peer.assets = {album.photo(i): album.original(album.photo(i)) for i in range(album.BASE_COUNT)}
    peer.mutations, peer.pages, peer.details, peer.originals = [], [], [], []
    peer.wrong_original = None
    target = album.photo(album.BASE_COUNT)
    original = album.original(target)
    path = media / original['name']
    page_two = (album.ALBUM, 2)
    evidence = {'workerSha256': hashlib.sha256(worker.read_bytes()).hexdigest(),
                'platform': platform.platform(), 'machine': platform.machine(), 'asset': target}
    with ExitStack() as stack:
        def watch():
            return stack.enter_context(album.watch['monitoring'](argv, env))
        proc, reports = watch()
        def ready(count):
            return album.watch['wait_report'](reports, lambda r: not r['failed'] and not r['pending']
                                               and len(rows(profile)) == count, timeout=240)

        def observe_pages(count=3):
            start = len(peer.pages)
            report = album.watch['wait_report'](reports, lambda r: peer.pages[start:].count(page_two) >= count,
                                               timeout=120)
            return {key: report[key] for key in ('uploaded', 'downloaded', 'unchanged', 'pending', 'failed', 'errors')}

        ready(album.BASE_COUNT)
        assert len(peer.originals) == album.BASE_COUNT and page_two in peer.pages
        peer.assets = {**peer.assets, target: original}
        ready(album.BASE_COUNT + 1)
        initial = rows(profile)
        prior = initial[path.name]
        assert prior[1:] == (target, album.TITLE, 0, None)
        assert len(peer.originals) == len(peer.assets) and not peer.mutations
        assert all((media / value['name']).read_bytes() == value['bytes'] for value in peer.assets.values())
        held = album.media_handles(proc.pid, media)
        evidence['initialHandles'] = None if held is None else {'photos': len(held), 'tailHeld': path.name in held}
        if expect_preserved and held is not None:
            assert len(held) == album.BASE_COUNT and path.name not in held

        # Keep the original object's known name alive outside the watched root in both controls.
        controls = () if delete_after_move or replace_before_move or restored_content else ('moveOutside', 'retainHardLink')
        for name in controls:
            witness = area / (name + '.jpg')
            before = path.stat()
            if name == 'moveOutside':
                path.rename(witness)
            else:
                os.link(path, witness)
                path.unlink()
            assert not path.exists() and os.path.samestat(before, witness.stat())
            observed = observe_pages()
            assert witness.read_bytes() == original['bytes'] and not path.exists()
            assert rows(profile) == initial and not peer.mutations and not original['trashed'], (name, peer.mutations)
            witness.rename(path)
            ready(album.BASE_COUNT + 1)
            assert os.path.samestat(before, path.stat()) and rows(profile) == initial
            evidence[name] = {'observed': observed, 'identity': [before.st_dev, before.st_ino], 'remoteActive': True}

        if restored_content:
            assert album.watch['stop'](proc) == 0
            before = path.stat()
            old_digest = hashlib.sha256(path.read_bytes()).hexdigest()
            path.write_bytes(b'X' * before.st_size)
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
            changed_digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert old_digest != changed_digest and path.stat().st_mtime_ns == before.st_mtime_ns
            proc, reports = watch()
            ready(album.BASE_COUNT + 1)
            assert rows(profile) == initial and not peer.mutations
            restored_held = album.media_handles(proc.pid, media)
            if restored_held is not None:
                assert path.name not in restored_held and len(restored_held) == album.BASE_COUNT
            read_from = len(peer.originals)
            path.unlink()
            evidence['restoredLocalEdit'] = {'originalSha256': old_digest, 'offlineEditSha256': changed_digest}
        elif replace_before_move:
            # Keep Immich unavailable across a removal and local restore. Reconnection
            # must not apply that earlier removal after the independent copy is moved.
            copy = area / 'new-copy.jpg'
            before = path.stat()
            shutil.copy2(path, copy)
            assert not os.path.samestat(before, copy.stat())
            peer.withheld_inventories = 0
            peer.withhold_inventory = True
            path.unlink()
            outage = album.watch['wait_report'](reports, lambda r: r['failed'] and peer.withheld_inventories >= 2,
                                               timeout=90)
            assert rows(profile) == initial and not peer.mutations
            copy.replace(path)
            assert path.read_bytes() == original['bytes'] and path.stat().st_mtime_ns == before.st_mtime_ns
            peer.withhold_inventory = False
            observed = observe_pages()
            assert rows(profile) == initial and not peer.mutations
            kept = area / 'kept-copy.jpg'
            path.rename(kept)
            evidence['replacedThenMoved'] = {'observed': observed, 'unavailablePass': outage['failed'],
                                             'oldFileId': before.st_ino,
                                             'copyFileId': kept.stat().st_ino}
        elif delete_after_move:
            outside = area / 'moved-and-deleted-here.jpg'
            before = path.stat()
            path.rename(outside)
            assert os.path.samestat(before, outside.stat())
            observed = observe_pages()
            assert outside.read_bytes() == original['bytes'] and not path.exists()
            assert rows(profile) == initial and not peer.mutations and not original['trashed']
            evidence['beforeOutsideUnlink'] = {'observed': observed, 'identity': [before.st_dev, before.st_ino],
                                               'remoteActive': True}
            outside.unlink()
            evidence['unlinkedOutside'] = True
        else:
            path.unlink()
        report = observe_pages()
        if restored_content:
            evidence['restoredLocalEdit']['postRemovalOriginalsRead'] = peer.originals[read_from:]
        if replace_before_move:
            assert kept.read_bytes() == original['bytes']
        after = rows(profile)
        evidence.update(before=prior, after=after[path.name], afterUnlink=report,
                        mutations=list(peer.mutations), trashed=original['trashed'], localAbsent=not path.exists())
        assert not path.exists() and set(initial) == set(after)
        assert all(initial[k] == after[k] for k in initial if k != path.name)
        for asset, record in peer.assets.items():
            if asset != target:
                assert not record['trashed'] and (media / record['name']).read_bytes() == record['bytes']
        evidence['unaffectedOriginals'] = len(after) - 1
        assert album.watch['stop'](proc) == 0
        assert album.flow['KEY'] not in proc.stderr.read()
        assert rows(profile) == after and peer.mutations == evidence['mutations']
    restart = call('scan', allowed=(0, 1) if expect_preserved else (0,))
    evidence['restart'] = {key: restart[key] for key in ('uploaded', 'downloaded', 'unchanged', 'pending', 'failed')}
    assert rows(profile) == after and peer.mutations == evidence['mutations'] and not path.exists()
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-preserved', action='store_true', help='verify the old 256-file behavior')
    guard = parser.add_mutually_exclusive_group()
    guard.add_argument('--move-unlink-guard', action='store_true',
                       help='observe the 257th photo moved outside the folder and later remove its last link')
    guard.add_argument('--replacement-guard', action='store_true',
                       help='replace the 257th photo with an independent copy and move the copy outside')
    guard.add_argument('--restored-content-guard', action='store_true',
                       help='check a mapping reopened after an offline edit with the same length and timestamps')
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer, tempfile.TemporaryDirectory() as area:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            result = trial(args.worker.resolve(), Path(area), peer,
                           args.expect_preserved or args.replacement_guard or args.restored_content_guard,
                           args.move_unlink_guard, args.replacement_guard, args.restored_content_guard)
        finally:
            peer.shutdown()
            thread.join()
    print(json.dumps(result, indent=2), flush=True)
    if args.expect_preserved or args.replacement_guard or args.restored_content_guard:
        assert not result['trashed'] and not result['mutations'] and result['before'] == result['after']
        if args.restored_content_guard and not args.expect_preserved:
            assert result['restoredLocalEdit']['postRemovalOriginalsRead'] == [result['asset']]
    else:
        assert result['trashed'] and result['mutations'] == [
            ['DELETE', '/api/assets', {'ids': [result['asset']], 'force': False}]]
        assert result['before'][:3] == result['after'][:3] and result['after'][3] == 1 and result['after'][4]
        assert result['restart'] == {'uploaded': 0, 'downloaded': 0, 'unchanged': album.BASE_COUNT,
                                     'pending': 0, 'failed': 0}


if __name__ == '__main__':
    main()
