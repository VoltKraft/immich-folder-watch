"""Compile a private diagnostic from the successful, filtered e2845a6c Windows x64 replay."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
TARGET = 'x86_64-pc-windows-gnullvm'
GUI = 'immich-folder-watch.exe'
LOCK = 'a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f'
EDITOR = '5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee'
REGISTRY = '5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02'
SOURCES = 'd0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81'
REFERENCE = 'c402402e8829c0de50dbf32ab8fc9251ace57de62a2a381bf3129893b3f07e48'
FIXTURE = 'windows-device-recovery-gnullvm-v1'
ROOT = Path('/tmp') / f'ifw-{REVISION}-x64'
WORK = Path('/scratch/rebuild/cross-build')


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def expected_units(original):
    """Direct3D12 is already enabled by the renderer. Only the guest identity check adds a feature."""
    expected = copy.deepcopy(original)
    unit, = [u for u in expected['units'] if u['package'] == 'windows v0.62.2']
    features = unit['features']
    require('Win32_Graphics_Direct3D12' in features and 'Win32_System_WindowsProgramming' not in features,
            'Unexpected Windows features')
    unit['features'] = sorted([*features, 'Win32_System_WindowsProgramming'])
    return expected


def instrument(project, desktop, reference):
    """Instrument only a fresh copy. Refuse all changes to the authenticated desktop sources."""
    source = project/'rust/desktop'
    fixture = project/'tools/rust-qa/windows-device-recovery'
    require(sha(source/'Cargo.lock') == LOCK and sha(source/'Cargo.toml') ==
            'f08aa1c0e1a03846c4649c41e85d387b36622ad6907ab58127ff07624f139d27'
            and {p.relative_to(source).as_posix(): sha(p) for p in (source/'src').rglob('*.rs')}
            == reference['sourceSha256'], 'Unexpected desktop inputs')
    qa = {name: sha(fixture/name) for name in ('build.py', 'device_qa.rs')}
    require(qa == {'build.py': '073801aece2d55383d2358dd32dffa6d136bb5feb8692115d217e2a0f660d5c3',
                   'device_qa.rs': 'ab93629ff76eb913cbd8e2945e2ecebbcebdc5077138ccdcef7819e5889f6a8e'},
            'Unexpected device observer')
    require(not desktop.is_symlink() and not any(desktop.iterdir()), 'Use a new private desktop directory')
    shutil.copytree(source, desktop, dirs_exist_ok=True)
    changed = runpy.run_path(str(fixture/'build.py'))['instrument'](desktop)
    require(set(changed) == {'Cargo.toml', 'src/main.rs', 'src/graphics.rs', 'src/device_qa.rs'}
            and sha(desktop/'Cargo.lock') == LOCK, 'Unexpected diagnostic modifications')
    return {**qa, 'filtered.py': sha(Path(__file__))}, changed


def compile_editor():
    """Run inside the private mount namespace using a copy of the ordinary build cache."""
    registry = ROOT/'artifacts/rust/gui-registry'/REGISTRY/'registry/src/reviewed'
    cc = WORK/'llvm/bin/x86_64-w64-mingw32-clang'
    out = WORK/'device'
    out.mkdir()
    target = WORK/'target'
    shutil.copytree('/cache', target, symlinks=True)
    require(sha(target/TARGET/'release'/GUI) == EDITOR, 'Different ordinary build cache')
    flags = (f'--sysroot={WORK}/sysroot -Cdebuginfo=0 --remap-path-prefix={ROOT}=/ifw/source '
             f'--remap-path-prefix={target}=/ifw/cargo-target')
    env = dict(PATH=f'/host/bin:/usr/bin:/bin:{cc.parent}', LC_ALL='C.UTF-8', HOME='/tmp',
               IFW_BUILD_REVISION=REVISION, CARGO_HOME='/tmp/cargo', CARGO_NET_OFFLINE='true',
               CARGO_TARGET_DIR=str(target), CARGO_BUILD_JOBS='2',
               CC_x86_64_pc_windows_gnullvm=str(cc),
               AR_x86_64_pc_windows_gnullvm=str(cc.with_name('x86_64-w64-mingw32-ar')),
               CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER=str(cc),
               CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS=flags)
    with (out/'cargo.jsonl').open('xb') as log:
        subprocess.run(['cargo', 'rustc', '--frozen', '--target', TARGET, '--release',
                        '--message-format=json-render-diagnostics', '--manifest-path', 'rust/desktop/Cargo.toml',
                        '--bin', 'immich-folder-watch', '--config', 'source.crates-io.replace-with="reviewed-gui"',
                        '--config', f'source.reviewed-gui.directory="{registry}"', '--',
                        f'-Clink-arg=-Wl,--reproduce={out}/link.tar,-Map,{out}/link.map',
                        '-Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none', '-Clink-arg=-Wl,--verbose'],
                       env=env, cwd=ROOT, stdout=log, check=True)
    return out, target/TARGET/'release'/GUI


def inside():
    project = Path('/project')
    diff = subprocess.check_output(['git', 'diff', '--no-ext-diff', '--full-index', 'HEAD'], cwd=project)
    require(subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project, text=True).strip() == REVISION
            and hashlib.sha256(diff).hexdigest() == 'e841d2aa254dca1ed45853b8de3e6d4f6a00046d49055dbf1eddedb38c8dc8a5'
            and sha(Path('/sources.json')) == SOURCES and sha(Path('/desktop.json')) == REFERENCE
            and sha(Path('/ordinary')/GUI) == EDITOR, 'Expected the verified filtered x64 replay')
    commit = json.loads((project/'rust/toolchain-inputs.json').read_bytes())['commit']
    require('commit-hash: '+commit in subprocess.check_output(['rustc', '-vV'], text=True).splitlines(),
            'Unexpected Rust compiler')
    reference = json.loads(Path('/desktop.json').read_bytes())
    sys.path.insert(0, str(project/'tools/rust-qa/prototype'))
    import gnullvm
    qa, changed = instrument(project, ROOT/'rust/desktop', reference)
    out, image = compile_editor()
    units = gnullvm.portable_units.from_messages((out/'cargo.jsonl').read_bytes(), TARGET, GUI)
    require(units == expected_units(reference['compilerUnits']), 'Unreviewed diagnostic dependencies')
    probe = gnullvm.probe
    info = probe.inspect_image(image, 0x8664, 'desktop')
    require(info['sha256'] != EDITOR and b'IFW_QA_DEVICE' in image.read_bytes()
            and b'IFW_QA_DEVICE' not in (Path('/ordinary')/GUI).read_bytes(), 'Diagnostic marker mismatch')
    link = probe.replay(WORK, out, 'x86_64', 'desktop', info, gnullvm.PINS['excludedX64Objects'])
    link.update(imports=info['imports'], toolchainSha256=gnullvm.PINS['llvm'],
                linkerSha256=probe.LLD, stdSha256=gnullvm.PINS['std']['x86_64'])
    receipt = dict(fixture=FIXTURE, revision=REVISION, target=TARGET, observerRevision=REVISION,
                   lockSha256=LOCK, registryReceiptSha256=REGISTRY, qaSha256=qa, changedSha256=changed,
                   originalCompilerSha256=REFERENCE, originalEditorSha256=EDITOR, filteredSourcesSha256=SOURCES,
                   compilerUnits=units, gnullvm=link, executableSha256=info['sha256'])
    output = Path('/out')
    shutil.copyfile(image, output/GUI)
    (output/'compiler.json').write_text(json.dumps(receipt, sort_keys=True, indent=2)+'\n', encoding='utf-8')
    print(sha(output/GUI), sha(output/'compiler.json'), len(units['units']), link['archiveEntriesChecked'])


def build(replay, host, destination):
    """Use a successful local filtered replay and a fresh destination. Never run either PE."""
    replay, host = replay.resolve(strict=True), host.resolve(strict=True)
    rebuild = replay/'rebuild'
    cache = rebuild/'cross-build'
    require(not destination.exists() and not destination.is_symlink(), 'Choose a new diagnostic directory')
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for folder in ('out', 'desktop', 'build'):
            (stage/folder).mkdir()
        bindings = [(host, '/host'), (replay/'kit/reference/desktop.json', '/desktop.json'),
                    (rebuild/'sources.json', '/sources.json'), (rebuild/'programs/prototype-desktop', '/ordinary'),
                    (rebuild/'project', '/project'), (rebuild/'project', ROOT), (cache/'target', '/cache'),
                    (Path(__file__).resolve(), '/filtered.py')]
        subprocess.run(['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
                        '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/host/bin:/usr/bin:/bin',
                        '--setenv', 'LC_ALL', 'C.UTF-8', '--ro-bind', '/usr', '/usr',
                        '--ro-bind', '/etc/alternatives', '/etc/alternatives',
                        '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache',
                        '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
                        '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
                        *[part for src, dst in bindings for part in ('--ro-bind', src, dst)],
                        '--bind', stage/'desktop', ROOT/'rust/desktop', '--bind', stage/'build', WORK,
                        '--ro-bind', cache/'llvm', WORK/'llvm', '--ro-bind', cache/'sysroot', WORK/'sysroot',
                        '--bind', stage/'out', '/out', '--chdir', '/tmp',
                        'python3.13', '-IB', '/filtered.py', '--inside'], check=True)
        shutil.copytree(stage/'out', destination)


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['--inside']:
        inside()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('replay', type=Path)
        parser.add_argument('host', type=Path)
        parser.add_argument('destination', type=Path)
        args = parser.parse_args()
        build(args.replay, args.host, args.destination)
