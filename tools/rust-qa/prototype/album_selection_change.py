"""Reopen a stopped named mirror on a different album with the ordinary worker."""
import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cold_album_membership as shared
import overlapping_uploads as http
from overlap_delete import source
from upload_new_stop import monitoring, wait_report, stop

A, B, ASSET, OTHER = shared.FIRST, shared.SECOND, shared.ASSET, shared.CONTROL
CONTROL = '55ba2004-187e-4e16-b307-c3557fa134e2'
CASES = ('same-asset', 'different-asset', 'ambiguous-name', 'replacement', 'edited',
         'missing-file', 'tombstone', 'overlap', 'incomplete', 'incomplete-then-retry',
         'busy-then-retry', 'changed-filter', 'removed-during-comparison',
         'initially-absent', 'offline-after-switch', 'substitution-after-switch', 'refused-update',
         'unsafe-name-during-comparison')


def rows(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            'SELECT rowid, relative_path, asset_id, album_name, file_size, last_write_time_utc, '
            'last_synchronized_at_utc, direction, status, tombstone_expires_at_utc FROM sync_entries ORDER BY rowid')]


def watch(worker, profile, env, *, refused_write=False):
    with monitoring([worker, '--profile', profile], env) as (proc, reports):
        report = wait_report(reports, lambda r: 'downloaded' in r)
        status = stop(proc)
        if refused_write:
            assert status and 'unsuccessful writes' in proc.stderr.read()
        else:
            assert status == 0, proc.stderr.read()
        result = {key: report[key] for key in ('downloaded', 'uploaded', 'pending', 'failed', 'errors')}
        return dict(result, exitCode=status)


def case(root, worker, donor, scenario, previous):
    folder, profile = root/'media'/'Pictures', root/'profile'
    db, local = profile/'active/sync-state.db', folder/'photo.jpg'
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', HOME=str(root), XDG_CONFIG_HOME=str(root/'config'),
               XDG_DATA_HOME=str(root/'data'), XDG_STATE_HOME=str(root/'state'))
    class Peer(shared.album['Peer']):
        def body(self):
            raw = super().body()
            if self.path == '/api/search/metadata' and self.server.hold_writer and json.loads(raw).get('albumIds') == [B]:
                self.server.hold_writer = False
                self.server.writer = sqlite3.connect(db, isolation_level=None, check_same_thread=False)
                self.server.writer.execute('BEGIN EXCLUSIVE')
            return raw

    with shared.receiver(Peer) as peer:
        peer.hold_writer, peer.writer = False, None
        def select(binary, title, *, overlap=False):
            sources = [source(folder, 'sync', title)]
            if title == 'Two' and scenario == 'changed-filter':
                sources[0]['extensions'] = ['.jpg', '.png']
            if overlap:
                sources.append(source(folder.parent, 'sync', 'Third'))
            saved = http.call(binary, profile, 'save', dict(http.call(binary, profile, 'describe'),
                apiKey=shared.album['KEY'], serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                allowInsecureHttp=True, batchIntervalSeconds=1, sources=sources))
            assert saved['sources'][0]['albumName'] == title

        if scenario in ('different-asset', 'ambiguous-name'):
            if scenario == 'different-asset':
                peer.assets[ASSET]['albums'].remove(B)
            peer.assets[OTHER] = dict(name='photo.jpg', albums={B}, bytes=b'independent original', trashed=False)
        select(donor, 'One')
        first = watch(donor, profile, env)
        initial, = rows(db)
        original = shared.fingerprint(local)
        assert first['downloaded'] == 1 and initial['album_name'] == 'One' and initial['asset_id'] == ASSET
        def substitute():
            fresh = root/'replacement.jpg'
            fresh.write_bytes(local.read_bytes())
            fresh.replace(local)
            os.utime(local, ns=(int(original['mtimeNs']), int(original['mtimeNs'])))
            replaced = shared.fingerprint(local)
            assert replaced['fileId'] != original['fileId'] and replaced['sha256'] == original['sha256']
            return replaced
        if scenario == 'replacement':
            substitute()
        if scenario == 'edited':
            local.write_bytes(b'X' * local.stat().st_size)
            os.utime(local, ns=(int(original['mtimeNs']), int(original['mtimeNs'])))
        if scenario == 'missing-file':
            local.unlink()
        if scenario == 'tombstone':
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("UPDATE sync_entries SET status=1, tombstone_expires_at_utc='2099-01-01T00:00:00.0000000+00:00'")
                conn.commit()
        prior = shared.fingerprint(local)
        if scenario == 'replacement':
            assert prior['fileId'] != original['fileId'] and prior['sha256'] == original['sha256']
        peer.assets[CONTROL] = dict(name='control.jpg', albums={B}, bytes=b'B only', trashed=False)
        if scenario == 'overlap':
            peer.albums['0d72615d-5c47-4a05-aa82-c005070b531c'] = 'Third'
        if scenario in ('incomplete','incomplete-then-retry'):
            peer.incomplete = B
        if scenario == 'removed-during-comparison':
            peer.on_original = lambda: peer.assets[ASSET]['albums'].remove(B)
        if scenario == 'unsafe-name-during-comparison':
            peer.on_original = lambda: peer.assets.update({OTHER: dict(name='../escape.jpg', albums={B},
                                                                       bytes=b'unsafe name', trashed=False)})
        if scenario == 'initially-absent':
            peer.assets[ASSET]['albums'].remove(B)
        def refuse_update():
            with closing(sqlite3.connect(db)) as conn:
                changed = conn.execute("UPDATE sync_entries SET asset_id=? WHERE asset_id=? AND album_name='One'",
                                       (OTHER, ASSET))
                assert changed.rowcount == 1
                conn.commit()
        if scenario == 'refused-update':
            peer.on_original = refuse_update
        select(worker, 'Two', overlap=scenario=='overlap')
        before, = rows(db)
        def observe(report):
            recovered = [shared.fingerprint(path) for path in (folder/shared.album['RECOVERY']).glob('*/photo.jpg')]
            return dict(report=report, rows=rows(db), local=shared.fingerprint(local), recovered=recovered,
                        originalRequests=list(peer.originals), mutations=list(peer.mutations))
        def snapshot(*, refused_write=False):
            return observe(watch(worker, profile, env, refused_write=refused_write))
        failure = None
        retry = scenario in ('incomplete-then-retry', 'busy-then-retry')
        expected_reopen = prior
        if retry:
            peer.hold_writer = scenario == 'busy-then-retry'
            with monitoring([worker, '--profile', profile], env) as (proc, reports):
                try:
                    failure = wait_report(reports, lambda r:r.get('failed',0)>0, timeout=30)
                    if scenario == 'busy-then-retry':
                        assert peer.writer and peer.writer.in_transaction and 'busy' in str(failure['errors']).lower(), failure
                        peer.writer.rollback()
                    else:
                        assert peer.failed_pages
                    assert next(r for r in rows(db) if r['relative_path']=='photo.jpg') == before
                    peer.incomplete = None
                    recovered = wait_report(reports, lambda r:any(row['asset_id']==CONTROL for row in rows(db)), timeout=50)
                    assert stop(proc)==0, proc.stderr.read()
                    after = observe(recovered)
                finally:
                    if peer.writer:
                        peer.writer.close()
            reopened = snapshot()
        elif scenario == 'initially-absent':
            with monitoring([worker, '--profile', profile], env) as (proc, reports):
                wait_report(reports, lambda r:any(row['asset_id']==CONTROL for row in rows(db)))
                assert next(r for r in rows(db) if r['asset_id']==ASSET) == before
                peer.assets[ASSET]['albums'].add(B)
                recovered = wait_report(reports, lambda r:any(row['asset_id']==ASSET and row['album_name']=='Two'
                                                              for row in rows(db)), timeout=50)
                assert stop(proc)==0, proc.stderr.read()
                after = observe(recovered)
            reopened = snapshot()
        else:
            after = snapshot(refused_write=scenario == 'refused-update')
            if scenario in ('offline-after-switch', 'substitution-after-switch', 'refused-update'):
                peer.assets[ASSET]['albums'].remove(B)
                if scenario == 'substitution-after-switch':
                    expected_reopen = substitute()
                if scenario == 'refused-update':
                    assert after['report']['failed'] == 1 and 'photo.jpg' in after['report']['errors'][0], after
                assert peer.assets[ASSET]['albums'] == {A}
            reopened = snapshot()
        for stage in (after, reopened):
            photo, = [r for r in stage['rows'] if r['relative_path'] == 'photo.jpg']
            changed = (scenario in ('same-asset','initially-absent','offline-after-switch','substitution-after-switch') or retry) and not previous
            if stage is reopened and scenario == 'offline-after-switch':
                assert stage['recovered'] == [prior] and stage['local'] is None, stage
                assert photo['album_name'] == 'Two' and photo['asset_id'] == ASSET and photo['status'] == 1, photo
                assert photo['rowid'] == before['rowid'] and not peer.assets[ASSET]['trashed']
            else:
                expected = dict(before, album_name='Two' if changed else 'One')
                if scenario == 'refused-update':
                    expected['asset_id'] = OTHER
                assert photo == expected, (scenario, photo, before)
                assert stage['local'] == (expected_reopen if stage is reopened else prior) and not stage['recovered'], stage
            assert not stage['mutations'] and not stage['report']['uploaded'], stage
            if scenario != 'incomplete':
                assert any(r['relative_path'] == 'control.jpg' and r['asset_id'] == CONTROL for r in stage['rows'])
        if scenario == 'same-asset':
            assert Counter(peer.originals) == Counter({ASSET: 1 if previous else 2, CONTROL: 1})
        return dict(first=first, firstFailure=failure, original=original, before=before, after=after, reopened=reopened,
                    memberships={key:sorted(v['albums']) for key,v in peer.assets.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--donor', type=Path, help='optional older worker for the first download in album A')
    parser.add_argument('--previous', action='store_true', help='expect the original worker to refuse the exact-ID switch')
    parser.add_argument('--case', choices=CASES, action='append')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    donor = (args.donor or worker).resolve(strict=True)
    result = dict(workerSha256=http.digest(worker), donorSha256=http.digest(donor), previous=args.previous, cases={})
    with tempfile.TemporaryDirectory(prefix='ifw-album-selection-') as name:
        for scenario in args.case or CASES:
            root = Path(name)/scenario
            root.mkdir()
            result['cases'][scenario] = case(root, worker, donor, scenario, args.previous)
    output = json.dumps(result, indent=2)+'\n'
    if args.output:
        args.output.write_text(output, encoding='utf-8')
    else:
        print(output, end='')


if __name__ == '__main__':
    main()
