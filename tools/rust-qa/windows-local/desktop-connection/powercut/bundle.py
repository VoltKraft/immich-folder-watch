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
