"""Edit an admitted upload and add a higher-priority photo during another upload."""
import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlapping_uploads as shared
from upload_queue_order import ORDERS, admission, wait, worker_session

BACKLOG = tuple(f'waiting-{i:02}.jpg' for i in range(24))
EARLY, LATE, PRIORITY = 'z-first.jpg', 'a-second.jpg', 'new-priority.jpg'
STAMP = 1_600_000_000


class GatedPeer(shared.Peer):
    def reply(self, status, value):
        peer = self.server
        if status == 201 and peer.hold_next.is_set():
            peer.hold_next.clear()
            peer.held.set()
            if not peer.release.wait(20):
                return super().reply(503, {})
        return super().reply(status, value)


def write_photo(path, content, stamp):
    path.write_bytes(content)
    os.utime(path, ns=(stamp * 10**9, stamp * 10**9))


def private_environment(area):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_DATA_HOME=str(area/'data'),
               XDG_STATE_HOME=str(area/'state'), NO_PROXY='127.0.0.1')
    return env


def snapshot(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as sql:
        sql.execute('BEGIN')
        rows = sql.execute('SELECT rowid, relative_path, source_path, asset_id, file_size, '
                           'last_write_time_utc, last_synchronized_at_utc FROM sync_entries ORDER BY rowid').fetchall()
        clock, = sql.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchone()
        return rows, clock


def wait_for_mappings(peer, database, observe):
    # The peer records each POST before sending its 201. Stopping at that
    # point can interrupt the last response and cause a genuine retry.
    expected = len(peer.originals)
    wait(lambda _: len(peer.posts) >= expected and len(snapshot(database)[0]) == expected,
         observe, 'all admitted uploads committed')


def selected_batch(worker, area, order, previous, oracle):
    """Change file two after the peer receives file one of a three-file batch."""
    area.mkdir()
    media, profile = area/'photos', area/'profile'
    media.mkdir()
    gate = 'first-in-batch.jpg'
    sign = 1 if order == 'oldestFirst' else -1
    with shared.serving(handler=GatedPeer) as peer:
        peer.hold_next, peer.held, peer.release = (threading.Event() for _ in range(3))
        peer.hold_next.set()
        peer.originals = {name: name.encode() for name in (gate, EARLY, LATE)}
        for i, name in enumerate(peer.originals):
            write_photo(media/name, peer.originals[name], STAMP + i * sign)
        draft = dict(shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                     allowInsecureHttp=True, apiKey=shared.KEY, maxBatchSize=3, batchIntervalSeconds=3,
                     transferOrder=order, sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
        shared.call(worker, profile, 'save', draft)
        db = area/'shipping.db' if oracle else profile/'active/sync-state.db'
        command = [*oracle, profile/'active/config.yaml', db, '--observe-queue'] if oracle else [
            worker, '--profile', profile, 'watch', '--progress']
        env = private_environment(area)
        with worker_session(command, area, env, bool(oracle)) as observe:
            try:
                assert peer.held.wait(12) and peer.posts == [gate], peer.posts
                if oracle:
                    wait(lambda lines: any('Persistent reconciliation for uploadAll queued 3 changed file(s)' in line
                                           for line in lines), observe, 'three queued .NET files', 4)
                else:
                    wait(lambda rows: any(row['transfer']['operation'] == dict(direction='upload', processed=0, total=3)
                                          for row in rows if row.get('transfer')), observe, 'three-file upload operation', 4)
                file_id = (media/EARLY).stat().st_ino
                peer.originals[EARLY] = b'edited second original while the first request was open'
                edited_stamp = STAMP + sign * 3600
                write_photo(media/EARLY, peer.originals[EARLY], edited_stamp)
            finally:
                peer.release.set()
            wait_for_mappings(peer, db, observe)
        expected = [gate, LATE, EARLY] if previous and not oracle else [gate, EARLY, LATE]
        assert not peer.unexpected and peer.posts == expected, (peer.unexpected, peer.posts)
        rows, clock = snapshot(db)
        assert len(rows) == 3 and clock
        for _, name, source, asset, size, _, _ in rows:
            assert asset == 'id-' + name and (Path(source)/name).read_bytes() == peer.originals[name]
            assert size == len(peer.originals[name])
        edited_row, = [r for r in rows if r[1] == EARLY]
        assert datetime.fromisoformat(edited_row[5]).timestamp() == edited_stamp
        with worker_session(command, area, env, bool(oracle)) as observe:
            def reopened(samples):
                if oracle:
                    return any('Persistent reconciliation for uploadAll queued 0 changed file(s)' in line for line in samples)
                return any(r.get('unchanged') == 3 and r.get('pending') == r.get('failed') == 0 for r in samples)
            wait(reopened, observe, 'completed batch inventory after restart')
        assert snapshot(db) == (rows, clock) and peer.posts == expected and (media/EARLY).stat().st_ino == file_id
        return dict(order=order, maxBatchSize=3, uploads=peer.posts, editedFileId=file_id, editedRow=edited_row,
                    editedSha256=shared.digest(media/EARLY), accountClock=clock, reopenedMappings=3, repeatedTransfers=0)


def trial(worker, area, order, previous, oracle):
    area.mkdir()
    first_root, second_root, profile = area/'photos', area/'inbox', area/'profile'
    first_root.mkdir()
    second_root.mkdir()
    sources = [dict(path=str(first_root), mode='uploadAll', extensions=['.jpg']),
               dict(path=str(second_root), mode='uploadNew', extensions=['.jpg'])]
    sign = 1 if order == 'oldestFirst' else -1
    original = b'first version of an admitted photo'
    edited = b'new contents after queue admission with a later sorting position'
    edited_stamp = STAMP + sign * 3600
    with shared.serving(handler=GatedPeer) as peer:
        peer.hold_next, peer.held, peer.release = (threading.Event() for _ in range(3))
        peer.originals = {name: name.encode() for name in (*BACKLOG, LATE, PRIORITY)}
        peer.originals[EARLY] = original
        for i, name in enumerate(BACKLOG):
            write_photo(first_root/name, peer.originals[name], STAMP - sign * (len(BACKLOG) - i))
        draft = dict(shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                     allowInsecureHttp=True, apiKey=shared.KEY, sources=sources, maxBatchSize=1,
                     batchIntervalSeconds=2, transferOrder=order)
        shared.call(worker, profile, 'save', draft)
        db = area/'shipping.db' if oracle else profile/'active/sync-state.db'
        command = [*oracle, profile/'active/config.yaml', db, '--observe-queue'] if oracle else [
            worker, '--profile', profile, 'watch']
        admissions = {}
        env = private_environment(area)
        with worker_session(command, area, env, bool(oracle)) as observe:
            wait(lambda _: peer.posts, observe, 'first backlog transfer')
            for offset, (name, root) in enumerate(((EARLY, second_root), (LATE, first_root)), 1):
                write_photo(root/name, peer.originals[name], STAMP)
                admissions[name] = wait(lambda reports: admission(reports, name, len(BACKLOG) + offset, bool(oracle)),
                                        observe, 'queue admission for ' + name)
            peer.hold_next.set()
            try:
                assert peer.held.wait(8), 'The peer did not receive another upload'
                held = peer.posts[-1]
                assert held in BACKLOG and EARLY not in peer.posts and LATE not in peer.posts, peer.posts
                file_id = (second_root/EARLY).stat().st_ino
                peer.originals[EARLY] = edited
                write_photo(second_root/EARLY, edited, edited_stamp)
                write_photo(first_root/PRIORITY, peer.originals[PRIORITY], STAMP - sign * 86400)
                assert peer.posts[-1] == held and (second_root/EARLY).stat().st_ino == file_id
            finally:
                peer.release.set()
            wait_for_mappings(peer, db, observe)
        assert not peer.unexpected and sorted(peer.posts) == sorted(peer.originals), (peer.unexpected, peer.posts)
        tied = [n for n in peer.posts if n in (EARLY, LATE)]
        assert tied == ([LATE, EARLY] if previous and not oracle else [EARLY, LATE]), (tied, admissions)
        assert peer.posts.index(held) < peer.posts.index(PRIORITY) < min(peer.posts.index(n) for n in tied), peer.posts
        rows, clock = snapshot(db)
        assert len(rows) == len(peer.originals) and clock
        for _, name, source, asset, size, _, _ in rows:
            assert asset == 'id-' + name and (Path(source)/name).read_bytes() == peer.originals[name]
            assert size == len(peer.originals[name])
        edited_row, = [r for r in rows if r[1] == EARLY]
        assert datetime.fromisoformat(edited_row[5]).timestamp() == edited_stamp, edited_row
        before = list(peer.posts)
        with worker_session(command, area, env, bool(oracle)) as observe:
            if oracle:
                def shipping_reopened(lines):
                    return all(any(f'Persistent reconciliation for {mode} queued 0 changed file(s)' in line
                                   for line in lines) for mode in ('uploadNew', 'uploadAll'))
                wait(shipping_reopened, observe, 'both .NET source inventories after restart')
            else:
                wait(lambda reports: any(r.get('unchanged') == len(rows) and r['failed'] == r['pending'] == 0
                                         for r in reports), observe, 'Rust inventory after restart')
        assert snapshot(db) == (rows, clock) and peer.posts == before and (second_root/EARLY).stat().st_ino == file_id
        return dict(order=order, admissions=admissions, heldUpload=held, uploads=peer.posts,
                    editedRow=edited_row, editedSha256=hashlib.sha256(edited).hexdigest(),
                    editedFileId=file_id, accountClock=clock, reopenedMappings=len(rows), repeatedTransfers=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect the second photo first on f881c67')
    parser.add_argument('--selected-batch', action='store_true', help='edit the next file within a three-file batch')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Supply both the SDK and the signed Flatpak package for the reference run')
    worker = args.worker.resolve(strict=True)
    evidence = dict(workerSha256=shared.digest(worker), cases={})
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        programs = [('rust', None)]
        if args.sdk:
            command, evidence['shippingAssemblies'] = shared.compile_oracle(
                args.sdk.resolve(), args.signed_package.resolve(), root/'oracle')
            programs.insert(0, ('shipping', command))
        for engine, command in programs:
            for order in ORDERS:
                name = engine + '-' + order
                check = selected_batch if args.selected_batch else trial
                evidence['cases'][name] = check(worker, root/name, order, args.previous, command)
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
