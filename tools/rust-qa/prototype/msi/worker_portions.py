"""Match retained worker code and generated data to the reviewed installers."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct
import sys
import tarfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor_terms import section
from license_review import NOTICES, UNKNOWN, WORKER, archive, checked, digest, encode, receipt, require
from windows_attributions import ROOT, VENDOR
from worker_terms import ARCH, BINDINGS, GENERATED, MINIMAL_WIX, NAMED_REVISION, REVISION, evidence

REVIEWS = {
    NAMED_REVISION: '76fd5b29e6e43870ea961a92f6e031aee1b988c75f4a5fea60058559c8f71fa7',
    REVISION: 'b234c35a107c897b4f678d5319b21537d1d7785b71f00df355761fb766e2c400',
    MINIMAL_WIX: 'dc3a37edc96893e1dc648bb2158aaeb030cae05c4694dc0c727799fc170abc29',
}
RESULTS = {
    NAMED_REVISION: '99bb0a26a9498f7e205bfcfabd01f74fb0e7db6953eb612be178a6e6747a2774',
    REVISION: 'c124d6ae5d5331ded8a23f3a5fc18cd2e7502eabb60cc27a6a946f4efea191bb',
    MINIMAL_WIX: '0671ad021c141223e4e6488d53a0e1a04d4c2c903adb8f066e5273070c9b8b2d',
}
MACHINES = {'x64': 0x8664, 'arm64': 0xaa64}


def map_sections(lines, first, length):
    """Match the LLD map to its PE section. Keep loose objects separate from archive members."""
    records = defaultdict(lambda: defaultdict(dict))
    end = first
    for line in lines:
        if '.rcgu.o:(.text' not in line:
            continue
        rva, size, _, detail = line.split()
        size = int(size, 16)
        if not size:
            continue
        rva = int(rva, 16)
        require(end <= rva <= first + length - size, 'Overlapping or out-of-range worker code')
        end = rva + size
        path, symbol = detail[:-1].split(':(')
        member = Path(path).name
        owner = member if '/' in path else 'lib' + member.split('.')[0] + '.rlib'
        dest = records[owner][member]
        require(detail.endswith(')') and symbol not in dest, 'Duplicate or malformed map section')
        dest[symbol] = (rva - first, size)
    require(records, 'No worker Rust sections')
    return records


def compare_body(label, original, linked, relocations):
    """Mask only the four bytes of each observed COFF relocation, including ARM instructions."""
    allowed = {'x64': {4, 11}, 'arm64': {3, 4, 6, 7, 9, 10, 11}}[label]
    size = len(original)
    require(size == len(linked), 'Different code length')
    cursor = 0
    for offset, _, kind in sorted(relocations):
        require(kind in allowed and cursor <= offset <= size - 4, 'Unexpected worker relocation')
        require(original[cursor:offset] == linked[cursor:offset], 'Different unrelocated code')
        cursor = offset + 4
    require(original[cursor:] == linked[cursor:], 'Different unrelocated tail')


def compare_object(label, obj, wanted, code):
    """Check all mapped COFF sections together, including short ones in the authenticated image."""
    machine, count, _, symbols, entries, opt = struct.unpack_from('<HHIIIH', obj)
    require(machine == MACHINES[label] and not opt and 20 + 40 * count <= len(obj), 'Invalid COFF header')
    remaining = set(wanted)
    fields = Counter()
    for i in range(count):
        raw, _, _, size, start, table, _, num, _, flags = struct.unpack_from('<8s6I2HI', obj, 20 + 40*i)
        if not flags & 0x20 or not size:
            continue
        name = raw.rstrip(b'\0')
        if name.startswith(b'/'):
            off = symbols + 18 * entries + int(name[1:])
            name = obj[off:obj.index(0, off)]
        symbol = name.decode('ascii')
        if symbol not in wanted:
            continue
        require(symbol in remaining, 'Duplicate COFF section')
        remaining.remove(symbol)
        offset, length = wanted[symbol]
        require(length == size and start + size <= len(obj) and table + num*10 <= len(obj),
                'Unexpected section bounds')
        relocs = list(struct.iter_unpack('<IIH', obj[table:table + 10*num]))
        compare_body(label, obj[start:start + size], code[offset:offset + size], relocs)
        fields.update(kind for _, _, kind in relocs)
    require(not remaining, 'Missing worker code section')
    return fields


def contributions(label, folder, compiler, image, units, runtime):
    """Resolve the actual worker capture, before any shared desktop Cargo output replacement."""
    address, _, code = section(image, compiler['target'], b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    base, = struct.unpack_from('<Q', image, pe + 48)
    with (folder / 'link.map').open() as stream:
        pending = map_sections(stream, address - base, len(code))
    owners = {row['archive']: ('cargo', key) for key, row in units.items() if row.get('linkedSha256')}
    owners.update({row['archive']: ('runtime', key) for key, row in runtime.items()})
    result = {'cargo': {}, 'runtime': {}, 'application': {}}
    expected = compiler['gnullvm']['inputs']
    with tarfile.open(folder / 'link.tar', 'r:') as tar:
        seen = set()
        for item in tar:
            library = Path(item.name).name
            if library not in pending and library not in seen:
                continue
            require(library not in seen and item.isfile(), 'Duplicate worker link input')
            seen.add(library)
            body = tar.extractfile(item).read()
            require(digest(body) == expected[library], 'Different worker link input')
            members = pending.pop(library)
            if library.endswith('.rlib'):
                kind, name = owners[library]
                objects = archive_objects(body, members)
            else:
                require(library.startswith('immich_folder_watch_worker.'), 'Unexpected loose worker object')
                kind, name, objects = 'application', library, {library: body}
            fields = Counter()
            for member, obj in objects.items():
                fields.update(compare_object(label, obj, members[member], code))
            size = sum(n for sections in members.values() for _, n in sections.values())
            require(name not in result[kind], 'Duplicate worker contributor')
            result[kind][name] = dict(input=library, objects=len(members), layoutSha256=digest(encode(members)),
                                      sections=sum(map(len, members.values())), mappedBytes=size,
                                      relocations=dict(fields), comparedBytes=size - 4 * fields.total())
    require(not pending, 'Unmatched worker link members')
    return result


def generated_module(script, version):
    """Expand only the literal PRIVATE template in the three verified upstream scripts."""
    marker = b'const PRIVATE: &str = "\\\n'
    require(script.count(marker) == 1 and b'PRIVATE.replace("$$", &patch_version)' in script,
            'Different private module generator')
    template, end, _ = script.split(marker)[1].partition(b'";\n')
    require(end and b'\\' not in template and b'pub mod __private$$' in template,
            'Unexpected Rust private template')
    return template.replace(b'$$', version.rsplit('.', 1)[1].encode('ascii'))


def generated_sources(units, work, target):
    """Reconstruct every build-script source and compare to the pinned rustc dependency inputs."""
    result = {}
    for package, row in units.items():
        for key, fingerprint in row['generated'].items():
            name, version = package.rsplit(' v', 1)
            owner, filename = key.split('/')
            require(owner == name and key not in result, 'Unexpected generated source')
            crate = ROOT / VENDOR / (name + '-' + version)
            script = (crate / 'build.rs').read_bytes()
            if key == 'libsqlite3-sys/bindgen.rs':
                original = (crate / BINDINGS).read_bytes()
            else:
                original = generated_module(script, version)
            base = work / 'target' / target / 'release/build' / owner
            outputs = sorted(base.glob('*/out/' + filename))
            require(outputs and all(file.read_bytes() == original for file in outputs)
                    and digest(original) == fingerprint == GENERATED[key], 'Different generated Rust source')
            result[key] = dict(package=package, buildScriptSha256=digest(script), sha256=fingerprint,
                               bytes=len(original), sourceGrant='MIT')
    require(result.keys() == GENERATED.keys(), 'Incomplete generated sources')
    return result


def source_files(key, units):
    """Read only the worker's known Cargo tree and recheck all .d source digests as a group."""
    row = units[key]
    folder = ROOT / VENDOR / key.replace(' v', '-')
    files = {name: (folder / name).read_bytes() for name in row['files']}
    require(digest(encode({name: digest(raw) for name, raw in files.items()})) == row['filesSha256'],
            'Different worker source material')
    return files


def archive_objects(body, wanted):
    """Read GNU long names without extracting the captured rlib or relying on later Cargo output."""
    require(body.startswith(b'!<arch>\n'), 'Invalid rlib signature')
    names, found, i = b'', {}, 8
    while i < len(body):
        header = body[i:i + 60]
        size = int(header[48:58])
        i += 60
        require(header[58:] == b'\x60\n' and 0 <= size <= len(body) - i, 'Invalid rlib member')
        name = header[:16].rstrip()
        if name == b'//':
            names = body[i:i + size]
        elif name.startswith(b'/') and name[1:].isdigit():
            start = int(name[1:])
            long_name = names[start:names.index(b'/\n', start)].decode()
            if long_name in wanted:
                require(long_name not in found, 'Duplicate worker member')
                found[long_name] = body[i:i + size]
        i += size + size % 2
    require(i == len(body) and found.keys() == wanted.keys(), 'Missing or truncated worker member')
    return found


def rust_bytes(body):
    """Decode the byte escapes used in the reviewed ICU source literals, including NUL before digits."""
    escapes = {b'0': b'\0', b'n': b'\n', b'r': b'\r', b't': b'\t', b'\\': b'\\', b'"': b'"', b"'": b"'"}

    def escape(match):
        key = match[1]
        if key.startswith(b'x') and len(key) == 3:
            return bytes([int(key[1:], 16)])
        require(key in escapes, 'Unhandled Rust byte escape')
        return escapes[key]
    return re.sub(rb'\\(x[\da-fA-F]{2}|.)', escape, body)


def icu_tables(files, data, pos):
    """Match complete exported byte literals of at least 64 bytes in initialized PE data."""
    matches = []
    scanned = 0
    for name, source in files.items():
        if not name.endswith('.rs.data'):
            continue
        for index, raw in enumerate(re.findall(rb'b"((?:[^"\\]|\\.)*)"', source)):
            blob = rust_bytes(raw)
            if len(blob) < 64:
                continue
            scanned += 1
            offset = data.find(blob)
            if offset >= 0:
                require(data.find(blob, offset + 1) < 0, 'Ambiguous ICU data location')
                matches.append(dict(file=name, index=index, sha256=digest(blob), bytes=len(blob), offset=pos + offset))
    return dict(scanned=scanned, matches=matches, dataLicense='Unicode-3.0')


def encoding_tables(source, license_text):
    """Reconstruct flat integer tables, pairs of bytes and named single-byte decoder fields."""
    require(b'\n'.join(line[3:] for line in source.splitlines()[13:39]) == license_text.strip(),
            'Different WHATWG index grant')
    text = source.decode()
    flat = re.findall(r'static (\w+): \[u(\d+); (\d+)\] = \[([^\]]+)\]', text)
    single = text[text.index('pub static SINGLE_BYTE_DATA'):text.index('static BIG5_ASTRALNESS')]
    fields = re.findall(r'    (\w+): \[([^\]]+)\],', single)
    pairs = re.findall(r'static (\w+): \[\[u8; 2\]; (\d+)\] = \[(.*?)\n\];', text, re.S)
    groups = flat + [(key, '16', '128', raw) for key, raw in fields]
    groups += [(key, '8', str(2 * int(count)), raw.translate(str.maketrans('', '', '[]')))
               for key, count, raw in pairs]
    blobs = {}
    for key, bits, count, raw in groups:
        values = [int(token.strip(), 0) for token in raw.split(',') if token.strip()]
        require(key not in blobs and len(values) == int(count), 'Unexpected encoding table')
        blobs[key] = struct.pack('<' + count + {'8': 'B', '16': 'H', '32': 'I'}[bits], *values)
    require(len(blobs) == 78, 'Different WHATWG table count')
    return blobs


def installed_grant(notices, key, license_file=None):
    """Match the selected notice to the exact vendor file and to the packaged manifest entry."""
    directory = key.replace(' v', '-')
    folder = ROOT / VENDOR / directory
    if not license_file:
        license_file = 'LICENSE-MIT' if (folder / 'LICENSE-MIT').exists() else 'LICENSE'
    path = 'crates/' + directory + '/' + license_file
    raw = (folder / license_file).read_bytes()
    require(raw == notices.read(path) and digest(raw) == json.loads(notices.read('manifest.json'))['notices'][path],
            'Different packaged grant for ' + key)
    return dict(member=path, sha256=digest(raw))


def generated_data(compiler, units, image, notices):
    """Distinguish retained ICU data from merely compiled decoder sources."""
    _, pos, data = section(image, compiler['target'])
    tables = {}
    for key in ('icu_normalizer_data v2.4.0', 'icu_properties_data v2.4.0'):
        tables[key] = dict(icu_tables(source_files(key, units), data, pos),
                           grant=installed_grant(notices, key))
    key = 'encoding_rs v0.8.44'
    grant = installed_grant(notices, key, 'LICENSE-WHATWG')
    arrays = encoding_tables(source_files(key, units)['src/data.rs'], notices.read(grant['member']))
    matches = sorted(name for name, blob in arrays.items() if blob in image)
    tables[key] = dict(dataLicense='BSD-3-Clause', grant=grant, tables=len(arrays), completeMatches=matches,
                       tableHashes=digest(encode({name: digest(raw) for name, raw in arrays.items()})),
                       bytes=sum(map(len, arrays.values())))
    return tables


# These choices cover only the library portions in this program. Preserve
# the unabridged source record with the full package and notice collection.
OUTSIDE = {
    'bitflags v2.13.2': ('MIT', ('CODE_OF_CONDUCT.md',)),
    'const-oid v0.10.3': ('MIT', ('src/db.rs', 'src/db/')),
    'thiserror v2.0.21': ('MIT', ('tests/',)),
    'tinystr v0.8.5': ('Unicode-3.0', ('tests/', 'benches/')),
    'tower v0.5.3': ('MIT', ('src/load/peak_ewma.rs',)),
    'url v2.5.8': ('MIT', ('tests/',)),
}
GUARDED = {
    'miniz_oxide v0.9.1': ('src/inflate/core.rs', 2094, b'infcover.c'),
    'rustls v0.23.46': ('src/crypto/ring/quic.rs', 251, b'picoquic'),
    'utf_types v1.0.0': ('src/utf8.rs', 1727, b'publicdomain/zero/1.0/'),
}


def scope(label, units, decisions, notices):
    """Apply previously reviewed source boundaries to the verified worker's actual compiler inputs."""
    result = {}
    for key in (*OUTSIDE, *GUARDED, 'chacha20 v0.10.2'):
        files = source_files(key, units)
        source = decisions[key]['terms']
        if key in OUTSIDE:
            license_id, excluded = OUTSIDE[key]
            require(not any(path.startswith(excluded) for path in files), 'Review newly compiled donor ' + key)
            basis = dict(outsideInputs=list(excluded))
        elif key in GUARDED:
            path, line, marker = GUARDED[key]
            lines = files[path].splitlines()
            require(lines[line - 1] == b'#[cfg(test)]'
                    and any(x.startswith(b'mod test') for x in lines[line:line+2])
                    and marker in files[path], 'Review changed test boundary ' + key)
            basis = dict(testModule=path, guardLine=line)
            license_id = 'MIT'
        else:
            neon = 'src/backends/neon.rs' in files
            require(neon == (label == 'arm64'), 'Unexpected worker backend')
            basis = dict(neonSourceInput=neon)
            license_id = source if neon else 'MIT'
        require(license_id == source or source.startswith(license_id + ' AND '), 'Different source choice')
        grant = installed_grant(notices, key, 'LICENSE-MIT.md' if key.startswith('miniz_oxide ') else None)
        result[key] = dict(sourceTerms=source, workerPortion=license_id, primaryGrant=grant, **basis)
    return result


def reports_for(reports, revision, label):
    require(revision in REVIEWS, 'Unreviewed worker revision')
    paired = json.loads(checked(reports / 'review.json', REVIEWS[revision]))
    cargo = json.loads(checked(reports / f'worker-cargo-{label}.json', evidence(revision)[label]))
    require(paired['revision'] == cargo['revision'] == revision and cargo['target'] == ARCH[label] + '-pc-windows-gnullvm'
            and paired['distributionApproved'] is False and cargo['distributionApproved'] is False,
            'Mismatched worker reports')
    return paired['targets'][label], cargo


def compare(label, work, archives, reports, revision, manifest):
    """Connect the worker analysis to the authenticated portable and cabinet records."""
    paired, cargo = reports_for(reports, revision, label)
    name = f'windows-payload-{label}-{revision}.zip'
    raw = (archives / name).read_bytes()
    pins = manifest.read_text().splitlines()
    require(digest(raw) + '  ' + name in pins, 'Different original payload')
    prefix = 'immich-folder-watch-windows-' + label
    with archive(raw) as payload, archive(payload.read(prefix + '.zip')) as package:
        image, receipt_raw, credits = [package.read(prefix + '/' + n) for n in (WORKER, receipt(WORKER), NOTICES)]
    compiler = json.loads(receipt_raw)
    require(compiler['revision'] == revision and digest(receipt_raw) == cargo['compilerSha256']
            and paired['openFiles'][WORKER] == digest(image) == cargo['workerSha256']
            and paired['openFiles'][NOTICES] == digest(credits), 'Different compiled worker, receipt or notices')
    with archive(credits) as notices:
        generated = generated_sources(cargo['units'], work, cargo['target'])
        for row in generated.values():
            row['grant'] = installed_grant(notices, row['package'])
        macro_terms = {}
        for unit in compiler['compilerUnits']['units']:
            if 'proc-macro' in unit['kinds']:
                key = unit['package']
                source = paired['sourceDecisions'][key]['terms']
                require(source in {'MIT', 'Unicode-3.0'} and key not in cargo['units'], 'Review macro source')
                macro_terms[key] = dict(sourceLicense=source, grant=installed_grant(notices, key))
        portions = scope(label, cargo['units'], paired['sourceDecisions'], notices)
        data = generated_data(compiler, cargo['units'], image, notices)
    runtime = paired['programs'][WORKER]['rustRuntime']['libraries']
    code = contributions(label, work / (ARCH[label] + '-worker'), compiler, image, cargo['units'], runtime)
    for key, row in code['cargo'].items():
        row['sourceTerms'] = paired['sourceDecisions'][key]['terms']
    for key, row in code['runtime'].items():
        row['librarySelection'] = runtime[key]['selected']
    return dict(workerSha256=digest(image), noticesSha256=digest(credits), generated=generated,
                selectedPortions=portions, hostProceduralMacros=macro_terms,
                generatedData=data, directRustCode=code, licenseConcluded=UNKNOWN)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('reports', type=Path)
    parser.add_argument('builds', type=Path, help='Parent of build-x64 and build-arm64')
    parser.add_argument('--revision', choices=REVIEWS, default=REVISION)
    parser.add_argument('--manifest', type=Path)
    args = parser.parse_args()
    manifest = args.manifest or ROOT / f'docs/rust/candidate-{args.revision[:8]}.sha256'
    targets = {label: compare(label, args.builds / ('build-' + label) / 'gnu-build', args.archives,
                              args.reports, args.revision, manifest) for label in ARCH}
    result = encode(dict(revision=args.revision, pairedReviewSha256=REVIEWS[args.revision],
                         targets=targets, distributionApproved=False))
    require(digest(result) == RESULTS[args.revision], 'Changed worker contributions or grant evidence')
    sys.stdout.buffer.write(result)
