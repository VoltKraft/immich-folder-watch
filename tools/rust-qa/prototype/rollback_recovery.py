r"""Reopen disposable copies of the interrupted Windows SQLite family with the shipped worker.

From the repository root, set ``current`` to the extracted Linux package directory
and ``results`` to its checks directory. Run the signed .NET clock reader alongside
both Rust workers and save the comparison, using the following shell commands::

    prototype=artifacts/rust/prototype
    control=$prototype/7de7cdf
    python3 -B tools/rust-qa/prototype/rollback_recovery.py \
        "$current/immich-folder-watch-worker" "$control/checks/windows-guided-handover/native-after-move-sqlite" \
        --previous "$control/extracted/immich-folder-watch-linux-x64/immich-folder-watch-worker" \
        --dotnet artifacts/flatpak-local-2.11.2/sdk/dotnet \
        --reader "$prototype/b4941a2/checks/checkpoint-reference/StorageReadback.dll" \
        > "$results/native-rollback-recovery-linux.json"

For the local Windows guest, supply both workers, the captured family and the
adjacent sync_flow.py. Each worker's REVISION.txt identifies its package when
present. The .NET clock reader is optional.
"""
import argparse
from contextlib import closing
from datetime import datetime
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import struct
import subprocess
import tempfile
import threading


FLOW = runpy.run_path(str(Path(__file__).with_name('sync_flow.py')))
DB = 'sync-state.db'
JOURNAL = DB + '-journal'
NATIVE_DIGESTS = {
    DB: 'c0e3500e8cf6ca6be481230be7c0647eba1ff894f6373caaeb74f18eed1c6075',
    JOURNAL: 'a67fa811be3b8e5fcc85a03cda9ace47db45c497adb88ebb3a068965b38f1813',
}
TABLES = ('sync_entries', 'sync_account_status', 'sync_timestamp_repairs', 'owned_albums')
DIAGNOSTIC = 'the database journal requires inspection'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def logical_digest(state):
    body = json.dumps(state, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii')
    return hashlib.sha256(body).hexdigest()


def identity(worker):
    revision = worker.with_name('REVISION.txt')
    return {'workerSha256': digest(worker), 'sourceRevision': revision.read_text().strip() if revision.exists() else None}


def family(directory):
    return {path.name: digest(path) for path in directory.glob(DB + '*') if path.is_file()}


def copy_family(source, destination):
    for name in NATIVE_DIGESTS:
        shutil.copyfile(source / name, destination / name)
    assert family(destination) == NATIVE_DIGESTS


def inventory(database):
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        version, = db.execute('PRAGMA user_version').fetchone()
        definitions = db.execute('SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name').fetchall()
        assert {name for kind, name, _, _ in definitions if kind == 'table'} == set(TABLES)
        db.row_factory = sqlite3.Row
        rows = {name: [dict(row) for row in db.execute(f'SELECT rowid, * FROM {name} ORDER BY rowid')]
                for name in TABLES}
    return {'version': version, 'schema': definitions, 'tables': rows}


def verify_capture(source, scratch):
    """Use SQLite only on a copy. Both native files are also pinned independently of the observer."""
    evidence = json.loads((source / 'evidence.json').read_bytes())
    assert family(source) == {k: v['sha256'] for k, v in evidence['files'].items()} == NATIVE_DIGESTS
    scratch.mkdir()
    copy_family(source, scratch)
    expected = inventory(scratch / DB)
    tables = expected['tables']
    assert all(not tables[name] for name in ('sync_timestamp_repairs', 'owned_albums'))
    assert len(tables['sync_entries']) == 2 and len(tables['sync_account_status']) == 1
    clock, = tables['sync_account_status']
    observed = evidence['actualPostRename']
    assert clock['last_successful_sync_utc'] == observed['clock']
    for row, name in zip(tables['sync_entries'], ('first', 'second'), strict=True):
        capture = observed['mappings'][name]
        assert row['account_scope'] == clock['account_scope']
        assert [row[k] for k in ('rowid', 'asset_id', 'relative_path', 'album_name', 'direction', 'status', 'last_synchronized_at_utc')] == [
            capture[k] for k in ('rowId', 'id', 'path', 'album', 'direction', 'status', 'synchronizedAt')]
    journal = (scratch / JOURNAL).read_bytes()
    database = (scratch / DB).read_bytes()
    magic, records, nonce, pages, sector_size, page_size = struct.unpack_from('>8sIIIII', journal)
    page, = struct.unpack_from('>I', journal, sector_size)
    assert (magic, records, pages, sector_size, page_size, page) == (bytes(8), 0, 11, 512, 4096, 11)
    assert nonce and len(database) == pages * page_size
    assert journal[sector_size + 4:] == database[(page - 1) * page_size:page * page_size]
    assert family(scratch) == NATIVE_DIGESTS
    return expected


def dotnet_clocks(dotnet, reader, database, state, root):
    """Exercise the signed .NET 3.0.4 SqliteSyncStateStore on a complete private copy."""
    core = reader.with_name('ImmichFolderWatch.Core.dll')
    assert digest(core) == '22fd3d96b18f11a6bd018a3d378cbf7903140e1aed5bee2eb5a39c9a730a8e03'
    area = root / 'artifacts/rust/clock'
    area.mkdir(parents=True)
    for suffix in ('', '-journal', '-wal', '-shm'):
        member = database.with_name(database.name + suffix)
        if member.exists():
            shutil.copyfile(member, area / ('state.db' + suffix))
    (area / 'qa.marker').write_text('ifw-account-clock-v1', encoding='ascii')
    clocks = state['tables']['sync_account_status']
    (area / 'read.json').write_text(json.dumps([{'scope': row['account_scope']} for row in clocks]), encoding='utf-8')
    run = subprocess.run([dotnet, 'exec', '--fx-version', '10.0.12', '--roll-forward', 'Disable', reader,
                          '--product-clock', area, 'read'], cwd=root, text=True, capture_output=True, timeout=30, check=True)
    report = json.loads(run.stdout)
    expected = []
    for row in clocks:
        stamp = row['last_successful_sync_utc']
        delta = datetime.fromisoformat(stamp[:19]) - datetime(1, 1, 1)
        expected.append((delta.days * 86400 + delta.seconds) * 10_000_000 + int(stamp[20:27]))
    assert report['values'] == expected and report['core'] == digest(core)
    assert report['runtime'] == '10.0.12' and report['assembly'] == digest(reader)
    return report


def invoke(argv, env, *args, payload=None):
    return subprocess.run([*argv, *args], env=env, input=json.dumps(payload) if payload else '',
                          capture_output=True, text=True, encoding='utf-8', timeout=60)


def compare(worker, source, root, env, server, expected, refusal, reader, *, completed_commit=False):
    profile = root / 'profile'
    media = root / 'watch'
    media.mkdir(parents=True)
    argv = [str(worker), '--profile', str(profile)]
    first = invoke(argv, env, 'describe')
    assert first.returncode == 0, first.stderr
    draft = dict(json.loads(first.stdout), serverUrl=f'http://127.0.0.1:{server.server_port}/api',
                 apiKey=FLOW['KEY'], allowInsecureHttp=True,
                 sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}])
    saved = invoke(argv, env, 'save', payload=draft)
    assert saved.returncode == 0, saved.stderr
    live = profile / 'active'
    copy_family(source, live)
    if completed_commit:
        # Issue a real write and commit while preserving the original logical contents.
        with closing(sqlite3.connect(live / DB)) as db, db:
            album, = db.execute('SELECT album_name FROM sync_entries WHERE rowid=1').fetchone()
            db.execute('UPDATE sync_entries SET album_name=? WHERE rowid=1', (album + ' control',))
            db.execute('UPDATE sync_entries SET album_name=? WHERE rowid=1', (album,))
        assert family(live).keys() == {DB} and inventory(live / DB) == expected
    before = len(server.uploads)
    reports = []
    if refusal:
        for _ in range(2):
            refused = invoke(argv, env, 'scan')
            assert refused.returncode == 1 and not refused.stdout and json.loads(refused.stderr)['error'] == DIAGNOSTIC, (refused.stdout, refused.stderr)
            assert family(live) == NATIVE_DIGESTS and len(server.uploads) == before
            reports.append(json.loads(refused.stderr))
        return {**identity(worker), 'refusals': reports, 'preservedFamily': family(live)}

    for index, uploads in enumerate((0, 0, 1, 0)):
        if index == 2:
            (media / 'new.jpg').write_bytes(FLOW['NEW'])
        run = invoke(argv, env, 'scan', '--checkpoint')
        assert run.returncode == 0, (index, run.stdout, run.stderr)
        report, sealed = map(json.loads, run.stdout.splitlines())
        assert report['uploaded'] == uploads and report['downloaded'] == report['pending'] == report['failed'] == 0, report
        state = inventory(live / DB)
        sequence = int(sealed['checkpoint']['sequence'])
        backup = profile / 'backups' / f'ifw-backup-{sequence:016x}' / 'snapshot.db'
        assert digest(backup) == sealed['checkpoint']['databaseSha256'] and inventory(backup) == state
        if index < 2:
            assert state == expected and len(server.uploads) == before
        else:
            assert server.uploads[before:] == [FLOW['NEW']] and server.assets['local-id']['bytes'] == (media / 'new.jpg').read_bytes()
            assert state['version'] == expected['version'] and state['schema'] == expected['schema']
            for name in TABLES:
                rows = state['tables'][name]
                assert [r for r in rows if r['account_scope'] == expected['tables']['sync_account_status'][0]['account_scope']] == expected['tables'][name]
                assert len(rows) == len(expected['tables'][name]) + int(name in ('sync_entries', 'sync_account_status'))
            new, = [r for r in state['tables']['sync_entries'] if r['asset_id'] == 'local-id']
            assert new['source_path'] == str(media) and new['relative_path'] == 'new.jpg'
            if index == 2:
                after_upload = state
            else:
                assert state == after_upload
        reports.append(dict(uploaded=report['uploaded'], downloaded=report['downloaded'], failed=report['failed'],
                            checkpoint=sealed['checkpoint']['databaseSha256'], logicalSha256=logical_digest(state),
                            tableCounts={k: len(v) for k, v in state['tables'].items()}))
    result = {**identity(worker), 'scans': reports, 'postRecoveryFamily': family(live), 'independentUploadSha256': digest(media / 'new.jpg')}
    if reader:
        result['shippingReadback'] = dotnet_clocks(*reader, live / DB, state, root / 'shipping')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('family', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--expect-refusal', action='store_true', help='record the two early exits of the original worker')
    parser.add_argument('--dotnet', type=Path)
    parser.add_argument('--reader', type=Path)
    args = parser.parse_args()
    if bool(args.reader) != bool(args.dotnet) or (args.previous and args.expect_refusal):
        parser.error('Supply --dotnet and --reader together, and choose one previous-worker comparison.')
    reference = (args.dotnet.resolve(strict=True), args.reader.resolve(strict=True)) if args.reader else None
    source = args.family.resolve(strict=True)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    with tempfile.TemporaryDirectory(prefix='ifw-rollback-') as temp, ThreadingHTTPServer(('127.0.0.1', 0), FLOW['Peer']) as peer:
        root = Path(temp).resolve()
        home = root / 'private-home'
        home.mkdir()
        env.update(HOME=str(home), LOCALAPPDATA=str(home / 'local'), XDG_CONFIG_HOME=str(home / 'config'), XDG_DATA_HOME=str(home / 'data'))
        expected = verify_capture(source, root / 'reference')
        result = {'source': NATIVE_DIGESTS, 'capture': expected, 'captureLogicalSha256': logical_digest(expected)}
        if reference:
            result['shippingOriginal'] = dotnet_clocks(*reference, root / 'reference' / DB, expected, root / 'shipping-original')
        peer.albums, peer.assets, peer.uploads = {}, {}, []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            result['completedCommit'] = compare(args.worker.resolve(strict=True), source, root / 'committed',
                                               env, peer, expected, False, None, completed_commit=True)
            if args.previous:
                result['previous'] = compare(args.previous.resolve(strict=True), source, root / 'previous', env, peer, expected, True, None)
            key = 'previous' if args.expect_refusal else 'recovery'
            result[key] = compare(args.worker.resolve(strict=True), source, root / 'current', env, peer, expected, args.expect_refusal, reference)
        finally:
            peer.shutdown()
            thread.join()
        assert family(source) == NATIVE_DIGESTS
        result['originalPreserved'] = True
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
