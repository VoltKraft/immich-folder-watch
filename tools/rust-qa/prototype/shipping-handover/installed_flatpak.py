"""Update the signed deployment to the actual Rust bundle and inspect admission and return."""
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import threading

from deployment_switch import REF, REPO, REMOTE, blocked_launch, generation_lock
from flatpak_fixture import setup_command
from observe_apphost import output
from run import APP, sha
from same_profile import rows, worker
from session import wait_for

# This released test input predates the in-sandbox migration guidance.
ORIGINAL_CONTROL = '586672dc641344e18cb2c77f3a27145ecac719c47cf524d011eb1db235e8c80d'


def portable_round_trip(root, profile, peer, before, donor):
    """Keep the original data on uninstall, import it and export the new transfer for .NET."""
    from import_profile import desktop_run

    setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', REF])
    assert not output(['flatpak', '--user', 'list', '--app', '--columns=ref']) and donor() == before
    inventories = (['flatpak', 'list', '--app', '--columns=application'], ['flatpak', 'ps', '--columns=application'])
    def retired():
        return all(APP not in output(cmd).splitlines() for cmd in inventories)
    if not retired():
        print('Flatpak inventories just after uninstall:', [output(cmd) for cmd in inventories], flush=True)
        wait_for(retired, 18, 'The same-ID deployment or a running Flatpak instance is still visible')
    portable = ['/worker']
    selection, = worker(portable, 'select-profile', '--offer-import')
    offer = selection['importOffer']
    assert Path(offer['source']) == profile
    destination = Path(offer['destination'])
    receipt, = worker([*portable, '--profile', str(destination)], 'import-legacy', str(profile), '--expect-offer', offer['token'])
    selected, = worker(portable, 'select-profile')
    assert selected['selection'] == receipt['selection'] and selected['path'] == str(destination)
    added = root / 'media' / 'added in Rust.jpg'
    peer.upload_receipt = {'id': 'portable-rust-id'}
    desktop_run(root, 'portable-handover', 'import_desktop.py', str(destination), str(added))
    gui = json.loads((root / 'gnome.json').read_bytes())
    assert len(gui['sessions']) == 2 and gui['sessions'][0]['clock'].endswith(
        before['rows']['sync_account_status'][0]['last_successful_sync_utc'])
    assert donor() == before
    *_, sealed = worker(portable, 'export-for-dotnet')
    export = sealed['dotnetExport']
    pair = Path(export['directory'])
    assert pair.parent == destination and sha(pair / 'config.yaml') == export['configSha256']
    assert sha(pair / 'sync-state.db') == export['databaseSha256']
    snapshot = rows(pair / 'sync-state.db', immutable=True)
    assert snapshot['sync_entries'][:-1] == before['rows']['sync_entries']
    assert snapshot['sync_entries'][-1]['asset_id'] == 'portable-rust-id'
    assert gui['sessions'][1]['clock'].endswith(snapshot['sync_account_status'][0]['last_successful_sync_utc'])
    assert peer.uploads[-1:] == [added.read_bytes()] and len(peer.uploads) == 2 and donor() == before
    prior = profile.with_name('before-portable')
    stage = profile.with_name('return-from-portable')
    shutil.copytree(pair, stage)
    profile.rename(prior)
    stage.rename(profile)
    assert sha(prior / 'sync-state.db') == before['databaseSha256'] and (prior / 'sync-state.db').stat().st_ino == before['databaseInode']
    setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', REMOTE, REF])
    return dict(imported=str(destination), gui=gui, export=export, rows=snapshot), added


def trial(root, profile, launch, predecessor, pins, report):
    package = pins['installedFlatpak']
    if pins.get('guardedFlatpakUpdater'):
        assert output(['ostree', f'--repo={REPO}', 'rev-parse', REF]) == pins['ostree'] != package['commit']
    else:
        setup_command(['flatpak', 'build-import-bundle', str(REPO), '/candidate.flatpak'])
        assert output(['ostree', f'--repo={REPO}', 'rev-parse', REF]) == package['commit'] != pins['ostree']
    update = ['flatpak', '--user', 'update', '--noninteractive', '--no-deps', '--no-related']
    run = ['flatpak', 'run', '--user']
    rust = [*run, '--command=immich-folder-watch-worker', REF]
    media = root/'media'
    media.mkdir()
    original, returned = media/'before update.jpg', media/'after return.jpg'
    original.write_bytes(b'First original from the signed desktop\n')
    profile.mkdir(mode=0o700, parents=True)
    config, database = profile/'config.yaml', profile/'sync-state.db'
    fixture = runpy.run_path('/prototype/worker_flow.py')
    result = report['installedFlatpakTrial'] = dict(shippingCommit=pins['ostree'], rustCommit=package['commit'])
    old_files = predecessor.parents[2]
    with ExitStack() as stack:
        peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), fixture['Peer']))
        peer.uploads, peer.rejected_key_requests, peer.upload_receipt = [], 0, {'id':'signed-first-id'}
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        stack.callback(thread.join)
        stack.callback(peer.shutdown)
        seed = root/'seed'
        generate = ['/worker', '--profile', str(seed)]
        draft, = worker(generate, 'describe')
        worker(generate, 'save', draft=dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
               apiKey=fixture['KEY'], allowInsecureHttp=True, batchIntervalSeconds=1,
               sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])]))
        config.write_bytes((seed/'active/config.yaml').read_bytes())
        assert not database.exists()
        def mapped(expected):
            snapshot = rows(database, immutable=False)
            if ([r['asset_id'] for r in snapshot['sync_entries']] == expected
                    and len(snapshot['sync_account_status']) == 1):
                return snapshot
            return None
        marker = os.open(old_files/'.ref', os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        stack.callback(os.close, marker)
        with launch(profile, media):
            wait_for(lambda: peer.uploads == [original.read_bytes()] and mapped(['signed-first-id']),
                     35, 'The signed desktop did not commit its original')
            with generation_lock(marker) as live:
                assert live['errno'] is not None and live['conflictingOwnerPid'] == report['desktopSessions'][-1]['sandbox']['pid']
                result['runningPredecessor'] = live
            if pins.get('guardedFlatpakUpdater'):
                from guarded_flatpak import refuse_while_running
                refuse_while_running(result, pins['ostree'], from_origin=pins.get('signedOriginUpdate', False))
                assert mapped(['signed-first-id']) and peer.uploads == [original.read_bytes()]
        def donor():
            assert sorted(p.name for p in profile.glob('sync-state.db*')) == [database.name]
            return dict(configSha256=sha(config), databaseSha256=sha(database), databaseInode=database.stat().st_ino,
                        rows=rows(database, immutable=True))
        before = result['beforeUpdate'] = donor()
        def inspect_successor():
            assert output(['flatpak','--user','info','--show-commit',REF]) == package['commit']
            location = Path(output(['flatpak','--user','info','--show-location',REF]))
            for name in ('immich-folder-watch','immich-folder-watch-worker'):
                assert sha(location/'files/bin'/name) == package['files']['bin/'+name]
            assert donor() == before
            selection, = worker(rust, 'select-profile', '--offer-import')
            result['offer'] = selection
            proposal = selection['importOffer']
            expect_advice = package['bundleSha256'] != ORIGINAL_CONTROL
            assert proposal.get('requiresPortable', False) is expect_advice
            if expect_advice and (pins.get('portableAfterUpdate') or pins.get('guardedFlatpakUpdater')):
                from import_profile import desktop_run, stopped_rows
                default = Path(selection['path'])
                desktop_run(root, 'installed-advice', 'flatpak_import_advice.py', str(root), str(profile), package['commit'], str(default))
                readings = json.loads((root / 'installed-import-dialog.json').read_bytes())
                assert [item['locale'] for item in readings] == ['en_US.UTF-8', 'de_DE.UTF-8']
                assert all(item['desktopSha256'] == package['files']['bin/immich-folder-watch'] for item in readings)
                assert readings[1]['openedDefault'] == str(default)
                fresh, = worker(rust, 'describe')
                snapshot = stopped_rows(default / 'active/sync-state.db')
                assert not fresh['sources'] and not fresh['hasApiKey'] and not any(snapshot.values())
                result['dialog'] = readings
            assert Path(proposal['source']) == profile
            dest = Path(proposal['destination'])
            assert dest.is_absolute() and not dest.exists() and not proposal['resume']
            confirmation = subprocess.run([*rust, '--profile', str(dest), 'import-legacy', str(profile),
                                          '--expect-offer', proposal['token']], capture_output=True, text=True, timeout=30)
            assert fixture['KEY'] not in confirmation.stdout + confirmation.stderr
            if confirmation.returncode == 0:
                raise AssertionError('The installed worker admitted an import without a product-owned predecessor guard')
            error = json.loads(confirmation.stderr)['error']
            if expect_advice:
                assert 'portable Rust application' in error and 'keeping its app data' in error
            else:
                assert 'os error 2' in error
            result['confirmation'] = dict(exit=confirmation.returncode, error=error, destinationExists=dest.exists())
            assert not dest.exists() and donor() == before and peer.uploads == [original.read_bytes()]
            result['copyRefusedAndDonorPreserved'] = True

        if pins.get('signedOriginSummary'):
            from guarded_flatpak import refuse_unsigned
            refuse_unsigned(result)
            assert donor() == before and peer.uploads == [original.read_bytes()]
        elif pins.get('guardedFlatpakUpdater'):
            from guarded_flatpak import upgrade
            from_origin = pins.get('signedOriginUpdate', False)
            if from_origin:
                from signed_origin import prepare_update, stale_retry
                prepare_update(result, pins['ostree'], package['commit'])
                assert donor() == before and peer.uploads == [original.read_bytes()]
            upgrade(marker, result, pins['ostree'], package['commit'], from_origin=from_origin)
            if from_origin:
                stale_retry(result, pins['ostree'], package['commit'])
            inspect_successor()
        else:
            with generation_lock(marker) as held:
                assert held['errno'] is None
                result['predecessorLock'] = held
                blocked_launch([*run, REF], 'predecessor-locked.log')
                setup_command([*update, REF])
                inspect_successor()
        retained = before
        prior_photos = [original]
        if pins.get('portableAfterUpdate'):
            transfer, added = portable_round_trip(root, profile, peer, before, donor)
            result['portableHandover'] = transfer
            prior_photos.append(added)
            retained = donor()
            assert retained['rows'] == transfer['rows']
        if not pins.get('signedOriginSummary'):
            setup_command([*update, '--commit='+pins['ostree'], REF])
        assert output(['flatpak','--user','info','--show-commit',REF]) == pins['ostree']
        location = Path(output(['flatpak','--user','info','--show-location',REF]))
        restored = location/'files/lib/immich-folder-watch/immich-folder-watch'
        assert sha(restored) == report['apphost'] and donor() == retained
        # The same immutable commit may get a new deployment directory on return.
        peer.upload_receipt = {'id':'signed-return-id'}
        expected = [r['asset_id'] for r in retained['rows']['sync_entries']]
        bodies = [p.read_bytes() for p in prior_photos]
        with launch(profile, media):
            original_rows = wait_for(lambda: mapped(expected), 18, 'The signed desktop did not reopen its saved mappings')
            assert original_rows == retained['rows']
            returned.write_bytes(b'Second original from the returned signed desktop\n')
            wait_for(lambda: peer.uploads == [*bodies, returned.read_bytes()]
                     and mapped([*expected, 'signed-return-id']), 40, 'The returned desktop did not commit its next original')
        after = donor()
        assert after['databaseInode'] == retained['databaseInode'] and after['configSha256'] == retained['configSha256']
        assert after['rows']['sync_entries'][:-1] == retained['rows']['sync_entries']
        assert after['rows']['sync_account_status'][0]['last_successful_sync_utc'] > retained['rows']['sync_account_status'][0]['last_successful_sync_utc']
        assert peer.uploads == [*bodies, returned.read_bytes()]
        result.update(afterReturn=after, uploadCount=len(peer.uploads))
