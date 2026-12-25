"""Measure Cargo source and notice coverage for the two private VM comparisons at e2845a6c."""
import argparse
import io
import json
from pathlib import Path
import sys
import tomllib
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import notebook_kit as book
    import notebook_gnullvm as notebook
    import vm_kit as kit
    import workspace_kit
    import vm_gnullvm as vm
finally:
    sys.path.pop(0)

VENDOR = '8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937'
TEST = 'ifw-realtime-probe v0.0.0'
CREDITS = {name: key for name, key in book.CREDITS.items() if not name.startswith('OFL')}
TEXT = f'''Private Windows x64 test tools, project revision {kit.REVISION}

This review covers the 44 alternative workspace programs and six other
VM programs identified in compiler.json. The project code, including
the realtime probe and session endpoint, uses GNU AGPL version 3 only.
See LICENSE. The programs come without warranty.

Keep the accompanying original third-party-notices.zip intact. It
describes the product and includes the notices for the checked dependency
subset. Its product SPDX file does not describe the test executables.
Preserve all grants, third-party notices, disclaimers, source credits
and modifications. Include GPL-3.0.txt for the indicated adaptations
and retain the Rust, division and MinGW notices.

The test builds use the system UCRT. This supplement supplies no
runtime, no executable and no permission to redistribute. It is not
a substitute for matching editable source, build or installation inputs.
'''
check = kit.check


def records(original, vm_zip, plain):
    """Use the original selection checked by workspace_kit and the actual five VM Cargo streams."""
    check(kit.sha(original) == vm.suite.ARCHIVE and kit.sha(vm_zip) == kit.ARCHIVE, 'Different comparison archive')
    with ZipFile(original) as z:
        streams = {profile: z.read(name) for profile, name in workspace_kit.STREAMS.items()}
    with ZipFile(vm_zip) as z:
        raw = z.read('source.json')
        check(kit.digest(raw) == kit.SOURCE, 'Changed VM source evidence')
        source = json.loads(raw)
    for role, name in kit.NAMES.items():
        if role == 'endpoint':
            continue  # Rustc directly, no Cargo dependencies.
        stream = (plain / (role + '.jsonl')).read_bytes()
        if role in ('unit', 'http'):
            rows, _ = vm.suite.units(stream, 'path+file:///scratch/rebuild/project/')
            evidence = sorted(rows.elements())
        else:
            evidence = vm.portable_units.from_messages(stream, kit.TARGET, name)
        check(kit.digest(kit.encode(evidence)) == source['compiler']['artifacts'][role]['sha256'],
              'Different Cargo units for ' + role)
        streams[role] = stream
    return streams, source


def selected(streams, peers):
    by_role = {}
    external = set()
    for role, stream in streams.items():
        packages = set()
        for row in map(json.loads, stream.splitlines()):
            if row['reason'] != 'compiler-artifact':
                continue
            origin, identity = row['package_id'].rsplit('#', 1)
            key = identity.replace('@', ' v') if '@' in identity else Path(origin).name + ' v' + identity
            packages.add(key)
            if origin.startswith('path+file:') and key.endswith(' v0.0.0'):
                continue
            check(any(u['package'] == key and u['kinds'] == sorted(row['target']['kind'])
                      and u['targetName'] == row['target']['name'] and set(row['features']) <= set(u['features'])
                      for u in peers), 'Extra external target or feature ' + key)
            external.add(key)
        check(packages, 'Missing package records')
        by_role[role] = sorted(packages)
    return by_role, external


def source_tree(root, key, row):
    record = row['compilerTree']
    check(record['originalSha256'] == row['archiveSha256'], 'Different upstream source ' + key)
    if key == 'hyper-util v0.1.21':
        # The reconstructed HTTP source uses canonical JSON without the registry's final LF.
        result = workspace_kit.tree(root / 'realtime-sources/hyper-util', record['compilerTreeSha256'])
        check(record['files'] == result['files'], 'Different HTTP tree size')
        return result['sha256']
    return book.tree(root / 'workspace-sources' / VENDOR / 'vendor' / key.replace(' v', '-'), record)


def coverage(root, manifest, packages, external):
    check(packages - manifest['packages'].keys() == {TEST} and TEST not in external, 'Unknown test package')
    mapped = {}
    for key in sorted(packages):
        row = manifest['packages'].get(key, {'notices': ['repository/LICENSE'], 'licenseConcluded': 'AGPL-3.0-only'})
        paths = row['notices']
        check(paths and set(paths) <= manifest['notices'].keys(), 'Missing notices for ' + key)
        mapped[key] = dict(notices=paths, licenseConcluded=row['licenseConcluded'])
        if key in external:
            mapped[key].update(treeSha256=source_tree(root, key, row), files=row['compilerTree']['files'])
        else:
            check(row['licenseConcluded'] == 'AGPL-3.0-only', 'Unexpected project terms')
    return mapped


def payload(original, vm_zip, plain, reference, project):
    streams, source = records(original, vm_zip, plain)
    path = 'tools/rust-qa/realtime/Cargo.toml'
    raw = (project / path).read_bytes()
    check(kit.digest(raw) == source['sources']['realtime'][path], 'Different realtime manifest')
    package = tomllib.loads(raw.decode())['package']
    check(package['name'] + ' v' + package['version'] == TEST and package['license'] == 'AGPL-3.0-only'
          and package['publish'] is False, 'Different realtime probe terms')
    peers = []
    for name, digest in [('desktop', notebook.EDITOR), ('worker', notebook.WORKER)]:
        peers.extend(notebook.checked_json(reference / (name + '.json'), digest)['compilerUnits']['units'])
    by_role, external = selected(streams, peers)
    packages = set().union(*by_role.values())
    bundle = (reference / 'third-party-notices.zip').read_bytes()
    check(kit.digest(bundle) == book.BUNDLE, 'Different product notices')
    with ZipFile(io.BytesIO(bundle)) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        for name, expected in manifest['notices'].items():
            check(kit.digest(archive.read(name)) == expected, 'Changed notice ' + name)
        for row in manifest['nativeComponents'].values():
            check(row['notices'] and set(row['notices']) <= manifest['notices'].keys(), 'Missing native terms')
        files = {name: archive.read(path) for name, path in CREDITS.items()}
        mapped = coverage(project / 'artifacts/rust', manifest, packages, external)
    files.update({'VM-NOTICE.txt': TEXT.encode(), 'third-party-notices.zip': bundle})
    receipt = dict(revision=kit.REVISION, target=kit.TARGET, distributionApproved=False,
                   workspaceZip=workspace_kit.ARCHIVE, vmZip=kit.ARCHIVE, roles=by_role,
                   endpointSources=source['sources']['endpoint'], packages=mapped,
                   native=manifest['nativeComponents'], files={k: kit.digest(v) for k, v in files.items()})
    return dict(files, **{'compiler.json': kit.encode(receipt)})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--private', required=True, action='store_true')
    for name in ('original', 'vm_zip', 'plain', 'reference', 'project', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    files = payload(args.original, args.vm_zip, args.plain, args.reference, args.project)
    print(kit.encode(book.write(files, args.output)).decode(), end='')
