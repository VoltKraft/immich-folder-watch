"""Reconcile the ring index and inherited LLVM documentation in both installed notice ZIPs."""
import argparse
import json
from pathlib import Path
import sys
import tomllib

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from composite_rights import LLVM
from license_review import NOTICES, UNKNOWN, archive, checked, digest, encode, require
from notice_delta import RUNTIME
from notice_documents import AUDIT, RING, indexes
from paired_rights import CURRENT
from rebuild_imports import ROOT

RING_FILES = ['LICENSE', 'LICENSE-other-bits', 'LICENSE-BoringSSL', 'src/polyfill/once_cell/LICENSE-APACHE',
              'src/polyfill/once_cell/LICENSE-MIT', 'third_party/fiat/LICENSE']
DXC = ['d5d478470d3020a438d3cb810b8d3fe0992e6709', '18c9e114f9c314f93e68fbc72ce207d4ed2e65ae']
LLVM_TERMS = 'Apache-2.0 WITH LLVM-exception'
PINS = {
    '18c9e114f9c314f93e68fbc72ce207d4ed2e65ae': '9c9393bb14872aca75124c65558174da9cf2aa13f69be4aaffbfb96b29de1910',
    'Cargo.toml': '4c58550e0f323c33bff699c2c00ee7320f2e078b68e9eafc9b269f65784873de',
    'LICENSE': 'b3d734001a94efff3579978d953391aa7115f877657d25eb54037a43875d078a',
    'LICENSE-BoringSSL': '005fc765ddc5115da796cca915baa9557abae13ff35e0a47c47affc56f6c414d',
    'LICENSE-other-bits': 'f025ccfb7dfb6bdfedc75ca0f67acc69e6fb4998143d834f7c2f38a29989680f',
    'after-clang': '0d1a390011681955ff534225f6eae07ee1e284aa48961145072ba6b0ba6e5248',
    'after-libunwind': '8fee266737a5a572b07122d8a9012ab6cd3a8003037ceb3f4168858ebe6bea8e',
    'before-clang': 'bdc41b826a9a50c7a31c1b613ca5d46415be68d5cc6da06f91f5bc1db8ad87aa',
    'before-libunwind': 'ff6be834342dade210cbd1cfcbe57c13f88e7e43f889787d0fb01645059a86de',
    'd5d478470d3020a438d3cb810b8d3fe0992e6709': '9c9393bb14872aca75124c65558174da9cf2aa13f69be4aaffbfb96b29de1910',
    'fiat': 'ad74c036a6afaedc418fed65f171c877c2f74a4c70938a03930aa11c98a20508',
    'llvmorg-3.7.0': '721cb11de618fcf9bbb7d25a389207bf2227357e6694bc326ab32a6699f9b951',
    'llvmorg-3.8.0': '721cb11de618fcf9bbb7d25a389207bf2227357e6694bc326ab32a6699f9b951',
    'policy': 'cdca7959f0458e80fed5309da379b19fce291ea73573ae11ac740a425dc81ea5',
    'root': '8d85c1057d742e597985c7d4e6320b015a9139385cff4cbae06ffc0ebe89afee',
    'selected-clang': 'ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47',
    'selected-libunwind': 'b5efebcaca80879234098e52d1725e6d9eb8fb96a19fce625d39184b705f7b6d',
    'src_polyfill_once_cell_LICENSE-APACHE': 'a60eea817514531668d7e00765731449fe14d059d3249e0bc93b36de45f759f2',
    'src_polyfill_once_cell_LICENSE-MIT': '6ee2ed6c77710de911761acd5fc1ad1da00f476beb1a7ef27e78c2d1858deafc',
    'third_party_fiat_LICENSE': '9eacbcb81be660840c714a560a9d65ba07913db98dd4baf969f78dd499fdd60f',
}


def ring(files, packages, sources):
    context = indexes(files, packages)['ring']
    package = tomllib.loads(sources['Cargo.toml'].decode())['package']
    require(package['name'] + ' v' + package['version'] == context['package']
            and package['license'] == context['selection'] == 'Apache-2.0 AND ISC'
            and {n for n in package['include'] if 'LICENSE' in n} == set(RING_FILES),
            'Changed publisher declaration or license inventory')
    selected = packages[context['package']]['notices']
    prefix = RING.removesuffix('LICENSE')
    records = {}
    for member in RING_FILES:
        path = prefix + member
        require(path in selected and files[path] == sources[member.replace('/', '_')], 'Different ' + path)
        records[path] = digest(files[path])
    fiat = AUDIT + 'ring-0.17.14-fiat-AUTHORS'
    require(fiat in selected and files[fiat] == sources['fiat'],
            'Missing separate Fiat credit')
    return dict(indexWithPackage=context['selection'], licenseFiles=records, fiatAuthorsSha256=digest(files[fiat]))


def lines(raw, first, last=None):
    return b''.join(raw.splitlines(keepends=True)[first-1:last])


def historical(before, after, current, component):
    # The transition replaced the old title and, for Clang only, the third-party appendix.
    old = lines(before, 4, 43 if component == 'clang' else None)
    require(old == lines(current, 239), 'Different legacy notice')
    typo = b'(ttps://llvm.org/docs/DeveloperPolicy.html#legacy)'
    require(after.count(typo) == 1 and after.replace(typo, b'(h' + typo[1:]) == current,
            'Different LLVM transition')
    return dict(legacyBytes=len(old), legacySha256=digest(old), installedSha256=digest(current))


def compiler_notice(installed, sources):
    require(installed == sources[DXC[0]] == sources[DXC[1]], 'Different compiler notice')
    require(lines(installed, 1, 70) == sources['llvmorg-3.7.0'] == sources['llvmorg-3.8.0']
            and lines(installed, 71) == b'miniz               llvm/lib/Miniz/miniz.c llvm/include/miniz/miniz.h llvm/lib/Miniz/LICENSE.txt\n',
            'Different inherited index')
    return dict(license='NCSA', bytes=len(installed), commonBytes=len(lines(installed, 1, 70)),
                additionalRowSha256=digest(lines(installed, 71)))


def llvm(files, manifest, sources):
    native = manifest['nativeComponents']['libunwind']
    require(native['version'] == '23.1.8' and native['licenseConcluded'] == LLVM_TERMS
            and native['notices'] == LLVM, 'Changed native notice links')
    entries = {}
    for component, path in zip(('clang', 'libunwind'), LLVM, strict=True):
        require(files[path] == sources['selected-' + component], 'Different LLVM file')
        entries[path] = historical(sources['before-' + component], sources['after-' + component],
                                   files[path], component)
    clang, unwind = (files[p] for p in LLVM)
    require(lines(clang, 1, 235) == lines(unwind, 1, 235) == lines(sources['root'], 1, 235),
            'Different third-party policy')
    exceptions = lines(clang, 208, 222)
    require(exceptions == lines(files[RUNTIME], 629, 643)
            == b''.join(s.removeprefix(b'    ') for s in lines(sources['policy'], 1222, 1236).splitlines(True)),
            'Missing LLVM exceptions')
    require(files[AUDIT + 'pxfm-credits.txt'][31057:] == clang, 'Different pxfm license')
    return dict(projectTerms=LLVM_TERMS, legacy=entries, exceptionsSha256=digest(exceptions),
                inheritedIndex=compiler_notice(lines(files[AUDIT + 'data-resolution.md'], 934, 1004), sources))


def review(archives, inputs):
    sources = {k: checked(inputs / k, v) for k, v in PINS.items()}
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    result = {}
    for arch in ('x64', 'arm64'):
        portable, facts = payload(archives, CURRENT, pins, arch)
        with archive(portable) as package:
            raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
        with archive(raw) as z:
            files = {path: z.read(path) for path in z.namelist()}
        manifest = json.loads(files['manifest.json'])
        result[arch] = dict(msiSha256=facts['msiSha256'], noticesSha256=digest(raw), licenseConcluded=UNKNOWN,
                            ring=ring(files, manifest['packages'], sources), llvm=llvm(files, manifest, sources))
    return dict(revision=CURRENT, distributionApproved=False, sources=PINS, targets=result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('inputs', type=Path)
    args = parser.parse_args()
    sys.stdout.buffer.write(encode(review(args.archives, args.inputs)))
