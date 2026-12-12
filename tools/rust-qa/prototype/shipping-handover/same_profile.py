"""Return a shipping-created WAL database to its editor after a private same-ID Flatpak update."""
from contextlib import closing, ExitStack
import errno
import fcntl
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import threading
import time

from deployment_switch import REF, blocked_launch, generation_lock, stage_candidate
from flatpak_fixture import setup_command
from handover import CHECK
from observe_apphost import output
from run import APP, sha
from session import wait_for


def worker(command, *args, draft=None):
    result = subprocess.run([*command, *args], capture_output=True, text=True,
                            input=json.dumps(draft) if draft else '', timeout=45)
    assert result.returncode == 0, (args, result.stderr)
    return [json.loads(line) for line in result.stdout.splitlines()]


def rows(path, *, immutable):
    # Reading a cleanly closed WAL database through the ordinary SQLite VFS can create
    # sidecars and change what the worker sees. Only use immutable on a stopped generation.
    uri = path.as_uri() + ('?mode=ro&immutable=1' if immutable else '?mode=ro')
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        return {table: [dict(row) for row in db.execute(f'SELECT rowid, * FROM {table} ORDER BY rowid')]
                for table in CHECK['TABLES']}


def trial(root, profile, launch, exe, pins, desktop):
    fixture = runpy.run_path('/prototype/worker_flow.py')
    media = root / 'media'
    media.mkdir()
    original = media / 'from-shipping.jpg'
    added = media / 'from-rust.jpg'
    original.write_bytes(b'original uploaded from signed 3.0.4\n')
    new_content = b'new original uploaded only from Rust\n'
    expected = [original.read_bytes(), new_content]
    old_id, new_id = 'shipping-original-id', 'rust-original-id'
    profile.mkdir(parents=True)
    shell = profile.parent / 'private-prototype'
    active = shell / 'active'
    db_name = 'sync-state.db'
    update = ['flatpak', '--user', 'update', '--noninteractive', '--no-deps', '--no-related']
    command = ['flatpak', 'run', '--user', '--arch=x86_64', '--branch=master', '--filesystem=' + str(media), APP]
    roots = shell / 'qa-system-roots.pem'
    rust = [*command[:-1], '--env=SSL_CERT_FILE=' + str(roots), '--env=SSL_CERT_DIR=' + str(shell / 'qa-empty-certs'),
            APP, '--profile', str(shell)]
    old_files = exe.parents[2]
    active_deployment = old_files.parent.parent / 'active'
    assert active_deployment.resolve(strict=True) == old_files.parent
    candidate = stage_candidate(old_files)
    assert candidate != pins['ostree']
    result = dict(oldCommit=pins['ostree'], rustDeployment=candidate, workerSha256=pins['workerSha256'],
                  setup='Private test installation. Same-filesystem directory rename into and out of a product-created private profile.',
                  rustProfile=str(shell), shippingProfile=str(profile), transfers=[])
    desktop['sameProfile'] = result
    with ExitStack() as stack:
        peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), fixture['Peer']))
        peer.uploads, peer.rejected_key_requests = [], 0
        peer.upload_receipt = {'id': old_id}
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        stack.callback(thread.join)
        stack.callback(peer.shutdown)
        local = ['/worker', '--profile', str(shell)]
        draft, = worker(local, 'describe')
        # The fixture's outer /trust.pem path is hidden inside a real Flatpak. Expose
        # the same pinned public CA bundle through this app's own private directory.
        shutil.copyfile('/trust.pem', roots)
        assert sha(roots) == pins['publicRootsSha256']
        (shell / 'qa-empty-certs').mkdir()
        result['publicSystemRootsSha256'] = sha(roots)
        saved, = worker(local, 'save', draft=dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                                                  allowInsecureHttp=True, apiKey=fixture['KEY'], batchIntervalSeconds=1,
                                                  sources=[{'path': str(media), 'mode': 'uploadAll', 'extensions': ['.jpg']}]))
        shutil.copy2(active / 'config.yaml', profile / 'config.yaml')
        assert list(profile.iterdir()) == [profile / 'config.yaml']
        assert not (profile / db_name).exists()
        # O_PATH keeps the selected objects pinned without owning a reader or SQLite lock.
        def pin(path):
            fd = os.open(path, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC)
            stack.callback(os.close, fd)
            return os.fstat(fd)

        held = {name: pin(path) for name, path in [('directory', profile), ('config', profile / 'config.yaml'),
                                                   ('media', media), ('original', original)]}
        initial_yaml = sha(profile / 'config.yaml')
        old_ref = os.open(old_files / '.ref', os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        stack.callback(os.close, old_ref)
        with launch(profile, media):
            wait_for(lambda: peer.uploads == expected[:1] and
                     [r['asset_id'] for r in rows(profile / db_name, immutable=False)['sync_entries']] == [old_id],
                     35, 'No persisted first transfer by the installed shipping desktop')
            session = desktop['desktopSessions'][-1]
            assert (Path('/proc') / str(session['gui']['pid']) / 'root/app/.ref').samefile(old_files / '.ref')
            with generation_lock(old_ref) as live_lock:
                assert live_lock['errno'] in (errno.EAGAIN, errno.EACCES)
                assert live_lock['conflictingLockType'] == fcntl.F_RDLCK and live_lock['conflictingOwnerPid'] == session['sandbox']['pid']
                result['runningPredecessor'] = live_lock
            held['database'] = pin(profile / db_name)

        def verify_files(where):
            paths = dict(directory=where, config=where / 'config.yaml', media=media, original=original,
                         database=where / db_name)
            if 'added' in held:
                paths['added'] = added
            for name, path in paths.items():
                assert os.path.samestat(held[name], path.stat()), name
            assert sha(where / 'config.yaml') == initial_yaml and original.read_bytes() == expected[0]
            assert 'added' not in held or added.read_bytes() == expected[1]

        def stopped_wal(where, *, bare):
            db = where / db_name
            with db.open('rb') as source:
                assert source.read(20)[18:20] == b'\x02\x02'
            wal, shm, journal = (db.with_name(db.name + ext) for ext in ('-wal', '-shm', '-journal'))
            assert not journal.exists() and wal.exists() == shm.exists()
            assert not bare or not wal.exists()
            return {path.name: path.stat().st_size for path in (wal, shm) if path.exists()}

        verify_files(profile)
        result['afterShippingQuitCompanions'] = stopped_wal(profile, bare=True)
        if 'inspect-legacy DIRECTORY' in subprocess.check_output(['/worker', '--help'], text=True):
            originals = {p.name: (p.stat().st_ino, sha(p)) for p in (profile / 'config.yaml', profile / db_name)}
            preview, = worker(['/worker'], 'inspect-legacy', profile)
            assert preview == {'settings': {'status': 'decoded', 'watchFolders': 1},
                               'occupiedNames': ['config.yaml', db_name]}
            assert all((profile / n).stat().st_ino == inode and sha(profile / n) == digest
                       for n, (inode, digest) in originals.items())
            assert stopped_wal(profile, bare=True) == result['afterShippingQuitCompanions']
            result['shippingProfileInspection'] = preview
        before = rows(profile / db_name, immutable=True)
        result['oldRows'] = before
        old_clock, = before['sync_account_status']
        assert len(before['sync_entries']) == 1 and before['sync_entries'][0]['asset_id'] == old_id
        with generation_lock(old_ref) as lease:
            assert lease['errno'] is None
            result['predecessorLease'] = lease
            blocked_launch(command, 'blocked-before-shared-upgrade.log')
            active.rename(shell / 'initial-prototype-data')
            profile.rename(active)
            verify_files(active)
            setup_command([*update, REF])
            deployed = active_deployment.resolve(strict=True)
            assert deployed.name == candidate and sha(deployed / 'files/bin/immich-folder-watch-worker') == pins['workerSha256']
            stopped_wal(active, bare=True)
            assert rows(active / db_name, immutable=True) == before
            assert not (active / 'writer.lock').exists()
            # A selected profile must retain the worker's persistent lock. The
            # directory exchange above leaves it in the stopped prototype.
            # First verify that an incomplete exchange cannot start a scan.
            incomplete = subprocess.run([*rust, 'scan', '--checkpoint'], capture_output=True,
                                        text=True, timeout=45)
            assert incomplete.returncode != 0 and not incomplete.stdout
            assert json.loads(incomplete.stderr) == {'error': 'configuration read failed (entity not found)'}
            verify_files(active)
            assert not (active / 'writer.lock').exists() and peer.uploads == expected[:1]
            assert stopped_wal(active, bare=True) == {}
            assert rows(active / db_name, immutable=True) == before
            result['missingLockRefused'] = True
            retained = shell / 'initial-prototype-data' / 'writer.lock'
            lock_stat = pin(retained)
            retained.rename(active / 'writer.lock')
            assert os.path.samestat(lock_stat, (active / 'writer.lock').stat())
            # Observe the pre-transfer backup made at the ordinary worker entry point as
            # well as the explicitly requested post-scan generation.
            existing = set((shell / 'backups').glob('ifw-backup-*'))
            summary, completion = worker(rust, 'scan', '--checkpoint')
            assert summary['unchanged'] == 1 and not any(summary[k] for k in ('failed','pending','uploaded','downloaded')), summary
            assert peer.uploads == expected[:1]
            fresh = set((shell / 'backups').glob('ifw-backup-*')) - existing
            assert len(fresh) == 2
            pre, post = sorted(fresh)
            assert post.name == f"ifw-backup-{int(completion['checkpoint']['sequence']):016x}"
            for generation in (pre, post):
                assert sha(generation / 'config.yaml') == initial_yaml
                assert rows(generation / 'snapshot.db', immutable=True) == before
            assert sha(post / 'snapshot.db') == completion['checkpoint']['databaseSha256']
            shutil.copytree(pre, root / 'pre-rust-startup')
            result['rustFirstScan'] = summary
            result['preTransferBackup'] = dict(name=pre.name, databaseSha256=sha(pre / 'snapshot.db'), configSha256=initial_yaml)
            result['firstCheckpoint'] = completion['checkpoint']
            verify_files(active)
            assert os.path.samestat(lock_stat, (active / 'writer.lock').stat())
            settings, = worker(rust, 'describe')
            assert settings['hasApiKey'] and settings['revision'] == saved['revision']
            assert settings['sources'][0]['path'] == str(media) and settings['lastSuccessfulSync'] == old_clock['last_successful_sync_utc']
            peer.upload_receipt = {'id': new_id}
            added.write_bytes(new_content)
            held['added'] = pin(added)
            changed, = worker(rust, 'scan')
            assert changed['unchanged'] == changed['uploaded'] == 1 and not any(changed[k] for k in ('failed','pending','downloaded')), changed
            assert peer.uploads == expected
            verify_files(active)
            companions = stopped_wal(active, bare=False)
            result['afterRustQuitCompanions'] = companions
            sidecars = {name: pin(active / name) for name in companions}
            wal_name = db_name + '-wal'
            assert companions.get(wal_name, 0) > 32, 'No committed WAL frames to return'
            result['returnedWalSha256'] = sha(active / wal_name)
            after = rows(active / db_name, immutable=not companions)
            assert after['sync_entries'][0] == before['sync_entries'][0] and len(after['sync_entries']) == 2
            new_row = after['sync_entries'][1]
            assert new_row['asset_id'] == new_id and new_row['relative_path'] == added.name and new_row['source_path'] == str(media)
            new_clock, = after['sync_account_status']
            assert new_clock['account_scope'] == new_row['account_scope'] == old_clock['account_scope']
            assert CHECK['utc_ticks'](new_clock['last_successful_sync_utc']) > CHECK['utc_ticks'](old_clock['last_successful_sync_utc'])
            result['rustNewScan'], result['rustRows'] = changed, after
            with generation_lock(old_ref) as competing:
                assert competing['errno'] in (errno.EACCES, errno.EAGAIN) and competing['conflictingLockType'] == fcntl.F_WRLCK
                result['predecessorStillHeld'] = competing
            assert os.path.samestat(lock_stat, (active / 'writer.lock').stat())
            (active / 'writer.lock').rename(retained)
            assert os.path.samestat(lock_stat, retained.stat())
            result['retainedWriterLock'] = True
            active.rename(profile)
            verify_files(profile)
            for name, stat in sidecars.items():
                assert os.path.samestat(stat, (profile / name).stat()), name
            assert sha(profile / wal_name) == result['returnedWalSha256']
            main_only = root / 'main-without-returned-wal.db'
            shutil.copyfile(profile / db_name, main_only)
            main_rows = rows(main_only, immutable=True)
            result['assetIdsInMainWithoutReturnedWal'] = [r['asset_id'] for r in main_rows['sync_entries']]
            assert result['assetIdsInMainWithoutReturnedWal'] == [old_id]
        setup_command([*update, '--commit=' + pins['ostree'], REF])
        assert active_deployment.resolve(strict=True) == old_files.parent and sha(exe) == desktop['apphost']
        with launch(profile, media):
            log = Path('/qa/desktop-2.log')
            text = 'Persistent reconciliation for uploadAll queued 0 changed file(s)'
            wait_for(lambda: text in log.read_text(), 20, 'The returned shipping worker did not inventory the original directory')
            time.sleep(6)  # Cover another regular five-second sweep with the original files.
            assert peer.uploads == expected
        verify_files(profile)
        companions = stopped_wal(profile, bare=False)
        result['afterReturnQuitCompanions'] = companions
        returned = rows(profile / db_name, immutable=not companions)
        assert returned == after and peer.uploads == expected
        result['returnedRows'], result['returnedReconciliation'] = returned, text
        result['transfers'] = [dict(assetId=identifier, bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
                               for identifier, body in zip((old_id,new_id), peer.uploads, strict=True)]
        result['identities'] = {key: [st.st_dev, st.st_ino] for key, st in held.items()}
    return result
