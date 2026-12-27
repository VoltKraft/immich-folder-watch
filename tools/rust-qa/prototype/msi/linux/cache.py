"""Populate a fresh offline build without importing a Cargo home or executable cache."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tarfile
import tomllib

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / 'tools/rust-qa/prototype/offline'))
import candidate_receipt


def copy(source, destination, expected):
    destination.parent.mkdir(exist_ok=True, parents=True)
    with source.open('rb') as original, destination.open('xb') as output:
        shutil.copyfileobj(original, output)
    with destination.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError('Different offline input ' + source.name)


def prepare(arch, revision, originals, tools, cargo, destination, root=ROOT):
    target = {'x64': 'x86_64', 'arm64': 'aarch64'}[arch] + '-pc-windows-msvc'
    cache = root / 'artifacts/rust'
    if cache.exists() or cache.is_symlink():
        raise ValueError('Use a clean checkout without build artifacts')
    with originals.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != candidate_receipt.linux_input_pin(revision):
            raise ValueError('Different regular dependency TAR')
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r:') as archive:
            archive.extractall(root, filter='data')
    pins = json.loads((root / 'rust/toolchain-inputs.json').read_bytes())['targets']
    for directory, pin in [('toolchain-inputs', pins['x86_64-unknown-linux-gnu']['rust']),
                           ('windows-services/target-inputs', pins[target]['rust-std'])]:
        name = Path(pin['url']).name
        copy(tools / directory / name, cache / directory / name, pin['sha256'])
    # Cargo must unpack checked crate archives itself. Do not copy config,
    # credentials, build products, or a previously expanded source tree.
    registry = 'index.crates.io-1949cf8c6b5b557f'
    index = Path('registry/index') / registry
    shutil.copytree(cargo / index, destination / index, symlinks=True)
    if any(path.is_symlink() for path in (destination / index).rglob('*')):
        raise ValueError('Unexpected Cargo index link')
    for record in tomllib.loads((root / 'tools/rust-msi/Cargo.lock').read_text())['package']:
        if 'source' in record:
            crate = Path('registry/cache') / registry / (record['name'] + '-' + record['version'] + '.crate')
            copy(cargo / crate, destination / crate, record['checksum'])


if __name__ == '__main__':
    prepare(sys.argv[1], sys.argv[2], *map(Path, sys.argv[3:]))
