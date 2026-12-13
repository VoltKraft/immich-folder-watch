"""Reopen a real import with a synthetic future reservation and two snapshot names.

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
import threading
import time


HERE = Path(__file__).resolve().parent
EPOCH = 621355968000000000
HOUR = 3600 * 10_000_000
PHOTO = b'\xff\xd8synthetic first import\xff\xd9'
NAMES = ('snapshot.partial', 'snapshot.db')
CHECKPOINTS = (False, True, False, True, False)  # initial scan and four restarts


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def identity(path, links=1):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_ino and info.st_nlink == links,
            f'Unexpected file or link count for {path.name}.')
    return [info.st_dev, info.st_ino, info.st_nlink, info.st_size, digest(path)]


def inventory(folder, names, links=1):
    info = folder.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_ino and {p.name for p in folder.iterdir()} == set(names),
            'Unexpected directory or backup inventory.')
    return dict(directory=[info.st_dev, info.st_ino],
                files={name: identity(folder/name, links) for name in names})


def rows(database):
    """Read each stopped database, including a live WAL when present."""
    suffix = '?mode=ro' if Path(str(database)+'-wal').exists() else '?mode=ro&immutable=1'
    with closing(sqlite3.connect(database.as_uri()+suffix, uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Damaged SQLite history.')
        entries = db.execute('SELECT rowid,relative_path,asset_id,file_size,status,direction,'
                             'account_scope,source_key,last_synchronized_at_utc FROM sync_entries').fetchall()
        clocks = db.execute('SELECT account_scope,last_successful_sync_utc FROM sync_account_status').fetchall()
        return entries, clocks


def sealed(folder, sequence, profile_id, config_hash, expected):
    """Check all manifest fields, both payloads and the immutable mapping history."""
    saved = inventory(folder, ('config.yaml', 'snapshot.db', 'recovery.manifest'))
    manifest = (folder/'recovery.manifest').read_bytes()
    header = b'IFWREC01' + sequence.to_bytes(8, 'big') + bytes.fromhex(profile_id) + bytes([1, 7, 0, 0])
    for name in ('config.yaml', 'snapshot.db'):
        *_, size, sha = saved['files'][name]
        header += size.to_bytes(8, 'big') + bytes.fromhex(sha)
    require(manifest == header and saved['files']['config.yaml'][-1] == config_hash
            and rows(folder/'snapshot.db') == expected, 'Backup seal or transfer history changed.')
    return saved


def _exercise(area, worker, env, donor, registry, peer, key):
    """Use only the newly created guest fixtures or their private namespace equivalents."""
    seed, media, profile = area/'seed', area/'media', area/'imported'
    media.mkdir(mode=0o700)

    def call(target, action, *options, draft=None):
        proc = subprocess.run([worker, '--profile', target, action, *options], cwd=area, env=env,
                              input=json.dumps(draft).encode() if draft else b'', capture_output=True, timeout=40)
        require(key.encode() not in proc.stdout + proc.stderr, 'Worker disclosed the synthetic test key.')
        require(proc.returncode == 0, f'Worker exited with {proc.returncode} during {action}.')
        return [json.loads(line) for line in proc.stdout.splitlines()]

    draft, = call(seed, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=key, allowInsecureHttp=True,
                 batchIntervalSeconds=1, sources=[dict(mode='uploadAll', path=str(media), extensions=['.jpg'])])
    call(seed, 'save', draft=draft)
    empty, = call(seed, 'scan')
    require(not any(empty[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), 'Unexpected seed transfer.')
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    with closing(sqlite3.connect((seed/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as source:
        with closing(sqlite3.connect(donor/'sync-state.db')) as copy:
            source.backup(copy)
            require(copy.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',), 'Expected standalone DB.')
    original = inventory(donor, ('config.yaml', 'sync-state.db'))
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


def _run(area, worker, env, donor, registry):
    """Claim both empty directories exclusively and return only our own trees to the temporary area."""
    root = area/'restart'
    root.mkdir(mode=0o700)
    created = {}
    try:
        for folder in (donor, registry):
            folder.mkdir(mode=0o700)
            created[folder] = folder.lstat()
        flow = runpy.run_path(str(HERE/'worker_flow.py'))
        with ThreadingHTTPServer(('127.0.0.1', 0), flow['Peer']) as peer:
            peer.uploads = []
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                result = _exercise(root, worker, env, donor, registry, peer, flow['KEY'])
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


def trial(area, worker, env):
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
    report = _run(area, worker, clean, local/'Immich Folder Watch', local/'immich-folder-watch-imports')
    verify(report, expected)
    return report


def verify(report, worker_sha256):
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
    except (KeyError, TypeError, IndexError) as error:
        raise ValueError('Malformed NTFS restart evidence.') from error
