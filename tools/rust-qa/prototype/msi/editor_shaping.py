"""Reconcile additional HarfRust shaping arrays with HarfBuzz and the compiled editor data."""
import re
import struct

from editor_terms import GUI, ROOT
from license_review import checked, digest, require

HARFRUST = {
    'ot_shaper_thai': '47ecce0d52b5cee5eedab889990c31558d2a89ce6891ba77b7ef9199d01a6447',
    'ot_shaper_arabic': '3c19457a9e400e4fd001ec2b523ed46322d2b2dbb9c07f6e0fc706b08a102be1',
    'ot_shaper_hebrew': 'eb9727c04d79010b888478ca3a3cf62fe7f42b18ee9b5ab92afe70f942406876',
    'charmap': 'c2bed89c98abb56e86cdc98e2711940b4def46073c6f90b0a5befa6f6ec86f9c',
    'unicode': '13b08d5b8cb4f9404a5c0dde847e1bcac57c7b3ba9113b9581a9cd8942f6f8e1',
}
HARFBUZZ = {
    'hb-ot-shaper-thai.cc': '77ff4f4b92c7dcdf7c56dd506f1590bcc94a631ae2446bbc7c4343399ea96262',
    'hb-ot-shaper-arabic.cc': '5060d12534dda78d24bdb0f413db5406a6e35638a7c07453676322d9dedb8b9f',
    'hb-ot-shaper-hebrew.cc': '4dbb5128ec416028ae347ddac1047a13f5e43cc69df5c3101554577667862a01',
    'hb-ot-cmap-table.hh': '7778f1a2adb7bf8afa0caaa08a8d33dd5a0ef0f6ec8ad1f9f2bfc95cef2ad988',
    'hb-unicode.cc': 'bb710579e8221b0983c5b341351f3a9c1bda738c9c00940f8eb8478bb40e26eb',
    'hb-unicode.hh': 'e2d3179d57232fd4b7ece1e62dc6f4d2ffb3ae96a1e812c0ef2ebed6e816d9ae',
}


def upstream_terms(donors, text):
    credits = set()
    for source in donors.values():
        header = re.sub(r'^ \* ?', '', source.split('*/')[0], flags=re.M)
        names = re.findall(r'^Copyright .*', header, re.M)
        match = re.search(r'Permission is hereby.*?MODIFICATIONS\.', header, re.S)
        require(match, 'Missing HarfBuzz permission')
        permission = match.group()
        require(names and all(n in text.splitlines() for n in names)
                and len(permission) > 700 and ' '.join(permission.split()) in ' '.join(text.split()),
                'Different HarfBuzz credit or permission')
        credits.update(names)
    return sorted(credits)


def numbers(text):
    return [int(n, 16) for n in re.findall(r'0x[0-9A-Fa-f]+', text)]


def macroman(rows):
    by_code = {code: cp for cp, code in rows}
    require(len(rows) == 128 and set(by_code) == set(range(128, 256)), 'Different MacRoman indices')
    return [by_code[k] for k in range(128, 256)]


def combining(rust, source, header):
    """Expand each implementation with its own constants."""
    labels = dict(re.findall(r'(?:pub )?const (\w+): u8 = (\d+);', rust))
    body = rust.split('static MODIFIED_COMBINING_CLASS:')[1].split('= &[')[1].split('];')[0]
    keys = [x.strip().split('::')[-1] for x in re.sub(r'//.*', '', body).split(',') if x.strip()]
    current = bytes(int(labels.get(k, k)) for k in keys)
    names = dict(re.findall(r'#define (HB_MODIFIED_COMBINING_CLASS_\w+)\s+(\d+)', header))
    body = source.split('_hb_modified_combining_class[256] =')[1].split('};')[0].split('{')[1]
    keys = [x.strip() for x in re.sub(r'/\*.*?\*/', '', body, flags=re.S).split(',') if x.strip()]
    original = bytes(int(names.get(k, k)) for k in keys)
    delta = [(i, a, b) for i, (a, b) in enumerate(zip(current, original, strict=True)) if a != b]
    require(len(current) == 256 and delta == [(84, 0, 4), (91, 0, 5)],
            'Different combining class order')
    return current


def tables(rust, donor):
    result = {}

    def array(key, file, reference, width, length):
        body = rust[file].split('static ' + key + ':')[1].split('];')[0]
        values = numbers(body)
        require(len(values) == length and values == reference, 'Different HarfBuzz array ' + key)
        result[key] = struct.pack('<' + width * length, *values)

    for name, count in [('SD', 9), ('SDL', 6), ('SL', 13), ('RD', 3)]:
        src = donor['hb-ot-shaper-thai.cc'].split(' ' + name + '_mappings[] = {')[1].split('};')[0]
        array(name + '_MAPPINGS', 'ot_shaper_thai', numbers(src), 'H', count * 3)
    hebrew = donor['hb-ot-shaper-hebrew.cc'].split('sDageshForms[')[1].split('{')[1].split('};')[0]
    array('S_DAGESH_FORMS', 'ot_shaper_hebrew', numbers(hebrew), 'I', 27)
    charmap = donor['hb-ot-cmap-table.hh'].split('mapping[] =')[1].split('};')[0]
    pairs = numbers(charmap)
    array('UNICODE_TO_MACROMAN', 'charmap', macroman(list(zip(pairs[::2], pairs[1::2], strict=True))), 'H', 128)
    arabic = rust['ot_shaper_arabic']
    actions = dict(re.findall(r'pub const (\w+): u8 = (\d+);', arabic))
    body = arabic.split('static STATE_TABLE:')[1].split('];\n')[0]
    rows = re.findall(r'\(arabic_action_t::(\w+), arabic_action_t::(\w+), (\d+)\)', body)
    source = donor['hb-ot-shaper-arabic.cc'].split('arabic_state_table[]')[1].split('};')[0]
    require(len(rows) == 42 and rows == re.findall(r'\{(\w+),(\w+),(\d+)\}', source),
            'Different Arabic joining actions')
    result['STATE_TABLE'] = b''.join(struct.pack('<BBH', int(actions[a]), int(actions[b]), int(c))
                                     for a, b, c in rows)
    result['MODIFIED_COMBINING_CLASS'] = combining(rust['unicode'], donor['hb-unicode.cc'], donor['hb-unicode.hh'])
    return result


def sources(folder):
    root = ROOT / GUI / 'harfrust-0.12.0/src/hb'
    rust = {k: checked(root / (k + '.rs'), v).decode() for k, v in HARFRUST.items()}
    donors = {k: checked(folder / k, v).decode() for k, v in HARFBUZZ.items()}
    return tables(rust, donors), donors


def match(arrays, data, offset):
    result = {}
    for key, raw in arrays.items():
        first = data.find(raw)
        require(first >= 0 and data.find(raw, first + 1) == -1, 'Expected one complete shaping array ' + key)
        result[key] = dict(offset=offset + first, bytes=len(raw), sha256=digest(raw))
    return result
