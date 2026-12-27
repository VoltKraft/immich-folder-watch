"""Recreate the removed 9b4e8e5 intermediates in scratch from the pinned worker link."""
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

import linked_objects as objects


def rebuild_archives(rlib, groups, target):
    # Rust appends the native archives in build-script order. Keep ring's
    # unreferenced test object separate even though LLD never extracted it.
    members = subprocess.check_output(['ar', 't', rlib], text=True).splitlines()
    native = [m for m in members if m.endswith('.o') and not m.endswith('.rcgu.o')]
    objects.check(len(native) == len(set(native)) == sum(g['archiveMemberCount'] for g in groups),
                  'Unexpected native members in worker Rlib')
    for group in groups:
        count = group['archiveMemberCount']
        names, native = native[:count], native[count:]
        path = target / group['path']
        objects.check(path.resolve().is_relative_to(target), 'Unexpected native archive path')
        path.parent.mkdir(parents=True, exist_ok=True)
        for name in names:
            objects.check(re.fullmatch(r'[0-9a-f]{16}-[\w.-]+\.o', name), 'Unexpected native object name')
            with path.with_name(name).open('xb') as loose:
                subprocess.run(['ar', 'p', rlib, name], stdout=loose, check=True)
        subprocess.run(['ar', 'crsD', path.name, *names], cwd=path.parent, check=True)
        objects.verified(path, group['sha256'])


def verify(control, artifacts, archive_sha256, index_sha256):
    original = control / 'build'
    evidence = control / 'final-native-link'
    folder = evidence / objects.WORKER
    summary = objects.record(evidence / 'object-index.json', index_sha256)
    capture = objects.record(evidence / 'result.json', summary['captureSha256'])
    worker = capture['programs'][objects.WORKER]
    index = objects.record(folder / 'object-index.json', summary['programs'][objects.WORKER]['objectIndexSha256'])
    link = objects.verified(folder / 'final-link.tar', worker['outputs']['final-link.tar'])
    compiler = objects.record(original / 'linux-x64/compiler.json', capture['compilerReceiptSha256'])
    workspace = Path('workspace-sources') / compiler['sources']['workerRegistry']
    with tempfile.TemporaryDirectory(dir='/tmp', prefix='ifw-link-control-') as name:
        build = Path(name)
        target = build / 'cargo-target/worker'
        root = build / 'project/artifacts/rust'
        cache = Path('assessment-cache/registry/cache/ifw-originals')
        for relative in (Path('linux-x64') / (objects.ARCHIVE + '.tar.gz'), Path('project/rust/Cargo.lock'),
                         Path('project/artifacts/rust') / workspace / 'source-manifest.json',
                         Path('cargo-target/worker') / objects.TARGET / 'release' / objects.WORKER):
            (build / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / relative, build / relative)
        (root / cache).mkdir(parents=True)
        with tarfile.open(link, 'r:') as archive:
            for package in objects.PACKAGES:
                groups = [g for g in index['nativeBuildScripts']
                          if g['packageId'].startswith(f'{objects.REGISTRY}#{package}@')]
                package_id = objects.unique({g['packageId'] for g in groups}, 'native package')
                crate = package + '-' + package_id.rsplit('@', 1)[1]
                vendor = workspace / 'vendor' / crate
                shutil.copytree(artifacts / vendor, root / vendor)
                source = artifacts / 'cargo-home/registry/cache/ifw-originals' / (crate + '.crate')
                shutil.copyfile(source, root / cache / source.name)
                key, info = objects.unique(((k, v) for k, v in index['inputs'].items()
                                            if v.get('packageId') == package_id and k.endswith('.rlib')), 'worker Rlib')
                relative = Path(key).relative_to('build')
                objects.check('..' not in relative.parts, 'Outside the worker target')
                member = objects.unique((m for m in archive if m.name == 'final-link/' + key), 'link input')
                objects.check(member.isfile(), 'Expected a regular Rlib')
                rlib = target / relative
                rlib.parent.mkdir(parents=True, exist_ok=True)
                rlib.write_bytes(archive.extractfile(member).read())
                rebuild_archives(objects.verified(rlib, info['sha256']), groups, target)
        # The original verifier rechecks the crate files, compiler, package,
        # native archives, DWARF units and linked text against their own pins.
        return objects.verify(build, evidence, archive_sha256, index_sha256)
