"""Verify the SQLite and ring native objects in an offline Linux x64 worker link."""
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tarfile
import tempfile
import tomllib


TARGET = 'x86_64-unknown-linux-gnu'
WORKER = 'immich-folder-watch-worker'
ARCHIVE = 'immich-folder-watch-linux-x64'
PACKAGES = ('ring', 'libsqlite3-sys')
REGISTRY = 'registry+https://github.com/rust-lang/crates.io-index'
RELOCATIONS = {2: 'PC32', 4: 'PLT32', 9: 'GOTPCREL', 42: 'REX_GOTPCRELX'}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verified(path, digest):
    check(file_hash(path) == digest, f'Hash mismatch for {path.name}')
    return path


def record(path, digest):
    data = path.read_bytes()
    check(sha(data) == digest, f'Hash mismatch for {path.name}')
    return json.loads(data)


def unique(items, label):
    values = list(items)
    check(len(values) == 1, 'Expected one ' + label)
    return values[0]


def source_inputs(project, compiler, hosted):
    """Anchor the actual compiler inputs in the portable receipt, lock and original crates."""
    lock = verified(project/'rust/Cargo.lock', compiler['locks']['Cargo.lock'])
    locked = tomllib.loads(lock.read_text(encoding='utf-8'))['package']
    root = project/'artifacts/rust'
    digest = compiler['sources']['workerRegistry']
    workspace = root/'workspace-sources'/digest
    manifest = record(workspace/'source-manifest.json', digest)
    packages = {}
    for package in PACKAGES:
        entry = unique((r for r in locked if r['name'] == package), package + ' lock entry')
        check(entry['source'] == REGISTRY, 'Unexpected registry')
        version = entry['version']
        name = f'{package}-{version}'
        selected = unique((r for r in manifest['packages'] if r['name'] == name), name)
        files = selected['files']
        cache = root/('cargo-home' if hosted else 'assessment-cache')/'registry/cache'
        crate = unique(cache.glob('*/'+name+'.crate'), 'original archive for '+name)
        verified(crate, entry['checksum'])
        vendor = workspace/'vendor'/name
        checksum = json.loads((vendor/'.cargo-checksum.json').read_bytes())
        check(not selected['changes'] and selected['original_archive_sha256'] == entry['checksum']
              and checksum == {'package': entry['checksum'], 'files': files}, 'Changed source record for '+name)
        actual = {f.relative_to(vendor).as_posix() for f in vendor.rglob('*') if f.is_file()}
        check(actual == files.keys() | {'.cargo-checksum.json'}, 'Unexpected vendor files for '+name)
        with tarfile.open(crate, 'r:gz') as archive:
            members = [r for r in archive if r.isfile()]
            check(len(members) == len(files) and {r.name for r in members} == {name+'/'+f for f in files},
                  'Unexpected crate members for '+name)
            for item in members:
                relative = item.name[len(name)+1:]
                check(sha(archive.extractfile(item).read()) == files[relative], 'Archive file mismatch: '+relative)
                verified(vendor/relative, files[relative])
        packages[package] = (f'{REGISTRY}#{package}@{version}', vendor, files, entry['checksum'])
    return packages


def object_source(path, package, vendor, files, worker, roots):
    """Resolve the compilation unit from the retained .o, independently of the link map."""
    def readelf(*args):
        return subprocess.check_output(['readelf', '-W', '-wN', *args, path],
                                       env={**os.environ, 'LC_ALL': 'C', 'DEBUGINFOD_URLS': ''}, text=True)
    if package == 'ring':
        info = readelf('-wi')
        check(info.count('(DW_TAG_compile_unit)') == 1, 'Expected one ring compilation unit')
        name = re.search(r'DW_AT_name\s+:(?: [^\n]*?:)? (/[^\n]+)', info.split('\n <1>', 1)[0])
        check(name, 'Missing DWARF compilation unit')
        unit = Path(name[1])
        source = unique((unit.relative_to(base).as_posix() for base in roots if unit.is_relative_to(base)),
                        'reviewed ring source root')
        check(source in files and source.endswith(('.c', '.S')), 'Unreviewed ring source')
        origin = dict(kind='DWARF', path=source)
    else:
        source_name = unique(re.findall(r'\bFILE\s+LOCAL\s+DEFAULT\s+ABS\s+(\S+)', readelf('-s')),
                             'SQLite STT_FILE symbol')
        check(source_name == 'sqlite3.c', 'Unexpected SQLite translation unit')
        source = unique((s for s in files if Path(s).name == source_name), 'SQLite amalgamation')
        source_id = unique(re.findall(rb'^#define SQLITE_SOURCE_ID\s+"([^"]+)"',
                                      (vendor/source).read_bytes(), re.M), 'SQLite source ID')
        check(source_id in path.read_bytes() and source_id in worker, 'SQLite source ID mismatch')
        origin = dict(kind='STT_FILE+SQLITE_SOURCE_ID', path=source, sourceId=source_id.decode('ascii'))
    check(path.name.split('-', 1)[1] == Path(source).stem+'.o', 'Object basename disagrees with source')
    return dict(origin, sha256=files[source])


def elf_sections(data, expected):
    """Read ELF64 little-endian section headers. This probe supports the native x64 pair only."""
    def read(fmt, offset):
        return struct.unpack_from('<' + fmt, data, offset)
    check(data[:7] == b'\x7fELF\x02\x01\x01' and read('HH', 16) == (expected, 62),
          'Expected little-endian x86-64 ELF')
    offset, = read('Q', 40)
    width, count, string_index = read('3H', 58)
    check(width == 64 and 0 < string_index < count, 'Bad section headers')
    entries = [read('IIQQQQIIQQ', offset + width*i) for i in range(count)]

    def content(section):
        pos, size = section[4:6]
        check(pos + size <= len(data), 'Section extends beyond ELF')
        return data[pos:pos+size]

    strings = content(entries[string_index])
    for i, section in enumerate(entries):
        name = strings[section[0]:strings.index(b'\0', section[0])].decode()
        kind, flags, address = section[1:4]
        if kind == 1 and flags & 4:
            yield i, name, address, content(section), None
        elif kind in (4, 9):
            check(kind == 4 and section[9] == 24, 'Expected ELF64 RELA relocations')
            yield i, name, address, content(section), section[7]


def compare_text(original, linked, relocations):
    """Compare every non-displacement byte, accounting for an exact MOV-to-LEA relaxation."""
    check(len(original) == len(linked), 'Mapped input and output section sizes differ')
    expected = bytearray(original)
    previous = 0
    counters = Counter()
    for offset, kind in sorted(relocations):
        check(kind in RELOCATIONS and previous <= offset <= len(original)-4,
              'Unsupported, out-of-bounds or overlapping relocation')
        counters[RELOCATIONS[kind]] += 1
        if kind == 42 and offset >= 3 and linked[offset-2] != original[offset-2]:
            check(offset-3 >= previous and 0x48 <= original[offset-3] <= 0x4f
                  and original[offset-2] == 0x8b and original[offset-1] & 0xc7 == 5
                  and linked[offset-2] == 0x8d, 'Unexpected REX_GOTPCRELX instruction change')
            expected[offset-2] = 0x8d
            counters['movToLea'] += 1
        previous = offset + 4
        expected[offset:previous] = linked[offset:previous]
        counters['relocationBytes'] += 4
    check(expected == linked, 'Text bytes differ outside supported relocations')
    counters.update(textSections=1, textBytes=len(original),
                    identicalBytes=len(original)-counters['relocationBytes']-counters['movToLea'])
    return counters


def verify_code(data, mapped, retained, text, base):
    sections, relocations = {}, defaultdict(list)
    for index, name, _, content, target in elf_sections(data, 1):
        if target is None:
            check(name not in sections, 'Ambiguous object section')
            sections[name] = (index, content)
        else:
            for offset, info, _ in struct.iter_unpack('<QQq', content):
                relocations[target].append((offset, info & 0xffffffff))
    totals = Counter()
    for name, address, size in mapped:
        start = address-base
        check(name in sections and 0 <= start <= len(text)-size, 'Unknown or out-of-range mapped section')
        index, code = sections.pop(name)
        totals.update(compare_text(code, text[start:start+size], relocations[index]))
    for key in ('textSections', 'textBytes'):
        check(totals[key] == retained.get(key, 0), 'LLD text accounting differs from object index')
    return totals


def text_map(lines):
    header = next(lines).split()
    check(header == ['VMA', 'LMA', 'Size', 'Align', 'Out', 'In', 'Symbol'], 'Unknown LLD map header')
    syntax = re.compile(r'\s*([0-9a-f]+)\s+[0-9a-f]+\s+([0-9a-f]+)\s+\d+( +)(.*)')
    mapped = defaultdict(list)
    output = None
    for line in lines:
        match = syntax.fullmatch(line.rstrip('\n'))
        check(match and len(match[3]) in (1, 9, 17), 'Malformed LLD map row')
        address, size, spaces, label = match.groups()
        if len(spaces) == 1:
            output = label
        elif len(spaces) == 9 and output == '.text':
            origin, sep, name = label.rpartition(':(')
            check(sep and name.endswith(')'), 'Malformed LLD text entry')
            mapped[origin.lstrip('/')].append((name[:-1], int(address, 16), int(size, 16)))
    return mapped


def member_names(path):
    with path.open('rb') as stream:
        check(stream.read(8) == b'!<arch>\n', 'Expected a regular ar archive')
    names = subprocess.check_output(['ar', 't', path], text=True).splitlines()
    check(len(names) == len(set(names)), 'Duplicate archive member')
    return set(names)


def linked_archive(tar, target, prefix, key, info):
    """Match the actual linker's Rlib bytes before querying the retained local copy."""
    expected = info['sha256']
    relative = Path('/'+key).relative_to(prefix)
    check('..' not in relative.parts, 'Outside the worker target')
    path = verified(target/relative, expected)
    member = unique((r for r in tar.getmembers() if r.name == 'final-link/'+key), 'LLD archive input')
    check(member.isfile() and sha(tar.extractfile(member).read()) == expected, 'LLD reproducer Rlib mismatch')
    return path


@dataclass
class WorkerLink:
    """Local artifacts, paths as seen by LLD and the corresponding stripped executable."""
    target: Path
    prefix: Path
    rows: list
    extracted: set
    mapped: dict
    worker: bytes
    text: bytes
    base: int
    ranges: list = field(default_factory=list)


def verify_library(group, package, vendor, files, rlib, info, roots, link):
    """Check all objects, distinguishing archive presence, extraction and surviving code."""
    relative = Path(group['path'])
    check(not relative.is_absolute() and '..' not in relative.parts, 'Outside the worker target')
    path = verified(link.target/relative, group['sha256'])
    name = group['library']
    script = unique((row for row in link.rows if row['reason'] == 'build-script-executed'
                     and row['package_id'] == group['packageId'] and name in row['linked_libs']),
                    'build-script link record')
    check(name.startswith('static=') and path.name == 'lib'+name[7:]+'.a'
          and script['out_dir'] == str(link.prefix/relative.parent)
          and 'native='+script['out_dir'] in script['linked_paths'], 'Wrong build-script archive')
    names = member_names(path)
    check(len(names) == group['archiveMemberCount'] and group['matchedExtractions'].keys() <= names,
          'Native archive member count or extraction mismatch')
    members, totals = {}, Counter()
    origin = (link.prefix/rlib.relative_to(link.target)).as_posix().lstrip('/')
    for member in sorted(names):
        check(re.fullmatch(r'[0-9a-f]{16}-[\w.-]+\.o', member), 'Unexpected native object name')
        loose = path.with_name(member)
        data = loose.read_bytes()
        for archive in (path, rlib):
            check(subprocess.check_output(['ar', 'p', archive, member]) == data, 'Native member mismatch: '+member)
        source = object_source(loose, package, vendor, files, link.worker, roots)
        identifier = f'{origin}({member})'
        match = group['matchedExtractions'].get(member)
        check((match is not None) == (identifier in link.extracted) == (member in info['extracted']),
              'LLD and object index disagree on extraction: '+member)
        retained = {}
        if match is not None:
            check(match == info['extracted'][member] and match['sha256'] == sha(data), 'Wrong extraction digest')
            retained = match['retained']
            totals['extracted'] += 1
        sections = link.mapped.get(identifier, [])
        code = verify_code(data, sections, retained, link.text, link.base)
        link.ranges.extend((start, start+size) for _, start, size in sections if size)
        totals.update(code)
        totals['objects'] += 1
        totals['withText'] += int(bool(code['textBytes']))
        members[member] = dict(sha256=sha(data), source=source, extracted=match is not None,
                               retainedSections=retained.get('sections', 0), text=dict(code))
    return dict(sha256=group['sha256'], members=members, totals=dict(totals))


def source_roots(compiler, vendor, hosted):
    if not hosted:
        return {Path('/worker-registry')/vendor.name}
    # build_linux stages the Git archive and symlinks workspace-sources.
    # Depending on path canonicalization, DWARF can retain either spelling.
    staged = Path(tempfile.gettempdir())/('ifw-prototype-build-'+compiler['revision'][:8])/'source'
    # Cargo can preserve "rust/.." from the locked directory-source setting in DW_AT_name.
    # Accept only those concrete spellings, including the archive's former staging path.
    relative = Path('artifacts/rust/workspace-sources')/compiler['sources']['workerRegistry']/'vendor'/vendor.name
    project = vendor.parents[len(relative.parts)-1]
    check(project/relative == vendor, 'Unexpected hosted vendor location')
    bases = {project, staged}
    return {vendor.resolve()} | {root/relative for base in bases for root in (base, base/'rust/..')}


def trace(project, target, folder, compiler, worker, index, hosted):
    prefix = target if hosted else Path('/build')
    packages = source_inputs(project, compiler, hosted)
    base, text = unique(((address, data) for _, name, address, data, _ in elf_sections(worker, 3)
                         if name == '.text'), 'worker text section')
    rows = [json.loads(line) for line in (folder/'cargo.jsonl').read_text(encoding='utf-8').splitlines()]
    with (folder/'why-extract.tsv').open(encoding='utf-8') as stream:
        extracted = [row['extracted'].lstrip('/') for row in csv.DictReader(stream, delimiter='\t', quoting=csv.QUOTE_NONE)]
    check(len(extracted) == len(set(extracted)), 'Duplicate linker extraction')
    with (folder/'link.map').open(encoding='utf-8') as stream:
        mapped = text_map(stream)
    link = WorkerLink(target, prefix, rows, set(extracted), mapped, worker, text, base)
    results = {}
    with tarfile.open(folder/'final-link.tar', 'r:') as tar:
        for package, (package_id, vendor, files, crate_sha) in packages.items():
            key, info = unique(((key, info) for key, info in index['inputs'].items()
                                if info.get('packageId') == package_id and key.endswith('.rlib')), 'worker Rlib')
            rlib = linked_archive(tar, target, prefix, key, info)
            names = member_names(rlib)
            check(len(names) == info['archiveMemberCount'], 'Rlib member count mismatch')
            native = {n for n in names if n.endswith('.o') and not n.endswith('.rcgu.o')}
            groups = [g for g in index['nativeBuildScripts'] if g['packageId'] == package_id]
            libraries, seen = {}, set()
            roots = source_roots(compiler, vendor, hosted)
            for group in groups:
                name = group['library']
                check(name not in libraries, 'Duplicate native archive')
                library = verify_library(group, package, vendor, files, rlib, info, roots, link)
                check(not seen.intersection(library['members']), 'Duplicate native object provider')
                seen.update(library['members'])
                libraries[name] = library
            check(seen == native and any(r['totals'].get('textBytes') for r in libraries.values()),
                  'Missing native contributions: '+package)
            results[package] = dict(packageId=package_id, crateSha256=crate_sha, verifiedSourceFiles=len(files),
                                    rlibSha256=info['sha256'], libraries=libraries)
    ranges = sorted(link.ranges)
    check(all(last <= start for (_, last), (start, _) in zip(ranges, ranges[1:])), 'Overlapping native text ranges')
    return results


def verify_inputs(evidence, target, project, package, archive_sha256, index_sha256, hosted):
    summary = record(evidence/'object-index.json', index_sha256)
    capture = record(evidence/'result.json', summary['captureSha256'])
    folder = evidence/WORKER
    proof = capture['programs'][WORKER]
    pins = summary['programs'][WORKER]
    index = record(folder/'object-index.json', pins['objectIndexSha256'])
    for name in ('link.map', 'cargo.jsonl', 'why-extract.tsv', 'final-link.tar'):
        verified(folder/name, proof['outputs'][name])
    path = verified(package/(ARCHIVE+'.tar.gz'), archive_sha256)
    with tarfile.open(path, 'r:gz') as archive:
        def shipped(name):
            item = unique((r for r in archive.getmembers() if r.name == ARCHIVE+'/'+name), name)
            check(item.isfile(), 'Expected a regular package member')
            return archive.extractfile(item).read()
        worker, receipt = shipped(WORKER), shipped('compiler.json')
    compiler = json.loads(receipt)
    check(summary['archiveSha256'] == capture['archiveSha256'] == archive_sha256
          and summary['revision'] == capture['revision'] == compiler['revision']
          and capture['target'] == compiler['target'] == TARGET
          and capture['compilerReceiptSha256'] == sha(receipt)
          and sha(worker) == compiler['executables'][WORKER]['sha256'] == pins['shippedSha256']
          == proof['shippedSha256'] == index['shippedSha256']
          and proof['preStripSha256'] == index['preStripSha256'], 'Different package, build or linker replay')
    verified(target/TARGET/'release'/WORKER, proof['preStripSha256'])
    return dict(revision=compiler['revision'], target=TARGET, archiveSha256=archive_sha256,
                indexSha256=index_sha256, workerSha256=sha(worker), preStripSha256=proof['preStripSha256'],
                registrySha256=compiler['sources']['workerRegistry'], compilerSha256=sha(receipt),
                packages=trace(project, target, folder, compiler, worker, index, hosted))


def verify(build, evidence, archive_sha256, index_sha256):
    """Check a completed offline replay against independent archive and root index digests."""
    return verify_inputs(evidence, build/'cargo-target/worker', build/'project', build/'linux-x64',
                         archive_sha256, index_sha256, False)


def verify_hosted(evidence, target_dir, project, package):
    """Run after index_hosted in a verified clean replay, before removing any linker inputs."""
    return verify_inputs(evidence, target_dir/'worker', project, package,
                         file_hash(package/(ARCHIVE+'.tar.gz')), file_hash(evidence/'object-index.json'), True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--index-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.build_dir, args.evidence, args.archive_sha256, args.index_sha256)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write('\n')
