"""Reconcile an authenticated Windows Notebook download with its portable x64 build."""
from collections import Counter
import io
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

import candidate_packs
import candidate_project

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import notebook_build as build
    from notebook_build import BINARY, TARGET, check, gnullvm, kit, probe
finally:
    sys.path.pop(0)

# The reviewed GNU LLVM graph differs from MSVC in the selected Windows import crate.
FEATURES = '709e7e56639fba4fa581638c9c45e0ccedac75ccd98459f7113893f33799fb22'
UNITS = '76966753fae1c5d9a4369cdd56056357f57c91c938aff55a42cedbf7fcb4a249'


def check_sources(selected, units, local, manifest):
    check(set(selected) == {u['package'] for u in units['units']}, 'Different compiled Notebook packages')
    for key, row in selected.items():
        name, version = key.rsplit(' v', 1)
        if name in local:
            cargo, = [path for path in local[name] if path.endswith('/Cargo.toml')]
            expected = dict(projectFiles=local[name], source=Path(cargo).parent.as_posix())
        else:
            package = manifest['packages'][key]
            tree = package['compilerTree']
            if 'compilerTreeSha256' in tree:
                folder = f'artifacts/rust/gui-registry/{gnullvm.GUI}/registry/src/reviewed/{name}-{version}'
            else:
                folder = 'tools/rust-qa/gui/artifacts/text/' + name
            expected = dict(tree=tree.get('compilerTreeSha256', tree.get('sha256')),
                            archive=package['archiveSha256'], source=folder)
        notices = ['repository/LICENSE'] if key == kit.ROOT else manifest['packages'][key]['notices']
        check(row == dict(expected, notices=notices), 'Different Notebook source selection ' + key)


def verify(archive, directory, records, revision, compiler, image, lock, local, font):
    record = records['desktop-consumer-windows-x64']
    payload = records['windows-payload-x64']
    check(record['run'] == payload['run'] == records[candidate_project.PROJECT]['run'],
          'Different Windows Notebook source or program run')
    with candidate_packs.archive(directory, payload) as product:
        portable = product.read('immich-folder-watch-windows-x64.zip')
    programs, bundle = build.product(io.BytesIO(portable), revision)
    graph = compiler['dependencies']
    units = compiler['compilerUnits']
    check(compiler['revision'] == revision and compiler['packageSha256'] == kit.sha(portable)
          and compiler['target'] == graph['target'] == TARGET and compiler['lockSha256'] == lock == kit.LOCK
          and compiler['format'] == 'ifw-notebook-gnullvm-v1' and compiler['distributionApproved'] is False
          and compiler['registryReceiptSha256'] == gnullvm.GUI and graph['firstParty'] == local
          and graph['root'] == 'job-notebook' and graph['packages'] == len(local) + len(graph['reviewedExternalFeatures'])
          and gnullvm.fingerprint(graph['reviewedExternalFeatures']) == FEATURES
          and gnullvm.fingerprint(units) == UNITS, 'Different LLVM-MinGW Notebook delivery')
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root/BINARY).write_bytes(image)
        info = probe.inspect_image(root/BINARY, 0x8664, 'desktop')
        project = root/'project'
        project.mkdir()
        extra = {}
        for name in (*candidate_project.FILES, 'SHA256SUMS'):
            data = archive.read('project/' + name)
            extra['project/' + name] = kit.sha(data)
            (project/name).write_bytes(data)
        candidate_project.inspect(project, revision)
        candidate_project.check_pack(project/'project.pack', revision, root/'restored')
    link = compiler['gnullvm']
    objects = programs['desktop']['gnullvm']['objects']
    check(info['sha256'] == compiler['executableSha256'] == link['replaySha256']
          and info['imports'] == link['imports'] and link['toolchainSha256'] == gnullvm.PINS['llvm']
          and link['stdSha256'] == gnullvm.PINS['std']['x86_64'] and link['linkerSha256'] == probe.LLD
          and link['native'] == Counter(row['library'] or row['object'] for row in objects)
          and link['retained'] == len(objects) and link['archiveEntriesChecked'] > 0 and link['inputs'] > 0,
          'Different Notebook linker evidence')
    peers = [unit for program in programs.values() for unit in program['compilerUnits']['units']]
    with ZipFile(io.BytesIO(bundle)) as notices:
        manifest = kit.notices(notices, image, font)
        coverage = build.check_units(units, peers, notices)
        check(compiler['coverage'] == coverage and compiler['font'] == manifest['fonts'][kit.FONT]
              and compiler['native'] == manifest['nativeComponents'], 'Different Notebook notice coverage')
        check_sources(compiler['selectedSources'], units, local, manifest)
        files = {name: notices.read(path) for name, path in kit.CREDITS.items()}
    files.update({BINARY: image, 'third-party-notices.zip': bundle,
                  'NOTEBOOK-NOTICE.txt': kit.NOTICE.replace(kit.book.REVISION, revision).encode()})
    files.update(build.documents(revision, extra['project/SHA256SUMS']))
    check(set(archive.namelist()) == {'compiler.json', *extra, *files}
          and compiler['files'] == {name: kit.sha(data) for name, data in files.items()}
          and all(archive.read(name) == data for name, data in files.items()), 'Different Notebook delivery files')
    return dict(id=record['id'], run=record['run'], target=TARGET, compilerSha256=kit.sha(archive.read('compiler.json')),
                executableSha256=info['sha256'], lockSha256=lock, packages=graph['packages'],
                compiledUnits=coverage['units'], compiledPackages=len(compiler['selectedSources']),
                firstPartyFiles=sum(map(len, local.values())), imports=info['imports'],
                sourceFiles={**extra, **compiler['files']}, packageSha256=compiler['packageSha256'])
