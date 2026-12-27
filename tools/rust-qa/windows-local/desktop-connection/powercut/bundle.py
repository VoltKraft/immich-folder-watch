"""Validate the full portable Windows x64 payload on each side of the DVD."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile


ROOT = 'immich-folder-watch-windows-x64/'
PROGRAMS = ('Start-Immich-Folder-Watch', 'immich-folder-watch', 'immich-folder-watch-worker')
MEMBERS = {'LICENSE', 'README.md', 'REVISION.txt', 'third-party-notices.zip',
           *(stem + '.exe' for stem in PROGRAMS), *(stem + '-compiler.json' for stem in PROGRAMS)}
WORKER = 'immich-folder-watch-worker.exe'
EDITOR = 'immich-folder-watch.exe'


def journal_observation(active):
    """Inspect only the stopped synthetic fixture. Let SQLite replay a separate copy."""
    import sqlite3
    import tempfile
    from contextlib import closing

    observation = {}
    try:
        db = active / 'sync-state.db'
        wal = active / 'sync-state.db-wal'
        shm = active / 'sync-state.db-shm'
        with shm.open('rb') as stream:
            index = stream.read(96)
        if len(index) != 96:
            return dict(index='short')
        observation.update(zeroHeader=not any(index), equalHeaders=index[:48] == index[48:],
                           initialized=index[12] == 1, version=index[:4] == (3007000).to_bytes(4, 'little'))
        with wal.open('rb') as stream:
            header = stream.read(32)
        if len(header) != 32:
            return dict(observation, wal='short')
        size = int.from_bytes(header[8:12], 'big')
        frames, remainder = divmod(wal.stat().st_size - 32, 24 + size)
        observation.update(wholeFrames=remainder == 0, sameSalt=index[32:40] == header[16:24],
                           indexedToEnd=int.from_bytes(index[16:20], 'little') == frames)
        if any(f.stat().st_size > 1024 * 1024 for f in (db, wal)):
            return dict(observation, copy='oversize')
        with tempfile.TemporaryDirectory() as tmp:
            for f in (db, wal):
                shutil.copyfile(f, Path(tmp) / f.name)
            with closing(sqlite3.connect((Path(tmp) / db.name).as_uri() + '?mode=rw', uri=True)) as cx:
                cx.execute('PRAGMA trusted_schema=OFF')
                cx.execute('PRAGMA query_only=ON')
                observation['integrity'] = cx.execute('PRAGMA integrity_check(1)').fetchone() == ('ok',)
                observation['twoRows'] = cx.execute('SELECT count(*) FROM sync_entries').fetchone() == (2,)
                observation['second'] = cx.execute(
                    "SELECT count(*) FROM sync_entries WHERE asset_id='new-rust-asset' "
                    "AND relative_path='from-rust.jpg'").fetchone() == (1,)
    except (OSError, sqlite3.Error):
        observation['copy'] = 'unavailable'
    return observation


def describe_failure(destination, stderr):
    """Report only fixed classes and metadata. Never open the original database in SQLite."""
    try:
        detail = json.loads(stderr)
    except (ValueError, RecursionError):
        detail = None
    error = detail.get('error') if isinstance(detail, dict) else None
    if not isinstance(error, str):
        error = ''
    registered = f'Check the registered import at {destination}. '
    restore = f'Restore the registered import directory at {destination}. '
    scope = 'profile' if error.startswith(registered) else 'root' if error.startswith(restore) else 'other'
    reason = {
        'The selected directory does not own this installed-profile handover.': 'owner',
        'Restore the original active directory of the imported profile.': 'active-id',
        'Inspect the reserved previous profile before resuming the handover.': 'reservation',
        'The .NET profile changed since handover. Reconcile its newer state before resuming the imported profile.': 'generation',
        'Quit the .NET application in all sessions and uninstall its MSI while keeping the profile.': 'admission',
        'the database journal requires inspection': 'journal',
        'the source journal requires separate admission (source Unchanged)': 'journal-admission',
        'SQLite initialization failed (source Unchanged)': 'initialization',
        'the SQLite database is busy': 'busy',
        'could not read the SQLite snapshot': 'snapshot',
        'invalid stored account completion time': 'clock',
        'sync history requires a durable file journal': 'journal-mode',
        'the account history needs SQLite rollback': 'rollback',
        'SQLite sync history operation failed': 'history',
        'SQLite backup failed': 'backup',
        'SQLite backup was busy': 'backup-busy',
        'configuration read failed (operation would block)': 'locked',
        'the profile writer lock has changed': 'writer-changed',
        'unrecognized prototype profile': 'marker',
        'selected prototype directory changed': 'directory',
    }.get(error.removeprefix(registered).removeprefix(restore), 'unknown')
    sizes = {}
    header = 'unavailable'
    for suffix in ('', '-journal', '-wal', '-shm'):
        path = destination / 'active' / ('sync-state.db' + suffix)
        name = suffix.lstrip('-') or 'database'
        try:
            sizes[name] = path.stat().st_size
            if not suffix:
                with path.open('rb') as stream:
                    flags = stream.read(20)[18:20]
                header = {b'\x01\x01': 'rollback', b'\x02\x02': 'wal'}.get(flags, 'other')
        except FileNotFoundError:
            sizes[name] = 'missing'
        except OSError as exc:
            sizes[name] = {5: 'denied', 32: 'sharing', 33: 'locked'}.get(getattr(exc, 'winerror', None), 'unavailable')
    active = destination / 'active'
    try:
        with (destination / 'prototype-v1').open('rb') as stream:
            marker = stream.read(64) == b'Immich Folder Watch imported profile v1\n'
    except OSError:
        marker = False
    files = dict(marker=marker, backups=(destination / 'backups').is_dir(),
                 lock=(active / 'writer.lock').is_file(), reservation=(active / 'settings-transactions').exists())
    result = dict(scope=scope, reason=reason, sizes=sizes, header=header, profile=files)
    if reason in ('journal', 'journal-admission') and header == 'wal':
        result['observation'] = journal_observation(active)
    return result


def failed_command(tb, destination, invokers):
    """Only recognize calls through a loaded fixture, including the relay's separate module."""
    import traceback

    for frame, _ in traceback.walk_tb(tb):
        if not any(frame.f_code is invoke.__code__ for invoke in invokers):
            continue
        action = frame.f_locals.get('action')
        result = frame.f_locals.get('result')
        if (action not in (('describe',), ('scan',)) or frame.f_locals.get('profile') != destination
                or result is None or not result.returncode):
            continue
        details = describe_failure(destination, result.stderr)
        details['exit'] = result.returncode
        if action == ('scan',) and details['header'] == 'wal' and 'observation' not in details:
            details['observation'] = journal_observation(destination / 'active')
        return {action[0]: details}
    return {}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def check(archive, receipt, revision, checksum, directory=None):
    """Match both build digests and every member before writing the prepared pair."""
    if not re.fullmatch('[0-9a-f]{40}', revision) or not re.fullmatch('[0-9a-f]{64}', checksum):
        raise ValueError('Expected the complete package revision and SHA-256.')
    if not (receipt['revision'] == revision and receipt['packageSha256'] ==
            receipt['repeatSha256'] == checksum == digest(archive)):
        raise ValueError('The portable package differs from the original build.')
    files = receipt['entries']
    if set(files) != MEMBERS:
        raise ValueError('Unexpected portable inventory.')
    with zipfile.ZipFile(archive) as source:
        if sorted(source.namelist()) != sorted(ROOT + n for n in MEMBERS | {'SHA256SUMS'}):
            raise ValueError('Unexpected or duplicated package member.')
        sums = ''.join(f'{files[n]}  {n}\n' for n in sorted(MEMBERS))
        if (source.read(ROOT + 'SHA256SUMS') != sums.encode('ascii') or
                source.read(ROOT + 'REVISION.txt').decode('ascii').strip() != revision):
            raise ValueError('Package checksums or revision differ from the build.')
        for name in sorted(MEMBERS):
            with source.open(ROOT + name) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != files[name]:
                    raise ValueError(f'Unexpected package member bytes for {name}.')
        if directory is not None:
            # import_trial.seed placed the original worker in the otherwise empty pair.
            if set(directory.iterdir()) != {directory / WORKER} or digest(directory / WORKER) != files[WORKER]:
                raise ValueError('Unexpected seed worker.')
            for name in sorted((MEMBERS - {WORKER}) | {'SHA256SUMS'}):
                with source.open(ROOT + name) as src, (directory / name).open('xb') as dest:
                    shutil.copyfileobj(src, dest)
                expected = files.get(name, hashlib.sha256(sums.encode('ascii')).hexdigest())
                if digest(directory / name) != expected:
                    raise ValueError(f'Unexpected extracted bytes for {name}.')
    return dict(members=sorted(files), sha256=checksum)
