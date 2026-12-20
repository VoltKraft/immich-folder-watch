"""Reconcile every linked Cargo archive without direct Rust text in the two 6860e960 workers."""
import argparse
from collections import Counter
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
from worker_literals import ARCH, EVIDENCE, REVISION, check_members
from worker_portions import RESULTS, ROOT, VENDOR, encoding_tables, source_files
from worker_rights import check_compiler, check_delivery

ENCODING = 'encoding_rs v0.8.44'
BODY = 'http-body v1.1.0'
UTIL = 'http-body-util v0.1.5'
PIN = 'pin-project-lite v0.2.18'
UTF8 = 'utf8_iter v1.1.0'
CRATE = r'Cs[0-9A-Za-z]+_'
METHODS = {'poll_frame': 6, 'size_hint': 7, 'is_end_stream': 7}


def windows(tables, data):
    """Allow every source and destination alignment, including overlapping matches."""
    blocks = {raw[i:i+32] for raw in tables.values() for i in range(len(raw) - 31)}
    seen = blocks.intersection(data[i:i+32] for i in range(len(data) - 31))
    counts = Counter(32 - block.count(0) for block in seen)
    require(not any(n > 1 for n in counts), 'Review new worker decoder fragment')
    return dict(distinctWindows=len(blocks), zeroWindows=counts[0], singleNonzeroWindows=counts[1],
                matchesSha256=digest(b''.join(sorted(seen))))


def utf8_tables(source, image):
    """Expand only the named bit flags and OR expressions in the three lookup lists."""
    bits = {name: 1 << int(bit) for name, bit in re.findall(rb'const (\w+): u8 = 1 << (\d);', source)}

    def combine(expression):
        mask = 0
        for part in expression.split(b'|'):
            mask |= bits[part.strip()]
        return mask

    carry, = re.findall(rb'const CARRY: u8 = ([^;]+);', source)
    bits[b'CARRY'] = combine(carry)
    result = {}
    for key, body in re.findall(rb'let (byte_\w+) = [^;]+?\.lookup_16\((.*?)\);', source, re.S):
        raw = bytes(combine(row) for row in body.split(b',') if row.strip())
        require(len(raw) == 16, 'Changed simdutf8 lookup')
        result[key.decode()] = dict(sha256=digest(raw), occurrences=image.count(raw))
    require(set(result) == {'byte_1_high', 'byte_1_low', 'byte_2_high'}, 'Different simdutf8 tables')
    return result


def names(entries, package):
    """A crate token can occur as a type parameter. Do not equate it with a function body."""
    name = package.split()[0].replace('-', '_')
    pattern = re.compile(CRATE + str(len(name)) + re.escape(name))
    return sorted(symbol for symbol, _ in entries if pattern.search(symbol))


def specializations(entries, pos):
    patterns = {
        'guard': '_RNvXs1_Nt' + CRATE + '16pin_project_lite9___privateINtB5_22UnsafeDropInPlaceGuard'
                 + '.*_12futures_util.*3ops4drop4Drop4dropB[0-9A-Za-z]+_',
        'fallback': '_RNvMNt' + CRATE + '9utf8_iter7handlerINtB2_20Utf8CharsWithHandlerNtNtB4_5basic'
                    + '14DefaultHandlerE13next_fallback' + CRATE + '15icu_collections',
    }
    for method in METHODS:
        patterns[method] = ('_RNvXs_NtNt' + CRATE + '14http_body_util11combinators7map_errINtB4_6MapErr'
                            + '.*_9http_body4Body' + str(len(method)) + method + '.*')
    counts = dict(METHODS, guard=2, fallback=1)
    groups = {}
    for key, pattern in patterns.items():
        matches = [(s, pos + off) for s, off in entries if re.fullmatch(pattern, s)]
        require(len(matches) == len(dict(matches)) == counts[key], 'Changed worker specialization ' + key)
        groups[key] = dict(matches)
    require(len({off for group in groups.values() for off in group.values()}) == 21
            and all(len(set(groups[key].values())) == 6 for key in METHODS),
            'Changed sharing of worker method addresses')
    return groups


def assignments(key, row, credits, index):
    directory = key.replace(' v', '-')
    vendor = ROOT / VENDOR / directory
    paths = {}
    for member in row['notices']:
        if member.startswith('crates/' + directory + '/'):
            paths[member] = (vendor / member.split('/', 2)[2]).read_bytes()
        elif member.startswith('repository/'):
            paths[member] = (ROOT / member.removeprefix('repository/')).read_bytes()
    for path, source in row.get('sourceAttributions', {}).items():
        body = checked(vendor / path, source['sha256'])
        for item in source['ranges']:
            start = item['start']
            part = body[start:start + item['bytes']]
            require(digest(part) == item['sha256'], 'Changed source excerpt')
            paths['source-notices/' + item['sha256'] + '.txt'] = part
    require(paths, 'Missing indirect worker grants')
    return check_members(credits, index, row['notices'], paths)


def partition(units, direct):
    linked = {k for k, row in units.items() if row.get('linkedSha256')}
    require(set(direct) <= linked and all(units[k]['archive'] == row['input'] for k, row in direct.items()),
            'Different direct worker archives')
    return sorted(linked - set(direct))


def inventory(label, image, credits, compiler, units, paired, portions):
    machine = compiler['target']
    _, pos, code = section(image, machine, b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    start, count, size = struct.unpack_from('<IIH', image, pe + 12)
    require(image[pe + 24 + size:pe + 32 + size] == b'.text\0\0\0', 'Unexpected code section order')
    entries = [(s, off) for s, off in code_symbols(image, start, count, 1, len(code)) if s.startswith('_R')]
    _, _, data = section(image, machine)
    direct = portions['directRustCode']['cargo']
    keys = partition(units, direct)
    manifest = json.loads(credits.read('manifest.json'))
    require(manifest['revision'] == REVISION and manifest['platform'] == 'windows-' + label
            and manifest['programs'][WORKER]['sha256'] == digest(image), 'Different notice inventory')
    grants = {}
    members = {}
    for key in keys:
        row = manifest['packages'][key]
        decision = paired['sourceDecisions'][key]
        if decision['basis'] == 'reduced':
            require(json.loads(row['sourceInfo'].split('; ')[1])['archiveSha256'] == decision['kitSha256']
                    and row['archiveSha256'] == decision['upstreamSha256'], 'Different reduced worker input')
        else:
            require(row['archiveSha256'] == decision['archiveSha256'], 'Different worker source')
        require(decision['terms'] not in ('', UNKNOWN)
                and units[key]['linkedSha256'] == compiler['gnullvm']['inputs'][units[key]['archive']],
                'Changed indirect source or link input')
        files = source_files(key, units)
        notices = assignments(key, row, credits, manifest['notices'])
        members.update(notices)
        tokens = names(entries, key)
        retained = portions['generatedData'].get(key, {}).get('matches', [])
        grants[key] = dict(sourceTerms=decision['terms'], sourceDecision=decision,
                           rustInputs=len(files), members=sorted(notices), namedEntries=len(tokens),
                           symbolsSha256=digest(encode(tokens)), retainedIcuTables=len(retained))
    require(all(grants[k]['sourceTerms'] == 'MIT' for k in (BODY, UTIL, PIN, UTF8)),
            'Review worker specialization grants')
    methods = source_files(UTIL, units)['src/combinators/map_err.rs']
    require(all(b'fn ' + method.encode() + b'(' in methods for method in METHODS)
            and b'UnsafeDropInPlaceGuard' in source_files(PIN, units)['src/lib.rs']
            and b'fn next_fallback(' in source_files(UTF8, units)['src/handler.rs'],
            'Changed specialization definitions')
    tables = encoding_tables(source_files(ENCODING, units)['src/data.rs'],
                             credits.read('crates/encoding_rs-0.8.44/LICENSE-WHATWG'))
    scan = windows(tables, data)
    masks = utf8_tables(source_files('simdutf8 v0.1.5', units)['src/implementation/algorithm.rs'], image)
    unresolved = sorted(k for k, v in grants.items() if not (v['namedEntries'] or v['retainedIcuTables']))
    return dict(directCargo=len(direct), indirect=grants, noticeMembers=members,
                withoutSymbolOrIcuMatch=unresolved, specializations=specializations(entries, pos),
                decoderWindows=scan, utf8Lookups=masks)


def target(label, portable, installed, reports):
    prefix = f'immich-folder-watch-windows-{label}/'
    with archive(portable) as package:
        image, notices, raw = [package.read(prefix + name) for name in (WORKER, NOTICES, receipt(WORKER))]
    paired = json.loads(reports.read('reports/review.json'))['targets'][label]
    cargo = json.loads(reports.read(f'reports/worker-cargo-{label}.json'))
    previous = reports.read('reports/worker-portions.json')
    require(digest(previous) == RESULTS[REVISION], 'Different direct comparison')
    portions = json.loads(previous)['targets'][label]
    compiler = json.loads(raw)
    check_delivery(installed, notices, paired)
    check_compiler(image, compiler, REVISION, ARCH[label] + '-pc-windows-gnullvm', cargo, paired['openFiles'][WORKER])
    require(portions['workerSha256'] == digest(image) and portions['noticesSha256'] == digest(notices)
            and cargo['compilerSha256'] == digest(raw), 'Different worker inputs')
    with archive(notices) as credits:
        result = inventory(label, image, credits, compiler, cargo['units'], paired, portions)
    return dict(msiSha256=installed['msiSha256'], workerSha256=digest(image), noticesSha256=digest(notices),
                licenseConcluded=UNKNOWN, **result)


def review(archives, evidence):
    manifest = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {name: value for value, name in (line.split() for line in manifest.read_text().splitlines())}
    with archive(checked(evidence, EVIDENCE)) as reports:
        targets = {label: target(label, *payload(archives, REVISION, pins, label), reports) for label in ARCH}
    return dict(revision=REVISION, evidenceSha256=EVIDENCE, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('evidence', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
