"""Trace optimized Vello helpers inside the two 6860e960 editors without executing them."""
import argparse
import json
import math
from pathlib import Path
import re
import struct
import sys
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor_shaping as shaping
from archive_rights import payload
from editor_terms import GUI, NOTICES_DIR, ROOT, WIX_TEXT_REVISION, compiler_receipt, section
from license_review import EDITOR, NOTICES, UNKNOWN, archive, checked, digest, encode, receipt, require

LINKS = '442cdec84a38961733bb4df61748cc30db8be25bf2db6740a8bb4c8167f50421'
CRATE = 'vello_cpu-0.2.0'
MIT = 'adf157330f722fe7cfd5964a2a6974eff851b718228c6735724a11706e6f4dec'
SOURCES = {
    'common/image.rs': 'c8dde7bbdff16bde0202698c070941866791b2a2c47dfff31e1c2faccf3b7c9b',
    'common/rounded_blurred_rect.rs': 'bc5890df3a5e4b9144224b5e13258bc8dcd3cda822bfa5ff304a469434671c53',
    'highp/blend.rs': 'fdb20166c542aa271e7052fdf856d8475682b79e635a36656c21e2f5bd6610a4',
}
# The two reviewed instruction spans, including the three divisions and lane masks.
# See docs/rust/msi-editor-terms.md for the register assignments and source lines.
SATURATION = {
    'x64': (0x2de, 0x36f, '238d0a59ea1ac712157c0955c4c649452057bc0b39ebe62f6f4dda960e1d85e1'),
    'arm64': (0x25c, 0x2f4, '413e39eeb1c8da1015548875002e328866cd017ad75c8bd360b634770fe44c82'),
}


def f32(x):
    return struct.unpack('<f', struct.pack('<f', x))[0]


def coefficients(blur):
    """Selected matrix entries with Rust f32 rounding at each step, and the erf7 polynomial."""
    body = blur.split('fn compute_erf7(simd: S, x: Self) -> Self {')[1].split('let p3')[0]
    values = re.findall(r'Self::splat\(simd, (0\.\d+)\)', body)
    require(len(values) == 3 and 'FRAC_2_SQRT_PI' in body, 'Different rounded blur polynomial')
    # image.rs, cubic_resampler(b, c) with b = c = 1/3. Some backends fold the sign
    # into the operation. Record each actual signed operand, compare magnitudes.
    b = c = f32(1 / 3)
    a = f32(f32(1 / 6) * b)
    return {
        'bicubic': {'m00': a, 'm02': f32(f32(.5 * b) + 2 * c), 'm03': f32(-a - c),
                    'm10': f32(1 - f32(f32(2 / 6) * b)), 'm13': f32(f32(2 - f32(1.5 * b)) - c),
                    'm22': f32(f32(3 - f32(2.5 * b)) - 2 * c), 'm32': -c},
        'roundedBlur': {'scale': f32(2 / math.sqrt(math.pi)),
                        **{f'coefficient{i}': f32(float(v)) for i, v in enumerate(values)}},
    }


def x64_operands(code, address, data, base, file_offset):
    """RIP-relative MOVAPS, ADDPS and VBROADCASTSS forms in the pinned painter sections."""
    pattern = rb'(?:\x44?\x0f[\x28\x58]|\xc4[\x62\xe2][\x79\x7d]\x18)[\x05\x0d\x15\x1d\x25\x2d\x35\x3d]....'
    for m in re.finditer(pattern, code, re.S):
        displacement, = struct.unpack_from('<i', code, m.end() - 4)
        start = address + m.end() + displacement - base
        lanes = 1 if m[0][0] == 0xc4 else 4
        if 0 <= start <= len(data) - lanes * 4:
            raw = data[start:start + 4]
            if data[start:start + lanes * 4] == raw * lanes:
                yield raw, dict(instruction=m.start(), operandFileOffset=file_offset + start, lanes=lanes)


def arm64_operands(code):
    """Follow MOVZ Wn, MOVK Wn LSL 16, DUP Vd.4S, Wn in the checked straight-line prologues."""
    low, full = {}, {}
    for pos in range(0, min(len(code), 0xc4) - 3, 4):
        op, = struct.unpack_from('<I', code, pos)
        reg, imm = op & 31, (op >> 5) & 0xffff
        if (op & 0xff800000) in (0x52800000, 0x72800000):
            full.pop(reg, None)
            old = low.pop(reg, None)
            if op & 0xffe00000 == 0x52800000:
                low[reg] = (imm, pos)
            elif old and op & 0xffe00000 == 0x72a00000:
                full[reg] = (struct.pack('<HH', old[0], imm), old[1], pos)
        elif op & 0xfffffc00 == 0x4e040c00 and (imm & 31) in full:
            raw, first, second = full[imm & 31]
            yield raw, dict(instruction=pos, low=first, high=second, register=imm & 31)


def operands(found, expected):
    result = {}
    for raw, location in found:
        value, = struct.unpack('<f', raw)
        for key, coefficient in expected.items():
            if abs(value) == abs(coefficient):
                result.setdefault(key, dict(value=value, **location))
    require(result.keys() == expected.keys(), 'Missing inlined renderer coefficient')
    return result


def code_bytes(image, start, size, row):
    pos, length = row['offset'], row['bytes']
    require(start <= pos and 0 < length <= start + size - pos, 'Renderer outside editor code')
    code = image[pos:pos + length]
    require(digest(code) == row['linkedSha256'], 'Different linked renderer')
    return code


def observe(image, target, arch, groups, expected):
    addr, start, text = section(image, target, b'.text')
    base, file_offset, data = section(image, target)
    result = {}
    for group, values in expected.items():
        rows = groups[group]
        require(len(rows) == (6 if arch == 'x64' else 2), 'Different painter count')
        result[group] = []
        for row in rows:
            code = code_bytes(image, start, len(text), row)
            found = (x64_operands(code, addr + row['offset'] - start, data, base, file_offset)
                     if arch == 'x64' else arm64_operands(code))
            result[group].append(dict(offset=row['offset'], operands=operands(found, values)))
    row = groups['blend'][0]
    code = code_bytes(image, start, len(text), row)
    first, last, expected_hash = SATURATION[arch]
    require(digest(code[first:last]) == expected_hash, 'Different saturation helper')
    result['saturation'] = dict(offset=row['offset'] + first, bytes=last - first, sha256=expected_hash)
    return result


def grants(raw, prior, donors):
    path = 'crates/' + CRATE + '/LICENSE-MIT'
    files = {path: MIT}
    with archive(raw) as z:
        manifest = json.loads(z.read('manifest.json'))
        crate = manifest['packages']['vello_cpu v0.2.0']
        require(manifest['revision'] == WIX_TEXT_REVISION and crate['licenseDeclared'] == 'Apache-2.0 OR MIT'
                and path in crate['notices'] and digest(z.read(path)) == MIT, 'Different installed Vello grant')
        for name in ('data-17.md', 'tiny-skia-BSD'):
            key = NOTICES_DIR + name
            text = z.read(key)
            files[key] = digest(text)
            require(files[key] == prior[name] == manifest['notices'][key]
                    and text == (ROOT / 'rust/audit/notices' / name).read_bytes(), 'Different rendering notice')
        key = 'crates/harfrust-0.12.0/LICENSE'
        files[key] = digest(z.read(key))
        require(files[key] == '3a7c3f0b887abb7c638faf022d29257418458614c6724b120ceeffb279f9c7d2'
                and key in manifest['packages']['harfrust v0.12.0']['notices'], 'Different HarfRust grant')
        credits = shaping.upstream_terms(donors, z.read(NOTICES_DIR + 'data-17.md').decode())
    return dict(files=files, harfBuzzCredits=credits)


def review(archives, reports, harfbuzz):
    arrays, donors = shaping.sources(harfbuzz)
    with ZipFile(reports) as evidence:
        raw = evidence.read('reports/editor-links.json')
    require(digest(raw) == LINKS, 'Different editor link evidence')
    links = json.loads(raw)
    revision = WIX_TEXT_REVISION
    manifest = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {k: v for v, k in (s.split() for s in manifest.read_text().splitlines())}
    folder = ROOT / GUI / CRATE
    checked(folder / 'LICENSE-MIT', MIT)
    inputs = {k: checked(folder / 'src/fine' / k, v) for k, v in SOURCES.items()}
    expected = coefficients(inputs['common/rounded_blurred_rect.rs'].decode())
    targets = {}
    for arch in ('x64', 'arm64'):
        portable, inventory = payload(archives, revision, pins, arch)
        root = 'immich-folder-watch-windows-' + arch + '/'
        with archive(portable) as package:
            image, notices, compiler = (package.read(root + k) for k in (EDITOR, NOTICES, receipt(EDITOR)))
        prior = links['targets'][arch]
        evidence = prior['codeEvidence']
        facts = compiler_receipt(compiler, revision, arch)
        target = facts['target']
        libraries = {u['package'] for u in facts['compilerUnits']['units']
                     if 'lib' in u['kinds'] and target in u['compiledFor']}
        require({'vello_cpu v0.2.0', 'harfrust v0.12.0'} <= libraries, 'Missing editor library')
        require(digest(image) == evidence['imageSha256'] == prior['imageSha256'] == facts['gnullvm']['replaySha256']
                and digest(notices) == prior['noticesSha256'], 'Different editor or notices')
        matched = observe(image, target, arch, evidence['functions'], expected)
        _, pos, data = section(image, target)
        matched['shaping'] = shaping.match(arrays, data, pos)
        for new in matched['shaping'].values():
            require(all(new['offset'] + new['bytes'] <= old['offset']
                        or old['offset'] + old['bytes'] <= new['offset']
                        for old in prior['retainedTables'].values()), 'Overlapping earlier editor tables')
        targets[arch] = dict(msiSha256=inventory['msiSha256'], imageSha256=digest(image), noticesSha256=digest(notices),
                             grants=grants(notices, prior['noticeFiles'], donors), matches=matched, licenseConcluded=UNKNOWN)
    return dict(revision=revision, targets=targets, editorLinksSha256=LINKS, sources=SOURCES, coefficients=expected,
                harfRust=shaping.HARFRUST, harfBuzz=shaping.HARFBUZZ,
                combiningClassDifferences={'84': dict(harfRust=0, harfBuzz=4), '91': dict(harfRust=0, harfBuzz=5)},
                portionTerms=dict(shaping='MIT AND LicenseRef-HarfBuzz-Old-MIT AND Unicode-3.0',
                                  bicubic='MIT AND BSD-3-Clause', roundedBlur='MIT', saturation='MIT AND BSD-3-Clause'),
                distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('reports', type=Path)
    parser.add_argument('harfbuzz', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
