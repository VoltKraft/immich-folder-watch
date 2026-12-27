"""Reviewed Windows GNU LLVM runtime texts and windows-rs import archives."""
import hashlib
from io import BytesIO
import json
import tarfile
import tomllib

MINGW = '6bbf64ca2c67b4571e8bd46024f6cdfe2f9c4875'
WINDOWS_RS = 'db06b51c2ebb743efb544d40e3064efa49f28d38'
LIBRARY = 'lib/libwindows.0.52.0.a'
LICENSES = {
    'license-mit': 'c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383',
    'license-apache-2.0': 'c16f8dcf1a368b83be78d826ea23de4079fe1b4469a0ab9ee20563f37ff3d44b',
}
# The reviewed combined graph uses MSVC. Pin the exact row we are replacing
# and separately identify the original GNU LLVM archive, vendor tree and COFF library.
PINS = {
    'x86_64-pc-windows-gnullvm': dict(
        baseline='9575cedaccef3301646654ff10b024937d86ffa91dd32c2447d98366b9b2aeba',
        archive='24d5b23dc417412679681396f2b49f3de8c1473deb516bd34410872eff51ed0d',
        tree='4f9ae4df778bea361db2395d6eb09f9ce4553af7c510df9fa7611b00e684950b',
        library='7d7617eae9e20e8026c39861f3c59906772bc8370996b9de45d12f53e4c78465'),
    'aarch64-pc-windows-gnullvm': dict(
        baseline='42df7e353d35dd928fcc877ef80dd83cd1b670a2239c8f56f1a5fabe53dfe19e',
        archive='32a4622180e7a0ec044bb555404c800bc9fd9ec262ec147edd5989ccd0c02cd3',
        tree='16685ba65a3e7181c20be0ec331e19db117928dc07099b186aca13c3f7a00d7e',
        library='cd18bd02383f76d06385b08252519dc0244b56db48f40ac3f5a30dbc376156bc'),
}
HASHES = {
    'rust/audit/notices/mingw-w64-COPYING.MinGW-w64-runtime.txt':
        '1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f',
    'rust/audit/notices/mingw-w64-COPYING':
        '99a69660981156c21336fdb5661f89341b013c94e4bf9e1c7467b4745718397f',
    'rust/audit/notices/mingw-w64-DISCLAIMER':
        '039ed6b4f31bb7fb97e733170b58cc435335352e4745734fcfd113877fdaf340',
    'rust/audit/notices/mingw-w64-DISCLAIMER.PD':
        '87f33608570312a0f2a9745edcb2527275df813b13982e8c3b3f893d88a4141a',
    'rust/audit/notices/mingw-w64-credits.txt':
        '5ac099477f676dfe026931bc126040f532dfec38cd1a0eaa0552758289573f49',
    'tools/rust-qa/portal-reference/LICENSE.upstream-LGPL-2.1.txt':
        '5749785c8bdefafcb5d798270ed0a967036fe2ca63dcedade1627565dfef81d2',
    'rust/audit/notices/llvm-23.1.8-libunwind-LICENSE.TXT':
        'b5efebcaca80879234098e52d1725e6d9eb8fb96a19fce625d39184b705f7b6d',
    'rust/audit/notices/llvm-23.1.8-clang-LICENSE.TXT':
        'ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47',
}
GUIDE = """Windows editor and worker

Keep the MinGW-w64 runtime terms in repository/rust/audit/notices/
with each copy. See mingw-w64-COPYING.MinGW-w64-runtime.txt, the
project license, both disclaimers and mingw-w64-credits.txt.
The complete runtime text includes terms for components that may
be unused. For its Wine header references see the LGPL 2.1 text in
repository/tools/rust-qa/portal-reference/LICENSE.upstream-LGPL-2.1.txt.

LLVM libunwind and Clang headers use Apache-2.0 WITH LLVM-exception.
See both llvm-23.1.8 license files in repository/rust/audit/notices/.
Microsoft Corporation's windows-rs import descriptions use the MIT
option. See the target crate's license-mit under crates/. The nativeComponents
section of manifest.json lists the corresponding paths and sources.
Windows supplies the Universal CRT at run time.
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical_digest(value):
    return sha((json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode())


def crate_name(target):
    if target not in PINS:
        raise ValueError('Unreviewed GNU LLVM target ' + target)
    return 'windows_' + target.split('-')[0] + '_gnullvm'


def row(target, original):
    """Preserve component roles but never reuse the MSVC input hashes."""
    name = crate_name(target)
    pin = PINS[target]
    if canonical_digest(original) != pin['baseline']:
        raise ValueError('Unreviewed windows-rs baseline for ' + target)
    return dict(original, name=name, archiveSha256=pin['archive'],
                originalCrate=f'https://static.crates.io/crates/{name}/{name}-0.52.6.crate',
                compilerTree=dict(originalSha256=pin['archive'], compilerTreeSha256=pin['tree'],
                                  files=8, transformations=[]),
                native={LIBRARY: pin['library']}, notices=LICENSES.copy())


def verify_source(target, data):
    """Verify a full original .crate before consuming its import descriptions."""
    name = crate_name(target)
    pin = PINS[target]
    if sha(data) != pin['archive']:
        raise ValueError('Different windows-rs archive for ' + target)
    files = {}
    prefix = name + '-0.52.6/'
    with tarfile.open(fileobj=BytesIO(data), mode='r|gz') as archive:
        for member in archive:
            path = member.name.removeprefix(prefix)
            if not member.isfile() or path == member.name or path in files:
                raise ValueError('Unexpected windows-rs archive member ' + member.name)
            files[path] = archive.extractfile(member).read()
    hashes = {path: sha(raw) for path, raw in files.items()}
    manifest = tomllib.loads(files['Cargo.toml'].decode())['package']
    source = json.loads(files['.cargo_vcs_info.json'])
    if (canonical_digest(hashes) != pin['tree'] or hashes.get(LIBRARY) != pin['library']
            or not LICENSES.items() <= hashes.items() or source['git']['sha1'] != WINDOWS_RS
            or source['path_in_vcs'] != 'crates/targets/' + name.removeprefix('windows_')
            or manifest['name'] != name or manifest['version'] != '0.52.6'
            or manifest['license'] != 'MIT OR Apache-2.0'):
        raise ValueError('Different windows-rs source, import library or terms for ' + target)


def add(members, target, read):
    """Validate Cargo notices, then add all remaining texts from the package revision."""
    name = crate_name(target)
    prefix = 'crates/' + name + '-0.52.6/'
    for path, expected in LICENSES.items():
        if sha(members.get(prefix + path, b'')) != expected:
            raise ValueError('Missing or changed windows-rs notice ' + prefix + path)
    texts = {}
    for path, expected in HASHES.items():
        data = read(path)
        key = 'repository/' + path
        if sha(data) != expected or key in members:
            raise ValueError('Changed or duplicate GNU LLVM notice ' + path)
        texts[key] = data
    members.update(texts)
    llvm = {path for path in texts if '/llvm-' in path}
    return {
        'mingw-w64': dict(version=MINGW, source='https://github.com/mingw-w64/mingw-w64/tree/' + MINGW,
                          notices=sorted(texts.keys() - llvm), licenseConcluded='NOASSERTION'),
        'libunwind': dict(version='23.1.8', source='https://github.com/llvm/llvm-project/tree/llvmorg-23.1.8',
                          notices=sorted(llvm), licenseConcluded='Apache-2.0 WITH LLVM-exception'),
        'windows-rs': dict(version='0.52.6', source='https://github.com/microsoft/windows-rs/tree/' + WINDOWS_RS
                           + '/crates/targets/' + name.removeprefix('windows_'),
                           notices=[prefix + 'license-mit'], licenseConcluded='MIT'),
    }
