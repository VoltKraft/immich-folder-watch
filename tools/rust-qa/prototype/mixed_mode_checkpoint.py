"""Reopen all three sources of the restored mixed-mode profile with the shipping .NET readers."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import threading

import checkpoint
import mixed_mode_delete as mixed


def trial(worker, runtime, reader, root):
    root.mkdir(mode=0o700, parents=True)
    profile = root / 'profile'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'

    def command(*arguments):
        run = subprocess.run([worker, '--profile', profile, *arguments], check=True, capture_output=True,
                             text=True, encoding='utf-8', timeout=60, env=env)
        assert mixed.album.flow['KEY'] not in run.stdout + run.stderr
        return [json.loads(line) for line in run.stdout.splitlines()]

    with ThreadingHTTPServer(('127.0.0.1', 0), mixed.Peer) as peer:
        mixed.initialize(peer)
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            deletion = mixed.trial(worker, root, peer, 'worked', False)
            mutations = list(peer.mutations)
            report, result = command('scan', '--checkpoint')
            assert report['unchanged'] == 3 and not any(report[k] for k in ('uploaded', 'downloaded', 'failed', 'pending'))
            assert peer.mutations == mutations
            scope = hashlib.sha256(f"http://127.0.0.1:{peer.server_port}/api\n{mixed.album.flow['KEY']}".encode()).hexdigest()
        finally:
            peer.shutdown()
            thread.join()
    receipt = result['checkpoint']
    live = checkpoint.database(profile / 'active/sync-state.db')
    restored, = command('restore-copy', receipt['sequence'])
    copy = restored['restoredCopy']
    assert all(copy[k] == value for k, value in receipt.items())
    donor = Path(copy['directory'])
    assert donor == profile / f"ifw-restored-{int(receipt['sequence']):016x}"
    assert checkpoint.sha(donor / 'config.yaml') == receipt['configSha256']
    assert checkpoint.sha(donor / 'sync-state.db') == receipt['databaseSha256']
    data = checkpoint.database(donor / 'sync-state.db')
    assert live == data and not data['sync_timestamp_repairs']
    assert len(data['sync_entries']) == 4 and len(data['sync_account_status']) == 1
    target, = [r for r in data['sync_entries'] if r['status'] == 1]
    assert target['asset_id'] == mixed.TARGET
    assert checkpoint.utc_ticks(target['tombstone_expires_at_utc']) - checkpoint.utc_ticks(target['last_synchronized_at_utc']) == 120 * 10_000_000
    sources = [root / name for name in (mixed.MIRROR, mixed.NEW, mixed.ALL)]
    reference = checkpoint.shipping_readback(runtime, reader, root / 'dotnet', donor, scope, sources, data, 1)
    return dict(workerSha256=checkpoint.sha(worker), checkpoint=receipt, shippingReadback=reference,
                tombstone=target['asset_id'], lifetimeSeconds=120, rowsBySource=deletion['remainingLocalRows'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--dotnet', required=True, type=Path)
    parser.add_argument('--reader', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    result = trial(*(p.resolve(strict=True) for p in (args.worker, args.dotnet, args.reader)), output)
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(output / 'result.json')
