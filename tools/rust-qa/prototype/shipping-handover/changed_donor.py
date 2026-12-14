"""Reopen or preserve an interrupted import inside a fresh Linux namespace."""
import argparse
from contextlib import closing, nullcontext
import hashlib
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
import time
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from successor_wal import TABLES, change_wal, sha, stopped_rows
from successor_worker import contents, flush_error


CONTROL = '2d1a27d3e303b4e1e43ae4476e2a31f8ba07887fdad012c0d59c6f7dce348fa2'
SAVE_CONTROL = '98c92d3fa4865d6693ea6a2ff445d8b128c1d135a7b635148f49b9fe964c1da9'
FIRST_CONTROL = '0144a03b0c307300ea34da02457cb1ae51ab347db5b8bfd508da2a7e92003e58'
LOGIN_CONTROL = 'b5bc781ec438c14c782989f1d0fce8a50aca60de41b9cee582d9e08effa28d97'
PRESERVE = 'preserve-interrupted-import'
CHANGED = 'The .NET profile changed since handover. Reconcile its newer state before resuming the imported profile.'
ALREADY = 'An installed-profile handover already exists for this user. Open its original destination.'


def private_environment(home):
    env = dict(os.environ, HOME=str(home))
    for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
                'FLATPAK_CONFIG_DIR', 'FLATPAK_SYSTEM_DIR', 'FLATPAK_USER_DIR'):
        directory = home / key.lower()
        directory.mkdir(mode=0o700)
        env[key] = str(directory)
        if key == 'FLATPAK_SYSTEM_DIR':
            subprocess.run(['ostree', f'--repo={directory}/repo', 'init', '--mode=bare-user-only'],
                           check=True, timeout=15)
    return env


def change_yaml(yaml, edit):
    original = yaml.stat()
    digest = sha(yaml)
    time.sleep(0.02)
    if edit == 'same-length':
        yaml.write_text('localization: {language: en}\n', encoding='utf-8')
    os.utime(yaml, ns=(original.st_atime_ns, original.st_mtime_ns))
    after = yaml.stat()
    assert after.st_ino == original.st_ino and after.st_size == original.st_size
    assert after.st_ctime_ns != original.st_ctime_ns and after.st_mtime_ns == original.st_mtime_ns
    assert (sha(yaml) == digest) == (edit == 'metadata-only')


def check_history(pending, staged, *, retired):
    history = contents(pending)
    markers = {Path('active/settings-transactions')}
    if retired:
        markers.add(Path('pending-successor-v1.json'))
    additions = history.keys() - staged.keys()
    assert markers <= additions
    for name in additions - markers:
        # A receipt can create an empty safe-fs staging directory alongside it.
        assert name.parent in {marker.parent for marker in markers}
        assert re.fullmatch(r'\.ifw-internal-[0-9a-f]{32}', name.name)
        assert (pending / name).is_dir() and not any((pending / name).iterdir())
    for name, value in staged.items():
        if name != Path('active'):
            assert history[name] == value, name
        else:
            assert history[name][0] == value[0]
    return history


def check_login(run, home, previous, current, pending, destination, accepted, link):
    command = ('--profile', destination, '--expect-profile', accepted['selection'], 'retired-login-profile')
    expected = {'current': {'path': str(destination), 'selection': accepted['selection']},
                'previous': {'path': str(previous), 'selection': current['selection']}}
    assert run(*command) == expected
    second_link = link.with_name('successor-' + sha(link) + '.json')
    assert json.loads(second_link.read_bytes()) == accepted['importedProfile']
    # A preserved profile cannot stand in for either missing retirement proof.
    for proof in (previous / 'active/settings-transactions', pending / 'active/settings-transactions',
                  pending / 'pending-successor-v1.json', link, second_link):
        parked = home / 'held-proof'
        proof.rename(parked)
        try:
            damaged = contents(home)
            run(*command, refuse=True)
            assert contents(home) == damaged
        finally:
            parked.rename(proof)
        assert run(*command) == expected


def stop_save(home, worker, env, run, previous, applied, *, keep_server=False):
    draft = run('--profile', previous, 'describe')
    batch = draft['maxBatchSize']
    assert batch != 23
    if not keep_server:
        draft['serverUrl'] = 'https://settings.invalid/api'
    draft['maxBatchSize'] = 23
    edit = home / 'edit.json'
    edit.write_text(json.dumps(draft), encoding='utf-8')
    active = previous / 'active'
    marker = active / 'settings-save.receipt'
    staged = active / 'settings-save-next.yaml'
    config = active / 'config.yaml'
    old = config.read_bytes()
    command = ['gdb', '--nx', '--batch', '-iex', 'set debuginfod enabled off',
               '-ex', 'set confirm off', '-ex', 'catch syscall renameat2',
               '-ex', 'condition 1 $r8 == 2', '-ex', f'run --profile {previous} save < {edit}']
    if applied:
        command.extend(['-ex', 'continue'])
    command.extend(['-ex', 'kill', '--args', worker])
    subprocess.run(command, env=env, capture_output=True, timeout=45, check=True)
    assert marker.is_file() and staged.is_file() and (config.read_bytes() != old) == applied
    before, after = (staged, config) if applied else (config, staged)
    assert before.read_bytes() == old and after.read_bytes() != old
    backup = previous / 'backups'
    assert (backup / f'settings-{sha(before)}.yaml').read_bytes() == old
    assert (backup / f'settings-receipt-{sha(marker)}.json').read_bytes() == marker.read_bytes()
    return batch


def interrupted_save(run, previous, current, original, applied, batch):
    active = previous / 'active'
    before = contents(previous)
    selected = run('select-profile', '--offer-import')
    assert 'importOffer' not in selected and selected['selection'] == current['selection']
    assert selected['path'] == str(previous) and contents(previous) == before
    for _ in range(2):
        state = run('--profile', previous, '--expect-profile', selected['selection'], 'describe')
        assert state['maxBatchSize'] == (23 if applied else batch)
        assert not (active / 'settings-save.receipt').exists() and not (active / 'settings-save-next.yaml').exists()
        assert stopped_rows(active / 'sync-state.db') == original
    return dict(edit='save', applied=applied, recovered=True)


def replaced_witness(home, path, run, confirm, proposal):
    """Keep the original inode available while a same-byte replacement occupies its name."""
    parked = home / 'held-settings-witness'
    path.rename(parked)
    try:
        shutil.copy2(parked, path)
        assert not path.samefile(parked) and sha(path) == sha(parked)
        before = contents(home)
        run('select-profile', '--offer-import', refuse=True)
        confirm(proposal, refuse=True)
        assert contents(home) == before
    finally:
        path.rename(home / ('replacement-' + path.name))
        parked.rename(path)


def rows_digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def sealed_history(profile, sequence, profile_id, revision, rows):
    folder = profile / 'backups' / f'ifw-backup-{sequence:016x}'
    settings, snapshot, manifest = (folder / name for name in ('config.yaml', 'snapshot.db', 'recovery.manifest'))
    assert set(folder.iterdir()) == {settings, snapshot, manifest}
    assert sha(settings) == revision and stopped_rows(snapshot) == rows
    header = b'IFWREC01' + sequence.to_bytes(8, 'big') + bytes.fromhex(profile_id) + bytes([1, 7, 0, 0])
    for path in (settings, snapshot):
        assert path.stat().st_nlink == 1
        header += path.stat().st_size.to_bytes(8, 'big') + bytes.fromhex(sha(path))
    assert manifest.read_bytes() == header
    return dict(sequence=sequence, manifestSha256=sha(manifest), databaseSha256=sha(snapshot),
                configSha256=revision, rowsAndIdsSha256=rows_digest(rows))


class Histories(NamedTuple):
    rust: dict
    shipping: dict
    backups: dict
    evidence: dict


def independent_uploads(home, run, previous, current, db, oracle, writable):
    """Advance two copies from the same donor without invalidating the first Save."""
    import overlapping_uploads as shared

    media = home / 'Pictures'
    media.mkdir()
    returned = home / 'returned.db'
    assert not list(db.parent.glob(db.name + '-*'))
    shutil.copyfile(db, returned)
    common = stopped_rows(db)
    active = previous / 'active'
    profile = ('--profile', previous, '--expect-profile', current['selection'])
    with nullcontext(writable.peer) if writable else shared.serving() as peer:
        settings = run(*profile, 'describe')
        settings.update(apiKey=shared.KEY, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                        allowInsecureHttp=True, batchIntervalSeconds=1, maxAttempts=1,
                        sources=[dict(path=str(media), mode='uploadAll', albumName='Parent', extensions=['.jpg'])])
        run(*profile, 'save', draft=settings)
        config = active / 'config.yaml'
        revision = sha(config)
        profile_id = run(*profile, 'describe')['profileId']
        rust_photo, net_photo = media / 'root.jpg', media / 'both.jpg'
        rust_photo.write_bytes(peer.originals[rust_photo.name])
        report, final = run(*profile, 'scan', '--checkpoint')
        assert report['uploaded'] == 1 and not any(report[k] for k in ('failed', 'pending', 'downloaded'))
        assert peer.posts == [rust_photo.name]
        rust = stopped_rows(active / db.name)
        net_photo.write_bytes(peer.originals[net_photo.name])
        subprocess.run([*oracle, config, returned], check=True, timeout=30, capture_output=True)
        assert peer.posts == [rust_photo.name, net_photo.name] and not peer.unexpected
        assert peer.membership == {('Parent', name) for name in peer.posts}
        assert rust_photo.read_bytes() == peer.originals[rust_photo.name]
        assert net_photo.read_bytes() == peer.originals[net_photo.name]
        assert sha(config) == revision
        if writable:
            writable.prepare(config, rust_photo)
    net = stopped_rows(returned)
    for state, photo in ((rust, rust_photo), (net, net_photo)):
        for table in TABLES:
            assert state[table][:len(common[table])] == common[table]
            assert len(state[table]) == len(common[table]) + int(table in ('sync_entries', 'sync_account_status'))
        row, clock = state['sync_entries'][-1], state['sync_account_status'][-1]
        assert row[1] == clock[1] and row[2] == str(media) and row[4] == photo.name
        assert row[6:9] == ('id-' + photo.name, 'Parent', len(peer.originals[photo.name]))
        assert row[10:12] == (0, 0) and row[13] is None
    assert rust['sync_entries'][-1][:4] == net['sync_entries'][-1][:4]
    initial = json.loads((previous / 'import-mapping-checkpoint-v1.json').read_bytes())
    assert initial['profile'] == profile_id and initial['donor'] == current['importedProfile']['sourceGeneration']
    assert initial['reserved'] is True
    receipt = final['checkpoint']
    assert receipt['profileId'] == profile_id and receipt['configSha256'] == revision
    start = sealed_history(previous, initial['sequence'], profile_id, revision, common)
    end = sealed_history(previous, int(receipt['sequence']), profile_id, revision, rust)
    assert end['databaseSha256'] == receipt['databaseSha256'] and start['sequence'] < end['sequence']
    assert stopped_rows(db) == common and not list(home.glob(returned.name + '-*'))
    evidence = dict(initial=start, postUpload=end, signedRowsAndIdsSha256=rows_digest(net),
                    uploads=list(peer.posts), differingMappingRowId=rust['sync_entries'][-1][0])
    return Histories(rust, net, contents(previous / 'backups'), evidence)


def newer_donor(home, run, offer, confirm, reopen, previous, current, shipping, phase, change, control, histories,
                writable):
    active = previous / 'active'
    yaml, db = shipping / 'config.yaml', shipping / 'sync-state.db'
    if histories:
        # Publish the separately advanced .NET copy only after interrupting Save.
        db.rename(home / 'first-donor.db')
        (home / 'returned.db').rename(db)
        if writable:
            yaml.write_bytes(writable.config)
    original = stopped_rows(db)
    retained = histories.rust if histories else original
    assert stopped_rows(active / db.name) == retained
    if histories:
        assert original == histories.shipping
    interrupted = contents(previous)
    main = sha(db)

    def update(index):
        if writable:
            writable.update(change, index, yaml, db)
        elif change == 'yaml':
            language = 'de' if index == 1 else 'en'
            yaml.write_text('localization: {language: ' + language + '}\n', encoding='utf-8')
        else:
            change_wal(db, index)
            assert db.with_name(db.name + '-wal').is_file()
        assert sha(db) == main
        rows = stopped_rows(db)
        assert (rows == original if change == 'yaml' else all(rows[t] != original[t] for t in TABLES))
        return rows

    earlier = update(1)
    saved = contents(home)
    result = dict(phase=phase, edit='save-changed', change=change)
    if control:
        refusal = run('select-profile', '--offer-import', refuse=True)
        assert 'Finish the previous settings change before switching again.' in refusal
        assert CHANGED in run('--profile', previous, 'describe', refuse=True)
        assert contents(home) == saved
        return dict(result, blocked=refusal)

    stale = offer()
    assert contents(home) == saved
    latest = update(2)
    if change == 'wal':
        assert all(latest[t] != earlier[t] for t in TABLES)
    donor = contents(shipping)
    saved = contents(home)
    confirm(stale, refuse=True)
    proposal = offer()
    destination = Path(proposal['destination'])
    assert not proposal['resume'] and not proposal.get('preserveOnly')
    assert proposal['previousDestination'] == str(previous) and not destination.exists()
    assert proposal['token'] != stale['token'] and proposal['destination'] == stale['destination']
    assert contents(home) == saved
    for name in ('settings-save.receipt', 'settings-save-next.yaml'):
        replaced_witness(home, active / name, run, confirm, proposal)
        assert offer() == proposal
    saved = contents(home)
    run('--profile', previous, 'watch', refuse=True)
    assert contents(home) == saved
    accepted = confirm(proposal)
    assert not accepted['alreadyImported']
    assert accepted['importedProfile']['previousSelection'] == current['selection']
    assert accepted['importedProfile']['previousDestination'] == str(previous)
    assert (destination / 'active/config.yaml').read_bytes() == yaml.read_bytes()
    assert stopped_rows(destination / 'active/sync-state.db') == latest
    check_history(previous, interrupted, retired=True)
    retired = contents(previous)
    run('--profile', previous, 'watch', refuse=True)
    for verb in ('describe', 'watch'):
        run('--profile', previous, '--expect-profile', current['selection'], verb, refuse=True)
    reopen(destination, accepted, latest)
    if writable:
        result['writableReturn'] = writable.check(run, reopen, destination, accepted, latest, sealed_history)
    assert contents(previous) == retired and contents(shipping) == donor
    assert stopped_rows(active / db.name) == retained
    if histories:
        assert latest['sync_entries'][-1] == original['sync_entries'][-1] != retained['sync_entries'][-1]
        backups = contents(previous / 'backups')
        assert all(backups[name] == value for name, value in histories.backups.items())
        result['divergent'] = dict(histories.evidence, latestRowsAndIdsSha256=rows_digest(latest),
                                   retiredRowsAndIdsSha256=rows_digest(retained), backupsRetained=True)
    return dict(result, witnessesAndBackupsRetained=True, staleConsentRefused=True,
                replacedReceiptAndYamlRefused=True, retiredWatcherRefused=True, latestReopened=True,
                rows={table: len(latest[table]) for table in TABLES})


def trial(home, args, phase, edit, writable=None):
    env = private_environment(home)
    standalone_case = edit in ('journal', 'marker')
    shipping = home / '.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    shipping.mkdir(parents=True, mode=0o700)
    registry = home / '.local/share/immich-folder-watch-imports'
    yaml, db = shipping / 'config.yaml', shipping / 'sync-state.db'
    if writable:
        # A relative log path would append the worker's activity inside the donor.
        logs = home / 'activity'
        logs.mkdir()
        yaml.write_text('logging: {target: file, logDirectory: ' + str(logs) + '}\n', encoding='utf-8')
    else:
        yaml.write_text('logging: {target: file}\n', encoding='utf-8')
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(args.fixture.read_text(encoding='utf-8'))
        if args.divergent:
            # Keep the fixture's expired removal mark visible during the extra Rust scan.
            with conn:
                assert conn.execute('UPDATE sync_entries SET tombstone_expires_at_utc=? WHERE status=1',
                                    ('2099-01-01T00:00:00.0000000+00:00',)).rowcount == 1
        assert conn.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
    journal = shipping / 'sync-state.db-journal'
    reverse = edit == 'journal-removed' or (args.restart == 'first-stage' and edit == 'marker')
    if reverse:
        with closing(sqlite3.connect(db)) as conn:
            assert conn.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',)
    original = stopped_rows(db)
    assert all(original.values())

    def run(*command, refuse=False, inject=None, draft=None):
        result = subprocess.run([args.worker, *command], env={**env, **(inject or {})},
                                input=json.dumps(draft).encode() if draft is not None else b'',
                                capture_output=True, timeout=30)
        if refuse:
            assert result.returncode == 1 and not result.stdout, (phase, edit, command[:1], result.returncode)
            error = json.loads(result.stderr)['error']
            assert error
            return error.replace(str(home), '$HOME')
        assert result.returncode == 0, (phase, edit, command[:1], result.returncode)
        if command[-1] == '--checkpoint':
            return [json.loads(line) for line in result.stdout.splitlines()]
        return json.loads(result.stdout)

    def offer():
        proposal = run('select-profile', '--offer-import')['importOffer']
        assert proposal['source'] == str(shipping) and proposal['token']
        return proposal

    def confirm(proposal, verb='import-legacy', **options):
        return run('--profile', proposal['destination'], verb, shipping,
                   '--expect-offer', proposal['token'], **options)

    def reopen(path, accepted, expected):
        for options in (('--offer-import',), (), ('--background',)):
            result = run('select-profile', *options)
            assert result['path'] == str(path) and result['selection'] == accepted['selection']
            assert 'importOffer' not in result
        run('--profile', path, '--expect-profile', accepted['selection'], 'describe')
        assert (path / 'active/config.yaml').read_bytes() == yaml.read_bytes()
        assert stopped_rows(path / 'active/sync-state.db') == expected

    first = offer()
    previous = Path(first['destination'])
    if not args.control:
        # The first installed-package query may initialize the private Flatpak cache.
        saved = contents(shipping)
        confirm(first, PRESERVE, refuse=True)
        assert contents(shipping) == saved and not registry.exists() and not previous.exists()
        assert not list(previous.parent.glob('ifw-import-*'))
    if args.restart == 'first-stage':
        claim = registry / 'installed-profile-v1.json'
        witness = registry / 'first-import-v1.json'
        fault = flush_error(args.flush_probe, registry, claim if phase == 'claim' else witness)
        error = confirm(first, refuse=True, inject=fault)
        assert 'os error 5' in error and witness.exists() == (phase == 'witness')
        record = json.loads(claim.read_bytes())
        stage = previous.with_name(record['stagingName'])
        assert not previous.exists() and stopped_rows(stage / 'active/sync-state.db') == original
        resume = offer()
        assert resume['resume'] and 'previousDestination' not in resume and not resume.get('preserveOnly')
        stage_id, staged = stage.stat().st_ino, contents(stage)
        if edit == 'yaml':
            yaml.write_text('localization: {language: de}\n', encoding='utf-8')
        elif edit == 'marker':
            journal.write_bytes(bytes(512))
        else:
            change_wal(db, 1)
        latest = stopped_rows(db)
        assert (all(latest[t] != original[t] for t in TABLES) if edit == 'wal' else latest == original)
        donor = contents(shipping)
        confirm(resume, refuse=True)
        if args.control:
            for _ in range(2):
                assert run('select-profile', '--offer-import', refuse=True) == CHANGED
            assert contents(stage) == staged and contents(shipping) == donor and not previous.exists()
            return dict(phase=phase, edit=edit, blocked=True)
        keep = offer()
        assert keep['resume'] and keep['preserveOnly'] and 'previousDestination' not in keep
        assert keep['preserveFirst'] is True
        assert keep['destination'] == str(previous) and keep['token'] != resume['token']
        confirm(keep, refuse=True)
        confirm(resume, PRESERVE, refuse=True)
        assert contents(stage) == staged and contents(shipping) == donor and not previous.exists()
        marker = Path('active/settings-transactions')
        if edit == 'marker':
            injection = flush_error(args.flush_probe, stage / 'active', stage / marker)
            assert 'os error 5' in confirm(keep, PRESERVE, refuse=True, inject=injection)
            marked = check_history(stage, staged, retired=False)
            assert contents(shipping) == donor and not previous.exists()
            journal.unlink()
            donor = contents(shipping)
            confirm(keep, PRESERVE, refuse=True)
            confirm(resume, refuse=True)
            keep = offer()
            assert keep['preserveFirst'] and keep['preserveOnly'] and keep['resume']
            assert contents(stage) == marked
        assert confirm(keep, PRESERVE) == {'preservedDestination': str(previous)}
        assert previous.stat().st_ino == stage_id and not stage.exists()
        assert json.loads(witness.read_bytes()) == json.loads(claim.read_bytes()) == record
        assert json.loads((previous / marker).read_bytes()) == {
            'format': 'ifw-preserved-import-v1', 'selection': sha(claim)}
        check_history(previous, staged, retired=False)
        run('--profile', previous, 'describe', refuse=True)
        proposal = offer()
        assert proposal['previousDestination'] == str(previous) and not proposal['resume']
        destination = Path(proposal['destination'])
        assert destination != previous
        accepted = confirm(proposal)
        reopen(destination, accepted, latest)
        command = ('--profile', destination, '--expect-profile', accepted['selection'], 'retired-login-profile')
        expected = {'current': {'path': str(destination), 'selection': accepted['selection']},
                    'previous': None}
        def verify_login():
            if args.login_control:
                assert run(*command, refuse=True) == 'Missing previous login destination.'
            else:
                assert run(*command) == expected

        verify_login()
        parked = home / 'held-proof'
        (previous / marker).rename(parked)
        try:
            damaged = contents(home)
            run(*command, refuse=True)
            assert contents(home) == damaged
        finally:
            parked.rename(previous / marker)
        verify_login()
        run('--profile', previous, 'describe', refuse=True)
        check_history(previous, staged, retired=True)
        assert contents(shipping) == donor
        return dict(phase=phase, edit=edit, preserved=True, latestReopened=True,
                    missingMarkerRefused=True, loginHistoryVerified=not args.login_control)
    current = confirm(first)
    reopen(previous, current, original)
    if args.restart in ('save', 'save-changed'):
        histories = independent_uploads(home, run, previous, current, db, args.oracle, writable) if args.divergent else None
        batch = stop_save(home, args.worker, env, run, previous, phase == 'after', keep_server=args.divergent)
        if args.restart == 'save':
            return interrupted_save(run, previous, current, original, phase == 'after', batch)
        return newer_donor(home, run, offer, confirm, reopen, previous, current, shipping, phase, edit,
                           args.control, histories, writable)
    if reverse:
        initial = contents(shipping)
        with journal.open('xb') as file:
            file.write(bytes(512))
    else:
        yaml.write_text('localization: {language: de}\n', encoding='utf-8')
        change_wal(db, 1)
    if standalone_case:
        with closing(sqlite3.connect(db)) as conn:
            assert conn.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',)
        assert not list(shipping.glob('sync-state.db-*'))
    staged_rows = stopped_rows(db)
    assert (staged_rows == original if reverse else all(staged_rows[t] != original[t] for t in TABLES))
    proposal = offer()
    pending = Path(proposal['destination'])
    assert not proposal['resume'] and proposal['previousDestination'] == str(previous)
    active = previous / 'active'
    fence = active / 'settings-transactions'
    link = registry / ('successor-' + current['selection'] + '.json')
    directory, witness = (active, fence) if phase == 'retirement' else (registry, link)
    fault = flush_error(args.flush_probe, directory, witness)
    donor = contents(shipping)
    error = confirm(proposal, refuse=True, inject=fault)
    assert 'os error 5' in error and fence.is_file() and link.exists() == (phase == 'registry')
    record = json.loads(fence.read_bytes())['successor']
    stage = pending.with_name(record['stagingName'])
    assert not pending.exists() and stage.is_dir() and contents(shipping) == donor
    assert stopped_rows(stage / 'active/sync-state.db') == staged_rows
    stage_id, staged = stage.stat().st_ino, contents(stage)
    retired = contents(previous)
    resume = offer()
    assert resume['resume'] and not resume.get('preserveOnly') and resume['destination'] == str(pending)
    result = dict(phase=phase, edit=edit, flush=error, linkVisible=link.exists())
    if edit == 'none':
        if not args.control:
            saved = contents(home)
            confirm(resume, PRESERVE, refuse=True)
            assert saved == contents(home)
        accepted = confirm(resume)
        assert not stage.exists() and pending.stat().st_ino == stage_id
        reopen(pending, accepted, staged_rows)
        assert contents(previous) == retired and contents(shipping) == donor
        return dict(result, resumedOriginal=True)

    if edit == 'wal':
        main = sha(db)
        change_wal(db, 2)
        changed_rows = stopped_rows(db)
        assert sha(db) == main and all(changed_rows[t] != staged_rows[t] for t in TABLES)
    elif reverse:
        journal.unlink()
        assert contents(shipping) == initial
    elif standalone_case:
        standalone = contents(shipping)
        stamps = (yaml.stat().st_ctime_ns, db.stat().st_ctime_ns)
        with journal.open('xb') as file:
            file.write(bytes(512))
    else:
        change_yaml(yaml, edit)
    saved = contents(home)
    result['staleResume'] = confirm(resume, refuse=True)
    if args.control:
        for key in ('reviewPathsAgain', 'foreground'):
            result[key] = run('select-profile', '--offer-import', refuse=True)
            assert result[key] == CHANGED
        result['freshExplicit'] = run('--profile', home / 'fresh', 'import-legacy', shipping, refuse=True)
        assert result['freshExplicit'] == ALREADY
        run('select-profile', refuse=True)
        run('select-profile', '--background', refuse=True)
        assert contents(home) == saved
        return dict(result, blocked=True)

    preserve = offer()
    assert offer() == preserve and preserve['resume'] and preserve['preserveOnly'] is True
    assert preserve['destination'] == str(pending) and preserve['previousDestination'] == str(previous)
    assert preserve['token'] != resume['token']
    confirm(resume, PRESERVE, refuse=True)
    confirm(preserve, refuse=True)
    run('--profile', home / 'fresh', PRESERVE, shipping, '--expect-offer', preserve['token'], refuse=True)
    run('--profile', pending, PRESERVE, shipping, refuse=True)
    run(PRESERVE, shipping, '--expect-offer', preserve['token'], refuse=True)
    assert contents(home) == saved
    if edit == 'metadata-only':
        # A byte-identical directory replacement is a different donor.
        original_dir = home / 'original-donor'
        shipping.rename(original_dir)
        shutil.copytree(original_dir, shipping)
        replaced = contents(home)
        run('select-profile', '--offer-import', refuse=True)
        confirm(preserve, PRESERVE, refuse=True)
        assert contents(home) == replaced
        shipping.rename(home / 'replacement')
        original_dir.rename(shipping)
        assert offer() == preserve
    pending.mkdir()
    occupant = pending / 'keep'
    occupant.write_bytes(b'occupied')
    occupied = contents(home)
    confirm(preserve, PRESERVE, refuse=True)
    assert contents(home) == occupied
    occupant.unlink()
    pending.rmdir()
    if edit == 'wal':
        change_wal(db, 3)
        assert sha(db) == main
        changed = contents(home)
        confirm(preserve, PRESERVE, refuse=True)
        assert contents(home) == changed
        next_offer = offer()
        assert next_offer['token'] != preserve['token'] and next_offer['preserveOnly']
        preserve = next_offer
    expected = stopped_rows(db)
    if edit == 'wal':
        assert all(expected[t] != staged_rows[t] and expected[t] != changed_rows[t] for t in TABLES)
    else:
        assert expected == staged_rows
    donor = contents(shipping)
    if edit == 'same-length':
        # A modified staged copy is never acknowledged or replaced.
        staged_yaml = stage / 'active/config.yaml'
        staged_yaml.write_bytes(yaml.read_bytes())
        altered = contents(home)
        confirm(preserve, PRESERVE, refuse=True)
        assert contents(home) == altered
        staged_yaml.write_bytes(staged[Path('active/config.yaml')][2])
        os.utime(staged_yaml, ns=(staged_yaml.stat().st_atime_ns, staged[Path('active/config.yaml')][1]))
        assert contents(stage) == staged
    lock = stage / 'active/writer.lock'
    held = home / 'held-writer'
    lock.rename(held)
    try:
        missing = contents(home)
        confirm(preserve, PRESERVE, refuse=True)
        assert contents(home) == missing
    finally:
        held.rename(lock)
    assert lock.stat().st_ino == staged[Path('active/writer.lock')][0]
    assert offer() == preserve
    marker = Path('active/settings-transactions')
    if edit == 'marker':
        # Lose the marker flush before the reserved name becomes visible. The
        # original generation returns while B is still a staging directory.
        injection = flush_error(args.flush_probe, stage / 'active', stage / marker)
        error = confirm(preserve, PRESERVE, refuse=True, inject=injection)
        assert 'os error 5' in error and not pending.exists()
        held_marker = check_history(stage, staged, retired=False)[marker]
        assert contents(previous) == retired and contents(shipping) == donor
        journal.unlink()
        donor = contents(shipping)
        interrupted = contents(home)
        current_offer = offer()
        assert current_offer['preserveOnly'] and current_offer['resume']
        assert current_offer['destination'] == str(pending)
        assert current_offer['token'] not in (resume['token'], preserve['token'])
        confirm(current_offer, refuse=True)
        confirm(resume, refuse=True)
        confirm(resume, PRESERVE, refuse=True)
        confirm(preserve, PRESERVE, refuse=True)
        assert contents(home) == interrupted
        preserve = current_offer
    assert confirm(preserve, PRESERVE) == {'preservedDestination': str(pending)}
    assert not stage.exists() and pending.stat().st_ino == stage_id
    assert json.loads(link.read_bytes()) == record
    assert json.loads((pending / marker).read_bytes()) == {
        'format': 'ifw-preserved-import-v1', 'selection': sha(link)}
    archived = check_history(pending, staged, retired=False)
    assert contents(previous) == retired and contents(shipping) == donor
    if standalone_case:
        if edit == 'journal':
            journal.unlink()
            donor = contents(shipping)
        else:
            assert archived[marker] == held_marker
        assert donor == standalone and stamps == (yaml.stat().st_ctime_ns, db.stat().st_ctime_ns)
    before = contents(home)
    confirm(preserve, PRESERVE, refuse=True)
    run('select-profile', refuse=True)
    run('select-profile', '--background', refuse=True)
    for path in (previous, pending):
        refusal = run('--profile', path, 'describe', refuse=True)
        assert run('--profile', path, 'watch', refuse=True) == refusal
    fresh = offer()
    assert not fresh['resume'] and not fresh.get('preserveOnly')
    assert fresh['previousDestination'] == str(pending)
    destination = Path(fresh['destination'])
    assert destination not in (pending, stage, previous) and not destination.exists()
    confirm(fresh, PRESERVE, refuse=True)
    assert contents(home) == before
    accepted = confirm(fresh)
    if reverse:
        assert accepted['importedProfile']['sourceGeneration'] == current['importedProfile']['sourceGeneration']
        result['returnedToFirstGeneration'] = True
    if standalone_case:
        assert accepted['importedProfile']['sourceGeneration'] == record['sourceGeneration']
        result['originalGenerationStillInactive'] = True
    reopen(destination, accepted, expected)
    for path in (previous, pending):
        run('--profile', path, 'describe', refuse=True)
    assert contents(previous) == retired and contents(shipping) == donor
    assert check_history(pending, staged, retired=True)[marker] == archived[marker]
    check_login(run, home, previous, current, pending, destination, accepted, link)
    assert stopped_rows(pending / 'active/sync-state.db') == staged_rows
    extra = {'wal': 'staleWalRefused', 'same-length': 'alteredStageRefused',
             'metadata-only': 'replacedDonorRefused', 'marker': 'markerInterruptedBeforeReversion'}
    if edit in extra:
        result[extra[edit]] = True
    return dict(result, preservedOriginal=True, retiredRefused=True, latestReopened=True, occupiedRefused=True,
                missingWriterRefused=True, preservedMarkerRetained=True, loginPreviousVerified=True,
                rows={table: len(expected[table]) for table in TABLES})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--fixture', type=Path, default=Path('/donor.sql'))
    parser.add_argument('--flush-probe', type=Path, required=True)
    parser.add_argument('--control', action='store_true', help='require the pinned blocked worker for the selected trial')
    parser.add_argument('--login-control', action='store_true', help='require the first login query error at 49418a6f')
    parser.add_argument('--restart', choices=['save', 'save-changed', 'journal-removed', 'first-stage'],
                        help='exercise a second start with an interrupted save or a temporary journal')
    parser.add_argument('--divergent', action='store_true',
                        help='advance independent Rust and signed .NET histories before interrupting Save')
    parser.add_argument('--writable-return', type=Path, metavar='READER',
                        help='scan twice and export the successor to StorageReadback.dll with the signed 3.0.4 Core')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    args = parser.parse_args()
    if not __debug__ or [name for _, name in socket.if_nameindex()] != ['lo']:
        parser.error('Use the isolated Linux namespace in changed-donor.md with assertions enabled.')
    if args.writable_return and not args.divergent:
        parser.error('--writable-return requires --divergent.')
    if args.divergent:
        if args.control or args.restart != 'save-changed' or not args.sdk or not args.signed_package:
            parser.error('--divergent requires --restart save-changed, --sdk and --signed-package without --control.')
    elif args.sdk or args.signed_package:
        parser.error('Only --divergent uses --sdk and --signed-package.')
    worker = sha(args.worker)
    if args.login_control != (args.restart == 'first-stage' and worker == LOGIN_CONTROL):
        parser.error('Use --login-control only with --restart first-stage and the 49418a6f Linux x64 package.')
    if args.restart == 'first-stage':
        if args.control != (worker == FIRST_CONTROL):
            parser.error('Use --restart first-stage --control only with the 9153d990 Linux x64 package.')
    elif args.restart == 'save-changed':
        if args.control != (worker == SAVE_CONTROL):
            parser.error('Use --restart save-changed --control only with the 600e58ab Linux x64 package.')
    elif args.control != (worker == CONTROL) or (args.restart and args.control):
        parser.error('Use --control only with the original 78c47669 Linux x64 package.')
    summary = dict(workerSha256=worker, fixtureSha256=sha(args.fixture), control=args.control, cases=[])
    edits = ['none', 'metadata-only', 'same-length', 'wal', 'journal']
    if not args.control:
        edits.append('marker')
    if args.restart:
        edits = ['yaml', 'wal'] if args.restart in ('save-changed', 'first-stage') else [args.restart]
    saving = args.restart in ('save', 'save-changed')
    phases = ('before', 'after') if saving else ('retirement', 'registry')
    if args.restart == 'first-stage':
        phases = ('claim', 'witness')
        if not args.control:
            edits.append('marker')
    with tempfile.TemporaryDirectory(dir='/tmp') as build:
        if args.divergent:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            import overlapping_uploads as shared
            args.oracle, summary['signedAssemblies'] = shared.compile_oracle(
                args.sdk.resolve(strict=True), args.signed_package.resolve(strict=True), Path(build) / 'reference',
                source='IndependentUpload.cs')
        for phase in phases:
            for edit in edits:
                with tempfile.TemporaryDirectory(dir='/tmp') as root:
                    if args.writable_return:
                        from divergent_return import WritableReturn
                        with shared.serving() as peer:
                            writable = WritableReturn(peer, args.sdk / 'dotnet', args.writable_return)
                            summary['cases'].append(trial(Path(root), args, phase, edit, writable))
                    else:
                        summary['cases'].append(trial(Path(root), args, phase, edit))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
