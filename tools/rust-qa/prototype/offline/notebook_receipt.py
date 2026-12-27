"""Verify the two separately downloadable x64 Notebook programs without running them."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import stat
import subprocess
from types import SimpleNamespace
import zipfile

from candidate_project import require
import kit_fixtures

ROOT = Path(__file__).resolve().parents[4]
CONSUMER = 'tools/rust-qa/desktop-consumer'
FIRST_PARTY = {
    'job-notebook': CONSUMER,
    'desktop-tray': 'rust/desktop-tray',
    'desktop-platform-log': 'rust/crates/desktop-platform-log',
    'desktop-lifecycle': 'rust/crates/desktop-lifecycle',
    'safe-fs': 'rust/crates/safe-fs',
}
TARGETS = {
    'linux': ('x86_64-unknown-linux-gnu', 'consumer-compiler.json', 'job-notebook', 'rust-linux-inputs-x86_64'),
    'windows': ('x86_64-pc-windows-msvc', 'compiler.json', 'job-notebook.exe', 'windows-project-sources'),
}
# The removal of zbus-lockstep changed the Linux feature map. Both generations
# have the same Windows map. These are resolved dependencies, not compiled units.
LINUX_FEATURES = {
    '1668065665388c79cf59a68e4f959d7bee006edf57f4b6c09e5a5fb5bad17c3f':
        'd06dc4d3674e029699bf508cb4631ec15fc97278b66cdc876fa5addc7ddb5b0c',
    '26d4acb81231a39fbe6036571dcaf0f58a4e178b1f152c9c00c74efff6b1a9d3':
        'c4a3594097ffb9cb4a07e6191cad667ded4e0526caa5b55d99118d9ebd27e636',
}
WINDOWS_LOCK = '26d4acb81231a39fbe6036571dcaf0f58a4e178b1f152c9c00c74efff6b1a9d3'
WINDOWS_FEATURES = 'ab4523954bc9e00b70bd399e1c0ecc4ddb3ea2052ab1300c0121b89eec388558'
# Seven authenticated MSVC transfers. Preserve 27 spellings including three case pairs.
WINDOWS_IMPORTS = 'ef428f92d771f4df8e62b8da7ed70cc57b092070936d4968c4078fa858ab7ecb'
# Local MSVC rust-lld only. The same 344 symbols use 24 exact DLL spellings at 0e273981.
PRIVATE_LLD_IMPORTS = 'd1eb92160ef6ab30556389e8df1e002e072bf76297f0e09011dc0400987a9186'
# Normal/build packages in the reviewed x64 profiles, including the root.
# See job-notebook-isolation.md and notebook-recipient-e2845a6c.md.
COMPILED = {'linux': 235, 'windows': 138}


def compiled(compiler, platform):
    target, _, binary, _ = TARGETS[platform]
    root = 'job-notebook v0.0.0'
    build = compiler.get('compilerUnits') or {}
    require(build.get('target') == target and build.get('binary') == binary and build.get('rootPackage') == root,
            'Different Notebook compiler units')
    units = build['units']
    bins = [u for u in units if 'bin' in u['kinds']]
    require(len(bins) == 1 and bins[0]['kinds'] == ['bin'] and bins[0]['package'] == root
            and bins[0]['targetName'] == 'job-notebook' and bins[0]['compiledFor'] == [target],
            'Different Notebook executable unit')
    local = {name + ' v0.0.0' for name in FIRST_PARTY}
    external = {name.replace('@', ' v'): features for name, features in
                compiler['dependencies']['reviewedExternalFeatures'].items()}
    packages = {u['package'] for u in units}
    require(local <= packages <= local.union(external) and len(packages) == COMPILED[platform]
            and len(units) > len(packages) and build['nativeBuildDirectives'].keys() <= packages,
            'Different Notebook compiled packages')
    for unit in units:
        require(unit['compiledFor'] in (['host'], [target], ['host', target]) and unit['kinds']
                and unit['targetName'] and set(unit['features']) <= set(external.get(unit['package'], [])),
                'Unexpected Notebook compilation target or features')
    return len(units), len(packages)


def sources(revision):
    """Recreate desktop-consumer/graph.py's first-party inventory at the product commit."""
    def git(*args):
        return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=ROOT,
                                       env=dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1'))

    def blob(path):
        return git('cat-file', 'blob', revision + ':' + path)

    paths = git('ls-tree', '-rz', '--name-only', revision, '--', *FIRST_PARTY.values()).decode().split('\0')
    local = {}
    for package, base in FIRST_PARTY.items():
        names = [name for name in paths if name.startswith(base + '/src/') and name.endswith('.rs')]
        require(names, 'Missing Notebook sources for ' + package)
        local[package] = {name: sha256(blob(name)).hexdigest() for name in [base + '/Cargo.toml', *names]}
    return (sha256(blob(CONSUMER + '/Cargo.lock')).hexdigest(), local,
            blob('rust/assets/fonts/NotoSans-Regular.ttf'), json.loads(blob('rust/toolchain-inputs.json')))


def verify(compiler, image, platform, revision, modern, lock, local, font, toolchain):
    target = TARGETS[platform][0]
    require(compiler['revision'] == revision and compiler['target'] == target
            and compiler['lockSha256'] == lock and compiler['executableSha256'] == sha256(image).hexdigest(),
            'Different Notebook build record')
    graph = compiler['dependencies']
    external = graph['reviewedExternalFeatures']
    expected = LINUX_FEATURES[lock] if platform == 'linux' else WINDOWS_FEATURES
    require(graph['target'] == target and graph['root'] == 'job-notebook' and graph['firstParty'] == local
            and graph['packages'] == len(external) + len(local)
            and sha256(json.dumps(external, sort_keys=True, separators=(',', ':')).encode()).hexdigest() == expected,
            'Different Notebook dependency graph')
    require(font and font in image, 'Missing Notebook font')
    if platform == 'linux':
        require(image.startswith(b'\x7fELF\x02\x01') and image[18:20] == b'\x3e\0'
                and b'org_kde_kwin_blur' in image, 'Expected Linux x64 Notebook with KWin blur')
        version = compiler['compiler'].splitlines()
    else:
        pe = int.from_bytes(image[60:64], 'little')
        require(image.startswith(b'MZ') and image[pe:pe+6] == b'PE\0\0\x64\x86'
                and image[pe+24:pe+26] == b'\x0b\x02', 'Expected Windows x64 Notebook')
        rust = {p.removeprefix(CONSUMER + '/'): value for p, value in local['job-notebook'].items()
                if p.endswith('.rs')}
        require(compiler['sourceSha256'] == rust, 'Different Windows Notebook sources')
        if not modern and 'codegen' not in compiler:
            return  # The historical Windows records omit the native compiler details.
        code = compiler['codegen']
        debug = pe + 24 + 112 + 6 * 8  # PE32+ optional header and debug data directory.
        require(code['linker'] == 'rust-lld.exe' and code['coffTimestamp'] == code['debugDirectoryBytes'] == 0
                and code['rustDistributionSha256'] == toolchain['targets'][target]['rust']['sha256']
                and image[pe+8:pe+12] == bytes(4) and image[debug:debug+8] == bytes(8),
                'Different Windows Notebook code generation')
        if modern:
            pins = runpy.run_path(str(ROOT / 'tools/rust-qa/prototype/windows_codegen.py'))
            require(code.get('linkerSha256') == pins['LINKERS'][target] and code.get('linkerFlavor') == 'lld-link'
                    and code.get('linkFlags') == pins['LINK_FLAGS'] and code.get('debugInfo') == 0
                    and all(re.fullmatch(r'[0-9]+(?:[.][0-9]+){2,3}', code.get(key, ''))
                            for key in ('windowsSdk', 'vcToolsVersion')), 'Different Windows tool receipt')
        version = code['rustc']
    require('host: ' + target in version and 'commit-hash: ' + toolchain['commit'] in version,
            'Different Notebook compiler')


def windows_imports(archive, binary):
    parser = runpy.run_path(str(ROOT / 'tools/rust-qa/windows-imports/formats.py'))
    return parser['pe_imports'](zipfile.Path(archive, binary), 0x8664)


def runtime_review(image, imports):
    """Compare every named import in the checked MSVC image, independent of order."""
    return _runtime_review(image, imports, WINDOWS_IMPORTS)


def private_lld_review(image, compiler):
    """After verify(..., modern=True), check the private native repeat, never an authenticated ZIP."""
    target = TARGETS['windows'][0]
    pins = runpy.run_path(str(ROOT / 'tools/rust-qa/prototype/windows_codegen.py'))
    code = compiler.get('codegen') or {}
    require(compiler.get('target') == target and compiler.get('executableSha256') == sha256(image).hexdigest()
            and compiler.get('lockSha256') == WINDOWS_LOCK and compiler.get('registryReceiptSha256') == kit_fixtures.RECEIPT
            and compiled(compiler, 'windows') == (155, 138), 'Different private Notebook compiler inputs')
    require(code.get('rustDistributionSha256') == '8c9dabd0a03ebb9d9b8f64fc5298b22ce3c5de7c80e38a075fcc6d81a0e1e7ec'
            and code.get('linker') == 'rust-lld.exe' and code.get('linkerSha256') == pins['LINKERS'][target]
            and code.get('linkerFlavor') == 'lld-link' and code.get('linkFlags') == pins['LINK_FLAGS']
            and code.get('windowsSdk') == '10.0.26100.0' and code.get('vcToolsVersion') == '14.52.37025'
            and code.get('remappedSourceRoots') == ['/ifw/source', '/ifw/gui-vendor', '/ifw/cargo-target']
            and code.get('debugInfo') == code.get('coffTimestamp') == code.get('debugDirectoryBytes') == 0,
            'Different private Notebook rust-lld profile')
    pins['inspect_pe'](image, target)
    parser = runpy.run_path(str(ROOT / 'tools/rust-qa/windows-imports/formats.py'))
    # Parse the same bytes whose digest was checked, without reopening the executable.
    imports = parser['pe_imports'](SimpleNamespace(read_bytes=lambda: image), 0x8664)
    return dict(_runtime_review(image, imports, PRIVATE_LLD_IMPORTS), profile='private-msvc-rust-lld')


def _runtime_review(image, imports, expected):
    opt = int.from_bytes(image[60:64], 'little') + 24
    dirs = opt + 112
    require(len(image) >= opt + 240 and int.from_bytes(image[opt-4:opt-2], 'little') == 240
            and int.from_bytes(image[dirs-4:dirs], 'little') == 16
            and image[dirs+104:dirs+112] == bytes(8), 'Review Notebook PE directories or delay imports')
    # The reader indexes by exact DLL spelling. A repeated descriptor would overwrite a row.
    require(int.from_bytes(image[dirs+12:dirs+16], 'little') == 20 * (len(imports) + 1),
            'Unexpected Notebook import descriptor count')
    table = {dll: sorted(names) for dll, names in imports.items()}
    digest = sha256(json.dumps(table, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    require(digest == expected, 'Review changed Notebook DLLs and symbols')
    return dict(importsSha256=digest, directImports=sum(map(len, table.values())),
                vcImports=len(table['VCRUNTIME140.dll']),
                ucrtImports=sum(len(names) for dll, names in table.items() if dll.startswith('api-ms-win-crt-')),
                delayImports=False, staticStartupRights='unverified')


def fixture_filter(revision):
    """The original Git tree selects the notice generation. Both use the same Cargo.lock."""
    return bool(subprocess.check_output(
        ['git', '--no-replace-objects', 'ls-tree', '--name-only', revision, '--', kit_fixtures.MARKER],
        cwd=ROOT, env=dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1')))


def check(directory, records, revision, modern, *, windows_notices=False, llvm=False):
    """Use authenticated candidate_receipt records. Verify new supplements only on the matching workflows."""
    import candidate_packs

    require(re.fullmatch('[a-f0-9]{40}', revision), 'Use the full candidate commit')
    lock, local, font, toolchain = sources(revision)
    require(lock in LINUX_FEATURES, 'Review the new Notebook lock and dependency features')
    report = {}
    for platform, (target, receipt, binary, source) in TARGETS.items():
        record = records[f'desktop-consumer-{platform}-x64']
        with candidate_packs.archive(directory, record) as archive:
            require({binary, receipt} <= set(archive.namelist())
                    and all(not item.external_attr & (0x08 | 0x10 | 0x40 | 0x400)
                            and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                            and item.orig_filename == item.filename for item in archive.infolist()),
                    'Unexpected Notebook ZIP members')
            raw = archive.read(receipt)
            compiler = json.loads(raw)
            image = archive.read(binary)
            if platform == 'windows' and llvm:
                require(modern and not windows_notices, 'Conflicting Windows Notebook profiles')
                reader = runpy.run_path(str(Path(__file__).parent / 'windows/notebook_download.py'))
                report[platform] = reader['verify'](archive, directory, records, revision, compiler, image,
                                                     lock, local, font)
                continue
            verify(compiler, image, platform, revision, modern, lock, local, font, toolchain)
            extra = {}
            units, packages = None, None
            if modern:
                import notebook_sources
                units, packages = compiled(compiler, platform)
                origin = records[source]
                require(record['run'] == origin['run'], 'Different Notebook source run')
                extra = notebook_sources.files(revision, platform, origin['id'], origin['sha256'], origin['run'])
                if platform == 'linux':
                    with candidate_packs.archive(directory, records['rust-portable-x86_64']) as portable:
                        with portable.open('immich-folder-watch-linux-x64.tar.gz') as stream:
                            extra.update(notebook_sources.linux_notices(stream, revision, compiler))
                elif windows_notices:
                    import notebook_windows
                    require(notebook_windows.ARCHIVE in archive.namelist(), 'Missing Windows Notebook notices')
                    extra.update(notebook_windows.supplements(compiler, archive.read(notebook_windows.ARCHIVE),
                                                              historical=not fixture_filter(revision)))
            require(set(archive.namelist()) == {binary, receipt, *extra}, 'Unexpected Notebook ZIP members')
            for name, value in extra.items():
                require(archive.read(name) == value, 'Different Notebook supplement ' + name)
            if platform == 'windows':
                imports = windows_imports(archive, binary)
                review = runtime_review(image, imports)
        report[platform] = dict(id=record['id'], run=record['run'], target=target, compilerSha256=sha256(raw).hexdigest(),
                                executableSha256=compiler['executableSha256'], lockSha256=lock,
                                packages=compiler['dependencies']['packages'],
                                compiledUnits=units, compiledPackages=packages,
                                firstPartyFiles=sum(map(len, local.values())),
                                sourceFiles={name: sha256(data).hexdigest() for name, data in extra.items()})
        if platform == 'windows':
            report[platform]['imports'] = imports
            if modern:
                report[platform]['runtimeReview'] = review
                report[platform]['tools'] = {key: compiler['codegen'][key]
                                             for key in ('windowsSdk', 'vcToolsVersion', 'linkerSha256')}
    return report
