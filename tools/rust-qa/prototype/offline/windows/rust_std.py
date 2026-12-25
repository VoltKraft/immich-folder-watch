"""Observe Windows Rust library inputs and produce a separate private notice supplement."""
import argparse
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
import tomllib
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[5]
PINS = json.loads((ROOT / 'tools/rust-qa/prototype/gnullvm-inputs.json').read_bytes())['std']
RUST = json.loads((ROOT / 'rust/toolchain-inputs.json').read_bytes())
SOURCE = '107afa7819b500c573b21a160b08f1a20bc2dfd99550717e1ffbbdb09da7ec6e'
DOCS = {'COPYRIGHT-library.html': '626556344c12679d7cab2c1aa2ce80de01937b62c2c88c62f0650a469be18799',
        'licenses/Unicode-3.0.txt': 'f5062c9a188d81dfe66b56db4182dcf9e4b17c0d9b0d311a8e20b3a1b075c443'}
REGISTRY = set('addr2line adler2 cfg-if gimli hashbrown libc memchr miniz_oxide object rustc-demangle'.split())
LOCAL = {name: name for name in ('alloc', 'core', 'panic_unwind', 'rustc-std-workspace-alloc',
                                'rustc-std-workspace-core', 'std', 'std_detect', 'unwind')}
LOCAL.update({'compiler_builtins': 'compiler-builtins/compiler-builtins', 'windows-link': 'windows_link'})
LIBRARIES = {name.replace('-', '_'): name for name in REGISTRY | LOCAL.keys()}
# Inclusive comment lines in the authenticated Rust source component.
EXCERPTS = {
    'std/src/sync/mpmc/mod.rs': (113, 140),
    'core/src/slice/memchr.rs': (1, 2),
    'vendor/gimli-0.34.0/src/constants.rs': (1, 16),
    'compiler-builtins/compiler-builtins/src/probestack.rs': (1, 9),
    'compiler-builtins/libm/src/math/exp2.rs': (1, 25),
    'compiler-builtins/libm/src/math/exp2f.rs': (1, 25),
    'compiler-builtins/libm/src/math/cbrt.rs': (1, 5),
    'compiler-builtins/libm/src/math/hypot.rs': (1, 6),
}
NOTES = b"""Rust 1.100.0 standard library for Windows GNU LLVM

Private review material. Keep the receipt and supplement together.
The archive covers all 20 Rust target libraries passed to each final
link, including their listed source-level exceptions. Individual files
and functions can be discarded or inlined. Check provenance and
redistribution conditions before external use.

Use the upstream COPYRIGHT and LICENSE files together. Keep the
additional permissions under library/ and the exact source excerpts
under excerpts/. The bundled windows-link 0.0.0 is a Rust source-tree
substitute. The Rust compiler-builtins terms include the LLVM exception.
See also the Unicode notice for core and the Crossbeam grant for mpmc.
The accompanying JSON identifies the source paths and original archives.
"""


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def authenticated(path, pin, prefix):
    """Check compressed bytes before reading any member. Never extract a filesystem tree."""
    with path.open('rb') as stream:
        require(file_digest(stream, 'sha256').hexdigest() == pin, 'Wrong Rust archive ' + path.name)
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r|xz') as archive:
            for entry in archive:
                if entry.isfile() and entry.name.startswith(prefix):
                    yield entry.name[len(prefix):], archive, entry


def target_files(path, target):
    arch = target.split('-')[0]
    root = 'rust-std-1.100.0-' + target + '/'
    folder = f'rust-std-{target}/lib/rustlib/{target}/lib/'
    libraries, notices = {}, {}
    commit = None
    for name, archive, entry in authenticated(path, PINS[arch], root):
        if name in ('LICENSE-MIT', 'LICENSE-APACHE', 'COPYRIGHT'):
            notices[name] = archive.extractfile(entry).read()
        if name == 'git-commit-hash':
            commit = archive.extractfile(entry).read().decode().strip()
        if name.startswith(folder) and name.endswith('.rlib'):
            libraries[name[len(folder):]] = file_digest(archive.extractfile(entry), 'sha256').hexdigest()
    require(len(libraries) == 28 and len(notices) == 3 and commit == RUST['commit'], 'Unexpected Rust component')
    return libraries, notices


def link_inputs(row, target, binary, libraries):
    link = row['gnullvm']
    require(row['target'] == row['compilerUnits']['target'] == target and
            link['stdSha256'] == PINS[target.split('-')[0]], 'Wrong Rust target or archive')
    require(row['compilerUnits']['binary'] == binary and
            row.get('executableSha256', row.get('sha256')) == link['replaySha256'], 'Different executable receipt')
    selected = {}
    for name in libraries.keys() & link['inputs'].keys():
        require(libraries[name] == link['inputs'][name], 'Wrong Rust target library ' + name)
        stem = name.split('-')[0].removeprefix('lib')
        require(stem in LIBRARIES and stem not in selected, 'Unexpected library ' + name)
        selected[stem] = name
    require(selected.keys() == LIBRARIES.keys(), 'Expected all 20 reviewed Rust target inputs')
    return {LIBRARIES[key]: value for key, value in selected.items()}


REUSE = 'bc1e72e255bbd9ac52491e99c61f5110dee151a3ccada2f8e0d5ac94472fc14e'
WINDOWS_LINK = {
    'windows_link/Cargo.toml': '9fe4a9eb8f5caefc48022503d9637e8bebcefc1054ec880cf5007c05f0306900',
    'windows_link/src/lib.rs': '1f011a0c932b221d433456d1d54f5c43bb70a6e81dd940b7f7683362a20f6413',
}


def windows_link(files, reuse):
    """Match the two in-tree files to the reviewed Rust REUSE annotation, independent of Cargo."""
    require(sha(reuse) == REUSE, 'Different Rust REUSE annotations')
    actual = {name: sha(data) for name, data in files.items() if name.startswith('windows_link/')}
    require(actual == WINDOWS_LINK, 'Review changed Rust windows_link sources')
    # The pinned tree has no narrower exception under library/windows_link.
    rule = tomllib.loads(reuse.decode())['annotations'][0]
    require('library/**' in rule['path'] and rule['precedence'] == 'override'
            and rule['SPDX-License-Identifier'] == 'MIT OR Apache-2.0', 'Check Rust library default')
    return dict(reuseSha256=REUSE, files=actual, license=rule['SPDX-License-Identifier'],
                attribution=rule['SPDX-FileCopyrightText'], selected='MIT')


def source_files(path, docs, reuse=None):
    """Use the component's own lock and vendor checksums, including versions absent in the HTML index."""
    texts, packages, files = {}, {}, {}
    wanted = {name + '/Cargo.toml' for name in LOCAL.values()} | EXCERPTS.keys() | {
        'Cargo.lock', 'compiler-builtins/LICENSE.txt', 'compiler-builtins/libm/LICENSE.txt',
        'stdarch/LICENSE-MIT', 'stdarch/LICENSE-APACHE', 'backtrace/LICENSE-MIT', 'backtrace/LICENSE-APACHE'}
    vendor = re.compile(r'vendor/[^/]+/(?:Cargo.toml|\.cargo-checksum.json|LICENSE[^/]*|UNLICENSE|COPYING)$')
    prefix = 'rust-src-1.100.0/rust-src/lib/rustlib/src/rust/library/'
    ranges = dict(EXCERPTS)
    for name, archive, entry in authenticated(path, SOURCE, prefix):
        if name in wanted or vendor.fullmatch(name) or name.startswith('windows_link/'):
            files[name] = archive.extractfile(entry).read()
        if name.startswith('compiler-builtins/libm/src/math/') and name.endswith('.rs'):
            data = archive.extractfile(entry).read() if name not in files else files[name]
            lines = data.splitlines()
            for index, line in enumerate(lines[:12]):
                if b'Copyright' in line and b'Sun Microsystems' in line:
                    end = next(i for i, line in enumerate(lines[index:], index) if b'is preserved.' in line)
                    files[name] = data
                    ranges[name] = (index + 1, end + 1)
    require(wanted <= files.keys() and len(ranges) == len(EXCERPTS) + 51, 'Different Rust source layout')
    for name, (first, last) in ranges.items():
        lines = files[name].splitlines(keepends=True)[first-1:last]
        require(all(line.strip().startswith((b'/', b'*')) for line in lines), 'Expected only comments ' + name)
        texts[f'excerpts/{name}.{first}-{last}.txt'] = b''.join(lines)
    for name in wanted:
        if '/LICENSE' in name:
            texts['library/' + name] = files[name]
    html = (docs / 'COPYRIGHT-library.html').read_bytes()
    unicode = (docs / 'licenses/Unicode-3.0.txt').read_bytes()
    require(sha(html) == DOCS['COPYRIGHT-library.html'] and sha(unicode) == DOCS['licenses/Unicode-3.0.txt'],
            'Use the reviewed Rust 1.100.0 documentation')
    texts['licenses/Unicode-3.0.txt'] = unicode
    # Retain exact in-tree credit lines without copying the complete toolchain index.
    lines = html.split(b'<h2 id="out-of-tree-dependencies">', 1)[0].splitlines()
    texts['library/COPYRIGHT-excerpts.txt'] = b''.join(
        line.strip() + b'\n' for line in lines if b'<b>Copyright:</b>' in line)
    for item in tomllib.loads(files['Cargo.lock'].decode())['package']:
        key = item['name']
        if key not in REGISTRY and key not in LOCAL:
            continue
        require(key not in packages, 'Ambiguous Rust component ' + key)
        stem = key + '-' + item['version']
        root = LOCAL[key] if key in LOCAL else 'vendor/' + stem
        manifest = files[root + '/Cargo.toml']
        package = tomllib.loads(manifest.decode())['package']
        require(package['name'] == key and package['version'] == item['version'], 'Different Cargo package ' + key)
        record = dict(version=item['version'], source='library/' + root, manifestSha256=sha(manifest),
                      declared=package.get('license', 'NOASSERTION'))
        if key == 'windows-link' and reuse is not None:
            record['sourceGrant'] = windows_link(files, reuse.read_bytes())
        if key in REGISTRY:
            sums = json.loads(files[root + '/.cargo-checksum.json'])
            require(sums['package'] == item['checksum'], 'Different locked archive ' + stem)
            record.update(archiveSha256=item['checksum'], inLibraryIndex=('📦 ' + stem + '</h3>').encode() in html)
            for name, data in files.items():
                if name.startswith(root + '/') and not name.endswith('/.cargo-checksum.json'):
                    require(sha(data) == sums['files'][name[len(root)+1:]], 'Changed vendored file ' + name)
                    if vendor.fullmatch(name) and not name.endswith('/Cargo.toml'):
                        texts['library/' + name] = data
        packages[key] = record
    require(packages.keys() == REGISTRY | LOCAL.keys() and
            len([name for name in texts if name.startswith('library/vendor/')]) == 24, 'Review source notices')
    return texts, dict(packages=packages, rustSrcSha256=SOURCE, libraryLockSha256=sha(files['Cargo.lock']),
                       documentationSha256=DOCS)


def read_member(archive, name):
    require(archive.namelist().count(name) == 1, 'Expected one ' + name)
    return archive.read(name)


def coverage(data, texts):
    """Distinguish literal matches from separate component/version associations."""
    with ZipFile(BytesIO(data)) as notices:
        require(len(set(notices.namelist())) == len(notices.namelist()), 'Ambiguous notice ZIP')
        shipped = {key: notices.read(key) for key in notices.namelist()}
    matches, missing, associated = {}, [], []
    for path, text in texts.items():
        require(text, 'Empty notice ' + path)
        hits = sorted(key for key, value in shipped.items() if text in value)
        if hits:
            matches[path] = hits
        else:
            missing.append(path)
        if path.startswith('library/vendor/'):
            expected = 'crates/' + path.removeprefix('library/vendor/')
            if shipped.get(expected) == text:
                associated.append(path)
    return dict(noticesSha256=sha(data), literalMatches=matches, noLiteralMatch=sorted(missing),
                exactVersionedCargoFiles=sorted(associated))


def programs(portable, label, revision, libraries, compiler=None):
    target = {'x64': 'x86_64', 'arm64': 'aarch64'}[label] + '-pc-windows-gnullvm'
    prefix = 'immich-folder-watch-windows-' + label + '/'
    records = {}
    with ZipFile(BytesIO(portable)) as package:
        require(read_member(package, prefix + 'REVISION.txt') == (revision + '\n').encode(), 'Different portable revision')
        sums = read_member(package, prefix + 'SHA256SUMS').splitlines()

        def checked(name):
            data = read_member(package, prefix + name)
            require(sums.count((sha(data) + '  ' + name).encode()) == 1, 'Different portable entry ' + name)
            return data

        notices = checked('third-party-notices.zip')
        for role, name, receipt in [('desktop', 'immich-folder-watch', 'compiler.json'),
                                    ('worker', 'immich-folder-watch-worker', 'build.json')]:
            binary = name + '.exe'
            raw = checked(name + '-compiler.json')
            image = checked(binary)
            if compiler is not None:
                base = 'prototype-' + role + '/'
                require(read_member(compiler, base + receipt) == raw and read_member(compiler, base + binary) == image,
                        'Different compiler archive for ' + role)
            row = json.loads(raw)
            require(row['revision'] == revision and sha(image) == row['gnullvm']['replaySha256'],
                    'Different Windows program or revision')
            selected = link_inputs(row, target, binary, libraries)
            records[role] = dict(sha256=sha(image), receiptSha256=sha(raw), libraries=selected)
    require(records['desktop']['libraries'] == records['worker']['libraries'], 'Different Rust target sets')
    return records, notices


def observe(archives, revision, label, libraries):
    def artifact(job):
        return archives / f'windows-{job}-{label}-{revision}.zip'

    payload, compiler = artifact('payload'), artifact('compiler')
    with ZipFile(payload) as package, ZipFile(compiler) as compiled:
        data = read_member(package, f'immich-folder-watch-windows-{label}.zip')
        records, notices = programs(data, label, revision, libraries, compiled)
    hashes = {}
    for path in (payload, compiler):
        with path.open('rb') as stream:
            hashes[path.name] = file_digest(stream, 'sha256').hexdigest()
    return dict(archives=hashes, portableSha256=sha(data), programs=records), notices


def supplement(texts):
    out = BytesIO()
    with ZipFile(out, 'w') as archive:
        for name, data in sorted({**texts, 'README.txt': NOTES}.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    return out.getvalue()


def review(inputs, sources, archives, revision, docs, output, local_packages=None, reuse=None):
    require(re.fullmatch('[0-9a-f]{40}', revision), 'Use the full product revision')
    texts, report = source_files(sources, docs, reuse)
    report.update(revision=revision, rustCommit=RUST['commit'], targets={}, distributionApproved=False,
                  pairedCompilerArtifacts=archives is not None)
    for label, arch in [('x64', 'x86_64'), ('arm64', 'aarch64')]:
        target = arch + '-pc-windows-gnullvm'
        libraries, grants = target_files(inputs / (arch + '.tar.xz'), target)
        require(all(name not in texts or texts[name] == data for name, data in grants.items()),
                'Different Rust platform grants')
        texts.update(grants)
        if archives is not None:
            observed, notices = observe(archives, revision, label, libraries)
        else:
            data = local_packages[0 if label == 'x64' else 1].read_bytes()
            records, notices = programs(data, label, revision, libraries)
            observed = dict(programs=records, portableSha256=sha(data))
        observed.update(stdSha256=PINS[arch], target=target, librarySha256=libraries, coverage=coverage(notices, texts))
        report['targets'][label] = observed
    data = supplement(texts)
    report.update(supplementSha256=sha(data), notices={k: sha(v) for k, v in texts.items()})
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (output / 'windows-rust-std-notices.zip').write_bytes(data)
    (output / 'windows-rust-std.json').write_bytes((json.dumps(report, indent=2, sort_keys=True) + '\n').encode())
    print('Private Rust notice supplement SHA-256', sha(data))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    evidence = parser.add_mutually_exclusive_group(required=True)
    evidence.add_argument('--archives', type=Path, help='verified Actions compiler and payload ZIP directory')
    evidence.add_argument('--local-packages', type=Path, nargs=2, metavar=('X64', 'ARM64'),
                          help='two local portable ZIPs without a separate Actions compiler comparison')
    for name in ('inputs', 'sources', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--reuse', type=Path, help='Rust REUSE.toml for the in-tree windows-link replacement')
    parser.add_argument('--docs', type=Path, default=ROOT / 'artifacts/rust/toolchain/share/doc/rust')
    review(**vars(parser.parse_args()))
