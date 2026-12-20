"""Follow each composite notice through its source and the two 6860e960 installer receipts."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import original, payload
from license_review import NOTICES, UNKNOWN, archive, checked, digest, encode, require
from notice_documents import AUDIT, CFG, RING, indexes
from paired_rights import CURRENT
from rebuild_imports import ROOT

COMPOSITION = '86b354007d669b6b925251d8618c35462806cde26bd664ef835593e91effa76b'
DIVISION = 'repository/docs/rust/windows-division-notice.txt'
HEADER = AUDIT + 'cfg_aliases-0.2.2-Tectonic-header'
MINGW = AUDIT + 'mingw-w64-COPYING.MinGW-w64-runtime.txt'
LLVM = [AUDIT + 'llvm-23.1.8-' + stem + '-LICENSE.TXT' for stem in ('clang', 'libunwind')]
MAP = 'crates/type-map-0.5.1/LICENSE-'
HTTP = 'crates/http-1.5.0/LICENSE-'
HASH = 'crates/rustc-hash-1.1.0/LICENSE-'
CREDIT = '5d392ff1ac69a18c9beb41720ecbfd56f7792a1ec4321428e73757d4283f5a61'
HEADER_PATH = 'source-notices/' + CREDIT + '.txt'
DONORS = {
    'type-map-manifest': '3b3cfb0d484a31b086eb7be06e41afb533bb422cd4ce4a94a7467f78d19528f2',
    'type-map-MIT': 'b47fb719a40d9ef9c8e3be525c41ce129c46d613cfc96a91bddd7c19dcebf7a1',
    'type-map-APACHE': 'f70ebc7cddd5befd46ce2aa9a8782deb7b59ac9fd55e8c0e10647d1ac66cecd1',
    'runtime-guidance': 'f38e6194bd3bfa1b654f118e5acefe0aead437bbe669eee43957ccc65a7127f1',
    'runtime': '1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f',
    'clang': 'ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47',
    'libunwind': 'b5efebcaca80879234098e52d1725e6d9eb8fb96a19fce625d39184b705f7b6d',
    'boring': '005fc765ddc5115da796cca915baa9557abae13ff35e0a47c47affc56f6c414d',
    'tectonic': '682c8c9480ec08b617d411f9eb2154d93deeed1a034484363b63f7d3713fc0ff',
    'actix-http-3.0.4.crate': 'a5885cb81a0d4d0d322864bea1bb6c2a8144626b4fdc625d4c51eba197e7797a',
    'http-0.2.8.crate': '75f43d41e26995c17e71ee126451dd3941010b0514a81a9d11f3b341debc2399',
}

# These actions apply to distribution of the unmodified notices with the works.
# They are not standalone SPDX expressions for the template text.
RETAIN = {
    'Apache-2.0 header': 'Keep both Crichton and Tokio credits and full Apache terms.',
    'MIT': 'Keep the included MIT permission, disclaimer and all associated attributions.',
    'macro attribution': 'Apply the cfg_aliases MIT selection and include the Katharos credit.',
    'Tectonic MIT': 'Include the Tectonic 2019 source header with the grant.',
    'musl and CORE-MATH credits': 'Retain the musl summary and the per-file CORE-MATH obligations.',
    'Chen Yuheng': 'Select MIT for this layer and retain both named grants.',
    'Ethiraric': 'Select MIT for this layer and retain both named grants.',
    'Bourumir Wyngs': 'Select MIT and retain the 2026 change credit.',
    'notice requirement': 'Redistribute all inherited and current Granit notices together.',
    'contributor terms': 'Keep the dual contribution clause with the MIT library license.',
    'Apache-2.0': 'Keep the full Apache text and any applicable notices.',
    'source credits': 'Keep the source-file credit reference with libm.',
    'new code': 'Preserve the ring index with the ISC terms in LICENSE-other-bits.',
    'BoringSSL': 'Retain LICENSE-BoringSSL and any file-specific ISC notices.',
    'once_cell': 'Include both polyfill grants, retaining the existing package choice.',
    'Apache-2.0 support note': 'Apply the BoringSSL Apache terms to the Go test introduction.',
    'Go BSD-3-Clause': 'Keep the Go notice and disclaimer, including non-endorsement.',
    'Apache-2.0 build note': 'Apply the BoringSSL Apache terms to the Chromium build introduction.',
    'Chromium BSD-3-Clause': 'Keep the Chromium notice and disclaimer, including non-endorsement.',
    'Actix Apache-2.0': 'Preserve the applied Actix credit with the complete alternative.',
    'Jacob Brown MIT': 'Retain the 2022 attribution with the MIT permission and disclaimer.',
    'Actix MIT': 'Retain the 2017-NOW attribution with the MIT permission and disclaimer.',
    'project note': 'Keep the AGPL-3.0-only project description with the named sources.',
    'specialized-div-rem Apache-2.0': 'Keep the Kutch copyright, Apache header and full terms.',
    '2013 source BSD-2-Clause': 'Reproduce the Wells source notice, conditions and disclaimer.',
    '2014 article BSD-2-Clause': 'Reproduce the separate article notice, conditions and disclaimer.',
    'LLVM exceptions': 'Keep both exceptions with Apache. The object exception does not cover this text file.',
    'third-party terms by source': 'Keep LLVM guidance and check the actual third-party source files separately.',
    'legacy choice': 'Preserve the alternative MIT and Illinois terms for legacy libunwind.',
    'legacy NCSA': 'Retain the full Illinois notices, disclaimer and non-endorsement clause.',
    'legacy MIT': 'Retain the legacy MIT copyright, permission and disclaimer.',
    'MinGW runtime': 'Copy the complete file with the binary under the packaging instructions.',
    'ZPL-2.1': 'Preserve all notices, marking conditions and the restriction on promotional use.',
    'Miller getopt': 'Preserve Miller ISC permission, disclaimer and sponsor attribution.',
    'NetBSD getopt': 'Preserve both BSD conditions and contributor credits.',
    'Lucent gdtoa': 'Preserve the full Lucent grant in supporting material and observe publicity limits.',
    'Gay 2005': 'Preserve the grant and publicity limits for the author and employers.',
    'Gay 2004': 'Preserve Gay and Lucent notices and Lucent publicity limits.',
    'SunSoft': 'Keep the complete SunSoft permission and attribution.',
    'SunPro': 'Keep the separate SunPro permission and attribution.',
    'Cephes commentary only': 'Copy in the complete runtime notice. Infer no Cephes code permission.',
    'musl MIT': 'Keep musl attribution, MIT permission and disclaimer.',
    'Wine LGPL-2.1-or-later': 'Keep the Wine credit and disclaimer. Assess any incorporated portions separately.',
}


def decisions(raw, spans):
    """Cover every byte, including inter-block separators and original line endings."""
    lines = raw.splitlines(keepends=True)
    offset = 0
    start = 1
    result = []
    for span in spans:
        subject = span['subject']
        require(subject in RETAIN and span['first'] == start <= span['last'] <= len(lines),
                'Unexpected span or missing decision')
        body = b''.join(lines[start - 1:span['last']])
        require(digest(body) == span['sha256'], 'Different composite passage')
        result.append(dict(span, byteOffset=offset, bytes=len(body), treatment=RETAIN[subject]))
        start = span['last'] + 1
        offset += len(body)
    require(offset == len(raw) > 0, 'Unreviewed document suffix')
    return dict(sha256=digest(raw), bytes=offset, parts=result)


def read_crate(data, expected):
    found = {}
    with tarfile.open(fileobj=BytesIO(data), mode='r|gz') as tar:
        for member in tar:
            if member.name in expected:
                require(member.name not in found and member.isfile(), 'Duplicate or non-file source')
                found[member.name] = tar.extractfile(member).read()
    require(found.keys() == set(expected), 'Missing source member')
    return found


def references(donors):
    result = {}
    for stem in ('actix-http-3.0.4', 'http-0.2.8'):
        paths = {stem + '/LICENSE-' + suffix for suffix in ('APACHE', 'MIT')}
        result.update(read_crate(donors[stem + '.crate'], paths))
    return result


def compare_map(files, texts):
    def sections(suffix):
        return [s.strip() for s in files[MAP + suffix].replace(b'\r\n', b'\n').split(b'\n---\n')]

    first, second, actix = sections('MIT')
    blank, filled = sections('APACHE')
    require(first == b'Copyright (c) 2022 Jacob Brown\n\n' + second, 'Changed Brown attribution')
    require(second == files[HASH + 'MIT'].strip() and blank == files[HASH + 'APACHE'].strip(),
            'Different historical rustc-hash terms')
    require(actix == texts['actix-http-3.0.4/LICENSE-MIT'].strip()
            and filled == texts['actix-http-3.0.4/LICENSE-APACHE'].strip(), 'Different Actix text')
    require(all(files[HTTP + k] == texts['http-0.2.8/LICENSE-' + k] for k in ('APACHE', 'MIT')),
            'Missing or altered HTTP attribution')
    require(files[HTTP + 'MIT'].strip() == b'Copyright (c) 2017 http-rs authors\n\n' + second
            and blank.count(b'[yyyy] [name of copyright owner]') == 1
            and files[HTTP + 'APACHE'].strip() == blank.replace(b'[yyyy] [name of copyright owner]',
                                                               b'2017 http-rs authors'), 'Different HTTP text')
    return {path: digest(data) for path, data in texts.items()}


def check_donors(files, donors):
    for name, key in [(MINGW, 'runtime'), (LLVM[0], 'clang'), (LLVM[1], 'libunwind'),
                      (RING + '-BoringSSL', 'boring')]:
        require(files[name] == donors[key], 'Changed upstream text ' + key)
    require(b'you can simply copy COPYING.MinGW-w64-runtime.txt into your package' in
            b' '.join(donors['runtime-guidance'].split()), 'Missing packaging instructions')
    require(files[HEADER] == b''.join(donors['tectonic'].splitlines(keepends=True)[:2]),
            'Different Tectonic credit')
    dpi = files['crates/dpi-0.1.2/LICENSE-LIBM-MIT']
    libm = files['crates/libm-0.2.16/LICENSE.txt'].splitlines(keepends=True)
    require(dpi == b''.join(libm[:22] + libm[227:256]), 'Different dpi extraction')
    require(b'rustc-hash = "1"' in donors['type-map-manifest']
            and all(files[MAP + k] == donors['type-map-' + k] for k in ('APACHE', 'MIT')),
            'Different original type-map license files or dependency')
    return compare_map(files, references(donors))


def installed(archives, pins, arch, reference, donors):
    portable, inventory = payload(archives, CURRENT, pins, arch)
    with archive(portable) as package:
        raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
    require(inventory['msiSha256'] == reference['msiSha256']
            and digest(raw) == inventory['installed'][NOTICES]['sha256'], 'Different MSI or notice archive')
    parts = reference['compositeParts']
    require((DIVISION in parts) == (arch == 'x64'), 'Unexpected division notice')
    paths = set(parts) | {HEADER, HTTP + 'MIT', HTTP + 'APACHE'}
    paths.update([HASH + 'MIT', HASH + 'APACHE', HEADER_PATH])
    for item in reference['accompanyingIndexes'].values():
        paths.update(item['retain'])
    with archive(raw) as z:
        require(len(z.namelist()) == len(set(z.namelist())), 'Duplicate notice entry')
        manifest = json.loads(z.read('manifest.json'))
        files = {path: z.read(path) for path in paths}
    require(manifest['revision'] == CURRENT and manifest['platform'] == 'windows-' + arch
            and all(manifest['notices'][k] == digest(v) for k, v in files.items()), 'Different manifest')
    packages = manifest['packages']
    require(indexes(files, packages) == reference['accompanyingIndexes'], 'Changed index context')
    require(HEADER in packages['cfg_aliases v0.2.2']['notices'] and reference['selectedMembers'][CFG] == 'MIT',
            'Missing Tectonic context')
    documents = {k: decisions(files[k], v) for k, v in parts.items()}
    sources = {}
    require(HEADER_PATH in packages['rustc-hash v1.1.0']['notices']
            and digest(files.pop(HEADER_PATH)) == CREDIT, 'Missing Rust Project Developers credit')
    for path, data in files.items():
        if path.startswith('repository/'):
            spec = CURRENT + ':' + path.removeprefix('repository/')
            require(data == subprocess.check_output(['git', '--no-replace-objects', 'show', spec], cwd=ROOT),
                    'Different repository document')
            if path in documents:
                documents[path]['gitSource'] = spec
            continue
        member = path.removeprefix('crates/')
        package = member.partition('/')[0]
        name, version = package.rsplit('-', 1)
        owner = name + ' v' + version
        row = packages[owner]
        require(path in row['notices'], 'Missing Cargo assignment')
        if path in documents:
            documents[path].update(package=owner, packageSelection=row['reviewedTopLevelLicense'])
        record = sources.setdefault(package, dict(sha256=row.get('sourceProjection', row)['archiveSha256'],
                                                   members={}))
        record['members'][member] = digest(data)
    return dict(msiSha256=inventory['msiSha256'], noticesSha256=digest(raw), licenseConcluded=UNKNOWN,
                documents=documents, rustcHashHeader=HEADER_PATH, typeMapReferences=check_donors(files, donors)), sources


def verify_sources(kit, sources):
    wanted = {name + '.crate': v for name, v in sources.items()}
    seen = set()
    with archive(kit) as source, source.open('windows-x64-sources.tar') as raw:
        with tarfile.open(fileobj=raw, mode='r|') as bundle:
            for item in bundle:
                filename = item.name.rsplit('/', 1)[-1]
                if filename not in wanted:
                    continue
                require(filename not in seen and item.isfile(), 'Unexpected kit member')
                seen.add(filename)
                record = wanted[filename]
                data = bundle.extractfile(item).read()
                require(digest(data) == record['sha256'], 'Different source archive ' + filename)
                expected = set(record['members'])
                readme = 'type-map-0.5.1/README.md'
                if filename == 'type-map-0.5.1.crate':
                    expected.add(readme)
                lib = 'rustc-hash-1.1.0/src/lib.rs'
                if filename == 'rustc-hash-1.1.0.crate':
                    expected.add(lib)
                files = read_crate(data, expected)
                if lib in files:
                    require(digest(files.pop(lib)[:466]) == CREDIT, 'Different rustc-hash header')
                if readme in files:
                    text = files.pop(readme)
                    require(b'code and tests drawn directly from `actix-http::Extensions`' in text
                            and b'`http::Extensions`' in text, 'Changed type-map references')
                require({k: digest(v) for k, v in files.items()} == record['members'], 'Different source text')
    require(seen == wanted.keys(), 'Missing source archives')


def review(archives, reports, inputs):
    evidence = json.loads(checked(reports / 'composition.json', COMPOSITION))
    donors = {name: checked(inputs / name, value) for name, value in DONORS.items()}
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    x64, sources = installed(archives, pins, 'x64', evidence['targets']['x64'], donors)
    arm, shared = installed(archives, pins, 'arm64', evidence['targets']['arm64'], donors)
    require(sources == shared and x64['documents'].keys() == arm['documents'].keys() | {DIVISION}
            and all(x64['documents'][k] == v for k, v in arm['documents'].items()), 'Different shared documents')
    kit = original(archives, 'windows-x64-sources-' + CURRENT + '.zip', pins)
    verify_sources(kit, sources)
    return dict(revision=CURRENT, targets=dict(x64=x64, arm64=arm), sources=sources,
                sourceKitSha256=digest(kit), comparisonInputs=DONORS, compositionSha256=COMPOSITION,
                distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('archives', 'reports', 'inputs'):
        parser.add_argument(argument, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
