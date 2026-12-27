"""Fill a private Linux tmpfs during recovery, then reopen the same profile.

Use --expect-incomplete-seal for the 1b217e4 reference package. It leaves
an unsealed snapshot after exhausting space while writing the config or manifest.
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
import subprocess
import sys
import tempfile
import threading

qa = runpy.run_path(str(Path(__file__).with_name('hot_journal_recovery.py')))


def free_bytes(path):
    stat = os.statvfs(path)
    return stat.f_bavail * stat.f_frsize


def archived_capture(captures):
    reference = json.loads((captures / 'verified.json').read_bytes())
    assert qa['digest'](captures / 'verified.json') == qa['CAPTURE_RECEIPT']
    case = 'sensitive-replace'
    entry = reference['cases'][case]
    capture = captures / case / 'interrupted'
    return capture, entry, dict(receipt=qa['CAPTURE_RECEIPT'], case=case)


def fresh_capture(worker, root, peer):
    """Produce a separate hot journal from the checked-in synthetic Linux database."""
    fixture = Path(__file__).resolve().parents[3] / 'rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql'
    seed = root / 'seed.db'
    with closing(sqlite3.connect(seed)) as db:
        db.executescript(fixture.read_text(encoding='utf-8'))
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), XDG_CONFIG_HOME=str(root / 'config'), XDG_DATA_HOME=str(root / 'data'),
               NO_PROXY='127.0.0.1')
    session = qa['prepare'](worker, root / 'writer', env, peer)
    peer.uploads, peer.assets = [], {}
    capture = root / 'fresh'
    baseline, entry, boundary = qa['interrupt_writer'](seed, capture, session, env, peer)
    report = qa['compare_starts'](capture, root / 'replay', entry, worker, None, None,
                                  env, peer, False, session)
    assert report['logicalSha256'] == qa['logical_digest'](baseline)
    return capture, entry, dict(syntheticSql=qa['digest'](fixture), spill=boundary, replay=report)


def trial(worker, capture, entry, volume, scratch, peer, free, expected_member, strace, padded_yaml, incomplete_seal):
    expected = qa['sqlite_reference'](capture, scratch / 'sqlite', entry)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(scratch), XDG_CONFIG_HOME=str(scratch / 'config'),
               XDG_DATA_HOME=str(scratch / 'data'), NO_PROXY='127.0.0.1')
    argv, profile, media = qa['prepare'](worker, volume / 'trial', env, peer)
    live = profile / 'active'
    backups = profile / 'backups'
    qa['read_pair'](capture, live, entry)
    family = qa['qa']['family'](live)
    if padded_yaml:
        config = live / 'config.yaml'
        with config.open('ab') as saved:
            missing = padded_yaml - saved.tell()
            assert missing >= 3
            saved.write(b'\n#' + b'x' * (missing - 3) + b'\n')
    config_hash = qa['digest'](live / 'config.yaml')
    main_id = (live / qa['DB']).stat().st_ino
    (media / 'after-recovery.jpg').write_bytes(qa['FLOW']['NEW'])
    filler = volume / 'reservation'
    with filler.open('xb') as f:
        os.posix_fallocate(f.fileno(), 0, free_bytes(volume) - free)
    before = free_bytes(volume)
    assert before == free
    refusals = []
    peer.assets, peer.uploads = {}, []
    for attempt in (1, 2):
        prior = set(backups.iterdir())
        trace = scratch / f'attempt-{attempt}.trace'
        remain = free_bytes(volume)
        stopped = subprocess.run([strace, '-f', '-qq', '-yy', '-s', '0', '-e',
                                  'trace=write,pwrite64,fsync,fdatasync', '-o', trace, *argv, 'scan', '--checkpoint'],
                                 env=env, capture_output=True, text=True, timeout=30)
        assert stopped.returncode == 1 and not stopped.stdout and not peer.uploads, (stopped.stdout, stopped.stderr)
        failures = [line for line in trace.read_text().splitlines() if 'ENOSPC' in line and str(backups) in line]
        assert failures, (remain, stopped.stderr)
        expected_failure = expected_member
        if attempt == 2 and expected_member == 'original.journal':
            expected_failure = 'snapshot.partial-journal'
        if attempt == 2 and incomplete_seal:
            expected_failure = 'snapshot.partial'
        assert any('/' + expected_failure + '>' in line for line in failures), (failures, stopped.stderr)
        assert qa['qa']['family'](live) == family and qa['digest'](live / 'config.yaml') == config_hash
        assert main_id == (live / qa['DB']).stat().st_ino
        assert not list(backups.glob('*/snapshot.partial*')) and not list(backups.glob('ifw-rollback-*'))
        added = {path.name: {file.name: file.stat().st_size for file in sorted(path.iterdir())}
                 for path in sorted(set(backups.iterdir()) - prior)}
        if attempt == 1 and (expected_member == 'original.journal' or incomplete_seal):
            folder, = added
            members = added[folder]
            assert qa['inventory'](backups / folder / 'snapshot.db') == expected
            if expected_member == 'original.journal':
                assert set(members) == {'config.yaml', 'snapshot.db', 'recovery.manifest'}
                assert qa['digest'](backups / folder / 'config.yaml') == config_hash
            elif expected_member == 'config.yaml':
                assert set(members) == {'config.yaml', 'snapshot.db'} and 0 < members['config.yaml'] < padded_yaml
                assert free_bytes(volume) == 0
            else:
                assert set(members) == {'config.yaml', 'snapshot.db', 'recovery.partial'}
                assert members['recovery.partial'] == 0 and free_bytes(volume) == 0
        else:
            assert not added and free_bytes(volume) == remain, (added, remain, free_bytes(volume))
        refusals.append(dict(available=remain, availableAfterFailure=free_bytes(volume), exit=stopped.returncode,
                             diagnostic=json.loads(stopped.stderr), trace=failures, retainedGenerations=added))
    filler.unlink()
    after = free_bytes(volume)
    outcomes = []
    for uploads in (1, 0):
        proc = qa['qa']['invoke'](argv, env, 'scan', '--checkpoint')
        assert proc.returncode == 0, (expected_member, free, uploads, refusals, proc.stderr, proc.stdout,
                                      qa['qa']['family'](live), list(backups.glob('*')), after)
        activity, sealed = map(json.loads, proc.stdout.splitlines())
        assert activity['uploaded'] == uploads and activity['failed'] == activity['pending'] == 0
        assert peer.uploads == [qa['FLOW']['NEW']]
        assert (live / qa['DB']).stat().st_ino == main_id and qa['digest'](live / 'config.yaml') == config_hash
        receipt = sealed['checkpoint']
        generation = backups / f"ifw-backup-{int(receipt['sequence']):016x}"
        snapshot = generation / 'snapshot.db'
        assert qa['digest'](snapshot) == receipt['databaseSha256']
        assert qa['digest'](generation / 'config.yaml') == receipt['configSha256'] == config_hash
        assert (generation / 'recovery.manifest').is_file()
        state = qa['inventory'](live / qa['DB'])
        assert qa['inventory'](snapshot) == state
        if uploads:
            expired, = [r for r in expected['tables']['sync_entries'] if r['status'] == 1]
            after_expiry = dict(expected, tables=dict(expected['tables'],
                                sync_entries=[r for r in expected['tables']['sync_entries'] if r != expired]))
            qa['check_new_mapping'](state, after_expiry, media)
            saved_state = state
        else:
            assert state == saved_state
        outcomes.append(activity['uploaded'])
    baseline = [p for p in backups.glob('ifw-backup-*/snapshot.db')
                if (p.parent / 'recovery.manifest').is_file() and qa['inventory'](p) == expected]
    assert baseline and all(qa['digest'](p.parent / 'config.yaml') == config_hash for p in baseline)
    archives = [p for p in backups.glob('ifw-rollback-*') if (p / 'original.journal').is_file()
                and qa['digest'](p / 'original.journal') == family[qa['JOURNAL']]
                and qa['digest'](p / 'original.db') == family[qa['DB']]]
    assert len(archives) == 1
    return dict(availableAtStart=before, availableAfterRelease=after, refusals=refusals,
                fullTarget=expected_member, preservedOriginals=family, sameMainInode=main_id,
                uploadsAfterRecovery=outcomes, rawArchive=archives[0].name, sealedBeforeExpiry=len(baseline),
                logicalAfterUpload=qa['logical_digest'](saved_state))


def mounted_trials(args, strace):
    worker = args.worker.resolve(strict=True)
    volume = args.mounted_root / 'volume'
    assert volume.is_mount() and free_bytes(volume) == 4 * 1024 * 1024
    caps = next(line.split()[1] for line in Path('/proc/self/status').read_text().splitlines() if line.startswith('CapEff:'))
    assert int(caps, 16) == 0
    results = {}
    with ThreadingHTTPServer(('127.0.0.1', 0), qa['FLOW']['Peer']) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        peer.albums = {}
        thread.start()
        try:
            if args.fresh:
                capture, entry, source = fresh_capture(worker, args.mounted_root, peer)
                # After the snapshot, YAML, manifest and raw main file,
                # leave just four KiB for the retained journal.
                main_kib, remainder = divmod((capture / 'state.db').stat().st_size, 1024)
                assert not remainder
                retention, config, manifest, padding = 2 * main_kib + 12, main_kib + 64, main_kib + 128, 128
            else:
                capture, entry, source = archived_capture(args.captures.resolve(strict=True))
                retention, config, manifest, padding = 96, 64, 76, 32
            for label, kib, target, yaml_kib in [
                ('staging', 16, 'snapshot.partial', 0),
                ('retention', retention, 'original.journal', 0),
                ('sealing-config', config, 'config.yaml', 128),
                ('sealing-manifest', manifest, 'recovery.partial', padding),
            ]:
                scratch = args.mounted_root / (label + '-reference')
                scratch.mkdir()
                with tempfile.TemporaryDirectory(dir=volume, prefix=label + '-') as name:
                    results[label] = trial(worker, capture, entry, Path(name), scratch, peer, kib * 1024,
                                           target, strace, yaml_kib * 1024, args.expect_incomplete_seal and yaml_kib > 0)
        finally:
            peer.shutdown()
            thread.join()
    print(json.dumps(dict(worker=qa['qa']['identity'](worker), straceSha256=qa['digest'](strace),
                          uid=os.geteuid(), effectiveCaps=caps, expectIncompleteSeal=args.expect_incomplete_seal,
                          source=source, cases=results), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('captures', type=Path, nargs='?', help='original ea8b464 capture directory')
    source.add_argument('--fresh', action='store_true', help='interrupt a local SQLite writer on synthetic data')
    parser.add_argument('--strace', type=Path, default=shutil.which('strace'), help='local strace executable')
    parser.add_argument('--expect-incomplete-seal', action='store_true', help='reproduce partial generations left by 1b217e4')
    parser.add_argument('--private-namespaces', nargs=2, help=argparse.SUPPRESS)
    parser.add_argument('--mounted-root', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.fresh and args.expect_incomplete_seal:
        parser.error('Use the historical captures with the old reference package.')
    if not args.strace:
        parser.error('Supply --strace when strace is unavailable on PATH.')
    strace = Path(args.strace).resolve(strict=True)
    ids = [os.readlink('/proc/self/ns/' + name) for name in ('mnt', 'net')]
    if not args.private_namespaces:
        if os.geteuid() == 0:
            parser.error('Run as an ordinary desktop user.')
        subprocess.run(['unshare', '--user', '--map-current-user', '--keep-caps', '--mount', '--propagation', 'private', '--net',
                        sys.executable, '-IB', __file__, *sys.argv[1:], '--private-namespaces', *ids], check=True)
        return
    assert os.geteuid() != 0 and all(a != b for a, b in zip(ids, args.private_namespaces, strict=True))
    if args.mounted_root:
        mounted_trials(args, strace)
        return
    subprocess.run(['ip', 'link', 'set', 'lo', 'up'], check=True)
    with tempfile.TemporaryDirectory(prefix='ifw-hot-space-') as name:
        volume = Path(name) / 'volume'
        volume.mkdir()
        subprocess.run(['mount', '-t', 'tmpfs', '-o', 'size=4m,mode=0700,nodev,nosuid,noexec',
                        'tmpfs', volume], check=True)
        try:
            subprocess.run(['setpriv', '--bounding-set=-all', '--ambient-caps=-all', '--inh-caps=-all',
                            '--no-new-privs', sys.executable, '-IB', __file__, *sys.argv[1:],
                            '--mounted-root', name], check=True)
        finally:
            subprocess.run(['umount', volume], check=True)


if __name__ == '__main__':
    main()
