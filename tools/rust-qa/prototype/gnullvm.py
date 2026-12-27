"""Cross-compile a private Windows pair and verify each final link on Linux."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WIN = HERE/'offline/windows'
sys.path[:0] = [str(HERE), str(WIN)]
try:
    import portable_units
    import gnullvm_probe as probe
finally:
    del sys.path[:2]

PINS = json.loads((HERE/'gnullvm-inputs.json').read_bytes())
ARCHES = {label: arch for arch, (label, _) in probe.TARGETS.items()}
GUI = 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'
BINARY = {'desktop': 'immich-folder-watch.exe', 'worker': 'immich-folder-watch-worker.exe'}
LLVM = 'https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64.tar.xz'


def fetch(label, inputs):
    arch = ARCHES[label]
    std = f'https://static.rust-lang.org/dist/2026-11-12/rust-std-1.100.0-{arch}-pc-windows-gnullvm.tar.xz'
    inputs.mkdir(parents=True, exist_ok=True)
    for name, url, expected in [('llvm', LLVM, PINS['llvm']), (arch, std, PINS['std'][arch])]:
        path = inputs/(name + '.tar.xz')
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=inputs) as scratch:
                download = Path(scratch)/path.name
                subprocess.run(['curl', '--fail', '--location', '--retry', '3', '--proto', '=https',
                                '--proto-redir', '=https', '--output', download, url], check=True)
                probe.require(probe.sha(download) == expected, 'Unexpected download ' + name)
                download.rename(path)
        probe.require(probe.sha(path) == expected, 'Different toolchain input ' + name)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def validate_link(receipt, target, info):
    arch = target.split('-')[0]
    units = receipt['compilerUnits']
    role, = [role for role, name in BINARY.items() if name == units['binary']]
    pin = PINS['targets'][arch + '-' + role]
    link = receipt['gnullvm']
    expected = receipt['executableSha256' if role == 'desktop' else 'sha256']
    probe.require(target == receipt['target'] == units['target'] == arch + '-pc-windows-gnullvm'
                  and expected == info['sha256'] == link['replaySha256'] and info['imports'] == link['imports'],
                  'Different compiler target, PE image or replay')
    probe.require(link['toolchainSha256'] == PINS['llvm'] and link['stdSha256'] == PINS['std'][arch]
                  and link['linkerSha256'] == probe.LLD and link['archiveEntriesChecked'] > 0,
                  'Unexpected GNU LLVM compiler inputs')
    probe.require(units['rootPackage'] == pin['root'] and fingerprint(units['units']) == pin['units']
                  and fingerprint(units['nativeBuildDirectives']) == pin['directives'], 'Review changed Cargo units or features')
    inputs = link['inputs']
    excluded = PINS['excludedX64Objects']
    probe.require(all(name.endswith(('.rlib', '.o', '.a')) and Path(name).name == name
                      and re.fullmatch('[a-f0-9]{64}', digest) and digest not in excluded
                      for name, digest in inputs.items()), 'Unexpected link input')
    archives = {k: v for k, v in inputs.items() if k.endswith('.a') or k in ('crt2.o', 'crtbegin.o', 'crtend.o')}
    probe.require(fingerprint(archives) == pin['archives'], 'Changed Windows imports or runtime archives')
    static = []
    bundled = []
    for row in link['objects']:
        library = row['library']
        probe.require(row['objectSha256'] not in excluded and re.fullmatch('[a-f0-9]{64}', row['objectSha256'])
                      and row['mappedBytes'] > 0 and (library or row['object']) in inputs,
                      'Unexpected retained object')
        if (library or '').endswith('.rlib'):
            base, suffix = library.rsplit('-', 1)
            probe.require(re.fullmatch(r'[a-f0-9]{16}\.rlib', suffix), 'Different Rust library name')
            bundled.append((base, row['object'], row['mappedBytes']))
        else:
            static.append(row)
    probe.require(fingerprint(sorted(bundled)) == pin['bundled'], 'Changed bundled native contributions')
    probe.require(fingerprint(sorted(static, key=lambda row: row['object'])) == pin['staticObjects'], 'Changed MinGW or LLVM contributions')


def validate(receipt, target, binary):
    """Recheck the PE supplied for packaging against the Linux compiler receipt."""
    arch = target.split('-')[0]
    name = receipt['compilerUnits']['binary']
    role, = [role for role, expected in BINARY.items() if name == expected]
    with tempfile.TemporaryDirectory() as work:
        image = Path(work)/name
        image.write_bytes(binary)
        info = probe.inspect_image(image, probe.TARGETS[arch][1], role)
    validate_link(receipt, target, info)


def record(label, revision, work, output):
    arch = ARCHES[label]
    target = arch + '-pc-windows-gnullvm'
    for role, name in BINARY.items():
        folder = work/(arch + '-' + role)
        path = work/'target'/target/'release'/name
        units = portable_units.from_messages((folder/'cargo.jsonl').read_bytes(), target, name)
        info = probe.inspect_image(path, probe.TARGETS[arch][1], role)
        link = probe.replay(work, folder, arch, role, info, PINS['excludedX64Objects'])
        link.update(imports=info['imports'], toolchainSha256=PINS['llvm'],
                    linkerSha256=probe.LLD, stdSha256=PINS['std'][arch])
        receipt = dict(revision=revision, target=target, compilerUnits=units, gnullvm=link)
        if role == 'desktop':
            desktop = ROOT/'rust/desktop'
            tray = ROOT/'rust/desktop-tray'
            receipt.update(executableSha256=info['sha256'], registryReceiptSha256=GUI,
                           lockSha256=probe.sha(desktop/'Cargo.lock'),
                           sourceSha256={p.relative_to(desktop).as_posix(): probe.sha(p)
                                         for p in sorted((desktop/'src').rglob('*.rs'))},
                           sharedTraySha256={p.relative_to(tray).as_posix(): probe.sha(p)
                                             for p in [tray/'Cargo.toml', *sorted((tray/'src').rglob('*.rs'))]})
        else:
            receipt['sha256'] = info['sha256']
        validate_link(receipt, target, info)
        dest = output/('prototype-' + role)
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest/name)
        manifest = dest/('compiler.json' if role == 'desktop' else 'build.json')
        manifest.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        print(target, name, info['sha256'])


@contextmanager
def source_root(label, revision, parent=Path('/tmp')):
    """Cargo hashes absolute paths for dependencies outside each workspace.

    Mirror only the reviewed inputs at a predictable path in both builds.
    Refuse an occupied path, including any symlink left by another process.
    """
    if label not in ARCHES or not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Expected a reviewed architecture and full commit')
    stage = parent / f'ifw-{revision}-{label}'
    stage.mkdir(mode=0o700)
    try:
        for directory in ('rust', 'tools/rust-qa/gui', 'tools/rust-qa/yaml', 'packaging/flatpak/icons',
                          'artifacts/rust/realtime-sources/hyper-util',
                          'artifacts/rust/gui-registry/' + GUI + '/registry/src/reviewed',
                          'artifacts/rust/workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937/vendor'):
            shutil.copytree(ROOT / directory, stage / directory)
        yield stage
    finally:
        shutil.rmtree(stage)


def build(label, revision, inputs, work, output):
    if not re.fullmatch('[a-f0-9]{40}', revision) or subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() != revision:
        raise ValueError('Use the exact checked-out product revision')
    work.mkdir(parents=True, exist_ok=True)
    host = ROOT/'artifacts/rust/toolchain/bin'
    env = dict(PATH=f"{host}:{os.environ['PATH']}", LC_ALL='C.UTF-8', HOME=str(work/'home'),
               IFW_BUILD_REVISION=revision)
    version = subprocess.check_output(['rustc', '-vV'], env=env, text=True).splitlines()
    if 'host: x86_64-unknown-linux-gnu' not in version or 'commit-hash: ' + json.loads(
            (ROOT/'rust/toolchain-inputs.json').read_bytes())['commit'] not in version:
        raise ValueError('Expected the pinned Linux x64 host compiler')
    with source_root(label, revision) as root:
        subprocess.run(['bash', WIN/'gnullvm_build.sh', inputs, work, label, root],
                       env=env, cwd=ROOT, check=True)
    record(label, revision, work, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='command', required=True)
    for mode in ('fetch', 'build'):
        cmd = modes.add_parser(mode)
        cmd.add_argument('label', choices=ARCHES)
        if mode == 'build':
            cmd.add_argument('revision')
        cmd.add_argument('inputs', type=Path)
        if mode == 'build':
            cmd.add_argument('work', type=Path)
            cmd.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.command == 'fetch':
        fetch(args.label, args.inputs)
    else:
        build(args.label, args.revision, args.inputs.resolve(), args.work.resolve(), args.output.resolve())
