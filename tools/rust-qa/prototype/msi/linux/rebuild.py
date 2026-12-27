"""Verify the offline x64 replay of a selected Rust MSI without editing the shallow kit checkout."""
import argparse
from dataclasses import dataclass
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

PORTABLE = 'immich-folder-watch-windows-x64'
PE = {'desktop': ('immich-folder-watch.exe', 'compiler.json'),
      'worker': ('immich-folder-watch-worker.exe', 'build.json')}
MSI = Path('tools/rust-qa/prototype/msi')


@dataclass(frozen=True)
class Product:
    revision: str
    tree: str
    parent: str
    count: int
    kit: str
    manifest: str
    receipt: str
    companion: str
    installer: dict

    @property
    def version(self):
        return f'0.2.{self.count}'

    @property
    def linked(self):
        return {'prototype.msi': self.installer['new.msi'], 'companion.zip': self.companion}

    @property
    def portable(self):
        return programs.PACKAGES[self.revision][0]

    @property
    def images(self):
        return programs.PACKAGES[self.revision][1]


PRODUCTS = {
    '2858': Product(
        revision=programs.RUST_MSI,
        tree='d80947f38fdab5646c23bad31a9dffe84be5cb60',
        parent='9d5307ff30c069ddf5ecfc61812fec6d7e9ad2ba',
        count=2858,
        kit='dfa25d8d2ed6744c0386c75461ed4d1421f8f79cf325d67ae154b1c638461903',
        manifest='75e97227a18ef1da94dc07f261139d9a045a64c5d682b8157b7303a2638fa0ad',
        receipt='1bd3a0de7d2fb6cff7d0b97f41502da3767fe3bb9889c03ce13de5fe3f88d4d1',
        companion='933655228461fe5187b99eecfb0a9603eb1cfea7c16b09daf97e887116890e5f',
        installer=installers.RUST_2858),
    '2862': Product(
        revision=programs.RUST_2862,
        tree='356a4e32589f8d3117868024bf935fcfd04e6ce1',
        parent='9472ee3623f44cf385ba5033c9f911fd4e1a2359',
        count=2862,
        kit='56a96a30d03c2569f8b48e85bc80b5850a2576339537dea39e26668f939657a1',
        manifest='a07f57d6c270b5ed89d4b743ded217f37b524a65713d6b76547da2ee5da18841',
        receipt='83648c4ae27e27c8551fc8d6af5a7a55b1cca8d5ab543e449142b04088b15772',
        companion='8f0bb1922b14799bf941fa95f30d33de414ae7f88718197a132a5d60bd358d97',
        installer=installers.RUST_2862),
    '2930': Product(
        revision=programs.RUST_2930,
        tree='8e41ae1ff1ea16717f74ccab73cbed91a27779b2',
        parent='2af0792066fa7f18e2946ed6884b9c20a639dc40',
        count=2930,
        kit='8a95bf88634e57b6c673240d9ff1d8ad66e7e514cbf5349d7c5fb0ed9df69114',
        manifest='c8603ba753637613d717dfaf5e6a825611e481c80da923dc50273eca80e5a0ed',
        receipt='c3deb5c9073d3a8ec6f85ecfd2812c436dd5bd5e1c563f6805474e732c8f55dd',
        companion='0ac0771d35969c193bcf2bec3ee14ecc562e924f377e8fc5d0d8df3cea871136',
        installer=installers.RUST_2930),
}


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


def history(product, root, *, shallow):
    """Only the authenticated full history can supply the private product version."""
    require(git(root, 'rev-parse', '--is-shallow-repository') == ('true' if shallow else 'false'),
            'Expected the one-commit replay' if shallow else 'Supply the full product history')
    require(git(root, 'rev-parse', 'HEAD', 'HEAD^{tree}').splitlines() == [product.revision, product.tree],
            'Different product commit or tree')
    count = int(git(root, 'rev-list', '--first-parent', '--count', 'HEAD'))
    require(count == (1 if shallow else product.count), 'Different first-parent count')
    if not shallow:
        require(git(root, 'rev-parse', 'HEAD^1') == product.parent, 'Different predecessor')
    require(not git(root, 'status', '--porcelain', '--untracked-files=all'), 'Modified product checkout')
    return count


def original(product, full, work, kit):
    count = history(product, full, shallow=False)
    pin(work / 'windows-x64-sources.tar', product.kit)
    pin(kit / 'kit.json', product.manifest)
    manifest = replay.check_kit(kit)
    require(manifest['revision'] == product.revision and manifest['target'] == replay.GNULLVM
            and manifest['starterTarget'] == replay.TARGET, 'Different x64 source kit')
    pin(Path(replay.__file__), manifest['files']['replay.py'])
    for name in ('desktop', 'worker'):
        pin(work / (name + '.zip'), manifest['compilerArchives'][name])
    root = work / 'linked'
    for name, digest in product.linked.items():
        pin(root / name, digest)
    pin(root / 'build.json', product.installer['new-build.json'])
    build = replay.read(root / 'build.json')
    require(build['revision'] == product.revision and build['version'] == product.version
            and build['architecture'] == 'x64'
            and build['sha256'] == build['repeatedSha256'] == product.linked['prototype.msi']
            and build['companionSha256'] == product.companion, 'Different original installer identity')
    for name, digest in build['writerSources'].items():
        pin(full / name, digest)
    pin(work / 'writer/release/ifw-msi', build['writerSha256'])
    pin(Path(package.__file__), replay.digest(full / 'tools/rust-qa/prototype/package.py'))
    payload = work / 'payload'
    pin(payload / (PORTABLE + '.zip'), product.portable)
    pin(payload / 'windows-package.json', product.receipt)
    pin(kit / 'reference/portable-package.json', product.receipt)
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
    return dict(revision=product.revision, tree=product.tree, firstParentCount=count, version=product.version,
                originalArchives=manifest['compilerArchives'], kitSha256=product.kit, manifestSha256=product.manifest,
                originalWriterSha256=build['writerSha256'], originalBuildSha256=product.installer['new-build.json'],
                installerSha256=product.linked['prototype.msi'], companionSha256=product.companion,
                replayVerified=False, nativeTested=False, distributionApproved=False)


def checked_replay(product, kit, work):
    """Check fresh receipts separately from the native-compatible metadata inside the ZIP."""
    count = history(product, work / 'project', shallow=True)
    records = kit / 'reference'
    sources = replay.read(work / 'sources.json')
    require(sources['revision'] == product.revision and sources['target'] == replay.GNULLVM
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
        pin(directory / image, product.images[image])
        pin(work / 'cross-build/target' / replay.GNULLVM / 'release' / image, product.images[image])
        comparison[role].update(freshReceiptSha256=replay.digest(directory / name),
                                originalReceiptSha256=replay.digest(records / (role + '.json')))
    return dict(shallowCommitCount=count, programs=comparison)


def assemble(product, kit, restored, helpers, destination):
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
    package.write_project_files(directory, product.revision, None)
    (directory / 'REVISION.txt').write_bytes((product.revision + '\n').encode())
    sums = ''.join(f'{replay.digest(p)}  {p.name}\n' for p in sorted(directory.iterdir()))
    (directory / 'SHA256SUMS').write_bytes(sums.encode())
    payload = destination / 'payload'
    payload.mkdir()
    archive = payload / (PORTABLE + '.zip')
    package.write_windows_zip(directory, archive)
    pin(archive, product.portable)
    shutil.copyfile(source / 'portable-package.json', payload / 'windows-package.json')
    for folder in ('process-guard', 'message-resource'):
        shutil.copytree(helpers / folder, payload / folder)
    return payload


def compare_build(original_build, new_build, writer_sha256):
    # Different host Cargo paths can change the writer ELF. No MSI input
    # or readback field may be normalized to compensate for that difference.
    require(new_build == dict(original_build, writerSha256=writer_sha256), 'Changed build or readback fields')


def rebuild(product, args, report):
    full, output = args.full, args.output.resolve()
    require(not args.output.is_symlink() and not output.exists()
            and all(not output.is_relative_to(path.resolve())
                    for path in [args.full, args.original, args.kit, args.replay]), 'Choose a new separate output')
    pin(args.writer, args.writer_sha256)
    require(not args.writer.resolve().is_relative_to(args.original.resolve())
            and not args.writer.samefile(args.original / 'writer/release/ifw-msi'), 'Use a separate writer')
    report.update(checked_replay(product, args.kit, args.replay))
    output.mkdir(mode=0o700)
    helpers = output / 'helpers'
    command = [sys.executable, '-IB', full.resolve() / MSI / 'linux_support.py', 'x64', product.revision, helpers]
    result = subprocess.check_output(command, cwd=full, env=environment())
    original_build = replay.read(args.original / 'linked/build.json')
    require(json.loads(result) == original_build['linuxSupport'], 'Different rebuilt Linux support')
    (output / 'linux-support.json').write_bytes(result)
    # The observer can itself be shallow. Read the guide and license at
    # the selected revision from the full product history already checked above.
    previous = package.ROOT
    try:
        package.ROOT = full.resolve()
        payload = assemble(product, args.kit, args.replay, helpers, output)
    finally:
        package.ROOT = previous
    linked = output / 'linked'
    driver = [sys.executable, '-IB', full.resolve() / MSI / 'linux.py', 'x64', product.revision,
              payload, args.writer.resolve(), linked]
    for extra in ([], ['--verify']):
        subprocess.run(driver + extra, cwd=full, env=environment(), stdout=sys.stderr, check=True)
    pin(args.writer, args.writer_sha256)
    for name, digest in product.linked.items():
        pin(linked / name, digest)
    compare_build(original_build, replay.read(linked / 'build.json'), args.writer_sha256)
    report.update(replayVerified=True, rebuiltWriterSha256=args.writer_sha256,
                  rebuiltBuildSha256=replay.digest(linked / 'build.json'), portableSha256=product.portable,
                  noticesReused=True, originalCompilerReceiptsReused=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('full', 'original', 'kit'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--product', choices=PRODUCTS, default='2858',
                        help='Pinned first-parent count. Defaults to the original 0.2.2858 replay.')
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
    product = PRODUCTS[args.product]
    report = original(product, args.full, args.original, args.kit)
    if not args.preflight:
        rebuild(product, args, report)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
