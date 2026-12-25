"""Rebuild the application pair or 50 alternative VM tools on a disposable offline Linux x64 host."""
import hashlib
import json
import os
import runpy
from pathlib import Path
import subprocess
import sys

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
TARGET = 'x86_64-pc-windows-gnullvm'
WORK = Path('/scratch/work')
ROOT = Path('/scratch/rebuild/project')
INPUTS = {
    '/host/bin/cargo': '84d55d77232a921da96bcf2e1f78532ef5c5221803aae4448d9e220d48ebd808',
    '/host/bin/rustc': '5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0',
    '/inputs/llvm.tar.xz': '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be',
    '/inputs/x86_64.tar.xz': '5e63b95c73bd783864b4350792c27292d67aab8e3033bf49381d0e55ef4384cf',
    '/inputs/filtered.tar': 'da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a',
}
BASELINE = '036705f5ccba7c53eeead136ecb31b8f5624f2599a4cdc6b561b93df8b8910d2'
MARKER = 'IFW recipient rebuild e2845a6c'
SNAPSHOT = 'crates/ifw-persistence/examples/snapshot_rows.rs'
ENDPOINT = '../tools/rust-qa/instance/cross-session/msi_endpoint.rs'
REALTIME = '../tools/rust-qa/realtime/Cargo.toml'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def prepare():
    require(not any(Path('/scratch').iterdir()), 'Use an empty /scratch')
    for path, expected in INPUTS.items():
        require(digest(path) == expected, f'Unexpected input {path}')
    os.chdir('/scratch')
    os.environ.clear()
    os.environ.update(PATH='/host/bin:/usr/bin:/bin', HOME='/tmp', LC_ALL='C.UTF-8',
                      CARGO_NET_OFFLINE='true', CARGO_BUILD_JOBS='2')
    for directory in ('kit', 'work', 'work/llvm', 'work/sysroot', 'work/home'):
        Path(directory).mkdir()
    run('tar', '-xf', '/inputs/filtered.tar', '-C', 'kit')
    run(sys.executable, '-IB', 'kit/replay.py', '--work', '/scratch/rebuild')
    require(digest('rebuild/sources.json') ==
            'd0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81',
            'Unexpected source selection')
    run('tar', '-xJf', '/inputs/llvm.tar.xz', '--strip-components=1', '-C', 'work/llvm')
    run('tar', '-xJf', '/inputs/x86_64.tar.xz', '--strip-components=2', '-C', 'work/sysroot',
        '--wildcards', '*/rust-std-*/lib/rustlib/*')
    os.chdir(ROOT / 'rust')
    tools = WORK / 'llvm/bin'
    compiler = str(tools / 'x86_64-w64-mingw32-clang')
    flags = (f'--sysroot={WORK}/sysroot -Cdebuginfo=0 --remap-path-prefix={ROOT}=/ifw/source '
             f'--remap-path-prefix={WORK}/target=/ifw/cargo-target '
             '-Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none')
    os.environ.update(
        PATH=f'{os.environ["PATH"]}:{tools}', HOME=str(WORK / 'home'),
        CARGO_HOME=str(WORK / 'home/cargo'), CARGO_TARGET_DIR=str(WORK / 'target'),
        CC_x86_64_pc_windows_gnullvm=compiler,
        AR_x86_64_pc_windows_gnullvm=str(tools / 'x86_64-w64-mingw32-ar'),
        CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER=compiler,
        CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS=flags,
        CARGO_PROFILE_TEST_DEBUG='0', CARGO_PROFILE_DEV_DEBUG='0', CARGO_INCREMENTAL='0')


def outputs(lines, profile, count, work=WORK):
    result = []
    root = work / 'target' / TARGET / profile
    for line in lines:
        message = json.loads(line)
        if message['reason'] != 'compiler-artifact' or not message.get('executable'):
            continue
        if profile == 'debug' and not message['profile']['test']:
            continue
        path = Path(message['executable'])
        require(path.suffix == '.exe' and path.resolve() == path and path.is_relative_to(root),
                'Unexpected compiler output path')
        result.append(path)
    require(len(result) == len(set(result)) == count, 'Different executable selection')
    return result


def cargo(role, *args, count=1):
    with (WORK / f'{role}.jsonl').open('w+') as stream:
        run('cargo', *args, '--target', TARGET, '--frozen',
            '--message-format=json-render-diagnostics', stdout=stream)
        stream.seek(0)
        return outputs(stream, 'release' if '--release' in args else 'debug', count)


def snapshot():
    return cargo('release', 'build', '--release', '-p', 'ifw-persistence', '--example', 'snapshot_rows')


def endpoint():
    run('rustc', '--edition=2024', '-C', 'opt-level=2', '--target', TARGET,
        f'--sysroot={WORK}/sysroot', '-Clinker=' + os.environ['CC_x86_64_pc_windows_gnullvm'],
        '-Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none',
        f'--remap-path-prefix={ROOT}=/ifw/source', str(Path(ENDPOINT).resolve()),
        '--out-dir', WORK, '--crate-name', 'msi_session_endpoint', '-Cextra-filename=')
    return [WORK / 'msi_session_endpoint.exe']


def compare(groups, expected=BASELINE):
    rows = sorted(f'{digest(path)}  {role}/{path.name}\n'
                  for role, paths in groups.items() for path in paths)
    actual = hashlib.sha256(''.join(rows).encode()).hexdigest()
    print(''.join(rows), end='')
    require(actual == expected, f'Different tool manifest {actual}')
    print(f'{len(rows)} matching programs, SHA-256 {actual}', flush=True)


def modify(source, prefix, original, rebuild):
    path = Path(source)
    text = path.read_text(encoding='utf-8')
    before = digest(original)
    require(text.count(prefix) == 1 and MARKER.encode() not in original.read_bytes(),
            'Unexpected diagnostic or original image')
    path.write_text(text.replace(prefix, MARKER + ' ' + prefix), encoding='utf-8')
    changed, = rebuild()
    after = digest(changed)
    require(after != before and MARKER.encode() in changed.read_bytes(), 'Modification missing')
    print(f'{after}  modified/{changed.name}')


def application_pair(root):
    flags = 'CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS'
    os.environ[flags] = os.environ[flags].split(' -Clink-arg=', 1)[0]
    os.environ[flags] = os.environ[flags].replace(str(ROOT), str(root))
    os.environ['IFW_BUILD_REVISION'] = REVISION
    registry = root / ('artifacts/rust/gui-registry/'
                       '5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02/registry/src/reviewed')
    programs = [
        ('worker', 'rust/apps/immich-folder-watch/src/worker/main.rs', 'async fn main() {',
         '9444853429e7428a52d0312e5ec0cdff3b7176eb0f0edbea686812d401008f33',
         ['-p', 'immich-folder-watch', '--bin', 'immich-folder-watch-worker']),
        ('desktop', 'rust/desktop/src/main.rs', 'fn main() -> Result<(), Box<dyn std::error::Error>> {',
         '5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee',
         ['--manifest-path', 'rust/desktop/Cargo.toml', '--bin', 'immich-folder-watch',
          '--config', 'source.crates-io.replace-with="reviewed-gui"',
          '--config', f'source.reviewed-gui.directory="{registry}"']),
    ]
    for role, filename, signature, expected, args in programs:
        os.chdir(root / 'rust' if role == 'worker' else root)

        def compile_image():
            with (WORK / f'{role}.jsonl').open('w+') as stream:
                run('cargo', 'rustc', '--frozen', '--target', TARGET, '--release',
                    '--message-format=json-render-diagnostics', *args, '--',
                    '-Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none', stdout=stream)
                stream.seek(0)
                return outputs(stream, 'release', 1)[0]

        edit_application(root / filename, signature, expected, compile_image)


def edit_application(path, signature, expected, compile_image):
    """Add a test-only exit in a disposable tree and verify both directions."""
    source = path.read_bytes()
    marker = b'--ifw-recipient-trial'
    line = signature.encode() + b'\n'
    require(source.count(line) == 1 and marker not in source, 'Unexpected application source')
    image = compile_image()
    before = digest(image)
    require(before == expected and marker not in image.read_bytes(), f'Different original image {before}')
    # Keep one addressable argument string. An optimized equality check alone
    # can emit overlapping vector constants instead of the full text.
    change = (b'    let trial = std::hint::black_box(std::ffi::OsStr::new("' + marker + b'"));\n'
              b'    if std::env::args_os().nth(1).as_deref() == Some(trial) { std::process::exit(37); }\n')
    try:
        path.write_bytes(source.replace(line, line + change))
        changed = compile_image()
        require(changed == image and digest(changed) != expected and marker in changed.read_bytes(),
                'Application modification missing')
        print(f'{digest(changed)}  modified/{image.name}', flush=True)
    finally:
        path.write_bytes(source)
    require(digest(compile_image()) == expected, 'Original image not restored')
    print(f'{expected}  restored/{image.name}', flush=True)


def main():
    os.umask(0o077)
    require(sys.argv[1:] in ([], ['--applications']), 'Use only --applications or no argument')
    prepare()
    if sys.argv[1:]:
        # Match the product's source paths for Cargo's out-of-workspace dependencies.
        builder = runpy.run_path(str(ROOT / 'tools/rust-qa/prototype/gnullvm.py'))
        with builder['source_root']('x64', REVISION) as root:
            application_pair(root)
            os.chdir(ROOT)
        return
    groups = {
        'debug': cargo('debug', 'test', '--workspace', '--all-targets', '--no-run', count=43),
        'release': snapshot(),
        'endpoint': endpoint(),
        'worker': cargo('worker', 'build', '--release', '-p', 'immich-folder-watch',
                        '--bin', 'immich-folder-watch-worker'),
        'upgrade': cargo('upgrade', 'build', '--release', '-p', 'immich-folder-watch',
                         '--bin', 'immich-folder-watch-upgrade'),
        'http': cargo('http', 'test', '-p', 'ifw-http', '--features', 'realtime', '--lib', '--no-run'),
        'unit': cargo('unit', 'test', '--manifest-path', REALTIME, '--no-run'),
        'probe': cargo('probe', 'build', '--release', '--manifest-path', REALTIME),
    }
    compare(groups)
    modify(SNAPSHOT, 'usage: snapshot_rows', groups['release'][0], snapshot)
    modify(ENDPOINT, 'expected disposable MSI test VM marker', groups['endpoint'][0], endpoint)


if __name__ == '__main__':
    main()
