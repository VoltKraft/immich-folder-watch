"""Reconcile indirect Cargo inputs and regenerated Unicode and cursor data in the 6860e960 editors."""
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
from editor_terms import GUI, ROOT, WIX_TEXT_REVISION as REVISION, compiler_receipt, section
from license_review import EDITOR, NOTICES, UNKNOWN, archive, checked, digest, encode, receipt, require
from worker_literals import EVIDENCE

UCD = '7676ab755a41ef82108460238569e60ad65c191ddafe61b36c6765ec1353f293'
CATEGORIES = 'unicode-general-category v1.1.0'
FILES = {
    CATEGORIES: ['src/lib.rs', 'src/category.rs', 'src/tables.rs', 'build.rs'],
    'cursor-icon v1.2.0': ['src/lib.rs'],
    'peniko v0.6.1': ['src/blend.rs'],
    'color v0.3.3': ['src/x11_colors.rs', 'src/parse.rs', 'src/gradient.rs'],
    'bitflags v2.13.2': ['src/parser.rs', 'CODE_OF_CONDUCT.md'],
    'rustc-hash v1.1.0': ['CODE_OF_CONDUCT.md'],
    'presser v0.3.1': ['CODE_OF_CONDUCT.md'],
    'thiserror v2.0.21': ['tests/test_expr.rs'],
}
# Each pair gives the instruction offsets for the u16 index and the category bytes.
SITES = {
    'x64': [(2339308, 2339339), (5970962, 5970993)],
    'arm64': [(2037396, 2037428), (5165288, 5165336)],
}


def categories(ucd, table, lib):
    names = re.findall(r'^    (\w+),$', table, re.M)
    codes = {code: names.index(name) for name, code in re.findall(r'GeneralCategory::(\w+) => "(\w+)"', lib)}
    require(len(names) == len(codes) == len(set(codes.values())) == 30, 'Different category variants')
    reference = bytearray([255]) * 0x110000
    spans = re.findall(r'^([0-9A-F]+)(?:\.\.([0-9A-F]+))?\s*; (\w+)', ucd, re.M)
    for start, end, code in spans:
        left, right = int(start, 16), int(end or start, 16) + 1
        require(left < right <= len(reference) and reference[left:right].count(255) == right-left,
                'Invalid or overlapping Unicode rows')
        reference[left:right] = bytes([codes[code]]) * (right-left)
    rust = bytearray()
    ranges = re.findall(r'\((\d+), (\d+), GeneralCategory::(\w+)\)', table)
    for first, last, name in ranges:
        require(int(first) == len(rust) <= int(last), 'Missing or repeated Rust category range')
        rust.extend(bytes([names.index(name)]) * (int(last) + 1 - int(first)))
    require(rust == reference, 'Different Unicode classification')
    blocks = {}
    offsets = bytearray()
    for pos in range(0, len(rust), 256):
        block = bytes(rust[pos:pos+256])
        index = blocks.setdefault(block, len(blocks))
        offsets.extend(struct.pack('<H', index * 256))
    return dict(ucdRanges=len(spans), rustRanges=len(ranges), codePoints=len(rust), blocks=len(blocks),
                expandedSha256=digest(rust)), [bytes(offsets), b''.join(blocks)]


def reference(arch, code, base, site):
    """Resolve the reviewed forward PE data addresses from RIP-relative LEA or ADRP and ADD."""
    if arch == 'x64':
        rex, op, mode, delta = struct.unpack_from('<BBBi', code, site)
        require(rex in (0x48, 0x4c) and op == 0x8d and mode & 0xc7 == 5, 'Different LEA')
        return base + site + 7 + delta
    page, add = struct.unpack_from('<II', code, site)
    reg = page & 31
    require(page & 0x9f000000 == 0x90000000 and add & 0xffc003ff == (0x91000000 | reg * 33),
            'Different ADRP/ADD')
    pages = ((page >> 29) & 3) | (((page >> 5) & 0x7ffff) << 2)
    require(pages < 1 << 20, 'Expected forward reference')
    return ((base + site) & ~4095) + (pages << 12) + ((add >> 10) & 4095)


def resolve(arch, code, base, data, address, start, symbols, arrays):
    matches = {}
    for pair, method in zip(SITES[arch], ('6Family12resolve_slow', '11text_layout6layout'), strict=True):
        names = {max((off, name) for name, off in symbols if off <= site)[1] for site in pair}
        name, = names
        require('_6epaint4text' in name and name.endswith(method), 'Different Unicode caller')
        found = []
        for site, raw in zip(pair, arrays, strict=True):
            pos = reference(arch, code, base, site) - address
            require(pos >= 0 and data[pos:pos+len(raw)] == raw and data.count(raw) == 2,
                    'Different Unicode table at referenced offset')
            found.append(dict(textOffset=site, fileOffset=start + pos, size=len(raw), sha256=digest(raw)))
        matches[name] = found
    require(len({item['fileOffset'] for rows in matches.values() for item in rows}) == 4,
            'Different sharing of category tables')
    return matches


def cursor(arch, code, base, data, address, start, symbols, source):
    variants = re.findall(r'^    ([A-Z]\w+),$', source.split('pub enum CursorIcon {')[1].split('}')[0], re.M)
    (name, site), = [(name, off) for name, off in symbols
                     if '_11cursor_icon10CursorIcon' in name and name.endswith('_10egui_winit')]
    lo, hi = (9, 21) if arch == 'x64' else (4, 24)
    sizes, table = [reference(arch, code, base, site + delta) - address for delta in (lo, hi)]
    require(len(variants) == 36 and 0 <= sizes == table - 36 and table + 36 * 4 <= len(data), 'Different cursor tables')
    for index, variant in enumerate(variants):
        size = data[sizes+index]
        pos = table + struct.unpack_from('<i', data, table + index*4)[0]
        require(pos >= 0 and len(variant) == size and data[pos:pos+size] == variant.encode(), 'Different cursor name')
    return dict(names=len(variants), nameDigest=digest(encode(variants)), symbol=name,
                sizesOffset=start+sizes, pointersOffset=start+table, terms='MIT AND W3C-20150513')


def indirect(compiler, direct, decisions, metadata, notices):
    units = compiler['compilerUnits']
    target = compiler['target']
    keys = {u['package'] for u in units['units'] if 'lib' in u['kinds'] and target in u['compiledFor']}
    require(keys == direct.keys() and len(keys) == 127, 'Different target libraries')
    inputs = compiler['gnullvm']['inputs']
    result = {}
    for key, row in direct.items():
        if row['mappedRustCodeBytes']:
            continue
        library = row['library']
        decision = decisions[key]
        source = metadata['packages'][key]
        if decision['basis'] == 'project':
            require(source['licenseConcluded'] == decision['terms'], 'Different project license')
        elif decision['basis'] == 'reduced':
            require(source['archiveSha256'] == decision['upstreamSha256']
                    and json.loads(source['sourceInfo'].split('; ')[1])['archiveSha256'] == decision['kitSha256'],
                    'Different reduced package')
        else:
            require(source['archiveSha256'] == decision['archiveSha256'], 'Different archive')
        require(decision['terms'] not in ('', UNKNOWN) and source['notices'], 'Missing source decision')
        members = {path: digest(notices.read(path)) for path in source['notices']}
        require(all(metadata['notices'][path] == sha for path, sha in members.items()), 'Different notice')
        result[key] = dict(library=library, linkSha256=inputs.get(library), source=decision, notices=members)
    return result


def generic(symbols, image, files):
    patterns = {
        'bitflagsFormatter': (r'^_RINvNtCs\w+_8bitflags6parser9to_writer', 22),
        'gradient': (r'^_RINvNtCs\w+_5color8gradient(24gradient_unpremultiplied|8gradient)Nt.*_12vello_common$', 2),
        'iterator': (r'^_RNvX\w*NtCs\w+_5color8gradientINt.*8Iterator4next.*_12vello_common$', 2),
    }
    groups = {}
    for key, (pattern, count) in patterns.items():
        rows = {name: off for name, off in symbols if re.search(pattern, name)}
        require(len(rows) == count == len(set(rows.values())), 'Changed specialization ' + key)
        groups[key] = rows
    palette = files['color-0.3.3/src/x11_colors.rs']
    arrays = {}
    for name, size in [('SALTS', 142), ('COLORS', 568)]:
        body = palette.split('const ' + name + ':')[1].split(' = [')[1].split('];')[0]
        raw = bytes(map(int, re.findall(r'\d+', body)))
        require(len(raw) == size and raw not in image, 'Review retained palette array')
        arrays[name] = dict(bytes=size, sha256=digest(raw))
    peniko = files['peniko-0.6.1/src/blend.rs']
    urls = re.findall(r'!\[\]\((https://www.w3.org/TR/compositing-1/examples/[^)]+)\)', peniko)
    require(len(urls) == 28 and all(url.encode() not in image for url in urls), 'Review illustration links')
    return dict(textSymbols=groups, absentWholeArrays=arrays, absentIllustrationLinks=len(urls))


def target(archives, arch, pins, reports, arrays, files):
    portable, inventory = payload(archives, REVISION, pins, arch)
    prefix = 'immich-folder-watch-windows-' + arch + '/'
    with archive(portable) as package:
        image, raw, compiler = (package.read(prefix + k) for k in (EDITOR, NOTICES, receipt(EDITOR)))
    facts = compiler_receipt(compiler, REVISION, arch)
    machine = facts['target']
    prior = json.loads(reports.read('reports/review.json'))['targets'][arch]
    links = json.loads(reports.read('reports/editor-links.json'))['targets'][arch]
    require(digest(image) == links['imageSha256'] == facts['gnullvm']['replaySha256'] == prior['openFiles'][EDITOR]
            and digest(raw) == links['noticesSha256'] == prior['openFiles'][NOTICES]
            and inventory['msiSha256'] == prior['msiSha256'], 'Different editor or MSI')
    with archive(raw) as z:
        metadata = json.loads(z.read('manifest.json'))
        catalog = indirect(facts, links['codeEvidence']['directContributors']['cargo'],
                           prior['sourceDecisions'], metadata, z)
        require(catalog[CATEGORIES]['source']['terms'] == 'Apache-2.0 AND Unicode-3.0'
                and catalog['cursor-icon v1.2.0']['source']['terms'] == 'MIT AND W3C-20150513'
                and all(catalog[key]['linkSha256'] for key in (CATEGORIES, 'cursor-icon v1.2.0', 'bitflags v2.13.2')),
                'Different indirect data inputs')
        terms = {}
        for file in ('tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt', 'rust/audit/notices/portable-source-credits.md',
                     'rust/audit/notices/data-supplement.md', 'rust/audit/notices/native-supplement.md'):
            body = z.read('repository/' + file)
            require(body == (ROOT / file).read_bytes(), 'Different supporting notice')
            terms[file] = digest(body)
    base, _, code = section(image, machine, b'.text')
    address, start, data = section(image, machine)
    pe, = struct.unpack_from('<I', image, 60)
    pos, count, size = struct.unpack_from('<IIH', image, pe+12)
    require(image[pe+24+size:pe+32+size] == b'.text\0\0\0', 'Unexpected code section order')
    entries = list(code_symbols(image, pos, count, 1, len(code)))
    return dict(msiSha256=inventory['msiSha256'], imageSha256=digest(image), noticesSha256=digest(raw),
                licenseConcluded=UNKNOWN, indirect=catalog, credits=terms, generic=generic(entries, image, files),
                unicodeReferences=resolve(arch, code, base, data, address, start, entries, arrays),
                cursor=cursor(arch, code, base, data, address, start, entries, files['cursor-icon-1.2.0/src/lib.rs']))


def review(archives, evidence, unicode):
    manifest = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {k: v for v, k in (line.split() for line in manifest.read_text().splitlines())}
    files = {key.replace(' v', '-') + '/' + p: (ROOT / GUI / key.replace(' v', '-') / p).read_bytes()
             for key, paths in FILES.items() for p in paths}
    hashes = {k: digest(raw) for k, raw in files.items()}
    require(digest(encode(hashes)) == 'a8a2e6c9e4b4c6c983bcab8d2a5884795a0a60e32aec83897c7d2720e9d46ea6',
            'Check changed editor input sources')
    files = {k: raw.decode() for k, raw in files.items()}
    root = CATEGORIES.replace(' v', '-') + '/src/'
    facts, arrays = categories(checked(unicode, UCD).decode(), files[root+'tables.rs'], files[root+'lib.rs'])
    with archive(checked(evidence, EVIDENCE)) as reports:
        targets = {arch: target(archives, arch, pins, reports, arrays, files) for arch in ('x64', 'arm64')}
    return dict(revision=REVISION, targets=targets, distributionApproved=False, sources=hashes,
                portionTerms=dict(unicodeTables='Apache-2.0 AND Unicode-3.0', textLayout='MIT',
                                  cursorVariants='MIT AND W3C-20150513', bitflagsFormatter='MIT', gradients='MIT'),
                separateSourceMaterial={'bitflags and presser policies': 'CC-BY-4.0',
                                        'rustc-hash 1.1.0 policy': 'CC-BY-3.0 AND CC-BY-4.0',
                                        'thiserror rcc test': 'BSD-3-Clause',
                                        'peniko blend documentation': 'LicenseRef-W3C-2023'},
                unicode=facts, unicodeSha256=UCD, evidenceSha256=EVIDENCE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archives', 'evidence', 'unicode'):
        parser.add_argument(name, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
