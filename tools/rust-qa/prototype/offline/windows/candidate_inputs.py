"""Restore a Windows candidate from previously authenticated Actions artifacts.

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
import sys
import tarfile
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
from replay import check_kit, digest

sys.path.insert(0, str(HERE.parent))
import candidate_receipt

SOURCES = 'windows-x64-sources'
PAYLOAD = 'windows-payload-x64'
COMPILER = 'windows-compiler-x64'
TAR = 'windows-x64-sources.tar'
PACKAGE = 'immich-folder-watch-windows-x64.zip'
MESSAGES = ('message-resource/ImmichFolderWatchMessages.dll', 'message-resource/compiler.json')
GUARD = ('process-guard/process-guard.dll', 'process-guard/compiler.json')
COMPILER_NOTICES = ('LICENSE', 'SOURCE.txt', 'third-party-notices.zip')
PAYLOAD_TEXTS = ('LICENSE', 'SOURCE.txt')
COMPILER_FILES = {
    'desktop': ('compiler.json', 'immich-folder-watch.exe'),
    'worker': ('build.json', 'immich-folder-watch-worker.exe', 'launcher-compiler.json',
               'Start-Immich-Folder-Watch.exe', 'sources.json'),
}
MEMBERS = {
    SOURCES: (TAR, 'desktop.zip', 'worker.zip', 'SHA256SUMS'),
    PAYLOAD: (PACKAGE, 'windows-package.json', *MESSAGES),
    COMPILER: (*MESSAGES, *(f'prototype-{role}/{name}' for role, files in COMPILER_FILES.items() for name in files)),
}


def paired_archives(verified, revision, *, verify_compiler=False):
    return select_downloads(verified, revision, verify_compiler)[0]


def select_downloads(verified, revision, verify_compiler):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Supply the complete candidate commit')
    workflow = candidate_receipt.workflow(revision)
    kit_notices = b'artifacts/compiled/third-party-notices.zip' in workflow
    payload_texts = b'candidate_binaries.py payload' in workflow
    records = json.loads(verified.read_bytes())
    required = (SOURCES, PAYLOAD, COMPILER) if verify_compiler or kit_notices or payload_texts else (SOURCES, PAYLOAD)
    if kit_notices or payload_texts or (verify_compiler and b'candidate_binaries.py applications' in workflow):
        required += (candidate_receipt.PROJECT,)
    if not all(key in records for key in required):
        raise ValueError('Missing required Windows Actions artifact')
    selected = {key: records[key] for key in required}
    for key, row in selected.items():
        if (row['archive'] != f'{key}-{revision}.zip' or not re.fullmatch('[a-f0-9]{64}', row['sha256'])
                or any(type(row[field]) is not int or row[field] <= 0 for field in ('id', 'run'))):
            raise ValueError('Different Actions artifact identity for ' + key)
    if (len({row['id'] for row in selected.values()}) != len(selected)
            or len({row['run'] for row in selected.values()}) != 1):
        raise ValueError('Expected distinct archives from the same Windows workflow run')
    return selected, kit_notices, payload_texts


def unpack_zip(directory, tag, record, target, *, notices=False):
    expected = MEMBERS[tag]
    with (directory / record['archive']).open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != record['sha256']:
            raise ValueError('Actions ZIP digest differs for ' + tag)
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            names = sorted(archive.namelist())
            # The separate download checks have already compared the notices.
            # Never copy them into the isolated three-input replay.
            checked_only = (PAYLOAD_TEXTS if tag == PAYLOAD else COMPILER_NOTICES) if notices else ()
            if tag in (PAYLOAD, COMPILER) and notices:
                expected += GUARD
            elif tag in (PAYLOAD, COMPILER) and names == sorted(expected + GUARD):
                # Earlier installers could also build the guard at link time.
                expected += GUARD
            if names != sorted(expected + checked_only):
                raise ValueError('Unexpected Actions ZIP members for ' + tag)
            for name in expected:
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as source, path.open('xb') as destination:
                    shutil.copyfileobj(source, destination)


def check_compiler(compiler, isolated, payload):
    """Compare the original compiler output with the source kit ZIPs and native payload files."""
    guarded = (payload / GUARD[0]).is_file()
    if guarded != (compiler / GUARD[0]).is_file():
        raise ValueError('Different process guard layouts in the compiler and payload archives')
    for role, names in COMPILER_FILES.items():
        with zipfile.ZipFile(isolated / (role + '.zip')) as archive:
            if sorted(archive.namelist()) != sorted(names):
                raise ValueError('Unexpected compiler ZIP members for ' + role)
            for name in names:
                path = compiler / ('prototype-' + role) / name
                with archive.open(name) as source:
                    if hashlib.file_digest(source, 'sha256').hexdigest() != digest(path):
                        raise ValueError('Different compiler file: ' + name)
    for name in MESSAGES + (GUARD if guarded else ()):
        if digest(compiler / name) != digest(payload / name):
            raise ValueError('Different compiler file: ' + name)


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
        assembler['copy_receipts'](reference, revision, portable, isolated / 'desktop.zip',
                                   isolated / 'worker.zip', target=manifest['target'])
        for path in reference.iterdir():
            if digest(path) != digest(kit / 'reference' / path.name):
                raise ValueError('Source kit compiler evidence differs for ' + path.name)
        assembler['verify_inventory'](reference / 'third-party-notices.zip', record)
        app = Path(name) / 'app'
        unpack(portable, record, app, {}, launcher=True)
        if (app / 'REVISION.txt').read_bytes() != (revision + '\n').encode():
            raise ValueError('Portable application revision differs')
    return pins


def restore(verified, revision, output, *, verify_compiler=False):
    selected, kit_notices, payload_texts = select_downloads(verified, revision, verify_compiler)
    archives = verified.parent / 'archives'
    notices = candidate_receipt.PROJECT in selected
    if notices:
        import candidate_binaries
        candidate_binaries.check_compiler(archives, selected, revision, 'x64')
        if kit_notices:
            candidate_binaries.check_kit(archives, selected, revision)
    output.mkdir(parents=True, mode=0o700, exist_ok=True)
    if any((output / name).exists() for name in ('isolated', 'payload', 'archive-checks.json')):
        raise FileExistsError('Use fresh candidate input directories')
    with tempfile.TemporaryDirectory(dir=output) as name:
        stage = Path(name)
        unpack_zip(archives, SOURCES, selected[SOURCES], stage / 'isolated', notices=kit_notices)
        unpack_zip(archives, PAYLOAD, selected[PAYLOAD], stage / 'payload', notices=payload_texts)
        if COMPILER in selected:
            unpack_zip(archives, COMPILER, selected[COMPILER], stage / 'compiler', notices=notices)
            check_compiler(stage / 'compiler', stage / 'isolated', stage / 'payload')
        pins = check_package(revision, stage / 'isolated', stage / 'payload')
        report = dict(revision=revision, archives=selected, pins=pins, nativeBuilt=False)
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
    parser.add_argument('--verify-compiler', action='store_true',
                        help='also compare the original compiler archive for older kits without notices')
    args = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(restore(args.verified, args.revision, args.output, verify_compiler=args.verify_compiler), indent=2))
