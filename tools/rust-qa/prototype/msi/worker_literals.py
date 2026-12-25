"""Resolve optimized decoder tables and cross-crate Rust specializations in both 6860e960 workers."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from editor_portions import code_symbols
from editor_terms import section
from license_review import NOTICES, UNKNOWN, WORKER, archive, checked, digest, encode, receipt, require
from worker_portions import RESULTS, ROOT, VENDOR, source_files
from worker_rights import check_compiler, check_delivery, offsets
from worker_terms import ARCH, MINIMAL_WIX as REVISION

EVIDENCE = '29dfaa662adb3ba0436deee540d33e67710ca935a47a180e4092cb855f1a5277'
BROTLI = 'brotli-decompressor v6.4.2'
TRAIT = 'alloc-no-stdlib v3.0.0'
ALLOC = 'alloc-stdlib v0.3.0'
ARRAY = 'arraydeque v0.5.1'
TASK = 'futures-task v0.3.34'
SOCKET = 'tokio-tungstenite v0.30.0'
TERMS = {BROTLI: 'BSD-3-Clause AND MIT', TRAIT: 'BSD-3-Clause', ALLOC: 'BSD-3-Clause',
         ARRAY: 'MIT', TASK: 'MIT', SOCKET: 'MIT'}
WAKER = ('clone_arc_raw', 'wake_arc_raw', 'wake_by_ref_arc_raw', 'drop_arc_raw')


def padded(rows, count, size):
    require(len(rows) == count and 0 < count <= size, 'Different Brotli record count')
    return b''.join(rows + rows[:1] * (size - count))


def command(row):
    """The two 16-bit offsets precede the four single-byte fields in these images."""
    insert, copy, distance, context, first, second = row
    return struct.pack('<HHBBbB', first, second, insert, copy, distance, context)


def prefix_tables(source):
    require(b'[kBlockLengthPrefixCodeRaw[0]; 32]' in source and b'[kCmdLutRaw[0]; 1024]' in source,
            'Changed Brotli padding')
    blocks = re.findall(rb'PrefixCodeRange\s*\{\s*offset:\s*(\d+),\s*nbits:\s*(\d+),\s*\}', source)
    ranges = [struct.pack('<HBx', int(a), int(b)) for a, b in blocks]
    fields = (b'insert_len_extra_bits', b'copy_len_extra_bits', b'distance_code', b'context',
              b'insert_len_offset', b'copy_len_offset')
    pattern = rb'CmdLutElement \{\s*' + b''.join(key + rb':\s*(-?\w+),\s*' for key in fields) + b'}'
    commands = [command([int(x, 0) for x in row]) for row in re.findall(pattern, source)]
    return dict(blockLengths=padded(ranges, 26, 32), commands=padded(commands, 704, 1024))


def decoder(files, data, pos):
    blobs = prefix_tables(files['src/prefix.rs'])
    source = files['src/context.rs'].split(b'pub static kContextLookup')[1].split(b'=')[1].split(b'];')[0]
    blobs['context'] = bytes(map(int, re.findall(rb'\d+', re.sub(rb'/\*.*?\*/', b'', source, flags=re.S))))
    source = files['src/transform.rs']
    raw = source.split(b'const kPrefixSuffix')[1].split(b'];')[0]
    blobs['affixes'] = bytes(int(x, 16) for x in re.findall(rb'0x[0-9a-f]{2}', raw))
    names = {key: int(n) for key, n in re.findall(rb'const (\w+): u8 = (\d+);', source)}
    fields = re.findall(rb'prefix_id:\s*(\w+),\s*transform:\s*(\w+),\s*suffix_id:\s*(\w+),', source)
    blobs['transforms'] = bytes(names[key] for row in fields for key in row)
    require(len(blobs['context']) == 2048 and len(blobs['affixes']) == 208
            and len(fields) == 121, 'Changed Brotli transform or context data')
    return {name: dict(sha256=digest(raw), bytes=len(raw),
                       fileOffsets=offsets(data, raw, 2 if name == 'blockLengths' else 1, pos))
            for name, raw in blobs.items()}


def format_record(source, data, base, pos):
    """Recover the template fragment, its argument value and the pointer/length pair."""
    values = re.findall(rb'const CAPERROR: &str = "([^"]+)";', source)
    templates = re.findall(rb'write!\(f, "([^"]+)\{\}", CAPERROR\)', source)
    require(len(values) == len(templates) == 1, 'Different CapacityError format')
    value, prefix = values[0], templates[0]
    start, = offsets(data, value, 1, pos)
    record = struct.pack('<QQ', base + start - pos, len(value)) + bytes([len(prefix)]) + prefix + b'\xc0\0'
    location, = offsets(data, record, 1, pos)
    require(prefix + value not in data, 'Unexpected folded CapacityError message')
    return dict(valueOffset=start, recordOffset=location, recordSha256=digest(record))


def callback_table(source, addresses, data, pos):
    match = re.findall(rb'RawWakerVTable::new\(([^)]+)\)', source)
    expected = b''.join(name.encode() + b'::<W>,' for name in WAKER)
    require(len(match) == 1 and b''.join(match[0].split()) == expected,
            'Changed worker callback order')
    entries = [addresses[k] for k in WAKER]
    require(len(set(entries)) == 4, 'Aliased worker callbacks')
    raw = struct.pack('<4Q', *entries)
    location, = offsets(data, raw, 1, pos)
    return dict(fileOffset=location, bytes=len(raw), sha256=digest(raw))


def symbols(image, machine):
    """Require named function definitions with the actual generic arguments, beyond crate names."""
    address, first, code = section(image, machine, b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    start, count, size = struct.unpack_from('<IIH', image, pe + 12)
    require(image[pe + 24 + size:pe + 32 + size] == b'.text\0\0\0', 'Unexpected code section order')
    entries = list(code_symbols(image, start, count, 1, len(code)))
    crate = r'Cs[0-9A-Za-z]+_'
    worker = crate + '26immich_folder_watch_worker'
    brotli = crate + '19brotli_decompressor'
    std = crate + '12alloc_stdlib9std_alloc'
    decode = '_RINvNt' + brotli + '6decode'
    standard = 'NtNt' + std + '13StandardAlloc'
    task = crate + '12futures_task'
    proxy = crate + '17tokio_tungstenite6compat'
    patterns = {
        'alloc_cell': '_RNvXNt' + std + 'NtB2_13StandardAllocINtNt' + crate
                      + '15alloc_no_stdlib15stack_allocator9AllocatorhE10alloc_cell' + worker,
        'transform': '_RNvNt' + brotli + '9transform23TransformDictionaryWord',
        'context': decode + '16DecodeContextMap' + standard + 'B12_B12_E' + worker,
        'block': decode + '28SafeReadBlockLengthFromIndex' + standard + 'E' + worker,
        'commands': decode + '15ProcessCommands' + standard + 'B11_B11_EB4_',
        'format': '_RNvXs_Nt' + crate + '10arraydeque5errorINtB4_13CapacityErrorcENtNt' + crate
                  + '4core3fmt5Debug3fmt' + crate + '12serde_saphyr',
        'proxy': '_RNvXs0_Nt' + proxy + 'NtB5_10WakerProxyNtNt' + task + '8arc_wake7ArcWake11wake_by_ref',
    }
    for key in WAKER:
        patterns[key] = ('_RINvNt' + task + '5waker' + str(len(key)) + key + 'NtNt' + proxy
                         + '10WakerProxyE' + worker + r'(?:\.llvm\.\d+)?')
    found = {}
    for key, pattern in patterns.items():
        matches = [(s, off) for s, off in entries if re.fullmatch(pattern, s)]
        require(len(matches) == 1, 'Unexpected worker specialization ' + key)
        symbol, offset = matches[0]
        found[key] = dict(symbol=symbol, fileOffset=first + offset, address=address + offset)
    require(len({row['address'] for row in found.values()}) == len(found), 'Aliased worker specializations')
    return found


def check_members(credits, index, assigned, paths):
    require(sorted(paths) == sorted(assigned), 'Different worker notice assignments')
    members = {}
    for path, body in paths.items():
        require(credits.read(path) == body and index[path] == digest(body),
                'Different worker grant ' + path)
        members[path] = digest(body)
    return members


def grants(credits, manifest, decisions, direct):
    """Match the six selections to installed full texts and three source excerpts."""
    result = {}
    supplements = 'repository/tools/rust-qa/workspace-http/notices/'
    for key, terms in TERMS.items():
        row, selected = manifest['packages'][key], decisions[key]
        require(selected['terms'] == terms and row['archiveSha256'] == selected['archiveSha256']
                and (key in direct) == (key in (SOCKET, BROTLI)), 'Different worker source selection')
        directory = key.replace(' v', '-')
        vendor = ROOT / VENDOR / directory
        paths = {}
        if key != ALLOC:
            for name in (['LICENSE-MIT', 'LICENSE-APACHE'] if key == TASK else ['LICENSE']):
                paths[f'crates/{directory}/{name}'] = (vendor / name).read_bytes()
        if key in (ALLOC, BROTLI):
            name = supplements + ('alloc-stdlib-LICENSE' if key == ALLOC else 'google-brotli-LICENSE')
            paths[name] = (ROOT / name.removeprefix('repository/')).read_bytes()
        for name, info in row.get('sourceAttributions', {}).items():
            source = checked(vendor / name, info['sha256'])
            for item in info['ranges']:
                start = item['start']
                paths['source-notices/' + item['sha256'] + '.txt'] = source[start:start + item['bytes']]
        members = check_members(credits, manifest['notices'], row['notices'], paths)
        result[key] = dict(terms=terms, archiveSha256=selected['archiveSha256'],
                           directText=key in direct, members=members)
    return result


def target(label, portable, inventory, evidence):
    prefix = f'immich-folder-watch-windows-{label}/'
    with archive(portable) as package:
        image, notices, receipt_raw = [package.read(prefix + name) for name in (WORKER, NOTICES, receipt(WORKER))]
    paired = json.loads(evidence.read('reports/review.json'))['targets'][label]
    cargo = json.loads(evidence.read('reports/worker-cargo-' + label + '.json'))
    raw = evidence.read('reports/worker-portions.json')
    require(digest(raw) == RESULTS[REVISION], 'Different direct worker comparison')
    portions = json.loads(raw)['targets'][label]
    machine = ARCH[label] + '-pc-windows-gnullvm'
    check_delivery(inventory, notices, paired)
    check_compiler(image, json.loads(receipt_raw), REVISION, machine, cargo, paired['openFiles'][WORKER])
    require(portions['workerSha256'] == digest(image) and portions['noticesSha256'] == digest(notices)
            and cargo['revision'] == REVISION and cargo['compilerSha256'] == digest(receipt_raw),
            'Changed compiler or direct worker comparison')
    with archive(notices) as credits:
        manifest = json.loads(credits.read('manifest.json'))
        program = manifest['programs'][WORKER]
        require(manifest['revision'] == REVISION and manifest['platform'] == 'windows-' + label
                and program['sha256'] == digest(image) and program['compilerReceiptSha256'] == digest(receipt_raw),
                'Changed worker notice inventory')
        selections = grants(credits, manifest, paired['sourceDecisions'], portions['directRustCode']['cargo'])
    files = {key: source_files(key, cargo['units']) for key in TERMS}
    require(b'pub use stack_allocator::Allocator;' in files[TRAIT]['src/lib.rs']
            and b'fn alloc_cell(' in files[TRAIT]['src/stack_allocator.rs']
            and b'Allocator<T> for StandardAlloc' in files[ALLOC]['src/std_alloc.rs']
            and b'impl task::ArcWake for WakerProxy' in files[SOCKET]['src/compat.rs'],
            'Changed specialization inputs')
    base, pos, data = section(image, machine)
    functions = symbols(image, machine)
    addresses = {name: functions[name]['address'] for name in WAKER}
    return dict(msiSha256=inventory['msiSha256'], workerSha256=digest(image), noticesSha256=digest(notices),
                selections=selections, functions=functions, decoder=decoder(files[BROTLI], data, pos),
                callbacks=callback_table(files[TASK]['src/waker.rs'], addresses, data, pos),
                capacityError=format_record(files[ARRAY]['src/error.rs'], data, base, pos), licenseConcluded=UNKNOWN)


def review(archives, evidence):
    manifest = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {name: value for value, name in (line.split() for line in manifest.read_text().splitlines())}
    with archive(checked(evidence, EVIDENCE)) as reports:
        targets = {label: target(label, *payload(archives, REVISION, pins, label), reports) for label in ARCH}
    require(targets['x64']['selections'] == targets['arm64']['selections'], 'Different worker grants')
    return dict(revision=REVISION, evidenceSha256=EVIDENCE, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('evidence', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
