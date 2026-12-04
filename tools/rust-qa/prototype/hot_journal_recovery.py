"""Reopen four captured SQLite writes after process loss using the ordinary packaged worker.

Pass the worker and the ea8b464 capture directory. Use --expect-refusal for an
old worker or --previous to compare an old and a current package. Optionally
pass --dotnet and --reader for the signed shipping account-clock comparison.
Keep rollback_recovery.py and sync_flow.py beside this script on a guest DVD.
"""
import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import tempfile
import threading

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
    assert entry['modifiedMain'] != entry['original'] and entry['signal'] == 9
    with closing(sqlite3.connect(directory / DB)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
    assert qa['family'](directory) == {DB: entry['original']} and entry['recovered'] == entry['original']
    state = inventory(directory / DB)
    counts = {name: len(rows) for name, rows in state['tables'].items()}
    assert counts == {'sync_entries': 4, 'sync_account_status': 2, 'sync_timestamp_repairs': 1, 'owned_albums': 2}
    return state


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


def refuse(worker, root, capture, entry, env, peer):
    argv, profile, _ = prepare(worker, root, env, peer)
    live = profile / 'active'
    read_pair(capture, live, entry)
    before = qa['family'](live)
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
    targets = {entry['modifiedMain'], entry['hotJournal']}
    pairs = {}
    for folder in [backups, *(p for p in backups.rglob('*') if p.is_dir())]:
        matches = {}
        for file in folder.iterdir():
            if file.is_file():
                sha = digest(file)
                if sha in targets:
                    matches[sha] = str(file.relative_to(backups))
        if matches.keys() == targets:
            pairs[str(folder.relative_to(backups))] = matches
    assert len(pairs) == 1, ('retained hot journal pair', pairs)
    return next(iter(pairs.values()))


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


def scan(worker, root, capture, entry, baseline, env, peer, reader, *, healthy=False):
    argv, profile, media = prepare(worker, root, env, peer)
    live, backups = profile / 'active', profile / 'backups'
    read_pair(capture, live, entry)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('captures', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--expect-refusal', action='store_true')
    mode.add_argument('--previous', type=Path)
    parser.add_argument('--dotnet', type=Path)
    parser.add_argument('--reader', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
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
                where = home / case
                where.mkdir()
                capture = captures / case / 'interrupted'
                state = sqlite_reference(capture, where / 'sqlite', entry)
                record = dict(referenceSha256=entry['original'], logicalSha256=logical_digest(state),
                              modifiedMain=entry['modifiedMain'], hotJournal=entry['hotJournal'],
                              tables={key: len(rows) for key, rows in state['tables'].items()})
                if reader:
                    record['shippingOriginal'] = shipping_reference(reader, capture / 'state.db', state, where / 'shipping')
                peer.uploads, peer.assets = [], {}
                if previous or args.expect_refusal:
                    record['previous'] = refuse(previous or worker, where / 'old', capture, entry, env, peer)
                # Prove independently that the input schema, paths and seeded data are
                # readable by the worker once SQLite has completed a conventional rollback.
                record['healthyControl'] = scan(worker, where / 'healthy', capture, entry, state, env, peer, reader, healthy=True)
                if not args.expect_refusal:
                    record['current'] = scan(worker, where / 'current', capture, entry, state, env, peer, reader)
                for suffix, key in [('', 'modifiedMain'), ('-journal', 'hotJournal')]:
                    assert digest(capture / ('state.db' + suffix)) == entry[key]
                result['cases'][case] = record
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
