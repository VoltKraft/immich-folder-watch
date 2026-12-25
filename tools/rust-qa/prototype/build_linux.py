"""Build the native Linux prototype or its Flatpak upgrade host from one Git commit and reviewed offline inputs."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import ubuntu_build
import portable_units
from package import LINUX_PLATFORMS, TARGETS


ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / 'artifacts/rust'


def sha(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def run(args, cwd, env):
    subprocess.run(args, cwd=cwd, env=env, check=True)


def stage_source(revision, source, work):
    archive = work / 'source.tar'
    with archive.open('wb') as data:
        subprocess.run(['git', 'archive', '--format=tar', revision], cwd=ROOT, stdout=data, check=True)
    with tarfile.open(archive) as data:
        data.extractall(source, filter='data')
    # Only generated third-party inputs are supplied outside the Git archive.
    # Their archived validators authenticate the actual files below before Cargo runs.
    qa_gui = Path('tools/rust-qa/gui/artifacts')
    shutil.copytree(ROOT / qa_gui, source / qa_gui, symlinks=True)
    cache = source / 'artifacts/rust'
    cache.mkdir(parents=True)
    for name in ['gui-registry', 'workspace-sources']:
        (cache / name).symlink_to((CACHE / name).resolve(strict=True), target_is_directory=True)
    (cache / 'realtime-sources').mkdir()
    original = CACHE / 'realtime-sources/hyper-util-0.1.21.crate'
    shutil.copyfile(original, cache / 'realtime-sources' / original.name)
    return sha(archive)


def checked_sources(source, work, env, target):
    qa = source / 'tools/rust-qa'
    sys.path.insert(0, str(qa))
    from gui import source_profile
    from gui.startup import vendor
    source_profile.validate()
    if not vendor.locked(source / 'rust/desktop').items() <= vendor.locked(qa / 'gui').items():
        raise ValueError('Unexpected desktop dependency outside the reviewed GUI lock')
    directory = vendor.compiler_directory(CACHE / 'assessment-cache/registry').resolve()
    worker_receipt = work / 'worker-sources.json'
    with worker_receipt.open('wb') as log:
        subprocess.run([sys.executable, '-B', str(qa / 'workspace_sources.py'), target,
                        '--archive-home', str(CACHE / 'cargo-home')],
                       cwd=source / 'rust', env=env, stdout=log, check=True)
    worker = json.loads(worker_receipt.read_bytes())
    return directory, {
        'desktopRegistry': sha(directory.parents[2] / 'registry-sources.json'),
        'desktopTextAndFonts': sha(source / 'rust/audit/gui-text-inputs.json'),
        'workerRegistry': worker['filteredSourceManifestSha256'],
        'workerHyperUtil': worker['hyperUtil'],
    }


def build(args, source, work, revision, env):
    qa = source / 'tools/rust-qa'
    platform = LINUX_PLATFORMS[args.arch]
    target = TARGETS[platform]
    source_hash = stage_source(revision, source, work)
    run([sys.executable, '-B', str(qa / 'check-toolchain.py'), target], source, env)
    registry, inputs = checked_sources(source, work, env, target)
    if args.consumer:
        checker = runpy.run_path(str(source/'tools/rust-qa/desktop-consumer/graph.py'))
        consumer_graph = checker['verify'](target, env, str(CACHE/'toolchain/bin/cargo'), registry)
    rust = source / 'rust'
    options = ['--frozen', '--release', '--target', target, '--jobs', str(args.jobs)]
    cargo = str(CACHE / 'toolchain/bin/cargo')
    programs = [] if args.host_only else [('desktop', 'immich-folder-watch'), ('worker', 'immich-folder-watch-worker')]
    upgrade = 'immich-folder-watch-flatpak-upgrade'
    if args.flatpak_upgrade or args.host_only:
        programs.append(('worker', upgrade))
    for unit, _ in programs:
        (args.target_dir / unit).mkdir(exist_ok=True)
    units = {} if not args.host_only and (qa / 'prototype/portable_units.py').is_file() else None
    # Older revisions already recorded desktop and worker units but their
    # separately hashed Notebook receipt predates the source supplement.
    consumer_units = {} if args.consumer and (qa / 'prototype/offline/notebook_sources.py').is_file() else None
    if args.ubuntu:
        system = ubuntu_build.compile(CACHE, work, source, args.target_dir, registry, inputs, options, revision,
                                      programs=programs, consumer=args.consumer, units=units,
                                      consumer_units=consumer_units)
    else:
        # Panic locations include the absolute path of each Cargo directory
        # source, including the randomly named staging directory. Keep both
        # the user's checkout and host-specific temporary names out of ELF.
        roots = [(source, '/project'), (registry, '/registry'), (args.target_dir, '/build')]
        flags = [f'--remap-path-prefix={path}={alias}' for path, alias in roots]
        env = {**env, 'CARGO_ENCODED_RUSTFLAGS': '\x1f'.join(flags)}
        system = {'name': 'native host', 'remappedPaths': [alias for _, alias in roots]}
        desktop = [cargo, 'build', *options, '--manifest-path', str(rust / 'desktop/Cargo.toml'),
                   '--config', 'source.crates-io.replace-with="reviewed-gui"',
                   '--config', 'source.reviewed-gui.directory=' + json.dumps(str(registry))]
        if args.consumer:
            notebook = desktop.copy()
            notebook[notebook.index('--manifest-path') + 1] = str(qa / 'desktop-consumer/Cargo.toml')
            notebook_env = {**env, 'CARGO_TARGET_DIR': str(args.target_dir / 'desktop')}
            if consumer_units is None:
                run(notebook, source, notebook_env)
            else:
                consumer_units = portable_units.build(notebook, target, 'job-notebook', cwd=source, env=notebook_env)
        worker = [cargo, 'build', *options, '-p', 'immich-folder-watch', '--bin', 'immich-folder-watch-worker']
        for (unit, name), cmd, cwd in zip(programs, [desktop, worker], [source, rust], strict=True):
            build_env = {**env, 'CARGO_TARGET_DIR': str(args.target_dir / unit)}
            if unit == 'desktop':
                build_env['IFW_BUILD_REVISION'] = revision
            if units is None:
                run(cmd, cwd, build_env)
            else:
                units[name] = portable_units.build(cmd, target, name, cwd=cwd, env=build_env)
    results = {}
    imports = {}
    for unit, name in programs:
        path = work / name
        subprocess.run(['strip', '--strip-all', '-o', str(path),
                        str(args.target_dir / unit / target / 'release' / name)], check=True)
        path.chmod(0o755)
        if not args.ubuntu:
            image = path.read_bytes()
            if any(os.fsencode(root) in image for root, _ in roots):
                raise ValueError(f'Native build path remains in {name}')
        results[name] = {'sha256': sha(path), 'mode': oct(stat.S_IMODE(path.stat().st_mode))}
        symbols = subprocess.check_output(['readelf', '--version-info', str(path)], text=True)
        versions = {tuple(map(int, v.split('.'))) for v in re.findall(r'\bGLIBC_([0-9.]+)\b', symbols)}
        needed = subprocess.check_output(['readelf', '-d', str(path)], text=True)
        imports[name] = {'highestGlibcImport': '.'.join(map(str, max(versions))),
                         'needed': re.findall(r'\(NEEDED\).*?\[([^\]]+)\]', needed)}
    receipt = {
        'revision': revision, 'gitArchiveSha256': source_hash, 'target': target,
        'profile': 'release', 'strip': '--strip-all', 'executables': results, 'sources': inputs,
        'userspace': system, 'runtime': imports,
        'locks': {p: sha(rust / p) for p in ['Cargo.lock', 'desktop/Cargo.lock']},
        'compiler': subprocess.check_output(['rustc', '-vV'], text=True, env=env).strip(),
    }
    # The host command is distributed separately from the desktop's portable archive.
    if upgrade in results:
        upgrade_image, upgrade_imports = results.pop(upgrade), imports.pop(upgrade)
        helper = {**receipt, 'executables': {upgrade: upgrade_image}, 'runtime': {upgrade: upgrade_imports}}
        (work/'flatpak-upgrade-compiler.json').write_text(json.dumps(helper, indent=2)+'\n', encoding='utf-8')
        if args.host_only:
            return helper
    if units is not None:
        receipt['compilerUnits'] = units
    if args.consumer:
        path = work/'job-notebook'
        subprocess.run(['strip', '--strip-all', '-o', str(path),
                        str(args.target_dir/'desktop'/target/'release/job-notebook')], check=True)
        path.chmod(0o755)
        consumer = {'revision': revision, 'target': target, 'userspace': system, 'gitArchiveSha256': source_hash,
                    'compiler': receipt['compiler'], 'sources': inputs, 'executableSha256': sha(path),
                    'lockSha256': sha(source/'tools/rust-qa/desktop-consumer/Cargo.lock'),
                    'dependencies': consumer_graph}
        if consumer_units is not None:
            consumer['compilerUnits'] = consumer_units
        (work/'consumer-compiler.json').write_text(json.dumps(consumer, indent=2)+'\n', encoding='utf-8')
    (work / 'compiler.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    return receipt


@contextmanager
def staging_directory(replay):
    # Cargo includes the complete remap flags in the target fingerprint. An
    # offline reconstruction therefore needs the original directory name,
    # even though its absolute path is absent from the stripped programs.
    if replay is None:
        with tempfile.TemporaryDirectory(prefix='ifw-prototype-build-') as name:
            yield Path(name)
        return
    if not re.fullmatch(r'ifw-prototype-build-[a-z0-9_]{8}', replay):
        raise ValueError('Expected the original build directory basename')
    root = Path(tempfile.gettempdir()) / replay
    root.mkdir(mode=0o700, exist_ok=False)
    try:
        yield root
    finally:
        shutil.rmtree(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', help='Git commit containing the prototype sources')
    parser.add_argument('--output', type=Path, required=True, help='directory for binaries, bundle and receipt')
    parser.add_argument('--replay-stage', help='original temporary basename for a native host reconstruction')
    parser.add_argument('--target-dir', type=Path,
                        help='dedicated local Cargo compilation cache')
    parser.add_argument('--arch', choices=sorted(LINUX_PLATFORMS), default='x86_64',
                        help='native compiler and host architecture (aarch64 is experimental)')
    parser.add_argument('--ubuntu', action='store_true', help='use the qualified Ubuntu 24.04 x64 native compiler userspace')
    parser.add_argument('--consumer', action='store_true', help='also build the separate desktop consumer')
    parser.add_argument('--flatpak-upgrade', action='store_true', help='also build the separate host command for the private Flatpak upgrade')
    parser.add_argument('--host-only', action='store_true', help='build only the Ubuntu host command and its compiler receipt')
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--notices', type=Path,
                        default=CACHE / 'combined-profile/qualified-notices-7517e3b/first/linux-x64.zip')
    args = parser.parse_args()
    if args.arch != 'x86_64' and args.ubuntu:
        parser.error('The reconstructed Ubuntu userspace is x64 only')
    if args.arch != 'x86_64' and args.notices.name != 'inventory.json':
        parser.error('Supply the regenerated combined profile with --notices PATH/inventory.json on ARM64')
    if (args.flatpak_upgrade or args.host_only) and not args.ubuntu:
        parser.error('--flatpak-upgrade and --host-only require --ubuntu')
    if args.consumer and args.host_only:
        parser.error('--host-only cannot build the desktop consumer')
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    revision = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options',
                                        args.revision + '^{commit}'], cwd=ROOT, text=True).strip()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    args.target_dir = (args.target_dir or CACHE / ('prototype-noble-release-target' if args.ubuntu else 'prototype-release-target')).resolve()
    args.target_dir.mkdir(parents=True, exist_ok=True)
    with staging_directory(args.replay_stage) as work:
        print('Build staging directory:', work.name, flush=True)
        source = work / 'source'
        env = {**os.environ, 'PATH': str(CACHE / 'toolchain/bin') + os.pathsep + os.environ['PATH'],
               'CARGO_HOME': str(work / 'cargo'), 'CARGO_TARGET_DIR': str(args.target_dir),
               'CARGO_NET_OFFLINE': 'true', 'CARGO_INCREMENTAL': '0', 'PYTHONDONTWRITEBYTECODE': '1',
               'CC': '/usr/bin/cc', 'CXX': '/usr/bin/c++'}
        (work / 'cargo').mkdir()
        # Keep every selected executable bound to this revision until its stripped copy is ready.
        with (args.target_dir / '.prototype-build.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            receipt = build(args, source, work, revision, env)
        outputs = list(receipt['executables'])
        if not args.host_only:
            platform = LINUX_PLATFORMS[args.arch]
            run([sys.executable, '-B', str(Path(__file__).with_name('package.py')), platform,
                 '--desktop', str(work / 'immich-folder-watch'), '--worker', str(work / 'immich-folder-watch-worker'),
                 '--linux-build', str(work / 'compiler.json'), '--notices', str(args.notices.resolve()),
                 '--output', str(work / 'bundles')], source, env)
            outputs += ['compiler.json', f'bundles/immich-folder-watch-{platform}.tar.gz']
            if args.flatpak_upgrade:
                outputs.append('immich-folder-watch-flatpak-upgrade')
        if args.consumer:
            outputs += ['job-notebook', 'consumer-compiler.json']
        if args.flatpak_upgrade or args.host_only:
            outputs.append('flatpak-upgrade-compiler.json')
        for name in outputs:
            item = work / name
            with tempfile.NamedTemporaryFile(dir=args.output, delete=False) as staged:
                with item.open('rb') as data:
                    shutil.copyfileobj(data, staged)
            pending = Path(staged.name)
            pending.chmod(stat.S_IMODE(item.stat().st_mode))
            pending.replace(args.output / item.name)
        print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
