"""Interrupt the first published Linux import while its original watcher holds an upload.

Run in a private Bubblewrap network namespace with only loopback, a tmpfs /tmp and
read-only copies of the worker, this script, connection_stop.py and connection_status.py.
The default --control needs an older worker without a second copy of the first claim.
For --case manual, crowded and repeat the control is the first worker with that second record.
"""
import argparse
from contextlib import closing, contextmanager
import fcntl
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from connection_stop import ASSET_ID, KEY, PNG, Peer, database


def snapshot(root):
    """Include identities, timestamps and contents. Compare only while the HTTP response is held."""
    result = {}
    for entry in root.rglob('*'):
        info = entry.stat()
        result[entry.relative_to(root)] = (info.st_ino, info.st_mtime_ns,
                                          hashlib.sha256(entry.read_bytes()).digest() if entry.is_file() else None)
    return result


def private_environment(home):
    env = dict(PATH='/usr/bin', HOME=str(home), NO_PROXY='127.0.0.1')
    for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
                'FLATPAK_CONFIG_DIR', 'FLATPAK_SYSTEM_DIR', 'FLATPAK_USER_DIR'):
        directory = home / key.lower()
        directory.mkdir(mode=0o700)
        env[key] = str(directory)
    subprocess.run(['ostree', '--repo='+env['FLATPAK_SYSTEM_DIR']+'/repo', 'init', '--mode=bare-user-only'],
                   env=env, check=True, timeout=15)
    return env


def request_gate():
    return SimpleNamespace(body_received=threading.Event(), accept_upload=threading.Event(), requests=[])


class HeldUpload(Peer):
    """Reuse the ordinary multipart check, with an independent response gate per HTTP request."""
    def do_GET(self):
        self.server.unexpected.set()
        self.reply(403, {})

    def do_POST(self):
        peer = self.server
        with peer.lock:
            index = peer.count
            peer.count += 1
        if index >= len(peer.gates):
            peer.unexpected.set()
            return self.reply(403, {})
        self.server = peer.gates[index]
        try:
            super().do_POST()
        finally:
            self.server = peer

    def reply(self, status, value):
        # The control's competing worker is stopped before the peer answers.
        # Only the original request may receive a successful acknowledgement.
        if getattr(self.server, 'competing', False):
            self.close_connection = True
            return
        super().reply(status, value)


@contextmanager
def private_peer():
    with ThreadingHTTPServer(('127.0.0.1', 0), HeldUpload) as peer:
        peer.gates = [request_gate(), request_gate()]
        peer.gates[1].competing = True
        peer.count, peer.lock, peer.unexpected = 0, threading.Lock(), threading.Event()
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            for gate in peer.gates:
                gate.accept_upload.set()
            peer.shutdown()
            thread.join(timeout=5)
            assert not thread.is_alive()


def locked(profile):
    with (profile/'active/writer.lock').open('rb') as file:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


@contextmanager
def watching(worker, env, profile, selection, gate):
    """Keep the request outstanding and verify that the process holds the profile writer."""
    command = [worker, '--profile', profile, '--expect-profile', selection, 'watch']
    with subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as process:
        try:
            assert gate.body_received.wait(timeout=15), ('no held upload', process.poll())
            assert gate.requests == [['POST', '/api/assets']]
            assert gate.upload['sha256'] == hashlib.sha256(PNG).hexdigest()
            assert process.poll() is None and locked(profile)
            yield process
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            gate.accept_upload.set()


@contextmanager
def parked(*paths):
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        moved = []
        try:
            for source in paths:
                target = Path(tmp)/source.name
                source.rename(target)
                moved.append((source, target))
            yield
        finally:
            for source, target in reversed(moved):
                assert not os.path.lexists(source), 'another claim took the original name'
                target.rename(source)


def trial(home, worker, peer, control, manual=False):
    env = private_environment(home)
    data = Path(env['XDG_DATA_HOME'])
    media = home/'media'
    media.mkdir(mode=0o700)
    seed = home/'seed'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)
    store = home/'.local/share/immich-folder-watch-imports'
    claim, witness = store/'installed-profile-v1.json', store/'first-import-v1.json'
    alternate = home/'another-data'
    alternate.mkdir(mode=0o700)

    def call(*args, draft=None, refused=False, other_home=False):
        environment = dict(env, XDG_DATA_HOME=str(alternate)) if other_home else env
        run = subprocess.run([worker, *args], env=environment, capture_output=True, timeout=15,
                             input=json.dumps(draft).encode() if draft is not None else None)
        assert run.returncode == int(refused), (args, run.returncode)
        if refused:
            assert not run.stdout and json.loads(run.stderr)['error']
            return
        return json.loads(run.stdout)

    # Build an empty shipping-compatible donor using only synthetic inputs.
    # An online SQLite backup captures the committed database independently of WAL layout.
    initial = ('--profile', seed)
    draft = call(*initial, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True, apiKey=KEY,
                 batchIntervalSeconds=180, maxBatchSize=1,
                 sources=[dict(mode='uploadAll', path=str(media), albumName='', extensions=['.png'])])
    call(*initial, 'save', draft=draft)
    empty = call(*initial, 'scan')
    assert not any(empty[k] for k in ('uploaded', 'downloaded', 'pending', 'failed'))
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    with closing(sqlite3.connect((seed/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(donor/'sync-state.db')) as copy:
            source.backup(copy)
            assert not copy.execute('SELECT rowid FROM sync_entries').fetchall()
    original = snapshot(donor)

    def offer(**options):
        return call('select-profile', '--offer-import', **options)

    def confirm(proposal):
        return call('--profile', proposal['destination'], 'import-legacy', donor, '--expect-offer', proposal['token'])

    if manual:
        previous = data/'My personal copy'
        accepted = call('--profile', previous, 'import-legacy', donor)
        accepted['selection'] = call('select-profile')['selection']
        assert accepted['importedProfile']['destination'] == str(previous)
    else:
        first = offer()['importOffer']
        accepted = confirm(first)
        previous = Path(first['destination'])
        assert previous == data/'immich-folder-watch-imported'
    assert accepted['importedProfile'] == json.loads(claim.read_bytes())
    assert witness.is_file() == (manual or not control)
    if manual:
        assert witness.read_bytes() == claim.read_bytes()
    selected = dict(path=str(previous), selection=accepted['selection'])
    assert offer() == selected and snapshot(donor) == original
    registered = snapshot(store)
    second = data/('immich-folder-watch-imported' if manual else 'immich-folder-watch-imported-2')
    photo = media/'one-private-pixel.png'
    photo.write_bytes(PNG)
    images = snapshot(media)
    first_gate, second_gate = peer.gates
    observations = {}
    if manual:
        observations['manualPublishedSibling'] = True

    independent = ('--profile', home/'independent', 'describe')
    sibling = call(*independent)['profileId']

    def refuse(label, paths, changed_home):
        with parked(*paths):
            roots = (donor, store, data, alternate, media)
            before = list(map(snapshot, roots))
            for options in ((), ('--background',), ('--offer-import',)):
                call('select-profile', *options, refused=True)
                if changed_home:
                    call('select-profile', *options, refused=True, other_home=True)
            call('--profile', previous/'child', 'describe', refused=True)
            call('--profile', second, 'import-legacy', donor, refused=True)
            if manual and changed_home:
                # The alternate destination has no sibling from which to infer the held writer.
                call('--profile', alternate/second.name, 'import-legacy', donor, refused=True, other_home=True)
                assert call(*independent, other_home=True)['profileId'] == sibling
            assert call(*independent)['profileId'] == sibling
            assert list(map(snapshot, roots)) == before
            observations[label] = dict(refusedSelection=True, refusedBackground=True, refusedOffer=True,
                                       refusedChild=True, refusedSecondImport=True, independentUnchanged=True,
                                       changedDataHome=changed_home)
        assert snapshot(store) == registered
        assert offer() == selected

    with watching(worker, env, previous, accepted['selection'], first_gate) as original_process:
        before = snapshot(previous)
        if control:
            # For a custom name simulate a lost legacy registration by removing both
            # records. Keep the published directory and live writer in the same data home.
            records = (claim, witness) if manual else (claim,)
            with parked(*records):
                stale = offer()['importOffer']
                assert not stale['resume'] and 'previousDestination' not in stale
                assert stale['destination'] == str(second) and stale['source'] == str(donor)
                replacement = confirm(stale)
                competing = replacement['importedProfile']
                assert competing == json.loads(claim.read_bytes())
                assert competing['sourceGeneration'] == accepted['importedProfile']['sourceGeneration']
                assert replacement['selection'] != accepted['selection']
                assert not os.path.samestat((previous/'active').stat(), (second/'active').stat())
                with watching(worker, env, second, replacement['selection'], second_gate) as rival:
                    assert original_process.poll() is None and rival.pid != original_process.pid
                    assert locked(previous) and locked(second)
                    assert not first_gate.accept_upload.is_set() and not second_gate.accept_upload.is_set()
                    assert peer.count == 2 and not peer.unexpected.is_set()
                    observations['competingImport'] = dict(sameDonorGeneration=True, twoWriters=True,
                                                            sameOriginalSentTwice=True, secondAcknowledged=False)
                # Retain this controlled second copy separately and restore the original claim.
                claim.rename(home/'competing-claim')
                if manual:
                    assert witness.read_bytes() == (home/'competing-claim').read_bytes()
                    witness.rename(home/'competing-witness')
            call('--profile', second, '--expect-profile', replacement['selection'], 'describe', refused=True)
            # The competing registry transaction also creates one empty
            # staging directory. Every original entry must still match.
            after = snapshot(store)
            assert all(after[path] == item for path, item in registered.items())
            created, = after.keys() - registered.keys()
            assert re.fullmatch(r'\.ifw-internal-[0-9a-f]{32}', str(created))
            assert (store/created).is_dir() and not any((store/created).iterdir())
            registered = after
        else:
            with parked(witness):
                assert offer() == selected
                observations['olderRegistrationAccepted'] = True
            refuse('missingClaim', (claim,), True)
            refuse('missingBoth', (claim, witness), manual)

        assert original_process.poll() is None and locked(previous)
        assert not first_gate.accept_upload.is_set()
        assert snapshot(previous) == before and snapshot(donor) == original
        assert snapshot(store) == registered
        assert offer() == selected
        assert peer.count == (2 if control else 1) and not peer.unexpected.is_set()
        original_process.stdin.write(b'stop\n')
        original_process.stdin.flush()
        first_gate.accept_upload.set()
        assert original_process.wait(timeout=15) == 0

    rows, clocks = database(previous)
    assert len(rows) == len(clocks) == 1 and clocks[0]
    assert list(rows[0][1:]) == [photo.name, ASSET_ID, len(PNG), 0, 0]
    assert call('select-profile', '--background') == selected
    reopened = call('scan')
    assert reopened['unchanged'] == 1
    assert not any(reopened[k] for k in ('uploaded', 'downloaded', 'pending', 'failed'))
    if manual and not control:
        # With both writers stopped, only the published custom sibling can veto reuse.
        assert not locked(previous)
        refuse('missingBothAfterStop', (claim, witness), False)
    assert database(previous) == (rows, clocks) and snapshot(media) == images
    assert snapshot(donor) == original and snapshot(store) == registered
    assert peer.count == (2 if control else 1) and not peer.unexpected.is_set()
    return dict(control=control, checks=observations, heldWriterPreserved=True, restoredOriginal=True,
                postedBodies=peer.count, acknowledgedBodies=1, originalSha256=first_gate.upload['sha256'],
                mapping=rows[0], accountClock=clocks[0], unchangedAfterRestart=reopened['unchanged'],
                originalMediaPreserved=True, donorPreserved=True)


def repeat_import(call, data, store, donor, destination_parent, control):
    """Keep the first import healthy while .NET advances in a crowded data home."""
    def confirm(proposal):
        return call('--profile', proposal['destination'], 'import-legacy', donor, '--expect-offer', proposal['token'])

    previous = data/'immich-folder-watch-imported'
    first = confirm(call('select-profile', '--offer-import')['importOffer'])
    old = dict(path=str(previous), selection=first['selection'])
    assert call('select-profile') == old
    old_id = call('describe')['profileId']
    receipt = first['importedProfile']
    assert receipt == json.loads((previous/'legacy-import.json').read_bytes())
    records = ('installed-profile-v1.json', 'first-import-v1.json')
    assert all(json.loads((store/name).read_bytes()) == receipt for name in records)
    for i in range(4097):
        (data/f'unrelated-{i:04d}').touch(exist_ok=False)
    assert call('select-profile', '--offer-import') == old
    assert call('describe')['profileId'] == old_id
    prior = snapshot(previous)
    previous_id = previous.stat().st_ino
    directory_ids = {k: v[0] for k, v in prior.items() if v[2] is None}
    files = snapshot(data)
    registry = snapshot(store)
    (donor/'config.yaml').write_text('localization: {language: de}\n', encoding='utf-8')
    advanced = snapshot(donor)
    assert (previous/'active/config.yaml').read_bytes() != (donor/'config.yaml').read_bytes()

    moved = destination_parent != data
    second = destination_parent/('immich-folder-watch-imported' if moved else 'immich-folder-watch-imported-2')
    assert not second.exists()
    answer = call('select-profile', '--offer-import', new_home=True,
                  error='directory enumeration limit reached' if control else None)
    if control:
        assert not second.exists() and snapshot(store) == registry and snapshot(data) == files
        if moved:
            assert not any(destination_parent.iterdir())
    else:
        proposal = answer['importOffer']
        assert not proposal['resume'] and proposal['previousDestination'] == str(previous)
        assert proposal['destination'] == str(second) and proposal['source'] == str(donor)
        accepted = call('--profile', second, 'import-legacy', donor, '--expect-offer', proposal['token'],
                        new_home=True)
        updated = accepted['importedProfile']
        assert updated['sourceGeneration'] != receipt['sourceGeneration']
        assert updated['previousSelection'] == first['selection']
        assert updated == json.loads((store/('successor-'+first['selection']+'.json')).read_bytes())
        assert updated == json.loads((second/'legacy-import.json').read_bytes())
        assert second.stat().st_ino != previous_id and accepted['selection'] != first['selection']
        assert (second/'active/config.yaml').read_bytes() == (donor/'config.yaml').read_bytes()
        current = dict(path=str(second), selection=accepted['selection'])
        reopened = call('describe', new_home=True)
        assert reopened['profileId'] != old_id
        for use_new in (True, False):
            assert call('select-profile', '--background', new_home=use_new) == current
            assert call('select-profile', '--offer-import', new_home=use_new) == current
            assert call('describe', new_home=use_new)['profileId'] == reopened['profileId']
        after = snapshot(data)
        assert {k: v for k, v in after.items() if k.name.startswith('unrelated-')} == {
            k: v for k, v in files.items() if k.name.startswith('unrelated-')}
        saved = snapshot(store)
        assert all(saved[Path(name)] == registry[Path(name)] for name in records)
    # A successful switch adds retirement records but may not modify the old files.
    retained = snapshot(previous)
    assert previous.stat().st_ino == previous_id
    assert all(retained[k][0] == identity for k, identity in directory_ids.items())
    assert all(retained[k] == v for k, v in prior.items() if v[2] is not None)
    assert snapshot(donor) == advanced
    return dict(changedDataHome=moved, unrelatedFiles=4097, originalReopenedBeforeEdit=True,
                enumerationLimitRefused=control, confirmedSuccessor=not control, reopenedSuccessor=not control,
                preservedPreviousFilesAndIds=True, originalRegistrationsPreserved=True,
                donorPreserved=True, unrelatedFilesPreserved=True)


def reserved_import(home, worker, older, control):
    """Distinguish a published first import from a stage with a similar name."""
    env = private_environment(home)
    data = Path(env['XDG_DATA_HOME'])
    alternate = home/'another-data'
    alternate.mkdir(mode=0o700)
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)
    config = donor/'config.yaml'
    config.write_text('logging: {target: file}\n', encoding='utf-8')
    store = home/'.local/share/immich-folder-watch-imports'
    reserved = data/'ifw-import-42-314'

    def call(*args, binary=worker, moved=False, error=None):
        environment = dict(env, XDG_DATA_HOME=str(alternate)) if moved else env
        run = subprocess.run([binary, *args], env=environment, capture_output=True, timeout=15)
        assert run.returncode == int(error is not None), (args, run.returncode)
        if error is not None:
            assert not run.stdout and error in json.loads(run.stderr)['error']
            return
        return json.loads(run.stdout)

    before = snapshot(donor)
    if not control:
        call('--profile', reserved, 'import-legacy', donor, error='Choose a different profile name')
        assert not store.exists() and not list(data.iterdir()) and before == snapshot(donor)
    previous = reserved if control or older else data/'ifw-import-42-summer'
    accepted = call('--profile', previous, 'import-legacy', donor, binary=older or worker)
    receipt = accepted['importedProfile']
    assert receipt['destination'] == str(previous) and snapshot(donor) == before
    claim = store/'installed-profile-v1.json'
    assert json.loads(claim.read_bytes()) == receipt
    identity = previous.stat().st_ino
    original = call('describe')['profileId']
    prior = snapshot(previous)
    config.write_text('localization: {language: de}\n', encoding='utf-8')
    changed = snapshot(donor)
    old = snapshot(store), snapshot(data)
    unsafe = 'unreadable or unsafe staging directory'
    if control:
        for moved in (False, True):
            call('select-profile', '--offer-import', moved=moved, error=unsafe)
        assert old == (snapshot(store), snapshot(data)) and not any(alternate.iterdir())
        assert snapshot(donor) == changed
        return dict(control=True, refusedOffers=2, previousAndDonorPreserved=True)

    if older:
        # A copied receipt and signature do not establish the directory's identity.
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            copy = Path(tmp)/'replacement'
            shutil.copytree(previous, copy)
            with parked(previous):
                copy.rename(previous)
                try:
                    assert previous.stat().st_ino != identity
                    call('select-profile', '--offer-import', error='import')
                finally:
                    previous.rename(copy)
    for moved in (False, True):
        proposal = call('select-profile', '--offer-import', moved=moved)['importOffer']
        assert proposal['previousDestination'] == str(previous) and not proposal['resume']
        assert Path(proposal['destination']).parent == (alternate if moved else data)
    assert old == (snapshot(store), snapshot(data)) and not any(alternate.iterdir())
    second = Path(proposal['destination'])
    newer = call('--profile', second, 'import-legacy', donor, '--expect-offer', proposal['token'], moved=True)
    assert newer['importedProfile']['previousDestination'] == str(previous)
    assert call('describe')['profileId'] != original and snapshot(donor) == changed
    config.write_text('localization: {language: en}\n', encoding='utf-8')
    if older:
        # The old path alone must not exempt a directory from recovery checks
        # once the original has retired. Only the exact registered receipt can.
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            copy = Path(tmp)/'replacement'
            shutil.copytree(previous, copy)
            with parked(previous):
                copy.rename(previous)
                try:
                    call('select-profile', '--offer-import', error=unsafe)
                finally:
                    previous.rename(copy)
    third = call('select-profile', '--offer-import')['importOffer']
    assert third['previousDestination'] == str(second) and not third['resume']
    saved = snapshot(previous)
    assert previous.stat().st_ino == identity and json.loads(claim.read_bytes()) == receipt
    assert all(saved[k] == v for k, v in prior.items() if v[2] is not None)
    return dict(control=False, freshRefused=True, olderProfile=bool(older), offeredBothParents=True,
                secondReopened=True, thirdOffered=True, retainedFilesAndClaim=True,
                replacementRefused=bool(older))


def crowded(home, worker, control, *, repeat=False, moved=False):
    """Exercise a refused first import or a legitimate follow-up beside unrelated names."""
    env = private_environment(home)
    data = Path(env['XDG_DATA_HOME'])
    default = data/'immich-folder-watch-prototype'
    independent = data/'new independent profile'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)
    (donor/'config.yaml').write_text('logging: {target: file}\n', encoding='utf-8')
    store = home/'.local/share/immich-folder-watch-imports'
    parent = home/'another-data' if moved else data
    if moved:
        parent.mkdir(mode=0o700)

    def call(*args, error=None, new_home=False):
        environment = dict(env, XDG_DATA_HOME=str(parent)) if new_home else env
        run = subprocess.run([worker, *args], env=environment, capture_output=True, timeout=15)
        assert run.returncode == int(error is not None), (args, run.returncode)
        if error is not None:
            assert not run.stdout and error in json.loads(run.stderr)['error']
            return
        return json.loads(run.stdout)

    if repeat:
        return repeat_import(call, data, store, donor, parent, control)

    first = call('describe')
    before = snapshot(default), snapshot(donor)
    assert not store.exists()
    call('--profile', default, 'import-legacy', donor, error='Existing profiles are preserved')
    assert (store/'writer.lock').is_file() and not list(store.glob('*.json'))
    assert not list(data.glob('ifw-import-*'))
    assert (snapshot(default), snapshot(donor)) == before
    registry = snapshot(store)
    ordinary = dict(path=str(default), selection='default')
    explicit = ('--profile', independent)
    assert call('select-profile') == ordinary
    assert call(*explicit, 'select-profile') == dict(path=str(independent), selection=None)
    assert not independent.exists()
    for i in range(4097):
        (data/f'unrelated-{i:04d}').touch(exist_ok=False)
    files = snapshot(data)
    error = 'directory enumeration limit reached' if control else None
    selected = call('select-profile', error=error)
    scheduled = call('select-profile', '--background', error=error)
    reopened = call('describe', error=error)
    private = call(*explicit, 'describe', error=error)
    if control:
        assert not independent.exists()
        # Verify the original profile is intact despite the failed implicit launch.
        assert call('--profile', default, 'describe')['profileId'] == first['profileId']
    else:
        assert selected == scheduled == ordinary
        assert reopened['profileId'] == first['profileId'] and reopened['revision'] == first['revision']
        assert private['profileId'] != first['profileId']
        assert call(*explicit, 'describe')['profileId'] == private['profileId']
    after = snapshot(data)
    assert {k: v for k, v in after.items() if k.parts[0] != independent.name} == files
    assert snapshot(store) == registry and (snapshot(default), snapshot(donor)) == before
    return dict(control=control, unrelatedFiles=4097, occupiedFirstImportRefused=True,
                implicitOpened=not control, backgroundSelected=not control, independentOpened=not control,
                enumerationLimitRefusals=4 if control else 0, originalProfilePreserved=True,
                donorAndRegistryPreserved=True, unrelatedFilesPreserved=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--stage-from', type=Path, help='older worker for a previously accepted reserved name')
    parser.add_argument('--case', choices=('first', 'manual', 'crowded', 'repeat', 'reserved'), default='first',
                        help='guided or custom first import, crowded data home or crowded repeat handover')
    parser.add_argument('--control', action='store_true', help='require the earlier failure for this case')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    worker = args.worker.resolve(strict=True)
    with worker.open('rb') as binary:
        digest = hashlib.file_digest(binary, 'sha256').hexdigest()
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        if args.stage_from and (args.case != 'reserved' or args.control):
            parser.error('--stage-from requires --case reserved without --control')
        if args.case == 'reserved':
            older = args.stage_from.resolve(strict=True) if args.stage_from else None
            result = reserved_import(Path(tmp), worker, older, args.control)
            if older:
                with older.open('rb') as binary:
                    result['olderSha256'] = hashlib.file_digest(binary, 'sha256').hexdigest()
        elif args.case == 'repeat':
            result = dict(control=args.control)
            for key, moved in (('sameParent', False), ('alternateParent', True)):
                home = Path(tmp)/key
                home.mkdir(mode=0o700)
                result[key] = crowded(home, worker, args.control, repeat=True, moved=moved)
        elif args.case == 'crowded':
            result = crowded(Path(tmp), worker, args.control)
        else:
            with private_peer() as peer:
                result = trial(Path(tmp), worker, peer, args.control, manual=args.case == 'manual')
    if args.case != 'first':
        result['case'] = args.case
    print(json.dumps(dict(result, workerSha256=digest), indent=2))
