"""Read the 56 early or unpaired Windows program ZIPs without executing the programs."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import runpy
import sys
import tarfile
import tempfile
import tomllib
import zipfile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import candidate_sources as sources
from candidate_donors import git, sha, SNAPSHOT, WIX
from candidate_project import require
import notebook_receipt as notebook

formats = runpy.run_path(str(HERE.parents[1] / 'windows-imports/formats.py'))
IMAGES = {
    'editor': ('prototype-desktop/immich-folder-watch.exe', 'prototype-desktop/compiler.json'),
    'worker': ('prototype-worker/immich-folder-watch-worker.exe', 'prototype-worker/build.json'),
    'starter': ('prototype-worker/Start-Immich-Folder-Watch.exe', 'prototype-worker/launcher-compiler.json'),
    'messages': ('message-resource/ImmichFolderWatchMessages.dll', 'message-resource/compiler.json'),
    'guard': ('process-guard/process-guard.dll', 'process-guard/compiler.json'),
    'notebook': ('job-notebook.exe', 'compiler.json'),
}
WORKER = 'prototype-worker/sources.json'
CRATES = {'aarch64': '09ec2a7bb152e2252b53fa7803150007879548bc709c039df7627cabbd05d469',
          'x86_64': '589f6da84c646204747d1270a2a5661ea66ed1cced2631d546fdfb155959f9ec'}


WORKER_BINDINGS = {
    'windows-link-0.2.1': 'f0805222e57f7521d6a62e36fa9163bc891acd422f971defe97d64e70d0a4fe5',
    'windows-sys-0.61.2': 'ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc',
}


def selected(snapshot):
    require(sha(snapshot) == SNAPSHOT, 'Different candidate snapshot')
    programs, inputs = sources.selection(json.loads(snapshot)['runs'])
    result = []
    for item in programs:
        refs = inputs[item['revision']]
        timing, seconds, _, _ = sources.clocks(item, refs)
        if timing in ('earlier', 'missing'):
            result.append(dict(item, timing=timing, seconds=seconds, inputIds=sorted(r['id'] for r in refs)))
    require(Counter(i['timing'] for i in result) == {'earlier': 50, 'missing': 6}
            and len({i['id'] for i in result}) == 56, 'Different retention groups')
    return result


def library(directory, cpu):
    crate = f'windows_{cpu}_msvc-0.52.6'
    data = (directory / (crate + '.crate')).read_bytes()
    require(sha(data) == CRATES[cpu], 'Different windows-rs input')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as package:
        blob = package.extractfile(crate + '/lib/windows.0.52.0.lib').read()
        notices = {name: sha(package.extractfile(crate + '/' + name).read())
                   for name in ('license-mit', 'license-apache-2.0')}
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / 'imports.lib'
        path.write_bytes(blob)
        tables, _ = formats['import_headers'](path, formats['ARM64' if cpu == 'aarch64' else 'AMD64'])
    pairs = {(dll.lower(), symbol) for dll, symbols in tables.items() for symbol in symbols}
    return pairs, dict(crate=sha(data), library=sha(blob), notices=notices, pairs=len(pairs))


def imports(archive, name, image, cpu, reference, expected=None):
    """Compare names only. A matching name is not evidence that an object came from this crate."""
    machine = formats['ARM64' if cpu == 'aarch64' else 'AMD64']
    pe = int.from_bytes(image[60:64], 'little')
    directories = pe + 24 + 112
    require(image[:2] == b'MZ' and image[pe:pe+6] == b'PE\0\0' + machine.to_bytes(2, 'little')
            and image[pe+24:pe+26] == b'\x0b\x02' and len(image) >= directories + 128
            and not any(image[directories+104:directories+112]), 'Different machine or delay imports')
    tables = {}
    if any(image[directories+8:directories+16]):
        tables = formats['pe_imports'](zipfile.Path(archive, name), machine)
    if expected is not None:
        def normalized(entries):
            return {k.lower(): sorted(v) for k, v in dict(entries).items()}
        require(normalized(tables) == normalized(expected), 'Different support imports')
    return classify(tables, reference)


def classify(tables, reference):
    totals = Counter()
    for library, symbols in tables.items():
        dll = library.lower()
        for symbol in symbols:
            if symbol.startswith('#'):
                key = 'ordinal'
            elif dll.startswith(('vcruntime', 'msvcp', 'msvcr', 'concrt')):
                key = 'vc'
            elif dll.startswith(('api-ms-win-crt-', 'ucrtbase')):
                key = 'ucrt'
            elif (dll, symbol) in reference:
                key = 'sameName'
            else:
                key = 'other'
            totals[key] += 1
    return dict(totals)


def blob(revision, name):
    return git('cat-file', 'blob', revision + ':' + name)


def worker_notices(cache, notices):
    for crate, digest in WORKER_BINDINGS.items():
        data = (cache / (crate + '.crate')).read_bytes()
        require(sha(data) == digest, 'Different x64 worker binding')
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as package:
            for name, value in notices.items():
                require(sha(package.extractfile(crate + '/' + name).read()) == value,
                        'Different x64 worker notice')


def check_lock(revision, path, digest, cpu):
    lock = blob(revision, path)
    require(sha(lock) == digest, 'Different lock')
    packages = tomllib.loads(lock.decode())['package']
    pins = [p['checksum'] for p in packages if p['name'] == f'windows_{cpu}_msvc' and p['version'] == '0.52.6']
    require(pins == [CRATES[cpu]], 'Different windows-rs lock')
    if cpu == 'x86_64' and path == 'rust/Cargo.lock':
        checksums = {p['name'] + '-' + p['version']: p.get('checksum') for p in packages}
        require(WORKER_BINDINGS.items() <= checksums.items(), 'Different x64 worker pins')


def check_sources(revision, root, hashes, *, manifest=False):
    paths = git('ls-tree', '-r', '--name-only', revision, '--', root + '/src').decode().splitlines()
    names = [name.removeprefix(root + '/') for name in paths if name.endswith('.rs')]
    if manifest:
        names.append('Cargo.toml')
    require(names and hashes == {name: sha(blob(revision, root + '/' + name)) for name in names},
            'Different source list for ' + root)


def check_unit(doc, target, cpu, name):
    units = doc['compilerUnits']
    package = 'windows_' + cpu + '_msvc'
    require(units['target'] == target and units['binary'] == Path(name).name, 'Different compiler unit target')
    libs = {u['package'] for u in units['units'] if u['kinds'] == ['lib'] and target in u['compiledFor']
            and u['package'].startswith('windows')}
    if cpu == 'x86_64' and name == IMAGES['worker'][0]:
        require(libs == {'windows-link v0.2.1', 'windows-sys v0.61.2'}, 'Different x64 worker libraries')
        return 'windows-link'
    require(package + ' v0.52.6' in libs, 'Missing compiled windows-rs target library')
    return 'compiled-msvc'


def evidence(role, doc, revision, cpu, image, archive):
    if role == 'notebook':
        lock, local, font, toolchain = notebook.sources(revision)
        check_lock(revision, notebook.CONSUMER + '/Cargo.lock', lock, cpu)
        notebook.verify(doc, image, 'windows', revision, False, lock, local, font, toolchain)
        require('windows_x86_64_msvc@0.52.6' in doc['dependencies']['reviewedExternalFeatures'],
                'Missing Notebook resolution')
        return 'resolved', None
    if role in ('editor', 'worker'):
        route = check_unit(doc, cpu + '-pc-windows-msvc', cpu, IMAGES[role][0])
        if role == 'editor':
            check_lock(revision, 'rust/desktop/Cargo.lock', doc['lockSha256'], cpu)
            check_sources(revision, 'rust/desktop', doc['sourceSha256'])
            check_sources(revision, 'rust/desktop-tray', doc['sharedTraySha256'], manifest=True)
        else:
            record = json.loads(archive.read(WORKER))
            require(record['target'] == doc['target'], 'Different worker source target')
            check_lock(revision, 'rust/Cargo.lock', record['lockSha256'], cpu)
        return route, None
    if role == 'messages':
        path = 'tools/rust-qa/platform-logs/Messages.mc'
        require(doc['source']['path'] == path and sha(blob(revision, path)) == doc['source']['sha256'],
                'Different message source')
        return '+'.join(sorted(doc['tools'])), doc['dll']['imports']
    source = 'rust/apps/windows-portable-start/main.rs'
    if role == 'guard':
        source = 'tools/rust-qa/prototype/msi/process_guard.rs'
        require(sha(blob(revision, 'tools/rust-qa/prototype/msi/process_guard.py')) == doc['builderSha256'], 'Different guard builder')
    require(sha(blob(revision, source)) == doc['sourceSha256'], 'Different native source')
    return helper(doc, revision), doc['imports']


def helper(doc, revision):
    sdk, generated = doc.get('sdkImportLibrarySha256'), doc.get('generatedImportSha256')
    require(bool(sdk) != bool(generated), 'Ambiguous helper library')
    for value in (sdk or generated).values():
        require(len(value) == 64 and len(bytes.fromhex(value)) == 32, 'Different import library digest')
    if generated:
        path = 'tools/rust-qa/prototype/msi/named_imports.py'
        require(sha(blob(revision, path)) == doc['importBuilderSha256'], 'Different import builder')
        return 'generated'
    return 'sdk'


def members(archive, expected):
    names = [item.orig_filename for item in archive.infolist()]
    require(len(names) == len(expected) and set(names) == set(expected), 'Different ZIP members')
    return {name: sha(archive.read(name)) for name in names}


def program(archive, item, libraries):
    name, revision = item['name'], item['revision']
    cpu = 'aarch64' if name.endswith('-arm64') else 'x86_64'
    if name.startswith('windows-compiler-'):
        roles = ['editor', 'worker', 'starter', 'messages']
    elif name.startswith('windows-support-'):
        roles = ['starter', 'messages', 'guard']
    else:
        require(name == 'desktop-consumer-windows-x64', 'Unexpected program type')
        roles = ['notebook']
    expected = [path for role in roles for path in IMAGES[role]]
    hashes = members(archive, expected + ([WORKER] if 'worker' in roles else []))
    records = {}
    for role in roles:
        path, receipt = IMAGES[role]
        image = archive.read(path)
        doc = json.loads(archive.read(receipt))
        digest = (doc['dll'] if role == 'messages' else doc).get('sha256', doc.get('executableSha256'))
        require(doc['revision'] == revision and doc['target'] == cpu + '-pc-windows-msvc'
                and digest == hashes[path], 'Different program build record')
        route, tables = evidence(role, doc, revision, cpu, image, archive)
        counts = imports(archive, path, image, cpu, libraries[cpu], tables)
        records[role] = dict(evidence=route, imports=counts)
        if role in ('starter', 'guard'):
            records[role]['libraries'] = doc.get('sdkImportLibrarySha256') or doc['generatedImportSha256']
        if role == 'messages':
            records[role]['tools'] = {name: data['sha256'] for name, data in doc['tools'].items()}
    return dict(members=hashes, programs=records)


def downstream(revision):
    """Describe only the later link command, never infer execution or recipient access."""
    workflow = blob(revision, '.github/workflows/rust-candidate-windows.yaml').decode()
    line, = [line for line in workflow.splitlines() if 'candidate.py' in line and 'artifacts/payload' in line]
    if 'wixtoolset.sdk.nupkg' in line:
        return 'sdk-util' if 'wixtoolset.util.wixext.nupkg' in line else 'sdk'
    require('--private' in line and WIX in workflow, 'Different WiX source command')
    return 'source'


def check_notices(data, hashes, library):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) == 1591 and archive.testzip() is None, 'Different notice members')
        crate = 'windows_aarch64_msvc'
        for name, digest in library['notices'].items():
            require(sha(archive.read(f'crates/{crate}-0.52.6/{name}')) == digest, 'Different Microsoft notice')
        packages = json.loads(archive.read('portable.spdx.json'))['packages']
        expected = {name: digest for name, digest in hashes.items() if name.endswith('.exe')}
        expected[crate] = library['crate']
        for name, digest in expected.items():
            package, = [p for p in packages if p['name'] == name]
            require(package['checksums'] == [dict(algorithm='SHA256', checksumValue=digest)]
                    and package['licenseConcluded'] == ('MIT' if name == crate else 'NOASSERTION'),
                    'Different portable license or checksum')
        return dict(entries=len(names), packages=len(packages))


def payload(archive, compiler, revision, library):
    """Run 45 includes a portable ZIP and separate message files from the same compiler archive."""
    prefix = 'immich-folder-watch-windows-arm64'
    outer = members(archive, [prefix + '.zip', *IMAGES['messages']])
    for name in IMAGES['messages']:
        require(outer[name] == compiler[name], 'Different message copy')
    expected = {}
    for role in ('editor', 'worker', 'starter'):
        image, receipt = IMAGES[role]
        expected[Path(image).name] = compiler[image]
        expected[Path(image).stem + '-compiler.json'] = compiler[receipt]
    expected['LICENSE'] = sha(blob(revision, 'LICENSE'))
    expected['REVISION.txt'] = sha((revision + '\n').encode())
    with zipfile.ZipFile(io.BytesIO(archive.read(prefix + '.zip'))) as inner:
        names = [*expected, 'README.md', 'SHA256SUMS', 'third-party-notices.zip']
        paths = {name: prefix + '/' + name for name in names}
        hashes = members(inner, paths.values())
        files = {name: hashes[path] for name, path in paths.items()}
        require(expected.items() <= files.items(), 'Different portable program, license or revision')
        sums = sorted(f'{value}  {name}' for name, value in files.items() if name != 'SHA256SUMS')
        require(sorted(inner.read(paths['SHA256SUMS']).decode().splitlines()) == sums, 'Different portable manifest')
        guide = inner.read(paths['README.md'])
        require(all(link in guide for link in (b'](candidate-artifacts.md)', b'](candidate-checks.md)')),
                'Different historical directions')
        notices = check_notices(inner.read(paths['third-party-notices.zip']), files, library)
    return dict(members=outer, portable=files, notices=notices)


def review(snapshot, directory, cache):
    rows = selected(snapshot)
    libraries, references = {}, {}
    for cpu in CRATES:
        libraries[cpu], references[cpu] = library(cache, cpu)
    worker_notices(cache, references['x86_64']['notices'])
    links, results = {}, {}
    for item in sorted(rows, key=lambda row: row['name'].startswith('windows-payload-')):
        key, rev = item['id'], item['revision']
        raw = (directory / (key + '.zip')).read_bytes()
        require(len(raw) == item['bytes'] and 'sha256:' + sha(raw) == item['digest'], 'Different program archive')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if item['name'] == 'windows-payload-arm64':
                compiler, = [r for r in results.values()
                             if r['revision'] == rev and r['name'] == 'windows-compiler-arm64']
                result = payload(archive, compiler['members'], rev, references['aarch64'])
            else:
                result = program(archive, item, libraries)
        if rev not in links:
            links[rev] = downstream(rev)
        results[key] = dict(item, **result)
    return dict(windowsRs=references, workerBindings=WORKER_BINDINGS, downstreamCommands=links, artifacts=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('snapshot', 'directory', 'cache'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    print(json.dumps(review(args.snapshot.read_bytes(), args.directory, args.cache), indent=2, sort_keys=True))
