"""Verify the offline x64 replay of the ac066754 Rust MSI without editing the shallow kit checkout."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
sys.path[:0] = [str(PROTO.parent / 'windows-local/desktop-connection'), str(PROTO / 'offline/windows'), str(PROTO)]
import candidate_msi_pair as installers
import candidate_pair as programs
import package
import replay

REVISION = programs.RUST_MSI
TREE = 'd80947f38fdab5646c23bad31a9dffe84be5cb60'
PARENT = '9d5307ff30c069ddf5ecfc61812fec6d7e9ad2ba'
COUNT = 2858
VERSION = f'0.2.{COUNT}'
KIT = 'dfa25d8d2ed6744c0386c75461ed4d1421f8f79cf325d67ae154b1c638461903'
MANIFEST = '75e97227a18ef1da94dc07f261139d9a045a64c5d682b8157b7303a2638fa0ad'
PORTABLE = 'immich-folder-watch-windows-x64'
RECEIPT = '1bd3a0de7d2fb6cff7d0b97f41502da3767fe3bb9889c03ce13de5fe3f88d4d1'
COMPANION = '933655228461fe5187b99eecfb0a9603eb1cfea7c16b09daf97e887116890e5f'
LINKED = {'prototype.msi': installers.RUST_2858['new.msi'], 'companion.zip': COMPANION}
PE = {'desktop': ('immich-folder-watch.exe', 'compiler.json'),
      'worker': ('immich-folder-watch-worker.exe', 'build.json')}
MSI = Path('tools/rust-qa/prototype/msi')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(path, expected):
    require(not path.is_symlink() and path.is_file() and replay.digest(path) == expected,
            'Different or missing ' + path.name)


def environment():
    # Ignore ambient repository redirections and forbid lazy acquisition of missing history.
    keep = ('PATH', 'LD_LIBRARY_PATH', 'TMPDIR', 'HOME')
    return dict({name: os.environ[name] for name in keep if name in os.environ}, LC_ALL='C.UTF-8',
                GIT_NO_REPLACE_OBJECTS='1', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='',
                GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_OPTIONAL_LOCKS='0', CARGO_NET_OFFLINE='true')


def git(root, *args):
    return subprocess.check_output(['git', '-c', 'core.fsmonitor=false', *args], cwd=root,
                                   env=environment(), text=True).strip()


def history(root, *, shallow):
    """Only the authenticated full history can supply the private product version."""
    require(git(root, 'rev-parse', '--is-shallow-repository') == ('true' if shallow else 'false'),
            'Expected the one-commit replay' if shallow else 'Supply the full product history')
    require(git(root, 'rev-parse', 'HEAD', 'HEAD^{tree}').splitlines() == [REVISION, TREE],
            'Different product commit or tree')
    count = int(git(root, 'rev-list', '--first-parent', '--count', 'HEAD'))
    require(count == (1 if shallow else COUNT), 'Different first-parent count')
    if not shallow:
        require(git(root, 'rev-parse', 'HEAD^1') == PARENT, 'Different predecessor')
    require(not git(root, 'status', '--porcelain', '--untracked-files=all'), 'Modified product checkout')
    return count


def original(full, work, kit):
    count = history(full, shallow=False)
    pin(work / 'windows-x64-sources.tar', KIT)
    pin(kit / 'kit.json', MANIFEST)
    manifest = replay.check_kit(kit)
    require(manifest['revision'] == REVISION and manifest['target'] == replay.GNULLVM
            and manifest['starterTarget'] == replay.TARGET, 'Different x64 source kit')
    pin(Path(replay.__file__), manifest['files']['replay.py'])
    for name in ('desktop', 'worker'):
        pin(work / (name + '.zip'), manifest['compilerArchives'][name])
    root = work / 'linked'
    for name, digest in LINKED.items():
        pin(root / name, digest)
    pin(root / 'build.json', installers.RUST_2858['new-build.json'])
    build = replay.read(root / 'build.json')
    require(build['version'] == VERSION and build['architecture'] == 'x64'
            and build['sha256'] == build['repeatedSha256'] == LINKED['prototype.msi']
            and build['companionSha256'] == COMPANION, 'Different original installer identity')
    for name, digest in build['writerSources'].items():
        pin(full / name, digest)
    pin(work / 'writer/release/ifw-msi', build['writerSha256'])
    pin(Path(package.__file__), replay.digest(full / 'tools/rust-qa/prototype/package.py'))
    payload = work / 'payload'
    pin(payload / (PORTABLE + '.zip'), programs.RUST_MSI_PACKAGE)
    pin(payload / 'windows-package.json', RECEIPT)
    pin(kit / 'reference/portable-package.json', RECEIPT)
    receipt = replay.read(payload / 'windows-package.json')
    installers.verify_payload(build, receipt)
    programs.check_package(receipt['revision'], receipt['packageSha256'], receipt['entries'])
    archives = {key: value['digest'].removeprefix('sha256:') for key, value in receipt['compilerInputs'].items()}
    require(manifest['compilerArchives'] == dict(archives, package=receipt['repeatSha256'])
            and receipt['repeatSha256'] == receipt['packageSha256'], 'Different original compiler archives')
    for name, digest in build['linuxSupport']['compilerFiles'].items():
        pin(work / 'compiled' / name, digest)
        if not name.startswith('prototype-worker/'):
            pin(payload / name, digest)
    require(replay.read(work / 'linux-support.json') == build['linuxSupport'], 'Different Linux support report')
    return dict(revision=REVISION, tree=TREE, firstParentCount=count, version=VERSION,
                originalArchives=manifest['compilerArchives'], kitSha256=KIT, manifestSha256=MANIFEST,
                originalWriterSha256=build['writerSha256'], originalBuildSha256=installers.RUST_2858['new-build.json'],
                installerSha256=LINKED['prototype.msi'], companionSha256=COMPANION,
                replayVerified=False, nativeTested=False, distributionApproved=False)


def checked_replay(kit, work):
    """Check fresh receipts separately from the native-compatible metadata inside the ZIP."""
    count = history(work / 'project', shallow=True)
    records = kit / 'reference'
    sources = replay.read(work / 'sources.json')
    require(sources['revision'] == REVISION and sources['target'] == replay.GNULLVM
            and sources['starterTarget'] == replay.TARGET and sources['workspaceProjection'] == replay.HOST,
            'Different compiler replay')
    for role, name in [('workerSources', 'worker-sources'), ('desktopVendor', 'desktop-vendor'),
                       ('workerVendor', 'worker-vendor')]:
        pin(records / (name + '.json'), sources[role + 'Sha256'])
    for path in ('worker-sources.json', 'programs/prototype-worker/sources.json'):
        pin(work / path, sources['workerSourcesSha256'])
    comparison = replay.compare_cross(records, work / 'programs')
    require(comparison == replay.read(work / 'pe-comparison.json'), 'Changed PE comparison')
    for role, (image, name) in PE.items():
        directory = work / 'programs' / ('prototype-' + role)
        pin(directory / image, programs.RUST_MSI_PAIR[image])
        pin(work / 'cross-build/target' / replay.GNULLVM / 'release' / image, programs.RUST_MSI_PAIR[image])
        comparison[role].update(freshReceiptSha256=replay.digest(directory / name),
                                originalReceiptSha256=replay.digest(records / (role + '.json')))
    return dict(shallowCommitCount=count, programs=comparison)


def assemble(kit, restored, helpers, destination):
    """Regenerate the original ZIP using replayed PEs and the authenticated original receipt bytes."""
    source = kit / 'reference'
    directory = destination / PORTABLE
    directory.mkdir()
    for role, (name, _) in PE.items():
        shutil.copyfile(restored / 'programs' / ('prototype-' + role) / name, directory / name)
        shutil.copyfile(source / (role + '.json'), directory / (Path(name).stem + '-compiler.json'))
    pin(helpers / 'prototype-worker/launcher-compiler.json', replay.digest(source / 'starter.json'))
    shutil.copyfile(helpers / 'prototype-worker' / package.WINDOWS_LAUNCHER, directory / package.WINDOWS_LAUNCHER)
    shutil.copyfile(source / 'starter.json', directory / (Path(package.WINDOWS_LAUNCHER).stem + '-compiler.json'))
    shutil.copyfile(source / 'third-party-notices.zip', directory / 'third-party-notices.zip')
    package.write_project_files(directory, REVISION, None)
    (directory / 'REVISION.txt').write_bytes((REVISION + '\n').encode())
    sums = ''.join(f'{replay.digest(p)}  {p.name}\n' for p in sorted(directory.iterdir()))
    (directory / 'SHA256SUMS').write_bytes(sums.encode())
    payload = destination / 'payload'
    payload.mkdir()
    archive = payload / (PORTABLE + '.zip')
    package.write_windows_zip(directory, archive)
    pin(archive, programs.RUST_MSI_PACKAGE)
    shutil.copyfile(source / 'portable-package.json', payload / 'windows-package.json')
    for folder in ('process-guard', 'message-resource'):
        shutil.copytree(helpers / folder, payload / folder)
    return payload


def compare_build(original_build, new_build, writer_sha256):
    # Different host Cargo paths can change the writer ELF. No MSI input
    # or readback field may be normalized to compensate for that difference.
    require(new_build == dict(original_build, writerSha256=writer_sha256), 'Changed build or readback fields')


def rebuild(args, report):
    full, output = args.full, args.output.resolve()
    require(not args.output.is_symlink() and not output.exists()
            and all(not output.is_relative_to(path.resolve())
                    for path in [args.full, args.original, args.kit, args.replay]), 'Choose a new separate output')
    pin(args.writer, args.writer_sha256)
    require(not args.writer.resolve().is_relative_to(args.original.resolve())
            and not args.writer.samefile(args.original / 'writer/release/ifw-msi'), 'Use a separate writer')
    report.update(checked_replay(args.kit, args.replay))
    output.mkdir(mode=0o700)
    helpers = output / 'helpers'
    command = [sys.executable, '-IB', full.resolve() / MSI / 'linux_support.py', 'x64', REVISION, helpers]
    result = subprocess.check_output(command, cwd=full, env=environment())
    original_build = replay.read(args.original / 'linked/build.json')
    require(json.loads(result) == original_build['linuxSupport'], 'Different rebuilt Linux support')
    (output / 'linux-support.json').write_bytes(result)
    # The observer can itself be shallow. Read the guide and license at
    # REVISION from the full product history already checked above.
    package.ROOT = full.resolve()
    payload = assemble(args.kit, args.replay, helpers, output)
    linked = output / 'linked'
    driver = [sys.executable, '-IB', full.resolve() / MSI / 'linux.py', 'x64', REVISION,
              payload, args.writer.resolve(), linked]
    for extra in ([], ['--verify']):
        subprocess.run(driver + extra, cwd=full, env=environment(), stdout=sys.stderr, check=True)
    pin(args.writer, args.writer_sha256)
    for name, digest in LINKED.items():
        pin(linked / name, digest)
    compare_build(original_build, replay.read(linked / 'build.json'), args.writer_sha256)
    report.update(replayVerified=True, rebuiltWriterSha256=args.writer_sha256,
                  rebuiltBuildSha256=replay.digest(linked / 'build.json'), portableSha256=programs.RUST_MSI_PACKAGE,
                  noticesReused=True, originalCompilerReceiptsReused=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('full', 'original', 'kit'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--preflight', action='store_true')
    for name in ('replay', 'writer', 'output'):
        parser.add_argument('--' + name, type=Path)
    parser.add_argument('--writer-sha256')
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode or sys.platform != 'linux':
        parser.error('Run with python3 -IB on Linux')
    options = (args.replay, args.writer, args.writer_sha256, args.output)
    if (args.preflight and any(options)) or (not args.preflight and not all(options)):
        parser.error('Use --preflight alone or supply all four replay arguments')
    os.umask(0o077)
    report = original(args.full, args.original, args.kit)
    if not args.preflight:
        rebuild(args, report)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
