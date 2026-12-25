"""Locate and compare quoted material in the Windows notice collections, without assigning a ZIP license."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

# SHA-256 over sorted JSON of basename to SHA-256. A changed introduction,
# donor, link or change record invalidates the line references as well.
HISTORICAL = 'bb950125d13872f5da19210e2c83a47649689438d9e8b4bbf85068d97b94b34c'
CORPUS = 'a4bda751bf024b65f3bc63c39082e9829beb881cf693fcafd4384dd58f28a663'
NATIVE = '0b941eb4ca6a7058b557598a8aa4682bfbcf65c3f5dbbd775460daa15119c419'
RUNTIME = '255666dd04fbb2f5549d820ce947ca808b3a89a0ce45910049b66bbb273735e3'
TLP = '07201c87e1c5525b60c310ac54552d3a87f59f6cd991c5b078e39e32f8dc86da'
# First line of each group of adjacent fenced quotations, indexed by
# subject for retention. Subjects describe evidence, not SPDX expressions.
QUOTES = {
    'data-17': {17: 'CC0 legal code', 147: 'HarfBuzz terms and authors', 324: 'Microsoft MIT',
                354: 'Unicode', 403: 'blurrr MIT', 438: 'tiny-skia and Skia BSD',
                525: 'Lemire dedication', 535: 'WyRand Unlicense'},
    'data-followup': {34: 'project and donor permissions', 161: 'IJG README', 558: 'XCB notices',
                      1138: 'FreeType and Adobe headers', 1438: 'FreeType license', 1617: 'Skia BSD',
                      1654: 'HarfBuzz terms and authors'},
    'data-resolution': {15: 'Lyon and fontTools MIT', 76: 'cu2qu Apache', 304: 'Vello and Skia',
                        374: 'Pomax', 386: 'Naga donors', 510: 'Microsoft MIT',
                        530: 'CC BY 4.0 legal code', 934: 'DXC terms'},
    'data-supplement': {21: 'Unicode and ICU', 216: 'Little CMS MIT', 249: 'stb',
                        274: 'libpng', 342: 'W3C 2023'},
    'dictionary-followup': {17: 'Rust MIT', 70: 'WHATWG'},
    'libc-resolution': {},
    'math-resolution': {34: 'public domain declarations'},
    'native-followup': {13: 'Rand and helpers MIT', 117: 'Fossil header and BSD', 173: 'Go BSD',
                        215: 'Rust and donors MIT', 323: 'Sun 2004 grants', 347: 'ARM BSD'},
    'native-supplement': {15: 'Rust notices', 104: 'Abseil Apache', 127: 'donor MIT', 230: 'Druid Apache',
                          253: 'W3C 2015', 298: 'TLP 4 BSD'},
    'portable-source-credits': {71: 'Rust notices', 226: 'hyper-tls MIT', 260: 'web-platform-tests BSD',
                                284: 'rcc and Rustup', 342: 'IDNA notices', 392: 'YAML suite MIT',
                                425: 'picoquic', 482: 'Rust and Tokio', 542: 'rustix choice',
                                581: 'Odds MIT', 617: 'Rand notices', 679: 'Tokio TLS MIT',
                                746: 'W3C 2015 and short notice'},
    'ports-17': {19: 'encoding_rs notices', 127: 'YAML donors MIT', 189: 'Chromium BSD'},
    'ports-followup': {15: 'Crypto++ dedication and compilation', 41: 'terminal colors',
                       90: 'Boost', 130: 'WebKit', 164: 'Chromium and Go', 224: 'DNS test donors',
                       313: 'RFC 6125 legend', 336: 'lexical Rust MIT', 371: 'clipboard MIT',
                       441: 'NetworkX BSD', 483: 'Neo4j MIT'},
    'ports-resolution': {53: 'Rust MIT'},
    'ports-supplement': {23: 'donor MIT', 144: 'Unlicense', 175: 'SIMD MIT', 206: 'miniz MIT',
                         231: 'zlib-ng', 267: 'Rand translations', 327: 'Apache contributors',
                         341: 'keyboard notices', 432: 'clipboard and parser'},
    'reconstructed-supplement': {16: 'accesskit_unix MIT', 52: 'hyper-util MIT', 82: 'epaint donors MIT'},
    'reduced-sources': {},
    'samples-8': {15: 'donor MIT', 97: 'Adobe glyph list', 167: 'fontTools MIT', 193: 'W3C 2023',
                  217: 'Adobe FreeType terms', 248: 'FreeType license'},
}
# Text collections contain interleaved credits and terms. Retain the
# entire section, including the project annotations, with each source.
SECTIONS = {
    'mingw-w64': {1: 'runtime index', 12: 'startup and TLS', 30: 'pseudo-relocation',
                  49: 'stdio Marshall and Lucent', 171: 'Lucent 1998',
                  203: 'Lucent 1998 and 1999', 234: 'Lucent 1998-2000'},
    'pxfm': {1: 'change record', 15: 'pxfm and erydanos BSD', 63: 'beta Zlib', 94: 'Sun rounding',
             111: 'libm and donors', 419: 'SLEEF Boost', 454: 'CORE-MATH', 645: 'LLVM libc'},
    'vello': {1: 'change record', 9: 'Vello', 46: 'Fearless SIMD and Kurbo', 98: 'blurrr MIT',
              131: 'tiny-skia BSD', 172: 'Skia BSD'},
}


def digest(raw):
    return sha256(raw).hexdigest()


def runtime(raw):
    """Match the 94 standard library credits and two compiler-rt records to their tagged source bytes."""
    if digest(raw) != RUNTIME:
        raise ValueError('Different Rust runtime credits')
    headers = list(re.finditer(rb'^={76}\n((?:[^\n]+\n)+?)SHA-256 ([0-9a-f]{64})\n-{76}\n\n', raw, re.M))
    entries = {}
    for i, header in enumerate(headers):
        # The blank line separating records is outside the quoted input.
        end = headers[i+1].start() - 1 if i+1 < len(headers) else len(raw)
        sha = header[2].decode()
        if digest(raw[header.end():end]) != sha:
            raise ValueError('Changed Rust runtime notice block')
        for path in header[1].decode().splitlines():
            if path in entries:
                raise ValueError('Duplicate Rust runtime notice')
            entries[path] = sha
    if len(entries) != 96 or len(set(entries.values())) != len(headers) or len(headers) != 42:
        raise ValueError('Incomplete Rust runtime credits')
    return dict(sha256=RUNTIME, sources=entries, uniqueTexts=len(headers))


def sections(lines, stem, historical=False):
    """Yield inclusive line spans for quotations or plain text sections in the pinned corpus."""
    if stem in SECTIONS:
        starts = list(SECTIONS[stem]) + [len(lines) + 1]
        for first, following in zip(starts, starts[1:]):
            yield first, following - 1, SECTIONS[stem][first]
        return
    groups = QUOTES[stem]
    if historical and stem == 'native-supplement':
        groups = {k: v for k, v in groups.items() if k != 298}
        groups.update({292: 'TLP 4 sections 3.c-d', 336: 'TLP 4 BSD'})
    boundaries = [i for i, line in enumerate(lines, 1) if line.startswith(b'```')]
    if len(boundaries) % 2 or not groups.keys() <= {n+1 for n in boundaries[::2]}:
        raise ValueError('Missing quotation in ' + stem)
    for begin, end in zip(boundaries[::2], boundaries[1::2]):
        first = begin + 1
        yield first, end - 1, groups[max(n for n in groups if n <= first)]


def check_ietf(tlp, excerpts):
    """Verify the BSD notice and any historical quotation against the pinned transcript."""
    if digest(tlp) != TLP:
        raise ValueError('Different Trust Legal Provisions transcript')
    original = ' '.join(tlp.decode().split())
    original = re.sub(r'[23] IETF Trust Legal Provisions Relating to IETF Documents '
                      r'Effective Date: December 28, 2009 ', '', original)
    for line, text in excerpts.items():
        template = ' '.join(text.decode().split())
        if line in {298, 336}:
            template = template.replace('Copyright (c) 2014', 'Copyright (c) <insert year>', 1)
        if template not in original:
            raise ValueError('Changed IETF terms at line ' + str(line))


def cross_references(files, packages, notices):
    """Distinguish cross-target references and link-only credits from quoted code."""
    table = dict(re.findall(r'\| `([^`]+)` \| `([a-f0-9]{64})`', files['portable-source-credits.md'].decode()))
    local = table.keys() & packages.keys()
    if len(table) != 40 or len(local) != 31 or any(packages[p]['archiveSha256'] != table[p] for p in local):
        raise ValueError('Different source credit table or crate')
    if any(p.startswith('fastrand v') for p in packages):
        raise ValueError('Check fastrand attribution for this target')
    links = []
    for path in notices.namelist():
        if not path.startswith('source-notices/'):
            continue
        data = notices.read(path).lower()
        if b'craigster0' in data or b'fastrand' in data:
            raise ValueError('Check fastrand credit for this passage')
        if b'stackoverflow.com/' in data:
            if not all(re.fullmatch(rb'// (?:see: )?https?://stackoverflow\.com/questions/\S+', line.strip())
                       for line in data.splitlines()):
                raise ValueError('Review Stack Overflow excerpt')
            links.append(path)
    if len(links) != 3:
        raise ValueError('Missing Stack Overflow links')
    return dict(present=sorted(local), outsideTarget=sorted(table.keys() - local), linkOnly=sorted(links))


def inspect(files, tlp):
    """Require the exact twenty documents and return a reproducible quotation index."""
    pins = {name: digest(raw) for name, raw in files.items()}
    fingerprint = digest(json.dumps(pins, sort_keys=True).encode())
    historical = fingerprint == HISTORICAL
    if not historical and fingerprint != CORPUS:
        raise ValueError('Changed credit collection')
    documents, quoted, ietf = {}, set(), {}
    count = 0
    references = []
    for name, raw in files.items():
        lines = raw.splitlines(keepends=True)
        parts = []
        stem = name.removesuffix('-credits.txt') if name.endswith('.txt') else Path(name).stem
        for first, last, subject in sections(lines, stem, historical):
            data = b''.join(lines[first-1:last])
            parts.append(dict(first=first, last=last, subject=subject, sha256=digest(data)))
            if name.endswith('.md'):
                if digest(data).encode() in raw:
                    references.append(f'{name}:{first}')
                quoted.add(data)
                count += 1
            if name == 'native-supplement.md' and subject.startswith('TLP 4 '):
                ietf[first] = data
        documents[name] = dict(sha256=pins[name], parts=parts)
    expected = (193, 168, {292, 336}) if historical else (192, 167, {298})
    if (count, len(quoted), set(ietf)) != expected:
        raise ValueError('Incomplete quotation coverage')
    if len(references) != 13:
        raise ValueError('Different donor text reference')
    check_ietf(tlp, ietf)
    return dict(documents=documents, quotations=count, uniqueQuotations=len(quoted),
                embeddedDigestMatches=sorted(references), tlpSha256=TLP)


def checkout():
    folder = Path(__file__).resolve().parents[4] / 'rust/audit/notices'
    names = [name + '.md' for name in QUOTES] + [name + '-credits.txt' for name in SECTIONS]
    return {name: (folder/name).read_bytes() for name in names}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tlp', type=Path, help='pdftotext -layout transcript of the 2009 TLP 4.0 document')
    args = parser.parse_args()
    json.dump(dict(checkoutOnly=True, **inspect(checkout(), args.tlp.read_bytes())), sys.stdout,
              sort_keys=True, indent=2)
    print()
