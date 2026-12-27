"""Check interrupted imports, large albums and retained settings on the disposable NTFS guest.

This constructs an unfinished first backup. It never stops a process or changes
a clock. Run last in the disposable standard account after the other NTFS cases.
"""
from contextlib import closing, contextmanager
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
EPOCH = 621355968000000000
HOUR = 3600 * 10_000_000
PHOTO = b'\xff\xd8synthetic first import\xff\xd9'
NAMES = ('snapshot.partial', 'snapshot.db')
HISTORY_BYTES = 128 * 1024**2
WAL_FAMILY = ('sync-state.db', 'sync-state.db-wal', 'sync-state.db-shm')
MARKED = '2021-01-01T00:00:00.0000000+00:00'
EXPIRES = '2021-01-01T00:02:00.0000000+00:00'
REPLACEMENT = b'synthetic new local original\n'
CHECKPOINTS = (False, True, False, True, False)  # initial scan and four restarts
SAVE_PHASES = ('before', 'linked', 'after')
SAVE_NEXT = 'settings-save-next.yaml'
SAVE_PRIOR = 'settings-save-prior.yaml'
SAVE_RECEIPT = 'settings-save.receipt'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def identity(path, links=1, *, modified=False):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_ino and info.st_nlink == links,
            f'Unexpected file or link count for {path.name}.')
    stamp = [info.st_mtime_ns] if modified else []
    return [info.st_dev, info.st_ino, info.st_nlink, *stamp, info.st_size, digest(path)]


def inventory(folder, names, links=1, *, modified=False):
    info = folder.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_ino and {p.name for p in folder.iterdir()} == set(names),
            'Unexpected directory or backup inventory.')
    return dict(directory=[info.st_dev, info.st_ino],
                files={name: identity(folder/name, links, modified=modified) for name in names})


def rows(database, *, album=False, complete=False):
    """Read each stopped database, including a live WAL when present."""
    suffix = '?mode=ro' if Path(str(database)+'-wal').exists() else '?mode=ro&immutable=1'
    with closing(sqlite3.connect(database.as_uri()+suffix, uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Damaged SQLite history.')
        if complete:
            return tuple(db.execute('SELECT rowid,* FROM ' + table).fetchall()
                         for table in ('sync_entries', 'sync_account_status'))
        extra = ',album_name,tombstone_expires_at_utc' if album else ''
        entries = db.execute('SELECT rowid,relative_path,asset_id,file_size,status,direction,'
                             f'account_scope,source_key,last_synchronized_at_utc{extra} FROM sync_entries').fetchall()
        clocks = db.execute('SELECT account_scope,last_successful_sync_utc FROM sync_account_status').fetchall()
        return entries, clocks


def sealed(folder, sequence, profile_id, config_hash, expected, *, album=False, complete=False):
    """Check all manifest fields, both payloads and the immutable mapping history."""
    saved = inventory(folder, ('config.yaml', 'snapshot.db', 'recovery.manifest'))
    manifest = (folder/'recovery.manifest').read_bytes()
    header = b'IFWREC01' + sequence.to_bytes(8, 'big') + bytes.fromhex(profile_id) + bytes([1, 7, 0, 0])
    for name in ('config.yaml', 'snapshot.db'):
        *_, size, sha = saved['files'][name]
        header += size.to_bytes(8, 'big') + bytes.fromhex(sha)
    require(manifest == header and saved['files']['config.yaml'][-1] == config_hash
            and rows(folder/'snapshot.db', album=album, complete=complete) == expected,
            'Backup seal or transfer history changed.')
    return saved


def _large_donor(db, *, wal=False):
    """Leave a large freelist and one expired 120-second mark in the original worker schema."""
    catalog = 'SELECT name,sql FROM sqlite_master ORDER BY name'
    original = db.execute(catalog).fetchall()
    require(db.execute('PRAGMA auto_vacuum').fetchone() == (0,), 'Expected a retained SQLite freelist.')
    with db:
        db.execute('CREATE TABLE ifw_synthetic_pad(x BLOB)')
        db.execute('INSERT INTO ifw_synthetic_pad VALUES(zeroblob(?))', (HISTORY_BYTES,))
    with db:
        db.execute('DROP TABLE ifw_synthetic_pad')
    if wal:
        require(db.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
                and db.execute('PRAGMA wal_autocheckpoint=0').fetchone() == (0,),
                'Expected the removal and account time in WAL.')
        db.execute('PRAGMA synchronous=FULL')
    with db:
        updated = db.execute('UPDATE sync_entries SET status=1, last_synchronized_at_utc=?, '
                             'tombstone_expires_at_utc=? WHERE relative_path=? AND asset_id=?',
                             (MARKED, EXPIRES, 'remote.jpg', 'remote-id'))
        require(updated.rowcount == 1 and db.execute(
            'UPDATE sync_account_status SET last_successful_sync_utc=?', (MARKED,)).rowcount == 1,
            'Expected one downloaded photo and one account clock.')
    require(db.execute(catalog).fetchall() == original, 'Padding changed the donor schema.')


def _freeze_wal(source, donor):
    """Copy the committed family while the only connection is idle, before the close checkpoint."""
    for name in WAL_FAMILY:
        shutil.copyfile(source/name, donor/name)


def _wal_history(area, donor, original, database, staged):
    """Let SQLite read the WAL only on a disposable copy. It can write the shared memory index."""
    require(inventory(donor, original['files'], modified=True) == original, 'The import changed the WAL donor.')
    with tempfile.TemporaryDirectory(dir=area) as temp:
        scratch = Path(temp)
        main = scratch/'sync-state.db'
        shutil.copyfile(donor/main.name, main)
        (download,), ((scope, clock),) = rows(main, album=True)
        for name in WAL_FAMILY[1:]:
            shutil.copyfile(donor/name, scratch/name)
        before = rows(main, album=True)
        history = rows(main, complete=True)
    (marked,), ((account, previous),) = before
    require(download[:4] == marked[:4] and download[4] == 0 and download[5:8] == marked[5:8]
            and download[6] == scope == account and download[8] > MARKED and download[9:] == ('Summer', None)
            and clock > MARKED and marked[4] == 1 and marked[8:] == (MARKED, 'Summer', EXPIRES)
            and previous == MARKED, 'Expected a removal and clock change committed only to WAL.')
    family = {name: dict(bytes=original['files'][name][-2], sha256=original['files'][name][-1])
              for name in WAL_FAMILY}
    require({p.name for p in database.parent.glob('sync-state.db*')} == {database.name}
            and staged[3] == family[database.name]['bytes'] and staged[4] != family[database.name]['sha256']
            and rows(database, complete=True) == history, 'Expected a standalone copy of the committed WAL history.')
    evidence = dict(donor=family, stagedSha256=staged[4], mainStatus=download[4], mainClock=clock,
                    committedStatus=marked[4], committedClock=previous)
    return before, history, evidence


def _large_scans(call, profile, registry, receipt, donor, original, staged, peer, flow, *, wal=False):
    """Restart from the first sealed import, checking both originals and the new mapping."""
    database = profile/'active/sync-state.db'
    photo = profile.parent/'media/remote.jpg'
    former = profile.parent/'former.jpg'
    if wal:
        before, history, evidence = _wal_history(profile.parent, donor, original, database, staged)
    else:
        before = rows(donor/'sync-state.db', album=True)
        history = rows(donor/'sync-state.db', complete=True)
        require(rows(database, complete=True) == history, 'Staging changed the standalone donor rows.')
    (marked,), ((scope, previous),) = before
    require(marked[1:6] == ('remote.jpg', 'remote-id', len(flow['EXISTING']), 1, 1)
            and marked[6] == scope and marked[8:] == (MARKED, 'Summer', EXPIRES) and previous == MARKED
            and staged[3] > HISTORY_BYTES and rows(database, album=True) == before,
            'Expected the original expired tombstone in the large imported copy.')
    protected = (profile/'legacy-import.json', profile/'active/config.yaml',
                 registry/'installed-profile-v1.json', photo, former)
    initial = [identity(p, modified=True) for p in protected]
    require(initial[1][-1] == receipt['configSha256'], 'Active settings differ from the imported settings.')
    profile_id = (bytes(receipt['activeId']) + b'IFW-PV01').hex()
    scans = []
    for attempt in range(2):
        report, = call(profile, 'scan')
        scans.append({key: report[key] for key in ('uploaded', 'unchanged', 'downloaded', 'pending', 'failed')})
        current = rows(database, album=True)
        (row,), ((account, clock),) = current
        require(row[1:6] == ('remote.jpg', 'local-id', len(REPLACEMENT), 0, 0)
                and row[6:8] == marked[6:8] and row[9:] == ('Summer', None)
                and account == scope and clock > previous and peer.uploads == [REPLACEMENT]
                and peer.assets['local-id']['album'] == flow['COLLECTION'] and peer.assets['remote-id']['trashed']
                and peer.originals == ['remote-id'] and not (peer.trash or peer.creates or peer.renames or peer.removals),
                'Unexpected album membership, mutation or transfer in the large import.')
        require([identity(p, modified=True) for p in protected] == initial and identity(database)[:2] == staged[:2]
                and inventory(donor, original['files'], modified=True) == original,
                'Changed large donor, media or import identity.')
        marker_file = profile/'import-mapping-checkpoint-v1.json'
        marker = json.loads(marker_file.read_bytes())
        sequence = marker['sequence']
        require(marker == dict(profile=profile_id, sequence=sequence, reserved=True, donor=receipt['sourceGeneration']),
                'Incorrect mapping reservation for the large donor.')
        folder = profile/'backups'/f'ifw-backup-{sequence:016x}'
        first = sealed(folder, sequence, profile_id, receipt['configSha256'], history, complete=True)
        observed = rows(database, complete=True), identity(marker_file, modified=True), first
        if not attempt:
            baseline = observed
        require(observed == baseline, 'Repeated scan changed the transfer, clock, reservation or initial seal.')
    return dict(databaseBytes=staged[3], snapshotBytes=first['files']['snapshot.db'][3],
                firstSeal=first['files']['recovery.manifest'][-1], marked=marked[8], expires=marked[10],
                scans=scans, assetId=row[2], accountClock=clock, donorPreserved=True, historyPreserved=True,
                uploads=[hashlib.sha256(data).hexdigest() for data in peer.uploads],
                **({'wal': evidence} if wal else {}))


def _block_replace(config, save):
    """Allow reads and writes but refuse the real worker's replacement of the original."""
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateFileW(str(config), 0x80000000, 3, None, 3, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        save()
    finally:
        require(kernel.CloseHandle(handle), 'Could not release the NTFS Save barrier.')


def _arrange_save(active, phase):
    """Start from the actual refused replace. Change only the last link or rename."""
    config, prior, staged = active/'config.yaml', active/SAVE_PRIOR, active/SAVE_NEXT
    require(phase in SAVE_PHASES and config.samefile(prior) and not config.samefile(staged)
            and identity(config, 2)[-1] != identity(staged)[-1], 'Missing witnessed NTFS replacement.')
    if phase == 'before':
        prior.unlink()
    elif phase == 'after':
        os.replace(staged, config)


def _save_inventory(profile, phase):
    active, backups = profile/'active', profile/'backups'
    receipt = active/SAVE_RECEIPT
    record = json.loads(receipt.read_bytes())
    old, new = (bytes(record[k][1]).hex() for k in ('original', 'replacement'))
    archived = backups/f'settings-receipt-{digest(receipt)}.json'
    backup = backups/f'settings-{old}.yaml'
    paths = dict(config=active/'config.yaml', receipt=receipt, oldBackup=backup, receiptBackup=archived,
                 writer=active/'writer.lock', database=active/'sync-state.db')
    if phase != 'after':
        paths['next'] = active/SAVE_NEXT
    if phase != 'before':
        paths['prior'] = active/SAVE_PRIOR
    require({p for p in active.iterdir() if p.name.lower().startswith('settings-save')} ==
            {p for p in paths.values() if p.name.startswith('settings-save')}
            and set(backups.iterdir()) == {archived, backup},
            'Unexpected interrupted settings or backup inventory.')
    evidence = {k: identity(p, 2 if phase == 'linked' and k in ('config', 'prior') else 1, modified=True)
                for k, p in paths.items()}
    require(evidence['config'][-1] == (new if phase == 'after' else old)
            and evidence.get('next', evidence['config'])[-1] == new and evidence['oldBackup'][-1] == old
            and evidence.get('prior', evidence['config'])[-1] == old and old != new
            and receipt.read_bytes() == archived.read_bytes(), 'Incorrect settings or receipt bytes.')
    return evidence


def _copy_seed(seed, area, donor, *, large=False, wal=False):
    with closing(sqlite3.connect((seed/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect((area if wal else donor)/'sync-state.db')) as copy:
            source.backup(copy)
            require(copy.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',), 'Expected standalone DB.')
            if large:
                _large_donor(copy, wal=wal)
                if wal:
                    _freeze_wal(area, donor)


def _save_changed(area, call, donor, registry, profile, receipt, peer, phase, created):
    """Retire an interrupted Save only after confirming the latest synthetic donor."""
    active = profile/'active'
    dest = donor.parent/'immich-folder-watch-imported'
    require(not os.path.lexists(dest), 'Expected the disposable suggested destination to be absent.')
    token = digest(registry/'installed-profile-v1.json')
    draft, = call(profile, '--expect-profile', token, 'describe')
    require(draft['maxBatchSize'] not in (23, 31), 'Expected distinct saved batch sizes.')
    _block_replace(active/'config.yaml', lambda: call(profile, 'save', draft=dict(draft, maxBatchSize=23),
                                                     refuse=True))
    _arrange_save(active, phase)
    original = _save_inventory(profile, phase)
    require(original['oldBackup'][-1] == receipt['configSha256'], 'Wrong interrupted original settings.')

    def offer():
        selection, = call(None, 'select-profile', '--offer-import')
        item = selection['importOffer']
        require(selection['selection'] == token and Path(item['source']) == donor
                and Path(item['previousDestination']) == profile and Path(item['destination']) == dest
                and item['resume'] is False and not item.get('preserveOnly') and item['token']
                and not os.path.lexists(dest), 'Expected a new foreground import after the interrupted Save.')
        return item['token']

    # Generate both later settings and a real transfer with a separate, ordinary synthetic profile.
    seed = area/'seed'
    changed, = call(seed, 'describe')
    call(seed, 'save', draft=dict(changed, maxBatchSize=31))
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    stale = offer()
    photo = area/'media/one.jpg'
    photo.write_bytes(PHOTO)
    scan, = call(seed, 'scan')
    require(scan['uploaded'] == 1 and not scan['failed'] and peer.uploads == [PHOTO],
            'Expected one new transfer in the synthetic donor.')
    _copy_seed(seed, area, donor)
    latest = inventory(donor, ('config.yaml', 'sync-state.db'), modified=True)
    history = rows(donor/'sync-state.db', complete=True)
    (row,), ((scope, clock),) = rows(donor/'sync-state.db')
    require(row[1:6] == (photo.name, 'synthetic-photo-id', len(PHOTO), 0, 0) and row[6] == scope and clock,
            'Missing donor mapping or account clock.')
    refused = call(dest, 'import-legacy', donor, '--expect-offer', stale, refuse=True)
    require('Review the current paths before importing.' in refused, 'Expected expired donor consent.')
    call(profile, 'watch', refuse=True)
    consent = offer()
    require(consent != stale and _save_inventory(profile, phase) == original,
            'Stale consent survived a new transfer or discovery changed the interrupted Save.')
    confirmed, = call(dest, 'import-legacy', donor, '--expect-offer', consent)
    successor = confirmed['importedProfile']
    require(confirmed['alreadyImported'] is False and successor['previousSelection'] == token
            and Path(successor['previousDestination']) == profile and Path(successor['destination']) == dest
            and Path(successor['source']) == donor and successor['sourceGeneration'] != receipt['sourceGeneration']
            and successor == json.loads((dest/'legacy-import.json').read_bytes())
            and successor == json.loads((profile/'pending-successor-v1.json').read_bytes())['successor']
            and json.loads((active/'settings-transactions').read_bytes()) ==
            dict(format='ifw-retired-import-v1', successor=successor),
            'Missing confirmation or retirement of the previous profile.')
    owned = dest.lstat()
    require(stat.S_ISDIR(owned.st_mode) and owned.st_ino and dest.resolve(strict=True) == dest,
            'Expected a new ordinary destination.')
    created[dest] = owned
    choice = dict(path=str(dest), selection=confirmed['selection'])
    for flags in (('watch',), ('--expect-profile', token, 'watch')):
        require('reserved for an earlier import' in call(profile, *flags, refuse=True),
                'Expected the old watcher to be refused because the profile was retired.')
    yaml = latest['files']['config.yaml'][-1]
    require(digest(dest/'active/config.yaml') == yaml and rows(dest/'active/sync-state.db', complete=True) == history,
            'The newly confirmed profile does not match the latest donor.')
    for flags in (('--offer-import',), ('--background',)):
        selected, = call(None, 'select-profile', *flags)
        require(selected == choice, 'The restart did not select the new profile.')
        reopened, = call(dest, '--expect-profile', choice['selection'], 'describe')
        require(reopened['maxBatchSize'] == 31 and digest(dest/'active/config.yaml') == yaml
                and rows(dest/'active/sync-state.db', complete=True) == history,
                'The new profile lost the latest settings, mapping, row IDs or account clock.')
    retained = _save_inventory(profile, phase)
    require(original == retained and inventory(donor, latest['files'], modified=True) == latest
            and rows(active/'sync-state.db') == ([], []) and peer.uploads == [PHOTO] and photo.read_bytes() == PHOTO,
            'Changed retired Save, donor, transfer count or original.')
    return dict(phase=phase, original=original, retained=retained, staleConsentRefused=True,
                retiredWatcherRefused=True, donorPreserved=True, latestReopened=True, accountClock=clock,
                yamlSha256=yaml, uploads=[hashlib.sha256(PHOTO).hexdigest()])


def worker_calls(area, worker, env, key, *, timeout=40):
    """Run the packaged worker in this fixture and reject disclosure of its synthetic API key."""
    def call(target, action, *options, draft=None, refuse=False):
        prefix = ['--profile', target] if target is not None else []
        proc = subprocess.run([worker, *prefix, action, *options], cwd=area, env=env,
                              input=json.dumps(draft).encode() if draft else b'', capture_output=True,
                              timeout=timeout)
        require(key.encode() not in proc.stdout + proc.stderr, 'Worker disclosed the synthetic test key.')
        if refuse:
            require(proc.returncode == 1 and not proc.stdout and json.loads(proc.stderr)['error'],
                    f'Expected refusal during {action}.')
            return json.loads(proc.stderr)['error']
        require(proc.returncode == 0, f'Worker exited with {proc.returncode} during {action}.')
        return [json.loads(line) for line in proc.stdout.splitlines()]
    return call


def _exercise(area, worker, env, donor, registry, peer, key, *, large_flow=None, wal=False, save_phase=None,
              created=None):
    """Use only the newly created guest fixtures or their private namespace equivalents."""
    seed, media, profile = area/'seed', area/'media', area/'imported'
    media.mkdir(mode=0o700)
    call = worker_calls(area, worker, env, key, timeout=120 if large_flow else 40)

    source_config = dict(mode='uploadAll', path=str(media), extensions=['.jpg'])
    if large_flow:
        source_config.update(mode='sync', albumName='Summer')
        peer.albums = {large_flow['COLLECTION']: 'Summer'}
        peer.assets = {'remote-id': dict(name='remote.jpg', bytes=large_flow['EXISTING'],
                                         album=large_flow['COLLECTION'], trashed=False)}
        peer.broken = False
        peer.creates, peer.renames, peer.removals = [], [], []
        peer.originals, peer.trash, peer.details = [], [], []
    draft, = call(seed, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=key, allowInsecureHttp=True,
                 batchIntervalSeconds=1, sources=[source_config])
    call(seed, 'save', draft=draft)
    seed_scan, = call(seed, 'scan')
    require(not any(seed_scan[k] for k in ('uploaded', 'failed', 'pending'))
            and seed_scan['downloaded'] == int(bool(large_flow)), 'Unexpected seed transfer.')
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    _copy_seed(seed, area, donor, large=bool(large_flow), wal=wal)
    family = WAL_FAMILY if wal else ('sync-state.db',)
    original = inventory(donor, ('config.yaml', *family), modified=bool(large_flow))
    if large_flow:
        photo = media/'remote.jpg'
        require(photo.read_bytes() == large_flow['EXISTING'] and peer.originals == ['remote-id'],
                'Expected one synthetic album download.')
        photo.rename(area/'former.jpg')
        photo.write_bytes(REPLACEMENT)
        peer.assets['remote-id']['trashed'] = True
    else:
        require(rows(donor/'sync-state.db') == ([], []), 'Expected empty donor history.')
    imported, = call(profile, 'import-legacy', donor)
    receipt = imported['importedProfile']
    require(imported['alreadyImported'] is False and Path(receipt['destination']) == profile
            and Path(receipt['source']) == donor and set(receipt['stagedDatabase']) == {'sync-state.db'}
            and receipt['configSha256'] == original['files']['config.yaml'][-1], 'Unexpected import receipt.')
    database = profile/'active/sync-state.db'
    staged = identity(database)
    require(staged[-1] == receipt['stagedDatabase']['sync-state.db']['sha256'], 'Staged database changed.')
    # The receipt binds the active directory before the first profile open.
    profile_id = (bytes(receipt['activeId']) + b'IFW-PV01').hex()
    backups = profile/'backups'
    require(not any(backups.iterdir()) and not peer.uploads, 'Expected a fresh, unopened import.')
    if save_phase:
        return _save_changed(area, call, donor, registry, profile, receipt, peer, save_phase, created)
    if large_flow:
        return _large_scans(call, profile, registry, receipt, donor, original, staged, peer, large_flow, wal=wal)
    first = EPOCH + time.time_ns()//100 + HOUR
    marker = profile/'import-mapping-checkpoint-v1.json'
    with marker.open('x', encoding='utf-8') as stream:
        json.dump(dict(profile=profile_id, donor=receipt['sourceGeneration'], sequence=first, reserved=True), stream)
    partial = backups/f'ifw-backup-{first:016x}'
    partial.mkdir(mode=0o700)
    shutil.copyfile(database, partial/NAMES[0])
    os.link(partial/NAMES[0], partial/NAMES[1])
    before = inventory(partial, NAMES, 2)
    require(before['files'][NAMES[0]] == before['files'][NAMES[1]] and before['files'][NAMES[0]][-1] == staged[-1]
            and identity(database) == staged, 'Expected two names of an independent staged copy.')
    photo = media/'one.jpg'
    photo.write_bytes(PHOTO)
    protected = (marker, profile/'legacy-import.json', profile/'active/config.yaml',
                 registry/'installed-profile-v1.json', photo)
    initial = [identity(p) for p in protected]
    history, scans = [], []
    for index, checkpoint in enumerate(CHECKPOINTS):
        flags = ('--checkpoint',) if checkpoint else ()
        summary, *rest = call(profile, 'scan', *flags)
        require(not any(summary[k] for k in ('failed', 'pending', 'downloaded')) and peer.uploads == [PHOTO]
                and len(rest) == len(flags), f'Unexpected transfer or checkpoint in scan {index}.')
        current = rows(database)
        if index == 0:
            baseline = current
            (row,), ((account, clock),) = baseline
            require(row[1:6] == (photo.name, 'synthetic-photo-id', len(PHOTO), 0, 0)
                    and row[6] == account and clock, 'Expected one committed upload and its account clock.')
            retained, = backups.glob(f'ifw-incomplete-{first:016x}-*')
            require(re.fullmatch('[a-f0-9]{64}', retained.name.split('-')[-1]), 'Missing retained identity.')
        require(current == baseline and identity(database)[:2] == staged[:2]
                and inventory(donor, original['files']) == original and [identity(p) for p in protected] == initial,
                'The donor, media, import receipt, mapping or account clock changed.')
        after = inventory(retained, NAMES, 2)
        require(after == before, 'The interrupted snapshot pair changed.')
        count = len(history) + 1 + len(flags)
        directories = [backups/f'ifw-backup-{n:016x}' for n in range(first, first+count)]
        require(set(backups.iterdir()) == {retained, *directories}, 'Unexpected or missing backup generation.')
        saved = [sealed(folder, first+i, profile_id, receipt['configSha256'], baseline if i else ([], []))
                 for i, folder in enumerate(directories)]
        require(saved[:len(history)] == history, 'Replaced a prior sealed generation.')
        history = saved
        if checkpoint:
            require(rest[0]['checkpoint'] == dict(sequence=str(first+count-1), profileId=profile_id,
                    configSha256=receipt['configSha256'], databaseSha256=history[-1]['files']['snapshot.db'][-1]),
                    'The checkpoint receipt does not match the final seal.')
        scans.append(dict(uploaded=summary['uploaded'], unchanged=summary['unchanged'], checkpoint=checkpoint,
                          lastSequence=first+count-1))
    return dict(syntheticReservation=True, firstSequence=first, finishedTicks=EPOCH+time.time_ns()//100,
                originalPair=before, retainedPair=after, donorPreserved=True, historyPreserved=True,
                accountClock=clock, scans=scans, uploads=[hashlib.sha256(data).hexdigest() for data in peer.uploads],
                seals=[record['files']['recovery.manifest'][-1] for record in history])


@contextmanager
def claim_folders(root, donor, registry):
    """Claim both empty directories exclusively and return only our own trees to the temporary area."""
    created = {}
    try:
        for folder in (donor, registry):
            folder.mkdir(mode=0o700)
            created[folder] = folder.lstat()
        yield created
    finally:
        for folder, info in created.items():
            require(info.st_ino and os.path.samestat(info, folder.lstat()), 'Refusing to move an unrelated directory.')
            folder.rename(root/folder.name)


def _run(area, worker, env, donor, registry, *, large=False, wal=False, save_phase=None):
    require(not wal or large, 'The WAL comparison requires the large import.')
    require(save_phase is None or (save_phase in SAVE_PHASES and not large), 'Unexpected Save phase.')
    name = 'large-wal-import' if wal else 'large-import' if large else 'restart'
    root = area/(f'save-{save_phase}' if save_phase else name)
    root.mkdir(mode=0o700)
    with claim_folders(root, donor, registry) as created:
        flow = runpy.run_path(str(HERE/('sync_flow.py' if large else 'worker_flow.py')))
        with ThreadingHTTPServer(('127.0.0.1', 0), flow['Peer']) as peer:
            peer.uploads = []
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                result = _exercise(root, worker, env, donor, registry, peer, flow['KEY'],
                                   large_flow=flow if large else None, wal=wal, save_phase=save_phase, created=created)
            finally:
                peer.shutdown()
                thread.join()
    result['fixturesRemoved'] = all(not os.path.lexists(p) for p in created)
    result['workerSha256'] = digest(worker)
    return result


def guest_environment(area, worker, env):
    """Run only for the staged NTFS job on the disposable x64 guest."""
    work = Path(r'C:\ifw-ui')
    local = Path(r'C:\Users\ifw-ui\AppData\Local')
    common = Path(r'C:\ProgramData')
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or area.parent != work or not re.fullmatch(r'unlink-[a-z0-9_]+', area.name)
            or worker != work/'app/immich-folder-watch-worker.exe'
            or any(e.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA' or e.get('USERNAME', '').lower() != 'ifw-ui'
                   or Path(e.get('LOCALAPPDATA', '')) != local or Path(e.get('PROGRAMDATA', '')) != common
                   for e in (os.environ, env))
            or any(path.resolve(strict=True) != path for path in (area, worker, local, common))):
        raise RuntimeError('Expected the disposable Windows x64 standard account.')
    known, filesystem = ctypes.create_unicode_buffer(260), ctypes.create_unicode_buffer(64)
    kernel = ctypes.windll.kernel32
    if (ctypes.windll.shell32.SHGetFolderPathW(None, 0x1c, None, 0, known) != 0 or Path(known.value) != local
            or kernel.GetDriveTypeW(work.anchor) != 3 or local.stat().st_dev != area.stat().st_dev
            or not kernel.GetVolumeInformationW(work.anchor, None, 0, None, None, None, filesystem, len(filesystem))
            or filesystem.value != 'NTFS'):
        raise RuntimeError('Expected the disposable local data directory on the same fixed NTFS volume.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    expected = job['packageExecutables'][worker.name]
    require(job['mode'] == 'ntfs-unlink' and digest(worker) == expected
            and job['sourceRevision'] == worker.with_name('REVISION.txt').read_text('ascii').strip()
            and digest(HERE/'worker_flow.py') == job['files']['worker_flow.py'],
            'The guest package or loopback fixture differs from the NTFS job.')
    clean = {k: v for k, v in env.items() if not k.lower().endswith('_proxy')}
    clean['NO_PROXY'] = '127.0.0.1'
    donor, registry = local/'Immich Folder Watch', local/'immich-folder-watch-imports'
    return clean, donor, registry, job


def trial(area, worker, env, *, large=False, wal=False, save_changed=False):
    clean, donor, registry, job = guest_environment(area, worker, env)
    expected = job['packageExecutables'][worker.name]
    report = _run(area, worker, clean, donor, registry)
    if large:
        require(digest(HERE/'sync_flow.py') == job['files']['sync_flow.py'], 'Different large album fixture.')
        report['largeImport'] = _run(area, worker, clean, donor, registry, large=True)
        if wal:
            report['largeWalImport'] = _run(area, worker, clean, donor, registry, large=True, wal=True)
    if save_changed:
        report['saveChanged'] = [_run(area, worker, clean, donor, registry, save_phase=phase)
                                 for phase in SAVE_PHASES]
    verify(report, expected, large=large, wal=wal, save_changed=save_changed)
    return report


def _verify_save(case, phase, worker, sha):
    require(case['phase'] == phase and case['workerSha256'] == worker
            and all(case[k] is True for k in ('staleConsentRefused', 'retiredWatcherRefused',
                                               'donorPreserved', 'latestReopened', 'fixturesRemoved'))
            and case['uploads'] == [hashlib.sha256(PHOTO).hexdigest()]
            and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', case['accountClock']),
            'Incomplete confirmation, retirement or transfer after interrupted Save.')
    names = {'config', 'receipt', 'oldBackup', 'receiptBackup', 'writer', 'database'}
    if phase != 'after':
        names.add('next')
    if phase != 'before':
        names.add('prior')
    original = case['original']
    require(original == case['retained'] and set(original) == names, 'Changed or incomplete retained Save.')
    for snapshot in (original, case['retained']):
        for key in names:
            volume, inode, links, stamp, size, checksum = snapshot[key]
            linked = phase == 'linked' and key in ('config', 'prior')
            require(all(type(n) is int and n > 0 for n in (volume, inode, links, stamp))
                    and links == (2 if linked else 1) and type(size) is int and size >= int(key != 'writer')
                    and sha(checksum), 'Invalid retained Save identity, link count or digest.')
    old = original.get('prior', original['config'])
    new = original.get('next', original['config'])
    require(len({original[k][0] for k in names}) == 1
            and len({original[k][1] for k in names}) == len(names) - int(phase == 'linked')
            and (phase != 'linked' or original['config'] == original['prior'])
            and old[-2:] == original['oldBackup'][-2:] and old[-1] != new[-1]
            and original['receipt'][-2:] == original['receiptBackup'][-2:]
            and sha(case['yamlSha256']) and case['yamlSha256'] not in (old[-1], new[-1]),
            'Inconsistent interrupted settings, original links, backups or later donor.')


def verify(report, worker_sha256, *, large=False, wal=False, save_changed=False):
    """Reject missing or inconsistent guest evidence, including substitutions of a file ID or seal."""
    def sha(value):
        return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value)

    try:
        require(sha(worker_sha256) and report['workerSha256'] == worker_sha256
                and all(report[key] is True for key in ('syntheticReservation', 'donorPreserved',
                                                        'historyPreserved', 'fixturesRemoved'))
                and report['uploads'] == [hashlib.sha256(PHOTO).hexdigest()]
                and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', report['accountClock']),
                'Unexpected worker, transfer or import history.')
        pair = report['originalPair']
        device, directory = pair['directory']
        volume, inode, links, size, checksum = pair['files'][NAMES[0]]
        require(pair == report['retainedPair'] and set(pair['files']) == set(NAMES)
                and pair['files'][NAMES[0]] == pair['files'][NAMES[1]]
                and all(type(n) is int and n > 0 for n in (device, directory, volume, inode, links, size))
                and device == volume and directory != inode and links == 2 and sha(checksum),
                'Unexpected retained directory, link count or file identity.')
        first, end = report['firstSequence'], report['finishedTicks']
        seals = report['seals']
        require(type(first) is int and type(end) is int and EPOCH < end < first <= end+HOUR
                and isinstance(seals, list) and len(seals) == len(set(seals)) == 7 and all(map(sha, seals)),
                'Expected a future reservation and seven distinct sealed backups.')
        sequence = first-1
        require(isinstance(report['scans'], list) and len(report['scans']) == len(CHECKPOINTS),
                'Expected the initial scan and four restarts.')
        for i, (scan, checkpoint) in enumerate(zip(report['scans'], CHECKPOINTS)):
            sequence += 1 + int(checkpoint)
            require(scan['checkpoint'] is checkpoint and type(scan['lastSequence']) is int
                    and scan['lastSequence'] == sequence and type(scan['uploaded']) is int
                    and scan['uploaded'] == int(i == 0) and type(scan['unchanged']) is int
                    and scan['unchanged'] == int(i != 0), 'Unexpected transfer or generation after restart.')
        require(('largeImport' in report) == large, 'Missing or unexpected large-import evidence.')
        require(('saveChanged' in report) == save_changed, 'Missing or unexpected retained Save evidence.')
        if save_changed:
            cases = report['saveChanged']
            require(isinstance(cases, list) and len(cases) == len(SAVE_PHASES), 'Incomplete NTFS Save positions.')
            for case, phase in zip(cases, SAVE_PHASES):
                _verify_save(case, phase, worker_sha256, sha)
        require(('largeWalImport' in report) == wal and (not wal or large), 'Missing or unexpected WAL evidence.')
        for name in ('largeImport', 'largeWalImport'):
            if name not in report:
                continue
            case = report[name]
            require(case['workerSha256'] == worker_sha256
                    and all(case[k] is True for k in ('fixturesRemoved', 'historyPreserved', 'donorPreserved'))
                    and all(type(case[k]) is int and case[k] > HISTORY_BYTES for k in ('databaseBytes', 'snapshotBytes'))
                    and sha(case['firstSeal']) and case['firstSeal'] not in seals
                    and ('wal' in case) == (name == 'largeWalImport')
                    and case['marked'] == MARKED and case['expires'] == EXPIRES
                    and case['assetId'] == 'local-id' and case['uploads'] == [hashlib.sha256(REPLACEMENT).hexdigest()]
                    and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', case['accountClock'])
                    and case['accountClock'] > MARKED, 'Incomplete or inconsistent large-import evidence.')
            require(isinstance(case['scans'], list) and len(case['scans']) == 2, 'Expected two large-import scans.')
            for attempt, scan in enumerate(case['scans']):
                require(scan == dict(uploaded=1-attempt, unchanged=attempt, downloaded=0, failed=0, pending=0)
                        and all(type(n) is int for n in scan.values()), 'Unexpected large-import transfer counts.')
        if wal:
            case = report['largeWalImport']
            proof = case['wal']
            family = proof['donor']
            require(case['firstSeal'] != report['largeImport']['firstSeal']
                    and set(family) == set(WAL_FAMILY)
                    and all(type(family[k]['bytes']) is int and sha(family[k]['sha256']) for k in WAL_FAMILY)
                    and family['sync-state.db']['bytes'] == case['databaseBytes'] == case['snapshotBytes']
                    and family['sync-state.db-wal']['bytes'] > 32 and family['sync-state.db-shm']['bytes'] >= 96
                    and sha(proof['stagedSha256']) and proof['stagedSha256'] != family['sync-state.db']['sha256']
                    and type(proof['mainStatus']) is int and proof['mainStatus'] == 0
                    and type(proof['committedStatus']) is int and proof['committedStatus'] == 1
                    and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', proof['mainClock'])
                    and proof['mainClock'] > MARKED == proof['committedClock'],
                    'Incomplete or inconsistent WAL import evidence.')
    except (KeyError, TypeError, IndexError) as error:
        raise ValueError('Malformed NTFS restart evidence.') from error
