"""Compare the two LLVM-MinGW notice archives with the authenticated 0caf8165 source ranges."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import application_licenses as app
import notice_collections
import notice_portions
from license_review import EVIDENCE, NOTICES, UNKNOWN, archive, digest, encode, require
from rebuild_imports import REVISION, checked

# SHA-256 over 0caf8165 manifest packages (except the MSVC import crate),
# fonts, additional credits and platform. See msi-notice-terms.md.
PROFILES = {
    'x64': 'ec0a0bddd27a17f65e76b64b45bfaff1d7599fc140c66b48b4746e41784b3a35',
    'arm64': 'd1f6cf290d3b4c5042aba99a2f387b2fb57c5174e1a062a46a5e5531675812ca',
}
GENERATED = {'manifest.json', 'portable.spdx.json', 'NOTICE.txt'}
# Unique prefixes in the pinned worksheet. The complete digest must match every entry.
SHARED_MIT = set('''117319946a3 1dfeac2b788 235cf4c9e6a 2783634945c 4077fa59015 454f6f95254
5d392ff1ac6 64ee2d356d8 7fd770efff9 891519f4249 8f2cd653438 a9bbcafd4bc b5c4bf03694
cff6a47bd1f f3e4452a504 f6224315921'''.split())
LITERALS = {'c49f569c0e5': b'    Copyright,\n', 'fe2a9644580': b'    "COPYRIGHT",\n'}
UNICODE = 'repository/tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt'
NATIVE = notice_portions.AUDIT + 'native-supplement.md'
RUNTIME = notice_portions.AUDIT + 'rust-runtime-credits.txt'
DIVISION = 'repository/docs/rust/windows-division-notice.txt'
DIVISION_SHA = '98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c'
SEPARATE = 'c77a5a00379ad3899d7860458a85ad81f07f77d2'
PORTS = notice_portions.AUDIT + 'ports-followup.md'
# Preserve the original reports only for the reviewed pair and pre-change fixtures.
LEGACY_PRODUCT = 'af03720db80a6bea63d3183c8def3a8851b4f468'


def profile(manifest, arch, revision):
    """Allow a new source commit for project code and exactly one replacement Cargo archive."""
    target = app.candidate.APPLICATION_TARGETS[arch]
    crate = app.native.crate_name(target)
    rows = manifest['packages'].copy()
    new = rows.pop(crate + ' v0.52.6')
    pin = app.native.PINS[target]
    require(new['archiveSha256'] == pin['archive'] and new['compilerTree']['compilerTreeSha256'] == pin['tree']
            and new['retainedNativeInputs'] == {app.native.LIBRARY: pin['library']}
            and new['licenseDeclared'] == 'MIT OR Apache-2.0' and new['licenseConcluded'] == 'MIT',
            'Different GNU LLVM import archive')
    for name, row in rows.items():
        if 'archiveSha256' not in row:
            require(row['sourceInfo'].startswith('Git ' + revision + ', '), 'Different project entry')
            rows[name] = dict(row, sourceInfo=row['sourceInfo'].replace(revision, REVISION, 1))
    base = {k: manifest[k] for k in ('additionalSourceCredits', 'fonts', 'platform')}
    require(digest(json.dumps(dict(base, packages=rows), sort_keys=True).encode()) == PROFILES[arch],
            'Different package, source projection, attribution or excerpt')
    return target


def inventory(notices, old, target, revision, *, synthetic=False):
    names = notices.namelist()
    hashes = {name: digest(notices.read(name)) for name in names}
    earlier = old['members']
    new = 'crates/' + app.native.crate_name(target) + '-0.52.6/'
    originals = {new + name: sha for name, sha in app.native.LICENSES.items()}
    originals.update({'repository/' + path: sha for path, sha in app.native.HASHES.items()})
    historical = revision == LEGACY_PRODUCT or (synthetic and RUNTIME not in names)
    if not historical:
        originals[RUNTIME] = notice_collections.RUNTIME
        if target == app.candidate.APPLICATION_TARGETS['x64'] and revision != SEPARATE:
            originals[DIVISION] = DIVISION_SHA
        require(NATIVE in earlier, 'Missing original native supplement')
    removed = {new.replace('_gnullvm-', '_msvc-') + name for name in app.native.LICENSES}
    require(len(names) == len(hashes) and hashes.keys() - earlier.keys() == originals.keys()
            and earlier.keys() - hashes.keys() == removed, 'Unexpected archive member changes')
    for name, sha in hashes.items():
        if name == NATIVE and not historical:
            notice_portions.http_terms(notices.read(NATIVE))
            require(sha == notice_collections.NATIVE, 'Different native supplement')
        elif name not in GENERATED:
            require(sha == (originals[name] if name in originals else earlier[name]['sha256']),
                    'Different notice ' + name)
    guide = notices.read('NOTICE.txt').decode()
    if not historical:
        marker = notice_portions.AUDIT + 'ports-17.md\n'
        require(guide.count(RUNTIME) == 1 and marker + RUNTIME + '\n' in guide, 'Different runtime credit index')
        if DIVISION in originals:
            require(guide.count(DIVISION) == 1 and RUNTIME + '\n' + DIVISION + '\n' in guide,
                    'Different division credit index')
            guide = guide.replace(DIVISION + '\n', '')
        guide = guide.replace(RUNTIME + '\n', '')
    text = '\n' + app.native.GUIDE
    require(guide.count(text) == 1 and digest(guide.replace(text, '').replace(revision, REVISION, 1).encode())
            == earlier['NOTICE.txt']['sha256'], 'Different notice guide')
    return hashes, sorted(removed), originals


def portion(data, entry, packages):
    """Return a copying basis for the specific bytes. Never extend it to its whole source crate."""
    key = entry['sha256'][:11]
    terms = {packages[name]['terms'] for name in entry['packages']}
    if entry.get('pluralDisclaimer'):
        require(data.startswith(b'// Copyright ') and b'Permission to use, copy' in data, 'Different plural notice')
        return 'plural-disclaimer'
    if key in LITERALS:
        require(data == LITERALS[key], 'Changed identifier')
        return 'identifier'
    if key == '6ee66b06fcb':
        require(b'below this comment' in data and data.endswith(b'publicdomain/zero/1.0/\n'), 'Changed CC0 scope')
        return 'test-dedication'
    if key in SHARED_MIT:
        require(len(terms) > 1 and all(packages[p]['selected'] == 'MIT' for p in entry['packages']),
                'Different MIT selection')
        return 'shared-MIT'
    require(len(terms) == 1, 'Unreviewed shared excerpt')
    if key in {'25cadbecae7', 'c7716eb7afc'}:
        require(b'2024 Unicode' in data, 'Changed Unicode credit')
        return 'Unicode-3.0'
    if key == '2e07242141d':
        require(b'Once an inbound connection' in data and b'request-target = origin-form' in data,
                'Changed HTTP quotation')
        return 'RFC7230-prose-and-ABNF'
    if key == '32f149eec64':
        require(b'*.example.com' in data and b'rfc6125' in data, 'Changed webpki quotation')
        return 'RFC6125-parenthetical'
    if entry['packages'] == ['icu_collections v2.4.0'] and data.startswith(b'# Copyright (C) 2021'):
        require(len(data.splitlines()) == 6 and b'# machine-generated by:' in data,
                'Changed ICU test header')
        return 'Unicode-3.0'
    if entry['packages'] == ['ring v0.17.14'] and 'ISC' in entry['observed']:
        require(data.startswith(b'// Copyright'), 'Changed ISC credit')
        return 'ISC-ChaCha' if b'BoringSSL' in data else 'ISC'
    if entry['packages'] == ['libm v0.2.16']:
        if b'Sun Microsystems' in data:
            require(b'Permission to use, copy, modify, and distribute' in data and b'is preserved.' in data,
                    'Different Sun notice')
            return 'SunPro' if b'1993' in data else 'LicenseRef-Sun-2004'
        if b'David Schultz' in data:
            return 'Schultz-BSD-2-Clause'
        if len(data.splitlines()) == 1 and data.startswith((b'// origin: ', b'/* origin: ')):
            return 'source-path'
        if b'SPDX-License-Identifier: MIT' in data:
            return 'MIT'
    if 'blessing' in entry['observed']:
        require(entry['packages'] == ['libsqlite3-sys v0.40.0'] and b'The author disclaims copyright' in data,
                'Different SQLite dedication')
        return 'SQLite-blessing'
    term, = terms
    if term in {'MIT', 'BSD-3-Clause', 'Unicode-3.0', 'Apache-2.0', 'Zlib'}:
        return term
    return 'review'


def excerpts(notices, old, manifest):
    result = {}
    evidence = old['members']
    headers = notice_portions.by_source(notices, evidence)
    for path, entry in evidence.items():
        if not path.startswith('source-notices/'):
            continue
        data = notices.read(path)
        require(digest(data) == entry['sha256'] and {r['package'] for r in entry['ranges']} == set(entry['packages']),
                'Different source excerpt or owners')
        treatment = portion(data, entry, old['packages'])
        grants = set()
        if treatment == 'review':
            treatment, grants = notice_portions.specific(notices, data, entry, headers)
        for name in entry['packages']:
            if treatment in {'MIT', 'shared-MIT', 'BSD-3-Clause', 'Apache-2.0', 'Zlib'}:
                term = treatment.removeprefix('shared-')
                matched = {p for p in manifest['packages'][name]['notices'] if term in evidence[p]['observed']}
                require(matched, 'Missing permission for ' + name)
                grants.update(matched)
        if treatment == 'Unicode-3.0':
            require('Unicode-3.0' in evidence[UNICODE]['observed'], 'Missing Unicode grant')
            grants.add(UNICODE)
        if treatment in {'SQLite-blessing', 'plural-disclaimer', 'test-dedication', 'ISC', 'ISC-ChaCha',
                         'SunPro', 'LicenseRef-Sun-2004', 'Schultz-BSD-2-Clause'}:
            grants.add(path)
        if treatment == 'ISC-ChaCha':
            grants.update(['repository/rust/audit/notices/math-resolution.md', 'crates/ring-0.17.14/LICENSE'])
        if treatment == 'RFC7230-prose-and-ABNF':
            grants.update([NATIVE, 'crates/http-1.5.0/LICENSE-MIT'])
        if treatment == 'RFC6125-parenthetical':
            grants.update([PORTS, 'crates/rustls-webpki-0.103.17/LICENSE'])
        if treatment == 'MIT' and any(old['packages'][p]['terms'] != 'MIT' for p in entry['packages']):
            treatment = 'MIT-primary'
        require(grants <= evidence.keys(), 'Missing required notice')
        result[path] = dict(treatment=treatment, credits=sorted(grants), packages=entry['packages'])
    require(Counter(row['treatment'] for row in result.values())['shared-MIT'] == len(SHARED_MIT),
            'Missing shared MIT passage')
    return result


def documents(notices, old, manifest, spdx):
    """Distinguish permissions for text, metadata and source files from grants for code."""
    fsf = [p for p, r in old['members'].items() if 'LicenseRef-FSF-Verbatim' in r['observed']]
    fsf.append('repository/tools/rust-qa/portal-reference/LICENSE.upstream-LGPL-2.1.txt')
    for path in fsf:
        require('Everyone is permitted to copy and distribute verbatim copies of this license document, '
                'but changing it is not allowed.' in ' '.join(notices.read(path).decode().split()),
                'Different FSF copying permission')
    granit = notices.read('crates/granit-parser-2.2.0/LICENSE')
    ref = 'LicenseRef-GranitParserNotice-' + digest(granit)
    text = manifest['packages']['granit-parser v2.2.0']['extractedLicenses'][ref]['extractedText']
    require(text.encode() == granit and any(r['licenseId'] == ref and r['extractedText'] == text
            for r in spdx['hasExtractedLicensingInfos']), 'Different embedded Granit terms')
    audit = notice_portions.AUDIT
    mixed = {p for p in old['members'] if p.startswith(audit) and p.endswith('.md')}
    mixed.update(audit + stem + '-credits.txt' for stem in ('mingw-w64', 'pxfm', 'vello'))
    require(len(mixed) == 20 and all(p in notices.namelist() for p in mixed), 'Changed credit documents')
    return dict(verbatimFSF=sorted(fsf), combinedCredits=sorted(mixed), repeatedGrant=ref,
                spdxDataLicense=spdx['dataLicense'], projectDeclaration='AGPL-3.0-only',
                sources={'repository/tools/rust-qa/realtime/hyper-util-connect.patch': ['MIT', 'AGPL-3.0-only'],
                         notice_portions.SQLITE: ['blessing'], notice_portions.RING + 'build.rs': ['ISC']})


def compare(raw, old, arch, revision, *, tlp=None, synthetic=False):
    with archive(raw) as notices:
        manifest = json.loads(notices.read('manifest.json'))
        spdx = json.loads(notices.read('portable.spdx.json'))
        require(manifest['revision'] == revision and spdx['dataLicense'] == 'CC0-1.0'
                and spdx['name'] == 'immich-folder-watch-windows-' + arch + '-' + revision,
                'Wrong revision or SPDX data license')
        target = profile(manifest, arch, revision)
        hashes, removed, added = inventory(notices, old, target, revision, synthetic=synthetic)
        require(manifest['notices'] == {k: v for k, v in hashes.items() if k not in GENERATED},
                'Different manifest notice checksums')
        components = app.runtimes(notices, manifest, spdx, target)
        entries = excerpts(notices, old, manifest)
        records = documents(notices, old, manifest, spdx)
        if DIVISION in added:
            records['divisionCredits'] = dict(path=DIVISION, sha256=hashes[DIVISION])
        if RUNTIME in added:
            records['runtimeCredits'] = dict(path=RUNTIME, **notice_collections.runtime(notices.read(RUNTIME)))
            records['updatedNotice'] = dict(path=NATIVE, originalSha256=old['members'][NATIVE]['sha256'],
                                             sha256=hashes[NATIVE])
        if tlp is not None:
            files = {path.removeprefix(notice_portions.AUDIT): notices.read(path) for path in records['combinedCredits']}
            records['collections'] = notice_collections.inspect(files, tlp)
            records['references'] = notice_collections.cross_references(files, manifest['packages'], notices)
    return dict(noticesSha256=digest(raw), members=len(hashes), removed=removed, added=added,
                regenerated={n: hashes[n] for n in GENERATED}, nativeComponents=components, excerpts=entries,
                documents=records,
                counts=Counter(row['treatment'] for row in entries.values()), licenseConcluded=UNKNOWN)


def file_digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_installer(directory, portable, raw, revision):
    receipt = json.loads((directory / 'build.json').read_bytes())
    with ZipFile(directory / 'companion.zip') as companion:
        record = json.loads(companion.read('inventory.json'))
        installer = json.loads(companion.read('installer.spdx.json'))
        with archive(raw) as notices:
            require(companion.read('portable.spdx.json') == notices.read('portable.spdx.json'), 'Different SPDX')
    msi = file_digest(directory / 'prototype.msi')
    require(record['revision'] == receipt['revision'] == revision
            and msi == record['msiSha256'] == receipt['sha256'] == receipt['repeatedSha256']
            and file_digest(portable) == record['portableSha256'] == receipt['archiveSha256']
            and digest(raw) == record['installed'][NOTICES]['sha256'] == receipt['files'][NOTICES],
            'Different installer or portable digest')
    row, = [f for f in installer['files'] if f['fileName'].endswith('/' + NOTICES)]
    require(row['licenseConcluded'] == UNKNOWN and [c['checksumValue'] for c in row['checksums']
            if c['algorithm'] == 'SHA256'] == [digest(raw)], 'Different installed archive conclusion')
    return msi


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('terms', type=Path, help='Authenticated 0caf8165 terms.json')
    parser.add_argument('directory', type=Path, help='Extracted candidate artifacts or synthetic example root')
    parser.add_argument('--synthetic', action='store_true', help='Use example ZIPs only, without any MSI evidence')
    parser.add_argument('--tlp', type=Path, help='Also verify quotations against the TLP 4.0 transcript')
    args = parser.parse_args()
    tlp = args.tlp.read_bytes() if args.tlp else None
    require(re.fullmatch('[a-f0-9]{40}', args.revision), 'Expected a full revision')
    old = json.loads(checked(args.terms, EVIDENCE['terms.json']))['targets']
    targets = {}
    for arch in PROFILES:
        parent = args.directory/arch/'result' if args.synthetic else args.directory/('windows-payload-' + arch)
        prefix = 'immich-folder-watch-windows-' + arch
        portable = parent/(prefix + '.zip')
        with ZipFile(portable) as package:
            require(package.namelist().count(prefix + '/' + NOTICES) == 1, 'Missing or duplicate notice ZIP')
            raw = package.read(prefix + '/' + NOTICES)
        result = targets[arch] = compare(raw, old[arch], arch, args.revision, tlp=tlp, synthetic=args.synthetic)
        if not args.synthetic:
            suffix = arch if arch == 'x64' else arch + '-experimental'
            directory = args.directory/('private-rust-msi-' + suffix)
            result['msiSha256'] = check_installer(directory, portable, raw, args.revision)
    require(len({'runtimeCredits' in row['documents'] for row in targets.values()}) == 1,
            'Mixed historical and current notice profiles')
    sys.stdout.buffer.write(encode(dict(revision=args.revision, targets=targets, synthetic=args.synthetic,
                                        distributionApproved=False)))


if __name__ == '__main__':
    main()
