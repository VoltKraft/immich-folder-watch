"""Rebuild the two worker dependencies for source attribution. No Windows program runs."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
try:
    from coff_inputs import archive_members, sha
    import gnullvm
finally:
    del sys.path[:2]

ROOT = HERE.parents[4]
WORK = Path('/home/runner/work/_temp/gnu-build')
SOURCES = Path('artifacts/rust/workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937/vendor')
CACHE = ROOT / 'artifacts/rust/cargo-home/registry/cache/ifw-originals'
PREVIOUS = 'af03720db80a6bea63d3183c8def3a8851b4f468'
REVIEW = '593734e210b957937df9e1ecc7515093e64cf3425e8592b70293881cff1d8767'
WORKER = 'immich-folder-watch-worker.exe'
CRATES = {'ring': 'ring-0.17.14', 'libsqlite3-sys': 'libsqlite3-sys-0.40.0'}
MANIFEST = """[package]
name = "native-review"
version = "0.0.0"
edition = "2024"
publish = false
[dependencies]
ring = "=0.17.14"
libsqlite3-sys = { version = "=0.40.0", features = ["bundled"] }
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


@contextmanager
def private(path):
    path.mkdir(mode=0o700)
    try:
        yield path
    finally:
        shutil.rmtree(path)


def registry(lock):
    packages = tomllib.loads(lock.read_text())['package']
    return {(r['name'], r['version'], r['checksum']) for r in packages if 'checksum' in r}


def originals(vendor, lock):
    """Match all 413 source files, including build scripts and original license notices."""
    result = {}
    for name, folder in CRATES.items():
        path = CACHE / (folder + '.crate')
        digest = sha(path)
        require((name, folder.removeprefix(name + '-'), digest) in lock, 'Different original ' + name)
        files = {}
        with tarfile.open(path, 'r:gz') as archive:
            for entry in archive:
                prefix, _, relative = entry.name.partition('/')
                require(entry.isfile() and prefix == folder and relative not in files, 'Unexpected crate entry')
                files[relative] = hashlib.sha256(archive.extractfile(entry).read()).hexdigest()
        tree = vendor / folder
        actual = {str(f.relative_to(tree)): sha(f) for f in tree.rglob('*') if f.is_file()}
        del actual['.cargo-checksum.json']
        require(actual == files, 'Changed native dependency source ' + name)
        result[name] = digest
    return result


def prepare(inputs):
    require(sha(ROOT / 'rust/Cargo.lock') == 'a00219863def5f8d1dd46ae1eab0237a0c932273b7dce6ac6b5a055b491350e8'
            and sha(ROOT / 'rust/.cargo/config.toml') == '295fd4a1c1be2f467a908f2767d0bbd48975c92c900d90e647fba207b7599e0e',
            'Check workspace source identities and SQLite flags')
    for folder in ('llvm', 'sysroot', 'home', 'pkg/src'):
        (WORK / folder).mkdir(parents=True)
    (WORK / 'pkg/Cargo.toml').write_text(MANIFEST)
    (WORK / 'pkg/src/lib.rs').write_text('use libsqlite3_sys as _;\nuse ring as _;\n')
    shutil.copyfile(ROOT / 'rust/Cargo.lock', WORK / 'pkg/Cargo.lock')
    archive = inputs / 'llvm.tar.xz'
    require(sha(archive) == gnullvm.PINS['llvm'], 'Different LLVM toolchain')
    files = ['bin', 'lib/libLLVM.so.23.1', 'lib/libclang-cpp.so.23.1', 'lib/clang/23/include',
             'generic-w64-mingw32/include', 'aarch64-w64-mingw32/include', 'x86_64-w64-mingw32/include']
    prefix = gnullvm.LLVM.split('/')[-1].removesuffix('.tar.xz')
    subprocess.run(['tar', '-xJf', archive, '--strip-components=1', '-C', WORK / 'llvm',
                    *(prefix + '/' + name for name in files)], check=True)
    for arch, digest in gnullvm.PINS['std'].items():
        archive = inputs / (arch + '.tar.xz')
        require(sha(archive) == digest, 'Different Rust target ' + arch)
        subprocess.run(['tar', '-xJf', archive, '--strip-components=2', '-C', WORK / 'sysroot',
                        '--wildcards', '*/rust-std-*/lib/rustlib/*'], check=True)


def build(stage, arch):
    # Recreate Cargo's original absolute paths, including the ARM64 vendor symlinks.
    target = arch + '-pc-windows-gnullvm'
    key = target.replace('-', '_')
    config = stage / 'rust/.cargo'
    config.mkdir(parents=True)
    shutil.copyfile(ROOT / 'rust/.cargo/config.toml', config / 'config.toml')
    patch = stage / 'artifacts/rust/realtime-sources'
    patch.parent.mkdir(parents=True)
    patch.symlink_to(ROOT / 'artifacts/rust/realtime-sources')
    vendor = stage / SOURCES
    vendor.mkdir(parents=True)
    override = []
    for path in (ROOT / SOURCES).iterdir():
        if path.name in CRATES.values():
            shutil.copytree(path, vendor / path.name)
        else:
            (vendor / path.name).symlink_to(path)
    if arch == 'aarch64':
        alt = WORK / 'vendor'
        alt.mkdir()
        for path in vendor.iterdir():
            if path.name == 'windows_aarch64_gnullvm-0.52.6':
                path = ROOT / 'artifacts/rust/gui-registry' / gnullvm.GUI / 'registry/src/reviewed' / path.name
            (alt / path.name).symlink_to(path)
        override = ['--config', f'source.reviewed-workspace.directory="{alt}"']
    lock = registry(ROOT / 'rust/Cargo.lock')
    originals(vendor, lock)
    tools = WORK / 'llvm/bin'
    env = dict(PATH=f'{ROOT}/artifacts/rust/toolchain/bin:/usr/bin:/bin:{tools}',
               CARGO_TARGET_DIR=WORK / 'target', CARGO_HOME=WORK / 'home/cargo', HOME=WORK / 'home',
               CC_ENABLE_DEBUG_OUTPUT='1')
    env['CC_' + key] = tools / (arch + '-w64-mingw32-clang')
    env['AR_' + key] = tools / (arch + '-w64-mingw32-ar')
    env['CARGO_TARGET_' + key.upper() + '_RUSTFLAGS'] = f'--sysroot={WORK}/sysroot -Cdebuginfo=0'
    subprocess.run(['cargo', 'build', '--offline', '--jobs', '2', '--release', '--target', target,
                    '--manifest-path', WORK / 'pkg/Cargo.toml', *override], cwd=stage / 'rust', env=env, check=True)
    require(registry(WORK / 'pkg/Cargo.lock') <= lock, 'Unreviewed fixture dependency')
    return WORK / 'target' / target / 'release/build'


def commands(text, compiler, source, out):
    """Parse fresh cc-rs logs as evidence only."""
    found = {}
    for line in text.splitlines():
        if not line.startswith('running: '):
            continue
        args = shlex.split(line.removeprefix('running: '))
        if args[0] != str(compiler) or '-c' not in args or '-o' not in args:
            continue
        output = Path(args[args.index('-o') + 1])
        if output.suffix != '.o':
            continue
        unit = (source / args[args.index('-c') + 1]).resolve().relative_to(source)
        require(output.parent == out and output.name not in found, 'Unexpected native compiler output')
        found[output.name] = str(unit)
    return found


def retained(objects, expected):
    native = [o for o in objects if (o['library'] or '').endswith('.rlib')]
    rows = {o['object']: o['objectSha256'] for o in native}
    require(rows.keys() == expected.keys() and len(rows) == len(native), 'Changed retained native member set')
    return {name: dict(row, memberSha256=rows[name]) for name, row in expected.items()}


def identify(row, name, source, out, logs, members):
    path = row['candidate']
    require(sha(source / path) == row['candidateSha256'], 'Different input for ' + name)
    direct = path.endswith('.o')
    if direct:
        require(name == Path(path).name and name not in logs, 'Unexpected prebuilt member')
        digest = row['candidateSha256']
    else:
        require(logs.get(name) == path, 'No matching compiler command for ' + name)
        digest = sha(out / name)
    require(direct == row['exactObject'] and digest == row['memberSha256']
            and [m['sha256'] for m in members if m['name'] == name] == [digest],
            'Different native object ' + name)
    return dict(row, sourceIdentity='crate-object' if direct else 'compiled')


def compare(stage, arch, directory, rows):
    matches = {}
    for crate, folder in CRATES.items():
        source = stage / SOURCES / folder
        out, = (directory / crate).glob('*/run/stdout')
        target = out.parent.parent / 'out'
        library, = (directory / crate).glob('*/out/*.rlib')
        members = archive_members(library)
        logs = commands(out.read_text(), WORK / 'llvm/bin' / (arch + '-w64-mingw32-clang'), source, target)
        for name, row in rows.items():
            if row['candidate'].startswith('sqlite3/') == (crate == 'libsqlite3-sys'):
                matches[name] = identify(row, name, source, target, logs, members)
    require(matches.keys() == rows.keys(), 'Incomplete worker comparison')
    return matches


def audit(inputs, review, archives, revision):
    require(sha(review) == REVIEW, 'Expected original af03720d worker evidence')
    baseline = json.loads(review.read_bytes())['targets']
    require(re.fullmatch('[a-f0-9]{40}', revision) and (archives or revision == PREVIOUS),
            'Supply a complete revision and its verified compiler ZIPs')
    results = {}
    with private(WORK):
        prepare(inputs)
        for label, arch in [('x64', 'x86_64'), ('arm64', 'aarch64')]:
            before = baseline[label]
            rows = before['programs'][WORKER]['nativeMembers']
            digest = before['openFiles'][WORKER]
            if archives:
                path = archives / f'windows-compiler-{label}-{revision}.zip'
                with ZipFile(path) as archive:
                    require(len(archive.namelist()) == len(set(archive.namelist())), 'Duplicate compiler ZIP path')
                    receipt = json.loads(archive.read('prototype-worker/build.json'))
                    require(receipt['revision'] == revision, 'Different worker revision')
                    gnullvm.validate(receipt, arch + '-pc-windows-gnullvm', archive.read('prototype-worker/' + WORKER))
                rows = retained(receipt['gnullvm']['objects'], rows)
                digest = receipt['sha256']
            with private(Path('/tmp') / f'ifw-{revision}-{label}') as stage:
                directory = build(stage, arch)
                matches = compare(stage, arch, directory, rows)
                results[label] = dict(workerSha256=digest, nativeMembers=matches)
    return dict(revision=revision, targets=results, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--review', type=Path, required=True, help='Pinned af03720d review.json')
    parser.add_argument('--archives', type=Path, help='Already authenticated candidate compiler ZIP directory')
    parser.add_argument('--revision', default=PREVIOUS)
    print(json.dumps(audit(**vars(parser.parse_args())), indent=2, sort_keys=True))
