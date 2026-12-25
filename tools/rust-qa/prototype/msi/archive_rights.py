"""Reconcile each quoted grant in the twenty mixed credit documents with the two delivered ZIPs."""
import argparse
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import notice_collections as corpus
from license_review import NOTICES, PROJECT, UNKNOWN, archive, checked, digest, encode, require
from notice_documents import AUDIT, BOOST, ISC_BODY, ISC_PERMISSION, UNICODE, UNLICENSE, legal_codes
from rebuild_imports import ROOT

# Terms and credit obligations for the subjects, keyed by first line in the pinned corpus.
# Preserve every block intact. These descriptions are not whole-member SPDX expressions.
TREATMENTS = {
    'data-17': {
        'CC0-1.0 legal code': [17], 'HarfBuzz Old MIT': [147, 198], 'ISC': [306], 'MIT': [324, 403],
        'Unicode-3.0': [354], 'BSD-3-Clause': [438, 479], 'Lemire dedication': [525], 'Unlicense': [535]},
    'data-followup': {
        'MIT': [34, 66, 93, 121], 'IJG README': [161],
        'XCB promotion restriction': [558, 593, 691, 728, 782, 810, 839, 876, 905, 942, 970, 999, 1029, 1055, 1087],
        'XCB Triplett, Oracle and Packard': [622], 'XCB shared grant at 558': [721, 868, 934],
        'Packard credit and advertising restriction': [758],
        'FTL': [1138, 1151, 1164, 1177, 1223, 1236, 1249, 1394, 1407, 1420, 1438],
        'FTL with Adobe patent terms': [1190, 1262, 1295, 1328, 1361], 'BSD-3-Clause': [1617],
        'HarfBuzz Old MIT': [1654, 1701, 1729, 1757, 1786]},
    'data-resolution': {
        'MIT': [15, 42, 304, 403, 437, 467, 510], 'Apache-2.0': [76, 92], 'BSD-3-Clause': [336],
        'Pomax attribution and source location': [374], '0BSD': [386], 'CC BY 4.0 legal code': [530],
        'NCSA with third-party index': [934]},
    'data-supplement': {
        'Unicode-3.0': [21, 77, 165], 'ICU including supporting documentation': [121],
        'MIT': [216, 249], 'libpng-2.0': [274, 288], 'W3C 2023': [342]},
    'dictionary-followup': {'MIT': [17], 'WHATWG HTML 2009': [70]},
    'libc-resolution': {},
    'math-resolution': {'Bernstein dedication': [34], 'Hamburg dedication': [43]},
    'native-followup': {
        'MIT': [13, 51, 82, 229, 261, 291], 'MIT including next paragraph': [215],
        'Fossil header and two-clause grant with views disclaimer': [117, 135],
        'BSD-3-Clause': [173, 177, 347], 'Sun 2004': [323, 333]},
    'native-supplement': {
        'MIT': [15, 43, 58, 127, 150, 173, 199], 'Apache-2.0': [104, 230],
        'W3C 2015': [253], 'TLP 4 BSD-3-Clause for ABNF': [298]},
    'portable-source-credits': {
        'MIT': [71, 78, 85, 126, 140, 188, 226, 305, 342, 392, 482, 508, 542, 581, 617, 627, 642, 679, 710],
        'BSD-3-Clause': [260, 284], 'Unicode-3.0': [371], 'Private Octopus file grant': [425],
        'W3C 2015': [746], 'W3C source short notice': [766]},
    'ports-17': {'MIT': [19, 30, 59, 127, 149], 'BSD-3-Clause': [189, 194]},
    'ports-followup': {
        'Individual file dedication': [15], 'Compilation copyright and individual file dedication': [20],
        'Reconstructed ISC': [41], 'MIT': [60, 336, 371, 399, 483], 'BSL-1.0': [90, 101],
        'BSD-2-Clause': [130], 'BSD-3-Clause': [164, 182, 188, 250, 256, 441],
        'webpki plural ISC variant': [224], 'Apache-2.0': [289], 'RFC 6125 unchanged excerpt': [313]},
    'ports-resolution': {'MIT': [53]},
    'ports-supplement': {
        'MIT': [23, 55, 83, 116, 175, 206, 267, 341, 432, 455], 'Unlicense': [144], 'Zlib': [231, 238],
        'Dedication and 0BSD': [293], 'Apache-2.0 author list': [327], 'MIT including next paragraph': [366, 391]},
    'reconstructed-supplement': {'MIT': [16, 52, 82, 113]},
    'reduced-sources': {},
    'samples-8': {
        'MIT': [15, 52, 167], 'BSD-3-Clause': [97], 'W3C 2023': [193],
        'FTL with Adobe patent terms': [217], 'FTL': [248, 422]},
    'mingw-w64': {
        PROJECT: [1], 'Runtime dedications and disclaimers': [12, 30],
        'Marshall and Lucent notices': [49], 'Lucent supporting documentation and advertising': [171, 203, 234]},
    'pxfm': {
        PROJECT: [1], 'BSD-3-Clause': [15], 'Zlib': [63], 'SunPro': [94],
        'Schultz, Sun and complete libm terms': [111], 'BSL-1.0': [419], 'CORE-MATH MIT variants': [454],
        'Apache-2.0 WITH LLVM-exception and historical NCSA': [645]},
    'vello': {PROJECT: [1], 'MIT': [9, 46, 98], 'BSD-3-Clause': [131, 172]},
}
SOURCES = {
    'rfc6125.txt': 'ee1f413f420bfa6199302b1a85669243f27076c803a120d55c15198e300d7cf1',
    'html': 'b85ed49acdc5411bb2698ac97aa41b87c0a67a3eb4969754e6e8186f02b7424d',
    'hb': 'ba8f810f2455c2f08e2d56bb49b72f37fcf68f1f4fade38977cfd7372050ad64',
    'icu': 'e55522d81edc687a341a4411e0776e54ca654e90147f354a90458aaced4116af',
    'pico': '50a70ff3d55e9e7c4a85fac538ffbba25dab74ef79963c105c084893f4d90c8e',
    'apachetext': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    'skia': '5f787c1dee3c56547f09ccc2906ab5f5293c4d8dd6c8654e573216c38e908dbd',
    'tiny': '6d41e05f1d54fe726997cb0334ec539f1dff50600b1d5d90462ec2b392770ced',
    'idna': 'ffcf59f6e97d765caa5ac8315e9511ba3b42955a554cbc431e4c016f20d25ca9',
    'puny': '483acb265f182907d1caf6cff9c16c96f31325ed23792832cc5d8b12d5f88c8a',
    'libm': '3823dda7cf046602f4b4e77ec8e227863dc4736037cc85bb33d9f19febe16bb7',
    'llvm': 'ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47',
    'oldmit': '23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3',
    'mit': 'b71bd43a069ca0641a9ecfe585ca7b3c53b5cc1608f8b68321168698e28b5ea1',
    'rustix.crate': 'ce726fa480ae3aa26c84a43e524fee49ba760c3d40596e162319507152b445a0',
    'lcms': 'c4f7b6136db321d657ce0619955b3d1602dc4ddfd424f01c9dc4b126e7126a38',
    'unicode': UNICODE, 'boost': BOOST, 'unlicense': UNLICENSE,
}
W3C = {'w3c15': '98ec3c38e539ec4d0295cac77bd6292cec509be92eb4ac7abb8d6d0edcfd3464',
       'w3c23': 'a77c3974c60449f15a49ecd334396ac3c6aa77ac853cac10709888e150f94ec9'}


def decisions(groups, expected):
    by_line = {}
    for treatment, starts in groups.items():
        for first in starts:
            require(first not in by_line, 'Duplicate treatment')
            by_line[first] = treatment
    require(sorted(by_line) == sorted(expected), 'Missing or unexpected treatment')
    return by_line


def classify(documents):
    """Bind the complete manual list to exact bytes before using line numbers."""
    hashes = {name: digest(raw) for name, raw in documents.items()}
    require(digest(json.dumps(hashes, sort_keys=True).encode()) == corpus.CORPUS, 'Changed credit documents')
    rows, passages = {}, {}
    for name, raw in sorted(documents.items()):
        stem = name.removesuffix('-credits.txt') if name.endswith('.txt') else Path(name).stem
        lines = raw.splitlines(keepends=True)
        sections = list(corpus.sections(lines, stem))
        choices = decisions(TREATMENTS[stem], [s[0] for s in sections])
        parts = []
        for first, last, subject in sections:
            data = b''.join(lines[first-1:last])
            passages[stem, first] = data
            parts.append(dict(first=first, last=last, sha256=digest(data), subject=subject, retain=choices[first]))
        rows[AUDIT + name] = dict(sha256=hashes[name], parts=parts)
    require(len(passages) == 213 and {stem for stem, _ in passages} | {'libc-resolution', 'reduced-sources'}
            == TREATMENTS.keys(), 'Different review scope')
    return rows, passages


class Text(HTMLParser):
    """Keep punctuation next to an inline link while separating adjacent paragraphs."""
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_endtag(self, tag):
        if tag in ('p', 'li', 'h2'):
            self.parts.append(' ')


def visible(raw):
    parser = Text()
    parser.feed(raw.decode())
    parser.close()
    return ' '.join(''.join(parser.parts).split())


def w3c(raw, expected):
    page = visible(raw)
    start = page.index('This work is being provided by the copyright holders')
    text = page[start:page.index('Versions', start)].strip()
    require(digest(text.encode()) == expected, 'Changed W3C terms')
    return text


def isc(raw):
    page = visible(raw)
    require(ISC_PERMISSION in page, 'Missing ISC permission for the license text')
    start = page.index('Permission to use, copy, modify, and/or distribute this software')
    end = 'USE OR PERFORMANCE OF THIS SOFTWARE.'
    body = page[start:page.index(end, start) + len(end)].replace('“', '"').replace('”', '"')
    require(digest(body.encode()) == ISC_BODY, 'Different ISC template')
    return body


def template_copies(notices, body):
    """Distinguish source conditions from the separate publisher grant for ISC wording."""
    variants = {'singular': body.replace(' ISC ', ' THE AUTHOR ')}
    variants['plural'] = variants['singular'].replace('THE AUTHOR ', 'THE AUTHORS ').replace('DISCLAIMS', 'DISCLAIM')
    obligation = ', provided that the above copyright notice and this permission notice appear in all copies'
    require(variants['singular'].count(obligation) == 1, 'Missing inclusion clause')
    variants['0BSD'] = variants['singular'].replace(obligation, '')
    matches = {name: {} for name in variants}
    for path in notices.namelist():
        raw = notices.read(path)
        # Compare complete passages only. Do not assign licenses to unmatched text or to a whole document.
        text = b' '.join(re.sub(rb'(?m)^ *(?://|#|\*) *', b'', raw).split())
        for name, value in variants.items():
            if value.encode() in text:
                require(text.count(value.encode()) == 1, 'Repeated template in ' + path)
                matches[name][path] = digest(raw)
    return matches


def overlap(blocks, donors):
    """Identify complete grants even when an older edition has no leading copyright line."""
    with tarfile.open(fileobj=io.BytesIO(donors['rustix.crate'])) as crate:
        require(crate.extractfile('rustix-0.36.0/LICENSE-MIT').read() == donors['oldmit']
                and crate.extractfile('rustix-0.36.0/COPYRIGHT').read() == blocks['portable-source-credits', 542],
                'Different rustix choice or MIT grant')
    require(donors['mit'][45:] == donors['oldmit'], 'Different Rust grants')
    full = {
        'mit': [('native-followup', 229), ('portable-source-credits', 85), ('ports-supplement', 23)],
        'oldmit': [('data-resolution', 437), ('dictionary-followup', 17), ('native-followup', 82),
                   ('native-supplement', 15), ('portable-source-credits', 140), ('ports-followup', 336),
                   ('ports-resolution', 53)],
        'skia': [('data-17', 479), ('data-followup', 1617), ('data-resolution', 336)],
        'tiny': [('data-17', 438)], 'puny': [('portable-source-credits', 342)]}
    for donor, keys in full.items():
        require({key for key, block in blocks.items() if block == donors[donor]} == set(keys),
                'Unexpected whole copies of ' + donor)
    embedded = {}
    for stem, first, donor in [('pxfm', 111, 'libm'), ('pxfm', 419, 'boost'), ('pxfm', 645, 'llvm'),
                                ('vello', 131, 'tiny'), ('vello', 172, 'skia')]:
        section, raw = blocks[stem, first], donors[donor]
        require(section.count(raw) == 1, 'Expected one complete embedded ' + donor)
        embedded[donor] = dict(section=stem, first=first, offsetWithinSection=section.index(raw), bytes=len(raw))
    return dict(whole=full, embedded=embedded)


def qualifiers(blocks, reference):
    """A retained credit without its second disclaimer or patent conditions is incomplete."""
    permission = reference[reference.index(b'Permission is hereby'):]
    terms = blocks['samples-8', 217]
    require(b'patent litigation' in terms and b'shall terminate' in terms, 'Incomplete Adobe clause')
    for stem, groups in TREATMENTS.items():
        for first in groups.get('HarfBuzz Old MIT', []):
            require(permission in blocks[stem, first], 'Incomplete HarfBuzz permission or disclaimer')
        for first in groups.get('FTL with Adobe patent terms', []):
            require(terms in blocks[stem, first], 'Different Adobe terms')


def compare(blocks, donors):
    qualifiers(blocks, donors['hb'])
    for stem, first, source, offset in [('data-17', 147, 'hb', 0), ('data-followup', 1654, 'hb', 0),
                                        ('data-17', 354, 'unicode', 0), ('data-supplement', 21, 'unicode', 0),
                                        ('data-supplement', 77, 'icu', 0), ('data-supplement', 121, 'icu', 2361),
                                        ('data-resolution', 92, 'apachetext', 0), ('ports-followup', 101, 'boost', 0),
                                        ('ports-followup', 313, 'rfc6125.txt', 1526),
                                        ('data-supplement', 216, 'lcms', 0),
                                        ('portable-source-credits', 371, 'idna', 0),
                                        ('portable-source-credits', 425, 'pico', 0)]:
        block = blocks[stem, first]
        require(donors[source][offset:offset+len(block)] == block, 'Changed donor ' + source)
    html = visible(b''.join(donors['html'].splitlines(keepends=True)[95:99]))
    require(html == ' '.join(blocks['dictionary-followup', 70].decode().split()), 'Different WHATWG grant')
    for key in [('data-17', 535), ('ports-supplement', 144)]:
        updated = blocks[key].replace(b'http:', b'https:').replace(b'unlicense.org>', b'unlicense.org/>')
        require(updated == donors['unlicense'], 'Changed Unlicense text')
    for stem, first, edition in [('native-supplement', 253, 'w3c15'), ('portable-source-credits', 746, 'w3c15'),
                                 ('data-supplement', 342, 'w3c23'), ('samples-8', 193, 'w3c23')]:
        text = blocks[stem, first].decode().replace('•', ' ').replace('(c) [YEAR]', '© [YEAR]')
        require(' '.join(text.split()) == w3c(donors[edition], W3C[edition]), 'Different W3C edition')



def original(archives, name, pins):
    if archives.is_dir():
        return checked(archives / name, pins[name])
    with ZipFile(archives) as transfer:
        raw = transfer.read('archives/' + name)
    require(digest(raw) == pins[name], 'Different transferred ' + name)
    return raw


def payload(archives, revision, pins, arch):
    """Match the original portable ZIP and separate message DLL to the installer receipt."""
    prefix = 'immich-folder-watch-windows-' + arch
    label = arch if arch == 'x64' else 'arm64-experimental'
    with archive(original(archives, f'windows-payload-{arch}-{revision}.zip', pins)) as container:
        portable = container.read(prefix + '.zip')
    with archive(original(archives, f'private-rust-msi-{label}-{revision}.zip', pins)) as product:
        facts = json.loads(product.read('build.json'))
        msi = digest(product.read('prototype.msi'))
        with archive(product.read('companion.zip')) as companion:
            inventory = json.loads(companion.read('inventory.json'))
    require(revision == inventory['revision'] == facts['revision'] and facts['architecture'] == arch
            and msi == inventory['msiSha256'] == facts['sha256'] == facts['repeatedSha256']
            and digest(portable) == inventory['portableSha256'] == facts['archiveSha256']
            and len(facts['files']) == 11, 'Different candidate')
    message = facts['eventMessages']
    require(message['name'] == 'ImmichFolderWatchMessages.dll' and message['name'] not in facts['files'],
            'Unexpected message DLL')
    hashes = {k: v['sha256'] for k, v in inventory['installed'].items()}
    require(hashes == {**facts['files'], message['name']: message['sha256']}, 'Different installed files')
    with archive(portable) as package:
        for name, value in facts['files'].items():
            require(digest(package.read(prefix + '/' + name)) == value, 'Different portable file ' + name)
    return portable, inventory


def installed(archives, revision, pins, arch, template):
    portable, inventory = payload(archives, revision, pins, arch)
    with archive(portable) as package:
        raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
    with archive(raw) as z:
        require(len(z.namelist()) == len(set(z.namelist())), 'Duplicate notice member')
        matches = template_copies(z, template)
        require({k: len(v) for k, v in matches.items()} == {'singular': 49, 'plural': 11, '0BSD': 4},
                'Different ISC comparison')
        names = [name for name in z.namelist() if name.startswith(AUDIT) and name.endswith(('.md', '-credits.txt'))
                 and name != AUDIT + 'rust-runtime-credits.txt']
        require(len(names) == 20, 'Different mixed documents')
        files = {path: z.read(path) for path in names}
        upstream = 'crates/libm-0.2.16/LICENSE.txt'
        libm = z.read(upstream)
        manifest = json.loads(z.read('manifest.json'))
    require(manifest['revision'] == revision and all(manifest['notices'][k] == digest(data)
            for k, data in {**files, upstream: libm}.items()), 'Different manifest')
    require(files[AUDIT + 'pxfm-credits.txt'].find(libm) == 7342 and digest(libm) ==
            '3823dda7cf046602f4b4e77ec8e227863dc4736037cc85bb33d9f19febe16bb7', 'Changed libm credit')
    return files, matches, dict(msiSha256=inventory['msiSha256'], noticesSha256=digest(raw), licenseConcluded=UNKNOWN)


def review(archives, revision, inputs, manifest=None):
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected full product revision')
    manifest = manifest or ROOT / f'docs/rust/candidate-{revision[:8]}.sha256'
    pins = {name: value for value, name in (line.split() for line in manifest.read_text().splitlines())}
    template = isc((inputs / 'isc').read_bytes())
    files, matches, x64 = installed(archives, revision, pins, 'x64', template)
    other, peer, arm64 = installed(archives, revision, pins, 'arm64', template)
    require(matches == peer, 'Different ISC copies between targets')
    require(files == other, 'Different mixed documents between architectures')
    records, blocks = classify({path.removeprefix(AUDIT): raw for path, raw in files.items()})
    sources = {k: checked(inputs / k, value) for k, value in SOURCES.items()}
    sources.update({k: (inputs / k).read_bytes() for k in W3C})
    compare(blocks, sources)
    return dict(revision=revision, targets=dict(x64=x64, arm64=arm64), documents=records,
                ccLegalCodes=legal_codes(files), w3cTextSha256=W3C,
                isc=dict(templateSha256=ISC_BODY, textPermission=ISC_PERMISSION, matchingMembers=matches),
                matchingTexts=overlap(blocks, sources),
                sourceSha256=SOURCES, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('revision')
    parser.add_argument('inputs', type=Path)
    parser.add_argument('--manifest', type=Path, help='Independently verified list for a new build')
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
