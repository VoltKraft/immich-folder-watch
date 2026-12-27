"""Restore Windows x64 sources and replay builds on their respective compilation hosts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile

KIT = Path(__file__).resolve().parent
TARGET = 'x86_64-pc-windows-msvc'
GNULLVM = 'x86_64-pc-windows-gnullvm'
HOST = 'x86_64-unknown-linux-gnu'


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def unpack(archive, destination):
    destination.mkdir(parents=True, exist_ok=False)
    with tarfile.open(archive, 'r:') as source:
        for member in source:
            if not member.isfile():
                raise ValueError(f'Unexpected vendor entry {member.name}')
            source.extract(member, destination, filter='data')


def check_kit(kit):
    manifest = read(kit / 'kit.json')
    actual = set()
    for path in kit.rglob('*'):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f'Unexpected file type in the source kit: {path.name}')
        if path.is_file() and path != kit / 'kit.json':
            name = path.relative_to(kit).as_posix()
            if manifest['files'].get(name) != digest(path):
                raise ValueError(f'File differs from the source kit manifest: {name}')
            actual.add(name)
    if actual != set(manifest['files']) or manifest['target'] not in (TARGET, GNULLVM):
        raise ValueError('Missing source file or unexpected target')
    # The outer archive authenticates kit.json. Also reject a mixed recipe
    # before restoring the project or running any of its helpers.
    if manifest['target'] == GNULLVM:
        if manifest.get('starterTarget') != TARGET:
            raise ValueError('Different native starter target')
        records = kit / 'reference'
        for role, expected in [('desktop', GNULLVM), ('worker', GNULLVM), ('starter', TARGET)]:
            row = read(records / (role + '.json'))
            if row['revision'] != manifest['revision'] or row['target'] != expected:
                raise ValueError('Unexpected compiler target or revision for ' + role)
        if read(records / 'worker-sources.json')['target'] != HOST:
            raise ValueError('Different workspace projection host')
    elif 'starterTarget' in manifest or any(
            name in actual and read(kit / name)['target'] != TARGET
            for name in ('reference/desktop.json', 'reference/worker.json', 'reference/starter.json')):
        raise ValueError('Unexpected GNU LLVM application in a native kit')
    return manifest


def restore(kit, work, manifest):
    revision = manifest['revision']
    repo = work / 'project'
    subprocess.run(['git', 'init', '--quiet', '--template=', str(repo)], check=True)
    (repo / '.git/shallow').write_text(revision + '\n', encoding='ascii', newline='\n')
    with (kit / 'project.pack').open('rb') as pack:
        subprocess.run(['git', 'index-pack', '--stdin'], cwd=repo, stdin=pack, check=True)
    subprocess.run(['git', '-c', 'core.autocrlf=false', '-c', 'core.longpaths=true', 'checkout',
                    '--quiet', '--detach', revision], cwd=repo, check=True)
    for name, sha in manifest['inputs']['locks'].items():
        if digest(repo / name) != sha:
            raise ValueError(f'Wrong lockfile in restored commit: {name}')
    projection = repo / 'tools/rust-qa/prototype/offline/projection.py'
    if projection.is_file():
        runpy.run_path(str(projection))['verify'](manifest)
    elif 'projectedArchives' in manifest['inputs']:
        raise ValueError('Unexpected projection in a historical source kit')
    cache = repo / 'artifacts/rust'
    shutil.copytree(kit / 'inputs/artifacts', repo / 'artifacts')
    return repo, cache


def prepare(kit, work, manifest):
    repo, cache = restore(kit, work, manifest)
    qa = repo / 'tools/rust-qa'
    sys.path.insert(0, str(qa))
    from gui import source_profile
    from gui.startup import vendor

    records = kit / 'reference'
    desktop = read(records / 'desktop.json')
    source = read(records / 'worker-sources.json')
    for prefix, root in [('sourceSha256', 'rust/desktop'), ('sharedTraySha256', 'rust/desktop-tray')]:
        for name, expected in desktop[prefix].items():
            if digest(repo / root / name) != expected:
                raise ValueError(f'Changed first-party input: {root}/{name}')
    if digest(repo / 'rust/apps/windows-portable-start/main.rs') != read(records / 'starter.json')['sourceSha256']:
        raise ValueError('Starter source differs from the native compiler receipt')

    receipt = records / 'desktop-vendor.json'
    if (digest(receipt) != desktop['registryReceiptSha256']
            or desktop['registryReceiptSha256'] != vendor.GUI_LOCK_RECEIPTS[digest(qa / 'gui/Cargo.lock')]):
        raise ValueError('Unexpected desktop vendor projection')
    target = manifest['target']
    registry = work / 'registry'
    if target == GNULLVM:
        registry = cache / 'gui-registry' / desktop['registryReceiptSha256'] / 'registry'
    gui_src = registry / 'src/reviewed'
    unpack(kit / 'desktop-vendor.tar', gui_src)
    if target == GNULLVM:
        shutil.copyfile(receipt, registry.parent / 'registry-sources.json')
    original = repo / manifest['inputs']['registry']
    gui_archives = registry / 'cache/reviewed'
    gui_archives.mkdir(parents=True)
    selected = vendor.locked(qa / 'gui')
    for name, version in selected:
        filename = f'{name}-{version}.crate'
        shutil.copyfile(original / filename, gui_archives / filename)
    if {p.name for p in gui_src.iterdir()} != set(read(receipt)):
        raise ValueError('Unexpected desktop compiler directory')
    vendor.verify_sources(gui_src, selected, read(receipt))
    source_profile.prepare(fetch=False, registry=cache / 'assessment-cache/registry')
    source_profile.validate()

    if digest(records / 'worker-vendor.json') != source['filteredSourceManifestSha256']:
        raise ValueError('Unexpected worker vendor projection')
    worker_vendor = cache / 'workspace-sources' / source['filteredSourceManifestSha256']
    unpack(kit / 'worker-vendor.tar', worker_vendor / 'vendor')
    shutil.copyfile(records / 'worker-vendor.json', worker_vendor / 'source-manifest.json')
    home = work / 'worker-cargo'
    home.mkdir()
    env = {**os.environ, 'CARGO_HOME': str(home), 'CARGO_NET_OFFLINE': 'true',
           'CARGO_TARGET_DIR': str(work / 'worker-target'), 'PYTHONDONTWRITEBYTECODE': '1'}
    actual = work / 'worker-sources.json'
    # workspace_sources authenticates the common vendor projection. The
    # actual Windows units come from the separate application receipts.
    projection = HOST if target == GNULLVM else TARGET
    subprocess.run([sys.executable, '-B', qa / 'workspace_sources.py', projection, '--archive-home',
                    cache / 'assessment-cache', '--output', actual], cwd=repo, env=env,
                   stdout=subprocess.DEVNULL, check=True)
    if actual.read_bytes() != (records / 'worker-sources.json').read_bytes():
        raise ValueError('Workspace projection differs from the worker compiler receipt')

    if target == GNULLVM:
        subprocess.run(['cargo', 'metadata', '--frozen', '--filter-platform', target, '--format-version', '1',
                        '--features', 'ifw-http/realtime'], cwd=repo / 'rust', env=env,
                       stdout=subprocess.DEVNULL, check=True)

    desktop_home = work / 'desktop-cargo'
    desktop_home.mkdir()
    vendor.configure_cargo_home(desktop_home, gui_src)
    gui_env = {**env, 'CARGO_HOME': str(desktop_home), 'CARGO_TARGET_DIR': str(work / 'desktop-target')}
    subprocess.run(['cargo', 'metadata', '--frozen', '--filter-platform', target, '--format-version', '1',
                    '--manifest-path', repo / 'rust/desktop/Cargo.toml'], cwd=repo, env=gui_env,
                   stdout=subprocess.DEVNULL, check=True)
    sources = dict(revision=manifest['revision'], target=target, workerSourcesSha256=digest(actual),
                   desktopVendorSha256=digest(receipt), workerVendorSha256=digest(worker_vendor / 'source-manifest.json'),
                   desktopCrates=len(selected), workerCrates=len(source['verifiedSourceFiles']),
                   desktopFiles=sum(row['files'] for row in read(receipt).values()),
                   desktopSourceFiles=len(desktop['sourceSha256']), sharedTrayFiles=len(desktop['sharedTraySha256']),
                   starterSourceSha256=read(records / 'starter.json')['sourceSha256'],
                   originals=manifest['inputs']['registryArchives'], compiled=False)
    if target == GNULLVM:
        sources.update(starterTarget=TARGET, workspaceProjection=projection)
    if 'projectedArchives' in manifest['inputs']:
        sources['projectedArchives'] = manifest['inputs']['projectedArchives']
        sources['originals'] -= len(sources['projectedArchives'])
    return repo, env, gui_env, sources


def check_toolset(reference, observed, libraries):
    # The two PE fields are measured after linking by the original build.
    expected = {key: value for key, value in reference['codegen'].items()
                if key not in ('coffTimestamp', 'debugDirectoryBytes')}
    if 'generatedImportSha256' in reference:
        from prototype import build_windows_launcher as starter
        starter.verify_named(reference, 'x64')
        if (observed != expected or observed['linkerSha256'] != reference['linkerSha256']
                or observed['rustc'] != reference['rustc']):
            raise ValueError('Different named starter compiler')
        return
    if (observed != expected or observed['linkerSha256'] != reference['linkerSha256']
            or observed['windowsSdk'] != reference['windowsSdk'] or observed['rustc'] != reference['rustc']):
        raise ValueError('Native Windows compiler, SDK or linker differs from the original build')
    if any(digest(libraries / n) != h for n, h in reference['sdkImportLibrarySha256'].items()):
        raise ValueError('Windows SDK import libraries differ from the original starter build')


def native(root, work, env, gui_env, sources):
    if os.name != 'nt':
        raise ValueError('Use the native Windows x64 compiler recorded in reference/starter.json')
    from gui.prototype_build import compile_desktop
    from prototype import windows_codegen

    records = KIT / 'reference'
    reference = read(records / 'starter.json')
    named = 'generatedImportSha256' in reference
    _, observed, _, _ = windows_codegen.release(env, support=True) if named else windows_codegen.release(env)
    libraries = None if named else Path(os.environ['WindowsSdkDir']) / 'Lib' / observed['windowsSdk'] / 'um/x64'
    check_toolset(reference, observed, libraries)
    qa = root / 'tools/rust-qa'
    output = work / 'programs'
    output.mkdir()
    subprocess.run([sys.executable, '-B', qa / 'prototype/build_windows_launcher.py', output], cwd=root, env=env, check=True)
    if sources['target'] == TARGET:
        subprocess.run([sys.executable, '-B', qa / 'prototype/portable_units.py', '--windows-worker', output,
                        '--revision', sources['revision']], cwd=root / 'rust', env=env, check=True)
        compile_desktop(root / 'rust/desktop', 'immich-folder-watch.exe', TARGET, gui_env, output,
                        sources['desktopVendorSha256'], sources['revision'])
    comparison = {}
    for program, receipt, image, image_field in [
        ('desktop', 'compiler.json', 'immich-folder-watch.exe', 'executableSha256'),
        ('worker', 'build.json', 'immich-folder-watch-worker.exe', 'sha256'),
        ('starter', 'launcher-compiler.json', 'Start-Immich-Folder-Watch.exe', 'sha256'),
    ]:
        if sources['target'] == GNULLVM and program != 'starter':
            continue
        fresh, expected = read(output / receipt), read(records / (program + '.json'))
        if fresh.keys() != expected.keys() or any(fresh[k] != expected[k] for k in expected if k != image_field):
            raise ValueError(f'{program} compiler inputs or observed Cargo units differ')
        actual = digest(output / image)
        if actual != fresh[image_field]:
            raise ValueError(f'{program} image differs from its compiler receipt')
        comparison[program] = dict(expected=expected[image_field], actual=actual,
                                   identical=actual == expected[image_field])
    return comparison


def comparable_receipt(receipt):
    """Compare link topology and fixed toolchain inputs despite path-dependent archive metadata."""
    link = receipt['gnullvm']
    # Rust libraries can contain work paths. Some embedded native objects
    # carry DWARF paths even though the final image has no debug directory.
    inputs = {name: None if name.endswith(('.rlib', '.rcgu.o')) else sha
              for name, sha in link['inputs'].items()}
    objects = [dict(row, objectSha256=None) if (row['library'] or '').endswith('.rlib') else row
               for row in link['objects']]
    # A loose object can move in the list when its absolute build path changes.
    objects.sort(key=lambda row: (row['object'], row['library'] or ''))
    return dict(receipt, gnullvm=dict(link, inputs=inputs, objects=objects))


def compare_cross(records, output):
    """Require both original GNU LLVM images, independent of the native starter build."""
    comparison = {}
    for program, receipt, image, key in [
        ('desktop', 'compiler.json', 'immich-folder-watch.exe', 'executableSha256'),
        ('worker', 'build.json', 'immich-folder-watch-worker.exe', 'sha256'),
    ]:
        directory = output / ('prototype-' + program)
        reference = read(records / (program + '.json'))
        fresh = read(directory / receipt)
        actual = digest(directory / image)
        if (reference['target'] != GNULLVM or actual != fresh[key]
                or actual != fresh['gnullvm']['replaySha256'] or actual != reference[key]):
            raise ValueError(f'{program} differs from the original Windows executable or its replay')
        if comparable_receipt(fresh) != comparable_receipt(reference):
            raise ValueError(f'{program} compiler receipts differ beyond path-dependent inputs')
        comparison[program] = dict(expected=reference[key], actual=actual, identical=True,
                                   identicalReceipt=fresh == reference)
    return comparison


def cross(root, work, sources, inputs):
    if sources['target'] != GNULLVM or not sys.platform.startswith('linux'):
        raise ValueError('Replay the GNU LLVM application pair on Linux x64')
    output = work / 'programs'
    build = work / 'cross-build'
    build.mkdir()
    (output / 'prototype-worker').mkdir(parents=True)
    shutil.copyfile(work / 'worker-sources.json', output / 'prototype-worker/sources.json')
    subprocess.run([sys.executable, '-IB', root / 'tools/rust-qa/prototype/gnullvm.py',
                    'build', 'x64', sources['revision'], inputs.resolve(), build, output],
                   cwd=root, env={**os.environ, 'CARGO_NET_OFFLINE': 'true'}, check=True)
    return compare_cross(KIT / 'reference', output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True, help='fresh directory outside the source kit')
    build = parser.add_mutually_exclusive_group()
    build.add_argument('--compile', action='store_true',
                       help='build the native Windows starter and any historical MSVC applications')
    build.add_argument('--cross-inputs', type=Path,
                       help='build the GNU LLVM application pair on Linux from the given toolchain archives')
    args = parser.parse_args()
    work = args.work.resolve()
    if work.is_relative_to(KIT):
        parser.error('Choose a workspace outside the source kit')
    manifest = check_kit(KIT)
    work.mkdir(parents=True, exist_ok=False)
    root, env, gui_env, sources = prepare(KIT, work, manifest)
    (work / 'sources.json').write_text(json.dumps(sources, indent=2) + '\n', encoding='utf-8')
    if args.compile or args.cross_inputs:
        comparison = (native(root, work, env, gui_env, sources) if args.compile
                      else cross(root, work, sources, args.cross_inputs))
        (work / 'pe-comparison.json').write_text(json.dumps(comparison, indent=2) + '\n', encoding='utf-8')
        if not all(row['identical'] for row in comparison.values()):
            raise SystemExit('The PE hashes differ. See pe-comparison.json.')
    print(work / 'sources.json')


if __name__ == '__main__':
    main()
