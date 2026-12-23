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


def describe_failure(destination, stderr):
    """Report only fixed classes and file sizes after the failed call. Never open SQLite."""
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
    return dict(scope=scope, reason=reason, sizes=sizes, header=header, profile=files)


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
