"""Recover a registered profile after the regular Flatpak updater already installed the successor."""
import json
import os
from pathlib import Path

from guarded_flatpak import deployment
from import_profile import stopped_rows
from installed_profile_successor import UPDATE, command, identity, witness_files
from run import sha
from same_profile import worker
from signed_origin import REMOTE, REF, USER_REPO, policy


def package(expected):
    current = deployment()
    assert current['origin'] == REMOTE and current['commit'] == expected['commit'], current
    files = Path(current['location']) / 'files'
    assert sha(files / 'bin/immich-folder-watch') == expected['files']['bin/immich-folder-watch']
    assert sha(files / 'bin/immich-folder-watch-worker') == expected['files']['bin/immich-folder-watch-worker']
    return dict(commit=current['commit'], origin=current['origin'], ref=identity(files / '.ref'))


def recover(initial, successor, marker, destination, selection, installed_worker, photo, peer, expected_bodies, rows):
    # All instances have quit. The bound signed origin still advertises B
    # during the ordinary update, explicit rollback, and guarded update.
    update = ['flatpak', '--user', 'update', '--noninteractive', '--no-deps', '--no-related']
    state = destination / 'active/sync-state.db'
    receipts = witness_files(marker, sorted(path.name for path in marker.iterdir() if path.is_file()))
    history = dict(profile=identity(destination), database=identity(state),
                   config=witness_files(destination / 'active', ['config.yaml']),
                   registration=witness_files(destination, ['legacy-import.json']))
    keyring = USER_REPO / (REMOTE + '.trustedkeys.gpg')
    signing = dict(policy=policy(), keyring=sha(keyring))
    assert signing['policy'] == {'gpg-verify': 'true', 'gpg-verify-summary': 'true'}
    assert 'returning.json' not in receipts and not (marker / f"source-deployment-{successor['commit']}.json").exists()

    def unchanged():
        assert sorted(path.name for path in marker.iterdir() if path.is_file()) == sorted(receipts)
        assert witness_files(marker, receipts) == receipts
        assert identity(destination) == history['profile'] and identity(state) == history['database']
        assert witness_files(destination / 'active', ['config.yaml']) == history['config']
        assert witness_files(destination, ['legacy-import.json']) == history['registration']
        assert stopped_rows(state) == rows and peer.uploads == expected_bodies
        assert policy() == signing['policy'] and sha(keyring) == signing['keyring']

    result = dict(before=package(initial), histories=history, trust=signing)
    result['ordinaryUpdate'] = command([*update, REF], expect_success=True)
    result['ordinaryPackage'] = package(successor)
    unchanged()
    with photo.open('xb') as file:
        file.write(b'\xff\xd8synthetic queued original while normal Flatpak update is unconfirmed\xff\xd9')
    try:
        # The ordinary worker selects the previously registered destination. An
        # unconfirmed package must not upload the new file or create a fresh DB.
        rejected = command([*installed_worker, 'scan'], expect_success=False)
        assert str(destination) in rejected['message'], rejected
        result['refusedScan'] = rejected
        rejected = command(UPDATE, expect_success=False)
        assert 'does not match the recorded update' in rejected['message'], rejected
        result['unstartedHostUpdate'] = rejected
        unchanged()
    finally:
        photo.unlink()

    result['signedRollback'] = command([*update, '--commit=' + initial['commit'], REF], expect_success=True)
    result['restoredPackage'] = package(initial)
    chosen, = worker(installed_worker, 'select-profile')
    assert (chosen['path'], chosen['selection']) == (str(destination), selection)
    scan, = worker(installed_worker, 'scan')
    assert scan['unchanged'] == len(expected_bodies) and not any(scan[k] for k in ('uploaded', 'failed', 'pending')), scan
    assert scan['lastSuccessfulSync'] == rows['sync_account_status'][0]['last_successful_sync_utc']
    unchanged()
    result.update(afterRollback=scan, selection=chosen)
    return result


def confirmed_source(marker, successor, restored_ref):
    # safe-fs encodes the Linux device major/minor in 64 bits and inode in
    # 128 bits. The host can witness the redeployed A, even if its inode changed.
    device, inode = restored_ref
    volume = (os.major(device) << 32) | os.minor(device)
    expected = list(volume.to_bytes(8, 'big') + inode.to_bytes(16, 'big'))
    witness = json.loads((marker / f"source-deployment-{successor['commit']}.json").read_bytes())
    assert witness['predecessorRef'] == expected, witness
    return expected
