"""Acquire one reviewed WiX text profile directly from public Git, without a checkout or operator ZIP."""
from io import BytesIO
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_selected_texts as selected
from inventory import require, sha, write

URL = 'https://github.com/wixtoolset/wix.git'
REVISION = 'b3f340393117094a75ea8ced77f2357e4aa095e7'
TREE = 'c3dcaddc340a0d572f0b3ce0624474069a3eb3499088153edadf28ad0c1054e3'
# SHA-256 of sorted UTF-8 paths with LF, before requesting any file contents.
PATHS = {
    'managed': '121763fcf37c9c8930ebcac5c7e76d254b4b35e4f5c43f1815333fe8b7094c75',
    'cli': '6d5002ebd6297e93684d87a4198642168794c2e49f127a09db294f3ba1c5b597',
    'texts': '1aae5c2e2954ac3c8631d6632de134140e851c1c9fb4d8e31fa8e57451a2002b',
}
CLI = (
    'api/wix/WixToolset.Data', 'api/wix/WixToolset.Extensibility',
    'libs/WixToolset.Versioning', 'libs/dutil/WixToolset.DUtil', 'dtf/WixToolset.Dtf.Resources',
    'wix/WixToolset.Converters', 'wix/WixToolset.Core', 'wix/WixToolset.Core.Burn',
    'wix/WixToolset.Core.ExtensionCache', 'wix/WixToolset.Core.Native',
    'wix/WixToolset.Core.WindowsInstaller', 'wix/wix', 'wix/wixnative',
)
SDK = (
    'api/burn/inc', 'burn/engine', 'burn/stub', 'dtf/WixToolset.Dtf.WindowsInstaller',
    'internal/WixInternal.BaseBuildTasks.Sources', 'wix/WixToolset.BuildTasks', 'wix/WixToolset.Sdk',
)


def wanted(name, profile):
    if name in ('LICENSE.TXT', 'OSMFEULA.txt', 'src/Directory.Build.props',
                'src/wix/wix/app.config', 'src/wix/wix/wix.exe.manifest'):
        return True
    if profile == 'texts':
        if name in ('src/burn/stub/stub.rc', 'src/burn/stub/stub.manifest', 'src/burn/engine/engine.mc',
                    'src/dtf/WixToolset.Dtf.WindowsInstaller/Errors.txt'):
            return True
    if profile in ('texts', 'managed') and name.startswith('src/wix/WixToolset.Sdk/'):
        return name.endswith(('.props', '.targets', '.nuspec', '/README.md'))
    projects = CLI if profile == 'cli' else CLI + SDK
    suffixes = ('.cs',) if profile == 'managed' else ('.cs', '.cpp', '.h', '.vcxproj')
    return name.endswith(suffixes) and name.startswith(
        tuple('src/' + project + '/' for project in projects))


def selection(tree, profile):
    require(sha(tree) == TREE, 'Unexpected WiX Git tree')
    entries = {}
    for row in tree.removesuffix(b'\0').split(b'\0'):
        header, path = row.split(b'\t', 1)
        name = path.decode()
        if wanted(name, profile):
            mode, kind, oid = header.split()
            require(mode == b'100644' and kind == b'blob' and name not in entries, 'Unexpected Git entry')
            entries[name] = oid
    require(sha(''.join(k + '\n' for k in sorted(entries)).encode()) == PATHS[profile],
            'Different original path selection')
    return entries


def check_objects(data, expected):
    """Count physical objects, including shared blobs, with no implicit network access."""
    found = set()
    commits = []
    for line in data.splitlines():
        kind, oid = line.split()
        if kind == b'commit':
            commits.append(oid)
        elif kind == b'blob':
            found.add(oid)
        else:
            require(kind == b'tree', 'Unexpected Git object type')
    require(commits == [REVISION.encode()] and found == expected, 'Unexpected Git history or file objects')


def read_blobs(data, ids):
    stream = BytesIO(data)
    blobs = {}
    for oid in ids:
        key, kind, size = stream.readline().split()
        require(key == oid and kind == b'blob', 'Unexpected source object')
        blobs[key] = stream.read(int(size))
        require(stream.read(1) == b'\n', 'Incomplete Git response')
    require(not stream.read(1), 'Trailing Git response')
    return blobs


def acquire(folder, profile):
    env = {key: os.environ[key] for key in ('PATH', 'HTTPS_PROXY', 'https_proxy', 'NO_PROXY', 'no_proxy')
           if key in os.environ}
    env.update(HOME=str(folder), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
               GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='https')

    def git(*args, data=None):
        return subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', *args],
                                       input=data, env=env, cwd=folder, timeout=180)

    def inventory():
        return git('cat-file', '--batch-all-objects', '--batch-check=%(objecttype) %(objectname)')

    git('init', '--bare', '--quiet', '--template=')
    git('remote', 'add', 'origin', URL)
    git('config', 'remote.origin.promisor', 'true')
    git('config', 'remote.origin.partialclonefilter', 'blob:none')
    fetch = ('fetch', '--no-tags', '--no-auto-maintenance', '--no-write-fetch-head', '--filter=blob:none')
    git(*fetch, '--depth=1', 'origin', REVISION)
    check_objects(inventory(), set())
    entries = selection(git('ls-tree', '-r', '-z', REVISION), profile)
    ids = sorted(set(entries.values()))
    request = b''.join(oid + b'\n' for oid in ids)
    git(*fetch, '--stdin', 'origin', data=request)
    check_objects(inventory(), set(ids))
    blobs = read_blobs(git('cat-file', '--batch', data=request), ids)
    files = {name: blobs[key] for name, key in entries.items()}
    if profile != 'managed':
        selected.validate(files, profile)
    return files


def prepare(profile, output):
    require(not output.exists() and not output.is_symlink(), 'Expected a new private ZIP path')
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        repo = work / 'upstream.git'
        repo.mkdir()
        files = acquire(repo, profile)
        archive = work / 'originals.zip'
        write(archive, files)
        expected = selected.PROFILES[profile][1]
        require(sha(archive.read_bytes()) == expected, 'Unexpected WiX originals ZIP')
        os.link(archive, output)
    return dict(revision=REVISION, profile=profile, files=len(files), distinctBlobs=len(set(files.values())),
                sha256=expected, distributionApproved=False, independentRecipient=False, sdkBuilt=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=selected.PROFILES)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(prepare(args.profile, args.output), sort_keys=True))
