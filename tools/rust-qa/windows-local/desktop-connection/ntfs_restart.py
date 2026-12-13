"""Check an interrupted import and, on newer packages, a separate large album import.

This constructs an unfinished first backup. It never stops a process or changes
a clock. Run last in the disposable standard account after the other NTFS cases.
"""
from contextlib import closing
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


def _exercise(area, worker, env, donor, registry, peer, key, *, large_flow=None, wal=False):
    """Use only the newly created guest fixtures or their private namespace equivalents."""
    seed, media, profile = area/'seed', area/'media', area/'imported'
    media.mkdir(mode=0o700)

    def call(target, action, *options, draft=None):
        proc = subprocess.run([worker, '--profile', target, action, *options], cwd=area, env=env,
                              input=json.dumps(draft).encode() if draft else b'', capture_output=True,
                              timeout=120 if large_flow else 40)
        require(key.encode() not in proc.stdout + proc.stderr, 'Worker disclosed the synthetic test key.')
        require(proc.returncode == 0, f'Worker exited with {proc.returncode} during {action}.')
        return [json.loads(line) for line in proc.stdout.splitlines()]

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
    with closing(sqlite3.connect((seed/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect((area if wal else donor)/'sync-state.db')) as copy:
            source.backup(copy)
            require(copy.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',), 'Expected standalone DB.')
            if large_flow:
                _large_donor(copy, wal=wal)
                if wal:
                    _freeze_wal(area, donor)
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


def _run(area, worker, env, donor, registry, *, large=False, wal=False):
    """Claim both empty directories exclusively and return only our own trees to the temporary area."""
    require(not wal or large, 'The WAL comparison requires the large import.')
    root = area/('large-wal-import' if wal else 'large-import' if large else 'restart')
    root.mkdir(mode=0o700)
    created = {}
    try:
        for folder in (donor, registry):
            folder.mkdir(mode=0o700)
            created[folder] = folder.lstat()
        flow = runpy.run_path(str(HERE/('sync_flow.py' if large else 'worker_flow.py')))
        with ThreadingHTTPServer(('127.0.0.1', 0), flow['Peer']) as peer:
            peer.uploads = []
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                result = _exercise(root, worker, env, donor, registry, peer, flow['KEY'],
                                   large_flow=flow if large else None, wal=wal)
            finally:
                peer.shutdown()
                thread.join()
    finally:
        for folder, info in created.items():
            require(info.st_ino and os.path.samestat(info, folder.lstat()), 'Refusing to move an unrelated directory.')
            folder.rename(root/folder.name)
    result['fixturesRemoved'] = all(not os.path.lexists(p) for p in created)
    result['workerSha256'] = digest(worker)
    return result


def trial(area, worker, env, *, large=False, wal=False):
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
    report = _run(area, worker, clean, donor, registry)
    if large:
        require(digest(HERE/'sync_flow.py') == job['files']['sync_flow.py'], 'Different large album fixture.')
        report['largeImport'] = _run(area, worker, clean, donor, registry, large=True)
        if wal:
            report['largeWalImport'] = _run(area, worker, clean, donor, registry, large=True, wal=True)
    verify(report, expected, large=large, wal=wal)
    return report


def verify(report, worker_sha256, *, large=False, wal=False):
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
