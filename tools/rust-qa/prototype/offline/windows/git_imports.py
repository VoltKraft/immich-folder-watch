"""Acquire only the reviewed Microsoft import sources, metadata and notices from public Git."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from recipient_imports import GENERATOR, SELECTION, TOOL, inputs, require, sha

URL = 'https://github.com/microsoft/windows-rs.git'
TREE = '36005dc56114945872557d9b2ef48ffc8039cdab37274c0ce2d88a23b7f032bc'
PATHS = '6ff2279ca8ee868a2e91eddf2ff7722a890c8e3ed4ac0390480ab082c739ec7b'
CONTENTS = 'a2a39fc05e4e9e45e7b3d79e814c37f2e15ae8a12eec22b51265045e2fa5a9b4'
GNU = {GENERATOR, TOOL + 'Cargo.toml', TOOL + 'readme.md'}


def selection(tree):
    require(sha(tree) == TREE, 'Different Microsoft tree')
    names = {}
    for entry in tree.removesuffix(b'\0').split(b'\0'):
        head, path = entry.split(b'\t', 1)
        name = path.decode()
        if name in GNU or inputs.source_path(name):
            mode, kind, oid = head.split()
            require(mode == b'100644' and kind == b'blob' and name not in names, 'Unexpected source entry')
            names[name] = oid
    require(sha(''.join(n + '\n' for n in sorted(names)).encode()) == PATHS, 'Different Microsoft paths')
    return names


def check_inventory(raw, expected):
    types = {}
    for line in raw.splitlines():
        kind, oid = line.split()
        types.setdefault(kind, set()).add(oid)
    require(types.keys() <= {b'commit', b'tree', b'blob'} and types.get(b'commit') == {inputs.REVISION.encode()}
            and types.get(b'blob', set()) == expected, 'Unexpected Git history or blob set')


def acquire(folder):
    env = {key: os.environ[key] for key in ('PATH', 'HTTPS_PROXY', 'https_proxy', 'NO_PROXY', 'no_proxy')
           if key in os.environ}
    env.update(HOME=str(folder), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
               GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='https')

    def git(*args, data=None):
        return subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', *args],
                                       input=data, cwd=folder, env=env, timeout=180)

    def verify(expected):
        check_inventory(git('cat-file', '--batch-all-objects', '--batch-check=%(objecttype) %(objectname)'), expected)

    git('init', '--bare', '--template=', '--quiet', '-b', 'rewrite/rust')
    git('remote', 'add', 'origin', URL)
    git('config', 'remote.origin.promisor', 'true')
    git('config', 'remote.origin.partialclonefilter', 'blob:none')
    fetch = ('fetch', '--no-tags', '--no-recurse-submodules', '--no-auto-maintenance',
             '--no-write-fetch-head', '--filter=blob:none')
    git(*fetch, '--depth=1', 'origin', inputs.REVISION)
    verify(set())
    names = selection(git('ls-tree', '-r', '-z', inputs.REVISION))
    objects = set(names.values())
    git(*fetch, '--stdin', 'origin', data=b''.join(key + b'\n' for key in sorted(objects)))
    verify(objects)
    request = b''.join(oid + b'\n' for oid in names.values())
    return read_sources(names, git('cat-file', '--batch', data=request))


def read_sources(names, raw):
    stream = BytesIO(raw)
    files = {}
    for path, oid in names.items():
        key, kind, size = stream.readline().split()
        require(key == oid and kind == b'blob' and 0 <= int(size) <= 32 * 1024 * 1024, 'Unexpected source object')
        files[path] = stream.read(int(size))
        require(stream.read(1) == b'\n', 'Incomplete Git response')
    require(not stream.read(1), 'Trailing Git response')
    return files


def prepare(output):
    require(not output.exists() and not output.is_symlink(), 'Use a new private TAR path')
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        repo = work / 'source.git'
        repo.mkdir()
        files = acquire(repo)
        digests = {name: sha(data) for name, data in files.items()}
        require(sha(inputs.manifest(digests)) == CONTENTS, 'Changed Microsoft sources')
        source = work / 'sources'
        for name, data in files.items():
            dest = source / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        inputs.write_source_manifest(source, {k: v for k, v in digests.items() if k not in GNU})
        bundle = work / 'sources.tar'
        inputs.source_bundle(source, bundle)
        require(inputs.sha(bundle) == SELECTION, 'Changed reconstruction TAR')
        os.link(bundle, output)
    return dict(revision=inputs.REVISION, treeSha256=TREE, sourceFiles=len(files), pathsSha256=PATHS,
                contentsSha256=CONTENTS, sourceTarSha256=SELECTION, distributionApproved=False,
                independentRecipient=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    os.umask(0o077)
    print(json.dumps(prepare(parser.parse_args().output), sort_keys=True))
