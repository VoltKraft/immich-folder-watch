"""Specific copying treatments for the fixed 0caf8165 excerpt set, after verifying all bytes."""
from collections import defaultdict
from hashlib import sha256

from license_review import require

AUDIT = 'repository/rust/audit/notices/'
RING = 'crates/ring-0.17.14/'
SQLITE = 'crates/libsqlite3-sys-0.40.0/sqlite3/sqlite3.h'
CREDITS = AUDIT + 'portable-source-credits.md'


def http_terms(data):
    """Check that the RFC attribution and complete BSD notice survive the summary replacement."""
    # SHA-256 of the untouched regions of the original 0caf8165 supplement.
    credit, _, body = data.partition(b'The short prose excerpt')
    summary, abnf, terms = body.partition(b'The request-target ABNF')
    require(sha256(credit).hexdigest() == 'f3e41d2ad97c338cf82862413e38a708063fe0cf05d018039e2555f2eed8e19b',
            'Changed RFC 7230 attribution')
    require(sha256(abnf + terms).hexdigest() == '6b314bb9b68408ff5aec59433b36e453198b5413ec05da994f58a39bf2b621c8',
            'Changed request-target ABNF notice')
    require(b'sections 3.c.iii and 3.d' in summary and b'Licenses For Use Outside' not in summary,
            'Changed IETF reference')


def by_source(notices, members):
    """Match ring's short comments to the actual grant in that same source file."""
    headers = defaultdict(set)
    for path, entry in members.items():
        if not path.startswith('source-notices/') or entry['packages'] != ['ring v0.17.14']:
            continue
        data = notices.read(path)
        if b'Apache License' in data:
            term = 'Apache-2.0'
        elif b'Permission to use, copy, modify, and/or distribute' in data:
            term = 'ISC'
        else:
            continue
        for row in entry['ranges']:
            headers[row['sourceSha256']].add((term, path))
    return headers


def ring(entry, headers):
    grants = {RING + 'LICENSE', AUDIT + 'math-resolution.md'}
    if {r['path'] for r in entry['ranges']} == {'src/polyfill/slice.rs'}:
        return 'ring-MIT', grants | {CREDITS, 'source-notices/' + entry['sha256'] + '.txt'}
    if {r['path'] for r in entry['ranges']} == {'crypto/poly1305/poly1305_arm_asm.S'}:
        return 'neon2-credit', grants
    terms = set()
    for row in entry['ranges']:
        matches = headers[row['sourceSha256']]
        if not matches:
            # One comment recurs in all three generated outputs of the Perl
            # input credited in the same source range record.
            require(entry['sha256'].startswith('8132f7b70dd') and row['path'].startswith('pregenerated/ghash-'),
                    'Unmatched ring source')
            continue
        for term, path in matches:
            terms.add(term)
            grants.add(path)
        if 'aesv8-gcm-armv8' in row['path']:
            grants.add(AUDIT + 'native-followup.md')
    require(terms, 'Missing ring header')
    if 'Apache-2.0' in terms:
        grants.add(RING + 'LICENSE-BoringSSL')
    if 'ISC' in terms:
        grants.add(RING + 'LICENSE-other-bits')
    return 'ring-' + '+'.join(sorted(terms)), grants


def projected(notices, data, name, entry):
    kind = name.split('_')[0]
    credit = AUDIT + kind + '-credits.txt'
    original = notices.read(credit)
    grants = {credit, AUDIT + 'reduced-sources.md', 'repository/LICENSE'}
    if name == 'pxfm':
        grants.add('crates/pxfm-0.1.30/LICENSE.md')
    else:
        grants.update({'crates/vello_common-0.2.0/LICENSE-MIT', AUDIT + 'tiny-skia-BSD'})
    files = {r['path'] for r in entry['ranges']}
    if files == {'README.md'}:
        text = data.removeprefix(b'## Attribution added by Immich Folder Watch on 2026-12-19\n\n```text\n')
        if text.strip() in original or original in text:
            return kind + '-credits', grants
    if b'Immich Folder Watch' in data:
        return kind + '-change-notice', grants
    if name == 'vello_common':
        return 'vello-source-credit', grants
    require(files == {'src/logs/log2p1.rs'} and b'cr_log1p_fast' in data, 'Unmatched pxfm source')
    return 'pxfm-CORE-MATH-credit', grants


# The primary option identifies the project text in the reviewed passages.
# Citations and quoted material keep the supplemental terms listed here.
MIT_CREDITS = {
    'arboard': ['ports-resolution.md'], 'eframe': ['ports-resolution.md'],
    'bitflags': [], 'chacha20': ['ports-followup.md'], 'color': ['data-followup.md'],
    'const-oid': ['data-17.md'], 'emath': ['ports-supplement.md'], 'hashbrown': ['native-supplement.md'],
    'http': [], 'idna': ['portable-source-credits.md'], 'kurbo': ['data-resolution.md'],
    'libm': ['native-followup.md', 'portable-source-credits.md'], 'miniz_oxide': ['ports-supplement.md'],
    'naga': ['data-resolution.md'], 'parking_lot': ['ports-followup.md'], 'peniko': ['data-supplement.md'],
    'png': ['data-supplement.md'], 'presser': [], 'rand': ['ports-supplement.md'],
    'rustls-platform-verifier': ['ports-followup.md'], 'sha2': ['ports-supplement.md'],
    'simd-adler32': ['simd-adler32-0.3.10-Chromium-BSD', 'simd-adler32-0.3.10-Chromium-header'],
    'simdutf8': ['ports-supplement.md'], 'skrifa': ['data-followup.md', 'skrifa-0.44.0-FreeType-FTL.TXT'],
    'thiserror': ['portable-source-credits.md'], 'tower': ['tower-0.5.3-finagle-LICENSE', 'tower-0.5.3-finagle-NOTICE'],
    'url': ['portable-source-credits.md'], 'utf_types': [], 'vello_cpu': ['data-17.md', 'tiny-skia-BSD'],
}
W3C = {
    'winit': 'source-notices/d2ddccd3744bca26d45d6900a7948465e1f72cd31525e019c5b5a8fe7a00adcf.txt',
    'cursor-icon': 'source-notices/49cdc96592b58b3f79de8cbbccba1acff38f9469e5e1acdb1cf35c06cb33f6b6.txt',
}


def specific(notices, data, entry, headers):
    """The source worksheet pins each complete excerpt, including all of its package associations."""
    name = entry['packages'][0].split()[0]
    key = entry['sha256'][:11]
    files = {r['path'] for r in entry['ranges']}
    if name == 'ring':
        return ring(entry, headers)
    if name == 'libsqlite3-sys':
        require(files <= {'sqlite3/sqlite3.c', 'sqlite3/sqlite3.h'}, 'Different SQLite source')
        return 'SQLite-amalgamation', {SQLITE, AUDIT + 'native-followup.md'}
    if name in {'pxfm', 'vello_common'}:
        return projected(notices, data, name, entry)
    if name == 'moxcms':
        return 'BSD-3-Clause', {AUDIT + 'data-supplement.md'}
    if name == 'encoding_rs':
        root = 'crates/encoding_rs-0.8.44/'
        if b'below this comment' in data:
            return 'test-dedication', {root + 'COPYRIGHT'}
        return 'encoding-documentation' if key == 'a20b53244a1' else 'encoding-notices', {
            root + file for file in ('COPYRIGHT', 'LICENSE-MIT', 'LICENSE-WHATWG')}
    if name == 'dpi':
        return 'DPI-libm' if files == {'src/libm.rs'} else 'DPI-guide', {
            'crates/dpi-0.1.2/LICENSE', 'crates/dpi-0.1.2/LICENSE-LIBM-MIT'}
    if name.startswith('accesskit'):
        if b'Chromium' in data:
            return 'Chromium-BSD', {AUDIT + 'accesskit-Chromium-BSD'}
        return 'MIT', {AUDIT + 'vello-credits.txt'} if b'kurbo' in data.lower() else set()
    if name == 'brotli-decompressor':
        return 'MIT', {'repository/tools/rust-qa/workspace-http/notices/google-brotli-LICENSE'}
    if name in W3C and files <= {'src/keyboard.rs', 'src/lib.rs'} and b'W3C' in data:
        return 'W3C-20150513', {W3C[name], CREDITS, AUDIT + 'ports-supplement.md'}
    if name == 'image':
        if b'Independent JPEG Group' in data:
            return 'IJG', {AUDIT + 'data-followup.md'}
        return 'MIT', {AUDIT + 'data-followup.md'}
    if name == 'harfrust':
        return 'HarfRust-attributions', {AUDIT + 'data-17.md', 'crates/harfrust-0.12.0/LICENSE'}
    if name in {'icu_collections', 'icu_normalizer'}:
        return 'Unicode-3.0', {AUDIT + 'data-supplement.md'}
    if name in {'unicode-segmentation', 'unicode-properties'} and b'generated' in data.lower():
        return 'Unicode-3.0', set()
    if name == 'tinystr':
        return 'Unicode-3.0', {AUDIT + 'tinystr-0.8.5-earlier-tinystr-MIT', CREDITS}
    if name == 'rustls':
        return 'MIT', {CREDITS, AUDIT + 'ports-resolution.md'} if b'picoquic' in data else set()
    if name in {'bitflags', 'presser'} and 'CODE_OF_CONDUCT.md' in files:
        return 'Covenant-attribution', {CREDITS}
    if name == 'futures-channel':
        return 'Vyukov-BSD', {
            'source-notices/9e752188d388918985f0d152d553c7d237d858a9dc2e51b97cb1b20e6c15ec7a.txt'}
    if name in {'unicode-bidi', 'unicode-segmentation', 'unicode-width', 'unicode-properties', 'unicode-ident'}:
        return 'MIT', {'repository/tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt'}
    if name == 'read-fonts':
        if files == {'data/glyphlist.txt'}:
            return 'Adobe-BSD', {AUDIT + 'samples-8.md',
                'source-notices/5313228dd7f6c2feec809d1c3f6e0bfc00c29a3230c501f2cfdb30ed83b950d4.txt'}
        if b'Noto Project Authors' in data:
            return 'Noto-credit', {AUDIT + 'samples-8.md', 'repository/rust/assets/fonts/OFL-1.1.txt'}
        return 'MIT', {AUDIT + 'samples-8.md', AUDIT + 'data-supplement.md'}
    if name == 'tower-http':
        return 'MIT', {AUDIT + 'data-17.md'} if b'CC0' in data else set()
    if name == 'icu_provider':
        return 'rustc-hash-credit', {'crates/rustc-hash-1.1.0/LICENSE-MIT', CREDITS}
    if name == 'codespan-reporting':
        return 'Apache-2.0', {AUDIT + 'ports-followup.md'}
    if name == 'rustc-hash':
        return 'conduct-credit', {CREDITS}
    if name == 'rustls-webpki':
        return 'webpki-credit', {AUDIT + 'ports-followup.md', 'crates/rustls-webpki-0.103.17/LICENSE'}
    if name == 'untrusted':
        return 'untrusted-credit', {'crates/untrusted-0.9.0/LICENSE.txt'}
    if name == 'winit':
        return 'Apache-2.0', {AUDIT + 'native-supplement.md', AUDIT + 'winit-0.30.13-softbuffer-MIT'}
    if name in MIT_CREDITS:
        return 'MIT', {AUDIT + path for path in MIT_CREDITS[name]}
    if name == 'cursor-icon' and b'SPDX-License-Identifier: MIT OR Apache-2.0 OR Zlib' in data:
        return 'MIT', set()
    raise ValueError('Review the excerpt from ' + name)
