"""Reproduce the optional quick-xml match arms using the W3C Unicode index."""
import argparse
from collections import defaultdict
import hashlib
import io
from pathlib import Path
import re
import tarfile

INDEX = 'bcd6782c078f4f3521300c7d1f7a26ebd766011a62adf45c1111634c2291ac10'
CRATE = 'e660451e55124f798a69a5af3f49ccfbefbd41910eefd25caf2393e1f3473ec1'
TABLE = '6aaa720f798e781ef203edf15086a39d41c32b20ef9c1ae72c0707ba017407c0'


def checked(data, expected, label):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'Unexpected SHA-256 for {label}')
    return data


# Numeric differences from the archived import, measured before its hex truncation.
# These compatibility values must never be used to decode product input.
HISTORICAL = {
    'OverBar': 0xAF, 'UnderBar': 0x332, 'epsiv': 0x3B5, 'varepsilon': 0x3B5,
    'phiv': 0x3C6, 'varphi': 0x3C6, 'epsi': 0x3F5, 'ohm': 0x2126,
    'angst': 0x212B, 'race': 0x29DA,
}


def groups(index):
    # Parse only the pinned declarations. Never evaluate external XML entities.
    grouped = defaultdict(list)
    seen = set()
    for chunk in index.split('<character id="')[1:]:
        scalar = chunk.split('"', 1)[0]
        for name, group in re.findall(r'<entity id="(\w+)" set="([^"]+)"', chunk):
            if name in seen or not re.match(
                    r'9573-2003-(?!isogrk[124])|mml|html5-|xhtml1-|predefined', group):
                continue
            seen.add(name)
            if name in HISTORICAL:
                value = HISTORICAL[name]
            elif name not in {'bsolhsub', 'suphsol'} and re.fullmatch(r'U[\dA-F]{5}', scalar):
                value = int(scalar[1:], 16)
            else:
                continue  # Multi-scalar references in the older index.
            grouped[value].append(name)
    return grouped


def render(grouped):
    lines = []
    for value, names in sorted(grouped.items()):
        # Restore the two alias positions affected by later reassignments.
        if value == 0xAF:
            names = sorted(names, key=str.lower)
        if value == 0x3B5:
            names = names[1:] + names[:1]
        digits = f'{value:02X}'
        if len(digits) % 2:
            digits = digits[:-1]  # Match the historical bug only for comparison.
        arms = [f'b"{name}"' for name in names]
        pattern = '        ' + ' | '.join(arms)
        if len(pattern) > 100:
            pattern = '        ' + '\r\n        | '.join(arms)
        output = f'"\\u{{{digits}}}"'
        line = f'{pattern} => {output},'
        if len(line.split('\r\n')[-1]) > 100:
            line = f'{pattern} => {{\r\n            {output}\r\n        }}'
        lines.append(line)
    return ('\r\n'.join(lines) + '\r\n').encode('ascii')


def verify(index, crate):
    data = groups(checked(index, INDEX, 'W3C Unicode index').decode())
    generated = checked(render(data), TABLE, 'regenerated arms')
    with tarfile.open(fileobj=io.BytesIO(checked(crate, CRATE, 'original crate')), mode='r:gz') as archive:
        source = archive.extractfile('quick-xml-0.41.0/src/escape.rs').read()
    function = source.partition(b'pub const fn resolve_html5_entity')[2]
    arms = function.partition(b'let s = match entity.as_bytes() {\r\n')[2]
    original, end, _ = arms.partition(b'        _ => return None,')
    if not end or original != generated:
        raise ValueError('The complete HTML match arms differ')
    return {'names': sum(map(len, data.values())), 'groups': len(data),
            'bytes': len(generated), 'sha256': TABLE}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('unicode_xml', type=Path)
    parser.add_argument('crate', type=Path)
    args = parser.parse_args()
    print(verify(args.unicode_xml.read_bytes(), args.crate.read_bytes()))


if __name__ == '__main__':
    main()
