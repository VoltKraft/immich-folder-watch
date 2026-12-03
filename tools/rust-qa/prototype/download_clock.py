"""Observe an already published download whose local SQLite mapping is refused."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accepted_clock import (
    ALBUM, ALBUM_ID, KEY, ClockPeer, clear_mapping_refusal, digest, identity, invoke,
    running_peer, set_mapping_refusal, state,
)
from upload_new_stop import monitoring, wait_report


def publish(peer, name, data, date):
    asset = digest(data)
    peer.assets[asset] = (data, dict(originalFileName=name, fileCreatedAt=date, fileModifiedAt=date))
    peer.members.add(asset)
    return asset


def trial(worker, expected):
    """Interrupt a new download after publication, then reopen its same local file."""
    assert expected in ('split', 'atomic')
    with tempfile.TemporaryDirectory() as work, running_peer(0, KEY) as peer:
        profile = Path(work).resolve() / 'profile'
        media = profile.parent / 'Album mirror'
        media.mkdir()
        worker = Path(worker).resolve(strict=True)
        argv = [str(worker), '--profile', str(profile)]
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        env['NO_PROXY'] = '127.0.0.1'
        db = profile / 'active/sync-state.db'
        seed, second = media / 'first.jpg', media / 'second.jpg'
        seed_data = b'\xff\xd8first private album original\xff\xd9'
        second_data = b'\xff\xd8second private original, published before its mapping\xff\xd9'
        seed_asset = publish(peer, seed.name, seed_data, '2026-02-01T04:05:06.0000000Z')
        draft = invoke(argv, env, 'describe')
        invoke(argv, env, 'save', dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
               allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1, maxAttempts=1,
               sources=[dict(path=str(media), mode='sync', albumName=ALBUM, extensions=['.jpg'])]))
        seeded = invoke(argv, env, 'scan')
        assert seeded['downloaded'] == 1 and not seeded['failed'] and peer.reads == [seed_asset], seeded
        assert seed.read_bytes() == seed_data and not second.exists()
        seed_identity = identity(seed)
        before = state(db)
        first_row, = before['sync_entries']
        first_clock, = before['sync_account_status']
        assert (first_row['asset_id'], first_row['relative_path'], first_row['album_name'], first_row['direction']) == (
            seed_asset, seed.name, ALBUM, 1)
        assert first_row['last_synchronized_at_utc'] == first_clock['last_successful_sync_utc'] == seeded['lastSuccessfulSync']

        asset = publish(peer, second.name, second_data, '2026-02-02T04:05:06.0000000Z')
        requested, release = threading.Event(), threading.Event()

        class HoldDownload(ClockPeer):
            def do_GET(self):
                if self.path == f'/api/assets/{asset}/original' and not requested.is_set():
                    requested.set()
                    if not release.wait(25):
                        return self.respond(503, {})
                return super().do_GET()

        peer.RequestHandlerClass = HoldDownload
        with monitoring(argv, env) as (proc, reports):
            try:
                assert requested.wait(30) and state(db) == before
                assert not second.exists()
                set_mapping_refusal(db)
            finally:
                release.set()
            refused = wait_report(reports, lambda r: r['failed'] > 0, timeout=30)
            assert refused['downloaded'] == 0 and f'{second}: unsupported v1 table layout' in refused['errors'], refused
            assert peer.reads == [seed_asset, asset] and second.read_bytes() == second_data
            published = identity(second)
            intermediate = state(db)
            assert intermediate['sync_entries'] == before['sync_entries']
            clock, = intermediate['sync_account_status']
            assert (clock['rowid'], clock['account_scope']) == (first_clock['rowid'], first_clock['account_scope'])
            if expected == 'split':
                assert clock['last_successful_sync_utc'] > first_clock['last_successful_sync_utc']
            else:
                assert intermediate == before
            assert proc.poll() is None
            proc.kill()
            exit_code = proc.wait(timeout=10)
            assert exit_code != 0 and state(db) == intermediate
        clear_mapping_refusal(db)
        assert identity(second) == published and identity(seed) == seed_identity
        recovered = invoke(argv, env, 'scan')
        assert not any(recovered[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), recovered
        assert peer.reads == [seed_asset, asset, asset], peer.reads
        after = state(db)
        old, adopted = after['sync_entries']
        assert old == first_row
        assert (adopted['asset_id'], adopted['relative_path'], adopted['album_name'], adopted['direction'], adopted['status']) == (
            asset, second.name, ALBUM, 1, 0)
        assert adopted['source_path'] == str(media) and adopted['account_scope'] == clock['account_scope']
        assert after['sync_account_status'] == intermediate['sync_account_status']
        assert recovered['lastSuccessfulSync'] == clock['last_successful_sync_utc']
        assert identity(second) == published and identity(seed) == seed_identity
        quiet = invoke(argv, env, 'scan')
        assert quiet['unchanged'] == 2 and not any(quiet[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), quiet
        assert state(db) == after and peer.reads == [seed_asset, asset, asset]
        assert peer.assets[asset][0] == second_data and peer.members == {seed_asset, asset}
        assert not peer.posts and not peer.assignments and not peer.unexpected
        assert identity(second) == published and identity(seed) == seed_identity
        return dict(expected=expected, workerSha256=digest(worker.read_bytes()), killedWorker=proc.pid, exitCode=exit_code,
                    albumId=ALBUM_ID, originalIds=sorted(peer.members), originalReads=peer.reads,
                    publishedFileIdentity=published, seedFileIdentity=seed_identity,
                    before=before, mappingRefused=intermediate, recovered=after,
                    refusal=refused, recoveryScan=recovered, quietRestart=quiet)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expected', choices=['split', 'atomic'], required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = json.dumps(trial(args.worker, args.expected), indent=2) + '\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as out:
            out.write(result)
    else:
        print(result, end='')
