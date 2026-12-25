"""Cross-reference a hosted Linux x64 link capture with the shipped native source notices."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import sys
import tarfile
import tomllib
import zipfile

QA = Path(__file__).resolve().parents[2]
search = sys.path[:]
try:
    sys.path[:0] = [str(QA/'prototype/flatpak'), str(QA/'combined-profile')]
    import source_notices
    import verify_inventory as portable
    from verify_inventory import require, sha
finally:
    sys.path[:] = search

WORKER = portable.DESKTOP + '-worker'
REGISTRY = 'registry+https://github.com/rust-lang/crates.io-index'
SQLITE = 'libsqlite3-sys'
RING = 'ring'
TEST = 'static=ring_core_0_17_14__test'
CORE = 'static=ring_core_0_17_14_'
XLATE = 'crypto/perlasm/x86_64-xlate.pl'
FIAT = 'third_party/fiat/LICENSE'
ORIGINALS = 'candidate/originals.tar'
CACHE = 'artifacts/rust/cargo-home/registry/cache/ifw-originals/'
PROJECTED_CACHE = 'artifacts/rust/cargo-home/registry/cache/reviewed/'
RELOCATIONS = {'PC32', 'PLT32', 'GOTPCREL', 'REX_GOTPCRELX'}


def authenticated(path, expected, limit):
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit and sha(raw) == expected, 'Unexpected archive ' + path.name)
    return raw


def target_archives(program, receipt):
    """Reconcile the compact LLD counts with the target (not host) Cargo units."""
    require(receipt['target'] == portable.TARGET, 'Wrong compiler target')
    expected = Counter((u['targetName'].replace('-', '_'), u['package']) for u in receipt['units']
                       if portable.TARGET in u['compiledFor'] and {'lib', 'rlib'}.intersection(u['kinds']))
    rows = program['targetRlibs']
    require(rows and len({r['library'] for r in rows}) == len(rows), 'Missing or repeated target archives')
    local = Counter()
    totals = Counter()
    for row in rows:
        library = re.fullmatch(r'lib(\w+)-[0-9a-f]{16}\.rlib', row['library'])
        require(library and re.fullmatch('[0-9a-f]{64}', row['packageIdSha256']), 'Invalid Cargo archive')
        name = library[1]
        if 'registryPackage' in row:
            package = row['registryPackage']
            require(sha((REGISTRY + '#' + package).encode()) == row['packageIdSha256'], 'Wrong registry package')
            key = name, package.replace('@', ' v')
            require(expected[key] > 0, 'Unmatched registry compiler unit')
            expected[key] -= 1
        else:
            # Local Cargo IDs include the private build path. Only the target name is portable.
            local[name] += 1
        fields = set(row) - {'packageIdSha256', 'library', 'linkerInput', 'registryPackage'}
        if row['linkerInput'] is False:
            require(not fields, 'Unexpected statistics for an absent archive')
            continue
        counts = {'members', 'extracted', 'retained', 'sections', 'textSections', 'textBytes'}
        require(row['linkerInput'] is True and fields == counts | {'sha256'}
                and re.fullmatch('[0-9a-f]{64}', row['sha256'])
                and all(type(row[k]) is int and row[k] >= 0 for k in counts)
                and row['members'] >= row['extracted'] >= row['retained']
                and row['sections'] >= max(row['retained'], row['textSections'])
                and bool(row['sections']) == bool(row['retained'])
                and (row['textSections'] or not row['textBytes']), 'Invalid archive counts')
        totals['archives'] += 1
        totals.update({k: row[k] for k in counts})
    require(local == Counter(name for name, _ in expected.elements()), 'Unmatched local compiler units')
    for key, limit in [('archives', 'archives'), ('extracted', 'extractedObjects'),
                       ('retained', 'extractedObjectsWithRetainedSections'), ('textSections', 'objectTextSections')]:
        require(totals[key] <= program[limit], 'Archive counts exceed the complete link')
    return dict(compiled=len(rows), linkerInputs=totals['archives'],
                withExtractions=sum(bool(r.get('extracted')) for r in rows),
                withSections=sum(bool(r.get('retained')) for r in rows),
                withText=sum(bool(r.get('textBytes')) for r in rows),
                absent=sorted(r.get('registryPackage', r['library']) for r in rows if not r['linkerInput']))


def replay(raw, revision, archive_sha, files):
    """The separately authenticated archive pins the compact reports, not the unexported LLD files."""
    members = portable.members(raw)
    names = ('result.json', 'object-index.json', 'linked-objects.json')
    require(members.keys() == {'SHA256SUMS', 'link/SHA256SUMS', *('link/' + n for n in names)}
            and members['link/SHA256SUMS'] == ''.join(
                sha(members['link/' + n]) + '  ' + n + '\n' for n in names).encode(), 'Invalid hosted checksums')
    capture, index, trace = (json.loads(members['link/' + n]) for n in names)
    compiler = json.loads(files['compiler.json'])
    require(all(r['revision'] == revision for r in (capture, index, trace, compiler))
            and all(r['archiveSha256'] == archive_sha for r in (capture, index, trace))
            and trace['target'] == capture['target'] == compiler['target'] == portable.TARGET
            and trace['indexSha256'] == sha(members['link/object-index.json'])
            and index['captureSha256'] == sha(members['link/result.json'])
            and trace['compilerSha256'] == capture['compilerReceiptSha256'] == sha(files['compiler.json'])
            and trace['registrySha256'] == compiler['sources']['workerRegistry']
            and trace['workerSha256'] == sha(files[WORKER])
            and trace['preStripSha256'] == capture['programs'][WORKER]['preStripSha256']
            and trace['packages'].keys() == {SQLITE, RING}
            and capture['programs'].keys() == index['programs'].keys() == set(portable.PROGRAMS)
            and not index['programs'][portable.DESKTOP]['nativeLibraries'], 'Different package or object evidence')
    extended = any('targetRlibs' in program for program in index['programs'].values())
    archive_counts = {}
    for name in portable.PROGRAMS:
        require(capture['programs'][name]['shippedSha256'] == index['programs'][name]['shippedSha256']
                == sha(files[name]), 'Different hosted executable ' + name)
        if extended:
            require('targetRlibs' in index['programs'][name], 'Missing target archive report for ' + name)
            archive_counts[name] = target_archives(index['programs'][name], compiler['compilerUnits'][name])
    return trace, index['programs'][WORKER]['nativeLibraries'], members['SHA256SUMS'], archive_counts


def source_archives(archives, revision, sums, lock):
    pin = portable.PINS['INPUTS'][revision]
    path = archives/f'rust-linux-inputs-x86_64-{revision}.zip'
    raw = authenticated(path, pin.sha256, 192 << 20)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        require(archive.namelist().count(ORIGINALS) == 1 and archive.namelist().count('candidate/SHA256SUMS') == 1
                and archive.getinfo(ORIGINALS).file_size <= 192 << 20
                and archive.read('candidate/SHA256SUMS') == sums, 'Wrong original source kit')
        originals = archive.read(ORIGINALS)
    digest = sha(originals)
    require([s for s in sums.decode().splitlines() if s.endswith('  originals.tar')] ==
            [digest + '  originals.tar'], 'Original kit differs from the replay')
    # The current kit stages ring and SQLite unchanged alongside the reduced sources.
    cache = PROJECTED_CACHE if projected_sources(revision) else CACHE
    wanted = {f"{cache}{name}-{row['version']}.crate": name for name, row in lock.items()}
    crates = {}
    with tarfile.open(fileobj=io.BytesIO(originals), mode='r:') as tar:
        for entry in tar:
            if entry.name in wanted:
                name = wanted[entry.name]
                require(entry.isfile() and name not in crates and entry.size <= 16 << 20, 'Invalid crate input')
                data = tar.extractfile(entry).read()
                require(sha(data) == lock[name]['checksum'], 'Different locked archive ' + name)
                crates[name] = data
    require(crates.keys() == lock.keys(), 'Missing original native crate')
    return crates, dict(archiveSha256=pin.sha256, originalsSha256=digest)


def unpack(raw, prefix):
    files = {}
    size = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as archive:
        for item in archive:
            if item.isdir():
                continue
            path = PurePosixPath(item.name).relative_to(prefix)
            size += item.size
            require(item.isfile() and '..' not in path.parts and item.name == prefix + '/' + str(path)
                    and str(path) not in files and len(files) < 1024 and size <= 64 << 20, 'Unexpected crate member')
            files[str(path)] = archive.extractfile(item).read()
    return files


def plan(package, files, record):
    """Predict all native translation units, including unused archive members."""
    if package == SQLITE:
        return {'static=sqlite3': {'sqlite3/sqlite3.c'}}, {}
    inputs = {path: sha(data) for path, data in files.items()
              if PurePosixPath(path).suffix.lower() in source_notices.RING_INPUT_SUFFIXES}
    selection = source_notices.ring_targets(files['build.rs'], inputs)[portable.TARGET]
    require(record['ringSourceInputs'] == inputs and record['ringTargetSelection'] == selection,
            'Wrong target-specific ring inputs')
    direct = {p for p in selection['archSourceCandidates'] if not p.endswith('.pl')}
    generated = selection['generatedFrom']
    return {CORE: direct | generated.keys(), TEST: {selection['testLibraryInput']}}, generated


def generator_inputs(path, generated, files):
    if path not in generated:
        return []
    generator = generated[path]
    parent = posixpath.dirname(generator)
    candidates = re.findall(rb'"\${dir}((?:\.\./)*perlasm/x86_64-xlate\.pl)"', files[generator])
    require(len(candidates) == 1 and posixpath.normpath(parent + '/' + candidates[0].decode()) == XLATE
            and parent + '/x86_64-xlate.pl' not in files, 'Unreviewed translator for ' + generator)
    return [generator, XLATE]


def attribution(path, files, record, notices, credit=None):
    """Tie the reviewed byte ranges to the original crate and the installed notice archive."""
    raw = files[path]
    spans = source_notices.ranges(raw, PurePosixPath(path).suffix.lower())
    if credit is not None:
        spans = source_notices.add_credits(raw, spans, credit)
    row = record['sourceAttributions'].get(path)
    require(spans and row == dict(sha256=sha(raw), ranges=spans), 'Missing or changed attribution ' + path)
    excerpts = source_notices.excerpt_members(row, raw)
    for name, data in excerpts.items():
        require(name in record['notices'] and notices.get(name) == data, 'Unmatched packaged excerpt ' + path)
    return dict(sha256=sha(raw), ranges=len(spans), notices=sorted(excerpts))


def contributions(library, expected, count):
    """Do not count archive presence or extraction as retained machine code."""
    rows = library['members']
    require(len(rows) == len(expected) and {r['source']['path'] for r in rows.values()} == expected,
            'Native object set differs from target source selection')
    totals = Counter(objects=len(rows), withText=0)
    for name, row in rows.items():
        path = row['source']['path']
        text = row['text']
        size = text.get('textBytes', 0)
        sections = text.get('textSections', 0)
        require(re.fullmatch(r'[0-9a-f]{16}-' + re.escape(PurePosixPath(path).stem) + r'\.o', name)
                and re.fullmatch('[a-f0-9]{64}', row['sha256'])
                and isinstance(row['extracted'], bool) and (row['extracted'] or row['retainedSections'] == 0)
                and row['retainedSections'] >= sections >= 0 and bool(size) == bool(sections)
                and text.keys() <= RELOCATIONS | {'identicalBytes', 'relocationBytes', 'movToLea',
                                                'textBytes', 'textSections'}
                and all(type(v) is int and v >= 0 for v in text.values())
                and text.get('relocationBytes', 0) == 4 * sum(text.get(field, 0) for field in RELOCATIONS)
                and text.get('movToLea', 0) <= text.get('REX_GOTPCRELX', 0)
                and size == sum(text.get(field, 0) for field in ('identicalBytes', 'relocationBytes', 'movToLea')),
                'Invalid object contribution ' + name)
        if row['extracted']:
            totals['extracted'] += 1
        totals['withText'] += int(bool(size))
        totals.update(text)
    require(dict(totals) == library['totals'] and count == totals['extracted'],
            'Native object counts disagree')
    return dict(totals)


def reconcile(package, lock, raw, evidence, counts, notices, manifest, spdx, credits):
    version = lock['version']
    prefix = f'{package}-{version}'
    key = f'{package} v{version}'
    record = manifest['packages'][key]
    additional = credits.get(key)
    if additional is not None:
        require(additional['archiveSha256'] == sha(raw), 'Wrong source credit archive for ' + key)
    credited = additional['files'] if additional is not None else {}
    files = unpack(raw, prefix)
    entries = [p for p in spdx['packages'] if p['name'] == package and p['versionInfo'] == version]
    url = f'https://static.crates.io/crates/{package}/{prefix}.crate'
    require(len(entries) == 1 and entries[0]['checksums'] == [dict(algorithm='SHA256', checksumValue=sha(raw))]
            and entries[0]['downloadLocation'] == record['upstreamArchive'] == url
            and lock['source'] == REGISTRY and evidence['packageId'] == f'{REGISTRY}#{package}@{version}'
            and sha(raw) == lock['checksum'] == evidence['crateSha256'] == record['archiveSha256']
            and evidence['verifiedSourceFiles'] == len(files) and not record['compilerTree']['transformations'],
            'Native source identity differs ' + package)
    groups, generated = plan(package, files, record)
    directives = manifest['programs'][WORKER]['nativeBuildDirectives'][key]
    require(sorted(groups) == sorted(directives) and groups.keys() == evidence['libraries'].keys(),
            'Unexpected build-script archive ' + package)
    whole = ['LICENSE', 'sqlite3/sqlite3.h'] if package == SQLITE else [
        'LICENSE', 'LICENSE-BoringSSL', 'LICENSE-other-bits', FIAT, 'build.rs']
    if package == SQLITE:
        require(record['sqlitePublicDomainHeader'] == f'crates/{prefix}/sqlite3/sqlite3.h',
                'Different SQLite header reference')
    originals = {}
    for path in whole:
        name = f'crates/{prefix}/{path}'
        require(notices.get(name) == files[path] and name in record['notices'], 'Missing original ' + name)
        originals[name] = sha(files[path])
    libraries, sources = {}, {}
    for group, paths in groups.items():
        library = evidence['libraries'][group]
        totals = contributions(library, paths, counts[group])
        if group == TEST:
            require(counts[group] == 0, 'Unexpected test library extraction')
        else:
            require(totals['withText'] > 0, 'No retained text for ' + group)
        members = {}
        for name, member in library['members'].items():
            origin = member['source']
            path = origin['path']
            require(origin['sha256'] == record['retainedNativeInputs'][path] == sha(files[path])
                    and origin['kind'] == ('DWARF' if package == RING else 'STT_FILE+SQLITE_SOURCE_ID'),
                    'Different native source ' + path)
            if package == SQLITE:
                ids = re.findall(rb'^#define SQLITE_SOURCE_ID\s+"([^"]+)"', files[path], re.M)
                require(ids == [origin['sourceId'].encode()], 'SQLite source ID differs')
            via = generator_inputs(path, generated, files)
            attribution_paths = via or [path]
            if path.startswith('third_party/fiat/asm/'):
                attribution_paths = [f'crates/{prefix}/{FIAT}']
            else:
                for source in attribution_paths:
                    if source not in sources:
                        sources[source] = attribution(source, files, record, notices, credited.get(source))
            members[name] = dict(source=origin, objectSha256=member['sha256'], extracted=member['extracted'],
                                 retainedSections=member['retainedSections'],
                                 textSections=member['text'].get('textSections', 0),
                                 textBytes=member['text'].get('textBytes', 0), attributionPaths=attribution_paths)
        libraries[group] = dict(archiveSha256=library['sha256'], totals=totals, members=members)
    return dict(crateSha256=sha(raw), packageId=evidence['packageId'], spdxId=entries[0]['SPDXID'],
                originalFiles=originals, sourceExcerpts=sources, libraries=libraries)


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', portable.ROOT, *args], timeout=30,
                                   env=dict(PATH='/usr/bin:/bin', GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='',
                                            GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1'))


PROJECTED_CREDITS = 'ca1ce443c01ebd8c4d8f2b4e89f3649b776fb8c5a030397037e7182b259f05be'
NINE_CREDITS = 'b709b882ec3501fe10666aa1dcf140a98e29a12a89364e0dd6c53ce63f2654fc'
FIRST_CREDITS = 'bc01c2f867637c7c89b8590c01b73ea41ec0058a8da45278c5003edcadd24618'
PROJECTED_INVENTORY = '75f223b2f12d6ec0dcb379b57b82ba3cf84ad9f7dbff9c4b895338c1aabfb890'
BEFORE_FIXTURES = '98e86ad56bd950f48c1b2b29dd3933eee239a9fe83523f37a4781a9ceb689496'
NINE_INVENTORY = '109b3c5e68614db12e4ccd215d784a9c9c438b96778d365082aa60647dc057cf'
FIRST_INVENTORY = '1920f92836d34816d2fa834954fda76887e4ab599cdbaa134ce79708d83705f2'


def projection_review(revision):
    path = 'tools/rust-qa/combined-profile/review.json'
    profile = json.loads(git('cat-file', 'blob', revision + ':' + path))['inventorySha256']
    return {FIRST_INVENTORY: FIRST_CREDITS, NINE_INVENTORY: NINE_CREDITS,
            BEFORE_FIXTURES: PROJECTED_CREDITS, PROJECTED_INVENTORY: PROJECTED_CREDITS}.get(profile)


def projected_sources(revision):
    return projection_review(revision) is not None


# These comment inventories also require the original half REUSE declaration.
REUSE_CREDIT_REVIEWS = {
    PROJECTED_CREDITS, NINE_CREDITS, FIRST_CREDITS,
    'ef213dc2147ed2ebce253d1d361405eab7300276ca927eea082a01a6dcef0685',
    '61631f581c9685c51dbfb3d26d8b6dad30ebde33fdc8ea6ea04e7d26d5ee7bb5',
}
CREDIT_REVIEWS = REUSE_CREDIT_REVIEWS | {
    'e443138a7b7483f9846fc7e5245df0bebc0407ef9806e1cf289f88e83da47644',
}


def source_credits(revision):
    # Older packages were built before the review of unmarked author comments.
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected original revision')
    path = 'tools/rust-qa/combined-profile/source-credits.json'
    entry = git('ls-tree', '-z', revision, '--', path)
    if not entry:
        return {}
    raw = git('cat-file', 'blob', revision + ':' + path)
    require(entry.startswith(b'100644 blob ') and sha(raw) in CREDIT_REVIEWS,
            'Changed source credit review')
    return json.loads(raw)


def verify(archives, revision, link_archive, link_sha256):
    tar, receipt, bundle = portable.inputs(archives, revision)
    files = portable.unpack_portable(tar)
    compiler = json.loads(files['compiler.json'])
    portable.verify_notices(files, revision, compiler)
    built = json.loads(receipt)
    require(built['revision'] == revision and built['portableSha256'] == sha(tar)
            and built['bundleSha256'] == sha(bundle) and built['files']['bin/' + WORKER] == sha(files[WORKER])
            and built['files']['share/licenses/' + portable.APP + '/' + portable.NOTICE] == sha(files[portable.NOTICE]),
            'Different Flatpak build receipt')
    raw = authenticated(link_archive, link_sha256, 1 << 20)
    trace, counts, sums, target_counts = replay(raw, revision, sha(tar), files)
    data = git('show', revision + ':rust/Cargo.lock')
    credits = source_credits(revision)
    require(sha(data) == compiler['locks']['Cargo.lock'], 'Wrong worker lock')
    rows = [r for r in tomllib.loads(data.decode())['package'] if r['name'] in (SQLITE, RING)]
    require(len(rows) == 2 and {r['name'] for r in rows} == {SQLITE, RING}, 'Ambiguous native package selection')
    lock = {r['name']: r for r in rows}
    crates, kit = source_archives(archives, revision, sums, lock)
    notices = portable.members(files[portable.NOTICE])
    manifest = json.loads(notices['manifest.json'])
    spdx = json.loads(notices['portable.spdx.json'])
    require(set(counts) == {CORE, TEST, 'static=sqlite3'}, 'Review changed native providers')
    packages = {key: reconcile(key, lock[key], raw, trace['packages'][key], counts, notices, manifest, spdx, credits)
                for key, raw in crates.items()}
    return dict(revision=revision, target=portable.TARGET, linkArchiveSha256=link_sha256, sourceKit=kit,
                archiveSha256=sha(tar), workerSha256=sha(files[WORKER]), noticesSha256=sha(files[portable.NOTICE]),
                spdxSha256=sha(notices['portable.spdx.json']), flatpakSha256=sha(bundle), packages=packages,
                **({'targetArchives': target_counts} if target_counts else {}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=portable.PINS['OUTPUTS'], required=True)
    parser.add_argument('--link-archive', type=Path, required=True)
    parser.add_argument('--link-sha256', required=True)
    parser.add_argument('archives', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.archives, args.revision, args.link_archive, args.link_sha256), indent=2, sort_keys=True))
