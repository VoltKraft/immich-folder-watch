"""Reconcile Skrifa outline inputs and all five linked high-precision Vello blend sections."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import re
import struct
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import editor_charstring as charstring
from archive_rights import payload
from editor_portions import code_symbols
from editor_rendering import LINKS, SOURCES, code_bytes
from editor_terms import GUI, NOTICES_DIR, ROOT, WIX_TEXT_REVISION, compiler_receipt, location, section
from license_review import EDITOR, NOTICES, UNKNOWN, archive, checked, digest, encode, receipt, require

SKRIFA = 'skrifa-0.44.0'
KIT = '819ab7d62b1d3e72d9d9dea5650bac30424f9111364bb94928dbf5ecad1baa68'
MIT = '7b4c9a3946dfcea7967582760e963e27799e225dcf20565c8ef55324bb017427'
BLEND = 'vello_cpu-0.2.0/src/fine/highp/blend.rs'
# Offsets in the exact linked sections. Each row records a range comparison,
# packed divisions and masks. The two fallback instances have the same layout.
X64 = {
    'sse4_2': [(0x34a, [0x326, 0x336, 0x346], [0x35b, 0x365, 0x36a]),
               (0x57c, [0x563, 0x56e, 0x579], [0x58e, 0x598, 0x59d])],
    'avx2': [(0x1d5, [0x1e4, 0x1fc, 0x20f], [0x1ee, 0x201, 0x214]),
             (0x3a8, [0x3b7, 0x3cd, 0x3df], [0x3c0, 0x3d2, 0x3e4])],
    'fallback': [(0x836, [0x88d, 0x89e, 0x8b1, 0x8c8, 0x8dd], [0x890, 0x8a9, 0x8bd, 0x8d5, 0x8e5]),
                 (0xdc3, [0xde6, 0xdfa, 0xe0d, 0xe24, 0xe37], [0xde9, 0xe05, 0xe19, 0xe2f, 0xe3f])],
}


def x64_sites(code, backend):
    """Match only the reviewed packed register forms at their instruction boundaries."""
    prefix = rb'(?:\xc4..|\xc5.)' if backend == 'avx2' else rb'\x66?[\x40-\x4f]?\x0f'

    def check(pos, opcode):
        require(re.match(prefix + opcode, code[pos:pos + 8], re.S), 'Different blend instruction')

    rows = []
    for compare, divisions, masks in X64[backend]:
        fallback = backend == 'fallback'
        check(compare, rb'\xc2[\xc0-\xff]' + (rb'\x04' if fallback else rb'\x00'))
        for divide, mask in zip(divisions, masks, strict=True):
            check(divide, rb'\x5e[\xc0-\xff]')
            check(mask, (rb'\x54' if fallback else rb'\xdf') + rb'[\xc0-\xff]')
        rows.append(dict(compare=compare, divisions=divisions, masks=masks))
    return rows


def neon_sites(code):
    """The first path branches over a second extrema calculation to shared scaling code."""
    jump, = struct.unpack_from('<I', code, 0x248)
    require(jump == 0x14000012, 'Different NEON branch')
    for start in (0x214, 0x25c):
        ops = struct.unpack_from('<13I', code, start)
        kinds = Counter(word & 0xffe0fc00 for word in ops)
        require(kinds == {0x4e20f400: 4, 0x4ea0f400: 4, 0x4ea0d400: 5}, 'Different NEON extrema')
    tail = dict(compare=0x2a4, divisions=[0x298, 0x29c, 0x2b0], masks=[0x2c0, 0x2c4, 0x2f0])
    require(code[0x2a4:0x2a8] == bytes.fromhex('d5daa04e'), 'Different NEON range comparison')
    for reg, division, mask in zip([20, 23, 19], tail['divisions'], tail['masks'], strict=True):
        div, = struct.unpack_from('<I', code, division)
        clear, = struct.unpack_from('<I', code, mask)
        require(div == 0x6e36fc00 + reg * 33 and clear == 0x4e751c00 + reg * 33,
                'Different NEON division or mask')
    return dict(extrema=[0x214, 0x25c], shared=0x290, **tail)


def blends(image, target, arch, functions):
    _, start, text = section(image, target, b'.text')
    expected = ['sse4_2', 'avx2', 'fallback', 'fallback'] if arch == 'x64' else ['neon']
    result = []
    for backend, row in zip(expected, functions, strict=True):
        require(backend in row['section'] and '5highp5blend3mix' in row['section'], 'Different blend backend')
        code = code_bytes(image, start, len(text), row)
        sites = neon_sites(code) if backend == 'neon' else x64_sites(code, backend)
        result.append(dict(backend=backend, offset=row['offset'], sha256=digest(code), sites=sites))
    return result


def outline_sources(crate):
    """Include all outline references, including test material, as a conservative source inventory."""
    tree = ROOT / GUI / SKRIFA
    files, references = {}, {}
    with tarfile.open(fileobj=io.BytesIO(checked(crate, KIT)), mode='r:gz') as package:
        for member in package:
            if not (member.isfile() and member.name.startswith(SKRIFA + '/src/outline/')
                    and member.name.endswith('.rs')):
                continue
            name = member.name.split('/src/outline/')[1]
            raw = package.extractfile(member).read()
            require(raw == (tree / 'src/outline' / name).read_bytes(), 'Different Skrifa source')
            files[name] = raw.decode().splitlines()
            urls = re.findall(r'freetype/[^\s<>]*?/blob/([a-f0-9]+)/((?:src|include)/[\w/.-]+)', raw.decode())
            references[name] = sorted({rev + '/' + path for rev, path in urls})
    require(len(files) == 63, 'Different outline source count')
    return files, references


def positions(data, base, file_offset, files):
    """Resolve Rust panic records through the path pointer, UTF-8 length and source coordinates."""
    prefix = ('/ifw/source/' + GUI + '/' + SKRIFA + '/src/outline/').encode()
    result = {}
    for path in re.finditer(re.escape(prefix) + rb'([\w./]+?\.rs)', data):
        name = path[1].decode()
        require(name in files, 'Unreviewed outline source')
        pointer = struct.pack('<QQ', base + path.start(), len(path[0]))
        for record in re.finditer(re.escape(pointer), data):
            line, column = struct.unpack_from('<II', data, record.end())
            require(1 <= line <= len(files[name]) and 1 <= column <= len(files[name][line - 1]) + 1,
                    'Different outline source position')
            result.setdefault(name, []).append([line, column, file_offset + record.start()])
    return result


def symbols(image, target, arch):
    _, offset, text = section(image, target, b'.text')
    pe, = struct.unpack_from('<I', image, 60)
    start, count, size = struct.unpack_from('<IIH', image, pe + 12)
    require(image[pe + 24 + size:pe + 32 + size] == b'.text\0\0\0', 'Unexpected code section order')
    all_symbols = list(code_symbols(image, start, count, 1, len(text)))
    entries = sorted((key, offset + pos) for key, pos in all_symbols
                     if '_6skrifa7outline' in key)
    groups = {}
    for group in ('3cff4hint', '8autohint', '4glyf4hint'):
        rows = [row for row in entries if '_6skrifa7outline' + group in row[0]]
        groups[group] = dict(names=len(rows), addresses=len({pos for _, pos in rows}), sha256=digest(encode(rows)))
    require(len(entries) == 478 and groups['3cff4hint']['names'] == 111, 'Different outline symbols')
    return dict(names=len(entries), addresses=len({pos for _, pos in entries}),
                sha256=digest(encode(entries)), groups=groups,
                charstring=charstring.trace(text, arch, offset, all_symbols),
                stack=charstring.stack_code(text, arch, offset, all_symbols))


def headers(text, references):
    blocks = {}
    for block in text.split('#### ')[1:]:
        title, _, body = block.partition('\n')
        for file in re.findall(r'\b\w+\.[ch]\b', title):
            blocks.setdefault(file, []).append((title, body))
    names = {path.rsplit('/', 1)[-1] for paths in references.values() for path in paths}
    require(names <= blocks.keys(), 'Missing FreeType header')
    adobe = set()
    for name in sorted(names):
        for title, body in blocks[name]:
            require('Copyright' in body and 'FreeType' in body, 'Incomplete FreeType header')
            if 'Adobe Systems Incorporated' in body:
                require('royalty-free' in body and 'patent litigation' in body and 'shall terminate' in body,
                        'Missing Adobe patent terms')
                adobe.add(name)
    return dict(names=sorted(names), adobe=sorted(adobe))


def review(archives, reports, crate, fonts, freetype):
    cs, donors = charstring.sources(fonts, freetype)
    files, references = outline_sources(crate)
    revision = WIX_TEXT_REVISION
    with ZipFile(reports) as evidence:
        raw = evidence.read('reports/editor-links.json')
    require(digest(raw) == LINKS, 'Different editor link evidence')
    links = json.loads(raw)
    checked(ROOT / GUI / BLEND, SOURCES['highp/blend.rs'])
    manifest = ROOT / 'docs/rust/candidate-6860e960.sha256'
    pins = {k: v for v, k in (s.split() for s in manifest.read_text().splitlines())}
    targets = {}
    for arch in ('x64', 'arm64'):
        portable, inventory = payload(archives, revision, pins, arch)
        root = 'immich-folder-watch-windows-' + arch + '/'
        with archive(portable) as package:
            image, raw, compiler = (package.read(root + k) for k in (EDITOR, NOTICES, receipt(EDITOR)))
        prior = links['targets'][arch]
        facts = compiler_receipt(compiler, revision, arch)
        target = facts['target']
        require(digest(image) == prior['imageSha256'] == facts['gnullvm']['replaySha256']
                and digest(raw) == prior['noticesSha256'], 'Different installed editor')
        with archive(raw) as z:
            metadata = json.loads(z.read('manifest.json'))
            charstring.grants(z, metadata, donors, prior['noticeFiles'], cs['stackProjection'])
            kit = metadata['packages']['skrifa v0.44.0']
            require(kit['archiveSha256'] == KIT and digest(z.read('crates/' + SKRIFA + '/LICENSE-MIT')) == MIT,
                    'Different Skrifa kit or grant')
            for name in ('data-followup.md', 'tiny-skia-BSD', 'data-17.md', SKRIFA + '-FreeType-FTL.TXT'):
                require(digest(z.read(NOTICES_DIR + name)) == prior['noticeFiles'][name], 'Different merged credit')
            body = z.read(NOTICES_DIR + 'data-followup.md').decode().split('### FreeType\n')[1].split('#### FTL.TXT')[0]
        base, offset, data = section(image, target)
        sites = positions(data, base, offset, files)
        # Keep the separate stack implementation visible in the attribution boundary.
        for line, column in ((212, 51), (316, 53), (365, 9)):
            location(data, base, 'read-fonts-0.41.0/src/ps/cff/stack.rs', line, column)
        requires = headers(body, references)
        targets[arch] = dict(msiSha256=inventory['msiSha256'], imageSha256=digest(image), noticesSha256=digest(raw),
                             outlineSites=sites, outlineSymbols=symbols(image, target, arch), outlineCredits=requires,
                             representedCredits=headers(body, {k: references[k] for k in sites}),
                             blend=blends(image, target, arch, prior['codeEvidence']['functions']['blend']),
                             licenseConcluded=UNKNOWN)
    return dict(revision=revision, targets=targets, editorLinksSha256=LINKS, skrifaSha256=KIT,
                outlineReferences=references, blendSha256=SOURCES['highp/blend.rs'],
                portionTerms=dict(blend='MIT AND BSD-3-Clause', outlinePorts='MIT AND FTL', charstring='MIT AND FTL'),
                charstring=cs,
                distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('reports', type=Path)
    parser.add_argument('crate', type=Path)
    parser.add_argument('fonts', type=Path)
    parser.add_argument('freetype', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
