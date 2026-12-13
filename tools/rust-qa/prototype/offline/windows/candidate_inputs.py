"""Restore a Windows candidate from two previously authenticated Actions artifacts.

The caller supplies the original Actions metadata in verified.json. This step
checks the local bytes and their relationship before running any kit code.
It does not download archives, execute replay.py or authorize a new DVD.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

from replay import check_kit, digest


HERE = Path(__file__).resolve().parent
SOURCES = 'windows-x64-sources'
PAYLOAD = 'windows-payload-x64'
TAR = 'windows-x64-sources.tar'
PACKAGE = 'immich-folder-watch-windows-x64.zip'
MEMBERS = {
    SOURCES: (TAR, 'desktop.zip', 'worker.zip', 'SHA256SUMS'),
    PAYLOAD: (PACKAGE, 'windows-package.json', 'message-resource/ImmichFolderWatchMessages.dll',
              'message-resource/compiler.json'),
}


def paired_archives(verified, revision):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Supply the complete candidate commit')
    records = json.loads(verified.read_bytes())
    pair = {key: records[key] for key in MEMBERS}
    for key, row in pair.items():
        if (row['archive'] != f'{key}-{revision}.zip' or not re.fullmatch('[a-f0-9]{64}', row['sha256'])
                or any(type(row[field]) is not int or row[field] <= 0 for field in ('id', 'run'))):
            raise ValueError('Different Actions artifact identity for ' + key)
    if pair[SOURCES]['id'] == pair[PAYLOAD]['id'] or pair[SOURCES]['run'] != pair[PAYLOAD]['run']:
        raise ValueError('Expected distinct source and payload archives from the same Windows workflow run')
    return pair


def unpack_zip(directory, tag, record, target):
    expected = MEMBERS[tag]
    with (directory / record['archive']).open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != record['sha256']:
            raise ValueError('Actions ZIP digest differs for ' + tag)
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            if sorted(archive.namelist()) != sorted(expected):
                raise ValueError('Unexpected Actions ZIP members for ' + tag)
            for name in expected:
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as source, path.open('xb') as destination:
                    shutil.copyfileobj(source, destination)


def unpack_kit(isolated):
    hashes = {name: digest(isolated / name) for name in MEMBERS[SOURCES] if name != 'SHA256SUMS'}
    checks = ''.join(f'{value}  {name}\n' for name, value in hashes.items()).encode()
    if checks != (isolated / 'SHA256SUMS').read_bytes():
        raise ValueError('The source TAR or compiler ZIPs differ from SHA256SUMS')
    kit = isolated / 'kit'
    kit.mkdir()
    seen = set()
    with tarfile.open(isolated / TAR, 'r:') as archive:
        for item in archive:
            path = PurePosixPath(item.name)
            if (not item.isfile() or path.is_absolute() or '..' in path.parts or path.as_posix() != item.name
                    or ':' in item.name or '\\' in item.name or item.name in seen):
                raise ValueError('Unexpected source kit entry ' + item.name)
            seen.add(item.name)
            archive.extract(item, kit, filter='data')
    return hashes, check_kit(kit)


def check_package(revision, isolated, payload):
    hashes, manifest = unpack_kit(isolated)
    kit = isolated / 'kit'
    portable = payload / PACKAGE
    compiled = dict(desktop=hashes['desktop.zip'], worker=hashes['worker.zip'], package=digest(portable))
    if manifest['revision'] != revision or manifest['compilerArchives'] != compiled:
        raise ValueError('Source kit revision or original compiler archives differ')
    replay = subprocess.check_output([
        'git', '--no-replace-objects', 'cat-file', 'blob',
        revision + ':tools/rust-qa/prototype/offline/windows/replay.py',
    ], cwd=HERE)
    if (kit / 'replay.py').read_bytes() != replay:
        raise ValueError('The kit replay script differs from the original candidate')
    receipt = payload / 'windows-package.json'
    if receipt.read_bytes() != (kit / 'reference/portable-package.json').read_bytes():
        raise ValueError('The package receipts in the two Actions archives differ')
    pins = dict(sources=hashes[TAR], reference=digest(receipt), portable=compiled['package'])
    check = runpy.run_path(str(HERE / 'cold_build.py'))['qualified_package']
    record = check(kit, dict(revision=revision, **pins))
    for role in ('desktop', 'worker'):
        if record['compilerInputs'][role]['digest'] != 'sha256:' + compiled[role]:
            raise ValueError('Package receipt names a different compiler archive')
    # Reuse the same image, inventory and unpacking checks as the original assembler.
    assembler = runpy.run_path(str(HERE / 'kit.py'))
    unpack = runpy.run_path(str(HERE.parents[2] / 'windows-local/desktop-connection/runtime_disc.py'))['unpack']
    with tempfile.TemporaryDirectory(dir=isolated) as name:
        reference = Path(name) / 'reference'
        assembler['copy_receipts'](reference, revision, portable, isolated / 'desktop.zip', isolated / 'worker.zip')
        for path in reference.iterdir():
            if digest(path) != digest(kit / 'reference' / path.name):
                raise ValueError('Source kit compiler evidence differs for ' + path.name)
        assembler['verify_inventory'](reference / 'third-party-notices.zip', record)
        app = Path(name) / 'app'
        unpack(portable, record, app, {}, launcher=True)
        if (app / 'REVISION.txt').read_bytes() != (revision + '\n').encode():
            raise ValueError('Portable application revision differs')
    return pins


def restore(verified, revision, output):
    pair = paired_archives(verified, revision)
    output.mkdir(parents=True, mode=0o700, exist_ok=True)
    if any((output / name).exists() for name in ('isolated', 'payload', 'archive-checks.json')):
        raise FileExistsError('Use fresh candidate input directories')
    with tempfile.TemporaryDirectory(dir=output) as name:
        stage = Path(name)
        for key, directory in ((SOURCES, 'isolated'), (PAYLOAD, 'payload')):
            unpack_zip(verified.parent / 'archives', key, pair[key], stage / directory)
        pins = check_package(revision, stage / 'isolated', stage / 'payload')
        report = dict(revision=revision, archives=pair, pins=pins, nativeBuilt=False)
        for directory in ('isolated', 'payload'):
            (stage / directory).rename(output / directory)
        with (output / 'archive-checks.json').open('x') as stream:
            stream.write(json.dumps(report, indent=2) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--verified', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(restore(args.verified, args.revision, args.output), indent=2))
