"""Recover a registered profile after the regular Flatpak updater already installed the successor."""
import json
import os
from pathlib import Path
import signal
import subprocess
import time

from guarded_flatpak import deployment
from import_profile import stopped_rows
from installed_profile_successor import HOST, UPDATE, command, identity, witness_files
from run import sha
from same_profile import worker
from session import wait_for
from signed_origin import REMOTE, REF, REPO, USER_REPO, policy


PRIOR_HOST = Path('/prior-profile-successor-upgrade')
PRIOR_UPDATE = [*HOST[:-1], str(PRIOR_HOST), '--update-imported-profile', '--from-origin']


def interrupt_after_witness(marker, source_name, *, host_image=PRIOR_HOST, update=PRIOR_UPDATE):
    # This host fsyncs and rereads the receipt before starting this flatpak
    # info child. Stop the parent while it is checking the origin again.
    receipt = marker / source_name
    with subprocess.Popen(update, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as host:
        proc = Path('/proc', str(host.pid))
        children = proc / 'task' / str(host.pid) / 'children'
        deadline = time.monotonic() + 40
        query = None
        try:
            while time.monotonic() < deadline and query is None:
                if host.poll() is not None:
                    raise RuntimeError(f'The original host exited before its origin check: {host.communicate()}')
                if receipt.exists():
                    for child in children.read_text().split():
                        try:
                            argv = Path('/proc', child, 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
                        except FileNotFoundError:
                            continue
                        if (argv[:3] == [b'/usr/bin/flatpak', b'info', b'--user'] and len(argv) == 5
                                and argv[3] in (b'--show-origin', b'--show-location') and argv[4] == REF.encode()):
                            host.send_signal(signal.SIGSTOP)
                            query = [os.fsdecode(arg) for arg in argv]
                            break
                time.sleep(.001)
            if query is None:
                raise TimeoutError('No origin query was observed after publication of the source receipt')
            wait_for(lambda: '\nState:\tT' in (proc / 'status').read_text(), 5, 'The fixture host did not stop')
            assert host_image.samefile(proc / 'exe') and receipt.is_file() and not (marker / 'returning.json').exists()
            recorded = json.loads(receipt.read_bytes())
            fingerprint = witness_files(marker, [source_name])[source_name]
        finally:
            if host.poll() is None:
                host.kill()
            host.communicate(timeout=10)
        assert host.returncode == -signal.SIGKILL
    return dict(observedOriginQuery=query, exit=host.returncode, source=recorded, sourceFile=fingerprint)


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
    source_name = f"source-deployment-{successor['commit']}.json"
    assert 'returning.json' not in receipts and not (marker / source_name).exists()
    result = dict(before=package(initial), histories=history, trust=signing)
    if PRIOR_HOST.exists():
        interrupted = interrupt_after_witness(marker, source_name)
        assert interrupted['source']['intent']['state'] == 'updating'
        assert interrupted['source']['intent']['fromCommit'] == initial['commit']
        assert interrupted['source']['intent']['toCommit'] == successor['commit']
        confirmed_source(marker, successor, result['before']['ref'])
        receipts[source_name] = interrupted['sourceFile']
        result['interruptedSource'] = interrupted

    def unchanged():
        assert sorted(path.name for path in marker.iterdir() if path.is_file()) == sorted(receipts)
        assert witness_files(marker, receipts) == receipts
        assert identity(destination) == history['profile'] and identity(state) == history['database']
        assert witness_files(destination / 'active', ['config.yaml']) == history['config']
        assert witness_files(destination, ['legacy-import.json']) == history['registration']
        assert stopped_rows(state) == rows and peer.uploads == expected_bodies
        assert policy() == signing['policy'] and sha(keyring) == signing['keyring']

    unchanged()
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
    if 'interruptedSource' in result:
        assert result['restoredPackage']['ref'] != result['before']['ref']
        rejected = command(PRIOR_UPDATE, expect_success=False)
        assert 'handover receipt changed' in rejected['message'], rejected
        assert package(initial) == result['restoredPackage']
        unchanged()
        result['previousHostAfterRollback'] = rejected
        # B remains the signed tip. With only A's detached signature absent
        # on that origin, the corrected host must preserve the stale receipt.
        source_commit = initial['commit']
        signature = REPO / 'objects' / source_commit[:2] / (source_commit[2:] + '.commitmeta')
        saved = REPO / 'prior-rust-signature-on-hold'
        tip = command(['flatpak', '--user', 'remote-info', '--show-commit', REMOTE, REF], expect_success=True)
        assert tip['message'] == successor['commit'], tip
        source_proof = dict(commit=source_commit, signature=sha(signature),
                            tip=tip['message'], summary=sha(REPO / 'summary.sig'), origin=REMOTE)
        assert not saved.exists()
        signature.rename(saved)
        try:
            rejected = command(UPDATE, expect_success=False)
            assert 'Cannot verify the Flatpak origin' in rejected['message'], rejected
            assert package(initial) == result['restoredPackage']
            unchanged()
        finally:
            saved.rename(signature)
        assert sha(signature) == source_proof['signature'] and sha(REPO / 'summary.sig') == source_proof['summary']
        source_proof['whenHistoricalSignatureMissing'] = rejected
        result['historicalOrigin'] = source_proof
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
