"""Reopen four captured SQLite writes after process loss using the ordinary packaged worker.

Pass the worker and the ea8b464 capture directory. Use --expect-refusal for an
old worker or --previous to compare an old and a current package. Optionally
pass --dotnet and --reader for the signed shipping account-clock comparison.
--native-spill interrupts a new transaction in a disposable local process.
Keep rollback_recovery.py and sync_flow.py beside this script on a guest DVD.
"""
import argparse
import hashlib
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

qa = runpy.run_path(str(Path(__file__).with_name('rollback_recovery.py')))
digest, inventory, logical_digest = qa['digest'], qa['inventory'], qa['logical_digest']
DB, JOURNAL = qa['DB'], qa['JOURNAL']
FLOW = qa['FLOW']
CAPTURE_RECEIPT = 'cd25bf3c6edfc25314400ab6ea0d94cbc432df7517f6dece54ea5e54ad38c030'
NAMES = {'sensitive-insert', 'sensitive-replace', 'insensitive-insert', 'insensitive-replace'}


def read_pair(capture, target, entry):
    """Copy the two captured files after verifying the original observer's hashes."""
    for suffix, key in [('', 'modifiedMain'), ('-journal', 'hotJournal')]:
        source = capture / ('state.db' + suffix)
        assert digest(source) == entry[key]
        shutil.copyfile(source, target / (DB + suffix))
    assert qa['family'](target) == {DB: entry['modifiedMain'], JOURNAL: entry['hotJournal']}


def sqlite_reference(capture, directory, entry):
    directory.mkdir()
    read_pair(capture, directory, entry)
    with (directory / JOURNAL).open('rb') as journal:
        assert journal.read(8) == bytes.fromhex('d9d505f920a163d7')
    assert entry['modifiedMain'] != entry['original']
    with closing(sqlite3.connect(directory / DB)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
    assert qa['family'](directory) == {DB: entry['original']}
    return inventory(directory / DB)


def interrupt_writer(seed, target, session, env, peer):
    """Stop a real isolated SQLite process after a cache spill dirties committed pages."""
    target.mkdir()
    original = target / 'before.db'
    shutil.copyfile(seed, original)
    old_time = '2024-02-29T05:04:05.1234567+00:00'
    with closing(sqlite3.connect(original)) as db, db:
        rows = [(hashlib.sha256(f'spill-{i}'.encode('ascii')).hexdigest(), old_time) for i in range(384)]
        db.executemany('INSERT INTO sync_account_status VALUES (?, ?)', rows)
    state = inventory(original)
    expected = digest(original)
    argv, profile, _ = session
    live = profile / 'active'
    main, journal = live / DB, live / JOURNAL
    yaml = digest(live / 'config.yaml')
    ready = target / 'writer-ready.json'
    shutil.copyfile(original, main)
    child = """
import json, pathlib, sqlite3, sys
conn = sqlite3.connect(sys.argv[1])
conn.execute('PRAGMA synchronous=FULL')
conn.execute('PRAGMA cache_size=3')
conn.execute('BEGIN IMMEDIATE')
changed = conn.execute("UPDATE sync_account_status SET last_successful_sync_utc='2034-02-28T05:04:05.1234567+00:00'").rowcount
pathlib.Path(sys.argv[2]).write_text(json.dumps({'updated':changed,'sqlite':sqlite3.sqlite_version}))
sys.stdin.buffer.read(1)
conn.rollback()
"""
    with subprocess.Popen([sys.executable, '-I', '-c', child, main, ready], stdin=subprocess.PIPE) as writer:
        try:
            deadline = time.monotonic() + 30
            while not ready.exists():
                if writer.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError('SQLite writer did not reach its cache spill.')
                time.sleep(.025)
            interrupted = qa['family'](live)
            assert interrupted[DB] != expected and JOURNAL in interrupted
            original_identity = main.stat().st_ino
            assert original_identity and not peer.uploads
            before = set((profile / 'backups').glob('*'))
            denied = qa['invoke'](argv, env, 'scan')
            assert denied.returncode == 1 and not denied.stdout and writer.poll() is None, (denied.stderr, denied.stdout)
            busy = json.loads(denied.stderr)['error']
            assert busy and not peer.uploads and digest(live / 'config.yaml') == yaml
            assert original_identity == main.stat().st_ino and qa['family'](live) == interrupted
            assert set((profile / 'backups').glob('*')) == before
        finally:
            if writer.poll() is None:
                writer.kill()
            writer.wait(timeout=10)
        assert writer.returncode != 0
    assert original_identity == main.stat().st_ino and qa['family'](live) == interrupted
    shutil.copyfile(main, target / 'state.db')
    shutil.copyfile(journal, target / 'state.db-journal')
    dirty = json.loads(ready.read_bytes())
    raw = journal.read_bytes()
    magic = bytes.fromhex('d9d505f920a163d7')
    sector = int.from_bytes(raw[20:24], 'big')
    page = int.from_bytes(raw[24:28], 'big')
    assert sector in (512, 1024, 2048, 4096, 8192, 16384, 32768, 65536) and page == 4096
    headers = [i for i in range(0, len(raw), sector) if raw[i:i + 8] == magic]
    assert len(headers) > 1 and headers[0] == 0
    last = headers[-1]
    records = int.from_bytes(raw[last + 8:last + 12], 'big')
    end = last + sector + records * (page + 8)
    tail = (end + sector - 1) // sector * sector
    assert raw[tail:tail + 12] == bytes(12) and len(raw) >= tail + sector
    assert dirty['updated'] == len(state['tables']['sync_account_status']) == 386
    return state, dict(original=expected, modifiedMain=digest(main), hotJournal=digest(journal)), dict(
        childExit=writer.returncode, dirtyAccounts=dirty['updated'], sqlite=dirty['sqlite'],
        activeWriterRefusal=busy, originalDatabaseId=str(original_identity), activeFamilyPreserved=True,
        publishedHeaders=len(headers), finalUnpublishedHeaderOffset=tail, journalBytes=len(raw),
        sectorSize=sector, pageSize=page)


def shipping_reference(dotnet, source, expected, scratch):
    report = qa['dotnet_clocks'](*dotnet, source, expected, scratch)
    # The shipping store's initialization is writable. Compare every resulting
    # row and index against SQLite's replay on a different physical copy.
    assert inventory(scratch / 'artifacts/rust/clock/state.db') == expected
    return report


def prepare(worker, root, env, peer):
    media, profile = root / 'media', root / 'profile'
    media.mkdir(parents=True)
    argv = [str(worker), '--profile', str(profile)]
    first = qa['invoke'](argv, env, 'describe')
    assert first.returncode == 0, first.stderr
    draft = dict(json.loads(first.stdout), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                 allowInsecureHttp=True, apiKey=FLOW['KEY'],
                 sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}])
    saved = qa['invoke'](argv, env, 'save', payload=draft)
    assert saved.returncode == 0, saved.stderr
    return argv, profile, media


def refuse(worker, root, capture, entry, env, peer, *, session=None):
    argv, profile, _ = session or prepare(worker, root, env, peer)
    live = profile / 'active'
    if session is None:
        read_pair(capture, live, entry)
    before = qa['family'](live)
    assert before == {DB: entry['modifiedMain'], JOURNAL: entry['hotJournal']}
    yaml = digest(live / 'config.yaml')
    attempts = []
    for _ in range(2):
        run = qa['invoke'](argv, env, 'scan')
        assert run.returncode == 1 and not run.stdout
        error = json.loads(run.stderr)
        assert error == {'error': qa['DIAGNOSTIC']} and not peer.uploads
        assert qa['family'](live) == before and digest(live / 'config.yaml') == yaml
        attempts.append(error)
    return dict(qa['identity'](worker), attempts=attempts, preservedFamily=before)


def retained_pair(backups, entry):
    """Find both original byte streams together, outside the writable database family."""
    folder, = [p for p in backups.glob('ifw-rollback-*') if p.is_dir()]
    files = {entry['modifiedMain']: folder / 'original.db', entry['hotJournal']: folder / 'original.journal'}
    for expected, file in files.items():
        assert not file.is_symlink() and digest(file) == expected
    return {sha: str(file.relative_to(backups)) for sha, file in files.items()}


def check_new_mapping(state, baseline, media):
    assert (state['schema'], state['version']) == (baseline['schema'], baseline['version'])
    for name, before in baseline['tables'].items():
        rows = state['tables'][name]
        assert rows[:len(before)] == before
        assert len(rows) == len(before) + int(name in ('sync_account_status', 'sync_entries'))
    row = state['tables']['sync_entries'][-1]
    clock = state['tables']['sync_account_status'][-1]
    assert row['source_path'] == str(media) and row['relative_path'] == 'after-recovery.jpg'
    assert row['asset_id'] == 'local-id' and clock['account_scope'] == row['account_scope']
    assert clock['last_successful_sync_utc'] == row['last_synchronized_at_utc']


def scan(worker, root, capture, entry, baseline, env, peer, reader, *, healthy=False, session=None):
    argv, profile, media = session or prepare(worker, root, env, peer)
    live, backups = profile / 'active', profile / 'backups'
    if session is None:
        read_pair(capture, live, entry)
    assert qa['family'](live) == {DB: entry['modifiedMain'], JOURNAL: entry['hotJournal']}
    if healthy:
        with closing(sqlite3.connect(live / DB)) as db:
            assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert qa['family'](live) == {DB: entry['original']}
    yaml = digest(live / 'config.yaml')
    peer.assets, peer.uploads = {}, []
    starts = []
    # The reference donor has one tombstone due in 2024. Ordinary scans clean
    # it up, while the initial sealed generation must still contain all four rows.
    expired, = [r for r in baseline['tables']['sync_entries'] if r['status'] == 1]
    assert (expired['relative_path'], expired['tombstone_expires_at_utc']) == (
        'removed.jpg', '2024-02-29T03:06:05.1234567+00:00')
    scans_baseline = dict(baseline, tables=dict(baseline['tables'],
        sync_entries=[r for r in baseline['tables']['sync_entries'] if r != expired]))
    first_startup = None
    after_upload = None
    original_files = None
    for index, expected_uploads in enumerate((0, 0, 1, 0)):
        if index == 2:
            (media / 'after-recovery.jpg').write_bytes(FLOW['NEW'])
        run = qa['invoke'](argv, env, 'scan', '--checkpoint')
        assert run.returncode == 0, (index, run.stderr, run.stdout)
        observed, stopped = map(json.loads, run.stdout.splitlines())
        assert observed['uploaded'] == expected_uploads and observed['downloaded'] == observed['failed'] == observed['pending'] == 0
        assert digest(live / 'config.yaml') == yaml
        state = inventory(live / DB)
        receipt = stopped['checkpoint']
        generation = backups / f"ifw-backup-{int(receipt['sequence']):016x}"
        snapshot = generation / 'snapshot.db'
        assert inventory(snapshot) == state and digest(snapshot) == receipt['databaseSha256']
        assert digest(generation / 'config.yaml') == receipt['configSha256'] == yaml
        assert (generation / 'recovery.manifest').is_file()
        if index < 2:
            assert state == scans_baseline and not peer.uploads
            if index == 0:
                original_snapshots = [p for p in backups.glob('ifw-backup-*/snapshot.db')
                                      if p != snapshot and inventory(p) == baseline]
                first, = original_snapshots
                assert (first.parent / 'recovery.manifest').is_file()
                assert digest(first.parent / 'config.yaml') == yaml
                first_startup = dict(path=str(first.relative_to(backups)), databaseSha256=digest(first),
                                     logicalSha256=logical_digest(baseline))
        else:
            assert peer.uploads == [FLOW['NEW']] and peer.assets['local-id']['bytes'] == (media / 'after-recovery.jpg').read_bytes()
            check_new_mapping(state, scans_baseline, media)
            if index == 2:
                after_upload = state
            else:
                assert state == after_upload
        if not healthy:
            files = retained_pair(backups, entry)
            if index:
                assert files == original_files
            original_files = files
        starts.append(dict(uploaded=observed['uploaded'], downloaded=observed['downloaded'], failed=observed['failed'],
                           pending=observed['pending'], logicalSha256=logical_digest(state), checkpoint=receipt))
    result = dict(qa['identity'](worker), starts=starts, beforeFirstScan=first_startup, expiredTombstoneRowid=expired['rowid'],
                  retainedPair=original_files, yamlSha256=yaml,
                  originalSha256=digest(media / 'after-recovery.jpg'), assetId=after_upload['tables']['sync_entries'][-1]['asset_id'])
    if reader:
        result['shippingAfterTransfer'] = shipping_reference(reader, live / DB, after_upload, root / 'shipping')
    return result


def compare_starts(capture, root, entry, worker, previous, reader, env, peer, expect_refusal, session=None):
    root.mkdir()
    baseline = sqlite_reference(capture, root / 'sqlite', entry)
    result = dict(referenceSha256=entry['original'], logicalSha256=logical_digest(baseline),
                  modifiedMain=entry['modifiedMain'], hotJournal=entry['hotJournal'],
                  tables={name: len(rows) for name, rows in baseline['tables'].items()})
    if reader:
        result['shippingOriginal'] = shipping_reference(reader, capture / 'state.db', baseline, root / 'shipping')
    peer.uploads, peer.assets = [], {}
    if previous or expect_refusal:
        result['previous'] = refuse(previous or worker, root / 'old', capture, entry, env, peer,
                                    session=session if expect_refusal else None)
    # A fully recovered comparison copy exercises the same seed data and
    # expected expiry through a conventional startup.
    result['healthyControl'] = scan(worker, root / 'healthy', capture, entry, baseline, env, peer, reader, healthy=True)
    if not expect_refusal:
        result['current'] = scan(worker, root / 'current', capture, entry, baseline, env, peer, reader, session=session)
    assert digest(capture / 'state.db') == entry['modifiedMain']
    assert digest(capture / 'state.db-journal') == entry['hotJournal']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('captures', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--expect-refusal', action='store_true')
    mode.add_argument('--previous', type=Path)
    parser.add_argument('--dotnet', type=Path)
    parser.add_argument('--reader', type=Path)
    parser.add_argument('--native-spill', action='store_true', help='also kill a native SQLite writer after cache spill')
    parser.add_argument('--retain-native', type=Path, help='keep that synthetic raw family in a new directory')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.retain_native and (not args.native_spill or args.retain_native.exists()):
        parser.error('--retain-native needs --native-spill and a new destination.')
    if bool(args.dotnet) != bool(args.reader):
        parser.error('Supply --dotnet and --reader together.')
    reader = (args.dotnet.resolve(strict=True), args.reader.resolve(strict=True)) if args.dotnet else None
    captures = args.captures.resolve(strict=True)
    receipt = captures / 'verified.json'
    assert digest(receipt) == CAPTURE_RECEIPT
    reference = json.loads(receipt.read_bytes())
    assert set(reference['cases']) == NAMES
    worker = args.worker.resolve(strict=True)
    previous = args.previous.resolve(strict=True) if args.previous else None
    result = dict(package=qa['identity'](worker), captureRevision=reference['commit'], captureReceipt=CAPTURE_RECEIPT,
                  sqlite=sqlite3.sqlite_version, cases={})
    with tempfile.TemporaryDirectory(prefix='ifw-hot-journal-') as name, ThreadingHTTPServer(('127.0.0.1', 0), FLOW['Peer']) as peer:
        home = Path(name).resolve()
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        env.update(HOME=str(home), LOCALAPPDATA=str(home/'local'), XDG_CONFIG_HOME=str(home/'settings'),
                   XDG_DATA_HOME=str(home/'data'), NO_PROXY='127.0.0.1')
        peer.albums = {}
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            for case, entry in reference['cases'].items():
                assert entry['signal'] == 9 and entry['recovered'] == entry['original']
                report = compare_starts(captures / case / 'interrupted', home / case, entry, worker,
                                        previous, reader, env, peer, args.expect_refusal)
                assert report['tables'] == {'sync_entries': 4, 'sync_account_status': 2,
                                            'sync_timestamp_repairs': 1, 'owned_albums': 2}
                result['cases'][case] = report
            if args.native_spill:
                capture = home / 'native-spill'
                session = prepare(worker, home / 'native-live', env, peer)
                peer.uploads, peer.assets = [], {}
                baseline, entry, boundary = interrupt_writer(home / 'sensitive-replace' / 'sqlite' / DB,
                                                              capture, session, env, peer)
                record = compare_starts(capture, home / 'native', entry, worker, previous, reader,
                                        env, peer, args.expect_refusal, session)
                assert record['logicalSha256'] == logical_digest(baseline)
                record['boundary'] = boundary
                if args.retain_native:
                    shutil.copytree(capture, args.retain_native)
                    assert digest(args.retain_native / 'before.db') == entry['original']
                    assert digest(args.retain_native / 'state.db') == entry['modifiedMain']
                    assert digest(args.retain_native / 'state.db-journal') == entry['hotJournal']
                result['nativeSpill'] = record
        finally:
            peer.shutdown()
            thread.join()
    assert digest(receipt) == CAPTURE_RECEIPT
    payload = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(payload, encoding='utf-8')
    else:
        print(payload, end='')


if __name__ == '__main__':
    main()
