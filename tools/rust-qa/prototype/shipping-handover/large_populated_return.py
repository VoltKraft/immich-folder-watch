"""Return a populated v1 history and check each mapping through the Linux shipping reader."""
import argparse
from contextlib import closing
import hashlib
from itertools import batched
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import checkpoint
import imported_tombstone as fixture
import large_populated as history


BATCH = 8_000
HISTORY_DIGEST = '1ad2c3b6b64321da9172faa2ec22b06ac5203bb5eff0f97384a4050240e77110'
RETIRED_CLOCK = '2019-04-05T13:21:00.0000000+00:00'


def point_cases(rows, count):
    """Project verified SQLite rows in ID order onto the shipping GetAsync model."""
    seen = 0
    for seen, row in enumerate(rows, 1):
        assert row['rowid'] == seen and row['account_scope'] == history.HISTORY
        assert row['source_path'] == row['source_key'] and row['relative_path'] == row['relative_path_key']
        fields = {key: row[column] for key, column in checkpoint.FIELDS.items()}
        yield dict(account=history.HISTORY, source=row['source_path'], relative=row['relative_path'],
                   shipping=dict(outcome='point', value=fields))
    assert seen == count


def check_reader(result, expected, *, points=None):
    identity = result.get('identity', result)
    assert identity['assembly'] == expected['readerSha256'] and identity['core'] == expected['coreSha256']
    assert identity['runtime'] == expected['runtime'] == '10.0.12'
    if points is not None:
        assert points > 0 and result['outcomes'] == ['point'] * points
    else:
        assert result['values'] == [checkpoint.utc_ticks(RETIRED_CLOCK)]


def readback(dotnet, reader, cwd, pair, media, scope, settings, expected):
    # The pair is a closed two-file export without SQLite sidecars. .NET opens
    # only the separate disposable copies made by checkpoint.shipping_readback.
    database = pair/history.DATABASE
    with closing(sqlite3.connect(database.as_uri() + '?immutable=1&mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        live, = db.execute('SELECT rowid,* FROM sync_entries WHERE account_scope=?', (scope,))
        clock, = db.execute('SELECT rowid,* FROM sync_account_status WHERE account_scope=?', (scope,))
        assert (tuple(live), tuple(clock)) == expected[1:]
        state = dict(sync_entries=[dict(live)], sync_account_status=[dict(clock)])
        checked = checkpoint.shipping_readback(dotnet, reader, cwd, pair, scope, media, state, settings['maxAttempts'])
        assert checked['clockUtcTicks'] == checkpoint.utc_ticks(expected[2][-1])

        def invoke(option, mode, filename, cases):
            area = cwd/'artifacts/rust'/option
            with (area/filename).open('w', encoding='utf-8') as stream:
                json.dump(cases, stream, separators=(',', ':'))
            run = subprocess.run([dotnet, 'exec', '--fx-version', '10.0.12', '--roll-forward', 'Disable',
                                  reader, '--'+option, area, mode], cwd=cwd, capture_output=True, timeout=120)
            assert run.returncode == 0, (option, run.returncode)
            return json.loads(run.stdout)

        result = invoke('product-clock', 'read', 'read.json', [dict(scope=history.HISTORY)])
        check_reader(result, checked)
        rows = db.execute('SELECT rowid,* FROM sync_entries WHERE account_scope=? ORDER BY rowid', (history.HISTORY,))
        points = batches = 0
        for cases in batched(point_cases(rows, history.COUNT), BATCH):
            result = invoke('product-source-reads', 'native', 'cases.json', cases)
            check_reader(result, checked, points=len(cases))
            points += len(cases)
            batches += 1
        assert points == history.COUNT
    for name in ('product-source-reads/csharp.db', 'product-clock/state.db'):
        assert history.read_history(cwd/'artifacts/rust'/name, scope, False) == expected
    return dict(**checked, retiredPoints=points, batches=batches,
                retiredClockUtcTicks=checkpoint.utc_ticks(RETIRED_CLOCK))


def sealed_pair(profile, profile_id, receipt, revision):
    seq = int(receipt['sequence'])
    pair = Path(receipt['directory'])
    assert pair.resolve(strict=True) == profile/f'ifw-restored-{seq:016x}'
    assert set(p.name for p in pair.iterdir()) == {'config.yaml', history.DATABASE}
    sealed = profile/'backups'/f'ifw-backup-{seq:016x}'
    manifest = sealed/'recovery.manifest'
    assert set(p.name for p in sealed.iterdir()) == {'config.yaml', 'snapshot.db', manifest.name}
    assert receipt['configSha256'] == revision
    header = b'IFWREC01' + seq.to_bytes(8, 'big') + bytes.fromhex(profile_id) + bytes([1, 7, 0, 0])
    for name, snapshot, key in [('config.yaml', 'config.yaml', 'configSha256'),
                                (history.DATABASE, 'snapshot.db', 'databaseSha256')]:
        assert history.identity(pair/name)[-1] == history.identity(sealed/snapshot)[-1] == receipt[key]
        header += (pair/name).stat().st_size.to_bytes(8, 'big') + bytes.fromhex(receipt[key])
    assert manifest.read_bytes() == header
    return pair, fixture.digest(manifest)


def trial(home, worker, schema, peer, dotnet, reader):
    report = history.trial(home, worker, schema, peer, False, False)
    assert report['historicalTextBytes'] == 143_680_000
    marker, = home.rglob(fixture.CHECKPOINT)
    profile = marker.parent
    active = profile/'active'
    media = home/'media'
    registry = home/'.local/share/immich-folder-watch-imports'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    saved = [home/'former.jpg', media/fixture.NAME, profile/'legacy-import.json',
             registry/'installed-profile-v1.json', registry/'first-import-v1.json']
    record = json.loads((profile/'legacy-import.json').read_bytes())

    def originals():
        return {p: history.identity(p) for p in [*saved, *donor.iterdir()]}

    # Reopen the private directories created by the original import.
    env = dict(PATH='/usr/bin', HOME=str(home), NO_PROXY='127.0.0.1')
    for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
                'FLATPAK_CONFIG_DIR', 'FLATPAK_SYSTEM_DIR', 'FLATPAK_USER_DIR'):
        env[key] = str(home/key.lower())

    def call(*args):
        run = subprocess.run([worker, *args], env=env, input=b'', capture_output=True, timeout=180)
        assert run.returncode == 0, (args[0], run.returncode)
        return json.loads(run.stdout)

    files = originals()
    settings = call('describe')
    revision = settings['revision']
    assert revision == report['configSha256'] == fixture.digest(active/'config.yaml')
    initial = history.seal(profile, settings['profileId'], record, revision, report['databaseBytes'])
    assert initial[2] == report['initialSeal']
    scope = hashlib.sha256((f'http://127.0.0.1:{peer.server_port}/api\n' + fixture.flow.KEY).encode()).hexdigest()
    expected = history.read_history(active/history.DATABASE, scope, False)
    digest, live, clock = expected
    assert digest == report['historicalRowsAndIdsSha256'] == HISTORY_DIGEST
    assert live[0] == report['uploadedRowId'] == history.COUNT + 1 and live[6] == 'local-id'
    assert clock[-1] == report['synchronizedAt'] == live[12]

    receipt = call('export-for-dotnet', '--expect-revision', revision)['dotnetExport']
    seq = int(receipt['sequence'])
    assert seq > initial[2]['sequence'] and receipt['lastSuccessfulSync'] == clock[-1]
    pair, manifest = sealed_pair(profile, settings['profileId'], receipt, revision)
    assert history.read_history(pair/history.DATABASE, scope, False) == expected
    checked = readback(dotnet, reader, home/'readback', pair, media, scope, settings, expected)
    assert sealed_pair(profile, settings['profileId'], receipt, revision) == (pair, manifest)
    assert history.read_history(active/history.DATABASE, scope, False) == expected
    assert fixture.digest(active/'config.yaml') == revision and files == originals()
    assert history.seal(profile, settings['profileId'], record, revision, report['databaseBytes']) == initial
    assert peer.uploads == [fixture.flow.NEW] and peer.originals == ['remote-id']
    assert peer.assets['local-id']['album'] == fixture.flow.COLLECTION and peer.assets['remote-id']['trashed']
    assert not (peer.trash or peer.creates or peer.renames or peer.removals)
    report['shippingReturn'] = dict(
        sequence=seq, configSha256=revision, manifestSha256=manifest,
        databaseSha256=receipt['databaseSha256'], databaseBytes=(pair/history.DATABASE).stat().st_size,
        rowsAndIdsMatched=True, rowId=live[0], assetId=live[6], lastSuccessfulSync=clock[-1],
        originalSealPreserved=True, uploadedBodies=len(peer.uploads), shippingReadback=checked)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('schema', type=Path)
    parser.add_argument('--dotnet', type=Path, required=True)
    parser.add_argument('--reader', type=Path, required=True)
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use an isolated loopback-only namespace and keep Python assertions enabled.')
    paths = (args.worker, args.schema, args.dotnet, args.reader)
    worker, schema, dotnet, reader = (p.resolve(strict=True) for p in paths)
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp, fixture.album_peer() as peer:
        result = trial(Path(tmp), worker, schema, peer, dotnet, reader)
    print(json.dumps(dict(workerSha256=fixture.digest(worker), schemaSha256=fixture.digest(schema),
                          dotnetSha256=fixture.digest(dotnet), **result), indent=2))


if __name__ == '__main__':
    main()
