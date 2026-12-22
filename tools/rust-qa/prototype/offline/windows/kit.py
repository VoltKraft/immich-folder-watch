"""Assemble the sources of the authenticated portable Windows x64 package."""
import argparse
import hashlib
import json
import os
import runpy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2]))
from prototype.offline.kit import archive, git_objects, verify_projection
from input_set import ROOT, git_blob, stage
import kit_fixtures
import zbus_removal
from package import application_target
from replay import GNULLVM, HOST, TARGET, digest, read

HISTORICAL = 'cb1668f976fc7ac9593d7769a20c7487e1959be0'
REPRODUCIBLE = '6dc70469977e364a35faf196b97430897ff9f048'
WATCH_TREE = '589014bd62d2fed1c67958b826e7429aeced0bf1'
CONTENT_DECODERS = '170eb55a178f121aa570d42730b572cfc4bf9093'
CLEANUP_ACCESS = 'e9113400d4e150fac369a431801442f0998f385a'
RECIPE_COMMITS = {
    HISTORICAL: 'fee1a9b7084d212a3e58f9e272da2aa5cf855766',
    REPRODUCIBLE: 'fa11ce32b72f5ac3832e1ebd013c995f776eb609',
    WATCH_TREE: 'aecc876c2b0f3bde5d3e9aa59a67ea61c1f4fadd',
    CONTENT_DECODERS: '1d5c6a06a9b838db43b45ae6b9a5faaf91fc7d1c',
    CLEANUP_ACCESS: '77ecfed4db9c03ae966ff332b6158906a86b3726',
}
PACKAGE_RECEIPTS = {
    REPRODUCIBLE: 'd0bc1c972efab8fd395c7c4810564ec3f1748e53cf08d632427a6890773a907a',
    WATCH_TREE: '844f61cf10935643b015247f5f705a44665268c18537da030edfa76270eb7008',
    CONTENT_DECODERS: '4f3164164d952f8c597d7bdb4e6c13c4adc195fe4d463f1989144a515a59e18d',
    CLEANUP_ACCESS: '76ce19e01a09a79a916dd342f1ebc250cf7baf75898e12759fd2ad3e5a57763b',
}
ARCHIVES = {
    HISTORICAL: {
        'package': '6cfcd9ba8dd71e60d6c673a736c1206ec13f7f04c54de3fd433e3945f5cacf60',
        'desktop': '6ac1c22a8dd1f4bbc2be4b6b1df8c3c2141323c9148b09a57cf2f1cc90f9a270',
        'worker': '26823a3e59b84fc3a5f83e81d34ea59f34020602479fa952e0748d2ce1c80207',
    },
    REPRODUCIBLE: {
        'package': '3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0',
        'desktop': '49fea34cc13fee64d04b01998a02a882868f35be184f2285c7502868444e5438',
        'worker': 'e5b4c6a7fed1cb7e80dca3a3816bddea3e9af1694ed2b53d2cfc698359a917cc',
    },
    WATCH_TREE: {
        'package': '2aae8a7b1de30c0b4a03389c8b4e2bb9022b8045b4a3af4c66dec699aae08bab',
        'desktop': '9cb5f32e28ffb8ad614270763fcf15911530e82314135d498b08b042b965359f',
        'worker': 'fb0de494f7a98a6aa4512765365706d9950164f4943414be8edf224d0a2c5649',
    },
    CONTENT_DECODERS: {
        'package': 'b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8',
        'desktop': 'b5f33c0ae781c2d34bd33248c63eb4dc3565b077c006a8b5f61c68bed0fe8481',
        'worker': '5faaebb4702a9beebd83b713f3bbf86efb0fe66e9c6edf9b0142fe59049a2538',
    },
    CLEANUP_ACCESS: {
        'package': '1726ade08d78cf0509643404b57b890d93d93e892278e0a2e2afbb2ff54ba47e',
        'desktop': '7d12cb3d7d984062685c08442e4fa84ac0e2ae1a919209786e47b27c47a2cdfe',
        'worker': 'e2969c63feb95bb1c2c2bd587ea83ea88c976557bc0e3e6dbe858a87b8449519',
    },
}
PROJECTED_WORKER_MANIFEST = '8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937'
PROJECTED_WORKER_TAR = 'e7f21ed6164a0a1d59cfa78f251ce838ed14a858a36bfbb92726ba850c270c43'
DESKTOP_VENDOR_TAR = 'abc6d4486579a692a2cbbefa05a8d3ae6eb79b001294eb25949793a483d89020'
WORKER_VENDOR_TARS = {
    **dict.fromkeys((HISTORICAL, REPRODUCIBLE, WATCH_TREE),
                    'beecc249dda4e78b1db8fbe084b703a1a36dbd52394b9ca5b37b123d0bd7c9f3'),
    **dict.fromkeys((CONTENT_DECODERS, CLEANUP_ACCESS),
                    '4ae43d7f64c8e3ccb0f098dd647f26348d7805e92d2cecd36048792eba82b594'),
}
PROGRAMS = {'desktop': 'immich-folder-watch.exe', 'worker': 'immich-folder-watch-worker.exe',
            'starter': 'Start-Immich-Folder-Watch.exe'}


def vendor_tars(inputs, gui_receipt, worker_manifest):
    projected = inputs.get('projectedArchives', {})
    if projected.keys() & kit_fixtures.REDUCED.keys() or gui_receipt == kit_fixtures.RECEIPT:
        if (not zbus_removal.reduced(inputs['locks']) or gui_receipt != kit_fixtures.RECEIPT
                or worker_manifest != PROJECTED_WORKER_MANIFEST
                or not kit_fixtures.REDUCED.items() <= projected.items()):
            raise ValueError('Mixed fixture and compiler vendor inputs')
        return kit_fixtures.VENDOR, PROJECTED_WORKER_TAR
    desktop = zbus_removal.vendor_tar(inputs['locks'], gui_receipt, DESKTOP_VENDOR_TAR)
    reduced = 'projectedArchives' in inputs
    if (reduced != (desktop == zbus_removal.PROJECTED_TAR)
            or reduced != (worker_manifest == PROJECTED_WORKER_MANIFEST)):
        raise ValueError('Mixed original and projected Windows compiler sources')
    if reduced:
        return desktop, PROJECTED_WORKER_TAR
    return desktop, WORKER_VENDOR_TARS.get(inputs['revision'], WORKER_VENDOR_TARS[CLEANUP_ACCESS])


def reference(directory, package, desktop, worker):
    package_hash = digest(package)
    revision = next((rev for rev, hashes in ARCHIVES.items() if hashes['package'] == package_hash), None)
    if revision is None:
        raise ValueError('The package archive differs from the qualified Windows builds')
    for name, path in [('desktop', desktop), ('worker', worker)]:
        if digest(path) != ARCHIVES[revision][name]:
            raise ValueError(f'The {name} archive differs from the original Windows build')
    return copy_receipts(directory, revision, package, desktop, worker)


def copy_receipts(directory, revision, package, desktop, worker, *, target=TARGET):
    """Match the selected image recipe to each packaged binary and its own compiler receipt."""
    if target != application_target('windows-x64', revision):
        raise ValueError('Unexpected Windows x64 compiler target')
    directory.mkdir()
    with zipfile.ZipFile(package) as portable, zipfile.ZipFile(desktop) as gui, zipfile.ZipFile(worker) as core:
        for name, origin, receipt in [('desktop', gui, 'compiler.json'), ('worker', core, 'build.json'),
                                      ('starter', core, 'launcher-compiler.json')]:
            exe = PROGRAMS[name]
            data = origin.read(exe)
            recorded = origin.read(receipt)
            facts = json.loads(recorded)
            prefix = 'immich-folder-watch-windows-x64/'
            expected = TARGET if name == 'starter' else target
            if (facts['revision'] != revision or facts['target'] != expected or
                    hashlib.sha256(data).hexdigest() != facts.get('executableSha256', facts.get('sha256')) or
                    data != portable.read(prefix + exe) or
                    recorded != portable.read(prefix + exe.removesuffix('.exe') + '-compiler.json')):
                raise ValueError(f'{name} does not match the binary and receipt in the tested ZIP')
            if expected == GNULLVM:
                from prototype import gnullvm
                if facts['compilerUnits']['binary'] != exe:
                    raise ValueError(f'Unexpected compiler binary for {name}')
                gnullvm.validate(facts, expected, data)
            (directory / (name + '.json')).write_bytes(recorded)
        sources = core.read('sources.json')
        if target == GNULLVM and json.loads(sources)['target'] != HOST:
            raise ValueError('Expected the Linux workspace source projection')
        (directory / 'worker-sources.json').write_bytes(sources)
        (directory / 'third-party-notices.zip').write_bytes(portable.read(prefix + 'third-party-notices.zip'))
    return revision


def verify_inventory(notices, record):
    inventory = record['inventory']
    if digest(notices) != record['entries']['third-party-notices.zip']:
        raise ValueError('The retained notices differ from the portable package receipt')
    with zipfile.ZipFile(notices) as included:
        spdx = included.read('portable.spdx.json')
    if hashlib.sha256(spdx).hexdigest() != inventory['sha256']:
        raise ValueError('The retained SPDX differs from the portable package receipt')
    expected = {name: record['entries'][name] for name in PROGRAMS.values()}
    described = {row['name']: item['checksumValue'] for row in json.loads(spdx)['packages']
                 for item in row.get('checksums', []) if item['algorithm'] == 'SHA256' and row['name'] in expected}
    if expected != inventory['boundPrograms'] or described != expected:
        raise ValueError('The retained SPDX does not identify all three packaged executables')


def package_record(src, dest, revision):
    data = src.read_bytes()
    if hashlib.sha256(data).hexdigest() != PACKAGE_RECEIPTS[revision]:
        raise ValueError('The portable package receipt differs from the qualified record')
    record = json.loads(data)
    archives = ARCHIVES[revision]
    if (record['revision'] != revision or record['packageSha256'] != archives['package']
            or record['repeatSha256'] != archives['package']
            or any(record['compilerInputs'][program]['digest'] != 'sha256:' + archives[program]
                   for program in ('desktop', 'worker'))):
        raise ValueError('The actual package or compiler archive differs from the package receipt')
    verify_inventory(dest.parent / 'third-party-notices.zip', record)
    dest.write_bytes(data)


def candidate_receipt(package, repeat, revision, archives, directory):
    """Check both ZIP assemblies and exercise the local VM's actual unpacker."""
    again = digest(repeat)
    if repeat.samefile(package) or again != archives['package'] or digest(package) != again:
        raise ValueError('Expected two separate, matching portable Windows packages')
    prefix = 'immich-folder-watch-windows-x64/'
    with zipfile.ZipFile(package) as portable:
        if portable.read(prefix + 'REVISION.txt') != (revision + '\n').encode():
            raise ValueError('Portable Windows revision differs')
        checks = portable.read(prefix + 'SHA256SUMS').decode('ascii').splitlines()
        entries = {name: checksum for checksum, name in (line.split('  ', 1) for line in checks)}
        if len(entries) != len(checks):
            raise ValueError('Repeated Windows package checksum')
    notices = directory / 'third-party-notices.zip'
    with zipfile.ZipFile(notices) as included:
        spdx = hashlib.sha256(included.read('portable.spdx.json')).hexdigest()
    result = dict(revision=revision, packageSha256=archives['package'], repeatSha256=again,
                  comparison='two portable assemblies from one compiler pair', entries=entries,
                  compilerInputs={name: {'digest': 'sha256:' + archives[name]} for name in ('desktop', 'worker')},
                  inventory=dict(sha256=spdx, boundPrograms={name: entries[name] for name in PROGRAMS.values()}))
    verify_inventory(notices, result)
    runtime = runpy.run_path(str(HERE.parents[2] / 'windows-local/desktop-connection/runtime_disc.py'))
    with tempfile.TemporaryDirectory() as work:
        runtime['unpack'](package, result, Path(work) / 'app', {}, launcher=True)
    return result


def create(output, package, desktop, worker, package_receipt=None, candidate_revision=None, repeat_package=None):
    if repeat_package and not candidate_revision:
        raise ValueError('Repeat packages are for current candidate builds only')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        kit = work / 'kit'
        kit.mkdir()
        if candidate_revision:
            head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
            if head != candidate_revision or head in ARCHIVES or package_receipt:
                raise ValueError('Use the current candidate checkout or the separate historical archive recipe')
            revision = copy_receipts(kit / 'reference', head, package, desktop, worker, target=GNULLVM)
            archives = dict(package=digest(package), desktop=digest(desktop), worker=digest(worker))
            if repeat_package:
                record = candidate_receipt(package, repeat_package, revision, archives, kit / 'reference')
                (kit / 'reference/portable-package.json').write_text(
                    json.dumps(record, sort_keys=True, indent=2) + '\n', encoding='utf-8', newline='\n')
        else:
            revision = reference(kit / 'reference', package, desktop, worker)
            archives = ARCHIVES[revision]
        if revision in PACKAGE_RECEIPTS:
            receipt = package_receipt or ROOT / 'artifacts/rust/prototype' / revision[:7] / 'checks/windows-package.json'
            package_record(receipt, kit / 'reference/portable-package.json', revision)
        elif package_receipt is not None:
            raise ValueError('The historical source kit predates the embedded portable package receipt')
        original = kit / 'inputs'
        original.mkdir()
        inputs = stage(revision, original, historical_notices=not candidate_revision)
        git_objects(kit, revision)
        gui = read(kit / 'reference/desktop.json')
        core = read(kit / 'reference/worker-sources.json')
        desktop_tar, worker_tar = vendor_tars(inputs, gui['registryReceiptSha256'],
                                              core['filteredSourceManifestSha256'])
        gui_dir = ROOT / 'artifacts/rust/gui-registry' / gui['registryReceiptSha256']
        core_dir = ROOT / 'artifacts/rust/workspace-sources' / core['filteredSourceManifestSha256']
        for name, directory, evidence, expected, tar_digest in [
            ('desktop', gui_dir / 'registry/src/reviewed', gui_dir / 'registry-sources.json',
             gui['registryReceiptSha256'], desktop_tar),
            ('worker', core_dir / 'vendor', core_dir / 'source-manifest.json', core['filteredSourceManifestSha256'],
             worker_tar)
        ]:
            if digest(evidence) != expected:
                raise ValueError(f'The prepared {name} vendor manifest differs from the compiler receipt')
            shutil.copyfile(evidence, kit / 'reference' / (name + '-vendor.json'))
            packed = kit / (name + '-vendor.tar')
            archive(directory, packed)
            if digest(packed) != tar_digest:
                raise ValueError(f'The {name} Cargo vendor files differ from the qualified Windows inputs')
        for name in ('README.md', 'replay.py'):
            if revision in RECIPE_COMMITS:
                path = (HERE / name).relative_to(ROOT).as_posix()
                (kit / name).write_bytes(git_blob(RECIPE_COMMITS[revision], path))
            else:
                shutil.copyfile(HERE / name, kit / name)
        files = {path.relative_to(kit).as_posix(): digest(path) for path in sorted(kit.rglob('*')) if path.is_file()}
        manifest = dict(revision=revision, target=TARGET, compilerArchives=archives, inputs=inputs, files=files)
        if candidate_revision:
            manifest.update(target=GNULLVM, starterTarget=TARGET)
        verify_projection(manifest)
        (kit / 'kit.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
        finished = work / 'kit.tar'
        archive(kit, finished)
        os.link(finished, output)
    print(output, digest(output))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'desktop', 'worker', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--candidate-revision', help='build from fresh compiler outputs and the current revision')
    parser.add_argument('--repeat-package', type=Path, help='second portable assembly for the x64 VM receipt')
    parser.add_argument('--package-receipt', type=Path,
                        help='original windows-package.json for the selected package (defaults to the project cache)')
    create(**vars(parser.parse_args()))
