"""Assemble the offline sources and build tools for a verified native Linux x64 package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
QA = HERE.parents[1]
ROOT = QA.parents[1]
sys.path.insert(0, str(QA / 'prototype'))
from flatpak.build import REF, portable
from flatpak.bundle_time import bundle_time
from ubuntu_build import BASE, PACKAGES
from input_set import CURRENT, NOTICE_DIR, registry_pins, stage
import kit_base64
import kit_fixtures
import projection
import zbus_removal
from rebuild import digest


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def pin(source, destination, expected):
    destination.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(source, destination)
    if digest(destination) != expected:
        raise ValueError(f'Original input differs: {source.name}')


def git_objects(root, revision):
    # This commit and its trees/blobs suffice to reconstruct it without other
    # branches, parent history, Git configuration, hooks or working-tree files.
    tree = git('rev-parse', revision + '^{tree}').strip()
    objects = set(git('ls-tree', '-r', '-t', '--format=%(objectname)', revision).splitlines())
    objects.update((revision.encode(), tree))
    with (root / 'project.pack').open('xb') as pack:
        subprocess.run(['git', 'pack-objects', '--stdout', '--threads=1', '--window=10',
                        '--depth=50', '--compression=6', '--no-reuse-delta', '--no-reuse-object'],
                       cwd=ROOT, input=b'\n'.join(sorted(objects)) + b'\n', stdout=pack, check=True)


def toolchain(inputs, revision):
    cache = ROOT / 'artifacts/rust'
    entry = json.loads(git('show', revision + ':rust/toolchain-inputs.json'))['targets']['x86_64-unknown-linux-gnu']['rust']
    name = entry['url'].rsplit('/', 1)[1]
    pin(cache / 'toolchain-inputs' / name, inputs / name, entry['sha256'])
    native = Path('artifacts/rust/gui-noble-native')
    package_dir = native / 'root/var/cache/apt/compiler'
    packages = {p.name: digest(p) for p in (ROOT / package_dir).glob('*.deb')}
    if (len(packages) != 108 or hashlib.sha256(json.dumps(packages, sort_keys=True,
            separators=(',', ':')).encode()).hexdigest() != PACKAGES):
        raise ValueError('The Ubuntu compiler packages differ from the qualified set')
    base = native / 'ubuntu-base-24.04.5-amd64.tar.gz'
    pin(ROOT / base, inputs / base, BASE)
    for file, sha in packages.items():
        pin(ROOT / package_dir / file, inputs / package_dir / file, sha)
    return name


def archive(root, tar_path):
    with tarfile.open(tar_path, 'x:') as out:
        for path in sorted(root.rglob('*')):
            if path.is_dir() and not path.is_symlink():
                continue
            if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
                raise ValueError(f'Expected an original regular file: {path}')
            entry = tarfile.TarInfo(path.relative_to(root).as_posix())
            entry.size = path.stat().st_size
            entry.mode = 0o644
            with path.open('rb') as data:
                out.addfile(entry, data)


def prepare_notice_sources(project, sources):
    """Recreate the reviewed trees in the detached checkout from staged originals."""
    shutil.copytree(sources / 'artifacts', project / 'artifacts')
    if not (project / 'tools/rust-qa/prototype/portable_sbom.py').is_file():
        # Older packagers only compare and copy the original notices ZIP.
        return
    subprocess.run([sys.executable, '-IB', '-c', """
import sys
sys.path.insert(0, 'tools/rust-qa')
from realtime import hyper_util_source
from gui import source_profile
from gui.startup import vendor

hyper_util_source.reconstruct(hyper_util_source.ARCHIVE, hyper_util_source.SOURCE)
source_profile.prepare(fetch=False)
vendor.compiler_directory(source_profile.ROOT / 'artifacts/rust/assessment-cache/registry')
"""], cwd=project, check=True)


def verify_standard_package(files, expected_sha, work, sources, bundle=None):
    # The replay uses the ordinary package.py invocation, with the binary revision's guide
    # and its default notice format. Check this before publishing a source kit for it.
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        inputs = Path(temporary)
        revision = json.loads(files['compiler.json'])['revision']
        project = inputs / 'project'
        subprocess.run(['git', 'init', '--quiet', '--template=', project], check=True)
        objects = git('rev-parse', '--path-format=absolute', '--git-path', 'objects')
        (project / '.git/objects/info/alternates').write_bytes(objects)
        subprocess.run(['git', 'checkout', '--quiet', '--detach', revision], cwd=project, check=True)
        prepare_notice_sources(project, sources)
        current = project / CURRENT
        notices = current if current.is_file() else project / NOTICE_DIR / 'linux-x64.zip'
        desktop = inputs / 'immich-folder-watch'
        worker = inputs / 'immich-folder-watch-worker'
        compiler = inputs / 'compiler.json'
        for path in (desktop, worker, compiler):
            path.write_bytes(files[path.name])
        output = inputs / 'packed'
        subprocess.run([sys.executable, '-B', project / 'tools/rust-qa/prototype/package.py', 'linux-x64',
                        '--desktop', desktop, '--worker', worker, '--linux-build', compiler,
                        '--notices', notices, '--output', output],
                       cwd=project, check=True, stdout=subprocess.DEVNULL)
        archive = output / 'immich-folder-watch-linux-x64.tar.gz'
        if digest(archive) != expected_sha:
            raise ValueError('This kit requires the standard portable package produced with the binary '
                             'revision’s guide and default notices. The supplied archive differs.')
        if bundle:
            stage = inputs / 'flatpak'
            subprocess.run([sys.executable, '-B', project / 'tools/rust-qa/prototype/flatpak/build.py',
                            '--archive', archive, '--sha256', expected_sha, '--revision', revision,
                            '--output', stage, *(['--notices', current] if current.is_file() else [])], cwd=project, check=True, stdout=subprocess.DEVNULL)
            package = stage / 'immich-folder-watch.flatpak'
            bundle_time(package, REF, expected_commit=bundle['commit'], timestamp=bundle['timestamp'])
            if digest(package) != bundle['sha256']:
                raise ValueError('The supplied Flatpak differs from the package produced by the selected revision')


def flatpak_input(package, checksum):
    if not re.fullmatch(r'[a-f0-9]{64}', checksum) or digest(package) != checksum:
        raise ValueError('Flatpak bundle differs from its supplied SHA-256')
    commit, timestamp = bundle_time(package, REF)
    return dict(sha256=checksum, ref=REF, commit=commit, timestamp=timestamp)


def verify_projection(manifest):
    # Cargo.lock is intentionally identical on both sides of this source change.
    if git('ls-tree', '--name-only', manifest['revision'], '--', 'tools/rust-qa/kit-sources.json'):
        filtered = bool(git('ls-tree', '--name-only', manifest['revision'], '--', kit_base64.MARKER))
        fixtures = bool(git('ls-tree', '--name-only', manifest['revision'], '--', kit_fixtures.MARKER))
        projection.verify(manifest, filtered_base64=filtered, filtered_fixtures=fixtures)
    elif 'projectedArchives' in manifest['inputs']:
        raise ValueError('Unexpected projection in a historical source kit')


def create(args):
    revision = git('rev-parse', '--verify', '--end-of-options', args.revision + '^{commit}').decode().strip()
    if not re.fullmatch(r'[a-f0-9]{64}', args.sha256):
        raise ValueError('Supply the independently recorded SHA-256 of the portable archive')
    _, locks = registry_pins(revision)
    if zbus_removal.reduced(locks):
        inventory = args.notices or ROOT / CURRENT
        files = portable(args.linux_package, args.sha256, revision, inventory)
    else:
        if args.notices is not None:
            raise ValueError('Historical kits use the qualified original notices')
        inventory = None
        files = portable(args.linux_package, args.sha256, revision)
    compiler = json.loads(files['compiler.json'])
    if compiler['userspace'].get('baseSha256') != BASE or not compiler.get('compilerUnits'):
        raise ValueError('Expected the Ubuntu-built package with both per-program compiler receipts')
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        work = Path(tmp)
        bundle = flatpak_input(Path(args.flatpak[0]), args.flatpak[1]) if args.flatpak else None
        kit = work / 'kit'
        kit.mkdir()
        sources = kit / 'inputs'
        sources.mkdir()
        info = stage(revision, sources, inventory=inventory)
        verify_standard_package(files, args.sha256, work, sources, bundle)
        tool = toolchain(sources, revision)
        git_objects(kit, revision)
        for name in ('README.md', 'rebuild.py', 'relink.py'):
            shutil.copyfile(HERE / name, kit / name)
        if bundle:
            shutil.copyfile(HERE.parent / 'flatpak/bundle_time.py', kit / 'bundle_time.py')
        expected = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
        manifest = dict(revision=revision, target=compiler['target'], sourceArchiveSha256=compiler['gitArchiveSha256'],
                        toolchainArchive=tool, linuxArchiveSha256=args.sha256, packageMembers=expected,
                        inputs=info, files={p.relative_to(kit).as_posix(): digest(p)
                                           for p in sorted(kit.rglob('*')) if p.is_file()})
        verify_projection(manifest)
        if bundle:
            manifest['flatpak'] = bundle
        (kit / 'kit.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
        output = work / 'kit.tar'
        archive(kit, output)
        checksum = digest(output)
        try:
            os.link(output, args.output)
        except FileExistsError:
            if args.output.is_symlink() or not args.output.is_file() or digest(args.output) != checksum:
                raise ValueError(f'A different file is already present at {args.output}')
        print(args.output, checksum, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--linux-package', required=True, type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--notices', type=Path, help='regenerated inventory.json (defaults to runs/candidate)')
    parser.add_argument('--flatpak', nargs=2, metavar=('BUNDLE', 'SHA256'),
                        help='also reconstruct this tested, unsigned Linux x64 Flatpak')
    parser.add_argument('--output', required=True, type=Path, help='new uncompressed tar archive')
    create(parser.parse_args())
