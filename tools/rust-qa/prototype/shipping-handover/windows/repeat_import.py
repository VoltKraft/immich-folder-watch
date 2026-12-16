"""Re-import a real Windows profile after the reinstalled WPF application synchronized it."""
import base64
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
reservation = runpy.run_path(str(HERE.parent / 'successor_reservation.py'))
verify_reservation = reservation['verify_reservation']
trial = runpy.run_path(str(HERE / 'import_trial.py'))
DISC, LOCAL, SOURCE, PREVIOUS, AREA, MEDIA = (trial[k] for k in ('DISC', 'LOCAL', 'SOURCE', 'DEST', 'AREA', 'MEDIA'))
REGISTRY = LOCAL / 'immich-folder-watch-imports'
CLAIM = REGISTRY / 'installed-profile-v1.json'
FIRST_IMPORT = REGISTRY / 'first-import-v1.json'
TRANSFERS = REGISTRY / 'import-transfers.lock'
WPF_ARRIVAL = b'third original uploaded only by the reinstalled .NET worker\n'
RUST_ARRIVAL = b'fourth original after the second transfer to Rust\n'
PHOTO = MEDIA / 'after-second-switch.jpg'
FIRST_LOGIN_REVISIONS = {
    '83b43f00850439d494ff33454609e686cacbaa27',
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc',
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395',
    '3c272064d2a18d5d96035da5ce9e27a22b87c46b',
    'eb9e9adba31ff29759aae2d7de31d744235dcedb',
    '89770be31685d810e66b12843d9d9a5d41d1a5ae',
    '586c6c36fd6116e6927dae12b23f188ab5b7ae96',
    'bc7b7918849bf5d16f182fd3b583315599b774b5',
    'f6ca516cc64acf0c6591f03946548c9c3cc12851',
    '58d546665ad7dd1b74c445563b025ea3dc1974db',
    '2d37d9187c717f32d2100b5fd269165bedfc8515',
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917',
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170',
    '00ef48f4fca976135323ff8f360a69aab3244cb1',
    'a83ecf87cebfabf171644a777eec9df0002b400d',
    'edbe202430b4232cd4c49c5e3728d214f0820b07',
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac',
    '98a2b39f2750335d2ca5c110b3a90fb9591d0d53',
}
FIRST_CHANGED_REVISIONS = FIRST_LOGIN_REVISIONS | {'49418a6fdc5cf8088b27f03eabd72e73af66c2fe'}
CHANGED_DONOR_REVISIONS = FIRST_CHANGED_REVISIONS | {
    'b38fec328663985b84575b55d61cb08c5c904332',
    '9153d990cc4868b043839c9288f9c14f4ef56579',
    '1782c07f84f89d880aa7639234373b7d5db6f225',
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976',
}
CHANGED_LOGIN = AREA/'changed-login.lnk'


def inventory(root):
    return {p.relative_to(root).as_posix(): [p.stat().st_ino, trial['digest'](p)]
            for p in sorted(root.rglob('*')) if p.is_file()}


def selected(worker, *args, refused=False):
    result = subprocess.run([worker, *args], capture_output=True, encoding='utf-8', timeout=35)
    assert trial['FIXTURE']['KEY'] not in result.stdout + result.stderr
    if refused:
        assert result.returncode == 1 and not result.stdout, (args, result.stderr)
        return json.loads(result.stderr)['error']
    if result.returncode:
        raise RuntimeError(result.stderr)
    return json.loads(result.stdout)


def observe(gui, mode, destination=None, clock='', *, previous=PREVIOUS, fresh_desktop=False, login=None,
            capture_selection=None):
    editor = runpy.run_path(str(trial['PROTO'] / 'windows_editor.py'))['EDITOR_INPUT']
    script = editor + (HERE/'launch_controls.ps1').read_text(encoding='ascii') + (HERE/'repeat_import.ps1').read_text(encoding='ascii')
    env = dict(os.environ, IFW_LAUNCH_GUI=str(gui), IFW_REPEAT_MODE=mode, IFW_REPEAT_SOURCE=str(SOURCE),
               IFW_REPEAT_PREVIOUS=str(previous), IFW_REPEAT_DEST=str(destination or ''), IFW_REPEAT_CLOCK=clock,
               IFW_REPEAT_FILE=str(PHOTO), IFW_REPEAT_BYTES=base64.b64encode(RUST_ARRIVAL).decode(),
               IFW_REPEAT_TITLE='Aktualisiertes .NET-Profil übernehmen?', IFW_REPEAT_CONFIRM='Aktualisiertes Profil übernehmen',
               IFW_REPEAT_ERROR='Das gespeicherte Profil konnte nicht geöffnet werden')
    if fresh_desktop:
        env['IFW_REPEAT_FRESH'] = '1'
    if capture_selection:
        assert mode == 'capture' and fresh_desktop and not os.path.lexists(CHANGED_LOGIN)
        env.update(IFW_GUIDED_LOGIN_ARCHIVE=str(CHANGED_LOGIN), IFW_LAUNCH_SELECTION=capture_selection)
    if mode in ('preserve', 'preserve-first'):
        env.update(IFW_CHANGED_TITLE='Das .NET-Profil hat sich geändert', IFW_CHANGED_KEEP='Kopie behalten und prüfen',
                   IFW_CHANGED_RESERVED='Reservierter Zielordner für die Kopie')
    if mode == 'unregistered':
        env.update(IFW_REPEAT_STAGE=str(destination.with_name('ifw-import-42-314')),
                   IFW_REPEAT_STAGE_DE='Eine noch nicht registrierte Kopie blockiert den Profilwechsel.',
                   IFW_REPEAT_KEEP_DE='Bewahren Sie die Kopie auf.')
    if login:
        assert Path(login['target']) == gui
        env.update(IFW_REPEAT_LOGIN_TARGET=login['target'], IFW_REPEAT_LOGIN_ARGS=login['arguments'])
    return trial['WINDOWS']['run_ps'](script, env=env, timeout=100)


def retired_login(gui, previous, destination, selection, login, *, archive=None):
    editor = runpy.run_path(str(trial['PROTO'] / 'windows_editor.py'))['EDITOR_INPUT']
    script = editor + (HERE/'launch_controls.ps1').read_text('ascii') + (HERE/'retired_login.ps1').read_text('ascii')
    archive = archive or AREA/'previous-login.lnk'
    assert trial['digest'](archive) == login['sha256']
    scratch = Path(tempfile.mkdtemp(prefix='retired-login-', dir=AREA))
    env = dict(os.environ, IFW_LAUNCH_GUI=str(gui), IFW_REPEAT_DEST=str(destination), IFW_REPEAT_PREVIOUS=str(previous),
               IFW_REPEAT_SELECTION=selection, IFW_REPEAT_LOGIN_PATH=login['path'], IFW_REPEAT_LOGIN_ARGS=login['arguments'],
               IFW_REPEAT_LOGIN_ARCHIVE=str(archive), IFW_REPEAT_SCRATCH=str(scratch), IFW_REPEAT_PYTHON=sys.executable,
               IFW_REPEAT_ACTION_DE='Früheren Autostarteintrag entfernen', IFW_REPEAT_RETRY_DE='Autostart erneut prüfen',
               IFW_REPEAT_HEADING_DE='Autostarteintrag für das frühere Profil entfernen?', IFW_REPEAT_OVERVIEW_DE='Übersicht')
    report = trial['WINDOWS']['run_ps'](script, env=env, timeout=200)
    original, same, foreign, restored, current = [report[k].split(':') for k in (
        'cancelled', 'refusedIdenticalCopy', 'refusedReplacement', 'reconfirmed', 'current')]
    assert original[1] == same[1] == restored[1] == login['sha256'] and foreign[1] != original[1]
    assert len({int(entry[0]) for entry in (original, same, foreign, restored, current)}) == 5
    assert report['currentArguments'] == f'--autostart --profile "{destination}" --expect-profile {selection}'
    assert report['previous'] == str(previous) and Path(report['currentTarget']) == gui
    assert report['former'] == login['path'] != report['currentPath']
    assert trial['digest'](scratch/'foreign.lnk') == foreign[1]
    return report


def retain_interruption(stage, held, saved, inspect):
    """Resume a failed UI observation only with the original empty NTFS directory."""
    def create():
        assert not os.path.lexists(held)
        stage.mkdir(mode=0o700)
        return stage.lstat().st_ino

    identity = saved('repeat-stage-created', create)

    def check(path):
        info = path.lstat()
        assert stat.S_ISDIR(info.st_mode) and info.st_ino == identity != 0
        assert not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        assert not any(path.iterdir())

    def observe_once():
        check(stage)
        return inspect()

    result = saved('repeat-stage-checked', observe_once)
    if os.path.lexists(stage):
        check(stage)
        assert not os.path.lexists(held)
        stage.rename(held)
    check(held)
    return dict(**result, retainedId=identity)


def directory_id(path):
    info = path.lstat()
    assert stat.S_ISDIR(info.st_mode) and info.st_ino
    assert not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return info.st_dev, info.st_ino


@contextmanager
def temporary_registration(live, isolated, *, original_name='original-registry'):
    """Keep the original directory together and restore it even after a worker refusal or timeout."""
    original = isolated.with_name(original_name)
    expected, test = directory_id(live), directory_id(isolated)
    assert expected[0] == test[0] and expected != test and not os.path.lexists(original)
    live.rename(original)
    try:
        assert directory_id(original) == expected and not os.path.lexists(live)
        isolated.rename(live)
        try:
            assert directory_id(live) == test
            yield
        finally:
            assert directory_id(live) == test and not os.path.lexists(isolated)
            live.rename(isolated)
    finally:
        assert directory_id(original) == expected and not os.path.lexists(live)
        original.rename(live)
        assert directory_id(live) == expected


@contextmanager
def locked_transfer_file(path, expected_id):
    """Block the Windows worker's exclusive lock with one byte beyond EOF."""
    import msvcrt
    with path.open('r+b', buffering=0) as stream:
        info = os.fstat(stream.fileno())
        assert info.st_size == 0 and info.st_ino == expected_id and info.st_nlink == 1
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def first_registration_trial(worker, previous, token):
    """Temporarily disconnect the real first registration on the disposable NTFS guest."""
    assert previous == LOCAL/'immich-folder-watch-imported' and not trial['APP'].exists()
    successor = previous.with_name(previous.name + '-2')
    child = previous/'child'
    assert not os.path.lexists(successor) and not os.path.lexists(child)
    receipt = previous/'legacy-import.json'
    record = json.loads(receipt.read_bytes())
    assert record['source'] == str(SOURCE) and record['destination'] == str(previous)
    assert trial['digest'](receipt) == token

    def metadata(path):
        info = path.lstat()
        assert stat.S_ISREG(info.st_mode) and info.st_ino and info.st_nlink == 1
        assert not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        return [info.st_ino, trial['digest'](path)]

    def fingerprint(held=None, published=previous):
        # Compare only the synthetic fixtures, including empty directories and
        # any extra staging names. Never serialize donor files or settings.
        roots = (REGISTRY, published, SOURCE, AREA/'original-shipping-profile', MEDIA)
        snapshot = []
        for root in roots:
            if root == AREA/'original-shipping-profile' and not os.path.lexists(root):
                continue
            dirs = {p.relative_to(root).as_posix(): directory_id(p)[1] for p in root.rglob('*') if p.is_dir()}
            snapshot.append((root.name, directory_id(root)[1], dirs, inventory(root)))
        snapshot.append(sorted(p.name for p in LOCAL.iterdir() if p.name.lower().startswith(
            ('ifw-import-', 'immich-folder-watch-imported', 'immich-folder-watch-prototype'))))
        assert not os.path.lexists(successor) and not os.path.lexists(published/'child')
        if held:
            snapshot.append(inventory(held))
        return hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()

    def state():
        return dict(registryId=directory_id(REGISTRY)[1], firstId=directory_id(previous)[1],
                    activeId=directory_id(previous/'active')[1], claim=metadata(CLAIM),
                    witness=metadata(FIRST_IMPORT), filesSha256=fingerprint())

    before = state()
    assert before['claim'][0] != before['witness'][0] and before['claim'][1] == before['witness'][1] == token
    for key, registered in (('firstId', 'destinationId'), ('activeId', 'activeId')):
        assert int.from_bytes(bytes(record[registered][8:]), 'big') == before[key]
    original = selected(worker, 'select-profile')
    assert original == dict(path=str(previous), selection=token)
    offer = selected(worker, 'select-profile', '--offer-import')
    assert state() == before

    @contextmanager
    def parked(*paths):
        held = Path(tempfile.mkdtemp(prefix='first-registration-', dir=AREA))
        moved = []
        try:
            assert directory_id(held)[0] == directory_id(REGISTRY)[0]
            for path in paths:
                target = held/path.name
                assert not os.path.lexists(target)
                path.rename(target)
                moved.append((path, target))
            yield held
        finally:
            # Do not replace a competing registration or delete any surviving evidence.
            for path, target in reversed(moved):
                assert not os.path.lexists(path)
                target.rename(path)
            held.rmdir()
        assert state() == before

    with parked(FIRST_IMPORT) as held:
        stable = fingerprint(held)
        older = selected(worker, 'select-profile')
        assert older == original and fingerprint(held) == stable
        assert selected(worker, 'select-profile', '--offer-import') == offer and fingerprint(held) == stable

    def refuse(message, *paths):
        checks = {}
        with parked(*paths) as held:
            stable = fingerprint(held)
            commands = dict(ordinary=('select-profile',), background=('select-profile', '--background'),
                            boundLogin=('--profile', previous, '--expect-profile', token, 'select-profile', '--background'),
                            offer=('select-profile', '--offer-import'),
                            childSelection=('--profile', child, 'select-profile'),
                            childDescribe=('--profile', child, 'describe'),
                            successor=('--profile', successor, 'import-legacy', SOURCE))
            for name, args in commands.items():
                error = selected(worker, *args, refused=True)
                expected = 'Restore the previous import before choosing this directory.' if name.startswith('child') else message
                assert error == expected and fingerprint(held) == stable, (name, error)
                checks[name] = error
        assert selected(worker, 'select-profile') == original and state() == before
        return checks

    missing = refuse('Restore the original installed-profile registration before starting the desktop.', CLAIM)
    missing_profile = 'Restore the missing registration for the existing imported profile.'
    both = refuse(missing_profile, CLAIM, FIRST_IMPORT)

    def blocked(message):
        checks = {}
        for name, args in dict(ordinary=('select-profile',), offer=('select-profile', '--offer-import'),
                               successor=('--profile', successor, 'import-legacy', SOURCE)).items():
            error = selected(worker, *args, refused=True)
            assert error == message and not os.path.lexists(successor), (name, error)
            checks[name] = error
        return checks

    def published_identity(path):
        return dict(firstId=directory_id(path)[1], activeId=directory_id(path/'active')[1],
                    marker=metadata(path/'prototype-v1'), receipt=metadata(path/'legacy-import.json'),
                    filesSha256=hashlib.sha256(json.dumps(inventory(path), sort_keys=True).encode()).hexdigest())

    # Keep the original marker and receipt byte for byte, including the old
    # destination. The moved directory can veto a second import but cannot
    # authorize a launch or a repair of its own registration.
    custom = LOCAL/('QA Archive ' + secrets.token_hex(8))
    assert not os.path.lexists(custom)
    assert (previous/'prototype-v1').read_bytes() == b'Immich Folder Watch imported profile v1\n'
    with parked(CLAIM, FIRST_IMPORT) as held:
        prior = published_identity(previous)
        previous.rename(custom)
        try:
            moved = published_identity(custom)
            assert moved == prior and not os.path.lexists(previous)
            stable = fingerprint(held, custom)
            checks = blocked(missing_profile)
            assert fingerprint(held, custom) == stable and published_identity(custom) == prior
        finally:
            assert directory_id(custom)[1] == before['firstId'] and not os.path.lexists(previous)
            custom.rename(previous)
        restored_files = published_identity(previous)
        assert restored_files == prior and not os.path.lexists(custom)
    sibling = dict(path=str(custom), before=prior, moved=moved, restored=restored_files, checks=checks)

    # Park both records with their real persistent lock as one unit. Only
    # this new synthetic empty file is ever locked by the observer.
    area = Path(tempfile.mkdtemp(prefix='transfer-lease-', dir=AREA))
    isolated = area/'registry'
    isolated.mkdir(mode=0o700)
    test_lock = isolated/TRANSFERS.name
    test_lock.touch(exist_ok=False)
    temporary_id = directory_id(isolated)[1]
    lock_file = metadata(test_lock)
    actual = metadata(TRANSFERS)
    assert actual[1] == lock_file[1] and actual[0] != lock_file[0]
    with temporary_registration(REGISTRY, isolated):
        assert set(REGISTRY.iterdir()) == {TRANSFERS} and metadata(TRANSFERS) == lock_file
        stable = fingerprint()
        unlocked = selected(worker, 'select-profile', refused=True)
        assert unlocked == missing_profile
        with locked_transfer_file(TRANSFERS, lock_file[0]):
            checks = blocked('Quit the imported watcher and restore its missing registration before continuing.')
            assert set(REGISTRY.iterdir()) == {TRANSFERS} and TRANSFERS.stat().st_ino == lock_file[0]
        released = selected(worker, 'select-profile', refused=True)
        assert released == unlocked and fingerprint() == stable and metadata(TRANSFERS) == lock_file
    assert state() == before and metadata(TRANSFERS) == actual and metadata(test_lock) == lock_file
    lease = dict(synthetic=True, registryId=temporary_id, file=lock_file, original=actual,
                 unlocked=unlocked, checks=checks, released=released)

    # A real first import must see neither a registered predecessor nor a
    # published sibling. Keep the existing profile and its registry intact.
    area = AREA/('reserved-name-' + secrets.token_hex(8))
    area.mkdir(mode=0o700)
    isolated, parent = area/'registry', area/'profiles'
    isolated.mkdir(mode=0o700)
    parent.mkdir(mode=0o700)
    assert directory_id(parent)[0] == directory_id(REGISTRY)[0]
    with temporary_registration(REGISTRY, isolated):
        def untouched():
            empty = not any(REGISTRY.iterdir()) and not any(parent.iterdir())
            assert empty
            return dict(registryId=directory_id(REGISTRY)[1], parentId=directory_id(parent)[1],
                        registryAndParentEmpty=empty, filesSha256=fingerprint(area/'original-registry'))

        stable = untouched()
        attempts = []
        for name in ('ifw-import-42-314', 'IfW-ImPoRt-42-314'):
            error = selected(worker, '--profile', parent/name, 'import-legacy', SOURCE, refused=True)
            assert error == 'Choose a different profile name. This name is reserved for an interrupted import.'
            after_attempt = untouched()
            assert after_attempt == stable
            attempts.append(dict(name=name, error=error, after=after_attempt))
    assert state() == before and not any(isolated.iterdir()) and not any(parent.iterdir())
    reserved = dict(parent=str(parent), before=stable, attempts=attempts)
    restored = selected(worker, 'select-profile')
    assert restored == original and selected(worker, 'select-profile', '--offer-import') == offer
    after = state()
    assert after == before
    return dict(workerSha256=trial['digest'](worker), before=before, after=after, original=original,
                older=older, restored=restored, missingClaim=missing, missingBoth=both,
                customSibling=sibling, transferLock=lease, reservedNames=reserved)


def local_reservation_trial(worker, link, claim, choice):
    """Simulate pre-index exclusion records, never a third import or a write to either real profile."""
    first, second = Path(claim['previousDestination']), Path(claim['destination'])
    assert link.parent == REGISTRY and link.name == 'successor-' + claim['previousSelection'] + '.json'
    assert first.parent == second.parent == LOCAL and first != second
    assert json.loads(link.read_bytes()) == claim == json.loads((second/'legacy-import.json').read_bytes())
    assert trial['digest'](link) == choice['selection'] and choice['path'] == str(second)
    first_bytes = CLAIM.read_bytes()
    assert hashlib.sha256(first_bytes).hexdigest() == claim['previousSelection']
    marker = (second/'prototype-v1').read_bytes()
    assert marker == b'Immich Folder Watch imported profile v1\n'
    device, real_id = directory_id(second)
    volume = claim['destinationId'][:8]

    def identity(path):
        dev, inode = directory_id(path)
        assert dev == device
        return volume + list(inode.to_bytes(16, 'big'))

    assert identity(second) == claim['destinationId'] and identity(second/'active') == claim['activeId']

    def fingerprint():
        files = [inventory(path) for path in (REGISTRY, first, second, SOURCE, MEDIA)]
        return dict(registryId=directory_id(REGISTRY)[1], claimId=CLAIM.stat().st_ino,
                    linkId=link.stat().st_ino, index=reservation['reservation_index'](link),
                    firstId=directory_id(first)[1], secondId=directory_id(second)[1],
                    filesSha256=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())

    before = fingerprint()
    assert before['index'] and before['secondId'] == real_id
    scratch = Path(tempfile.mkdtemp(prefix='local-reservation-', dir=AREA))
    isolated, shadow = scratch/'registry', scratch/'second'
    active = shadow/'active'
    for path in (isolated, shadow, active):
        path.mkdir(mode=0o700)

    def write(path, data):
        with path.open('xb') as stream:
            stream.write(data)

    def compact(value):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()

    # The unlinked second receipt still identifies its own root and active directory.
    # No settings, database or credentials are copied into the synthetic profile.
    parent = dict(claim, destination=str(shadow), destinationId=identity(shadow), activeId=identity(active))
    write(shadow/'prototype-v1', marker)
    write(shadow/'legacy-import.json', compact(parent))
    orphan = isolated/link.name
    write(orphan, compact(parent))
    token = trial['digest'](orphan)
    destination, stage = scratch/'immich-folder-watch-imported-3', scratch/'ifw-import-43-315'
    root, fence = shadow/reservation['NAME'], active/'settings-transactions'
    paths = dict(destination=destination/'child', stage=stage/'child')
    checks, visible, damage = {}, {}, {}

    def refusals(*, connected=False, staged=False):
        names = {link, CLAIM} if connected else {link}
        assert set(REGISTRY.iterdir()) == names and os.path.lexists(stage) == staged
        assert not os.path.lexists(destination) and not os.path.lexists(paths['stage'])
        before_files = inventory(scratch), inventory(REGISTRY)
        errors = {key: {verb: selected(worker, '--profile', path, verb, refused=True)
                        for verb in ('select-profile', 'describe')} for key, path in paths.items()}
        assert before_files == (inventory(scratch), inventory(REGISTRY))
        assert set(REGISTRY.iterdir()) == names and os.path.lexists(stage) == staged
        assert not os.path.lexists(destination) and not os.path.lexists(paths['stage'])
        return errors

    with temporary_registration(REGISTRY, isolated):
        assert set(REGISTRY.iterdir()) == {REGISTRY/link.name}
        refusal = selected(worker, 'select-profile', '--offer-import', refused=True)
        assert 'disconnected successor records' in refusal
        controls = {key: selected(worker, '--profile', path, 'select-profile') for key, path in paths.items()}
        assert controls == {key: dict(path=str(path), selection=None) for key, path in paths.items()}
        assert not os.path.lexists(destination) and not os.path.lexists(stage)

        # A visible, pre-registration stage must suffice without either local record.
        # Model only the metadata that identifies the copy. Never copy a database.
        stage.mkdir(mode=0o700)
        (stage/'active').mkdir(mode=0o700)
        stage_id, stage_active = identity(stage), identity(stage/'active')
        pending = dict(parent, previousDestination=str(shadow), previousSelection=token,
                       retainedDestinations=[str(first), str(shadow)], destination=str(destination),
                       stagingName=stage.name, destinationId=stage_id, activeId=stage_active,
                       sourceGeneration=hashlib.sha256(b'IFW synthetic third generation').hexdigest())
        write(stage/'prototype-v1', marker)
        write(stage/'legacy-import.json', compact(pending))
        assert not root.exists() and not fence.exists()
        visible['receipt'] = refusals(staged=True)
        for name in ('prototype-v1', 'legacy-import.json'):
            (stage/name).rename(scratch/name)
        assert set(stage.iterdir()) == {stage/'active'}
        visible['missingReceipt'] = refusals(staged=True)
        for name in ('prototype-v1', 'legacy-import.json'):
            (scratch/name).rename(stage/name)
        parked = scratch/'offline-copy'
        stage.rename(parked)

        write(root, compact(dict(activeId=parent['activeId'], successor=pending)))
        write(fence, compact(dict(format='ifw-retired-import-v1', successor=pending)))
        for case, absent in [('both', None), ('rootOnly', fence), ('fenceOnly', root)]:
            if absent:
                absent.rename(scratch/absent.name)
            try:
                assert root.exists() == (case != 'fenceOnly') and fence.exists() == (case != 'rootOnly')
                checks[case] = refusals()
            finally:
                if absent:
                    assert not os.path.lexists(absent)
                    (scratch/absent.name).rename(absent)

        # Reconnect the chain with a copy of the exact first claim, still without
        # pending-v1. The earlier-login refusal distinguishes a reachable chain.
        write(CLAIM, first_bytes)
        connected = selected(worker, '--profile', first, '--expect-profile', claim['previousSelection'],
                             'select-profile', '--background', refused=True)
        assert 'reserved for an earlier import' in connected
        for case, broken in [('damagedRoot', root), ('damagedFence', fence)]:
            saved = scratch/broken.name
            broken.rename(saved)
            try:
                write(broken, b'{')
                damage[case] = refusals(connected=True)
            finally:
                if os.path.lexists(broken):
                    broken.rename(scratch/('damaged-' + broken.name))
                saved.rename(broken)
        assert CLAIM.read_bytes() == first_bytes
        assert identity(parked) == stage_id and identity(parked/'active') == stage_active
    after = fingerprint()
    assert before == after and selected(worker, 'select-profile') == choice
    return dict(simulated=True, workerSha256=trial['digest'](worker), before=before, after=after,
                shadow=str(shadow), rootId=directory_id(shadow)[1], activeId=directory_id(active)[1],
                orphanSha256=trial['digest'](orphan), rootSha256=trial['digest'](root), fenceSha256=trial['digest'](fence),
                stageId=directory_id(parked)[1], stageActiveId=directory_id(parked/'active')[1],
                stageSha256=trial['digest'](parked/'legacy-import.json'), connectedRefusal=connected,
                visibleStage=visible, connectedDamage=damage, offerRefusal=refusal, controls=controls, checks=checks)


def checked_stage(destination, record, link):
    """Reconstruct only the published, never opened import's own staging slot."""
    assert destination.parent == LOCAL and record['destination'] == str(destination)
    assert re.fullmatch(r'ifw-import-[0-9]+-[0-9]+', record['stagingName'])
    stage = destination.with_name(record['stagingName'])
    assert not os.path.lexists(stage)
    assert json.loads(link.read_bytes()) == record
    assert link.read_bytes() == (destination/'legacy-import.json').read_bytes()
    root = directory_id(destination)
    for path, key in ((destination, 'destinationId'), (destination/'active', 'activeId'), (SOURCE, 'sourceId')):
        assert directory_id(path)[1] == int.from_bytes(bytes(record[key][8:]), 'big')
    files = inventory(destination)
    assert 'active/settings-transactions' not in files and not any((destination/'backups').iterdir())
    assert files['active/config.yaml'][1] == record['configSha256']
    staged = record['stagedDatabase']
    assert 'sync-state.db' in staged
    assert {k for k in files if k.startswith('active/sync-state.db')} == {'active/'+k for k in staged}
    for name, info in staged.items():
        assert files['active/'+name] == [int.from_bytes(bytes(info['id'][8:]), 'big'), info['sha256']]
    destination.rename(stage)
    assert not os.path.lexists(destination) and directory_id(stage) == root and inventory(stage) == files
    return stage, files


def stopped_copy(source, target):
    """Read only a disposable copy, even if opening a WAL creates a shared-memory file."""
    for name in ('sync-state.db', 'sync-state.db-wal', 'sync-state.db-shm', 'sync-state.db-journal'):
        member = source/name
        if os.path.lexists(member):
            entry = member.lstat()
            assert stat.S_ISREG(entry.st_mode) and entry.st_nlink == 1
            assert not getattr(entry, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            with member.open('rb') as original, (target/name).open('xb') as copy:
                shutil.copyfileobj(original, copy)
    return trial['rows'](target, stopped=True)


def compare_changed_first(seed, gui):
    """Before the ordinary switch, stage a stopped WPF copy with its own first registration."""
    assert sys.platform == 'win32' and os.environ['USERNAME'].lower() == 'ifw-ui'
    assert os.environ['COMPUTERNAME'].lower() == 'ifw-desktop-qa' and not trial['APP'].exists()
    worker = gui.with_name(trial['WINDOWS']['WORKER'])
    revision = gui.with_name('REVISION.txt').read_text('ascii').strip()
    assert revision in FIRST_CHANGED_REVISIONS
    digest = trial['digest']
    first = LOCAL/'immich-folder-watch-imported'
    current = LOCAL/(first.name + '-2')
    assert not any(os.path.lexists(p) for p in (first, current, REGISTRY, LOCAL/'immich-folder-watch-prototype'))
    assert digest(worker) == seed['workerSha256'] and trial['fingerprints']() == seed['files']
    scratch = AREA/'first-changed'
    scratch.mkdir()
    copy = scratch/'donor'
    copy.mkdir()
    photos = inventory(MEDIA)
    original = inventory(SOURCE)
    expected = seed['before']
    assert len(expected['sync_entries']) == 1 and stopped_copy(SOURCE, copy) == expected
    clock = expected['sync_account_status'][0]['last_successful_sync_utc']
    shutil.copyfile(SOURCE/'config.yaml', copy/'config.yaml')

    def rows(path):
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            return stopped_copy(path, Path(tmp))

    def offer():
        proposal = selected(worker, 'select-profile', '--offer-import')['importOffer']
        assert proposal['source'] == str(SOURCE) and proposal['token']
        return proposal

    def visit(mode, path):
        connections = []

        class Peer(trial['FIXTURE']['Peer']):
            def handle(self):
                connections.append(True)
                super().handle()

        with trial['peer'](seed['port'], 'unexpected-first-upload', handler=Peer) as server:
            ui = observe(gui, mode, path, clock, previous=first, fresh_desktop=True)
        assert not server.uploads and not ui['startupLinks'] and ui['hwnd'] and ui['exit'] == 0
        if mode == 'preserve-first':
            assert not connections and ui['beforeKeep'] == ui['beforeImport'] == 0
        else:
            assert '0 uploaded' in ui['scan'] and '1 unchanged' in ui['scan']
        return ui

    with temporary_registration(SOURCE, copy, original_name='stopped-wpf'):
        start = offer()
        assert not start['resume'] and 'previousDestination' not in start and start['destination'] == str(first)
        result = selected(worker, '--profile', first, 'import-legacy', SOURCE, '--expect-offer', start['token'])
        record = result['importedProfile']
        assert not result['alreadyImported'] and 'previousSelection' not in record
        token = digest(CLAIM)
        assert digest(FIRST_IMPORT) == token and record['configSha256'] == seed['files']['config.yaml'][1]
        stage, staged = checked_stage(first, record, CLAIM)
        stage_id = directory_id(stage)
        assert rows(stage/'active') == expected
        resume = offer()
        assert resume['resume'] is True and not resume.get('preserveOnly') and 'preserveFirst' not in resume
        assert resume['destination'] == str(first) and 'previousDestination' not in resume
        with (SOURCE/'config.yaml').open('ab') as yaml:
            yaml.write(b'\n# Updated after first registration\n')
        donor = inventory(SOURCE)
        keep = offer()
        assert keep['resume'] is keep['preserveOnly'] is keep['preserveFirst'] is True
        assert 'previousDestination' not in keep and keep['destination'] == str(first) and keep['token'] != resume['token']
        preserve = 'preserve-interrupted-import'
        for verb, proposal in [('import-legacy', resume), ('import-legacy', keep), (preserve, resume), (preserve, None)]:
            args = ('--expect-offer', proposal['token']) if proposal else ()
            assert selected(worker, '--profile', first, verb, SOURCE, *args, refused=True)
            assert inventory(stage) == staged and inventory(SOURCE) == donor and not os.path.lexists(first)
        assert offer() == keep
        kept = visit('preserve-first', first)
        assert not os.path.lexists(stage) and directory_id(first) == stage_id
        link = REGISTRY/('successor-' + token + '.json')
        assert not os.path.lexists(link) and not os.path.lexists(current)

        def retained(successor=None):
            assert selected(worker, '--profile', first, 'watch', refused=True)
            assert digest(CLAIM) == digest(FIRST_IMPORT) == token and directory_id(first) == stage_id
            assert inventory(SOURCE) == donor and rows(SOURCE) == rows(first/'active') == expected
            marker = 'active/settings-transactions'
            assert json.loads((first/marker).read_bytes()) == dict(format='ifw-preserved-import-v1', selection=token)
            files = inventory(first)
            fence = files.pop(marker)
            if successor:
                verify_reservation(files, digest(worker), record, successor, first)
            assert files == staged
            return fence

        fence = retained()
        fresh = offer()
        assert fresh['resume'] is False and not fresh.get('preserveOnly') and 'preserveFirst' not in fresh
        assert fresh['previousDestination'] == str(first) and fresh['destination'] == kept['nextDestination'] == str(current)
        assert fresh['token'] != keep['token']
        accepted = visit('confirm-first', current)
        successor = json.loads(link.read_bytes())
        assert successor['previousSelection'] == token and successor['previousDestination'] == str(first)
        assert successor['destination'] == str(current) and successor['sourceId'] == record['sourceId']
        assert successor['sourceGeneration'] != record['sourceGeneration']
        assert successor['configSha256'] == donor['config.yaml'][1] != record['configSha256']
        choice = dict(path=str(current), selection=digest(link))

        def check_current(ui):
            assert selected(worker, 'select-profile', '--background') == choice
            if revision in FIRST_LOGIN_REVISIONS:
                proof = selected(worker, '--profile', str(current), '--expect-profile', choice['selection'],
                                 'retired-login-profile')
                assert proof == dict(current=choice, previous=None)
                ui['loginHistory'] = proof
            assert all(value in ui['watcher']['command'] for value in choice.values())
            assert digest(current/'legacy-import.json') == digest(link) == choice['selection']
            assert digest(current/'active/config.yaml') == successor['configSha256']
            assert rows(current/'active') == expected and retained(successor) == fence

        check_current(accepted)
        reopened = visit('reopen-first', current)
        check_current(reopened)
        assert inventory(MEDIA) == photos
        for path in (REGISTRY, first, current):
            path.rename(scratch/path.name)
    assert inventory(SOURCE) == original and trial['fingerprints']() == seed['files']
    assert inventory(copy) == donor
    return dict(preserved=dict(path=str(first), selection=token, directoryId=stage_id[1], marker=fence),
                current=choice, kept=kept, accepted=accepted, reopened=reopened,
                resume=resume, keep=keep, fresh=fresh, donor=donor, originalConfig=record['configSha256'],
                importedConfig=successor['configSha256'], firstOfferConnections=0, uploadedBodies=0,
                rowsSha256=hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest())


def compare_changed_donor(roundtrip, repeat, port, gui, saved):
    """Append A -> preserved B -> C after the complete ordinary second handover."""
    assert sys.platform == 'win32' and os.environ['USERNAME'].lower() == 'ifw-ui'
    assert os.environ['COMPUTERNAME'].lower() == 'ifw-desktop-qa' and not trial['APP'].exists()
    worker = gui.with_name(trial['WINDOWS']['WORKER'])
    digest = trial['digest']
    a = Path(repeat['selection']['path'])
    token = repeat['newClaimSha256']
    link_a = REGISTRY / ('successor-' + roundtrip['claimSha256'] + '.json')
    link_b = REGISTRY / ('successor-' + token + '.json')
    held = AREA/'changed-original-donor'
    latest = repeat['rows']['reopened']
    assert len(latest['sync_entries']) == 4 and latest['sync_entries'][-1]['asset_id'] == 'after-second-switch-id'
    clock = latest['sync_account_status'][0]['last_successful_sync_utc']
    assert a.parent == LOCAL and digest(worker) == roundtrip['sha256'][worker.name]
    assert int.from_bytes(bytes(repeat['newClaim']['sourceId'][8:]), 'big') == directory_id(SOURCE)[1]

    def rows(path):
        with tempfile.TemporaryDirectory(dir=AREA) as tmp:
            return stopped_copy(path, Path(tmp))

    def original_claims():
        assert digest(CLAIM) == digest(FIRST_IMPORT) == roundtrip['claimSha256']
        assert digest(link_a) == digest(a/'legacy-import.json') == token
        assert inventory(MEDIA) == repeat['photosAfter'] and rows(a/'active') == latest
        return {p.name: [p.stat().st_ino, digest(p)] for p in (CLAIM, FIRST_IMPORT, link_a)}

    def visit(mode, dest, previous=a, **kwargs):
        connections = []

        class Peer(trial['FIXTURE']['Peer']):
            def handle(self):
                connections.append(True)
                super().handle()

        with trial['peer'](port, 'unexpected-repeat-upload', handler=Peer) as server:
            ui = observe(gui, mode, dest, clock, previous=previous, fresh_desktop=True, **kwargs)
        assert not server.uploads and not ui['startupLinks'] and ui['hwnd'] and ui['exit'] == 0
        if mode == 'preserve':
            assert not connections and ui['beforeKeep'] == ui['beforeImport'] == 0
        else:
            assert '0 uploaded' in ui['scan'] and '4 unchanged' in ui['scan']
        return ui

    def capture():
        assert not os.path.lexists(link_b) and selected(worker, 'select-profile') == repeat['selection']
        ui = visit('capture', a, capture_selection=token)
        login = ui['loginShortcut']
        assert login['disabled'] and Path(login['target']) == gui and login['sha256'] == digest(CHANGED_LOGIN)
        assert login['arguments'] == f'--autostart --profile "{a}" --expect-profile {token}'
        assert token in ui['watcher']['command'] and inventory(SOURCE) == repeat['donorFilesAfter']
        return dict(login=login, claims=original_claims(), files=inventory(a), source=trial['fingerprints']())

    before = saved('changed-login', capture)

    def prepare():
        # Keep the actual WPF files with their IDs. The source directory itself
        # must retain its identity for the pending import to be recoverable.
        assert original_claims() == before['claims'] and trial['fingerprints']() == before['source']
        assert rows(SOURCE) == repeat['rows']['donor']
        held.mkdir()
        for name in before['source']:
            (SOURCE/name).rename(held/name)
        assert inventory(held) == before['source']
        yaml = (held/'config.yaml').read_bytes()
        (SOURCE/'config.yaml').write_bytes(yaml + b'\n# Interrupted synthetic import\n')
        assert stopped_copy(held, SOURCE) == repeat['rows']['donor']
        offer = selected(worker, 'select-profile', '--offer-import')['importOffer']
        b = Path(offer['destination'])
        assert not offer['resume'] and offer['previousDestination'] == str(a) and offer['source'] == str(SOURCE)
        assert b.parent == LOCAL and not os.path.lexists(b)
        result = selected(worker, '--profile', str(b), 'import-legacy', str(SOURCE), '--expect-offer', offer['token'])
        claim = result['importedProfile']
        assert not result['alreadyImported'] and claim['previousSelection'] == token
        assert claim['sourceId'] == repeat['newClaim']['sourceId'] and claim['configSha256'] == digest(SOURCE/'config.yaml')
        assert claim['sourceGeneration'] != repeat['newClaim']['sourceGeneration']
        stage, files = checked_stage(b, claim, link_b)
        assert rows(stage/'active') == repeat['rows']['donor']
        resume = selected(worker, 'select-profile', '--offer-import')['importOffer']
        assert resume['resume'] and not resume.get('preserveOnly') and resume['destination'] == str(b)
        # Leave B closed with the three WPF mappings. Supply the fourth
        # mapping and its account clock only in the changed donor.
        interrupted = AREA/'changed-middle-donor'
        interrupted.mkdir()
        for name in trial['fingerprints']():
            (SOURCE/name).rename(interrupted/name)
        (SOURCE/'config.yaml').write_bytes(yaml + b'\n# Updated synthetic import\n')
        assert stopped_copy(a/'active', SOURCE) == latest
        preserve = selected(worker, 'select-profile', '--offer-import')['importOffer']
        assert preserve['resume'] and preserve['preserveOnly'] and preserve['token'] != resume['token']
        assert preserve['destination'] == str(b) and preserve['previousDestination'] == str(a)
        assert inventory(stage) == files and not os.path.lexists(b)
        return dict(claim=claim, files=files, source=inventory(SOURCE), bToken=digest(link_b))

    pending = saved('changed-stage', prepare)
    claim = pending['claim']
    b = Path(claim['destination'])
    link_c = REGISTRY / ('successor-' + pending['bToken'] + '.json')
    marker = 'active/settings-transactions'

    def retained(current=None):
        assert original_claims() == before['claims'] and inventory(held) == before['source']
        assert inventory(SOURCE) == pending['source'] and rows(SOURCE) == latest
        assert int.from_bytes(bytes(claim['destinationId'][8:]), 'big') == directory_id(b)[1]
        assert digest(link_b) == pending['bToken'] and rows(b/'active') == repeat['rows']['donor']
        a_files, b_files = inventory(a), inventory(b)
        assert json.loads((a/marker).read_bytes()) == dict(format='ifw-retired-import-v1', successor=claim)
        assert json.loads((b/marker).read_bytes()) == dict(format='ifw-preserved-import-v1', selection=pending['bToken'])
        del a_files[marker]
        permanent = b_files.pop(marker)
        verify_reservation(a_files, digest(worker), repeat['newClaim'], claim, a)
        if current:
            verify_reservation(b_files, digest(worker), claim, current, b)
        assert a_files == before['files'] and b_files == pending['files']
        return permanent

    def preserve_copy():
        ui = visit('preserve', b)
        assert not os.path.lexists(link_c) and not os.path.lexists(b.with_name(claim['stagingName']))
        assert selected(worker, '--profile', str(b), 'watch', refused=True)
        fresh = selected(worker, 'select-profile', '--offer-import')['importOffer']
        assert not fresh['resume'] and not fresh.get('preserveOnly') and fresh['previousDestination'] == str(b)
        c = Path(fresh['destination'])
        assert c.parent == LOCAL and c not in (a, b) and not os.path.lexists(c)
        return dict(ui=ui, offer=fresh, marker=retained())

    kept = saved('changed-preserved', preserve_copy)
    c = Path(kept['offer']['destination'])

    def confirm():
        assert selected(worker, 'select-profile', '--offer-import')['importOffer'] == kept['offer']
        ui = visit('confirm-current', c, previous=b)
        current = json.loads(link_c.read_bytes())
        assert current['previousSelection'] == pending['bToken'] and current['previousDestination'] == str(b)
        assert current['retainedDestinations'] == claim['retainedDestinations'] + [str(b)]
        assert current['sourceId'] == claim['sourceId'] and current['sourceGeneration'] != claim['sourceGeneration']
        assert current['configSha256'] == digest(SOURCE/'config.yaml') != claim['configSha256']
        assert current['destination'] == str(c) and digest(link_c) == digest(c/'legacy-import.json')
        assert rows(c/'active') == latest and digest(c/'active/config.yaml') == current['configSha256']
        return dict(ui=ui, claim=current, selection=digest(link_c))

    accepted = saved('changed-confirmed', confirm)
    choice = dict(path=str(c), selection=accepted['selection'])
    reopened = visit('reopen', c)
    assert all(choice['selection'] in ui['watcher']['command'] for ui in (accepted['ui'], reopened))
    assert selected(worker, 'select-profile', '--background') == choice
    proof = selected(worker, '--profile', str(c), '--expect-profile', choice['selection'], 'retired-login-profile')
    assert proof == dict(current=choice, previous=repeat['selection'])

    def cleanup():
        with trial['peer'](port, 'unexpected-login-upload') as server:
            evidence = retired_login(gui, a, c, choice['selection'], before['login'], archive=CHANGED_LOGIN)
        assert not server.uploads and '0 uploaded' in evidence['scan'] and '4 unchanged' in evidence['scan']
        return evidence

    login = saved('changed-cleanup', cleanup)
    assert rows(c/'active') == latest and digest(c/'active/config.yaml') == digest(SOURCE/'config.yaml')
    assert retained(accepted['claim']) == kept['marker'] and digest(link_c) == choice['selection']
    return dict(previous=proof['previous'], preserved=dict(path=str(b), selection=pending['bToken'],
                stagingName=claim['stagingName'], directoryId=directory_id(b)[1], marker=kept['marker']),
                current=choice, originalClaims=before['claims'], loginShortcut=before['login'], retiredLogin=login,
                kept=kept['ui'], accepted=accepted['ui'], reopened=reopened, uploadedBodies=0, mappings=[4, 3, 4],
                sourceId=directory_id(SOURCE)[1], sourceRowsSha256=hashlib.sha256(json.dumps(latest, sort_keys=True).encode()).hexdigest(),
                configSha256=digest(SOURCE/'config.yaml'), previousFilesRetained=True, firstOfferConnections=0)


def fresh(roundtrip, port, gui, saved):
    if roundtrip['sourceRevision'] not in CHANGED_DONOR_REVISIONS:
        return ordinary_repeat(roundtrip, port, gui, saved)
    repeat = saved('repeat-complete', lambda: ordinary_repeat(roundtrip, port, gui, saved))
    compared = saved('changed-complete', lambda: compare_changed_donor(roundtrip, repeat, port, gui, saved))
    return dict(repeat, changedDonor=compared)


def ordinary_repeat(roundtrip, port, gui, saved):
    """Re-import the WPF return from this guest, then replay its previous real login shortcut."""
    worker = gui.with_name(trial['WINDOWS']['WORKER'])
    previous = Path(roundtrip['destination'])
    prior = roundtrip['rows']['rust']
    donor = roundtrip['rows']['wpfReopened']
    login = roundtrip['rust']['reopened']['loginShortcut']
    token = roundtrip['claimSha256']
    assert not trial['APP'].exists() and login['disabled'] and Path(login['target']) == gui
    assert login['arguments'] == f'--autostart --profile "{previous}" --expect-profile {token}'
    assert donor['sync_entries'][:2] == prior['sync_entries'] and len(donor['sync_entries']) == 3
    old_claim = roundtrip['claim']
    successor = REGISTRY / ('successor-' + token + '.json')
    metadata = lambda p: [p.stat().st_ino, trial['digest'](p)]
    clock = lambda rows: rows['sync_account_status'][0]['last_successful_sync_utc']
    read = lambda p: trial['rows'](p, stopped=True)

    def initial():
        assert not successor.exists() and not PHOTO.exists() and read(SOURCE) == donor
        assert json.loads(CLAIM.read_bytes()) == old_claim == json.loads((previous/'legacy-import.json').read_bytes())
        assert read(previous/'active') == prior and trial['digest'](CLAIM) == token
        offer = selected(worker, 'select-profile', '--offer-import')['importOffer']
        dest = Path(offer['destination'])
        assert Path(offer['source']) == SOURCE and Path(offer['previousDestination']) == previous
        assert dest.parent == LOCAL and dest != previous and not dest.exists() and not offer['resume']
        prior_files = inventory(previous)
        assert 'active/settings-transactions' not in prior_files and any(k.startswith('backups/') for k in prior_files)
        photos = inventory(MEDIA)
        assert photos == {Path(p['path']).name: [p['ntfsId'], p['sha256']] for p in roundtrip['photos'].values()}
        return dict(offer=offer, priorFiles=prior_files, donorFiles=inventory(SOURCE), photos=photos, claimFile=metadata(CLAIM))

    first_registration = saved('repeat-first-registration', lambda: first_registration_trial(worker, previous, token))
    baseline = saved('repeat-baseline', initial)
    assert first_registration['before']['claim'] == baseline['claimFile']
    assert first_registration['before']['witness'] == metadata(FIRST_IMPORT)
    offer = baseline['offer']
    dest = Path(offer['destination'])
    active = dest / 'active'

    def retained(claim=None):
        assert metadata(CLAIM) == baseline['claimFile'] and read(previous/'active') == prior
        assert metadata(FIRST_IMPORT) == first_registration['before']['witness']
        assert read(SOURCE) == donor and inventory(SOURCE) == baseline['donorFiles']
        checked = inventory(previous)
        if claim is None:
            assert not successor.exists()
        else:
            assert json.loads(successor.read_bytes()) == claim
            assert json.loads((previous/'active/settings-transactions').read_bytes()) == {
                'format':'ifw-retired-import-v1', 'successor':claim}
            del checked['active/settings-transactions']
            verify_reservation(checked, roundtrip['sha256'][worker.name], old_claim, claim, previous)
        assert checked == baseline['priorFiles']
        for name, identity in baseline['photos'].items():
            assert metadata(MEDIA / name) == identity

    def phase(name, stamp='', *, login_command=None):
        with trial['peer'](port, 'after-second-switch-id') as server:
            ui = observe(gui, name, dest, stamp, previous=previous, fresh_desktop=True, login=login_command)
            assert not ui['startupLinks'] and ui['hwnd'] > 0 and ui['exit'] == 0
            assert server.uploads == ([RUST_ARRIVAL] if name == 'arrival' else [])
            return dict(ui=ui, posted=[hashlib.sha256(body).hexdigest() for body in server.uploads])

    def cancel():
        assert not dest.exists() and selected(worker, 'select-profile', '--offer-import')['importOffer'] == offer
        result = phase('cancel')
        retained()
        assert not dest.exists() and selected(worker, 'select-profile', '--offer-import')['importOffer'] == offer
        return result

    before = saved('repeat-cancelled', cancel)

    def unregistered():
        stage = dest.with_name('ifw-import-42-314')
        result = retain_interruption(stage, AREA / 'unregistered-copy', saved, lambda: phase('unregistered'))
        retained()
        assert not dest.exists() and not stage.exists()
        assert selected(worker, 'select-profile', '--offer-import')['importOffer'] == offer
        return result

    interrupted = saved('repeat-unregistered', unregistered)

    def confirm():
        assert not dest.exists()
        result = phase('confirm', clock(donor))
        imported = read(active)
        assert imported == donor and trial['digest'](active/'config.yaml') == baseline['donorFiles']['config.yaml'][1]
        claim = json.loads(successor.read_bytes())
        assert claim == json.loads((dest/'legacy-import.json').read_bytes())
        assert (claim['source'], claim['previousDestination'], claim['destination']) == (str(SOURCE), str(previous), str(dest))
        assert claim['retainedDestinations'] == [str(previous)] and claim['previousSelection'] == token
        assert claim['sourceGeneration'] != old_claim['sourceGeneration']
        choice = selected(worker, 'select-profile')
        assert choice['selection'] == trial['digest'](successor) != token and Path(choice['path']) == dest
        retained(claim)
        return dict(**result, rows=imported, claim=claim, choice=choice, successorFile=metadata(successor),
                    indexBefore=reservation['reservation_index'](successor))

    accepted = saved('repeat-accepted', confirm)
    claim = accepted['claim']
    offline = saved('repeat-offline', lambda: dict(
        checks=reservation['offline_trial'](worker, successor, previous, dest)))
    local_only = saved('repeat-local-reservation', lambda: local_reservation_trial(
        worker, successor, claim, accepted['choice'])) if accepted.get('indexBefore') else None
    retained(claim)

    def reject_stale():
        stale = selected(worker, '--profile', str(previous), '--expect-profile', token, 'select-profile', '--background', refused=True)
        result = phase('stale', login_command=login)
        assert 'reserved for an earlier import' in stale and result['ui']['detail'] == stale and result['ui']['watcherCount'] == 0
        rows = read(active)
        assert rows == donor and metadata(successor) == accepted['successorFile']
        retained(claim)
        return dict(**result, rows=rows, refusal=stale)

    stale = saved('repeat-stale', reject_stale)

    def transfer():
        assert not PHOTO.exists()
        result = phase('arrival', clock(donor))
        latest = read(active)
        assert len(latest['sync_entries']) == 4 and latest['sync_entries'][:3] == donor['sync_entries']
        fourth = latest['sync_entries'][-1]
        assert fourth['relative_path'] == PHOTO.name and fourth['asset_id'] == 'after-second-switch-id'
        assert clock(latest) > clock(donor) and PHOTO.read_bytes() == RUST_ARRIVAL
        retained(claim)
        return dict(**result, rows=latest)

    arrival = saved('repeat-arrival', transfer)
    final = phase('reopen', clock(arrival['rows']))
    reopened = read(active)
    assert reopened == arrival['rows'] and metadata(successor) == accepted['successorFile']
    retained(claim)
    new_token = accepted['choice']['selection']
    assert all(new_token in visit['ui']['watcher']['command'] for visit in (accepted,arrival,final))
    def cleanup_login():
        with trial['peer'](port, 'after-second-switch-id') as server:
            result = retired_login(gui, previous, dest, new_token, login)
            assert not server.uploads and read(active) == reopened
            retained(claim)
            return result
    cleanup = saved('repeat-login-cleanup', cleanup_login)
    index_after = reservation['reservation_index'](successor)
    held = AREA / 'unregistered-copy'
    assert held.stat().st_ino == interrupted['retainedId'] and not any(held.iterdir())
    reservation['verify_index'](roundtrip['sha256'][worker.name], token,
                                inventory(previous).get(reservation['NAME'], [None, None])[1],
                                accepted.get('indexBefore'), index_after)
    return dict(offer=offer, priorClaim=old_claim, priorClaimSha256=token, newClaim=claim, newClaimSha256=new_token,
                firstRegistration=first_registration,
                indexBefore=accepted.get('indexBefore'), indexAfter=index_after, offlineReservations=offline['checks'],
                selection=accepted['choice'], staleLoginRefusal=stale['refusal'], loginShortcut=login, retiredLogin=cleanup,
                unregisteredCopy=interrupted, localReservation=local_only, cancelled=before['ui'], accepted=accepted['ui'],
                staleLogin=stale['ui'], arrival=arrival['ui'], reopened=final['ui'],
                rows=dict(donor=donor,imported=accepted['rows'],afterStaleLogin=stale['rows'],latest=arrival['rows'],reopened=reopened),
                uploads={name:visit['posted'] for name,visit in [('cancel',before),('confirm',accepted),('staleLogin',stale),('arrival',arrival),('reopen',final)]},
                photosBefore=baseline['photos'], photosAfter=inventory(MEDIA), priorFilesBefore=baseline['priorFiles'], priorFilesAfter=inventory(previous),
                donorFilesBefore=baseline['donorFiles'], donorFilesAfter=inventory(SOURCE), claimFileBefore=baseline['claimFile'], claimFileAfter=metadata(CLAIM),
                fence=json.loads((previous/'active/settings-transactions').read_bytes()), successorFile=metadata(successor))


def run():
    platform = trial['WINDOWS']['preflight']()
    manifest = json.loads((DISC/'manifest.json').read_bytes())
    assert all(trial['digest'](DISC/name) == value for name, value in manifest['files'].items())
    stage = manifest['stage']
    assert stage in ('repeat-control', 'repeat-import') and not trial['APP'].exists()
    returned = json.loads((DISC/'returned-wpf.json').read_bytes())
    assert returned['status'] == 'passed' and returned['result']['stage'] == 'rollback'
    donor = returned['result']['result']['shippingRows']
    seed = json.loads((AREA/'seed.json').read_bytes())
    switch = json.loads((AREA/'switch.json').read_bytes())
    prior = switch['rows']
    assert trial['rows'](SOURCE, stopped=True) == donor and trial['rows'](PREVIOUS/'active', stopped=True) == prior
    assert donor['sync_entries'][:2] == prior['sync_entries'] and [r['asset_id'] for r in donor['sync_entries']] == [
        'old-wpf-asset', 'new-rust-asset', 'after-return-id']
    clock = donor['sync_account_status'][0]['last_successful_sync_utc']
    assert clock > prior['sync_account_status'][0]['last_successful_sync_utc']
    originals = {'from-dotnet.jpg': trial['ORIGINAL'], 'from-rust.jpg': trial['NEW'], 'after-return.jpg': WPF_ARRIVAL}
    assert all((MEDIA/name).read_bytes() == value for name, value in originals.items()) and not PHOTO.exists()
    photos = inventory(MEDIA)
    source_files, prior_files, claim_hash = trial['fingerprints'](), inventory(PREVIOUS), trial['digest'](CLAIM)
    old_claim = json.loads(CLAIM.read_bytes())
    assert old_claim == switch['imported']['importedProfile'] == json.loads((PREVIOUS/'legacy-import.json').read_bytes())
    assert Path(old_claim['destination']) == PREVIOUS and Path(old_claim['source']) == SOURCE
    assert (MEDIA/'from-dotnet.jpg').stat().st_ino == seed['mediaIdentity']

    successor = REGISTRY / ('successor-' + claim_hash + '.json')
    assert not successor.exists() and 'active/settings-transactions' not in prior_files

    def preserved(new_claim=None):
        assert trial['fingerprints']() == source_files and trial['rows'](SOURCE, stopped=True) == donor
        assert trial['digest'](CLAIM) == claim_hash and trial['rows'](PREVIOUS/'active', stopped=True) == prior
        retained = inventory(PREVIOUS)
        if new_claim is None:
            assert not successor.exists()
        else:
            assert json.loads(successor.read_bytes()) == new_claim
            assert json.loads((PREVIOUS/'active/settings-transactions').read_bytes()) == {
                'format': 'ifw-retired-import-v1', 'successor': new_claim}
            del retained['active/settings-transactions']
            verify_reservation(retained, result['workerSha256'], old_claim, new_claim, PREVIOUS)
        assert retained == prior_files
        for name, metadata in photos.items():
            path = MEDIA / name
            assert [path.stat().st_ino, trial['digest'](path)] == metadata

    with tempfile.TemporaryDirectory(prefix='ifw-repeat-package-') as tmp:
        pair = Path(tmp)
        package = trial['unpack_package'](pair)
        worker, gui = (pair / trial['WINDOWS'][key] for key in ('WORKER', 'GUI'))
        result = dict(packageSha256=package['sha256'], workerSha256=trial['digest'](worker), guiSha256=trial['digest'](gui),
                      priorClaimSha256=claim_hash, returnedWpfReceiptSha256=trial['digest'](DISC/'returned-wpf.json'),
                      previousRowIds=[r['rowid'] for r in prior['sync_entries']], sourceFiles=source_files,
                      sourceRows=donor, originalMedia=photos)
        claim = None
        with trial['peer'](seed['port'], 'after-second-switch-id') as peer:
            if stage == 'repeat-control':
                error = selected(worker, 'select-profile', '--offer-import', refused=True)
                assert 'changed since handover' in error
                blocked = observe(gui, 'old')
                assert 'changed since handover' in blocked['detail']
                assert trial['digest'](CLAIM) == claim_hash and not peer.uploads
                result.update(error=error, blocked=blocked)
            else:
                offer = selected(worker, 'select-profile', '--offer-import')['importOffer']
                dest = Path(offer['destination'])
                assert Path(offer['source']) == SOURCE and Path(offer['previousDestination']) == PREVIOUS
                assert dest.parent == LOCAL and dest != PREVIOUS and not dest.exists()
                before = observe(gui, 'cancel', dest)
                assert not dest.exists() and not peer.uploads and trial['digest'](CLAIM) == claim_hash
                preserved()
                assert selected(worker, 'select-profile', '--offer-import')['importOffer'] == offer
                accepted = observe(gui, 'confirm', dest, clock)
                assert not peer.uploads and trial['rows'](dest/'active', stopped=True) == donor
                assert trial['digest'](dest/'active/config.yaml') == source_files['config.yaml'][1]
                claim = json.loads(successor.read_bytes())
                assert claim == json.loads((dest/'legacy-import.json').read_bytes()) and Path(claim['destination']) == dest
                assert claim['previousSelection'] == claim_hash and Path(claim['previousDestination']) == PREVIOUS
                token = selected(worker, 'select-profile')['selection']
                assert token == trial['digest'](successor) != claim_hash
                stale = selected(worker, '--profile', str(PREVIOUS), '--expect-profile', claim_hash,
                                 'select-profile', '--background', refused=True)
                assert 'reserved for an earlier import' in stale and not peer.uploads
                arrival = observe(gui, 'arrival', dest, clock)
                latest = trial['rows'](dest/'active', stopped=True)
                assert latest['sync_entries'][:3] == donor['sync_entries'] and len(latest['sync_entries']) == 4
                assert latest['sync_entries'][3]['asset_id'] == 'after-second-switch-id'
                assert PHOTO.read_bytes() == RUST_ARRIVAL and peer.uploads == [RUST_ARRIVAL]
                final = observe(gui, 'reopen', dest, latest['sync_account_status'][0]['last_successful_sync_utc'])
                assert trial['rows'](dest/'active', stopped=True) == latest and peer.uploads == [RUST_ARRIVAL]
                assert len({ui['pid'] for ui in (before, accepted, arrival, final)}) == 4
                assert all(token in ui['watcher']['command'] for ui in (accepted, arrival, final))
                result.update(offer=offer, cancelled=before, accepted=accepted, arrival=arrival, reopened=final,
                              newClaimSha256=token, staleLoginRefusal=stale, latest=latest,
                              posted=[hashlib.sha256(body).hexdigest() for body in peer.uploads])
            preserved(claim)
        result.update(priorFiles=prior_files, previousProfilePreserved=True, donorPreserved=True)
    return dict(stage=stage, platform=platform, manifestSha256=trial['digest'](DISC/'manifest.json'), result=result)


if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=True))
