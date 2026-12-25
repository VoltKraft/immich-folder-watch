"""Switch an installed Flatpak profile to the ordinary portable Rust desktop."""
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import threading
import tempfile

from flatpak_fixture import setup_command
from handover import CHECK
from import_flush import trial as flush_trial
from observe_apphost import output
from run import sha
from same_profile import rows, worker
from session import wait_for


def stopped_rows(database):
    # Reopen a copy of the complete stopped family so reading WAL-only commits
    # does not change the evidence's SHM or create a missing companion.
    with tempfile.TemporaryDirectory() as work:
        for path in database.parent.glob(database.name + '*'):
            shutil.copyfile(path, Path(work) / path.name)
        return rows(Path(work) / database.name, immutable=False)


def desktop_run(root, tag, script, *args, environment=None, timeout=150):
    runtime = Path('/tmp') / (tag + '-runtime')
    runtime.mkdir(mode=0o700)
    env = dict(os.environ if environment is None else environment, XDG_RUNTIME_DIR=str(runtime), XDG_SESSION_TYPE='wayland', XDG_CURRENT_DESKTOP='GNOME',
               GSETTINGS_BACKEND='keyfile', GIO_USE_VFS='local', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon')
    for key in ('DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS', 'DBUS_SYSTEM_BUS_ADDRESS'):
        env.pop(key, None)
    with (root / (tag + '.log')).open('x') as log:
        subprocess.run(['dbus-run-session', '--config-file=/usr/share/dbus-1/session.conf', '--', '/usr/bin/python3',
                        '-B', '/prototype/shipping-handover/' + script, *args], env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=timeout)


def resume_interrupted(root, profile, clock, previous=False):
    """Reserve a real staged import before its first publication or worker start."""
    stage = 'resume-previous' if previous else 'resume'
    home = Path('/tmp') / ('guided-' + stage + '-home')
    donor = home / profile.relative_to(Path.home())
    shutil.copytree(profile, donor)
    data = home/'.local/share'
    data.mkdir(mode=0o700, parents=True)
    env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(data), XDG_CONFIG_HOME=str(home/'.config'))
    source_files = {p.name: (p.stat().st_ino, sha(p)) for p in (donor/'config.yaml', donor/'sync-state.db')}
    base = data/'immich-folder-watch-imported'
    dest = base.with_name(base.name + '-2')
    registry = data/'immich-folder-watch-imports'
    claim = registry/'installed-profile-v1.json'
    default = data/'immich-folder-watch-prototype'
    subprocess.run(['/worker', '--profile', default, 'describe'], capture_output=True, check=True, env=env)
    cmd = ['/worker', '--profile', dest, 'import-legacy', donor]
    fault = dict(env, LD_PRELOAD='/import-flush.so', IFW_TEST_FLUSH_DIRECTORY=str(registry),
                 IFW_TEST_FLUSH_WITNESS=str(claim), LC_ALL='C')
    originating_worker = '/legacy-stage-worker' if previous else cmd[0]
    cut = subprocess.run([originating_worker, *cmd[1:]], capture_output=True, env=fault, timeout=20)
    assert cut.returncode and 'os error 5' in json.loads(cut.stderr)['error']
    record = json.loads(claim.read_bytes())
    assert ('stagedDatabase' in record) == (not previous)
    pending = dest.with_name(record['stagingName'])
    identity = pending.stat()
    assert not dest.exists() and json.loads((pending/'legacy-import.json').read_bytes()) == record
    state = pending/'active/sync-state.db'
    original = state.with_suffix('.retained')
    state.rename(original)
    try:
        missing = subprocess.run(cmd, env=env, capture_output=True, timeout=15)
        assert missing.returncode and not missing.stdout and not dest.exists() and not state.exists()
    finally:
        original.rename(state)
    foreign = default/'active/sync-state.db'
    state.rename(original)
    try:
        shutil.copyfile(foreign, state)
        assert sha(state) != sha(original)
        refused_offer = subprocess.run(['/worker', 'select-profile', '--offer-import'], env=env, capture_output=True, timeout=15)
        assert refused_offer.returncode and not refused_offer.stdout and not dest.exists()
        assert str(pending) in json.loads(refused_offer.stderr)['error']
        wrong = subprocess.run(cmd, env=env, capture_output=True, timeout=15)
        assert wrong.returncode and not wrong.stdout and not dest.exists() and sha(state) == sha(foreign)
    finally:
        original.replace(state)
    with state.open('r+b') as staged_db:
        # Change only the SQLite application ID in this synthetic, unopened file.
        staged_db.seek(68)
        application_id = staged_db.read(4)
        assert len(application_id) == 4
        try:
            staged_db.seek(68)
            staged_db.write(bytes([application_id[0] ^ 1]) + application_id[1:])
            staged_db.flush()
            changed = subprocess.run(cmd, env=env, capture_output=True, timeout=15)
            assert changed.returncode and not changed.stdout and not dest.exists()
        finally:
            staged_db.seek(68)
            staged_db.write(application_id)
    desktop_run(root, 'guide-session-' + stage, 'guided_import.py', str(root), str(donor), str(base),
                stage, environment=env)
    result = json.loads((root/('guided-' + stage + '.json')).read_bytes())
    assert os.path.samestat(identity, dest.stat()) and not pending.exists()
    assert result['clock'].endswith(clock) and result['receiptSha256'] == sha(claim)
    assert json.loads((dest/'legacy-import.json').read_bytes()) == record
    assert source_files == {p.name: (p.stat().st_ino, sha(p)) for p in (donor/'config.yaml', donor/'sync-state.db')}
    return dict(result, interrupted=json.loads(cut.stderr)['error'], missingStageDatabase=json.loads(missing.stderr)['error'],
                changedStageDatabase=json.loads(changed.stderr)['error'], differentDatabase=json.loads(wrong.stderr)['error'],
                refusedOfferForDifferentDatabase=json.loads(refused_offer.stderr)['error'])


def trial(root, profile, launch, ref, pins):
    fixture = runpy.run_path('/prototype/worker_flow.py')
    media = root / 'media'
    media.mkdir()
    original = media / 'shipping.jpg'
    added = media / 'rust.jpg'
    original.write_bytes(b'original uploaded by the signed desktop\n')
    profile.mkdir(mode=0o700, parents=True)
    config, state = profile / 'config.yaml', profile / 'sync-state.db'
    guided = {}
    data = Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local/share'))
    base = data / 'immich-folder-watch-imported'
    # The guided case preserves a file occupying the first suggestion.
    destination = base.with_name(base.name + '-2') if pins.get('guidedImport') else root / 'portable profile'
    rust = ['/worker', '--profile', str(destination)]
    active = destination / 'active'
    refused = {}

    def reject(stage, target=destination):
        process = subprocess.run(['/worker', '--profile', target, 'import-legacy', profile],
                                 text=True, capture_output=True, timeout=15)
        assert process.returncode != 0 and not target.exists(), (stage, process.returncode)
        assert fixture['KEY'] not in process.stdout + process.stderr
        refused[stage] = json.loads(process.stderr)['error']
        return refused[stage]

    def retained_source(where=profile):
        return {p.name: (p.stat().st_ino, sha(p)) for p in (where / config.name, where / state.name)}

    def wait_shipping_transfer(originals, asset_ids, previous=None):
        bodies = [p.read_bytes() for p in originals]
        def committed():
            if peer.uploads != bodies:
                return None
            observed = rows(state, immutable=False)
            clocks = observed['sync_account_status']
            if [r['asset_id'] for r in observed['sync_entries']] != asset_ids or len(clocks) != 1:
                return None
            # The shipping worker commits the mapping before its account clock.
            if previous is not None:
                assert clocks[0]['account_scope'] == previous['account_scope']
                if CHECK['utc_ticks'](clocks[0]['last_successful_sync_utc']) <= CHECK['utc_ticks'](previous['last_successful_sync_utc']):
                    return None
            return observed
        return wait_for(committed, 35, f'The signed desktop did not persist the mapping and transfer clock for {asset_ids[-1]}')

    def guide(stage):
        desktop_run(root, 'guide-session-' + stage, 'guided_import.py', str(root), str(profile), str(base), stage)
        guided[stage] = json.loads((root / ('guided-' + stage + '.json')).read_bytes())
        assert retained_source() == initial and rows(state, immutable=True) == initial_rows

    with ExitStack() as stack:
        peer_type = fixture['Peer']
        if pins.get('desktopExport'):
            from desktop_export import NAME, export_peer
            peer_type = export_peer(peer_type, root)
        peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), peer_type))
        peer.uploads, peer.rejected_key_requests = [], 0
        peer.upload_receipt = {'id': 'shipping-id'}
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        stack.callback(thread.join)
        stack.callback(peer.shutdown)
        seed = root / 'seed'
        setup = ['/worker', '--profile', str(seed)]
        draft, = worker(setup, 'describe')
        settings = dict(
            draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
            apiKey=fixture['KEY'], batchIntervalSeconds=1,
            sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
        if pins.get('importFileLogs'):
            settings['logging'] = dict(draft['logging'], target='file', logDirectory='logs')
        if pins.get('desktopExport'):
            settings.update(maxAttempts=1, fileReadyTimeoutSeconds=4)
        saved, = worker(setup, 'save', draft=settings)
        seeded = (seed / 'active/config.yaml').read_bytes()
        token = f"path: '{media}'".encode()
        assert seeded.count(token) == 1
        # A hand-written relative path in a legitimate .NET configuration must
        # continue to resolve against the shipping directory on both desktops.
        relative = os.path.relpath(media, profile)
        config.write_bytes(b'# Preserve this shipping configuration comment.\n' +
                           seeded.replace(token, f"path: '{relative}'".encode()))
        assert not state.exists()
        with launch(profile, media):
            wait_shipping_transfer([original], ['shipping-id'])
            reject('running')
        log_check = {}
        if pins.get('importFileLogs'):
            selected = profile / 'logs'
            day, = selected.glob('immich-folder-watch-[0-9]*.log')
            assert day.stat().st_size and not day.read_bytes().startswith(b'Immich Folder Watch prototype activity')
            shipping_upload = f'Upload succeeded for {original} (Album: , AssetId: shipping-id).'
            assert day.read_text().count(shipping_upload) == 1
            log_check = dict(shippingName=day.name, shippingInode=day.stat().st_ino, shippingSha256=sha(day),
                             shippingUpload=shipping_upload)
        assert sorted(p.name for p in profile.glob('sync-state.db*')) == ['sync-state.db']
        initial = retained_source()
        initial_rows = rows(state, immutable=True)
        clock, = initial_rows['sync_account_status']
        reject('installedAfterQuit')
        if pins.get('guidedImport'):
            guide('installed')
        setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', ref])
        assert not output(['flatpak', '--user', 'list', '--app', '--columns=ref'])
        assert retained_source() == initial

        # A configured watcher must retain its old transfer rows. Neither missing
        # nor quarantined state can be admitted as a fresh empty database.
        held_db = profile.parent / 'database-held-by-test'
        quarantined = profile / 'sync-state.db.corrupt-20261130'
        state.rename(held_db)
        assert 'no synchronization database' in reject('configuredWithoutDatabase')
        assert not state.exists() and sha(held_db) == initial[state.name][1]
        held_db.rename(quarantined)
        assert 'quarantined' in reject('quarantinedDatabase')
        assert not state.exists() and sha(quarantined) == initial[state.name][1]
        quarantined.rename(state)
        unsafe = root / 'group-writable'
        private = unsafe / 'private'
        private.mkdir(mode=0o700, parents=True)
        unsafe.chmod(0o770)
        error = reject('writableAncestor', private / 'destination')
        assert 'trusted directory ancestors' in error and str(unsafe) in error
        assert not list(private.iterdir()) and not list(root.glob('ifw-import-*'))
        assert not (Path.home() / '.local/share/immich-folder-watch-imports/installed-profile-v1.json').exists()
        assert retained_source() == initial and rows(state, immutable=True) == initial_rows

        fresh_profile = None
        if pins.get('ordinaryLaunch'):
            # Retain this fresh profile as an independent control under another data root.
            clean_data = root / 'first launch before import'
            clean_data.mkdir(mode=0o700)
            clean_env = dict(os.environ, XDG_DATA_HOME=str(clean_data))
            default = clean_data / 'immich-folder-watch-prototype'
            clean = json.loads(subprocess.check_output(['/worker', 'describe'], env=clean_env))
            assert not clean['sources'] and (default / 'active/config.yaml').is_file()
            assert (default / 'active/sync-state.db').is_file()
            fresh_profile = {p.name: sha(p) for p in (default/'active/config.yaml', default/'active/sync-state.db')}

        flushes = flush_trial(profile)
        if pins.get('guidedImport'):
            guide('confirm')
            assert guided['confirm']['clock'].endswith(clock['last_successful_sync_utc'])
            receipt = {'importedProfile': json.loads((destination/'legacy-import.json').read_bytes()), 'via': 'desktop'}
        else:
            receipt, = worker(rust, 'import-legacy', profile)
            assert not receipt['alreadyImported']
        original_dir = destination.stat()
        if pins.get('guidedImport'):
            guided['resume'] = resume_interrupted(root, profile, clock['last_successful_sync_utc'])
            if pins.get('legacyStageWorkerSha256'):
                guided['resumePrevious'] = resume_interrupted(root, profile, clock['last_successful_sync_utc'], previous=True)
            assert guided['installed']['separateDefault'] == guided['confirm']['separateDefault']
        else:
            # Reconstruct the durable-reservation point immediately before the final
            # rename. Only the identity named in that reservation may be published.
            stage_name = receipt['importedProfile']['stagingName']
            assert stage_name.startswith('ifw-import-') and Path(stage_name).name == stage_name
            pending = destination.with_name(stage_name)
            assert not pending.exists()
            destination.rename(pending)
            destination.mkdir(mode=0o700)
            occupied = destination / 'unrelated.txt'
            occupied.write_bytes(b'preserve this occupied destination')
            conflict = subprocess.run([*rust, 'import-legacy', profile], capture_output=True, timeout=15)
            assert conflict.returncode != 0 and occupied.read_bytes() == b'preserve this occupied destination'
            assert os.path.samestat(original_dir, pending.stat()) and retained_source() == initial
            occupied.unlink()
            destination.rmdir()
        resumed, = worker(rust, 'import-legacy', profile)
        assert resumed['alreadyImported'] and resumed['importedProfile'] == receipt['importedProfile']
        assert os.path.samestat(original_dir, destination.stat())
        if not pins.get('guidedImport'):
            assert not pending.exists()
        assert sha(active / 'config.yaml') == initial[config.name][1]
        assert not config.samefile(active / 'config.yaml') and not state.samefile(active / state.name)
        assert rows(active / state.name, immutable=not (active / 'sync-state.db-wal').exists()) == initial_rows
        imported, = worker(rust, 'describe')
        assert imported['hasApiKey'] and imported['revision'] == initial[config.name][1]
        assert imported['sources'] == [dict(saved['sources'][0], path=relative)]
        assert imported['lastSuccessfulSync'] == clock['last_successful_sync_utc']
        # The editor resolves relative YAML paths against the original installed
        # settings directory even though it writes the independent working copy.
        inside = profile / 'held-private-folder'
        inside.mkdir(mode=0o700)
        protected = {}
        for spelling in (str(inside), '.'):
            draft = dict(imported, sources=[dict(imported['sources'][0], path=spelling)])
            bad_save = subprocess.run([*rust, 'save'], input=json.dumps(draft), text=True, capture_output=True, timeout=15)
            assert bad_save.returncode != 0 and not bad_save.stdout
            diagnostic = json.loads(bad_save.stderr)['error']
            assert 'separate directories' in diagnostic, diagnostic
            assert sha(active / 'config.yaml') == imported['revision'] and retained_source() == initial
            assert rows(active / state.name, immutable=not (active / 'sync-state.db-wal').exists()) == initial_rows
            assert not list(inside.iterdir()) and peer.uploads == [original.read_bytes()]
            protected[spelling] = diagnostic
        repeat, = worker(rust, 'import-legacy', profile)
        assert repeat['alreadyImported'] and repeat['importedProfile'] == receipt['importedProfile']
        other = root / 'second portable profile'
        duplicate = subprocess.run(['/worker', '--profile', other, 'import-legacy', profile], capture_output=True, timeout=15)
        assert duplicate.returncode != 0 and not other.exists() and retained_source() == initial
        peer.upload_receipt = {'id': 'rust-id'}
        desktop_run(root, 'gnome-session', 'import_desktop.py', str(destination), str(added),
                    *(['--ordinary-launch'] if pins.get('ordinaryLaunch') else []),
                    *(['--guided-import'] if pins.get('guidedImport') else []),
                    *(['--disable-login-before-return'] if pins.get('ordinaryLaunch') and
                       (pins.get('repeatImport') or pins.get('desktopExport')) else []))
        gui = json.loads((root / 'gnome.json').read_bytes())
        assert gui['guiSha256'] == pins['desktopSha256'] and gui['workerSha256'] == pins['workerSha256']
        if log_check:
            report, = worker(rust, 'logs')
            assert report['viewer'] == {'target': 'file', 'directory': str(selected)}, report['viewer']
            assert day.stat().st_ino == log_check['shippingInode'] and sha(day) == log_check['shippingSha256']
            rust_day, = selected.glob('immich-folder-watch-rust-*.log')
            assert rust_day.name == day.name.replace('watch-', 'watch-rust-', 1) and not rust_day.samefile(day)
            lines = rust_day.read_text()
            assert 'Worker: Scan finished. Uploaded 1,' in lines and 'Worker: Folder monitoring stopped.' in lines
            assert fixture['KEY'] not in lines and not (active / 'logs').exists()
            rust_upload = f'Upload succeeded for {added} (Album: , AssetId: rust-id).'
            assert lines.count(rust_upload) == 1 and log_check['shippingUpload'] not in lines
            assert sum(line.endswith(rust_upload) for line in report['activity']) == 1
            log_check.update(rustName=rust_day.name, rustInode=rust_day.stat().st_ino, rustSha256AfterGui=sha(rust_day),
                             directory=report['viewer']['directory'], originalUnchanged=True, rustUpload=rust_upload)
        assert peer.uploads == [original.read_bytes(), added.read_bytes()]
        after = rows(active / state.name, immutable=not (active / 'sync-state.db-wal').exists())
        assert after['sync_entries'][0] == initial_rows['sync_entries'][0]
        assert [row['asset_id'] for row in after['sync_entries']] == ['shipping-id', 'rust-id']
        latest, = after['sync_account_status']
        assert latest['account_scope'] == clock['account_scope']
        assert CHECK['utc_ticks'](latest['last_successful_sync_utc']) > CHECK['utc_ticks'](clock['last_successful_sync_utc'])
        if pins.get('ordinaryLaunch'):
            assert gui['sessions'][0]['clock'].endswith(clock['last_successful_sync_utc'])
            assert gui['sessions'][1]['clock'].endswith(latest['last_successful_sync_utc'])
        assert retained_source() == initial and rows(state, immutable=True) == initial_rows
        again, = worker(rust, 'import-legacy', profile)
        assert again == repeat and rows(active / state.name, immutable=not (active / 'sync-state.db-wal').exists()) == after
        originals = [original, added]
        if pins.get('desktopExport'):
            peer.upload_receipt = {'id': 'final-export-id'}
            desktop_run(root, 'gnome-desktop-export', 'desktop_export.py', str(root), str(destination), str(media))
            recovery = json.loads((root / 'desktop-export.json').read_bytes())
            originals.append(media / NAME)
            assert peer.uploads == [p.read_bytes() for p in originals]
            old_rows, after = after, stopped_rows(active / state.name)
            assert after['sync_entries'][:-1] == old_rows['sync_entries']
            assert after['sync_entries'][-1]['asset_id'] == 'final-export-id'
            latest, = after['sync_account_status']
            assert CHECK['utc_ticks'](latest['last_successful_sync_utc']) > CHECK['utc_ticks'](recovery['clockBefore'])
        else:
            summary, checkpoint = worker(rust, 'scan', '--checkpoint')
            assert summary['unchanged'] == 2 and not any(summary[k] for k in ('failed', 'pending', 'uploaded', 'downloaded'))
            generation = checkpoint['checkpoint']
            restored, = worker(rust, 'restore-copy', generation['sequence'])
            recovery = restored['restoredCopy']
            assert all(recovery[key] == generation[key] for key in ('sequence', 'profileId', 'configSha256', 'databaseSha256'))
        copy = Path(recovery['directory'])
        assert copy.parent == destination and sha(copy / config.name) == initial[config.name][1]
        assert sha(copy / state.name) == recovery['databaseSha256'] and rows(copy / state.name, immutable=True) == after
        assert retained_source() == initial
        if log_check:
            assert day.stat().st_ino == log_check['shippingInode'] and sha(day) == log_check['shippingSha256']
            assert rust_day.stat().st_ino == log_check['rustInode']
            log_check['rustSha256'] = sha(rust_day)
        # Installer operations and both writers are stopped in this private desktop.
        # Prepare both exported files before replacing the entire retired directory.
        if pins.get('repeatImport'):
            old_selection = json.loads(subprocess.check_output(['/worker', 'select-profile']))['selection']
            login_entry = Path(os.environ.get('XDG_CONFIG_HOME', Path.home()/'.config'))/'autostart/immich-folder-watch-prototype.desktop'
            assert not login_entry.exists()
        prior = profile.with_name('before-rust-import')
        stage = profile.with_name('from-rust-checkpoint')
        shutil.copytree(copy, stage)
        assert not prior.exists() and rows(stage / state.name, immutable=True) == after
        profile.rename(prior)
        stage.rename(profile)
        assert retained_source(prior) == initial and rows(prior / state.name, immutable=True) == initial_rows
        shutil.copytree(prior, root / 'retired-source')
        media_ids = {p.name: (p.stat().st_ino, sha(p)) for p in originals}
        setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', '--bundle', '/original.flatpak'])
        blocked = subprocess.run([*rust, 'scan'], text=True, capture_output=True, timeout=15)
        assert blocked.returncode != 0 and 'Flatpak' in json.loads(blocked.stderr)['error']
        returned = after
        returned_files = list(originals)
        with launch(profile, media):
            wait_for(lambda: 'Persistent reconciliation for uploadAll queued 0 changed file(s)' in Path('/qa/desktop-2.log').read_text(),
                     20, 'The reinstalled desktop did not reconcile the post-transfer generation')
            if pins.get('repeatImport') or pins.get('desktopExport'):
                third = media / 'shipping-return.jpg'
                peer.upload_receipt = {'id': 'shipping-return-id'}
                third.write_bytes(b'Third original uploaded by the returning signed desktop.\n')
                originals.append(third)
                expected_ids = [r['asset_id'] for r in after['sync_entries']] + ['shipping-return-id']
                returned = wait_shipping_transfer(originals, expected_ids, previous=latest)
                assert returned['sync_entries'][:-1] == after['sync_entries']
            # Removing the deployment can leave its sandbox and synchronization worker alive.
            # A different runtime has no access to the first desktop's Flatpak inventory.
            setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', ref])
            assert not output(['flatpak', '--user', 'list', '--app', '--columns=ref'])
            other_runtime = Path('/tmp/other-logon-runtime')
            other_runtime.mkdir(mode=0o700)
            other_env = dict(os.environ, XDG_RUNTIME_DIR=str(other_runtime))
            seen = subprocess.check_output(['flatpak', 'ps', '--columns=application'], text=True, env=other_env)
            assert not seen.strip() and 'io.github.voltkraft.immich-folder-watch' in output(['flatpak', 'ps', '--columns=application'])
            still_live = subprocess.run([*rust, 'scan'], text=True, capture_output=True, env=other_env, timeout=15)
            assert still_live.returncode != 0 and 'still running' in json.loads(still_live.stderr)['error']
        assert rows(state, immutable=not (profile / 'sync-state.db-wal').exists()) == returned
        assert media_ids == {p.name: (p.stat().st_ino, sha(p)) for p in returned_files}
        assert peer.uploads == [p.read_bytes() for p in originals]
        stale = subprocess.run([*rust, 'scan'], text=True, capture_output=True, timeout=15)
        assert stale.returncode != 0 and 'changed since handover' in json.loads(stale.stderr)['error']
        repeated = None
        if pins.get('repeatImport'):
            from repeat_import import stopped_profile, tree_files, tree_signature
            previous_files, donor_files = stopped_profile(active), stopped_profile(profile)
            before_files = tree_files(destination)
            previous_tree = tree_signature(destination, before_files)
            receipt_sha = sha(destination / 'legacy-import.json')
            peer.upload_receipt = {'id': 'rust-repeat-id'}
            fourth = media / 'rust-repeat.jpg'
            desktop_run(root, 'gnome-repeat-import', 'repeat_import.py', str(root), str(profile), str(destination),
                        str(fourth), pins['repeatImport'], *(r['asset_id'] for r in returned['sync_entries']), timeout=240)
            repeated = json.loads((root / 'repeat-import.json').read_bytes())
            assert stopped_profile(active) == previous_files and sha(destination / 'legacy-import.json') == receipt_sha
            assert stopped_profile(profile) == donor_files and stopped_rows(state) == returned
            if pins['repeatImport'] == 'updated':
                new_active = Path(repeated['destination']) / 'active'
                final = rows(new_active / state.name, immutable=not (new_active / 'sync-state.db-wal').exists())
                assert final['sync_entries'][:-1] == returned['sync_entries']
                assert final['sync_entries'][-1]['asset_id'] == 'rust-repeat-id'
                assert repeated['initialClock'].endswith(returned['sync_account_status'][0]['last_successful_sync_utc'])
                assert repeated['reopenedClock'].endswith(final['sync_account_status'][0]['last_successful_sync_utc'])
                assert sha(new_active/config.name) == sha(config)
                originals.append(fourth)
                repeated['newRows'] = final
                queued = subprocess.run(['/worker', '--profile', destination, '--expect-profile', old_selection, 'describe'],
                                        capture_output=True, timeout=15)
                assert queued.returncode and not queued.stdout
                repeated['staleLoginRefused'] = json.loads(queued.stderr)['error']
            assert peer.uploads == [p.read_bytes() for p in originals]
            assert stopped_rows(active / state.name) == after
            current_files = tree_files(destination)
            if pins['repeatImport'] == 'updated':
                from successor_reservation import verify_index, verify_offline, verify_reservation
                assert 'active/settings-transactions' not in before_files
                assert current_files.pop('active/settings-transactions')[1] == repeated['retirementFenceSha256']
                successor = Path(repeated['destination']) / 'legacy-import.json'
                assert sha(successor) == repeated['successorClaimSha256']
                repeated['reservationSha256'] = verify_reservation(
                    current_files, pins['workerSha256'], receipt['importedProfile'],
                    json.loads(successor.read_bytes()), destination)
                verify_index(pins['workerSha256'], old_selection, repeated['reservationSha256'],
                             repeated['indexBefore'], repeated['indexAfter'])
                if repeated['indexBefore']:
                    verify_offline(repeated['offlineReservations'])
            assert current_files == before_files and tree_signature(destination, current_files) == previous_tree
            repeated.update(previousProfile=previous_files, previousTree=previous_tree, updatedDonor=donor_files, returnedRows=returned,
                            loginDisabledAtReturn=not login_entry.exists())
    return dict(importReceipt=receipt, rejections=refused, directoryFlushes=flushes, refusedSavedSourceInDonor=protected, guided=guided,
                identicalRepeat=True, refusedSecondCopy=True, defaultBeforeImport=fresh_profile,
                refusedScanAfterReinstall=True, refusedOtherRuntimeAfterUninstall=True, before=initial_rows, importedAfterRestart=after,
                sourceAfterRustExit=initial, interruptedRenameRecovered=True, occupiedDestinationPreserved=True,
                refusedAfterDonorChanged=True, shippingReopenedPostTransferRows=True, gnome=gui,
                restoredCheckpoint=recovery, relativeShippingPath=relative, originalMedia=media_ids, fileLogs=log_check,
                ordinaryUploadBodies=[sha(p) for p in originals], returnedRows=returned, repeatImport=repeated)
