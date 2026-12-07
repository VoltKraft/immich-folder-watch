"""Use the pinned native COFF linker and stable source names for the portable x64 release."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[3]
TARGET = 'x86_64-pc-windows-msvc'
LINK_FLAGS = ['/timestamp:0', '/debug:none']
LLD_SHA256 = '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def arguments(root, target_dir=None, gui_vendor=None):
    # Rust uses both the short Windows TEMP spelling and the canonical path.
    # More specific source roots must follow the enclosing checkout.
    mappings = [(root, '/ifw/source')]
    if gui_vendor is not None:
        mappings.append((gui_vendor, '/ifw/gui-vendor'))
    if target_dir is not None:
        mappings.append((target_dir, '/ifw/cargo-target'))
    flags = ['-Cdebuginfo=0']
    roots = []
    for path, target in mappings:
        for spelling in dict.fromkeys((str(path.absolute()), str(path.resolve()))):
            flags.append('--remap-path-prefix=' + spelling + '=' + target)
            roots.append(spelling)
    return flags, roots, [target for _, target in mappings]


def release(env, *, target_dir=None, gui_vendor=None):
    # os.environ is case-insensitive on Windows, but the GUI passes a modified plain dictionary.
    env = {key.upper(): value for key, value in env.items()}
    pin = json.loads((ROOT / 'rust/toolchain-inputs.json').read_bytes())
    rustc = shutil.which('rustc.exe', path=env['PATH'])
    if not rustc:
        raise ValueError('Native x64 rustc.exe required')
    version = subprocess.check_output([rustc, '-vV'], text=True).splitlines()
    if 'host: ' + TARGET not in version or 'commit-hash: ' + pin['commit'] not in version:
        raise ValueError('Expected the pinned native x64 Rust compiler')
    distribution = Path(subprocess.check_output([rustc, '--print', 'sysroot'], text=True).strip())
    linker = distribution / 'lib/rustlib' / TARGET / 'bin/rust-lld.exe'
    if sha(linker) != LLD_SHA256:
        raise ValueError('Expected the COFF linker observed in the pinned native x64 Rust distribution')
    flags, roots, mapped = arguments(ROOT, target_dir, gui_vendor)
    flags += ['-Clinker-flavor=lld-link', '-Clinker=rust-lld.exe',
              *['-Clink-arg=' + flag for flag in LINK_FLAGS]]
    for name in ('RUSTFLAGS', 'CARGO_ENCODED_RUSTFLAGS', 'RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER'):
        if env.get(name):
            raise ValueError('Unexpected compiler override: ' + name)
    environment = {**env, 'PATH': str(linker.parent) + os.pathsep + env['PATH'],
                   'CARGO_ENCODED_RUSTFLAGS': '\x1f'.join(flags)}
    receipts = {'rustc': version, 'rustDistributionSha256': pin['targets'][TARGET]['rust']['sha256'],
                'linker': linker.name, 'linkerSha256': LLD_SHA256, 'linkerFlavor': 'lld-link',
                'linkFlags': LINK_FLAGS, 'debugInfo': 0, 'remappedSourceRoots': mapped,
                'windowsSdk': env['WINDOWSSDKVERSION'].strip('\\/'), 'vcToolsVersion': env['VCTOOLSVERSION']}
    return environment, receipts, roots, linker


def inspect_pe(image):
    pe, = struct.unpack_from('<I', image, 60)
    arch, _, stamp = struct.unpack_from('<HHI', image, pe + 4)
    opt = pe + 24
    if (image[:2], image[pe:pe+4], arch, struct.unpack_from('<H', image, opt)[0]) != (
            b'MZ', b'PE\0\0', 0x8664, 0x20b) or stamp:
        raise ValueError('Expected a timestamp-free AMD64 PE32+')
    debug_rva, debug_size = struct.unpack_from('<II', image, opt + 112 + 6*8)
    if debug_rva or debug_size:
        raise ValueError('Release image contains a debug directory')
    return {'coffTimestamp': stamp, 'debugDirectoryBytes': debug_size}


def verify_image(path, roots):
    image = path.read_bytes()
    pe = inspect_pe(image)
    # Check only on builds with known physical roots. The static comparison reads the PE again.
    if roots:
        folded = image.lower()
        for root in roots:
            for spelling in (root, root.replace('\\', '/')):
                if any(spelling.encode(enc).lower() in folded for enc in ('utf-8', 'utf-16le')):
                    raise ValueError(f'{path.name}: private source/build path remains in the image: {spelling}')
    return pe
