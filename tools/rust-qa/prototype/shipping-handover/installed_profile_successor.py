"""Upgrade an imported profile between two installed Rust Flatpaks on the private signed origin."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

from gi.repository import Gio, OSTree

from deployment_switch import REF, REMOTE, REPO
from flatpak_fixture import setup_command
from guarded_flatpak import ORIGIN_COMMAND, deployment
from import_profile import desktop_run, stopped_rows
from observe_apphost import output
from run import sha
from same_profile import worker
from session import wait_for
from signed_origin import PUBLIC, USER_REPO, fingerprint, policy, publish, select_ref, sign_commit


HOST = [*ORIGIN_COMMAND[:-2], '/profile-successor-upgrade']
OLD_HOST = '/confirmed-profile-control'
INTERMEDIATE_HOST = OLD_HOST if Path(OLD_HOST).is_file() else HOST[-1]
UPDATE = [*HOST[:-1], INTERMEDIATE_HOST, '--update-imported-profile', '--from-origin']


def command(args, *, expect_success):
    done = subprocess.run(args, capture_output=True, text=True, timeout=60)
    if (done.returncode == 0) != expect_success:
        raise RuntimeError(f'{args} returned {done.returncode}: {done.stderr[-1400:]} {done.stdout[-500:]}')
    return dict(exit=done.returncode, message=(done.stdout if expect_success else done.stderr).strip())


def identity(path):
    stat = path.stat()
    return [stat.st_dev, stat.st_ino]


def witness_files(directory, names):
    return {name: [*identity(directory / name), sha(directory / name)] for name in names}


def publish_bundle(bundle, successor):
    setup_command(['flatpak', 'build-import-bundle', '--no-update-summary', str(REPO), bundle])
    assert output(['ostree', f'--repo={REPO}', 'rev-parse', REF]) == successor['commit']
    sign_commit(successor['commit'])
    publish()


def publish_successor(initial, successor):
    assert deployment()['commit'] == initial['commit'] and deployment()['origin'] == REMOTE
    assert policy() == {'gpg-verify': 'true', 'gpg-verify-summary': 'true'}
    initial_key = sha(USER_REPO / (REMOTE + '.trustedkeys.gpg'))
    # A second deployment of the old Rust package must retain a fresh .ref
    # after the real installation switches. Both address the same app data.
    alternate = Path('/tmp/before-second-rust-update')
    prefix = ['env', 'FLATPAK_USER_DIR=' + str(alternate), 'flatpak', '--user']
    setup_command([*prefix, 'remote-add', '--gpg-import=' + str(PUBLIC), REMOTE, REPO.as_uri()])
    setup_command([*prefix, 'install', '--noninteractive', '--no-deps', '--no-related', REMOTE, REF])
    assert output([*prefix, 'info', '--show-commit', REF]) == initial['commit']
    directory = Path(output([*prefix, 'info', '--show-location', REF])) / 'files'
    assert sha(directory / 'bin/immich-folder-watch-worker') == initial['files']['bin/immich-folder-watch-worker']
    assert not (directory / '.ref').samefile(Path(deployment()['location']) / 'files/.ref')
    publish_bundle('/profile-successor.flatpak', successor)
    return dict(alternate=str(alternate), alternateRef=identity(directory / '.ref'), origin=REMOTE,
                fingerprint=fingerprint(), keyring=initial_key, signingPolicy=policy())


def refuse_live(result, initial, successor, marker, signed_predecessor):
    result.update(publish_successor(initial, successor))
    result['signedPredecessor'] = signed_predecessor
    assert not (marker / 'returning.json').exists()
    previous = deployment()
    before = witness_files(marker, ['prepared.json', 'updated.json', 'ready.json'])
    denied = command(UPDATE, expect_success=False)
    assert any(reason in denied['message'].lower() for reason in ('close', 'running', 'busy', 'in use')), denied
    assert deployment() == previous and not (marker / 'returning.json').exists(), denied
    assert witness_files(marker, before) == before
    result.update(activeWatcher=denied, liveReceipts=before)


def transition(marker, state, first, second):
    record = json.loads((marker / 'returning.json').read_bytes())
    original = json.loads((marker / 'ready.json').read_bytes())
    assert record['format'] == 'ifw-flatpak-writer-update-v2' and record['state'] == state, record
    assert record['fromCommit'] == first['commit'] and record['toCommit'] == second['commit'], record
    assert record['fromWorkerSha256'] == first['files']['bin/immich-folder-watch-worker']
    assert record['toWorkerSha256'] == second['files']['bin/immich-folder-watch-worker']
    assert record['generation'] == original['generation'] and record['sourcePolicy'] == original['sourcePolicy']
    return record


def installer_child(process, commit):
    if process.poll() is not None:
        raise RuntimeError(f'The update ended before its installer was observed: {process.communicate()}')
    children = Path(f'/proc/{process.pid}/task/{process.pid}/children').read_text().split()
    for pid in children:
        proc = Path('/proc', pid)
        try:
            argv = (proc / 'cmdline').read_bytes().split(b'\0')
        except (FileNotFoundError, ProcessLookupError):
            continue
        required = (b'update', b'--user', b'--commit=' + commit.encode(), REF.encode())
        if argv[0] == b'/usr/bin/flatpak' and all(arg in argv for arg in required):
            return dict(pid=int(pid), argv=[os.fsdecode(arg) for arg in argv if arg])
    return None


def interrupted_install(command, host, commit, observe_pending):
    # Hold the real OSTree maintenance lock while the updater starts its
    # installer. Stop the parent and let only the authenticated package transaction finish.
    repository = OSTree.Repo.new(Gio.File.new_for_path(str(USER_REPO)))
    assert repository.open(None) and repository.lock_push(OSTree.RepoLockType.EXCLUSIVE, None)
    held = True
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        try:
            child = wait_for(lambda: installer_child(process, commit), 35,
                             'The guarded updater did not start a pinned Flatpak package transaction')
            assert Path(host).samefile(Path('/proc', str(process.pid), 'exe'))
            process.send_signal(signal.SIGSTOP)
            wait_for(lambda: '\nState:\tT' in Path('/proc', str(process.pid), 'status').read_text(),
                     5, 'The fixture-owned host process did not stop')
            pending = observe_pending()
            assert repository.lock_pop(OSTree.RepoLockType.EXCLUSIVE, None)
            held = False
            wait_for(lambda: deployment()['commit'] == commit, 45,
                     'The signed Flatpak child did not install its pinned successor')
            assert observe_pending() == pending
            process.kill()
            stdout, stderr = process.communicate(timeout=20)
            assert process.returncode == -signal.SIGKILL, (stdout, stderr)
        finally:
            if held:
                assert repository.lock_pop(OSTree.RepoLockType.EXCLUSIVE, None)
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=15)
    return dict(hostPid=process.pid, installer=child, stoppedHostExit=process.returncode,
                installed=deployment(), **pending)


def interrupted_update(marker, initial, successor):
    def pending():
        return dict(pending=transition(marker, 'updating', initial, successor), pendingFile=identity(marker / 'returning.json'))

    return interrupted_install(UPDATE, INTERMEDIATE_HOST, successor['commit'], pending)


def update_and_watch(root, initial, successor, result, marker, destination, initial_sessions,
                     installed_worker, environment, peer, before_bodies, photo, body, *, recover_ordinary=False,
                     following=None):
    before_rows = initial_sessions[-1]['rows']
    selection = initial_sessions[-1]['selection']
    history = destination / 'active/sync-state.db'
    original = dict(profile=identity(destination), database=identity(history),
                    yaml=witness_files(destination / 'active', ['config.yaml']),
                    importReceipt=witness_files(destination, ['legacy-import.json']),
                    donorReceipts=witness_files(marker, ['prepared.json', 'updated.json', 'ready.json']))
    assert original['donorReceipts'] == result['liveReceipts']
    independent_worker = ['env', '-u', 'SSL_CERT_FILE', '-u', 'SSL_CERT_DIR', 'FLATPAK_USER_DIR=' + result['alternate'],
                          'flatpak', 'run', '--user', '--filesystem=' + str(photo.parent),
                          '--command=immich-folder-watch-worker', REF, '--profile', str(destination), '--expect-profile', selection]
    control, = worker(independent_worker, 'scan')
    assert control['unchanged'] == len(before_bodies) and not any(control[k] for k in ('uploaded', 'failed', 'pending'))
    assert stopped_rows(history) == before_rows and peer.uploads == before_bodies
    result['independentBeforeUpdate'] = control
    # A signed ref that still points to this installation can acknowledge it.
    # Advertising the authentic .NET release must not roll the imported profile back.
    select_ref(initial['commit'])
    publish()
    result['sameVersion'] = command(UPDATE, expect_success=True)
    assert deployment()['commit'] == initial['commit'] and not (marker / 'returning.json').exists()
    select_ref(result['signedPredecessor'])
    publish()
    denied = command(UPDATE, expect_success=False)
    assert 'unapproved' in denied['message'].lower(), denied
    assert not (marker / 'returning.json').exists() and deployment()['commit'] == initial['commit'], denied
    select_ref(successor['commit'])
    publish()
    result['staleOrigin'] = denied
    signature = REPO / 'summary.sig'
    held = REPO / 'summary-signature-on-hold'
    signature.rename(held)
    try:
        result['unsignedSummary'] = command(UPDATE, expect_success=False)
        assert not (marker / 'returning.json').exists() and deployment()['commit'] == initial['commit']
    finally:
        held.rename(signature)
    if Path('/unused-target-updater').is_file():
        sys.path.append('/prototype/flatpak')
        import unused_successor
        saved = unused_successor.abandon_before_intent(marker, initial, successor, following)
        result['unusedTarget'] = dict(firstAttempt=saved)
    if recover_ordinary:
        sys.path.append('/prototype/flatpak')
        import ordinary_profile_update
        recovery = ordinary_profile_update.recover(initial, successor, marker, destination, selection, installed_worker,
                                                   photo.parent / 'ordinary-update-only.jpg', peer, before_bodies, before_rows)
        result['ordinaryRecovery'] = recovery
    else:
        result['interruption'] = interrupted_update(marker, initial, successor)
        denied = command([*installed_worker, '--profile', str(destination), '--expect-profile', selection, 'scan'],
                         expect_success=False)
        assert str(destination) in denied['message'] and '--update-imported-profile --from-origin' in denied['message'], denied
        assert stopped_rows(history) == before_rows and peer.uploads == before_bodies, denied
        result['beforeConfirmation'] = denied
        prior_ref = identity(Path(deployment()['location']) / 'files/.ref')
    if following:
        # Another signed release arrived while the installed intermediate package
        # was still waiting for its writer grant. Retrying must finish both hops.
        first = initial
        if 'unusedTarget' in result:
            select_ref(following['commit'])
            publish()
        else:
            publish_bundle('/following.flatpak', following)
        initial, successor = successor, following
        signature = REPO / 'objects' / initial['commit'][:2] / (initial['commit'][2:] + '.commitmeta')
        held = REPO / 'intermediate-signature-on-hold'
        signature.rename(held)
        try:
            refused = command(UPDATE, expect_success=False)
            assert deployment()['commit'] == initial['commit']
            assert json.loads((marker / 'returning.json').read_bytes()) == result['interruption']['pending']
            assert identity(marker / 'returning.json') == result['interruption']['pendingFile']
            assert stopped_rows(history) == before_rows and peer.uploads == before_bodies
            result['unsignedIntermediate'] = refused
        finally:
            held.rename(signature)
        if 'unusedTarget' in result:
            result['unusedTarget']['oldHost'] = unused_successor.previous_refusal(marker, first, initial, successor, saved)
            assert stopped_rows(history) == before_rows and peer.uploads == before_bodies
    result['confirmed'] = command(UPDATE, expect_success=True)
    ready = transition(marker, 'ready', initial, successor)
    ready_identity = identity(marker / 'returning.json')
    installed_ref = Path(deployment()['location']) / 'files/.ref'
    recovered_ref = identity(installed_ref)
    if recover_ordinary:
        recovery['witnessedSourceRef'] = ordinary_profile_update.confirmed_source(marker, successor, recovery['restoredPackage']['ref'])
        if 'interruptedSource' in recovery:
            original_source = recovery['interruptedSource']
            archived, = marker.glob('unused-source-*.json')
            assert witness_files(marker, [archived.name])[archived.name] == original_source['sourceFile']
            assert json.loads(archived.read_bytes()) == original_source['source']
            assert recovery['witnessedSourceRef'] != original_source['source']['predecessorRef']
            recovery['retainedSource'] = archived.name
    elif following:
        intermediate = json.loads((marker / f"prior-{successor['commit']}.json").read_bytes())
        assert intermediate == dict(result['interruption']['pending'], state='ready')
        assert recovered_ref != prior_ref
        result['confirmedIntermediate'] = dict(grant=intermediate, deploymentRef=prior_ref)
        if 'unusedTarget' in result:
            result['unusedTarget']['recovered'] = unused_successor.verify_replaced(marker, saved, initial, successor)
    else:
        assert ready_identity != result['interruption']['pendingFile'] and prior_ref == recovered_ref
        assert ready == dict(result['interruption']['pending'], state='ready')
    result['ready'] = ready
    result['repeatConfirmation'] = command(UPDATE, expect_success=True)
    assert transition(marker, 'ready', initial, successor) == ready
    assert identity(installed_ref) == recovered_ref
    assert witness_files(marker, original['donorReceipts']) == original['donorReceipts']
    assert witness_files(destination, original['importReceipt']) == original['importReceipt']
    assert witness_files(destination / 'active', original['yaml']) == original['yaml']
    assert identity(destination) == original['profile'] and identity(history) == original['database']
    assert stopped_rows(history) == before_rows and peer.uploads == before_bodies
    chosen, = worker(installed_worker, 'select-profile')
    assert chosen['path'] == str(destination) and chosen['selection'] == selection
    sessions = watch_updated(root / 'second-rust', destination, selection, before_rows, photo, body,
                             'second-installed-rust-id', successor, peer, environment)
    new_rows = sessions[-1]['rows']
    assert sessions[0]['selection'] == selection and new_rows['sync_entries'][:-1] == before_rows['sync_entries']
    assert identity(destination) == original['profile'] and identity(history) == original['database']
    uploads = [*before_bodies, body]
    assert peer.uploads == uploads and stopped_rows(history) == new_rows
    # The independent old installation receives a new watched original while
    # every new watcher is closed. A stale grant would let it upload this file.
    canary = photo.parent / 'old-version-only.jpg'
    with canary.open('xb') as file:
        file.write(b'\xff\xd8synthetic old-version-only original\xff\xd9')
    try:
        result['oldRust'] = command([*independent_worker, 'scan'], expect_success=False)
        assert str(destination) in result['oldRust']['message']
        assert peer.uploads == uploads and stopped_rows(history) == new_rows
    finally:
        canary.unlink()
    assert deployment()['commit'] == successor['commit'] and deployment()['origin'] == result['origin']
    assert policy() == result['signingPolicy'] and sha(USER_REPO / (REMOTE + '.trustedkeys.gpg')) == result['keyring']
    result.update(retained=original, sessions=sessions, selected=chosen, readyFile=ready_identity,
                  recoveredDeploymentRef=recovered_ref)
    return new_rows


def watch_updated(phase, destination, selection, before, photo, body, asset, package, peer, environment,
                  desktop_tag='updated-installed-profile'):
    phase.mkdir()
    spec = phase / 'installed-ui-input.json'
    spec.write_text(json.dumps(dict(
        destination=str(destination), selection=selection, photo=str(photo), bodyHex=body.hex(), newId=asset,
        oldClock=before['sync_account_status'][0]['last_successful_sync_utc'],
        existingIds=[r['asset_id'] for r in before['sync_entries']], commit=package['commit'],
        guiSha256=package['files']['bin/immich-folder-watch'], workerSha256=package['files']['bin/immich-folder-watch-worker'],
    )))
    peer.upload_receipt = {'id': asset}
    desktop_run(phase, desktop_tag, 'installed_handover_ui.py', str(spec), environment=environment, timeout=140)
    return json.loads((phase / 'installed-gui.json').read_bytes())


def update_confirmed(root, earlier, previous, latest, marker, destination, installed_worker, environment, peer, before_bodies, photo, body):
    before = earlier['sessions'][-1]['rows']
    selection = earlier['selected']
    history = destination / 'active/sync-state.db'
    assert stopped_rows(history) == before and peer.uploads == before_bodies
    before_install = deployment()
    assert before_install['commit'] == earlier['ready']['toCommit']
    files = witness_files(marker, [f.name for f in marker.iterdir() if f.is_file()])
    package_files = earlier['retained']
    publish_bundle('/following.flatpak', latest)
    assert INTERMEDIATE_HOST == OLD_HOST
    control = command(UPDATE, expect_success=False)
    assert 'unapproved rust package' in control['message'].lower()
    assert before_install == deployment() and files == witness_files(marker, files)
    assert stopped_rows(history) == before and peer.uploads == before_bodies
    approved = command([*HOST, '--update-imported-profile', '--from-origin'], expect_success=True)
    live = deployment()
    assert live['commit'] == latest['commit'] and live['origin'] == earlier['origin']
    ready = transition(marker, 'ready', previous, latest)
    assert json.loads((marker/f"prior-{latest['commit']}.json").read_bytes()) == earlier['ready']
    chosen, = worker(installed_worker, 'select-profile')
    assert chosen == selection and history.is_file() and identity(history) == package_files['database']
    assert identity(destination) == package_files['profile'] and stopped_rows(history) == before
    sessions = watch_updated(root / 'third-rust', destination, chosen['selection'], before, photo, body,
                             'third-installed-rust-id', latest, peer, environment, desktop_tag='updated-confirmed-profile')
    final = sessions[-1]['rows']
    assert final['sync_entries'][:-1] == before['sync_entries'] and final == stopped_rows(history)
    assert identity(history) == package_files['database'] and identity(destination) == package_files['profile']
    assert peer.uploads == [*before_bodies, body]
    return dict(control=control, confirmed=approved, before=before_install, after=live, selection=chosen, ready=ready,
                profile=identity(destination), database=identity(history), sessions=sessions)
