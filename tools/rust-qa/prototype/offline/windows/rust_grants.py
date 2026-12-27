"""Select the grants for each verified Windows Rust target library, independently of Cargo application units."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import subprocess
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
STD = runpy.run_path(str(HERE / 'rust_std.py'))
sha, require = STD['sha'], STD['require']
CREDITS = 'rust/audit/notices/rust-runtime-credits.txt'
NATIVE = 'rust/audit/notices/native-supplement.md'
CREDITS_SHA = '255666dd04fbb2f5549d820ce947ca808b3a89a0ce45910049b66bbb273735e3'
ABSEIL = '72a62e757db62f3e42dfdc98e10484a283be74d37939bd0709412f44b63ff61e'
BASE_REPORT = 'e561458500079307cad969eb6d0b039a83cf52f3cc8bf56ccfe4ba9e90a8441f'
# Independently checked Rust 1.100.0 rust-src records and the exact 28 target rlibs per distribution.
PACKAGES = 'ff5db86f074eba925c08d3ef7c899be77d256f923c22f50fdebad334f5925a91'
NOTICES = 'f7ff88cc873dd151ad4036d1005fc7ac5df80d6c4d7e044bca63ff2df10930d1'
TARGETS = {
    'x64': ('x86_64-pc-windows-gnullvm', '4594e2d0195a63aeb1070e9c8b798a070f97bbd05985caac10ee7b567c0a5b11'),
    'arm64': ('aarch64-pc-windows-gnullvm', 'f6e5777d730b0305b483ff406a8e5530decd8a122a71064cda042e5964de9b76'),
}
APPS = {'desktop': 'immich-folder-watch.exe', 'worker': 'immich-folder-watch-worker.exe'}
# Select MIT for these specific versions. Separate additions below cover exceptions and ported material.
MIT = {'addr2line', 'adler2', 'alloc', 'cfg-if', 'core', 'hashbrown', 'libc', 'memchr',
       'miniz_oxide', 'object', 'panic_unwind', 'rustc-demangle', 'rustc-std-workspace-alloc',
       'rustc-std-workspace-core', 'std', 'std_detect', 'unwind', 'windows-link'}
LLVM = '(Apache-2.0 WITH LLVM-exception)'
SUN = 'LicenseRef-Sun-2004'
DIVISION = 'library/compiler-builtins/compiler-builtins/src/int/specialized_div_rem/asymmetric.rs'
DIVISION_NOTICE = 'docs/rust/windows-division-notice.txt'
DIVISION_SHA = '98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c'
SPECIAL = '97c4ca84f4ea39a6194276aa8b3d50e440815ab9a1d88d96d4561abd629154b9'


def index(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())


def originals(runtime, native, expected):
    require(sha(runtime) == CREDITS_SHA and index(expected) == NOTICES, 'Different runtime credit file or index')
    start = native.find(b'The hashbrown project')
    stop = native.find(b'\n\nFor the historical rusqlite', start)
    require(start >= 0 and stop > start and sha(native[start:stop]) == ABSEIL,
            'Missing Abseil grant or byte-test attribution')
    texts = {}
    for block in runtime.split(b'\n' + b'=' * 76 + b'\n')[1:]:
        header, data = block.split(b'\n' + b'-' * 76 + b'\n\n', 1)
        *paths, marker = header.decode().splitlines()
        require(paths and marker == 'SHA-256 ' + sha(data), 'Changed credit section')
        for path in paths:
            require(path not in texts, 'Repeated credit path')
            texts[path] = data
    require({k: sha(v) for k, v in texts.items()} == {
        **expected,
        'llvm-3.9.0/compiler-rt/LICENSE.TXT': '415ec2b15961f8b34859a50af386663f552bb62b9fffd69e8eb676c792ea022e',
        'llvm-3.9.0/compiler-rt/CREDITS.TXT': 'a9901f47a089da41e4690682d00ce4cedaa2baf41fedbe79beee366d43ac2461',
    }, 'Different source association')
    return texts


def math_grants(texts):
    """For the bundled libm only. Preserve both 2004 formulations without adding a developer clause."""
    groups = {'SunPro': [], SUN: [], 'BSD-2-Clause': [], 'MIT': []}
    variants = set()
    for path, data in texts.items():
        if not path.startswith('excerpts/compiler-builtins/libm/'):
            continue
        lines = [line.lstrip(' /*') for line in data.decode().splitlines()]
        if b'Sun Microsystems' in data:
            require('Permission to use, copy, modify, and distribute this software is freely granted, '
                    'provided that this notice is preserved.' in ' '.join(' '.join(lines).split()),
                    'Different Sun permission')
            if '1993' in lines[0]:
                require(any(line.startswith(('Developed at SunPro', 'Developed at SunSoft')) for line in lines),
                        'Different Sun attribution')
                groups['SunPro'].append(path)
            else:
                require('2004' in lines[0], 'Unreviewed Sun notice')
                variants.add('\n'.join(lines))
                groups[SUN].append(path)
        elif b'David Schultz' in data:
            groups['BSD-2-Clause'].append(path)
        else:
            require(b'Alexei Sibidanov' in data and b'SPDX-License-Identifier: MIT' in data, 'Unreviewed math input')
            groups['MIT'].append(path)
    require([len(v) for v in groups.values()] == [47, 4, 2, 2] and len(variants) == 2, 'Different math notices')
    return groups, dict(licenseId=SUN, name='Sun 2004 math permissions', extractedText='\n\n'.join(sorted(variants)))


def choices(packages, texts):
    """Select permissions by named source. Extra terms describe possible contributions, not instruction counts."""
    require(index(packages) == PACKAGES, 'Review changed manifests, source checksums or REUSE evidence')
    grants = {}
    for name in sorted(MIT):
        row = packages[name]
        declared = row.get('sourceGrant', row).get('license', row['declared'])
        require('MIT' in declared.replace('/', ' OR ').split(' OR '), 'No MIT option for ' + name)
        permission = 'LICENSE-MIT'
        if name in STD['REGISTRY']:
            permission = row['source'] + ('/LICENSE' if name == 'miniz_oxide' else '/LICENSE-MIT')
        grants[name] = dict(selected='MIT', notices=[permission])
    # Select Apache for gimli including the explicit rust-dwarf header.
    grants['gimli'] = dict(selected='Apache-2.0', notices=[
        packages['gimli']['source'] + '/LICENSE-APACHE', 'excerpts/vendor/gimli-0.34.0/src/constants.rs.1-16.txt'])
    grants['adler2']['notices'].append(packages['adler2']['source'] + '/LICENSE-0BSD')
    grants['hashbrown'].update(additions={'SwissTable port': 'Apache-2.0'}, companion='repository/' + NATIVE)
    grants['hashbrown']['notices'].append(packages['hashbrown']['source'] + '/LICENSE-APACHE')
    grants['core'].update(additions={'unicode_data.rs': 'Unicode-3.0'})
    grants['core']['notices'].extend(['licenses/Unicode-3.0.txt', 'excerpts/core/src/slice/memchr.rs.1-2.txt',
                                      'library/stdarch/LICENSE-MIT'])
    grants['std']['notices'].extend(['library/backtrace/LICENSE-MIT', 'excerpts/std/src/sync/mpmc/mod.rs.113-140.txt'])
    grants['std_detect']['notices'].append('library/stdarch/LICENSE-MIT')
    grants['windows-link'].update(sourceGrant=packages['windows-link']['sourceGrant'])
    math, reference = math_grants(texts)
    grants['compiler_builtins'] = dict(
        selected='MIT AND ' + LLVM, additions={'specialized-div-rem 1.0.0': 'Apache-2.0',
            'bundled libm': 'MIT AND BSD-2-Clause AND SunPro AND ' + SUN},
        notices=['library/compiler-builtins/LICENSE.txt', 'library/compiler-builtins/libm/LICENSE.txt',
                 'excerpts/compiler-builtins/compiler-builtins/src/probestack.rs.1-9.txt',
                 'llvm-3.9.0/compiler-rt/CREDITS.TXT', 'llvm-3.9.0/compiler-rt/LICENSE.TXT', 'LICENSE-APACHE'],
        mathExcerpts=math, specializedDivRemSha256=SPECIAL)
    require(grants.keys() == packages.keys() and all(path in texts for row in grants.values() for path in row['notices']),
            'Unaccounted Rust library or missing grant')
    return grants, reference


def accompanying(label, division, builtins, *, installed=None):
    require(sha(division) == DIVISION_SHA, 'Missing or changed accompanying BSD notice')
    if label == 'x64':
        builtins['additions']['UInt128 article and source'] = 'BSD-2-Clause'
        builtins['adaptation'] = dict(path=DIVISION, lines=[45, 47],
            sourceSha256='27f5bf70a35109f9d4e4e1ad1e8003aa17da5a1e436bf3e63a493d7528a3a566',
            zipSha256='c1869ed4cf5278725ccfca5bfcab6dae52ac8bc5a845be3bb27f5c1fa9c9f08d',
            member='UInt128/uint128_divmod.cpp',
            memberSha256='f85890983c6cf64f974f2610569d42b9b2d328acc2ed4b3e917ee5b62058f21e')
    if installed is not None:
        require(label == 'x64' and installed == division, 'Unexpected or different installed division notice')
        return dict(name=Path(DIVISION_NOTICE).name, sha256=sha(division), separateFromInstaller=False,
                    noticeArchivePath='repository/' + DIVISION_NOTICE, bsdClause2Applies=True,
                    condition='Keep the installed notice archive with the programs')
    return dict(name=Path(DIVISION_NOTICE).name, sha256=sha(division), separateFromInstaller=True,
                condition='Keep this material with the distribution', bsdClause2Applies=label == 'x64')


def delivery(coverage, expected):
    require(not coverage['noLiteralMatch'] and all(
        'repository/' + CREDITS in coverage['literalMatches'].get(key, []) for key in expected),
        'Rust credits were not verified in the package')


def _evaluate(std, label, role, record, runtime, native, division, *, overlay, installed=None):
    target, pinned = TARGETS[label]
    observed = std['targets'][label]
    source = observed['programs'][role]
    compiler = json.loads(record)
    require(std['pairedCompilerArtifacts'] is True and std['distributionApproved'] is False
            and std['rustCommit'] == STD['RUST']['commit'] and std['rustSrcSha256'] == STD['SOURCE']
            and observed['target'] == target and index(observed['librarySha256']) == pinned
            and observed['stdSha256'] == STD['PINS'][target.split('-')[0]], 'Different Rust target or source evidence')
    require(sha(record) == source['receiptSha256'] and compiler['revision'] == std['revision']
            and compiler['gnullvm']['replaySha256'] == source['sha256'], 'Different application evidence')
    libraries = STD['link_inputs'](compiler, target, APPS[role], observed['librarySha256'])
    require(source['libraries'] == libraries, 'Different selected Rust libraries')
    texts = originals(runtime, native, std['notices'])
    coverage = observed['coverage']
    if not overlay:
        delivery(coverage, std['notices'])
    grants, reference = choices(std['packages'], texts)
    for name, row in grants.items():
        package = std['packages'][name]
        row.update(archive=libraries[name], sha256=observed['librarySha256'][libraries[name]],
                   source=package['source'], version=package['version'], declared=package['declared'])
    companion = accompanying(label, division, grants['compiler_builtins'], installed=installed)
    return dict(revision=std['revision'], program=APPS[role], imageSha256=source['sha256'], target=target,
                runtimeCreditsSha256=sha(runtime), nativeSupplementSha256=sha(native),
                delivery='rehearsal' if overlay else 'paired package', libraries=grants,
                projectCredits=['COPYRIGHT', 'library/COPYRIGHT-excerpts.txt'], extractedLicenses=[reference],
                accompanyingNotice=companion, openSourceComparisons=[], distributionApproved=False)


def selection(std, label, role, record, runtime, *, native, division, installed=None):
    """The installer observer verifies the portable and installed programs and notice ZIP before this call."""
    return _evaluate(std, label, role, record, runtime, native, division, overlay=False, installed=installed)


def rehearsal(archive, report, revision):
    """Keep the original receipts and notice coverage. Compare new credit bytes from a named Git commit."""
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Use the full credit revision')
    raw = report.read_bytes()
    require(sha(raw) == BASE_REPORT, 'Expected paired af03720d report')
    std = json.loads(raw)

    def blob(path):
        return subprocess.check_output(['git', '--no-replace-objects', 'show', revision + ':' + path], cwd=HERE)

    runtime, native = blob(CREDITS), blob(NATIVE)
    division = (STD['ROOT'] / DIVISION_NOTICE).read_bytes()
    targets = {}
    with ZipFile(archive) as qa:
        for label in TARGETS:
            name = 'windows-compiler-' + label + '-' + std['revision'] + '.zip'
            data = STD['read_member'](qa, 'archives/' + name)
            require(sha(data) == std['targets'][label]['archives'][name], 'Wrong compiler archive')
            with ZipFile(BytesIO(data)) as compiler:
                targets[label] = {}
                for role, receipt in [('desktop', 'compiler.json'), ('worker', 'build.json')]:
                    record = STD['read_member'](compiler, 'prototype-' + role + '/' + receipt)
                    targets[label][role] = _evaluate(std, label, role, record, runtime, native, division, overlay=True)
    return dict(creditRevision=revision, originalRevision=std['revision'], targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='original af03720d private QA ZIP')
    parser.add_argument('report', type=Path, help='original paired windows-rust-std.json')
    parser.add_argument('revision', help='full Git commit containing the new runtime credits')
    print(json.dumps(rehearsal(**vars(parser.parse_args())), indent=2, sort_keys=True))
