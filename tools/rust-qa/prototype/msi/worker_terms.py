"""Trace the Windows workers' bundled SQLite, Rust declarations and ring notices."""
import argparse
from pathlib import Path
import json
import re
import shlex
import struct
import subprocess
import sys
import tarfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from installer_terms import NAMED_REVISION
from license_review import WORKER, digest, encode, require
from rebuild_imports import ROOT

CACHE = ROOT / 'artifacts/rust/cargo-home/registry/cache/ifw-originals'
SQL = 'libsqlite3-sys-0.40.0'
RING = 'ring-0.17.14'
CRATES = {
    SQL: 'b06e69070b7e12262b0cd90832f0a7396f142a2b330181255562decf9f0c6215',
    RING: 'a4689e6c2294d81e88dc6261c768b63bc4fcdb852be6d1352498b114f61383b7',
}
BINDINGS = 'sqlite3/bindgen_bundled_version.rs'
BINDINGS_SHA = 'a25057a06d8cb5053a61c8f0ff746cc3d81b3bd778fbd3199ba12c8a6ee2945d'
AMALGAMATION = 'sqlite3/sqlite3.c'
RBU = ('rbuDeltaGetInt', 'rbuDeltaChecksum', 'rbuDeltaApply', 'rbu_fossil_delta')
ARCH = {'x64': 'x86_64', 'arm64': 'aarch64'}
OBJECTS = {
    'x64': '3613b3dc80589c7c8e0c30446f9c70e4dc6077d1a87154418c074623252b7df2',
    'arm64': 'dc0da716ae99a583fe79b9f484f4098c1f1eb17658afeb773dcee6294e7467c2',
}
ATTRIBUTIONS = {
    'x64': '710459abf57618d39ec99884490cd2e2927c2a417c64376610fbb79c53ac9387',
    'arm64': '3656c9b5154dc77ac5dd5f0c69725237469e1eb2433ff7bbcc8607a8b213c31b',
}
# At d20952e9 the six COFF spans moved together beyond the original
# search window. Use the measured displacement only for the exact PE.
REVIEWED_SHIFTS = {
    '77e5987a6d7544d5f363c91feef3e4ad87f532c25b385213e12435e0ce1021ab': 193856,  # x64
    '7904bb65f9eceb57b424c3c801a3d5ca0ed409dfc9ea059efc2318ee6f963b8f': 95828,   # ARM64
}
# The longest relocation-free span in each named SQLite function. Recompute
# with --probe before accepting any new COFF member or executable layout.
# Name, PE file offset, section-relative offset, byte count and SHA-256.
SPANS = {
    'x64': [
        ('sqlite3_serialize', 5656066, 482, 205, '24368aac4a66bfa7a09d520070bc4f69fecfb9aad04d715277b452c70b5827d7'),
        ('sqlite3_step', 5659166, 1950, 385, 'e2dba9f977d3cf2c5872cdeff305167456de46bc029fcb8671cc9b50e5069a76'),
        ('sqlite3_exec', 5666925, 1805, 144, '0af1d939869fbf79a132a7d56d5d764d02c738e1be0793a67e909d4499486f20'),
        ('sqlite3_backup_init', 5669868, 428, 57, 'c22d9559346dbfc8bd929d457fa43a7dfc3a244e2ddb569f201aeb40a643c9b8'),
        ('sqlite3AtoF', 5742220, 140, 460, '351ce1277b8aeebd20efc5eb34eb821e78476f9d6332533932855296b028eecb'),
        ('sqlite3Fp10Convert2', 5747393, 417, 244, '1ac17bdf316002bc13b3988bd5976ed7fa9b0f61d87d81cf2fe122e03a56b66f'),
    ],
    'arm64': [
        ('sqlite3_serialize', 4883796, 216, 164, '8a6f33cf5f2092ae6b15299d756b765e5a863be392506619fae19acfb8b07838'),
        ('sqlite3_step', 4890468, 5304, 304, 'b00a25301ce195025d083a09728e7e056523caeddda03fd7608eec4815a9e117'),
        ('sqlite3_exec', 4894064, 1140, 152, 'c4f47bde77ca5cb0e001f7383f4f92e39400902312a8f339df6825a23da62f51'),
        ('sqlite3_backup_init', 4897248, 0, 84, '8a6e0b5c1fc67bf0a3a8213840d022713597f0e7145824cac90b74c7d3fb411d'),
        ('sqlite3AtoF', 4969432, 132, 488, '453b369dc7af3a7fda4d6d640cd87768bd87b82d2ad5d975a2a1107385172c51'),
        ('sqlite3Fp10Convert2', 4974712, 388, 196, 'd3c904d35607e614db7ecd613ae994eb01b6b5005153d2ca159549f8f2b29b3d'),
    ],
}


def original(crate):
    """Read the exact locked source files in memory without extraction."""
    from io import BytesIO

    data = (CACHE / (crate + '.crate')).read_bytes()
    require(digest(data) == CRATES[crate], 'Different crate ' + crate)
    with tarfile.open(fileobj=BytesIO(data), mode='r:gz') as archive:
        return {member.name.split('/', 1)[1]: archive.extractfile(member).read()
                for member in archive if member.isfile()}


def features(compiler, label):
    units = compiler['compilerUnits']
    target = ARCH[label] + '-pc-windows-gnullvm'
    require(units['target'] == target and units['binary'] == WORKER, 'Different worker target')
    for crate, expected in {
        'libsqlite3-sys v0.40.0': ['bundled', 'bundled_bindings', 'cc', 'default',
                                   'min_sqlite_version_3_45_3', 'pkg-config', 'vcpkg'],
        'ring v0.17.14': ['alloc', 'default', 'dev_urandom_fallback'],
        'rusqlite v0.43.0': ['backup', 'bundled', 'modern_sqlite', 'serialize'],
    }.items():
        rows = [u for u in units['units'] if u['package'] == crate and u['kinds'] == ['lib']]
        require(len(rows) == 1 and rows[0]['compiledFor'] == [target] and rows[0]['features'] == expected,
                'Review changed worker features for ' + crate)


def in_image(image, spans):
    """Confirm a unique, complete, unrelocated code span for each assessed function."""
    # Revision-dependent Rust code can move the group. Require the exact
    # same displacement across all six spans and all intervening distances.
    _, start, _, length, expected = spans[0]
    reviewed = REVIEWED_SHIFTS.get(digest(image))
    candidates = range(-65536, 65537, 4) if reviewed is None else (reviewed,)
    shifts = [n for n in candidates if 0 <= start + n <= len(image) - length
              and digest(image[start + n:start + n + length]) == expected]
    require(len(shifts) == 1, 'Review changed or ambiguous SQLite attribution')
    rows = {}
    for name, pos, relative, size, sha in spans:
        pos += shifts[0]
        data = image[pos:pos + size]
        require(len(data) == size and digest(data) == sha and image.count(data) == 1,
                'Review changed or ambiguous SQLite attribution for ' + name)
        rows[name] = dict(fileOffset=pos, sectionOffset=relative, bytes=size, sha256=sha)
    return rows


def sqlite(label, image, sql, member):
    require(digest(sql[AMALGAMATION]) == member['candidateSha256']
            and member['memberSha256'] == OBJECTS[label] and not member['exactObject'],
            'Review SQLite compiler inputs and repeat both preprocessing controls')
    require(digest(sql[BINDINGS]) == BINDINGS_SHA
            and b'include!(concat!(env!("OUT_DIR"), "/bindgen.rs"))' in sql['src/lib.rs']
            and b'super::copy_bindings(lib_name, "bindgen_bundled_version", out_path)' in sql['build.rs'],
            'Changed SQLite bindings')
    for name in RBU:
        require(name.encode() in sql[AMALGAMATION] and name.encode() not in image, 'Review SQLite RBU')
    matches = in_image(image, SPANS[label])
    for name in matches:
        if name.startswith('sqlite3_'):
            require(sql[BINDINGS].count(b'pub fn ' + name.encode() + b'(') == 1,
                    'Missing bundled declaration for ' + name)
    return dict(memberSha256=member['memberSha256'], bindingsSha256=BINDINGS_SHA, codeSpans=matches,
                bindings='MIT', amalgamation='blessing', fpfmtNotice='BSD-3-Clause',
                excludedRbuSourceNotice='LicenseRef-Fossil-BSD2')


def header(source, ranges, texts):
    """Compare every selected attribution, including credits separate from the grant."""
    require(digest(source) == ranges['sha256'], 'Different ring credit source')
    excerpts = []
    for span in ranges['ranges']:
        pos, count, sha = span['start'], span['bytes'], span['sha256']
        excerpt = texts.read('source-notices/' + sha + '.txt')
        require(pos >= 0 and count == len(excerpt) and digest(excerpt) == sha
                and source[pos:pos + count] == excerpt, 'Different installed ring credit')
        excerpts.append(excerpt)
    first = excerpts[0]
    if b'Licensed under the Apache License, Version 2.0' in first:
        return 'Apache-2.0'
    require(b'Permission to use, copy, modify, and/or distribute' in first, 'Review ring header')
    return 'ISC'


def ring_terms(label, members, texts, ring):
    """Bind the reviewed generator names, original ranges and installed texts to native objects."""
    record = json.loads(texts.read('manifest.json'))['packages']['ring v0.17.14']
    attrs, rows = {}, {}
    for name, member in members.items():
        path = member['candidate']
        if path == AMALGAMATION:
            continue
        source = member['generator'] or path
        require(digest(ring[path]) == member['candidateSha256']
                and (path.endswith('.c') or record['ringTargetSelection']['generatedFrom'][path] == source),
                'Different native source for ' + name)
        attrs[source] = record['sourceAttributions'][source]
        primary = header(ring[source], attrs[source], texts)
        rows[name] = dict(creditSource=source, sourceHeader=primary)
        if source.endswith('/aesv8-gcm-armv8.pl'):
            rows[name]['additionalNotice'] = 'BSD-3-Clause'
        if source.endswith('/curve25519.c') or '/vpaes-' in source:
            rows[name]['donorDeclaration'] = 'LicenseRef-ring-public-domain'
        if source == 'crypto/poly1305/poly1305.c':
            rows[name]['donorCredit'] = 'Andrew Moon, public domain'
    require(digest(encode(attrs)) == ATTRIBUTIONS[label], 'Review changed ring attribution set')
    return dict(objects=rows, sources=len(attrs), attributionRanges=sum(len(a['ranges']) for a in attrs.values()),
                attributionSha256=ATTRIBUTIONS[label])


def worker_notices(label, compiler, image, texts):
    """Match all Cargo associations, supplemental terms and the actual dictionary bytes."""
    from windows_attributions import VENDOR

    packages = json.loads(texts.read('manifest.json'))['packages']
    names = {u['package'] for u in compiler['compilerUnits']['units']}
    rows = {k: packages[k]['notices'] for k in names}
    files = {path: digest(texts.read(path)) for path in {p for paths in rows.values() for p in paths}}
    expected = {
        'x64': '07b7c2ba14e1747b4d03d855b375616cf896a2531af34471105ddd8e870bcab1',
        'arm64': '0bffcb45127e83edd35d49d406dfa71ef689f96e62d79fdb53111c5988058fdb',
    }
    require(digest(encode([files, rows])) == expected[label], 'Review changed worker notice assignments')
    supplements = {name: digest(texts.read('repository/rust/audit/notices/' + name)) for name in (
        'data-17.md', 'data-followup.md', 'data-resolution.md', 'data-supplement.md',
        'dictionary-followup.md', 'libc-resolution.md', 'native-supplement.md', 'portable-source-credits.md',
        'ports-supplement.md', 'ports-followup.md', 'ports-17.md', 'reconstructed-supplement.md',
        'reduced-sources.md', 'ports-resolution.md')}
    require(digest(encode(supplements)) == '422d6288afe4cddcdb9b42d073c1783681fb2a2101938ce59b753be25faa6332',
            'Different supplementary terms')
    raw = (ROOT / VENDOR / 'brotli-decompressor-6.4.2/src/dictionary/mod.rs').read_bytes()
    source = raw.split(b'pub static kBrotliDictionary: [u8; 122784] =', 1)[1].split(b'];', 1)[0]
    dictionary = bytes(int(v, 16) for v in re.findall(rb'0x[0-9a-fA-F]{2}', source))
    require(digest(dictionary) == '20e42eb1b511c21806d4d227d07e5dd06877d8ce7b3a817f378f313653f35c70'
            and image.count(dictionary) == 1, 'Different Brotli dictionary')
    # Corroboration only. See the separate source and compilation checks.
    for marker in (b'wwW.tESt.fr', b'multipath_aead_test', b'There are four distinct formats',
                   b'origin-form', b'Contributor Covenant'):
        require(marker not in image, 'Review worker test and documentation inputs')
    return dict(cargoPackages=len(names), notices=len(files), associations=sum(map(len, rows.values())),
                noticeIndexSha256=expected[label], supplements=supplements,
                dictionary=dict(fileOffset=image.index(dictionary), bytes=len(dictionary), sha256=digest(dictionary)))


def review(label, image, compiler, native, texts):
    """Use only with the checked PE, compiler record, rebuilt native members and installed ZIP."""
    require(digest(image) == compiler['sha256'], 'Different Windows worker')
    features(compiler, label)
    sql, ring = original(SQL), original(RING)
    receipts = {}
    for crate, files, paths in (
        (SQL, sql, ['LICENSE', 'sqlite3/sqlite3.h']),
        (RING, ring, ['LICENSE-BoringSSL', 'LICENSE-other-bits', 'src/polyfill/once_cell/LICENSE-APACHE',
                      'src/polyfill/once_cell/LICENSE-MIT', 'third_party/fiat/LICENSE']),
    ):
        for path in paths:
            key = 'crates/' + crate + '/' + path
            require(texts.read(key) == files[path], 'Different installed grant ' + key)
            receipts[key] = digest(files[path])
    for name, expected in (
        ('native-followup.md', '6664bed012b751c19e5d7134b3c1b67886c195ba9e04ca21b714b35357a0d017'),
        ('math-resolution.md', 'e9335e1add1072d3885bf26bde85653ecbd4774314678568e22107be4f021c80'),
        ('ring-0.17.14-fiat-AUTHORS', 'ad74c036a6afaedc418fed65f171c877c2f74a4c70938a03930aa11c98a20508'),
    ):
        key = 'repository/rust/audit/notices/' + name
        require(digest(texts.read(key)) == expected, 'Different installed supplement ' + name)
        receipts[key] = expected
    member, = [r for r in native.values() if r['candidate'] == AMALGAMATION]
    return dict(sqlite=sqlite(label, image, sql, member), ring=ring_terms(label, native, texts, ring),
                installedNotices=receipts, delivery=worker_notices(label, compiler, image, texts))


def longest(data, sites):
    """Exclude complete four-byte relocation fields, even for ARM bitfield relocations."""
    sites = sorted(sites)
    pieces = []
    pos = 0
    for site in [*sites, len(data)]:
        require(pos <= site <= len(data), 'Overlapping or truncated COFF relocation')
        pieces.append((pos, data[pos:site]))
        pos = site + 4
    return max(pieces, key=lambda p: len(p[1]))


def verify_object(label, obj):
    """Independently recover the pinned spans from the exact Clang COFF member."""
    require(digest(obj) == OBJECTS[label], 'Different SQLite COFF')
    machine, count, _, symbols, entries = struct.unpack_from('<HHIII', obj)
    require(machine == (0x8664 if label == 'x64' else 0xaa64), 'Wrong COFF architecture')
    strings = symbols + 18 * entries
    spans = {'.text$' + name: (relative, size, sha) for name, _, relative, size, sha in SPANS[label]}
    for i in range(count):
        pos = 20 + i * 40
        field = obj[pos:pos + 8].rstrip(b'\0')
        if not field.startswith(b'/'):
            continue
        start = strings + int(field[1:])
        name = obj[start:obj.index(0, start)].decode()
        if name not in spans:
            continue
        size, raw, table, _, n = struct.unpack_from('<IIIIH', obj, pos + 16)
        sites = []
        for off, _, kind in struct.iter_unpack('<IIH', obj[table:table + 10*n]):
            require(kind in ({4} if label == 'x64' else {3, 4, 6, 7}), 'New COFF relocation')
            sites.append(off)
        relative, block = longest(obj[raw:raw + size], sites)
        require(spans.pop(name) == (relative, len(block), digest(block)), 'Changed COFF span ' + name)
    require(not spans, 'Missing COFF sections')


def controls(normal, enabled):
    """A missing RBU symbol is informative only with a positive control on the same target."""
    for name in RBU:
        require(name.encode() not in normal and name.encode() in enabled, 'SQLite RBU control ' + name)
    for name in (b'sqlite3AtoF', b'sqlite3Fp10Convert2'):
        require(name in normal and name in enabled, 'Missing SQLite decimal conversion')
    return dict(defaultSha256=digest(normal), withRbuSha256=digest(enabled))


def probe(inputs, without_headers=None):
    """Repeat the SQLite controls in the worker build sandbox. No target binary runs."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'offline/windows'))
    try:
        from mingw_grants import EMPTY
        import worker_native_sources as native
    finally:
        sys.path.pop(0)
    flags = {
        'x64': '33de9da9c3ffd9231f56ef48bc44f1bada071fc1e5440ebc1602931a386e8d67',
        'arm64': '28e12354d6d9a821ae1faa9a8d18419a41f09078146c639b095a792e2aad41a0',
    }
    result = {}
    with native.private(native.WORK):
        native.prepare(inputs)
        if without_headers:
            require(re.fullmatch('[a-f0-9]{40}', without_headers), 'Expected a full package revision')
            llvm = native.WORK / 'llvm'
            (llvm / 'generic-w64-mingw32/include/stdarg.h').unlink()
            for path in EMPTY:
                (llvm / path).unlink()
                (llvm / path).touch()
        for label, arch in ARCH.items():
            name = 'ifw-' + without_headers if without_headers else 'sqlite-review'
            with native.private(Path('/tmp') / (name + '-' + label)) as stage:
                crate = stage / native.SOURCES / SQL
                build = native.build(stage, arch) / 'libsqlite3-sys'
                log, = build.glob('*/run/stdout')
                out = log.parent.parent / 'out'
                dep, = build.glob('*/out/libsqlite3_sys-*.d')
                rule = dep.read_text().splitlines()[0].split(': ', 1)[1]
                binding = out / 'bindgen.rs'
                require(str(binding) in rule.split() and native.sha(binding) == BINDINGS_SHA
                        and binding.read_bytes() == (crate / BINDINGS).read_bytes(), 'Different bindgen input')
                obj, = out.glob('*-sqlite3.o')
                verify_object(label, obj.read_bytes())
                compiler = native.WORK / 'llvm/bin' / (arch + '-w64-mingw32-clang')
                args, = [shlex.split(line.removeprefix('running: ')) for line in log.read_text().splitlines()
                         if line.startswith('running: ') and AMALGAMATION in line and str(obj) in line]
                options = args[1:-4]
                require(args[0] == str(compiler) and digest(encode(options)) == flags[label]
                        and args[-4:] == ['-o', str(obj), '-c', AMALGAMATION], 'Different SQLite command')
                command = [compiler, *options, AMALGAMATION, '-E', '-P']
                extra = ['-DSQLITE_ENABLE_RBU', '-DRBU_ENABLE_DELTA_CKSUM=1']
                check = controls(subprocess.check_output(command, cwd=crate),
                                 subprocess.check_output(command + extra, cwd=crate))
                result[label] = dict(memberSha256=native.sha(obj), bindingsSha256=native.sha(binding),
                                     verifiedSections=len(SPANS[label]), **check)
                if without_headers:
                    members = {}
                    for directory in (build, build.parent / 'ring'):
                        for file in directory.glob('*/out/*.o'):
                            require(file.name not in members, 'Duplicate object')
                            members[file.name] = native.sha(file)
                    result[label]['compiled'] = members
    if without_headers:
        return dict(revision=without_headers, omitted='generic-w64-mingw32/include/stdarg.h',
                    replacedWithEmpty=sorted(EMPTY), targets=result, distributionApproved=False)
    return result


GENERATED = {
    'libsqlite3-sys/bindgen.rs': BINDINGS_SHA,
    'serde/private.rs': 'edaefc31eb178d1c82d9ab94c18a374316f8ff13ad55147cc631698dc9498162',
    'serde_core/private.rs': '899563ce84b59b13cd7036e25f7897c1e730906f62a43aff14472d11c4229f34',
    'thiserror/private.rs': 'f7906d652f9ff9cfb6ba31b096ffc511c7fb98ee44614c10d6fe41ad533bdc0c',
}
FIXED = Path('/home/runner/work/_temp/gnu-build')


def captured(work, compiler, arch):
    """Use LLD's original worker files even if the desktop build replaced a Cargo output."""
    libraries, runtime = {}, {}
    with tarfile.open(work / (arch + '-worker/link.tar'), 'r:') as tar:
        for member in tar:
            if not member.name.endswith('.rlib'):
                continue
            path = Path('/' + member.name.split('/', 1)[1]).relative_to(FIXED)
            name = path.name
            require(name not in libraries and name not in runtime, 'Duplicate worker library')
            sha = digest(tar.extractfile(member).read())
            require(compiler['gnullvm']['inputs'].get(name) == sha, 'Different linked library ' + name)
            if path.parts[0] == 'sysroot':
                runtime[name] = sha
            else:
                libraries[name] = sha
    require(len(runtime) == 20 and libraries.keys() | runtime.keys()
            == {n for n in compiler['gnullvm']['inputs'] if n.endswith('.rlib')}, 'Incomplete link record')
    return libraries, runtime


def dependency_files(work, stage, target, manifest, dep):
    """Return file names relative to the owning crate. Never expose absolute build paths."""
    import os
    from windows_attributions import GUI, VENDOR

    def source_path(path):
        path = Path(os.path.normpath(path))
        if path.is_relative_to(FIXED / 'vendor'):
            local = path.relative_to(FIXED / 'vendor')
            base = GUI if local.parts[0] == 'windows_aarch64_gnullvm-0.52.6' else VENDOR
            return Path(base) / local
        return path.relative_to(stage)

    expected = source_path(manifest).parent
    original = dep.read_bytes()
    inputs = original.decode().splitlines()[0].split(': ', 1)[1].split()
    generated, sources = {}, {}
    shared = False
    for name in inputs:
        path = Path(name)
        require('\\' not in name, 'Unexpected rustc input')
        out = FIXED / 'target' / target / 'release/build'
        if path.is_relative_to(out):
            rel = path.relative_to(out)
            require('..' not in rel.parts and len(rel.parts) == 4 and rel.parts[2] == 'out',
                    'Unexpected generated file')
            key = rel.parts[0] + '/' + rel.name
            sha = digest((work / path.relative_to(FIXED)).read_bytes())
            require(GENERATED.get(key) == sha, 'Different generated source ' + key)
            generated[key] = sha
        else:
            local = source_path(stage / 'rust' / path)
            # Shared compilations may leave the desktop registry path in .d.
            # Compare that exact file with the worker's own source tree.
            if local.is_relative_to(expected):
                rel = local.relative_to(expected)
            else:
                rel = local.relative_to(Path(GUI) / expected.name)
                require(expected.parent == Path(VENDOR)
                        and (ROOT / local).read_bytes() == (ROOT / expected / rel).read_bytes(),
                        'Different shared Cargo input')
                shared = True
            sources[str(rel)] = digest((ROOT / local).read_bytes())
    return dict(files=sorted(sources), filesSha256=digest(encode(sources)), generated=generated,
                depInfoSha256=digest(original), sharedRegistryPaths=shared)


def rust_inputs(work, receipt):
    """Record all worker library and binary inputs from the independent fixed-path rebuild."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    try:
        from portable_units import from_messages
    finally:
        sys.path.pop(0)
    raw = receipt.read_bytes()
    compiler = json.loads(raw)
    target = compiler['target']
    label, = (k for k, v in ARCH.items() if v + '-pc-windows-gnullvm' == target)
    arch = ARCH[label]
    stage = Path('/tmp') / ('ifw-' + compiler['revision'] + '-' + label)
    cargo = (work / (arch + '-worker/cargo.jsonl')).read_bytes()
    require(from_messages(cargo, target, WORKER) == compiler['compilerUnits'], 'Different worker compilation')
    release = Path('target') / target / 'release'
    require(digest((work / release / WORKER).read_bytes()) == compiler['sha256'], 'Different worker output')
    linked, runtime = captured(work, compiler, arch)
    result = {}
    for message in map(json.loads, cargo.splitlines()):
        if message['reason'] != 'compiler-artifact':
            continue
        filename = Path(message['filenames'][0])
        if not filename.is_relative_to(FIXED / release):
            continue
        if message['target']['kind'] == ['bin']:
            dep, = (work / release / 'build/immich-folder-watch').glob('*/out/immich_folder_watch_worker.d')
            key = WORKER
            info = {}
        else:
            rel = filename.relative_to(FIXED / release / 'build')
            require(len(rel.parts) == 4 and '..' not in rel.parts and filename.suffix == '.rlib',
                    'Unexpected Cargo library path')
            version = message['package_id'].rsplit('#', 1)[1].rsplit('@', 1)[-1]
            key = rel.parts[0] + ' v' + version
            dep = work / release / 'build' / rel.parent / (filename.stem.removeprefix('lib') + '.d')
            info = dict(archive=filename.name, linkedSha256=linked.pop(filename.name, None))
        require(key not in result, 'Duplicate Rust input ' + key)
        result[key] = dict(dependency_files(work, stage, target, message['manifest_path'], dep), **info)
    require(not linked, 'Missing worker compilation units')
    return dict(revision=compiler['revision'], target=target, workerSha256=compiler['sha256'],
                compilerSha256=digest(raw), runtime=runtime, units=result, distributionApproved=False)


# Keep the entire source worksheet in the companion evidence. Only parts of
# these archives are target inputs. The combined work has its own license.
WORKER_SOURCES = {
    'x64': 'e93829b2c4a7994584e1e56067da6ecdc9e4400595cb7dafe201d27a83ee6ded',
    'arm64': '06d11568dfb033c36a6160fc8c9ce6f315df20c1ccdbb28e1501521ebfdf7d8c',
}
CARGO = {
    'x64': '26fd22d2f6cd062a45bf87f819c0a8799f415806a8b009fce5d08294704a5c47',
    'arm64': 'e04fcc192e61706a2ad0ec02d57cfea21ae0634243c9ab366e9c4197aa936f6a',
}
HEADERS = 'f83969d2028062d7fc60292b17c2e5eb4dfea3c6e9ebf3d20403b642dd158264'
REVISION = '35097ab0763ca096a4f72f31693caed26507bf6c'
MINIMAL_WIX = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
EVIDENCE = {
    NAMED_REVISION: {
        'x64': '607900e442286c25294906a1a3185af0027515f714dff2d625d77e8a8af5d886',
        'arm64': '69914f0fa7c96bcebde999279ef8150190cf8a6f237c8fa397eac862dc68ff66',
        'headers': 'abb2983343ef13757f75c5be640c23115606da88329219ccb71c561c591ca442',
    },
    REVISION: dict(CARGO, headers=HEADERS),
    MINIMAL_WIX: {
        'x64': '447a285f123606302469ba5b48fc9e1cc5ed6138357e6c1ecbeda661401bae9e',
        'arm64': 'd7bd841c8035ef4c3defd3dec5b902b9e64039813b0e9119d80dfd09b2b7d477',
        'headers': '55a3ae1f392abb1abc62391edc5afc8e6a095631afa8d880a407e75497966b72',
    },
}


def evidence(revision):
    require(revision in EVIDENCE, 'Unreviewed worker revision')
    return EVIDENCE[revision]


def header_control(label, objects, control):
    """Match every retained compiled C/assembly member. NASM objects came directly from ring."""
    compiled = [r for r in objects if (r['library'] or '').endswith('.rlib')
                and not r['object'].endswith('-nasm.o')]
    require(len({r['object'] for r in compiled}) == len(compiled) == (13 if label == 'x64' else 21)
            and all(control.get(r['object']) == r['objectSha256'] for r in compiled),
            'Changed worker member in the header control')
    return len(compiled)


def cargo_evidence(label, compiler, decisions, report, rust_runtime, headers):
    """Bind the host/target split and the 20 sysroot inputs to the installed worker."""
    pins = evidence(compiler['revision'])
    require(digest(encode(report)) == pins[label] and digest(encode(headers)) == pins['headers']
            and report['revision'] == headers['revision'] == compiler['revision']
            and report['workerSha256'] == rust_runtime['imageSha256'] == compiler['sha256']
            and report['compilerSha256'] == digest(encode(compiler)), 'Different worker compilation evidence')
    compiled = header_control(label, compiler['gnullvm']['objects'], headers['targets'][label]['compiled'])
    runtime = {r['archive']: r['sha256'] for r in rust_runtime['libraries'].values()}
    require(report['runtime'] == runtime and len(runtime) == 20, 'Different worker sysroot')
    units = compiler['compilerUnits']['units']
    terms = {u['package']: decisions[u['package']]['terms'] for u in units}
    require(digest(encode(terms)) == WORKER_SOURCES[label], 'Review worker grant choices')
    target = {u['package'] for u in units if compiler['target'] in u['compiledFor']}
    files = report['units']
    require(files.keys() == target | {WORKER}, 'Incomplete target evidence')
    linked = {files[k]['archive']: files[k]['linkedSha256'] for k in target if files[k]['linkedSha256']}
    missing = sorted(k for k in target if not files[k]['linkedSha256'])
    expected = ['adler2 v2.0.1', 'libc v0.2.191']
    if label == 'arm64':
        expected.append('windows_aarch64_gnullvm v0.52.6')
        require(compiler['gnullvm']['inputs']['libwindows.0.52.0.a']
                == 'cd18bd02383f76d06385b08252519dc0244b56db48f40ac3f5a30dbc376156bc',
                'Different ARM64 import library')
    require(missing == expected and not linked.keys() & runtime.keys()
            and linked | runtime == {k: v for k, v in compiler['gnullvm']['inputs'].items()
                                     if k.endswith('.rlib')}, 'Review worker libraries')
    generated = {p: sha for r in files.values() for p, sha in r['generated'].items()}
    require(generated == GENERATED, 'Changed build script outputs')
    return dict(cargoLibraries=len(target), linkedCargoArchives=len(linked), absentCargoArchives=missing,
                hostOnly=sorted(terms.keys() - target), sourceTermsSha256=WORKER_SOURCES[label],
                sharedRegistryPaths=sorted(k for k in files if files[k]['sharedRegistryPaths']),
                dependencyFiles=sum(len(r['files']) for r in files.values()), generated=generated,
                sysrootArchives=len(runtime), nativeHeaderControls=compiled, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--probe', type=Path, help='Pinned toolchain archive directory')
    mode.add_argument('--rust', type=Path, nargs=2, metavar=('BUILD', 'RECEIPT'),
                      help='Rebuilt gnu-build directory and worker build.json')
    parser.add_argument('--without-headers', metavar='REVISION', help='Repeat --probe with the header controls')
    args = parser.parse_args()
    require(not args.without_headers or args.probe, 'Header control requires --probe')
    sys.stdout.buffer.write(encode(probe(args.probe, args.without_headers) if args.probe else rust_inputs(*args.rust)))
