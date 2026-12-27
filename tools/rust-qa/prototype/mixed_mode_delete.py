"""Verify recoverable deletion with a named mirror and two independent upload inboxes."""
import argparse
from contextlib import closing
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from large_folder_deletion import Peer as DeletionPeer, album

TARGET, FILENAME = 'mirror-target', 'target.jpg'
NEIGHBOR = 'mirror-neighbor'
NEW_NAME, NEW_BYTES = 'arrived-new.jpg', b'arrived after the uploadNew baseline'
ALL_NAME, ALL_BYTES = 'existing-all.jpg', b'already present in the uploadAll inbox'
MIRROR, NEW, ALL = 'mirror', 'new', 'all'
CASES = ('sync-only', 'empty', 'worked', 'conflict-new', 'conflict-all', 'pending-new', 'pending-all',
         'baseline-different', 'baseline-identical', 'cleaned-inbox', 'late-replacement', 'mirror-b-arrival')
TRASH = ['DELETE', '/api/assets', {'ids': [TARGET], 'force': False}]
OTHER_ALBUM = 'only-in-global-inventory'
SECOND_ALBUM = 'second-mirror-album'


class Peer(DeletionPeer):
    def do_POST(self):
        if self.path == '/api/assets' and self.server.defer_uploads:
            self.body()
            self.server.deferred_uploads += 1
            return self.reply(503, {})
        if self.path == '/api/search/metadata' and OTHER_ALBUM in self.server.albums:
            query = json.loads(self.body())
            if self.headers.get('x-api-key') != album.flow['KEY']:
                return self.reply(401, {})
            selected = query.get('albumIds')
            if not query.get('isNotInAlbum') and (not selected or len(selected) != 1 or selected[0] not in self.server.albums):
                return self.reply(400, {})
            chosen = None if query.get('isNotInAlbum') else selected[0]
            if chosen == OTHER_ALBUM and self.server.replace_at_membership:
                action, self.server.replace_at_membership = self.server.replace_at_membership, None
                action()
            page, size = query['page'], query['size']
            items = [dict(id=asset, originalFileName=r['name'], fileModifiedAt=album.flow['MODIFIED'],
                          fileCreatedAt=album.flow['CREATED']) for asset,r in self.server.assets.items()
                     if r['album'] == chosen and not r['trashed']]
            self.server.pages.append((chosen, page))
            end = page * size
            return self.reply(200, {'assets': {'items': items[end-size:end], 'nextPage': str(page+1) if end < len(items) else None}})
        return super().do_POST()


def initialize(peer):
    peer.albums = {album.ALBUM: album.TITLE}
    peer.assets = {key: album.original(key) for key in (TARGET, NEIGHBOR)}
    peer.assets[TARGET]['name'] = FILENAME
    peer.deletion_target = TARGET
    peer.wrong_original = None
    peer.mutations, peer.originals, peer.pages, peer.details = [], [], [], []
    peer.defer_uploads, peer.deferred_uploads = False, 0
    peer.replace_at_membership = None


def sources(root):
    result = []
    for folder, mode, title in ((MIRROR, 'sync', album.TITLE), (NEW, 'uploadNew', ''), (ALL, 'uploadAll', '')):
        path = root / folder
        path.mkdir()
        result.append(dict(path=str(path), mode=mode, albumName=title, extensions=['.jpg']))
    return result


def settings(draft, root, peer):
    return dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=album.flow['KEY'],
                allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                fileReadyTimeoutSeconds=2, sources=sources(root))


def rows(profile):
    uri = (profile / 'active/sync-state.db').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return {(Path(folder).name, name): fields for folder, name, *fields in db.execute(
            'SELECT source_path, relative_path, rowid, asset_id, album_name, status, tombstone_expires_at_utc, direction '
            'FROM sync_entries ORDER BY rowid')}


def mapping_change(before, after, expect_trash):
    subject = (MIRROR, FILENAME)
    assert set(before) == set(after) and all(after[k] == v for k, v in before.items() if k != subject)
    row, current = before[subject], after[subject]
    assert row[1:] == [TARGET, album.TITLE, 0, None, 1]
    if expect_trash:
        assert current[:3] == row[:3] and current[3] == 1 and current[4] and current[5] == row[5]
    else:
        assert current == row


def trial(worker, root, peer, case, expect_retained):
    profile = root / 'profile'
    argv = [str(worker), '--profile', str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    def call(command, draft=None, status=0):
        result = subprocess.run([*argv, command], input=json.dumps(draft) if draft else None,
                                capture_output=True, encoding='utf-8', timeout=60, env=env)
        assert album.flow['KEY'] not in result.stdout + result.stderr
        assert result.returncode == status, (command, result.returncode, result.stdout, result.stderr)
        return json.loads(result.stdout)
    def summary(report):
        return {**{k: report[k] for k in ('uploaded','downloaded','unchanged','pending','failed')},
                'errors': [s.replace(str(root) + os.sep, '') for s in report['errors']]}
    draft = settings(call('describe'), root, peer)
    if case == 'sync-only':
        draft['sources'] = draft['sources'][:1]
    if case == 'cleaned-inbox':
        draft['sources'][2]['deleteAfterUpload'] = True
    if case == 'mirror-b-arrival':
        second = root / 'mirror-b'
        second.mkdir()
        peer.albums[SECOND_ALBUM] = 'Second mirror'
        peer.albums[OTHER_ALBUM] = 'Last server album'
        draft['sources'].append(dict(path=str(second), mode='sync', albumName=peer.albums[SECOND_ALBUM],
                                     extensions=['.jpg']))
    call('save', draft)
    original = peer.assets[TARGET]['bytes']
    if case in ('worked','cleaned-inbox'):
        (root / ALL / ALL_NAME).write_bytes(ALL_BYTES)
    if case.startswith('baseline-'):
        baseline = root / NEW / 'pre-existing.jpg'
        baseline_bytes = original if case == 'baseline-identical' else b'B' * len(original)
        baseline.write_bytes(baseline_bytes)
    if case == 'late-replacement':
        peer.albums[OTHER_ALBUM] = 'Separate server album'
        old_upload = b'A' * len(original)
        inbox = root / ALL / ALL_NAME
        inbox.write_bytes(old_upload)
    target = root / MIRROR / FILENAME
    neighbor = peer.assets[NEIGHBOR]
    conflict = case.startswith('conflict-')
    pending = case.startswith('pending-')
    kept = {}
    extra = {}
    with album.watch['monitoring'](argv, env) as (proc, reports):
        def wait(predicate):
            return album.watch['wait_report'](reports, predicate, timeout=100)
        def inventories(count):
            start = len(peer.pages)
            return wait(lambda _: peer.pages[start:].count((album.ALBUM, 1)) >= count)
        wait(lambda r: target.is_file() and (MIRROR, FILENAME) in rows(profile) and
             not r['failed'] and not r['pending'] and (case != 'worked' or (ALL, ALL_NAME) in rows(profile)))
        assert target.read_bytes() == original
        if case.startswith('baseline-'):
            inventories(3)
            assert (NEW,baseline.name) not in rows(profile) and not peer.mutations
            assert len(baseline_bytes) == len(original) and (baseline_bytes == original) == (case == 'baseline-identical')
            extra.update(unmappedStartupBytes=len(baseline_bytes), startupSha256=hashlib.sha256(baseline_bytes).hexdigest(),
                         targetSha256=hashlib.sha256(original).hexdigest())
        if case == 'cleaned-inbox':
            wait(lambda r: not (r['failed'] or r['pending']) and len(peer.mutations) == 1
                 and not (root / ALL / ALL_NAME).exists())
            assert peer.mutations[0][0] == 'POST' and peer.mutations[0][-1] == 'created'
            cleaned = peer.mutations[0][-2]
            assert (ALL,ALL_NAME) not in rows(profile) and peer.assets[cleaned]['bytes'] == ALL_BYTES
            extra.update(cleanedAsset=cleaned, cleanedRowAbsent=True)
        if case == 'late-replacement':
            wait(lambda r: (ALL,ALL_NAME) in rows(profile) and not (r['failed'] or r['pending']))
            mapped_asset = rows(profile)[ALL,ALL_NAME][1]
            assert peer.assets[mapped_asset]['bytes'] == old_upload and mapped_asset != TARGET
            stored_stat = inbox.stat()
            saved, copy = root / 'held-elsewhere.jpg', root / 'replacement.jpg'
            copy.write_bytes(original)
            os.utime(copy, ns=(stored_stat.st_atime_ns,stored_stat.st_mtime_ns))
            def stamp(path):
                st = path.stat()
                return {'size': st.st_size, 'mtimeNs': st.st_mtime_ns}
            before_swap, copy_stamp = stamp(inbox), stamp(copy)
            assert not os.path.samestat(copy.stat(), stored_stat) and copy_stamp == before_swap
            def replace():
                assert not target.exists()
                inbox.rename(saved)
                copy.rename(inbox)
                after_swap = stamp(inbox)
                assert after_swap == stamp(saved) == before_swap and inbox.read_bytes() == original
                extra.update(original=before_swap, replacementBeforeSwap=copy_stamp, replacementAfterSwap=after_swap,
                             oldFileId=stored_stat.st_ino, newFileId=inbox.stat().st_ino, oldAsset=mapped_asset,
                             previousSha256=hashlib.sha256(old_upload).hexdigest(),
                             replacementSha256=hashlib.sha256(inbox.read_bytes()).hexdigest())
        if case == 'worked':
            (root / NEW / NEW_NAME).write_bytes(NEW_BYTES)
            wait(lambda r: not (r['failed'] or r['pending']) and (NEW, NEW_NAME) in rows(profile))
            for key, name, content in ((NEW, NEW_NAME, NEW_BYTES), (ALL, ALL_NAME, ALL_BYTES)):
                entry = rows(profile)[key, name]
                assert entry[1] != TARGET and entry[3:] == [0, None, 0]
                assert peer.assets[entry[1]]['bytes'] == content and (root / key / name).read_bytes() == content
                kept[entry[1]] = (key, name, content)
            assert len(kept) == 2 and len(peer.mutations) == 2 and all(r[0] == 'POST' and r[-1] == 'created' for r in peer.mutations)
        if pending or conflict:
            folder = case.split('-')[1]
            duplicate = root / folder / 'independent-copy.jpg'
            peer.defer_uploads = pending
            duplicate.write_bytes(original)
            assert not os.path.samestat(duplicate.stat(), target.stat())
            if pending:
                wait(lambda r: peer.deferred_uploads > 0 and r['failed'])
                assert (folder, duplicate.name) not in rows(profile)
            else:
                wait(lambda r: (folder, duplicate.name) in rows(profile) and not (r['failed'] or r['pending']))
                assert rows(profile)[folder, duplicate.name][1] == TARGET
                assert len(peer.mutations) == 1 and peer.mutations[0][-2:] == [TARGET, 'duplicate']
        inventories(3)
        before = rows(profile)
        assert (root / MIRROR / neighbor['name']).read_bytes() == neighbor['bytes']
        mark = len(peer.mutations)
        if case == 'mirror-b-arrival':
            copy = root / 'fresh-copy.jpg'
            copy.write_bytes(original)
            identity = target.stat()
            assert not os.path.samestat(copy.stat(), identity)
            destination = second / 'arrived-during-membership.jpg'
            page_mark = len(peer.pages)
            def insert(during_request):
                assert not target.exists() and not destination.exists()
                if during_request:
                    assert peer.pages[-2:] == [(album.ALBUM, 1), (SECOND_ALBUM, 1)], peer.pages[page_mark:]
                # Keep the new upload pending so this trial isolates the mirror's deletion decision.
                peer.defer_uploads = True
                copy.rename(destination)
                assert destination.read_bytes() == original and not os.path.samestat(destination.stat(), identity)
                extra.update(insertedDuringLastMembership=during_request, sources=[s['mode'] for s in draft['sources']],
                             copySha256=hashlib.sha256(original).hexdigest(),
                             originalFileId=identity.st_ino, copyFileId=destination.stat().st_ino,
                             lastAlbum=OTHER_ALBUM if during_request else None)
            peer.replace_at_membership = lambda: insert(True)
            target.unlink()
            report = inventories(6)
            if peer.replace_at_membership:
                assert expect_retained and report['failed'] and len(peer.mutations) == mark
                peer.replace_at_membership = None
                insert(False)
            report = wait(lambda r: r['failed'] and peer.deferred_uploads > 0)
            assert not peer.assets[TARGET]['trashed'] and not peer.mutations[mark:], peer.mutations[mark:]
            assert rows(profile) == before and not target.exists() and destination.read_bytes() == original
            assert album.watch['stop'](proc) == 0
            restart = call('scan', status=1)
            assert restart['failed'] and not (restart['uploaded'] or restart['downloaded'])
            assert not peer.assets[TARGET]['trashed'] and not peer.mutations[mark:] and rows(profile) == before
            assert not target.exists() and destination.read_bytes() == original and not neighbor['trashed']
            return dict(case=case, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                        before=before[MIRROR, FILENAME], after=rows(profile)[MIRROR, FILENAME], remoteTrashed=False,
                        previouslyCompletedRequests=peer.mutations[:mark], mutationAfterUnlink=peer.mutations[mark:],
                        remainingLocalRows={'/'.join(k): v for k,v in before.items()}, refusedUploads=peer.deferred_uploads,
                        additionalObservations=extra, live=summary(report), restart=summary(restart))
        if case == 'late-replacement':
            peer.replace_at_membership = replace
        target.unlink()
        if case == 'late-replacement':
            observed = inventories(6)
            if peer.replace_at_membership:
                assert expect_retained and observed['failed'] and len(peer.mutations) == mark
                peer.replace_at_membership = None
                replace()
                extra['replacementDuringGlobalMembership'] = False
            else:
                extra['replacementDuringGlobalMembership'] = True
            assert saved.read_bytes() == old_upload and inbox.read_bytes() == original and not peer.assets[TARGET]['trashed']
        observed_pending = None
        if pending:
            observation = inventories(6)
            assert observation['failed'] and duplicate.read_bytes() == original and peer.deferred_uploads
            assert rows(profile) == before and not peer.assets[TARGET]['trashed'] and len(peer.mutations) == mark
            observed_pending = dict(report=summary(observation), mutationsAfterUnlink=peer.mutations[mark:],
                                    targetTrashed=peer.assets[TARGET]['trashed'], copyStillPresent=duplicate.is_file())
            duplicate.unlink()
            peer.defer_uploads = False
        expect_trash = case == 'sync-only' or (not expect_retained and not conflict
                                               and case not in ('baseline-identical', 'late-replacement'))
        report = inventories(6)
        assert not target.exists() and peer.assets[TARGET]['trashed'] == expect_trash, (case, report)
        assert peer.mutations[mark:] == ([TRASH] if expect_trash else []), (case, peer.mutations[mark:])
        assert bool(report['failed']) != expect_trash, report
        after = rows(profile)
        mapping_change(before, after, expect_trash)
        if conflict:
            assert duplicate.read_bytes() == original
        assert album.watch['stop'](proc) == 0
    restart = call('scan', status=int(not expect_trash))
    assert restart['failed'] == int(not expect_trash) and not (restart['uploaded'] or restart['downloaded'] or restart['pending'])
    assert not target.exists() and rows(profile) == after and peer.mutations[mark:] == ([TRASH] if expect_trash else [])
    for asset, (folder, name, content) in kept.items():
        assert (root / folder / name).read_bytes() == content and not peer.assets[asset]['trashed']
        assert peer.assets[asset]['bytes'] == content
    assert not neighbor['trashed'] and (root / MIRROR / neighbor['name']).read_bytes() == neighbor['bytes']
    if case.startswith('baseline-'):
        assert baseline.read_bytes() == baseline_bytes and (NEW,baseline.name) not in after
    if case == 'cleaned-inbox':
        assert not (root / ALL / ALL_NAME).exists() and (ALL,ALL_NAME) not in after and not peer.assets[cleaned]['trashed']
    if case == 'late-replacement':
        assert inbox.read_bytes() == original and saved.read_bytes() == old_upload and not peer.assets[mapped_asset]['trashed']
    return dict(case=case, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                before=before[MIRROR, FILENAME], after=after[MIRROR, FILENAME], remoteTrashed=expect_trash,
                previouslyCompletedRequests=peer.mutations[:mark], mutationAfterUnlink=peer.mutations[mark:],
                remainingLocalRows={'/'.join(k): v for k,v in after.items()}, refusedUploads=peer.deferred_uploads,
                pendingObservation=observed_pending, additionalObservations=extra, live=summary(report), restart=summary(restart))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-retained', action='store_true', help='check the older all-mixed-folders refusal')
    parser.add_argument('--case', choices=CASES)
    args = parser.parse_args()
    result = {}
    for case in ([args.case] if args.case else CASES):
        with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer, tempfile.TemporaryDirectory() as work:
            initialize(peer)
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                result[case] = trial(args.worker.resolve(strict=True), Path(work), peer, case, args.expect_retained)
            except Exception:
                print(json.dumps({**result, 'failedCase': case}, indent=2), flush=True)
                raise
            finally:
                peer.shutdown()
                thread.join()
    print(json.dumps(result, indent=2))
