"""Stage the private Windows x64 compiler DVD from the project's original local inputs."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[4] / 'artifacts/rust'
TARGET = 'x86_64-pc-windows-msvc'
REVISION = '6dc70469977e364a35faf196b97430897ff9f048'
SOURCES_SHA = 'b72dccad9a1e6e9287b6172b60bd0bfd1c2b4091521c0cdbf3a86fe101a00088'
NATIVE_RECORD = 'c7a34fc74a79d9b0f2053c6d07951c8b7b4cc7f0c773fa04f47bf9d8ada2c530'
RUST_RECORD = '25877a171aa87857999e71788a9683a8e9e51381b5d6401fa82c681726009494'
MINGIT = 'e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28'
PYTHON = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
SDK = '10.0.26100.0'
MSVC = '14.52.37025'
VC_PREFIX = 'Contents/VC/Tools/MSVC/' + MSVC + '/'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked(path, expected):
    if sha(path) != expected:
        raise ValueError(f'Original input differs: {path}')
    return path


def add(output, key, stream):
    name = PurePosixPath(key)
    if name.is_absolute() or '..' in name.parts or ':' in key or '\\' in key:
        raise ValueError(f'Unexpected tool location: {key}')
    target = output / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as dest:
        shutil.copyfileobj(stream, dest)


def rust_tools(stage, record):
    for name, row in record['componentComparison'].items():
        archive = checked(CACHE.parents[1] / row['originalArchive'], row['archiveSha256'])
        component = 'rust-std-' + TARGET if name == 'rust-std' else name
        prefix = f'{name}-1.100.0-{TARGET}/{component}/'
        with tarfile.open(archive, 'r|xz') as packed:
            for entry in packed:
                if entry.isdir() or not entry.name.startswith(prefix):
                    continue
                rel = entry.name.removeprefix(prefix)
                if rel.split('/')[0] not in ('bin', 'lib'):
                    continue
                if not entry.isfile():
                    raise ValueError(f'Unexpected Rust component member: {entry.name}')
                with packed.extractfile(entry) as stream:
                    add(stage, 'rust/' + rel, stream)
    for name, row in record['originalExecutableFiles'].items():
        checked(stage / 'rust' / name, row['sha256'])


def zip_tree(archive, prefix, destination, stage):
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            if entry.is_dir() or not entry.filename.startswith(prefix):
                continue
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f'Unexpected symbolic link: {entry.filename}')
            with source.open(entry) as stream:
                add(stage, destination + '/' + entry.filename.removeprefix(prefix), stream)


def native_tools(stage, root, record):
    for row in record['archives']:
        original = checked(root / row['archive'], row['sha256'])
        if original.stat().st_size != row['actualBytes']:
            raise ValueError(f'Unexpected archive length: {original}')
        if original.suffix == '.vsix':
            zip_tree(original, VC_PREFIX, 'vc', stage)

    layout = checked(root / 'sdk-x64-file-layout.json', record['sdkFileLayout']['sha256'])
    cabinets = {Path(p['archive']).name: root / p['archive'] for p in record['archives'] if p['archive'].endswith('.cab')}
    selected = defaultdict(list)
    rows = json.loads(layout.read_bytes())
    # rcdll.dll imports ServicingCommon.dll. Two SDK tools MSIs supply different
    # bytes at that filename. Use the cabinet that contains rcdll.dll itself.
    resource = next(r for r in rows if r['path'].lower() == f'bin/{SDK}/x64/rcdll.dll')
    bin_names = {'rc.exe', 'rcdll.dll', 'mc.exe', 'servicingcommon.dll'}
    for row in rows:
        path = row['path']
        if path.lower() == f'bin/{SDK}/x64/servicingcommon.dll':
            other = row['sameDestinationInAnotherPackage']
            if (other['msi'], other['cabinet']) != (resource['sourceMsi'], resource['source']):
                raise ValueError('The resource compiler and its SDK dependency belong to different packages')
            row = {**row, 'source':other['cabinet'], 'bytes':other['otherBytes'],
                   'sha256':other['otherArchiveEntrySha256']}
        if path.startswith(('Include/', 'Lib/')) or path.lower() in {f'bin/{SDK}/x64/{n}' for n in bin_names}:
            selected[row['source']].append(row)
    for name, records in selected.items():
        with tempfile.TemporaryDirectory(dir=stage.parent) as temp:
            subprocess.run(['7z', 'x', '-y', '-tCab', '-o' + temp, str(cabinets[name]),
                            *[r['id'] for r in records]], check=True, stdout=subprocess.DEVNULL)
            for row in records:
                item = Path(temp) / row['id']
                if not item.is_file() or item.stat().st_size != row['bytes']:
                    raise ValueError(f"Unmatched SDK cabinet member: {row['path']}")
                if 'sha256' in row:
                    checked(item, row['sha256'])
                with item.open('rb') as stream:
                    add(stage, 'sdk/' + row['path'], stream)

    for row in record['individualFiles']:
        path = row['path']
        if path.startswith(VC_PREFIX):
            checked(stage / 'vc' / path.removeprefix(VC_PREFIX), row['sha256'])
        else:
            sdk_path = stage / 'sdk' / path.removeprefix('SourceDir/Windows Kits/10/')
            if sdk_path.exists() or sdk_path.name.lower() in record['nativeReferenceSha256']:
                checked(sdk_path, row['sha256'])


def create(output, python_zip, mingit_zip):
    original = CACHE / 'prototype/cb1668f/offline'
    native = original / 'windows-native-inputs'
    native_record = json.loads(checked(native / 'verified.json', NATIVE_RECORD).read_bytes())
    rust_record = json.loads(checked(original / 'rust-windows-distribution.json', RUST_RECORD).read_bytes())
    sources = checked(CACHE / 'prototype/6dc7046/offline/windows-x64-sources.tar', SOURCES_SHA)
    checked(mingit_zip, MINGIT)
    checked(python_zip, PYTHON)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        temp = Path(tmp)
        media, stage = temp / 'media', temp / 'tree'
        media.mkdir(mode=0o700)
        rust_tools(stage, rust_record)
        native_tools(stage, native, native_record)
        zip_tree(mingit_zip, '', 'git', stage)
        files = sorted(p for p in stage.rglob('*') if p.is_file())
        names = [p.relative_to(stage).as_posix().casefold() for p in files]
        if len(set(names)) != len(names):
            raise ValueError('Case collision on NTFS')
        with zipfile.ZipFile(media / 'tools.zip', 'x') as out:
            for path in files:
                name = path.relative_to(stage).as_posix()
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                with path.open('rb') as source, out.open(info, 'w') as stream:
                    shutil.copyfileobj(source, stream)
        # Re-read every transferred file from the actual completed archive.
        with zipfile.ZipFile(media / 'tools.zip') as archive:
            for path in files:
                with archive.open(path.relative_to(stage).as_posix()) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != sha(path):
                        raise ValueError(f'Changed while packing: {path}')
        for src, name in [(sources, 'sources.tar'), (python_zip, 'python.zip'),
                          (HERE / 'cold_build.ps1', 'cold_build.ps1'), (HERE / 'cold_build.py', 'cold_build.py')]:
            shutil.copyfile(src, media / name)
        hashes = {p.name: sha(p) for p in sorted(media.iterdir())}
        if (hashes['sources.tar'], hashes['python.zip']) != (SOURCES_SHA, PYTHON):
            raise ValueError('Changed original while staging the DVD')
        summary = dict(revision=REVISION, files=hashes, toolFiles=len(files), toolBytes=sum(p.stat().st_size for p in files),
                       nativePackages=len(native_record['archives']), sdkVersion=SDK, vcVersion=MSVC,
                       nativeInputsReceipt=NATIVE_RECORD, rustInputsReceipt=RUST_RECORD, minGitZip=MINGIT,
                       rustArchives={n:r['archiveSha256'] for n,r in rust_record['componentComparison'].items()},
                       nativeBuilt=False)
        (media / 'inputs.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8', newline='\n')
        media.rename(output)
    print(output / 'inputs.json', sha(output / 'inputs.json'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--python', type=Path, required=True)
    parser.add_argument('--mingit', type=Path, required=True)
    args = parser.parse_args()
    create(args.output.resolve(), args.python.resolve(), args.mingit.resolve())
