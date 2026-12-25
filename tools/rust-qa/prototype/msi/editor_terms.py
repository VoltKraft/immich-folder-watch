"""Match retained graphics and font data to reviewed sources in both Windows editors."""
import argparse
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from license_review import EDITOR, NOTICES, UNKNOWN, archive, digest, encode, receipt, require
from rebuild_imports import ROOT
from windows_attributions import GUI

HB = 'harfrust-0.12.0/src/hb/'
HLSL = 'naga-30.0.2/src/back/hlsl/'
WIDTH = 'unicode-width-0.2.3/src/gen/tables.rs'
IDENT = 'unicode-ident-1.0.27/src/tables.rs'
KURBO = 'kurbo-0.13.1/src/common.rs'
SITES = {
    # Rust panic locations. Require both the source path and the referenced coordinates.
    'skrifa-0.44.0/src/outline/autohint/metrics/blues.rs': (326, 33),
    'skrifa-0.44.0/src/outline/cff/hint.rs': (124, 20),
    'read-fonts-0.41.0/src/ps/num.rs': (261, 35),
    'vello_common-0.2.0/src/flatten_simd.rs': (447, 27),
    'vello_common-0.2.0/src/encode.rs': (254, 35),
    'vello_cpu-0.2.0/src/fine/common/gradient/mod.rs': (109, 47),
    'kurbo-0.13.1/src/quadbez.rs': (380, 33),
    'naga-30.0.2/src/front/wgsl/parse/number.rs': (166, 20),
}
TABLES = ['ucd_table', 'ot_shaper_arabic_table', 'ot_shaper_indic_table',
          'ot_shaper_use_table', 'unicode_emoji_table',
          *('ot_shaper_' + s + '_machine' for s in ('indic', 'khmer', 'myanmar', 'use'))]
SOURCES = ['skrifa-0.44.0/src/outline/glyf/hint/math.rs',
           'kurbo-0.13.1/src/cubicbez.rs',
           'harfrust-0.12.0/src/hb/tag.rs',
           'vello_cpu-0.2.0/src/fine/common/image.rs',
           'vello_cpu-0.2.0/src/fine/highp/blend.rs',
           'vello_cpu-0.2.0/src/fine/common/rounded_blurred_rect.rs',
           *SITES, WIDTH, IDENT, KURBO, HLSL + 'keywords.rs', HLSL + 'writer.rs',
           *(HB + s + '.rs' for s in (*TABLES, 'common', 'algs', 'ot_shaper_use',
                                       'ot_shaper_indic', 'tag_table'))]
NOTICES_DIR = 'repository/rust/audit/notices/'
CREDITS = ['data-17.md', 'data-followup.md', 'data-resolution.md', 'data-supplement.md',
           'samples-8.md', 'skrifa-0.44.0-FreeType-FTL.TXT', 'tiny-skia-BSD', 'vello-credits.txt']


# Component findings only. Preserve the broader source-kit selections as well.
SELECTIONS = {
    'wgslHexParser': 'MIT AND 0BSD',
    'velloSamplingAndBlending': 'MIT AND BSD-3-Clause',
    'velloRoundedBlur': 'MIT',
    'hlsl': 'MIT AND NCSA AND CC-BY-4.0',
    'languageTags': 'MIT AND LicenseRef-HarfBuzz-Old-MIT AND CC0-1.0',
    'harfrustShapingAndData': 'MIT AND LicenseRef-HarfBuzz-Old-MIT AND ISC AND Unicode-3.0',
    'unicodeIdentAndWidth': 'MIT AND Unicode-3.0',
    'kurboNodes': 'MIT AND LicenseRef-Pomax',
    'readFontsAndSkrifaFreeTypePorts': 'MIT AND FTL',
    'velloModifiedFlattening': 'MIT AND AGPL-3.0-only',
    'velloGradientImplementations': 'MIT AND BSD-3-Clause',
}


def sources(units, decisions):
    """Pin the exact GUI registry files, including the projected Vello and read-fonts sources."""
    target = units['target']
    libraries = {u['package'] for u in units['units'] if 'lib' in u['kinds'] and target in u['compiledFor']}
    files, rows = {}, {}
    for path in SOURCES:
        crate = path.split('/')[0]
        name, version = crate.rsplit('-', 1)
        key = name + ' v' + version
        require(key in libraries, 'Missing target input ' + key)
        row = decisions[key]
        rows[key] = row
        files[path] = (ROOT / GUI / path).read_bytes()
    checksums = {path: digest(data) for path, data in files.items()}
    require(digest(encode([rows, checksums])) == '642fc16e0806eb32f38dc6027d1e8c3924121020e0f940b27e77f2137d59f4fa',
            'Review changed editor source decisions or files')
    return {path: raw.decode() for path, raw in files.items()}, checksums


def section(image, target, name=b'.rdata'):
    """Read an initialized section at its preferred PE32+ virtual address."""
    pe, = struct.unpack_from('<I', image, 60)
    signature, machine, count, _, _, _, size, _, magic = struct.unpack_from('<4sHHIIIHHH', image, pe)
    expected = {'x86_64-pc-windows-gnullvm': 0x8664, 'aarch64-pc-windows-gnullvm': 0xaa64}
    require(image[:2] == b'MZ' and signature == b'PE\0\0' and magic == 0x20b and
            expected.get(target) == machine and size >= 32, 'Wrong editor PE or target')
    base, = struct.unpack_from('<Q', image, pe + 48)
    headers = [struct.unpack_from('<8s4I', image, pe + 24 + size + i * 40) for i in range(count)]
    matches = [h for h in headers if h[0].rstrip(b'\0') == name]
    require(len(matches) == 1, 'Expected one editor data section')
    _, length, rva, raw, pos = matches[0]
    require(0 < length <= raw and pos + raw <= len(image), 'Truncated editor data section')
    return base + rva, pos, image[pos:pos + length]


def strings(data, address, words):
    """Find a whole Rust string slice by checking every pointer, length and pointed-to byte."""
    pattern = b'.{8}'.join(re.escape(struct.pack('<Q', len(w))) for w in words[:6])
    matches = []
    for m in re.finditer(pattern, data, re.S):
        start = m.start() - 8
        if start < 0 or start + len(words) * 16 > len(data):
            continue
        for i, word in enumerate(words):
            ptr, size = struct.unpack_from('<QQ', data, start + i * 16)
            offset = ptr - address
            if (size != len(word) or not 0 <= offset <= len(data) - size
                    or data[offset:offset + size] != word.encode('ascii')):
                break
        else:
            matches.append(start)
    require(len(matches) == 1, 'Expected one matching HLSL string table')
    return matches[0]


def keywords(files):
    """Expand Naga's two reserved lists and all scalar, vector and matrix names in order."""
    text = files[HLSL + 'keywords.rs']
    definitions = dict(re.findall(r'const (\w+): &str =\s*"([^"]+)";', files[HLSL + 'writer.rs']))
    results = {}
    for name in ('RESERVED', 'RESERVED_CASE_INSENSITIVE'):
        series = text.split('pub const ' + name + ':', 1)[1].split('= &[', 1)[1].split('];', 1)[0]
        rows = re.findall(r'(?m)^    (?:"(\w+)"|super::writer::(\w+)),', series)
        results[name] = [literal or definitions[symbol] for literal, symbol in rows]
    roots = re.findall(r'"(\w+)"', text.split('generate!(\n        [')[1].split('],')[0])
    suffixes = [''] + list('1234') + [a + 'x' + b for a in '1234' for b in '1234']
    results['TYPES'] = [r + s for r in roots for s in suffixes]
    require([len(v) for v in results.values()] == [809, 8, 483], 'Review changed HLSL inputs')
    return results


def encoded(name, body, files):
    """Recreate HarfRust's packed maps, resolving the named Indic and USE categories."""
    if name.startswith('_hb_ucd_dm2_'):
        triples = re.findall(r'HB_CODEPOINT_ENCODE3(?:_11_7_14)? \((\w+), (\w+), (\w+)\)', body)
        for group in triples:
            x, y, z = (int(v, 0) for v in group)
            if name == '_hb_ucd_dm2_u32_map':
                yield ((x & 2047) << 21) | ((y & 127) << 14) | (z & 16383)
            else:
                yield (x << 42) | (y << 21) | z
        return
    constants = {}
    if name in ('_hb_indic_values', 'hb_use_u8'):
        shaper = HB + ('ot_shaper_indic' if name == '_hb_indic_values' else 'ot_shaper_use')
        constants = dict(re.findall(r'(?m)^\s*pub const (\w+): u8 = (\d+);', files[shaper + '.rs']))
        if name == '_hb_indic_values':
            aliases = dict(re.findall(r'use (\w+)\s+as (\w+);', files[shaper + '_table.rs']))
            values = {alias: int(constants[source]) for source, alias in aliases.items()}
            for s, m in re.findall(r'indic_combine_categories\((\w+), (\w+)\)', body):
                yield values[s] | (values[m] << 8)
            return
    for value in map(str.strip, body.split(',')):
        if value:
            yield int(constants.get(value, value), 0)


def tables(files):
    """Rebuild the contiguous arrays, omitting ambiguous two-value state flags."""
    rows = re.findall(r'^    LangTag \{ language: lang\(b"([^"]+)"\),\s+tag: Tag::new\((?:b"(.{4})"|&\[0; 4\])\) \}',
                      files[HB + 'tag_table.rs'], re.M)
    require(len(rows) == 1433 and sum(not tag for _, tag in rows) == 162, 'Review changed language tags')
    yield 'OPEN_TYPE_LANGUAGES', b''.join(struct.pack('4s4s', a.encode(), b.encode()) for a, b in rows)
    tags = dict(re.findall(r'pub const (\w+): Script = Script::from_bytes\(b"(.{4})"\)', files[HB + 'common.rs']))
    scripts = re.findall(r'script::(\w+)', files[HB + 'ucd_table.rs'].split('];', 1)[0])
    require(len(scripts) == 176, 'Review changed scripts')
    yield '_hb_ucd_sc_map', ''.join(tags[s] for s in scripts).encode()
    array = r'static (\w+): (?:Align\d+<)?\[([ui]\d+); (\d+)\]>?\s*=\s*(?:Align\d+\()?\[(.*?)\]\)?;'
    for path in [IDENT, WIDTH, *(HB + s + '.rs' for s in TABLES)]:
        for name, kind, count, body in re.findall(array, files[path], re.S):
            if name.endswith(('_to_state_actions', '_from_state_actions')) or name == 'WIDTH_ROOT_CJK':
                continue
            values = list(encoded(name, body, files))
            require(len(values) == int(count), 'Wrong array length for ' + name)
            yield name, b''.join(v.to_bytes(int(kind[1:]) // 8, 'little', signed=kind[0] == 'i') for v in values)
    for name in ('WIDTH_MIDDLE', 'WIDTH_LEAVES'):
        body = files[WIDTH].split('static ' + name + ':', 1)[1].split('([', 1)[1].split(']);', 1)[0]
        yield name, bytes(int(v, 16) for v in re.findall('0x[0-9A-Fa-f]+', body))


def location(data, address, path, line, column):
    name = ('/ifw/source/' + GUI + '/' + path).encode()
    matches = []
    for match in re.finditer(re.escape(name), data):
        record = struct.pack('<QQII', address + match.start(), len(name), line, column)
        matches.extend(m.start() for m in re.finditer(re.escape(record), data))
    require(matches, 'Missing Rust panic location ' + path)
    return sorted(matches)


def quadrature(text, data, pos):
    """Locate positive abscissae independently of the optimizer's treatment of weights."""
    rows = {}
    for order in (8, 24):
        name = f'GAUSS_LEGENDRE_COEFFS_{order}_HALF'
        body = text.split('pub const ' + name + ':', 1)[1].split('];', 1)[0]
        pairs = re.findall(r'\(([.0-9]+), ([.0-9]+)\)', body)
        nodes = [data.find(struct.pack('<d', float(x))) for _, x in pairs]
        require(len(nodes) == order // 2 and min(nodes) >= 0, 'Different Kurbo coefficients')
        rows[name] = [pos + n for n in nodes]
    return rows


def review(image, compiler, decisions, raw):
    """Require a paired compiler image, source decisions and the installed notice archive."""
    units = compiler['compilerUnits']
    require(units['binary'] == EDITOR and compiler['gnullvm']['replaySha256'] == digest(image),
            'Wrong linked editor')
    files, checksums = sources(units, decisions)
    address, pos, data = section(image, units['target'])
    arrays = {}
    for name, values in tables(files):
        offset = data.find(values)
        require(offset >= 0 and data.find(values, offset + 1) < 0 and name not in arrays,
                'Expected one complete table ' + name)
        arrays[name] = dict(offset=pos + offset, bytes=len(values), sha256=digest(values))
    require(len(arrays) == 54 and sum(row['bytes'] for row in arrays.values()) == 104144,
            'Review changed table coverage')
    hlsl = {name: dict(offset=pos + strings(data, address, words), count=len(words), sha256=digest(encode(words)))
            for name, words in keywords(files).items()}
    sites = {path: dict(line=line, column=column,
                        offsets=[pos + offset for offset in location(data, address, path, line, column)])
             for path, (line, column) in SITES.items()}
    with archive(raw) as texts:
        grants = {name: texts.read(NOTICES_DIR + name) for name in CREDITS}
    hashes = {name: digest(value) for name, value in grants.items()}
    require(digest(encode(hashes)) == '63573938eb31e31f210831d5f7e0a983e47633bfc4b393cfadaa73f64121ed99',
            'Different graphics and font grants')
    pomax = grants['data-resolution.md'].split(b'### LicenseRef-Pomax')[1].split(b'```text\n')[1].split(b'```')[0]
    return dict(imageSha256=digest(image), noticesSha256=digest(raw), sources=checksums,
                componentSelections=SELECTIONS, retainedTables=arrays, hlsl=hlsl, locations=sites,
                noticeFiles=hashes,
                quadratureNodes=quadrature(files[KURBO], data, pos),
                hasExtractedLicensingInfos=[dict(licenseId='LicenseRef-Pomax', extractedText=pomax.decode())],
                licenseConcluded=UNKNOWN)


def compare_code(obj, machine, section_name, linked):
    """Match the named COFF section outside all four-byte relocation sites."""
    actual, count, _, symbols, entries, opt = struct.unpack_from('<HHIIIH', obj)
    require(actual == machine and opt == 0, 'Different editor COFF header')
    matches = []
    for index in range(count):
        name, _, _, size, start, table, _, num, _, _ = struct.unpack_from('<8s6I2HI', obj, 20 + 40 * index)
        if not name.startswith(b'/'):
            continue
        off = symbols + 18 * entries + int(name[1:].rstrip(b'\0'))
        if obj[off:obj.index(0, off)].decode() == section_name:
            matches.append((size, start, table, num))
    require(len(matches) == 1, 'Expected one editor COFF contribution')
    size, start, table, num = matches[0]
    require(size == len(linked) and start + size <= len(obj) and table + 10 * num <= len(obj),
            'Missing or truncated editor function')
    body = obj[start:start + size]
    relocations = struct.iter_unpack('<IIH', obj[table:table + 10 * num])
    cursor = 0
    for pos, _, kind in sorted(relocations):
        require(kind in ({4} if machine == 0x8664 else {3, 4, 6, 7}) and cursor <= pos <= size - 4,
                'Unexpected editor relocation')
        require(body[cursor:pos] == linked[cursor:pos], 'Different editor code')
        cursor = pos + 4
    require(body[cursor:] == linked[cursor:] and size - 4 * num >= 32, 'Different editor code or short match')
    return dict(memberSha256=digest(obj), bytes=size, relocationFields=num, comparedBytes=size - 4 * num,
                linkedSha256=digest(linked))


# Keep the enclosing optimized kernels when a helper has been inlined.
FUNCTIONS = {
    'naga': {'parse_hex_float_parts': r'21parse_hex_float_parts'},
    'skrifa': {'normalize14': r'11normalize14'},
    'read_fonts': {'BcdComponents::value': r'13BcdComponents5value'},
    'kurbo': {'arclen_rec': r'10arclen_rec'},
    'harfrust': {'tags_from_script_and_language': r'29tags_from_script_and_language'},
    'vello_common': {'FocalData::create': r'9FocalData6create'},
    'vello_cpu': {
        'bicubic': r'20FilteredImagePainter.*Kh2_.*paint_(?:u8|f32)',
        'roundedBlur': r'24BlurredRoundedRectFiller.*paint_(?:u8|f32)',
        'blend': r'5highp5blend3mix',
    },
}


def contributors(folder, compiler, mapped):
    """Use actual filenames to distinguish Cargo versions and sysroot homonyms."""
    units = compiler['compilerUnits']
    target = units['target']
    messages = (folder / 'cargo.jsonl').read_bytes()
    parse = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'portable_units.py'))['from_messages']
    require(parse(messages, target, EDITOR) == units, 'Different editor Cargo build')
    records = {}
    pending = dict(mapped)
    for raw in messages.splitlines():
        msg = json.loads(raw)
        if msg['reason'] != 'compiler-artifact':
            continue
        for path in msg['filenames']:
            if '/' + target + '/release/' not in path or not path.endswith('.rlib'):
                continue
            location, identity = msg['package_id'].rsplit('#', 1)
            name, version = identity.rsplit('@', 1) if '@' in identity else (Path(location).name, identity)
            key = name + ' v' + version
            lib = Path(path).name
            require(key not in records, 'Duplicate editor target library')
            records[key] = dict(library=lib, mappedRustCodeBytes=pending.pop(lib, 0))
    require(records.keys() == {u['package'] for u in units['units']
                                if target in u['compiledFor'] and 'lib' in u['kinds']},
            'Incomplete Cargo target library list')
    inputs = compiler['gnullvm']['inputs']
    require(mapped.keys() <= inputs.keys(), 'Unrecognized compiler input')
    return dict(cargo=records, otherInputs=pending)


def linked_functions(work, image, compiler):
    """Match retained LLD inputs to exact Cargo archives and the installed editor."""
    target = compiler['compilerUnits']['target']
    architecture = target.split('-')[0]
    machine = {'x86_64': 0x8664, 'aarch64': 0xaa64}[architecture]
    build = work / 'target' / target / 'release'
    require(image == (build / EDITOR).read_bytes() and digest(image) == compiler['gnullvm']['replaySha256'],
            'Different rebuilt editor')
    address, pos, code = section(image, target, b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    base, = struct.unpack_from('<Q', image, pe + 48)
    first = address - base
    groups = {name: [] for patterns in FUNCTIONS.values() for name in patterns}
    checked = {}
    folder = work / (architecture + '-desktop')
    mapped = Counter()
    with (folder / 'link.map').open() as stream:
        for line in stream:
            if '.rcgu.o:(.text' not in line:
                continue
            rva, size, _, detail = line.split()
            member, symbol = detail[:-1].split(':(')
            stem = Path(member).name.split('.')[0]
            if int(size, 16):
                owner = Path(member).name if '/' in member else 'lib' + stem + '.rlib'
                mapped[owner] += int(size, 16)
            crate = stem.split('-')[0]
            if crate not in FUNCTIONS:
                continue
            for name, pattern in FUNCTIONS[crate].items():
                if not re.search(pattern, symbol):
                    continue
                require(re.fullmatch(r'\w+-[a-f0-9]{16}\.\w+\.[a-f0-9]+-cgu\.\d+\.rcgu\.o', member),
                        'Unexpected Rust member name')
                library = 'lib' + stem + '.rlib'
                owner = 'read-fonts' if crate == 'read_fonts' else crate
                path = build / 'build' / owner / stem.split('-')[1] / 'out' / library
                if library not in checked:
                    fingerprint = digest(path.read_bytes())
                    require(compiler['gnullvm']['inputs'][library] == fingerprint, 'Different linked Rust archive')
                    checked[library] = fingerprint
                obj = subprocess.check_output(['ar', 'p', path, member])
                start, length = int(rva, 16) - first, int(size, 16)
                require(0 <= start <= len(code) - length, 'Function outside editor code section')
                match = compare_code(obj, machine, symbol, code[start:start + length])
                groups[name].append(dict(member=member, offset=pos + start, section=symbol, **match))
    missing = [k for k, v in groups.items() if not v]
    require(not missing, 'Missing editor contributions ' + str(missing))
    offsets = [entry['offset'] for entries in groups.values() for entry in entries]
    require(len(offsets) == len(set(offsets)), 'Duplicate editor function address')
    evidence = dict(imageSha256=digest(image), checkedLibraries=checked, functions=groups,
                    directContributors=contributors(folder, compiler, mapped))
    expected = CODE_EVIDENCE.get(compiler['revision'])
    if expected is not None:
        require(digest(encode(evidence)) == expected[architecture], 'Different editor link observations')
    return evidence


def compare(directory, report, work=None):
    """Repeat the comparisons using only the pinned Actions ZIPs, source checkout and review."""
    revision = report['revision']
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected a full product commit')
    pins = (ROOT / 'docs/rust' / ('candidate-' + revision[:8] + '.sha256')).read_text().splitlines()
    result = {}
    for label in ('x64', 'arm64'):
        name = 'windows-payload-' + label + '-' + revision + '.zip'
        raw = (directory / name).read_bytes()
        require(digest(raw) + '  ' + name in pins, 'Different payload archive')
        prefix = 'immich-folder-watch-windows-' + label
        with archive(raw) as payload, archive(payload.read(prefix + '.zip')) as portable:
            image, compiler, notices = [portable.read(prefix + '/' + n) for n in (
                EDITOR, receipt(EDITOR), NOTICES)]
        target = report['targets'][label]
        compiler = json.loads(compiler)
        require(compiler['revision'] == revision, 'Different editor revision')
        require(target['openFiles'][EDITOR] == digest(image) and target['openFiles'][NOTICES] == digest(notices),
                'Different reviewed files')
        row = review(image, compiler, target['sourceDecisions'], notices)
        require(row == target['programs'][EDITOR].get('editorTerms', row), 'Different editor review')
        if work:
            row['codeEvidence'] = linked_functions(work[label], image, compiler)
        result[label] = row
    return dict(revision=revision, targets=result, distributionApproved=False)


# Re-link only the recorded, independently rebuilt pair. Additional roots
# keep otherwise unused functions observable without running either image.
REVISION = '35097ab0763ca096a4f72f31693caed26507bf6c'
WIX_TEXT_REVISION = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
CODE_EVIDENCE = {
    REVISION: {
        'x86_64': '0a46a27f48bf0cf6d202f39d92c9484e06b23bee45121e11f1f0d60d12cb8c08',
        'aarch64': '34493e299592e63e329580f5e2fe62b248203aa4c204be0e0fbc5e695b7edf78',
    },
    WIX_TEXT_REVISION: {
        'x86_64': '42e7ec984d98e9018df7e98e01741f2fc23d38c1a36c1966f639b150729c4c6a',
        'aarch64': '9e7eaf0b6c3c2d9d23b5882484574a446f1cc1a136c7e4792c7ca3e2830c44bb',
    },
}
CONTROL_RECEIPTS = {
    REVISION: {
        'x64': 'a514feb0b022e092edee1b18d0549479507c596b97b6c516864a50546948dfdc',
        'arm64': '4f7df0580158c4369403c19fd7e1ee6b37b4ed20fb727060167c2f5272922f25',
    },
    WIX_TEXT_REVISION: {
        'x64': '5785a79ddd34d8b426f18b150b9e2c9f5915bf4fbc2c55c02ac904f17cd65a5e',
        'arm64': 'cc09c8609f60995231e7e159e633c028a5e09ce67a8a47a28ff1bd40e4d8201d',
    },
}
CONTROL_SOURCES = {
    'skrifa-0.44.0/src/string.rs': 'fbba9ff97a74a3425ffd6489fd5c5c08a786f1be8336ba99af17f89f476de951',
    'kurbo-0.13.1/src/cubicbez.rs': 'de793f84444c55467a4669de64b4a06209f97540362c2da1fe0ad2b2367f5b80',
    'read-fonts-0.41.0/src/collections/int_set/sparse_bit_set.rs':
        '3e7eae22296c2cbc2b368f854f0c7d6e14485e2f6059026708ee548217a67111',
}
ROOTS = {
    'epaint': ('8FontData14variation_axes',),
    'skrifa': ('12hint_reliant19require_interpreter', '16LocalizedStrings16english_or_first'),
    'read_fonts': ('19from_sparse_bit_set', '27from_sparse_bit_set_bounded'),
    'kurbo': ('13approx_spline', '27cubics_to_quadratic_splines', '15from_parameters'),
}


def language_table(address, data, rows):
    """Match the entire Skia-derived sequence of (u16, &str) records, including all pointers."""
    needle = b'.{22}'.join(re.escape(struct.pack('<H', key)) for key, _ in rows[:8])
    matches = []
    for m in re.finditer(needle, data, re.S):
        if m.start() + 24 * len(rows) > len(data):
            continue
        for i, (key, tag) in enumerate(rows):
            lang, ptr, size = struct.unpack_from('<H6xQQ', data, m.start() + 24 * i)
            offset = ptr - address
            if (lang != key or size != len(tag) or not 0 <= offset <= len(data) - size
                    or data[offset:offset + size] != tag):
                break
        else:
            matches.append(m.start())
    return matches


def compiler_receipt(raw, revision, label):
    require(revision in CONTROL_RECEIPTS and label in CONTROL_RECEIPTS[revision]
            and digest(raw) == CONTROL_RECEIPTS[revision][label], 'Different editor control receipt')
    compiler = json.loads(raw)
    require(compiler['revision'] == revision, 'Different editor control revision')
    return compiler


@contextmanager
def editor_link(work, label, revision):
    """Unpack only the pinned editor inputs and validate the linker and argument list."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'offline/windows'))
    try:
        import gnullvm_probe as probe
    finally:
        sys.path.pop(0)
    work = work.resolve()
    receipt_data = (work.parent / 'result/prototype-desktop/compiler.json').read_bytes()
    compiler = compiler_receipt(receipt_data, revision, label)
    target = compiler['target']
    arch = target.split('-')[0]
    linker = work / 'llvm/bin/lld'
    require(probe.sha(linker) == probe.LLD, 'Different control inputs')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = set(probe.unpack(work / (arch + '-desktop/link.tar'), root))
        args, binary = probe.response_args((root / 'response.txt').read_text().splitlines(), files, arch, 'desktop')
        inputs = {Path(p).name: probe.sha(root / p) for p in files}
        require(len(files) == len(inputs) and inputs == compiler['gnullvm']['inputs'], 'Different link libraries')
        yield compiler, linker, root, files, args, binary


def control(work, label, rows, revision):
    """Compare original and positive-control links in a disposable directory outside the rebuild."""
    evidence = {}
    with editor_link(work, label, revision) as (compiler, linker, root, files, args, binary):
        target = compiler['target']
        symbols = []
        for crate, endings in ROOTS.items():
            path, = [p for p in files if Path(p).name.startswith('lib' + crate + '-')]
            library = (root / path).read_bytes()
            for suffix in endings:
                symbol, = re.findall(rb'\.text\$(_R\w+' + suffix.encode() + rb')\x00', library)
                symbols.append(symbol.decode())
        markers = ['approx_spline_n', 'fit_inside', 'sparse_bit_set', 'LocalizedStrings']
        for key, force in [('original', False), ('positive', True)]:
            extra = ['-include:' + s for s in symbols] if force else []
            subprocess.run([linker, '-flavor', 'link', *args, *extra], cwd=root, env={'LC_ALL': 'C'},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            image = (root / binary).read_bytes()
            link_map = (root / 'replay.map').read_text()
            unexpected = [s for s in symbols + markers if (s in link_map) != force]
            require((digest(image) == compiler['gnullvm']['replaySha256']) != force and not unexpected,
                    'Unexpected ' + key + ' reachability ' + str(unexpected))
            address, pos, data = section(image, target)
            offsets = [pos + n for n in language_table(address, data, rows)]
            require(len(offsets) == int(force), 'Unexpected Skia language table')
            evidence[key] = dict(imageSha256=digest(image), skiaTableOffsets=offsets,
                                 roots=[s for s in symbols if s in link_map],
                                 markers=[m for m in markers if m in link_map])
    return evidence


def controls(directories, revision):
    receipts = CONTROL_RECEIPTS[revision]
    sources = {n: (ROOT / GUI / n).read_bytes() for n in CONTROL_SOURCES}
    require({n: digest(data) for n, data in sources.items()} == CONTROL_SOURCES, 'Different control sources')
    rows = [(int(k, 0), tag) for k, tag in re.findall(rb'(?m)^    \((\w+), "([^"]+)"\),',
                                                    sources['skrifa-0.44.0/src/string.rs'])]
    require(len(rows) == 339, 'Changed Skia mappings')
    caller = ROOT / 'tools/rust-qa/gui/artifacts/text/epaint/src/text/font_data.rs'
    require(digest(caller.read_bytes()) == '4020e025278131d8327e8c81d3853a9a0d47bf3087a54457bfcd1ef46fb1baf1',
            'Different epaint language caller')
    return dict(revision=revision, sources=CONTROL_SOURCES, receipts=receipts, skiaRows=len(rows),
                fontCallerSha256=digest(caller.read_bytes()),
                targets={k: control(w, k, rows, revision) for k, w in zip(receipts, directories, strict=True)},
                distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control-work', nargs=2, type=Path, metavar=('X64', 'ARM64'),
                        help='Only run the two independent reachability checks')
    parser.add_argument('--revision', choices=CONTROL_RECEIPTS, help='Product revision for --control-work')
    parser.add_argument('archives', type=Path, nargs='?')
    parser.add_argument('review', type=Path, nargs='?')
    parser.add_argument('--link-work', nargs=2, type=Path, metavar=('X64', 'ARM64'),
                        help='Also verify code sections in both rebuilt gnu-build directories')
    args = parser.parse_args()
    if args.control_work:
        if args.archives or args.review or args.link_work:
            parser.error('Use --control-work with only an optional --revision')
        sys.stdout.buffer.write(encode(controls(args.control_work, args.revision or REVISION)))
        sys.exit(0)
    if args.revision:
        parser.error('Only --control-work accepts --revision. The comparison uses the review revision.')
    if not (args.archives and args.review):
        parser.error('Supply archives and review')
    work = dict(zip(('x64', 'arm64'), args.link_work)) if args.link_work else None
    sys.stdout.buffer.write(encode(compare(args.archives, json.loads(args.review.read_bytes()), work)))
