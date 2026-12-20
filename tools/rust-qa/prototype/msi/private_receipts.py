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
import build_windows_launcher as starter
import wix_sdk_build as sdk
from inventory import require, sha

FULL = '6eba8d43887792533dc4bd3963e4dd4ccfe8c79baab3ce305318ef8ddb81ffb3'
DEPS = 'tools/net6.0/wix.deps.json'


# Hosted SDK jobs only. A matching installation does not establish licensing rights.
HOST = dict(runner='github-hosted', channel='VisualStudio.18.Release', imageVersion='20261213.340.1',
            installationVersion='18.13.12503.80', displayVersion='18.13.0', image='win25-vs2026',
            product='Microsoft.VisualStudio.Product.Enterprise')
VC = '14.52.37025'
# Starter inputs from the two independently archived 07e3a7ef native compiler jobs.
STARTER_LIBS = {
    'x64': {'shell32.lib': 'c6a7ee4c2f67832d9d73700ff778cddd818c57f5b5355195e0dea00b79d2fe8e',
            'user32.lib': 'e86009160c44b11e57565e2eefa78d1e878dc12e50f760ef25bbea143b74a773'},
    'arm64': {'shell32.lib': '87902710e52a1fd8ef6ebcf5aa314f5a34a6932fbac3419c4aa6ab8754aae395',
              'user32.lib': '24f7f1657d77ba404218dc23b475902c4df179f0b3b1d7b9eef99af0de2830e9'},
}


def hosted_build(host, record):
    require(host == HOST, 'Review the hosted Visual Studio installation')
    for arch in sdk.ARCHES:
        versions = dict(UCRTVERSION=process_guard.SDK, WINDOWSSDKVERSION=process_guard.SDK,
                        VCTOOLSVERSION=VC, VSCMD_ARG_HOST_ARCH='x64', VSCMD_ARG_TGT_ARCH=arch)
        require(record['native'][arch]['versions'] == versions, 'Review the native SDK and VC tools')


def check_starter(arch, record, imports, *, legacy=True):
    if not legacy and 'generatedImportSha256' in record:
        starter.verify_named(record, arch)
        require(record['imports'] == imports, 'Different starter imports')
        return record['generatedImportSha256']
    expected = {**STARTER_LIBS[arch], 'kernel32.lib': process_guard.LIBRARIES[arch]['kernel32.lib']}
    if not legacy:
        del expected['shell32.lib']
    require(record['windowsSdk'] == process_guard.SDK and record['sdkImportLibrarySha256'] == expected
            and record['imports'] == imports, 'Review the starter import libraries')
    return expected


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


def native_inputs(directory, arch, payload, linked, *, gnu=False):
    """Match both native builds to the delivered records, including the experimental target."""
    compiler = directory / ('windows-compiler-' + arch)
    if gnu:
        support = directory / ('windows-support-' + arch)
        paths = {'prototype-worker/' + starter.BINARY, 'prototype-worker/launcher-compiler.json',
                 'process-guard/compiler.json', 'process-guard/process-guard.dll',
                 'message-resource/compiler.json', 'message-resource/' + candidate.build.EVENT_DLL}
        require({p.relative_to(support).as_posix() for p in support.rglob('*') if p.is_file()} == paths
                and all((support / name).read_bytes() == (compiler / name).read_bytes() for name in paths),
                'Different native support archive')
    for name in ('process-guard/compiler.json', 'process-guard/process-guard.dll',
                 'message-resource/compiler.json', 'message-resource/' + candidate.build.EVENT_DLL):
        require((compiler / name).read_bytes() == (payload / name).read_bytes(), 'Different native input ' + name)
    for name in ('prototype.msi', 'sdk.json', 'host.json', 'build.json'):
        require((directory / ('windows-linked-' + arch) / name).read_bytes() == (linked / name).read_bytes(),
                'Different linked input ' + name)
    return {
        starter.BINARY: compiler / 'prototype-worker/launcher-compiler.json',
        'immich-folder-watch.exe': compiler / 'prototype-desktop/compiler.json',
        'immich-folder-watch-worker.exe': compiler / 'prototype-worker/build.json',
    }


def check_product(directory, reference, arch, revision):
    """Use alongside inventory.py which checks the actual MSI, guard stream and cabinet."""
    linked = directory / ('private-rust-msi-' + ('x64' if arch == 'x64' else 'arm64-experimental'))
    payload = directory / ('windows-payload-' + arch)
    receipt = json.loads((linked / 'sdk.json').read_bytes())
    verify(receipt, True)
    hosted_build(json.loads((linked / 'host.json').read_bytes()), receipt)
    for field in ('managed', 'native', 'binding'):
        require(receipt[field] == reference[field], 'Different product compiler or fixture evidence')
    facts = json.loads((linked / 'build.json').read_bytes())
    guard = json.loads((payload / 'process-guard/compiler.json').read_bytes())
    require(facts['revision'] == guard['revision'] == revision and facts['architecture'] == arch
            and facts['processGuard'] == guard and facts['sdkSha256'] == candidate.PRIVATE_SDK
            and facts['sourceBinder'] == dict(host='x64', compilerSha256=sdk.binding.BINDER,
                                              sourceSha256=sdk.WIX_SOURCE, creator=sdk.binding.CREATOR,
                                              generatorSha256=sdk.text.MODIFIED)
            and facts['sha256'] == facts['repeatedSha256'] == candidate.build.digest(linked / 'prototype.msi')
            and facts['sha256'] != reference['binding']['targets'][arch]['sha256'], 'Different product receipt')
    gnu = 'applicationTarget' in facts
    require(facts['target'] == candidate.TARGETS[arch]
            and (not gnu or facts['applicationTarget'] == candidate.APPLICATION_TARGETS[arch]),
            'Different product targets')
    process_guard.verify_guard(payload / 'process-guard' / process_guard.BINARY, arch, guard)
    prefix = 'immich-folder-watch-windows-' + arch
    portable = payload / (prefix + '.zip')
    require(candidate.build.digest(portable) == facts['archiveSha256'], 'Different portable ZIP')
    sources = native_inputs(directory, arch, payload, linked, gnu=gnu)
    imports = {}
    directives = {}
    libraries = {}
    with ZipFile(portable) as package, tempfile.TemporaryDirectory() as work:
        require(sorted(package.namelist()) == sorted(prefix + '/' + name for name in candidate.build.FILES),
                'Unexpected portable files')
        for stem in candidate.build.EXES:
            name = stem + '.exe'
            program = Path(work) / name
            data = package.read(prefix + '/' + name)
            require(sha(data) == facts['files'][name], 'Different executable')
            program.write_bytes(data)
            receipt_name = stem + '-compiler.json'
            raw = package.read(prefix + '/' + receipt_name)
            source = sources.pop(name)
            require(raw == source.read_bytes() and candidate.build.digest(source.with_name(name)) == sha(data),
                    'Different native compiler output for ' + name)
            program_record = json.loads(raw)
            target = candidate.TARGETS[arch]
            candidate.check_program(program, program_record, arch, gnu=gnu)
            field = 'executableSha256' if stem == 'immich-folder-watch' else 'sha256'
            require(sha(raw) == facts['files'][receipt_name] and program_record['revision'] == revision
                    and program_record[field] == sha(data), 'Different program receipt')
            if not gnu or (name == starter.BINARY and 'generatedImportSha256' not in program_record):
                require(program_record['codegen']['windowsSdk'] == process_guard.SDK
                        and program_record['codegen']['vcToolsVersion'] == VC, 'Different native toolchain')
            if name == starter.BINARY:
                imports_seen = starter.inspect_image(program, target, legacy=not gnu)
                libraries = check_starter(arch, program_record, imports_seen, legacy=not gnu)
            else:
                directives[name] = program_record['compilerUnits']['nativeBuildDirectives']
            machine = candidate.windows_codegen.MACHINES[target]
            imports[name] = sorted(process_guard.pe_imports(program, machine))
    require(libraries and not sources, 'Incomplete native program comparison')
    if 'generatedImportSha256' in guard:
        require(libraries == starter.named_imports.hashes(starter.IMPORTS), 'Expected both named support links')
        return dict(starterDefinitions=libraries, guardDefinitions=guard['generatedImportSha256'],
                    msi=facts['sha256'], guard=guard['sha256'], portable=facts['archiveSha256'],
                    programImports=imports, nativeBuildDirectives=directives)
    return dict(starterLibraries=libraries, msi=facts['sha256'], guard=guard['sha256'], portable=facts['archiveSha256'],
                importLibraries=guard['sdkImportLibrarySha256'], programImports=imports,
                nativeBuildDirectives=directives)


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
    full = json.loads(args.full.read_bytes())
    result = compare(full, fixture)
    if args.products:
        for path, record in ((args.full, full), (args.fixture, fixture)):
            hosted_build(json.loads(path.with_name('host.json').read_bytes()), record)
        result.update(host=HOST, vc=VC, windowsSdk=process_guard.SDK)
        directory, revision = args.products
        result.update(revision=revision, products={a: check_product(Path(directory), fixture, a, revision)
                                                  for a in ('x64', 'arm64')})
    print(json.dumps(result, indent=2, sort_keys=True))
