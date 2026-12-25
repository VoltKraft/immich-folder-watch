"""Bound the additional license identifiers from unresolved editor specializations at 6860e960."""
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
from editor_scope import REVISION, indirect, reference
from editor_terms import GUI, ROOT, compiler_receipt, section, strings
from license_review import EDITOR, NOTICES, UNKNOWN, archive, checked, digest, encode, receipt, require
from worker_literals import EVIDENCE

SNIPPETS = 'bf05d911a4e44f66cb148aa2ba2f37810605187529cd63740cfc1558a7541c0b'
PXFM = 'pxfm v0.1.30'
CSS = 'MIT AND LicenseRef-W3C-2023'
SEPARATE = {
    'bitflags v2.13.2': 'CC-BY-4.0',
    'presser v0.3.1': 'CC-BY-4.0',
    'rustc-hash v1.1.0': 'CC-BY-3.0 AND CC-BY-4.0',
    'thiserror v2.0.21': 'BSD-3-Clause',
}
COLOR = {
    'x11_colors': '4007a30ca7624184341ad2449706956656b528c6592cf7c703808af5e2d7969c',
    'flags': '957fe4733395dc109f98f1dc94f770c9e8248c5262f21c313e65024a0258e69b',
    'parse': '78230f696daf4e54bd1a63b45bad85566a8fdc1dd422b92aae8707b23221e208',
}


def lookup(name, salts):
    """Repeat color's generated static name lookup with wrapping u32 arithmetic."""
    key = 0
    for byte in name.encode('ascii'):
        key = (key * 9 + byte) & 0xffffffff

    def index(salt):
        mixed = ((key + salt) * 2654435769 & 0xffffffff) ^ key
        return mixed * len(salts) >> 32

    return index(salts[index(0)])


def palette(image, machine, arch, source, portions):
    def array(key):
        body = source.split('const ' + key + ':')[1].split(' = [')[1].split('];')[0]
        return bytes(map(int, re.findall(r'\d+', body)))

    names = re.findall(r'^    "(\w+)",', source, re.M)
    salts, rgba = array('SALTS'), array('COLORS')
    require(len(names) == len(salts) == 142 and len(rgba) == 568
            and all(lookup(n, salts) == i for i, n in enumerate(names)), 'Changed palette lookup')
    base, _, code = section(image, machine, b'.text')
    address, start, data = section(image, machine)
    offset = strings(data, address, names)
    table = dict(entries=len(names), namesSha256=digest(encode(names)), offset=start+offset)
    require(table == portions['tables']['cssNames'] and portions['portions']['cssNames'] == CSS,
            'Changed palette terms or table')
    pe, = struct.unpack_from('<I', image, 60)
    pos, count, size = struct.unpack_from('<IIH', image, pe+12)
    require(image[pe+24+size:pe+32+size] == b'.text\0\0\0', 'Unexpected code section order')
    site = {'x64': 8133876, 'arm64': 7249208}[arch]
    symbols = code_symbols(image, pos, count, 1, len(code))
    entry, caller = max((off, name) for name, off in symbols if off <= site)
    require('_5color5flagsNtB4_5Flags' in caller and caller.endswith('_4core3fmt5Debug3fmt')
            and reference(arch, code, base, site) == address + offset, 'Changed color formatter reference')
    return dict(table=table, terms=CSS, formatter=caller, textOffset=site, entryOffset=entry,
                exactRgbaCopies=image.count(rgba), exactSaltCopies=image.count(salts),
                orderedNameRgbaSha256=digest(encode({n: rgba[i*4:i*4+4].hex() for i, n in enumerate(names)})))


def bound(catalog, confirmed):
    """Compare only flat conjunctions. Keep the separately mapped pxfm input intact."""
    grouped = {}
    for key, row in catalog.items():
        terms = row['source']['terms']
        require(row['source'].get('projectAdditions', 'AGPL-3.0-only') in confirmed, 'Unknown project grant')
        if key == PXFM:
            continue
        if key in SEPARATE:
            require(terms == 'MIT AND ' + SEPARATE[key], 'Changed separate source terms')
            terms = 'MIT'
        require(set(terms.split(' AND ')) <= confirmed, 'Additional editor grant in ' + key)
        grouped.setdefault(terms, []).append(key)
    return grouped


def readback(image, ranges):
    end = 0
    for start, size, sha in sorted(ranges):
        require(end <= start and size > 0 and start+size <= len(image)
                and digest(image[start:start+size]) == sha, 'Invalid or overlapping editor range')
        end = start+size


def anchors(image, spdx):
    host, = [f for f in spdx['files'] if f['fileName'].endswith('/' + EDITOR)]
    spans = []
    terms = {}
    for item in spdx['snippets']:
        if item['snippetFromFile'] != host['SPDXID']:
            continue
        span, = item['ranges']
        start = span['startPointer']['offset'] - 1
        spans.append((start, span['endPointer']['offset'] - start, item['comment'].removeprefix('SHA-256 ')))
        terms[item['name']] = item['licenseConcluded']
    readback(image, spans)
    require(len(spans) == 19 and terms['CRC32_TABLE'] == 'MIT'
            and terms['Unicode 16 category data'] == 'Apache-2.0 AND Unicode-3.0', 'Changed snippet grants')
    return {'Apache-2.0', 'Unicode-3.0', 'MIT'}


def power_words(archives, evidence):
    """Check the three power tables separately from the grant comparison."""
    src = ROOT / GUI / 'pxfm-0.1.30/src/powf_tables.rs'
    raw = checked(src, '355aeb6f6d885a1c241206897c557bf7ce8a4c1bf01ca23ef8ba58c7726a7a29')
    words = {struct.pack('<Q', int(v, 16)) for v in re.findall(rb'0x[0-9a-f]{16}', raw)}
    require(len(words) == 893, 'Unexpected power table constants')
    result = {}
    with archive(checked(evidence, EVIDENCE)) as reports:
        lut = json.loads(reports.read('reports/editor-lut.json'))['targets']
    for arch in ('x64', 'arm64'):
        portable, _ = payload(archives, REVISION, pins(), arch)
        with archive(portable) as package:
            image = package.read('immich-folder-watch-windows-' + arch + '/' + EDITOR)
        require(digest(image) == lut[arch]['links']['original']['imageSha256'], 'Different editor')
        parts = [(p['fileOffset'], p['bytes'], p['sha256']) for p in lut[arch]['pxfmData'].values()]
        readback(image, parts)
        result[arch] = sorted(w.hex() for w in words if any(image.find(w, i, i+n) >= 0 for i, n, _ in parts))
    return result


def target(archives, arch, pins, reports, snippets, source):
    def previous(name):
        return json.loads(reports.read('reports/' + name + '.json'))['targets'][arch]

    portable, inventory = payload(archives, REVISION, pins, arch)
    prefix = 'immich-folder-watch-windows-' + arch + '/'
    with archive(portable) as package:
        image, raw, compiler = (package.read(prefix + k) for k in (EDITOR, NOTICES, receipt(EDITOR)))
    facts = compiler_receipt(compiler, REVISION, arch)
    scope = json.loads(snippets.read('reports/editor.json'))['targets'][arch]
    portions, lut, links = map(previous, ('editor-portions', 'editor-lut', 'editor-links'))
    paired = previous('paired')
    require(digest(image) == scope['imageSha256'] == portions['imageSha256'] == links['imageSha256']
            == lut['links']['original']['imageSha256'] == facts['gnullvm']['replaySha256']
            and digest(raw) == scope['noticesSha256'] == portions['noticesSha256']
            and inventory['msiSha256'] == scope['msiSha256'] == paired['msiSha256'], 'Different editor or MSI')
    with archive(raw) as z:
        catalog = indirect(facts, links['codeEvidence']['directContributors']['cargo'],
                           previous('review')['sourceDecisions'], json.loads(z.read('manifest.json')), z)
        require(catalog == scope['indirect'] and catalog[PXFM]['linkSha256'] == lut['pxfmSha256'],
                'Changed indirect inputs')
        w3c, = portions['hasExtractedLicensingInfos']
        require(w3c['licenseId'] == 'LicenseRef-W3C-2023' and w3c['extractedText'].strip().encode()
                in z.read('repository/rust/audit/notices/data-supplement.md'), 'Different W3C terms')
    confirmed = anchors(image, json.loads(snippets.read('spdx/' + arch + '.spdx.json')))
    colors = palette(image, facts['target'], arch, source, portions)
    require(scope['cursor']['terms'] == 'MIT AND W3C-20150513'
            and paired['combinedPrograms'] == 'AGPL-3.0-only', 'Different cursor or program grant')
    confirmed.update(('W3C-20150513', 'LicenseRef-W3C-2023', 'AGPL-3.0-only'))
    parts = [(p['fileOffset'], p['bytes'], p['sha256']) for p in lut['pxfmData'].values()]
    readback(image, parts)
    return dict(msiSha256=inventory['msiSha256'], imageSha256=digest(image), noticesSha256=digest(raw),
                licenseConcluded=UNKNOWN, palette=colors, confirmedForComparison=sorted(confirmed),
                coveredInputs=bound(catalog, confirmed), indirectSha256=digest(encode(catalog)),
                mappedPxfm=dict(objects=len(parts), bytes=sum(p[1] for p in parts), input=catalog[PXFM]))


def pins():
    manifest = ROOT / 'docs/rust/candidate-6860e960.sha256'
    return {k: v for v, k in (line.split() for line in manifest.read_text().splitlines())}


def review(archives, evidence, snippets):
    src = ROOT / GUI / 'color-0.3.3/src'
    files = {k: checked(src / (k + '.rs'), sha) for k, sha in COLOR.items()}
    with archive(checked(evidence, EVIDENCE)) as reports, archive(checked(snippets, SNIPPETS)) as old:
        targets = {a: target(archives, a, pins(), reports, old, files['x11_colors'].decode()) for a in ('x64', 'arm64')}
    return dict(revision=REVISION, targets=targets, distributionApproved=False, separateSourceTerms=SEPARATE,
                colorSources=COLOR, evidenceSha256=EVIDENCE, snippetsSha256=SNIPPETS)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archives', 'evidence', 'snippets'):
        parser.add_argument(name, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
