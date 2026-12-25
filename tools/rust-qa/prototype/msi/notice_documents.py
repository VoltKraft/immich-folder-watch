"""Copying evidence for the authenticated notice members. Separate legal texts from their subjects."""
from collections import defaultdict
import re

from license_review import PROJECT, digest, require

RING = 'crates/ring-0.17.14/LICENSE'
RING_ARCHIVE = 'a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7'
RING_INDEX = 'b3d734001a94efff3579978d953391aa7115f877657d25eb54037a43875d078a'
ISC_BODY = 'b5ae9dd7ed223a4abad7b534db90a1b14e2758916cd21fb01e4c690d8104503e'
ISC_PERMISSION = ('Permission to use, copy, modify, and/or distribute this License text '
                  'for any purpose with or without fee is hereby granted.')
CC0 = 'a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499'
CC_BY = '9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411'
OFL_BODY = '0339f4642e8741dea4841c236d258f360ffbe6e2cd3d032fbd0c10d1de8f58d1'
UNICODE = 'e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96'
BOOST = 'c9bff75738922193e67fa726fa225535870d2aa1059f91452c411736284ad566'
UNLICENSE = 'b5065838cbac452dfc855ba6e6e031481ad2c68406f70d21ead9321374653e6c'
AUDIT = 'repository/rust/audit/notices/'
CFG = 'crates/cfg_aliases-0.2.2/NOTICES.md'
GRANIT = 'crates/granit-parser-2.2.0/LICENSE'


def related(files, packages, owner, primary, selection, companions):
    """A cross-reference counts only if it is in the same owner's list and has the recorded bytes."""
    paths = [primary, *companions]
    row = packages[owner]
    require(row['reviewedTopLevelLicense'] == selection and set(paths) <= set(row['notices'])
            and all(path in files for path in paths), 'Missing context for ' + primary)
    return dict(package=owner, path=primary, selection=selection,
                retain={path: digest(files[path]) for path in paths})


def indexes(files, packages):
    """Keep ring under both package terms and Granit's notices under the inherited notice condition."""
    ring = packages['ring v0.17.14']
    require(ring['archiveSha256'] == RING_ARCHIVE and digest(files[RING]) == RING_INDEX
            and ring['licenseDeclared'] == 'Apache-2.0 AND ISC', 'Different ring index or declaration')
    names = re.findall(r'(?:src/polyfill/once_cell/)?LICENSE-[\w-]+', files[RING].decode())
    require(len(set(names)) == len(names) == 4, 'Incomplete ring references')
    rows = related(files, packages, 'ring v0.17.14', RING, ring['licenseDeclared'],
                   [RING.removesuffix('LICENSE') + name for name in names])
    granit = files[GRANIT]
    inherited = re.findall(r'\((\.licenses/[^)]+)\)', granit.decode())
    require(len(set(inherited)) == len(inherited) == 4 and b'must include all inherited and new' in granit,
            'Missing Granit redistribution terms')
    parser = related(files, packages, 'granit-parser v2.2.0', GRANIT, 'MIT',
                     [GRANIT.removesuffix('LICENSE') + name for name in inherited])
    return dict(ring=rows, granit=parser)


def authored(files, packages):
    """Select the package grant for original attribution prose and preserve any embedded third-party notice."""
    return [
        related(files, packages, 'winit v0.30.13', 'crates/winit-0.30.13/docs/res/ATTRIBUTION.md',
                'Apache-2.0', ['crates/winit-0.30.13/LICENSE']),
        related(files, packages, 'linebender_resource_handle v0.1.1',
                'crates/linebender_resource_handle-0.1.1/AUTHORS', 'MIT',
                ['crates/linebender_resource_handle-0.1.1/LICENSE-MIT']),
        related(files, packages, 'cfg_aliases v0.2.2', CFG, 'MIT',
                ['crates/cfg_aliases-0.2.2/LICENSE', AUDIT + 'cfg_aliases-0.2.2-Tectonic-header'])]


def legal_codes(files):
    """Compare the two CC legal codes, including the surrounding CC notices."""
    rows = {}
    for member, first, last, expected in [('data-17.md', 17, 137, CC0), ('data-resolution.md', 530, 924, CC_BY)]:
        path = AUDIT + member
        data = b''.join(files[path].splitlines(keepends=True)[first-1:last])
        control = data
        if expected == CC_BY:
            control = data.replace(b'\twiki.creativecommons.org/', b'    wiki.creativecommons.org/').replace(
                b'More_considerations', b'More considerations') + b'\n'
        require(digest(control) == expected, 'Changed Creative Commons legal code')
        rows[path] = dict(first=first, last=last, sha256=digest(data), publisherSha256=expected, selection='CC0-1.0')
    return rows


def font_notices(files, fonts):
    """The OFL copies must be accompanied by each font's own copyright including the separate CJK record."""
    result = defaultdict(dict)
    for name, row in fonts.items():
        path = row['notice']
        text = ' '.join(files[path].decode().split())
        start = text.index('SIL OPEN FONT LICENSE')
        require(row['license'] == 'OFL-1.1' and row['copyright'] and digest(text[start:].encode()) == OFL_BODY,
                'Incomplete OFL or font credit')
        result[path][name] = row['copyright']
    require(len(result) == 2 and len(fonts) == 5, 'Different font coverage')
    return result


def partitions(files, division):
    """Record all bytes of the composite documents, with one-based inclusive line numbers."""
    splits = {
        RING: {1: 'new code', 4: 'BoringSSL', 8: 'once_cell'},
        RING + '-BoringSSL': {1: 'Apache-2.0', 205: 'Apache-2.0 support note', 212: 'Go BSD-3-Clause',
                              241: 'Apache-2.0 build note', 246: 'Chromium BSD-3-Clause'},
        GRANIT: {1: 'Chen Yuheng', 7: 'Ethiraric', 11: 'Bourumir Wyngs', 15: 'notice requirement'},
        CFG: {1: 'macro attribution', 7: 'Tectonic MIT'},
        'crates/atomic-waker-1.1.2/LICENSE-THIRD-PARTY': {1: 'Apache-2.0 header', 18: 'MIT'},
        'crates/type-map-0.5.1/LICENSE-MIT': {1: 'Jacob Brown MIT', 29: 'MIT', 55: 'Actix MIT'},
        'crates/type-map-0.5.1/LICENSE-APACHE': {1: 'Apache-2.0', 205: 'Actix Apache-2.0'},
        'crates/libm-0.2.16/LICENSE.txt': {1: 'MIT', 23: 'contributor terms', 27: 'Apache-2.0',
                                         228: 'musl and CORE-MATH credits', 257: 'source credits'},
        'crates/dpi-0.1.2/LICENSE-LIBM-MIT': {1: 'MIT', 23: 'musl and CORE-MATH credits'},
    }
    require(digest(files[RING + '-BoringSSL']) == '005fc765ddc5115da796cca915baa9557abae13ff35e0a47c47affc56f6c414d'
            and digest(b''.join(files[RING + '-BoringSSL'].splitlines(keepends=True)[204:]))
            == '24af105a52e00062ebe8b3c616f9e6c6720ccbf2c17fabfc689a9ee47638ad66',
            'Different BoringSSL notice or support appendix')
    llvm = {1: 'Apache-2.0', 208: 'LLVM exceptions', 224: 'third-party terms by source'}
    splits[AUDIT + 'llvm-23.1.8-clang-LICENSE.TXT'] = {**llvm, 236: 'legacy NCSA'}
    splits[AUDIT + 'llvm-23.1.8-libunwind-LICENSE.TXT'] = {
        **llvm, 236: 'legacy choice', 247: 'legacy NCSA', 291: 'legacy MIT'}
    splits[AUDIT + 'mingw-w64-COPYING.MinGW-w64-runtime.txt'] = {
        1: 'MinGW runtime', 11: 'ZPL-2.1', 53: 'Miller getopt', 77: 'NetBSD getopt',
        105: 'Lucent gdtoa', 135: 'Gay 2005', 160: 'Gay 2004', 187: 'SunSoft', 200: 'SunPro',
        209: 'Cephes commentary only', 222: 'musl MIT', 247: 'Wine LGPL-2.1-or-later'}
    require(digest(files[AUDIT + 'mingw-w64-COPYING.MinGW-w64-runtime.txt'])
            == '1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f', 'Changed MinGW runtime file')
    if division:
        splits[division] = {1: 'project note', 8: 'specialized-div-rem Apache-2.0',
                            25: '2013 source BSD-2-Clause', 54: '2014 article BSD-2-Clause'}
    result = {}
    for path, spans in splits.items():
        lines = files[path].splitlines(keepends=True)
        require(len(lines) >= max(spans), 'Incomplete composite document')
        ends = list(spans)[1:] + [len(lines)+1]
        result[path] = [dict(first=n, last=end-1, subject=spans[n], sha256=digest(b''.join(lines[n-1:end-1])))
                        for n, end in zip(spans, ends)]
    require(result['crates/libm-0.2.16/LICENSE.txt'][3]['sha256']
            == result['crates/dpi-0.1.2/LICENSE-LIBM-MIT'][1]['sha256'], 'Different libm credits')
    return result


def isc_template(data):
    """The publisher grants reuse of its own wording, separately from the grant on software."""
    text = ' '.join(data.decode().split())
    body = text[text.index('Permission to use, copy'):]
    require(body.count(' THE AUTHOR ') == 2 and digest(body.replace(' THE AUTHOR ', ' ISC ').encode()) == ISC_BODY,
            'Changed ISC wording')


def mit_template(data, reference):
    """Match the complete permission and disclaimer with only the four observed variants."""
    body = ' '.join(data.decode().split())
    body = body[body.index('Permission is hereby granted'):]
    variants = {reference: 'MIT', reference[:-1]: 'MIT without final period',
                reference.replace('AUTHORS', 'AUTHOR'): 'MIT singular author',
                reference.replace('permission notice', 'permission notice (including the next paragraph)'):
                    'MIT with explicit following paragraph'}
    require(body in variants, 'Different MIT text')
    return variants[body]


def cargo(files, old, selected, unmatched, apache, composites):
    """Assign one retention group to every whole Cargo document, including the target import pair."""
    mit = ' '.join(files['crates/adler2-2.0.1/LICENSE-MIT'].decode().split())
    groups = defaultdict(list)
    for path, raw in sorted(files.items()):
        if not path.startswith('crates/'):
            continue
        observed = old.get(path, {}).get('observed', [])
        subject = unmatched.get(path, {}).get('subject')
        if path in composites:
            key = 'composite'
        elif path in selected:
            key = 'selected member'
        elif path in apache:
            key = 'Apache-2.0'
        elif observed == ['MIT'] or subject == 'MIT permission' or path.endswith('_gnullvm-0.52.6/license-mit'):
            key = mit_template(raw, mit)
        elif observed == ['ISC']:
            isc_template(raw)
            key = 'ISC'
        elif observed == ['Unicode-3.0']:
            core = b''.join(raw.splitlines(keepends=True)[:39])
            require(digest(re.sub(rb'1991-2023|2020-2024', b'1991-2026', core)) == UNICODE, 'Different Unicode terms')
            key = 'Unicode-3.0 with IBM credit' if len(raw) > len(core) else 'Unicode-3.0'
        elif observed == ['BSL-1.0']:
            require(digest(raw) == BOOST, 'Different Boost terms')
            key = 'BSL-1.0'
        elif subject == 'Unlicense':
            require(digest(raw.replace(b'http://unlicense.org/', b'https://unlicense.org/')) == UNLICENSE,
                    'Different Unlicense text')
            key = subject
        elif subject in {'0BSD', 'Zlib', 'BSD-2-Clause', 'Apache reference'}:
            key = subject
        else:
            require(observed in (['BSD-3-Clause'], ['Zlib'], ['LicenseRef-untrusted-0.9.0'],
                                 ['LicenseRef-webpki-plural']), 'Unreviewed Cargo notice ' + path)
            key, = observed
        groups[key].append(path)
    return groups


def repository_selections(files, packages):
    """Treat the original headers, documentation and associated notices under the respective donor grants."""
    result = {'repository/tools/rust-qa/kit-sources.json': PROJECT,
              AUDIT + 'libc-resolution.md': PROJECT, AUDIT + 'reduced-sources.md': PROJECT}
    ft = AUDIT + 'skrifa-0.44.0-FreeType-'
    unicode_path = 'repository/tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt'
    require(digest(files[unicode_path]) == UNICODE, 'Changed Unicode permission')
    terms = b' '.join(files[ft + 'FTL.TXT'].split())
    require(b'license applies to all files distributed in the original FreeType Project' in terms
            and b'including all source code, binaries and documentation' in terms
            and b'must retain this license file' in terms, 'Missing FreeType document scope')
    for owner, license_id, members, companions in [
            ('skrifa v0.44.0', 'FTL', [ft + part for part in ('LICENSE.TXT', 'ftcalc-header', 'FTL.TXT')],
             [ft + 'GPLv2.TXT']),
            ('cfg_aliases v0.2.2', 'MIT', [AUDIT + 'cfg_aliases-0.2.2-Tectonic-header'], [CFG]),
            ('unicode-bidi v0.3.18', 'MIT', [AUDIT + 'unicode-bidi-' + n for n in ('AUTHORS', 'COPYRIGHT')],
             [AUDIT + 'unicode-bidi-LICENSE-MIT']),
            ('unicode-bidi v0.3.18', 'Unicode-3.0', [AUDIT + 'ucd-readme.txt'], [unicode_path]),
            ('simd-adler32 v0.3.10', 'BSD-3-Clause', [AUDIT + 'simd-adler32-0.3.10-Chromium-header'],
             [AUDIT + 'simd-adler32-0.3.10-Chromium-BSD']),
            ('tower v0.5.3', 'Apache-2.0', [AUDIT + 'tower-0.5.3-finagle-NOTICE'],
             [AUDIT + 'tower-0.5.3-finagle-LICENSE']),
            ('tracing-core v0.1.36', 'MIT', [AUDIT + 'tracing-core-0.1.36-once_cell-credit'],
             [AUDIT + 'tracing-core-0.1.36-once_cell-MIT', 'crates/tracing-core-0.1.36/LICENSE']),
            ('ring v0.17.14', 'Apache-2.0', [AUDIT + 'ring-0.17.14-fiat-AUTHORS'],
             ['crates/ring-0.17.14/third_party/fiat/LICENSE'])]:
        paths = set(members + companions)
        require(paths <= files.keys() and paths <= set(packages[owner]['notices']), 'Detached credit for ' + owner)
        result.update(dict.fromkeys(members, license_id))
    return result


def repository(files, selected, docs, fonts, composites, apache):
    """Account for remaining standalone and combined copies once, keeping the scoped checks separate."""
    mit = ' '.join(files['crates/adler2-2.0.1/LICENSE-MIT'].decode().split())
    groups = defaultdict(list)
    for path, data in sorted(files.items()):
        if not path.startswith('repository/'):
            continue
        name = path.removeprefix(AUDIT)
        if path in selected:
            key = 'selected member'
        elif path in composites:
            key = 'composite'
        elif path in docs['combinedCredits']:
            key = 'collection'
        elif path == docs.get('runtimeCredits', {}).get('path'):
            key = 'Rust credits'
        elif path in fonts:
            key = 'OFL with font credits'
        elif path in apache:
            key = 'Apache-2.0'
        elif name.endswith('-MIT') or name.endswith('/google-brotli-LICENSE'):
            key = mit_template(data, mit)
        elif name == 'renderdoc-sys-1.1.0-RenderDoc-header':
            key = mit_template(b'\n'.join(line.removeprefix(b' *') for line in data.splitlines()[1:-1]), mit)
        elif digest(data) == BOOST:
            key = 'BSL-1.0'
        elif digest(data) == UNICODE:
            key = 'Unicode-3.0'
        elif name in {'mingw-w64-COPYING', 'mingw-w64-DISCLAIMER'}:
            key = 'ZPL-2.1'
        elif name == 'mingw-w64-DISCLAIMER.PD':
            key = 'MinGW public domain statement'
        else:
            require(name in {'tiny-skia-BSD', 'simd-adler32-0.3.10-Chromium-BSD', 'accesskit-Chromium-BSD',
                             'repository/tools/rust-qa/workspace-http/notices/alloc-stdlib-LICENSE'},
                    'Unreviewed standalone text ' + path)
            key = 'BSD-3-Clause'
        groups[key].append(path)
    return groups


def donor_excerpts(files, excerpts):
    """Refine the original MIT-primary treatments for passages that reproduce third-party material."""
    names = sorted(n for n, row in excerpts.items() if row['treatment'] == 'MIT-primary')
    require(digest('\n'.join(names).encode()) == 'b9f3c180ec8187741d7b56aaadd5a92bba4253d6065c46d612d57b5f8ef88f9b',
            'Changed MIT-primary set')
    rows = {}
    for key, grant, source, start, end, credit, sha, portions in [
            ('d71cf1f002d', 'FTL', 'glnames.py', 248, 416, 'samples-8.md',
             '08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1', [(93220, 2319)]),
            ('d45973124e8', 'BSD-3-Clause', 'urltestdata.json', 260, 270, 'portable-source-credits.md',
             '5fac07febb0e2a97fb0d7b0def149ec08b642e1ba4b9c345283ab1cbd2af6570', [(46766, 49)]),
            ('e8c837bd79b', 'MIT AND BSD-3-Clause', 'glyphlist.txt', 97, 130, 'samples-8.md',
             'cdb6b2a4e60de61211f8759676ea2251ed3a42d0d3d7b4e83eaccf4af1c15472', [(50161, 21), (64833, 15)])]:
        path, = [name for name in names if name.startswith('source-notices/' + key)]
        document = AUDIT + credit
        raw = files[path]
        require(path == 'source-notices/' + digest(raw) + '.txt' and document in excerpts[path]['credits']
                and digest(b''.join(files[document].splitlines(keepends=True)[start-1:end])) == sha,
                'Missing or altered donor evidence')
        blocks = [raw] if len(portions) == 1 else [line.strip().removeprefix(b'// ') for line in raw.splitlines()[4:6]]
        require(list(map(len, blocks)) == [length for _, length in portions], 'Different excerpt lengths')
        rows[path] = dict(selection=grant, notice=document, first=start, last=end, noticeSha256=sha, source=source,
                          ranges=[dict(offset=offset, length=size, sha256=digest(block))
                                  for (offset, size), block in zip(portions, blocks)])
    return rows
