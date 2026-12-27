"""Obtain only the IFW recipe files for the private WiX source rehearsal. No checkout or product."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

REVISION = '195eb3f48435d1b28003a38d021a00258d9ab2ed'
URL = 'https://github.com/VoltKraft/immich-folder-watch.git'
MANIFEST = 'f66269b2b002a196f31fdf3072c215776e0bace8eac2463b85710c59befb81c6'
TREE = '4e62a1b33bd8458e395e8e8697ed45b0423280dd779f418d34fdbe55c63da68d'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def paths(raw):
    require(sha256(raw).hexdigest() == MANIFEST, 'Different recipe list')
    wanted = {row[66:]: row[:64] for row in raw.decode().splitlines()}
    require(len(wanted) == 52 and all(k == 'LICENSE' or k.startswith('tools/rust-qa/') for k in wanted),
            'Different recipe paths')
    return wanted


def selection(tree, wanted):
    require(sha256(tree).hexdigest() == TREE, 'Different project tree')
    ids = {}
    for row in tree.removesuffix(b'\0').split(b'\0'):
        head, name = row.split(b'\t', 1)
        name = name.decode()
        if name in wanted:
            mode, kind, oid = head.split()
            require(name not in ids and kind == b'blob' and mode in (b'100644', b'100755'), 'Unexpected entry')
            ids[name] = oid
    require(ids.keys() == wanted.keys(), 'Missing recipe file')
    return ids


def verify_inventory(raw, expected):
    types = {}
    for line in raw.splitlines():
        kind, oid = line.split()
        types.setdefault(kind, set()).add(oid)
    require(types.keys() <= {b'commit', b'tree', b'blob'} and types.get(b'commit') == {REVISION.encode()}
            and types.get(b'blob', set()) == expected, 'Unexpected project history or blobs')


def acquire(folder, wanted):
    env = {key: os.environ[key] for key in ('PATH', 'HTTPS_PROXY', 'https_proxy', 'NO_PROXY', 'no_proxy')
           if key in os.environ}
    env.update(HOME=str(folder), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
               GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='https')

    def git(*args, data=None):
        return subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', *args],
                                       input=data, cwd=folder, env=env, timeout=180)

    def verify(expected):
        verify_inventory(git('cat-file', '--batch-all-objects', '--batch-check=%(objecttype) %(objectname)'), expected)

    git('init', '--bare', '--template=', '--quiet', '-b', 'rewrite/rust')
    git('remote', 'add', 'origin', URL)
    git('config', 'remote.origin.promisor', 'true')
    git('config', 'remote.origin.partialclonefilter', 'blob:none')
    fetch = ('fetch', '--no-tags', '--no-recurse-submodules', '--no-auto-maintenance',
             '--no-write-fetch-head', '--filter=blob:none')
    git(*fetch, '--depth=1', 'origin', REVISION)
    verify(set())
    ids = selection(git('ls-tree', '-r', '-z', REVISION), wanted)
    blobs = set(ids.values())
    git(*fetch, '--stdin', 'origin', data=b''.join(k + b'\n' for k in sorted(blobs)))
    verify(blobs)
    files = {name: git('cat-file', 'blob', oid) for name, oid in ids.items()}
    require({k: sha256(v).hexdigest() for k, v in files.items()} == wanted, 'Unexpected recipe content')
    return files


def prepare(manifest, destination):
    wanted = paths(manifest.read_bytes())
    require(not destination.exists() and not destination.is_symlink(), 'Use a fresh destination')
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        files = acquire(Path(tmp), wanted)
    destination.mkdir(mode=0o700)
    for name, data in files.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as f:
            f.write(data)
    print(REVISION, len(files), sum(map(len, files.values())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('destination', type=Path)
    os.umask(0o077)
    prepare(**vars(parser.parse_args()))
