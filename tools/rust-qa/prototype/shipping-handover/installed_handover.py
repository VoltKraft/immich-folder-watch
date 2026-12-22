"""Switch the signed desktop to the installed Rust watcher and return its latest state to .NET."""
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

from deployment_switch import REF, REMOTE, REPO
from flatpak_fixture import setup_command
from guarded_flatpak import ORIGIN_COMMAND, deployment
from import_profile import desktop_run, stopped_rows
from observe_apphost import output
from retired_yaml import PARKED, api, files, save_refused
from run import sha
from same_profile import rows, worker
from session import wait_for
from signed_origin import PUBLIC, prepare_update
from signed_restart import verify_probe, watch_uploads

# First installed-copy prototype, prior to the route-specific GNOME wording.
FIRST_COPY_COMMIT = 'b41a8a540357a7b5760fff0218ec51de5496f9a685cf9442f9d04ba3e25e4d52'


def helper(*args, refuse=False):
    process = subprocess.run([*ORIGIN_COMMAND[:-1], *args], capture_output=True, text=True, timeout=60)
    if refuse != (process.returncode != 0):
        raise RuntimeError(f'{args} returned {process.returncode}: {process.stderr[-1400:]} {process.stdout[-500:]}')
    return dict(exit=process.returncode, message=(process.stderr if refuse else process.stdout).strip())


def duplicate_deployment(commit, predecessor):
    installation = Path('/tmp/other-user-installation')
    assert not installation.exists()
    command = ['env', 'FLATPAK_USER_DIR=' + str(installation), 'flatpak', '--user']
    setup_command([*command, 'remote-add', '--gpg-import=' + str(PUBLIC), REMOTE, REPO.as_uri()])
    setup_command([*command, 'install', '--noninteractive', '--no-related', '--no-deps', REMOTE, REF])
    assert output([*command, 'info', '--show-commit', REF]) == commit
    directory = Path(output([*command, 'info', '--show-location', REF])) / 'files'
    image = directory / 'lib/immich-folder-watch/immich-folder-watch'
    original_ref = predecessor.parents[2] / '.ref'
    second_ref = directory / '.ref'
    assert sha(image) == sha(predecessor) and not second_ref.samefile(original_ref)
    return installation, image, [path.stat().st_ino for path in (original_ref, second_ref)]


def mapped(database, ids):
    try:
        captured = rows(database, immutable=False)
    except sqlite3.OperationalError as error:
        if 'no such table' not in str(error):
            raise
        return None
    return captured if [row['asset_id'] for row in captured['sync_entries']] == ids else None


def marker_is_busy(marker):
    descriptor = os.open(marker, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False
    finally:
        os.close(descriptor)


def trial(root, profile, launch, predecessor, pins, result):
    package = pins['installedFlatpak']
    predecessor_commit, successor_commit = pins['ostree'], package['commit']
    alternate, old_image, markers = duplicate_deployment(predecessor_commit, predecessor)
    media = root / 'media'
    media.mkdir()
    later_package = pins.get('profileSuccessor')
    if later_package:
        import installed_profile_successor as second
    names = ['A', 'B', 'C', 'D'] if later_package else ['A', 'B', 'C']
    if pins.get('confirmedProfileUpdate'):
        names.append('E')
    if pins.get('checkRegisteredLogin'):
        names.insert(-1, 'login')
    photos = [media / (letter + '.jpg') for letter in names]
    photo_a, photo_b = photos[:2]
    bodies = [b'\xff\xd8synthetic native handover original ' + letter.encode() + b'\xff\xd9' for letter in names]
    if pins.get('checkRegisteredLogin'):
        bodies[-2] = b'\xff\xd8new original from the registered Flatpak login\xff\xd9'
    photo_a.write_bytes(bodies[0])
    original_photo_inode = photo_a.stat().st_ino
    profile.mkdir(mode=0o700, parents=True)
    config, database, held = profile / 'config.yaml', profile / 'sync-state.db', profile / PARKED
    result.update(predecessor=predecessor_commit, candidate=successor_commit, predecessorMarkerInodes=markers)

    with api('signed-first-id') as (peer, key):
        seed = ['/worker', '--profile', str(root / 'seed')]
        draft, = worker(seed, 'describe')
        source = dict(path=str(media), mode='uploadAll', extensions=['.jpg'])
        worker(seed, 'save', draft=dict(
            draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=key,
            allowInsecureHttp=True, batchIntervalSeconds=1, sources=[source],
        ))
        seeded_yaml = (root / 'seed/active/config.yaml').read_bytes()
        absolute_source = f"path: '{media}'".encode()
        assert seeded_yaml.count(absolute_source) == 1
        relative_source = os.path.relpath(media, profile)
        config.write_bytes(seeded_yaml.replace(absolute_source, f"path: '{relative_source}'".encode()))
        result['originalRelativeSource'] = relative_source

        with launch(profile, media):
            wait_for(lambda: mapped(database, ['signed-first-id']) and peer.uploads == bodies[:1],
                     35, 'A did not reach the signed mapping')
            denied = helper('--prepare-profile-update', '--from-origin', refuse=True)
            assert 'close' in denied['message'].lower() and deployment()['commit'] == predecessor_commit, denied
            result['runningPredecessor'] = denied
        seeded_files = files(profile)
        donor_rows = rows(database, immutable=True)
        assert set(seeded_files) == {'config.yaml', 'sync-state.db'}
        assert donor_rows['sync_entries'][0]['asset_id'] == 'signed-first-id'

        # A stale valid Avalonia draft must reach the real signed file writer.
        with launch(profile, media) as handle:
            config.rename(held)
            config.mkdir(mode=0o700)
            (config / 'prepared.json').write_text('{}\n')
            result['staleSave'] = save_refused(root, handle)
        after_save = files(profile)
        assert after_save[PARKED] == seeded_files['config.yaml']
        assert after_save['sync-state.db'][0] == seeded_files['sync-state.db'][0]
        assert rows(database, immutable=True) == donor_rows
        (config / 'prepared.json').unlink()
        config.rmdir()
        held.rename(config)
        before_update = files(profile)
        assert set(before_update) == set(seeded_files) and rows(database, immutable=True) == donor_rows
        assert peer.uploads == bodies[:1]
        result['databaseAfterSignedSessions'] = [seeded_files['sync-state.db'], before_update['sync-state.db']]

        prepare_update(result, predecessor_commit, successor_commit,
                       command=[*ORIGIN_COMMAND[:-1], '--prepare-profile-update', '--from-origin'])
        if controls := pins.get('directProfileControls'):
            import initial_profile
            result['directRecovery'] = initial_profile.recover(controls, package, config, held, helper)
            result['prepared'] = result['directRecovery']['recovered']
        else:
            result['prepared'] = helper('--prepare-profile-update', '--from-origin')
        assert deployment()['commit'] == successor_commit and config.is_file() and files(profile) == before_update
        prepared = held / 'prepared.json'
        prepared_identity = (held.stat().st_ino, prepared.stat().st_ino, sha(prepared))
        with launch(profile, media, installation=alternate, image=old_image) as handle:
            denied = helper('--park-profile', refuse=True)
            proc = Path('/proc', str(handle[2]['gui']['pid']))
            image_probe = subprocess.run([*ORIGIN_COMMAND[:-2], 'readlink', '-v', str(proc / 'exe')],
                                         capture_output=True, text=True, timeout=5)
            inaccessible = image_probe.returncode and 'Permission denied' in image_probe.stderr
            message = denied['message']
            identified = '.net' in message.lower() or f'matching process (PID {proc.name})' in message
            assert identified or (inaccessible and 'Permission denied' in message), denied
            assert config.is_file() and held.is_dir() and (proc / 'comm').read_text().strip() == 'immich-folder-w'
            denied['hostImageProbe'] = image_probe.stderr.strip() or image_probe.stdout.strip()
            assert (held.stat().st_ino, prepared.stat().st_ino, sha(prepared)) == prepared_identity
            result['latePredecessor'] = denied
        before_parking = files(profile)
        assert before_parking['config.yaml'] == before_update['config.yaml']
        assert before_parking['sync-state.db'][0] == before_update['sync-state.db'][0]
        assert rows(database, immutable=True) == donor_rows and peer.uploads == bodies[:1]
        result['park'] = helper('--park-profile')
        assert config.is_dir() and (config / 'ready.json').is_file() and (config / 'prepared.json').is_file()
        parked_files = files(profile)
        assert parked_files == {PARKED: before_parking['config.yaml'], 'sync-state.db': before_parking['sync-state.db']}
        assert rows(database, immutable=True) == donor_rows
        result['readyAgain'] = helper('--park-profile')

        # This grant belongs to the single disposable installation.
        setup_command(['flatpak', '--user', 'override', '--filesystem=' + str(media), REF.split('/')[1]])
        assert output(['flatpak', '--user', 'info', '--file-access=' + str(media), REF]) == 'read-write'
        installed_worker = ['env', '-u', 'SSL_CERT_FILE', '-u', 'SSL_CERT_DIR', 'flatpak', 'run',
                            '--user', '--command=immich-folder-watch-worker', REF]
        selected, = worker(installed_worker, 'select-profile', '--offer-import')
        offer = selected['importOffer']
        assert Path(offer['source']) == profile and not offer.get('requiresPortable', False)
        if successor_commit != FIRST_COPY_COMMIT:
            assert offer['preparedFlatpak'] is True
        destination = Path(offer['destination'])
        assert not destination.exists() and destination.is_relative_to(profile.parents[1] / 'data')
        spec = root / 'installed-ui-input.json'
        spec.write_text(json.dumps(dict(
            source=str(profile), destination=str(destination), oldClock=donor_rows['sync_account_status'][0]['last_successful_sync_utc'],
            photo=str(photo_b), bodyHex=bodies[1].hex(), commit=successor_commit, preparedFlatpak=offer.get('preparedFlatpak', False),
            guiSha256=package['files']['bin/immich-folder-watch'], workerSha256=package['files']['bin/immich-folder-watch-worker'],
        )))
        peer.upload_receipt = {'id': 'installed-rust-id'}
        # The outer oracle uses /trust.pem for the separate host-side .NET reader.
        # The installed GUI uses the certificate store shipped by the Flatpak runtime.
        desktop_env = {key: value for key, value in os.environ.items() if key not in ('SSL_CERT_FILE', 'SSL_CERT_DIR')}
        requests_before_import = len(peer.requests)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(desktop_run, root, 'installed-handover', 'installed_handover_ui.py', str(spec),
                                 environment=desktop_env, timeout=190)
            try:
                def opened():
                    if future.done():
                        future.result()
                        raise RuntimeError('No waiting installed watcher')
                    return (root / 'installed-watcher.json').is_file()

                wait_for(opened, 95, 'No ordinary reopen of the installed watcher')
                running = json.loads((root / 'installed-watcher.json').read_bytes())
                assert peer.uploads == bodies[:2]
                assert marker_is_busy(config)
                if later_package:
                    result['secondRustPackage'] = {}
                    second.refuse_live(result['secondRustPackage'], package, later_package, config, predecessor_commit)
                refused = helper('--restore-parked-profile', '--original-donor-keep-rust-copy', refuse=True)
                assert config.is_dir() and files(profile) == parked_files, refused
                # The helper may refuse before taking the lock. Probe from the same user namespace setup.
                assert marker_is_busy(config)
                probes = []
                for role in ('pid', 'workerPid'):
                    pid = running[role]
                    probe = subprocess.run([*ORIGIN_COMMAND[:-2], 'readlink', '-v', f'/proc/{pid}/exe'],
                                           capture_output=True, text=True, timeout=5)
                    probes.append(dict(role=role, pid=pid, exit=probe.returncode,
                                       error=probe.stderr.strip(), output=probe.stdout.strip()))
                result['restoreLiveEvidence'] = dict(markerBusy=marker_is_busy(config), probes=probes)
                result['restoreWhileWatching'] = refused
                with launch(profile, media, installation=alternate, image=old_image) as handle:
                    result['coldSignedSave'] = save_refused(root, handle, empty=True)
                    assert Path('/proc', str(running['workerPid']), 'exe').exists()
                    assert files(profile) == parked_files and rows(database, immutable=True) == donor_rows
                    assert peer.uploads == bodies[:2]
                assert files(profile) == parked_files and peer.uploads == bodies[:2]
            finally:
                result['requestsDuringImport'] = peer.requests[requests_before_import:]
                (root / 'old-visit-finished').touch()
            future.result()
        sessions = json.loads((root / 'installed-gui.json').read_bytes())
        assert not marker_is_busy(config)
        # Separate lock-only control with both real processes stopped. The helper is unchanged.
        fd = os.open(config, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            assert marker_is_busy(config)
            denied = helper('--restore-parked-profile', '--original-donor-keep-rust-copy', refuse=True)
            assert denied['exit'] == 1 and 'The Flatpak profile is in use.' in denied['message'], denied
            assert files(profile) == parked_files and config.is_dir() and marker_is_busy(config)
            result['separateSharedLockRefusal'] = denied
        finally:
            os.close(fd)
        assert not marker_is_busy(config)
        rust_rows = sessions[-1]['rows']
        assert rust_rows['sync_entries'][:-1] == donor_rows['sync_entries'] and peer.uploads == bodies[:2]
        assert files(profile) == parked_files and rows(database, immutable=True) == donor_rows
        if later_package:
            rust_rows = second.update_and_watch(root, package, later_package, result['secondRustPackage'], config,
                                                destination, sessions, installed_worker, desktop_env, peer,
                                                bodies[:2], photos[2], bodies[2],
                                                recover_ordinary=pins.get('recoverOrdinaryUpdate', False),
                                                following=pins.get('followingFlatpak'))
            assert files(profile) == parked_files and rows(database, immutable=True) == donor_rows
            if latest := pins.get('confirmedProfileUpdate'):
                third = second.update_confirmed(root, result['secondRustPackage'], later_package, latest, config,
                                                destination, installed_worker, desktop_env, peer, bodies[:3], photos[3], bodies[3])
                rust_rows = third['sessions'][-1]['rows']
                result['thirdRustPackage'] = third
                assert files(profile) == parked_files and rows(database, immutable=True) == donor_rows

        if pins.get('checkRegisteredLogin'):
            peer.upload_receipt = {'id': 'login-import-id'}
            report = root / 'registered-login.json'
            desktop_run(root, 'registered-login', 'installed_login.py', str(destination), sessions[-1]['selection'],
                        str(photos[-2]), str(report), environment=desktop_env, timeout=165)
            login = json.loads(report.read_bytes())
            after_login = stopped_rows(destination / 'active/sync-state.db')
            assert login['assetId'] == 'login-import-id' and login['entryRemoved']
            assert after_login['sync_entries'][:-1] == rust_rows['sync_entries']
            last = after_login['sync_entries'][-1]
            assert (last['asset_id'], last['relative_path'], last['file_size']) == ('login-import-id', photos[-2].name, len(bodies[-2]))
            assert peer.uploads == bodies[:-1] and files(profile) == parked_files
            result['registeredLogin'] = login
            rust_rows = after_login

        def restore(*options):
            args = ['--restore-parked-profile', *options]
            if later_package:
                return second.command([*second.HOST, *args], expect_success=True)
            return helper(*args)

        *_, ready = worker(installed_worker, 'export-for-dotnet')
        export = ready['dotnetExport']
        pair = Path(export['directory'])
        assert pair.parent == destination
        assert sha(pair / 'config.yaml') == export['configSha256'] == before_update['config.yaml'][1]
        assert sha(pair / 'sync-state.db') == export['databaseSha256'] and rows(pair / 'sync-state.db', immutable=True) == rust_rows
        result['returnPreview'] = restore()
        assert config.is_dir() and files(profile) == parked_files
        result['explicitOriginal'] = restore('--original-donor-keep-rust-copy')
        assert files(profile) == before_parking and rows(database, immutable=True) == donor_rows and not held.exists()

        original = profile.with_name('before-installed-handback')
        returning = profile.with_name('return-from-installed')
        shutil.copytree(pair, returning)
        profile.rename(original)
        returning.rename(profile)
        setup_command(['flatpak', '--user', 'update', '--noninteractive', '--no-deps', '--no-related',
                       '--commit=' + predecessor_commit, REF])
        assert deployment()['commit'] == predecessor_commit
        returned_image = Path(deployment()['location']) / 'files/lib/immich-folder-watch/immich-folder-watch'
        peer.upload_receipt = {'id': 'signed-return-id'}
        expected = [r['asset_id'] for r in rust_rows['sync_entries']]
        with launch(profile, media, image=returned_image):
            first_returned_rows = wait_for(lambda: mapped(database, expected), 20,
                                           'The returned .NET app did not read the exported Rust rows')
            assert first_returned_rows == rust_rows and peer.uploads == bodies[:-1]
            photos[-1].write_bytes(bodies[-1])
            wait_for(lambda: peer.uploads == bodies and mapped(database, [*expected, 'signed-return-id']),
                     40, 'Missing the next original from the returned .NET watcher')
        final_rows = rows(database, immutable=True)
        requests_before_reopen = len(peer.requests)
        with watch_uploads(peer) as posts:
            with launch(profile, media, image=returned_image) as handle:
                from import_desktop import holds_file
                wait_for(lambda: holds_file(handle[2]['gui']['pid'], database), 15,
                         'The restarted signed worker did not open the returned database')
                wait_for(lambda: any((method, path) == ('POST', '/api/assets')
                                     for method, path, _ in peer.requests[requests_before_reopen:]),
                         15, 'Missing the signed upload permission check')
                assert mapped(database, [*expected, 'signed-return-id']) == final_rows
        result['lastSignedStartRequests'] = peer.requests[requests_before_reopen:]
        result['lastSignedUploadProbe'] = verify_probe(posts, result['lastSignedStartRequests'])
        assert peer.uploads == bodies and rows(database, immutable=True) == final_rows and files(original) == before_parking
        assert stopped_rows(destination / 'active/sync-state.db') == rust_rows
        assert final_rows['sync_entries'][:-1] == rust_rows['sync_entries']
        assert final_rows['sync_account_status'][0]['last_successful_sync_utc'] > rust_rows['sync_account_status'][0]['last_successful_sync_utc']
        assert [p.read_bytes() for p in photos] == bodies and photo_a.stat().st_ino == original_photo_inode
    result.update(before=before_update, beforeParking=before_parking, donorRows=donor_rows, parked=parked_files,
                  sessions=sessions, exported=export, firstReturnedRows=first_returned_rows, finalRows=final_rows,
                  uploadCount=len(peer.uploads), mediaInodes=[p.stat().st_ino for p in photos])
