"""Reconcile the pinned 6860e960 copying decisions with installed SPDX ranges."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from installer_terms import checksum, partition
from license_review import EDITOR, NOTICES, PROJECT, UNKNOWN, WORKER, archive, checked, digest, encode, require
from msi_snippets import BUNDLES, HB, matching, snippet, stored_offset, verify_ranges
from paired_rights import CURRENT
from rebuild_imports import ROOT

PRIOR = 'bf05d911a4e44f66cb148aa2ba2f37810605187529cd63740cfc1558a7541c0b'
REPORTS = {
    'editor': 'c15d46d43565fbb97ca3c419c114abd10c69004ba4fabe8bef23abf01f085487',
    'notice': 'ba306da7b207e56123f57ed112063ec00f411db003fbc91cb70dfbcfe2d77891',
    'worker': 'd9509a39e18e65f500c0eb8dcecde62ecc8de27e612848a001d026d8c2acbfc5',
    'operator': '31fc2ac0f90b3338b532c8edf7e9add004760a089a96fc91be285187c9dd6c0e',
}
SUN = 'LicenseRef-Sun-2004'
WEB = 'LicenseRef-webpki-plural'
UNTRUSTED = 'LicenseRef-untrusted-0.9.0'
# Only for the exact excerpt inventory authenticated below. These are copying
# decisions for accompanying source material, never grants for cited software.
CHOICES = {
    'MIT': 'MIT', 'shared-MIT': 'MIT', 'Apache-2.0': 'Apache-2.0', 'Zlib': 'Zlib',
    'BSD-3-Clause': 'BSD-3-Clause', 'Unicode-3.0': 'Unicode-3.0', 'ISC': 'ISC',
    'ISC-ChaCha': 'ISC', 'ring-ISC': 'ISC', 'ring-Apache-2.0': 'Apache-2.0', 'ring-MIT': 'MIT',
    'SQLite-blessing': 'blessing', 'SQLite-amalgamation': 'blessing',
    'SunPro': 'SunPro', SUN: SUN, 'Schultz-BSD-2-Clause': 'BSD-2-Clause',
    'DPI-guide': 'Apache-2.0', 'DPI-libm': 'MIT', 'Adobe-BSD': 'BSD-3-Clause',
    'Chromium-BSD': 'BSD-3-Clause', 'Vyukov-BSD': 'BSD-2-Clause',
    'Covenant-attribution': 'CC-BY-4.0', 'conduct-credit': 'CC-BY-3.0 AND CC-BY-4.0',
    'rustc-hash-credit': 'MIT', 'untrusted-credit': UNTRUSTED, 'webpki-credit': WEB,
    'test-dedication': 'MIT', 'encoding-documentation': 'MIT',
    'pxfm-CORE-MATH-credit': 'MIT AND BSD-3-Clause',
    'pxfm-change-notice': 'BSD-3-Clause AND ' + PROJECT, 'vello-change-notice': PROJECT,
}
GENERATOR = 'source-notices/1956ae6c48940a9495b45f885bde89d7c985e2a0534f7d3512a3f7a60678e536.txt'
OWNERS = ['unicode-properties v0.1.5', 'unicode-segmentation v1.13.3', 'unicode-width v0.2.3']
FACT = 'factual label'
HOLD = {
    'pxfm-credits': 'Composite including LLVM legacy terms. Keep all embedded notices and change credits.',
    'IJG': 'Keep the translation credit and IJG conditions with the complete IJG readme.',
    'neon2-credit': 'Preserve the ring credit. The public domain statement concerns the named input.',
    'Noto-credit': 'String from font metadata. Keep the Noto credit without inferring an OFL font copy.',
}


def harfbuzz(passage, credits):
    # hb-ot-shaper-indic.cc at a0fc0996, lines 1294-1299 and 1303.
    text = b'\n'.join(line for raw in passage.splitlines() if (line := raw.strip().removeprefix(b'//').strip()))
    grant = b'\n'.join(credits.splitlines()[171:188])
    require(digest(text) == '4cc4d7e906e2cf35d0470d5b9c87c5280a1ccb1162f1655aa5bf6c010b18666a'
            and digest(grant) == '6cbdc9450eb14872002d0e344dc90d1503486b66d0b675b19bd7d7ba2fdfbf5e'
            and 'Copyright © 2011,2012  Google, Inc.'.encode() in credits.splitlines(),
            'Changed shaping commentary or HarfBuzz permission')


def generator_credits(row, files):
    require(row['treatment'] == 'Unicode-3.0' and row['packages'] == OWNERS, 'Changed generator owners')
    grants = ['crates/' + owner.replace(' v', '-') + '/LICENSE-MIT' for owner in OWNERS]
    require(all(digest(files[n]) == '7b63ecd5f1902af1b63729947373683c32745c16a10e8e6292e2e2dcd7e90ae0'
                for n in grants), 'Changed generator license')
    return ' The generator comment contains no Unicode table. Keep ' + ', '.join(grants) + '.'


def selection(row, data):
    kind = row['treatment']
    if kind in CHOICES:
        return CHOICES[kind]
    if kind in HOLD:
        return UNKNOWN
    if kind == 'identifier':
        require(data.strip() in (b'Copyright,', b'"COPYRIGHT",'), 'Not a bare identifier')
        return FACT
    if kind == 'source-path':
        require(len(data.splitlines()) == 1 and data.startswith((b'/* origin: ', b'// origin: ')),
                'Not an origin comment')
        if b'Ported to generic Rust algorithm in 2025, TG.' in data:
            return 'MIT'
        require(data.rstrip(b' */\n').endswith(b'.c'), 'Unknown path')
        return FACT
    if kind == 'plural-disclaimer':
        grants = {'rustls-webpki v0.103.17': WEB, 'untrusted v0.9.0': UNTRUSTED}
        return ' AND '.join(grants[p] for p in row['packages'])
    if kind == 'W3C-20150513':
        require(b'BEGINNING OF W3C' not in data, 'Template cannot take the source grant')
        return 'MIT' if row['packages'] == ['cursor-icon v1.2.0'] else 'Apache-2.0'
    if kind == 'encoding-notices':
        return 'BSD-3-Clause' if b'Copyright \xc2\xa9 WHATWG' in data else 'MIT'
    if kind == 'HarfRust-attributions':
        if b'emoji-data.txt' in data:
            return 'MIT AND Unicode-3.0'
        if b'reph' in data:
            return 'MIT AND ' + HB
        return 'MIT'
    if kind == 'vello-credits':
        if data.startswith(b'## Attribution added'):
            return 'MIT AND ' + PROJECT
        if data.strip().startswith((b'Copyright (c) 2018 Raph', b'Copyright (c) 2020 Raph', b'#',
                                    b'Permission is hereby', b'The above copyright', b'THE SOFTWARE IS PROVIDED')):
            return 'MIT'
        return 'BSD-3-Clause'
    if kind == 'vello-source-credit':
        if b'Copied from <https://github.com/linebender/tiny-skia/' in data:
            return 'BSD-3-Clause AND MIT'
        return 'BSD-3-Clause' if data.startswith(b'THIS SOFTWARE') else 'MIT'
    raise ValueError('Unreviewed source treatment ' + kind)


def link_program(document, portable, row, image, root):
    records = portable['packages']
    app, = [r for r in records if r['name'] == image and r['primaryPackagePurpose'] == 'APPLICATION']
    source, = [r for r in records if r['name'] == root and r['primaryPackagePurpose'] == 'SOURCE']
    origins = [r['relatedSpdxElement'] for r in portable['relationships']
               if r['spdxElementId'] == app['SPDXID'] and r['relationshipType'] == 'GENERATED_FROM']
    require(origins == [source['SPDXID']] and source['licenseConcluded'] == app['licenseDeclared'] == PROJECT
            and app['licenseConcluded'] == row['licenseConcluded'] == UNKNOWN
            and checksum(app, 'SHA256') == checksum(row, 'SHA256'), 'Unverified portable application')
    document['relationships'].append(dict(
        spdxElementId=row['SPDXID'], relationshipType='COPY_OF',
        relatedSpdxElement='DocumentRef-Portable:' + app['SPDXID'],
        comment='Identical executable. The portable GENERATED_FROM identifies the AGPL-3.0-only source '
                + root + '. Preserve independent component and data conditions.'))


def split_rfc(data, passages, base):
    """Retain the surrounding project documentation separately from verbatim RFC passages."""
    lines = data.splitlines(keepends=True)
    pos = 0
    for part in sorted(passages, key=lambda x: x['first']):
        start = sum(map(len, lines[:part['first']-1]))
        end = sum(map(len, lines[:part['last']]))
        require(pos <= start < end and digest(data[start:end]) == part['sha256'], 'Different RFC excerpt')
        if pos < start:
            yield pos, data[pos:start], base
        yield start, data[start:end], part['selection']
        pos = end
    if pos < len(data):
        yield pos, data[pos:], base


def notices(document, host, raw, files, offsets, delta, composition):
    entries = delta['excerpts']
    require(set(entries) == {n for n in files if n.startswith('source-notices/')}, 'Incomplete source inventory')
    old = {s['name'] for s in document['snippets'] if s['name'].startswith('source-notices/')}
    require(old == {n for n, r in entries.items() if r['treatment'] == 'MIT-primary'}, 'Different prior coverage')
    refs = document['hasExtractedLicensingInfos']
    refs.extend(r for r in composition['extractedReferences'] if r['licenseId'].startswith('LicenseRef-RFC'))
    sun = next(files[n] for n, r in entries.items() if r['treatment'] == SUN)
    refs.append(dict(licenseId=SUN, extractedText=sun.decode(), comment='Keep each original Sun header intact.'))
    require(len({r['licenseId'] for r in refs}) == len(refs), 'Duplicate license reference')
    items = document['snippets']
    before = len(items)
    pending = {}
    counts = Counter()

    def add(name, offset, data, grant, basis):
        items.append(snippet(host, raw, name, offsets[name]+offset, len(data), digest(data), grant, basis))

    for name, grant in composition['selectedMembers'].items():
        add(name, 0, files[name], grant, 'Selected for the accompanying member in composition.json. '
            'Keep the original notices, unselected offers and third-party credits intact.')
    for name, row in entries.items():
        data = files[name]
        require(name == 'source-notices/' + digest(data) + '.txt' and row['packages']
                and all(files.get(n) for n in row['credits']), 'Missing excerpt or credit')
        if name in old:
            continue
        kind = row['treatment']
        basis = ('Accompanying excerpt from ' + ', '.join(row['packages']) + '. See delta.json under ' + kind
                 + '. Preserve all linked credits. Cited works and code outside this excerpt retain separate terms.')
        if kind == 'W3C-20150513' and b'BEGINNING OF W3C' in data:
            items.append(snippet(host, raw, name, offsets[name], len(data), digest(data), UNKNOWN,
                                 'Keep the short and full notices with the keyboard and cursor material. '
                                 'No independent grant for the notice wording.', kind))
            counts['detectedOnly'] += 1
            continue
        if kind == 'HarfRust-attributions' and b'reph' in data:
            harfbuzz(data, files['repository/rust/audit/notices/data-17.md'])
            basis += ' HarfBuzz hb-ot-shaper-indic.cc at a0fc0996, lines 1294-1299 and 1303. Keep the Google notice.'
        elif kind == 'test-dedication':
            basis += ' CC0 designates the code below this comment.'
        elif kind == 'pxfm-CORE-MATH-credit':
            basis += ' Preserve Sibidanov’s log1p.c MIT credit and the pxfm BSD terms for the adaptation.'
        elif kind == 'W3C-20150513':
            basis += ' The cited variants and specification material retain W3C-20150513.'
        if name == GENERATOR:
            add(name, 0, data, 'MIT', basis + generator_credits(row, files))
        elif kind.startswith('RFC'):
            parts = [p for p in composition['rfcPassages'] if p['path'] == name]
            require(len(parts) == (1 if kind == 'RFC6125-parenthetical' else 2), 'Missing quotation')
            for pos, part, choice in split_rfc(data, parts, WEB if len(parts) == 1 else 'MIT'):
                add(name, pos, part, choice, basis + ' Keep RFC prose verbatim with IETF and RFC attribution.')
        else:
            choice = selection(row, data)
            if choice in (FACT, UNKNOWN):
                reason = ('Keep verbatim. No grant inferred for the named implementation.' if choice == FACT
                          else HOLD[kind])
                pending[name] = dict(row, status=choice, reason=reason, offset=offsets[name], length=len(data))
                counts[choice] += 1
                continue
            add(name, 0, data, choice, basis)
        counts['newlyConcluded'] += 1
    generator, = [s for s in items if s['name'] == GENERATOR]
    require(generator['licenseConcluded'] == 'MIT', 'Wrong shared comment grant')
    verify_ranges(items)
    return dict(excerpts=len(entries), previouslyConcluded=len(old), dispositions=dict(counts),
                additionalMembers=len(composition['selectedMembers']), additionalSnippets=len(items)-before,
                additionalBytes=sum(s['ranges'][0]['endPointer']['offset'] - s['ranges'][0]['startPointer']['offset']
                                    + 1 for s in items[before:]), withoutSnippet=pending)


def review(transfer, arch, pins, reports, prior):
    portable, facts = payload(transfer/'IFW-6860e960-private-qa.zip', CURRENT, pins, arch)
    document = json.loads(prior)
    rows, _ = partition(document, facts['installed'], facts['installerAction']['sha256'])
    package, = document['packages']
    require(checksum(package, 'SHA256') == facts['msiSha256'] and package['licenseConcluded'] == UNKNOWN,
            'Different MSI inventory')
    targets = {}
    for name, report in reports.items():
        require(report['revision'] == CURRENT and report['distributionApproved'] is False, 'Different scope')
        targets[name] = report['targets'][arch]
        matching(targets[name], facts)
    with archive(portable) as z:
        raw = z.read(f'immich-folder-watch-windows-{arch}/' + NOTICES)
    with archive(raw) as z:
        files = {name: z.read(name) for name in z.namelist()}
        offsets = {name: stored_offset(raw, z.getinfo(name), data) for name, data in files.items()}
    portable_doc = json.loads(files['portable.spdx.json'])
    reference, = document['externalDocumentRefs']
    require(reference == dict(externalDocumentId='DocumentRef-Portable',
                              spdxDocument=portable_doc['documentNamespace'],
                              checksum=dict(algorithm='SHA256', checksumValue=digest(files['portable.spdx.json']))),
            'Wrong portable document')
    for image, root in [(EDITOR, 'immich-folder-watch-desktop'), (WORKER, 'immich-folder-watch')]:
        link_program(document, portable_doc, rows[image], image, root)
    result = notices(document, rows[NOTICES]['SPDXID'], raw, files, offsets, targets['delta'], targets['composition'])
    result.update(msiSha256=facts['msiSha256'], noticesSha256=digest(raw))
    rows[EDITOR]['licenseComments'] += (' The palette adds no uncovered identifier. Preserve the full pxfm '
                                       'donor notices while the scope of transformed material remains unresolved.')
    rows[WORKER]['licenseComments'] = (
        'AGPL-3.0-only for the combined program. Preserve the independent code and data grants. '
        f"{targets['worker']['unresolvedRetention']} residual inputs add no distinct license identifiers. "
        'See worker.json for scope and exclusions. No complete binary expression.'
        + (' Keep the Crypto++ dedication with the ARM64 chacha20 notices.' if arch == 'arm64' else ''))
    rows[NOTICES]['licenseComments'] += (' See scope.json for factual labels and unresolved excerpts. '
                                        'Preserve the complete credits with their works.')
    package['licenseComments'] += (' The two COPY_OF links trace the combined programs. The independent '
                                   'notice collection and payload conditions remain separate from the '
                                   'installer grant. Operator entitlements are outside the SPDX conclusion.')
    document['name'] += '-obligations'
    document['creationInfo'] = dict(created='2026-12-20T18:47:03Z', creators=['Tool: IFW-MSI-obligations-1.0'],
                                    comment=f"Private analysis of {digest(prior)} using reports {digest(encode(REPORTS))}.")
    document['documentNamespace'] += '-obligations-' + digest(encode(document))
    return encode(document), result


def generate(transfer, reports):
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    records = {k: json.loads(checked(reports / (k+'.json'), sha)) for k, sha in REPORTS.items()}
    with archive(checked(transfer/'IFW-6860e960-msi-review.zip', BUNDLES['review'])) as z:
        for name in ('delta', 'composition'):
            records[name] = json.loads(z.read('reports/' + name + '.json'))
    docs, targets = {}, {}
    with archive(checked(transfer/'IFW-6860e960-msi-snippets.zip', PRIOR)) as z:
        for arch in ('x64', 'arm64'):
            docs[arch], targets[arch] = review(transfer, arch, pins, records, z.read('spdx/'+arch+'.spdx.json'))
    return docs, encode(dict(revision=CURRENT, distributionApproved=False, targets=targets))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('transfer', 'reports', 'destination'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    outputs, scope = generate(args.transfer, args.reports)
    args.destination.mkdir()
    for arch, data in outputs.items():
        (args.destination / (arch + '.spdx.json')).write_bytes(data)
    (args.destination / 'scope.json').write_bytes(scope)
