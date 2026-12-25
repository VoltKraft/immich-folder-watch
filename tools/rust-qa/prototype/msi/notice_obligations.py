"""Check which permissions and supporting notices accompany each mixed credit in 6860e960."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import AUDIT, NOTICES, PROJECT, UNKNOWN, archive, checked, classify, digest, encode, payload, require
from paired_rights import CURRENT
from rebuild_imports import ROOT

REVIEW = '29dfaa662adb3ba0436deee540d33e67710ca935a47a180e4092cb855f1a5277'
CHROMIUM = AUDIT + 'accesskit-Chromium-BSD'
FTL = AUDIT + 'skrifa-0.44.0-FreeType-FTL.TXT'
UNICODE = 'repository/tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt'
FINAGLE = AUDIT + 'tower-0.5.3-finagle-'
COMPANIONS = {
    CHROMIUM: '845022e0c1db1abb41a6ba4cd3c4b674ec290f3359d9d3c78ae558d4c0ed9308',
    FTL: '08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1',
    UNICODE: 'e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96',
    FINAGLE + 'LICENSE': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    FINAGLE + 'NOTICE': '834671219aab8f95be5f5dfd6db3891a6b256c133c68bd065c417e1f358d4086',
    AUDIT + 'mingw-w64-DISCLAIMER.PD': '87f33608570312a0f2a9745edcb2527275df813b13982e8c3b3f893d88a4141a',
    AUDIT + 'mingw-w64-DISCLAIMER': '039ed6b4f31bb7fb97e733170b58cc435335352e4745734fcfd113877fdaf340',
    AUDIT + 'mingw-w64-COPYING': '99a69660981156c21336fdb5661f89341b013c94e4bf9e1c7467b4745718397f',
    AUDIT + 'mingw-w64-COPYING.MinGW-w64-runtime.txt': '1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f',
}

# Source headers, author lists and license choices. Line numbers identify full terms
# in the same file. Cross-file references use the archive path or (stem, first).
APACHE = ('data-resolution', 92)
LINKS = {
    'data-resolution': {76: 92},
    'native-supplement': {43: 15, 104: APACHE, 230: APACHE},
    'portable-source-credits': {71: 85, 78: 85, 126: 140, 371: UNICODE, 482: 140, 542: 140,
                                617: 642, 627: 642, 766: 746},
    'ports-17': {19: 59, 30: 59, 189: 194},
    'native-followup': {117: 135, 173: 177},
    'ports-followup': {90: 101, 164: CHROMIUM, 182: 188, 250: 256, 289: APACHE},
    'ports-supplement': {231: 238, 327: APACHE},
    'data-supplement': {274: 288},
    'data-followup': {721: 558, 868: 558, 934: 558, 1407: 1438,
                      **dict.fromkeys((1138, 1151, 1164, 1177, 1223, 1236, 1249, 1394, 1420), FTL)},
}
# These are grounds for retaining the actual passages in context, never a choice
# of SPDX identifier for independent reuse of a license template.
GROUNDS = {
    'project': [PROJECT],
    'publisherTextPermission': ['CC BY 4.0 legal code', 'CC0-1.0 legal code', 'Reconstructed ISC'],
    'documentPermission': ['WHATWG HTML 2009', 'W3C 2015', 'W3C 2023', 'Pomax attribution and source location'],
    'attributedExcerpt': ['RFC 6125 unchanged excerpt'],
    'requiredReadme': ['IJG README'],
    'originalFiles': ['FTL', 'FTL with Adobe patent terms'],
    'associatedDocumentation': [
        'MIT', 'MIT including next paragraph', 'CORE-MATH MIT variants', 'HarfBuzz Old MIT',
        'ICU including supporting documentation', 'XCB promotion restriction', 'XCB Triplett, Oracle and Packard',
        'Packard credit and advertising restriction', 'Lucent supporting documentation and advertising',
        'NCSA with third-party index', 'Unicode-3.0', 'BSL-1.0'],
    'composite': ['Schultz, Sun and complete libm terms', 'Marshall and Lucent notices',
                  'Apache-2.0 WITH LLVM-exception and historical NCSA'],
    'dedicationOrUnconditionalGrant': ['0BSD', 'Bernstein dedication', 'Dedication and 0BSD',
                                       'Individual file dedication', 'Lemire dedication', 'Hamburg dedication',
                                       'Compilation copyright and individual file dedication',
                                       'Runtime dedications and disclaimers', 'Unlicense'],
    'accompanyingTerms': ['Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'ISC',
                          'Fossil header and two-clause grant with views disclaimer', 'TLP 4 BSD-3-Clause for ABNF',
                          'Private Octopus file grant', 'Sun 2004', 'SunPro', 'Zlib',
                          'libpng-2.0', 'webpki plural ISC variant'],
}


def assess(files, companions, previous):
    require({k: digest(raw) for k, raw in companions.items()} == COMPANIONS, 'Changed companion')
    records, blocks = classify({path.removeprefix(AUDIT): raw for path, raw in files.items()})
    require(records == previous, 'Different mixed review')
    require(blocks['samples-8', 248] == companions[FTL] != blocks['samples-8', 422]
            == blocks['data-followup', 1438] and blocks[APACHE] == companions[FINAGLE + 'LICENSE']
            and blocks['data-17', 354] == companions[UNICODE], 'Wrong full text')
    keyed = {}
    for path, doc in records.items():
        stem = Path(path).name.removesuffix('-credits.txt').removesuffix('.md')
        for row in doc['parts']:
            keyed[stem, row['first']] = row
    roles = Counter()
    for (stem, first), row in keyed.items():
        link = LINKS.get(stem, {}).get(first)
        if link:
            target = (stem, link) if isinstance(link, int) else link
            if isinstance(target, str):
                term = {FTL: 'FTL', CHROMIUM: 'BSD-3-Clause', UNICODE: 'Unicode-3.0'}[target]
                row['fullText'] = dict(path=target, sha256=digest(companions[target]))
            else:
                name, line = target
                require(target in keyed and line not in LINKS.get(name, {}), 'Unresolved or chained reference')
                term = keyed[target]['retain']
                row['fullText'] = dict(path=AUDIT + name + '.md', first=line, sha256=keyed[target]['sha256'])
            expected = {'Apache-2.0 author list': 'Apache-2.0', 'W3C source short notice': 'W3C 2015',
                        'XCB shared grant at 558': 'XCB promotion restriction'}
            require(term == expected.get(row['retain'], row['retain']), 'Unrelated permission')
            role = 'creditWithSeparateTerms'
        else:
            choices = [key for key, terms in GROUNDS.items() if row['retain'] in terms]
            require(len(choices) == 1, 'No unique permission basis')
            role = choices[0]
        row['basis'] = role
        roles[role] += 1
        if role == 'associatedDocumentation':
            text = b' '.join(blocks[stem, first].lower().replace(b'*', b' ').split())
            require(b'documentation' in text and b'permission' in text, 'Missing documentation grant')
            if b'next paragraph' in text:
                row['includeNextParagraph'] = True
    require(roles['creditWithSeparateTerms'] == sum(map(len, LINKS.values()))
            and sum(bool(r.get('includeNextParagraph')) for r in keyed.values()) == 4, 'Incomplete review')
    return dict(documents=records, counts=roles, companions=COMPANIONS)


def review(archives, evidence):
    with archive(checked(evidence, REVIEW)) as z:
        old = json.loads(z.read('reports/archive-rights.json'))
    require(old['revision'] == CURRENT and old['distributionApproved'] is False, 'Different evidence')
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    targets = {}
    result = None
    for arch in ('x64', 'arm64'):
        portable, inventory = payload(archives, CURRENT, pins, arch)
        with archive(portable) as package:
            raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
        targets[arch] = dict(msiSha256=inventory['msiSha256'], noticesSha256=digest(raw), licenseConcluded=UNKNOWN)
        require(targets[arch] == old['targets'][arch], 'Changed target')
        with archive(raw) as z:
            names = z.namelist()
            require(len(names) == len(set(names)) and not any('wallace' in n.lower() for n in names),
                    'Duplicate or unexpected article name')
            files = {path: z.read(path) for path in old['documents']}
            companions = {path: z.read(path) for path in COMPANIONS}
            manifest = json.loads(z.read('manifest.json'))
            require(manifest['revision'] == CURRENT and all(manifest['notices'][k] == digest(data)
                    for k, data in {**files, **companions}.items()), 'Different manifest')
        observed = assess(files, companions, old['documents'])
        require(result is None or observed == result, 'Different mixed decisions')
        result = observed
    return dict(**result, targets=targets, revision=CURRENT, reviewSha256=REVIEW, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('evidence', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
