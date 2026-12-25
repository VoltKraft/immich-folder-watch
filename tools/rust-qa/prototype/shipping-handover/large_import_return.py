"""Export an imported large WAL-backed profile to the shipping .NET 10.0.12 readers."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import checkpoint
import imported_tombstone as fixture


def copied_state(directory):
    # Never let SQLite create a sidecar in the active profile or the exported pair.
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        fixture.copy_database(directory/'sync-state.db', Path(tmp))
        return checkpoint.database(Path(tmp)/'sync-state.db')


def export_and_read(dotnet, reader, peer, call, profile, media, settings, clock):
    active = profile/'active'
    revision = settings['revision']
    assert revision == fixture.digest(active/'config.yaml')
    expected = copied_state(active)
    row, = expected['sync_entries']
    account, = expected['sync_account_status']
    api = f'http://127.0.0.1:{peer.server_port}/api'
    scope = hashlib.sha256((api + '\n' + fixture.flow.KEY).encode()).hexdigest()
    assert account['account_scope'] == row['account_scope'] == scope
    assert account['last_successful_sync_utc'] == clock
    assert (row['relative_path'], row['asset_id'], row['album_name']) == (fixture.NAME, 'local-id', 'Summer')
    assert (row['direction'], row['status'], row['file_size']) == (0, 0, len(fixture.flow.NEW))
    assert row['tombstone_expires_at_utc'] is None

    receipt = call('export-for-dotnet', '--expect-revision', revision)['dotnetExport']
    sequence = int(receipt['sequence'])
    first = json.loads((profile/fixture.CHECKPOINT).read_bytes())
    assert sequence > first['sequence'] and receipt['lastSuccessfulSync'] == clock
    pair = Path(receipt['directory'])
    assert pair.resolve(strict=True) == profile/f'ifw-restored-{sequence:016x}'
    assert {p.name for p in pair.iterdir()} == {'config.yaml', 'sync-state.db'}
    sealed = profile/'backups'/f'ifw-backup-{sequence:016x}'
    files = checkpoint.members(pair)
    assert files['config.yaml'] == revision == receipt['configSha256'] == fixture.digest(sealed/'config.yaml')
    assert files['sync-state.db'] == receipt['databaseSha256'] == fixture.digest(sealed/'snapshot.db')
    size = (pair/'sync-state.db').stat().st_size
    assert size >= 128 * 1024**2
    assert copied_state(pair) == expected == copied_state(active)
    checked = checkpoint.shipping_readback(dotnet, reader, media.parent/'readback', pair, scope,
                                            media, expected, settings['maxAttempts'])
    assert checked['clockUtcTicks'] == checkpoint.utc_ticks(clock)
    assert checkpoint.members(pair) == files and fixture.digest(active/'config.yaml') == revision
    return dict(sequence=sequence, configSha256=revision, databaseSha256=files['sync-state.db'],
                databaseBytes=size, rowsAndIdsMatched=True, assetId=row['asset_id'], filename=row['relative_path'],
                rowId=row['rowid'], lastSuccessfulSync=clock, shippingReadback=checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--dotnet', required=True, type=Path)
    parser.add_argument('--reader', required=True, type=Path)
    parser.add_argument('--case', choices=('exact', 'oneTickLater'), required=True)
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    worker, dotnet, reader = (path.resolve(strict=True) for path in (args.worker, args.dotnet, args.reader))
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp, fixture.album_peer() as peer:
        def readback(*values):
            return export_and_read(dotnet, reader, peer, *values)

        trial = fixture.trial(Path(tmp), worker, peer, save=args.case == 'exact', extra_tick=args.case == 'oneTickLater',
                              control=False, intervention=None, large=True, wal=True, after_scans=readback)
    print(json.dumps(dict(workerSha256=fixture.digest(worker), dotnetSha256=fixture.digest(dotnet),
                          case=args.case, result=trial), indent=2))


if __name__ == '__main__':
    main()
