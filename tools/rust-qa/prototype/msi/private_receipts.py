"""Compare authenticated WiX build records and private product inputs without loading any PE."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate
import process_guard
import wix_sdk_build as sdk
from inventory import require, sha

FULL = '115611b8934461bf42fafa78528f916ca054441ba25a202a7d2bda6764b910d4'
DEPS = 'tools/net6.0/wix.deps.json'


def compare_layouts(full, reduced):
    extra = {name: digest for name, digest in full.items() if name not in reduced}
    require(len(extra) == 14 and len(set(extra.values())) == 5
            and all(name.endswith(('mergemod.dll', '.cub')) for name in extra)
            and not any(name.endswith(('mergemod.dll', '.cub')) for name in reduced),
            'Unexpected merge or ICE assets')
    require(reduced.keys() <= full.keys() and {k for k in reduced if reduced[k] != full[k]} == {DEPS},
            'Only the native dependency list may change')
    return extra


def verify(record, reduced):
    sdk.verify_layout(record, reduced)
    package = record['package']
    files = package['files']
    require(record['sourceRevision'] == sdk.WIX_REVISION and record['sourceSha256'] == sdk.WIX_SOURCE
            and package['id'] == sdk.ID and package['version'] == sdk.VERSION
            and package['sha256'] == (candidate.PRIVATE_SDK if reduced else FULL),
            'Different private SDK identity')
    require(sdk.audit.notices(files)['matchedVersions'] == sorted(sdk.audit.NOTICES), 'Missing .NET notices')
    managed = record['managed']
    shipped = set(files.values())
    require(len(managed['assemblies']) == 26 and len(managed['bindings']) == 5 and
            {k for k, v in managed['assemblies'].items() if v['sha256'] not in shipped}
            == {'standard/WixToolset.Data.dll'}, 'Unexpected managed output or reference-only assembly')
    require(set(record['native']) == set(sdk.ARCHES), 'Different native targets')
    for arch, native in record['native'].items():
        helper = native['helper']['sha256']
        require(files[f'tools/net472/{arch}/wixnative.exe'] == helper
                == files[f'tools/net6.0/runtimes/win-{arch}/native/wixnative.exe'], 'Different native helper')
        for host in ['net6.0', *('net472/' + key for key in sdk.ARCHES)]:
            require(files[f'tools/{host}/{arch}/burn.exe'] == native['burnSha256'], 'Different Burn stub')
    if reduced:
        sdk.audit.check_binding(record, sdk.audit.host_files(files, 'x64'))
    return files


def check_product(directory, reference, arch, revision):
    """Use alongside inventory.py which checks the actual MSI, guard stream and cabinet."""
    linked = directory / ('private-rust-msi-' + ('x64' if arch == 'x64' else 'arm64-experimental'))
    payload = directory / ('windows-payload-' + arch)
    receipt = json.loads((linked / 'sdk.json').read_bytes())
    verify(receipt, True)
    for field in ('managed', 'native', 'binding'):
        require(receipt[field] == reference[field], 'Different product compiler or fixture evidence')
    facts = json.loads((linked / 'build.json').read_bytes())
    guard = json.loads((payload / 'process-guard/compiler.json').read_bytes())
    require(facts['revision'] == guard['revision'] == revision and facts['architecture'] == arch
            and facts['processGuard'] == guard and facts['sdkSha256'] == candidate.PRIVATE_SDK
            and facts['sourceBinder'] == dict(host='x64', compilerSha256=sdk.binding.BINDER,
                                              sourceSha256=sdk.WIX_SOURCE, creator=sdk.binding.CREATOR)
            and facts['sha256'] == facts['repeatedSha256'] == candidate.build.digest(linked / 'prototype.msi')
            and facts['sha256'] != reference['binding']['targets'][arch]['sha256'], 'Different product receipt')
    process_guard.verify_guard(payload / 'process-guard' / process_guard.BINARY, arch, guard)
    prefix = 'immich-folder-watch-windows-' + arch
    portable = payload / (prefix + '.zip')
    require(candidate.build.digest(portable) == facts['archiveSha256'], 'Different portable ZIP')
    imports = {}
    with ZipFile(portable) as package, tempfile.TemporaryDirectory() as work:
        require(sorted(package.namelist()) == sorted(prefix + '/' + name for name in candidate.build.FILES),
                'Unexpected portable files')
        for stem in candidate.build.EXES:
            name = stem + '.exe'
            program = Path(work) / name
            data = package.read(prefix + '/' + name)
            require(sha(data) == facts['files'][name], 'Different executable')
            program.write_bytes(data)
            machine = candidate.windows_codegen.MACHINES[candidate.TARGETS[arch]]
            imports[name] = sorted(process_guard.pe_imports(program, machine))
    return dict(msi=facts['sha256'], guard=guard['sha256'], portable=facts['archiveSha256'],
                importLibraries=guard['sdkImportLibrarySha256'], programImports=imports)


def compare(full, fixture):
    original = verify(full, False)
    reduced = verify(fixture, True)
    require(all(full[k] == fixture[k] for k in ('managed', 'native')), 'Different compilation records')
    return dict(full=FULL, fixture=candidate.PRIVATE_SDK, binder=sdk.binding.BINDER,
                compilerFiles=fixture['binding']['compilerFiles'],
                omitted=compare_layouts(original, reduced), changed=DEPS)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full', type=Path, help='authenticated full sdk.json')
    parser.add_argument('fixture', type=Path, help='authenticated fixture sdk.json')
    parser.add_argument('--products', nargs=2, metavar=('EXTRACTED_DIRECTORY', 'REVISION'))
    args = parser.parse_args()
    fixture = json.loads(args.fixture.read_bytes())
    result = compare(json.loads(args.full.read_bytes()), fixture)
    if args.products:
        directory, revision = args.products
        result.update(revision=revision, products={a: check_product(Path(directory), fixture, a, revision)
                                                  for a in ('x64', 'arm64')})
    print(json.dumps(result, indent=2, sort_keys=True))
