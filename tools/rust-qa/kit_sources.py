"""Pinned source projections for both offline kits and their compiler directory sources."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import runpy
import struct
import tarfile
import textwrap
import zlib


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


ARCHIVE = '65cd87c9a6d60536580b316ad985726104730a5151c99845f2490428ef91240a'
MODULE = 'src/unix/linux_like/mod.rs'
SOURCE = '39afa8f72bdb7f6afa0dc9bed7e35ae0e78015dcbe520809a6324b8e58f3ca3c'
REPLACEMENT = Path(__file__).parent / 'prototype/offline/libc_ioctl_trial.rs'
NAME = 'libc-0.2.191'
MATH = 'libm-0.2.16'
XML = 'quick-xml-0.41.0'
MEMCHR = 'memchr-2.8.3'
ZEROCOPY = 'zerocopy-0.8.63'
X11RB = 'x11rb-0.13.2'
XKEYSYM = 'xkeysym-0.2.1'
KEYSYM_SOURCE = Path(__file__).with_name('kit-keysym.rs')
EGUI = 'egui-wgpu-0.37.0'
FONT = 'read-fonts-0.41.0'
SAMPLES = Path(__file__).with_name('kit_samples.py')
PXFM = 'pxfm-0.1.30'
VELLO = 'vello_common-0.2.0'
PINS = {
    PXFM: 'd55d956fa96f5ec02be2e13af0e20391a5aa83d6a074e3ad368959d0fab299ea',
    VELLO: 'bbb2141a2bca6e6d598e471fd4d1d7eed8e020aad6a28187edda07f091a325dd',
    FONT: '046a7d674daf459825b32f5062056d6882db0d2f5a479fbd76ccfc870ac18709',
    EGUI: '0309cbe1febed48af5b974e4bcc424b35e9664863a4d402697147b57a488c864',
    MEMCHR: 'cf8baf1c55e62ffcace7a9f06f4bd9cd3f0c4beb022d3b367256b91b87513d98',
    ZEROCOPY: 'e5fe1f8f1b06191a00962174c61aa5005e0bb391a6d80d07e24d115c01a92ed8',
    X11RB: '9993aa5be5a26815fe2c3eacfc1fde061fc1a1f094bf1ad2a18bf9c495dd7414',
    XKEYSYM: 'b9cc00251562a284751c9973bace760d86c0276c471b4be569fe6b068ee97a56',
    NAME: ARCHIVE,
    MATH: 'b6d2cec3eae94f9f509c767b45932f1ada8350c4bdb85af2fcab4a3c14807981',
    XML: 'e660451e55124f798a69a5af3f49ccfbefbd41910eefd25caf2393e1f3473ec1',
}


def substitute(source):
    require(sha(source) == SOURCE, 'Unknown Linux source')
    lines = source.splitlines(keepends=True)
    require(sha(b''.join(lines[1726:1760])) ==
            '617eb6bad30f412f46504ee245000bcc07a5783517fc5b7803a4c555cca55de1',
            'Different historical kernel reference')
    rust = REPLACEMENT.read_text(encoding='utf-8').encode()
    require(sha(rust) == '33e78352f9da90b910f4fd0460dff5599ca15cdf87ca1654c7b1248849ac6be9',
            'Changed ioctl trial implementation')
    alternate = textwrap.indent(rust.decode(), ' ' * 8).encode()
    # Drop the entire architecture table as well as the adapted functions.
    return b''.join(lines[:1683] + lines[1684:1686] + [alternate, b'\n'] + lines[1761:])


def reduce_optional(name, files):
    if name == MATH:
        path = 'src/math/arch/x86/detect.rs'
        lines = files[path].splitlines(keepends=True)
        quote = lines[160:165]
        require(len(quote) == 5 and all(line.lstrip().startswith(b'//') for line in quote),
                'Unexpected Intel quotation')
        files[path] = b''.join(lines[:160] + lines[165:])
    elif name == XML:
        path = 'src/escape.rs'
        lines = files[path].splitlines(keepends=True)
        # Keep the feature declared. Accidentally enabling it must fail at compile time.
        guard = (b'#[cfg(feature = "escape-html")]\r\n'
                 b'compile_error!("HTML entities excluded from this private source trial");\r\n')
        files[path] = b''.join(lines[:830] + [guard] + lines[835:837] + [lines[839]] +
                               lines[846:879] + lines[2347:])
        require(b'resolve_html5_entity' not in files[path], 'Unexpected HTML implementation')
    elif name in (EGUI, FONT):
        runpy.run_path(str(SAMPLES))['reduce_optional'](name, files)
    elif name == MEMCHR:
        del files['AI_POLICY.md']
    elif name == ZEROCOPY:
        # Keep the byte positions used by the compile-fail regression and its snapshots.
        path = 'tests/ui/diagnostic-not-implemented.rs'
        data = files[path]
        comments = data[1589:3510].splitlines(keepends=True)
        require(len(comments) == 35 and all(c.startswith(b'    //') and c.endswith(b'\n')
                                            for c in comments), 'Unexpected UI test quotation')
        padding = b''.join(c[:6] + b'-' * (len(c) - 7) + b'\n' for c in comments)
        files[path] = data[:1589] + padding + data[3510:]
    elif name == X11RB:
        del files['examples/record.rs'], files['examples/tutorial.rs']
        for path in ('Cargo.toml', 'Cargo.toml.orig'):
            # The original manifest auto-discovers the tutorial. The normalized one lists it.
            blocks = files[path].split(b'[[example]]\n')
            removed = {b'name = "record"'}
            if path == 'Cargo.toml':
                removed.add(b'name = "tutorial"')
            keep = [b for b in blocks if b.splitlines()[0] not in removed]
            require(len(keep) + len(removed) == len(blocks), 'Unexpected X11 examples')
            files[path] = b'[[example]]\n'.join(keep).rstrip() + b'\n'
    elif name == XKEYSYM:
        replacement = KEYSYM_SOURCE.read_text(encoding='utf-8').encode()
        require(sha(replacement) == '492e68d2feacc7546d8913d1b9eba85c17a5f4db0e893a659de0eecbe4b85065',
                'Different reverse keysym mapping')
        lines = files['src/lib.rs'].splitlines(keepends=True)
        lines[18] = b'// The KEYSYMTAB, CodePair and Keysym::key_char, including\n'
        files['src/lib.rs'] = b''.join(lines[:230] + [replacement] + lines[270:])
    elif name == PXFM:
        runpy.run_path(str(REPLACEMENT.with_name('pxfm.py')))['project'](files)
    elif name == VELLO:
        runpy.run_path(str(REPLACEMENT.with_name('vello_projection.py')))['project'](files)
    else:
        raise ValueError('Unknown optional input')


def _project(raw, name):
    require(sha(raw) == PINS[name], 'Wrong archive for ' + name)
    files = _read(name, raw)
    excluded = set()
    if name == NAME:
        excluded = {p for p in files if p.startswith('src/unix/nto/')}
        require('src/unix/nto/mod.rs' in excluded, 'Expected original QNX source')
        for path in excluded:
            del files[path]
        files[MODULE] = substitute(files[MODULE])
        require(all(b'rust/kernel/ioctl.rs' not in data and b'_Maxalignt' not in data
                    for data in files.values()), 'Unexpected inherited reference')
    else:
        reduce_optional(name, files)

    return files


def _read(prefix, raw):
    result = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as stream:
        for member in stream:
            path = PurePosixPath(member.name)
            require(member.isfile() and len(path.parts) >= 2 and path.parts[0] == prefix
                    and '..' not in path.parts and ':' not in member.name and chr(92) not in member.name,
                    'Unexpected member in ' + prefix)
            key = path.relative_to(prefix).as_posix()
            require(key not in result, 'Duplicate file in ' + prefix)
            result[key] = stream.extractfile(member).read()
    return result


def _pack(prefix, members):
    # Fixed USTAR metadata and stored DEFLATE blocks make the .crate independent of
    # OS, timestamps, Python's gzip defaults and the host's zlib compression heuristics.
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w', format=tarfile.USTAR_FORMAT) as stream:
        for path, data in sorted(members.items()):
            item = tarfile.TarInfo(prefix + '/' + path)
            item.size = len(data)
            stream.addfile(item, io.BytesIO(data))
    raw = out.getvalue()
    encoded = bytearray.fromhex('1f8b08000000000000ff')
    for offset in range(0, len(raw), 65535):
        block = raw[offset:offset + 65535]
        final = offset + len(block) == len(raw)
        encoded.extend(struct.pack('<BHH', final, len(block), 65535 - len(block)))
        encoded.extend(block)
    encoded.extend(struct.pack('<II', zlib.crc32(raw), len(raw)))
    return bytes(encoded)


def files(prefix, raw):
    digest = sha(raw)
    require(prefix in PINS and digest in (PINS[prefix], DERIVED[prefix]), 'Unexpected source for ' + prefix)
    result = _read(prefix, raw) if digest == DERIVED[prefix] else _project(raw, prefix)
    hashes = {path: sha(data) for path, data in result.items()}
    require(sha(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()) == TREES[prefix],
            'Different projected tree for ' + prefix)
    return result


def archive(prefix, raw):
    if prefix in DERIVED and sha(raw) == DERIVED[prefix]:
        return raw
    projected = _pack(prefix, files(prefix, raw))
    require(sha(projected) == DERIVED[prefix], 'Different projected archive for ' + prefix)
    return projected


def baseline_hashes(prefix, hashes):
    """Authenticate pre-projection review pins without putting the excluded text back."""
    original = hashes.copy()
    for change in changes(prefix):
        path = change['path']
        require(original.get(path) == change.get('filtered_sha256'),
                'Unexpected projected member ' + path)
        original[path] = change['original_sha256']
    return original


def changes(prefix):
    return [dict(change) for change in CHANGES[prefix]]

REVIEW = Path(__file__).with_name('kit-sources.json')
_review = REVIEW.read_text(encoding='utf-8').encode()
require(sha(_review) == "ea9d678a93fd0ae66c65649e4310186c5390a99829c360cb7cb925b788259ba2", 'Unexpected kit source review')
_review = json.loads(_review)
require(_review['upstream'] == PINS, 'Changed upstream source identity')
DERIVED = _review['archives']
TREES = _review['trees']
CHANGES = _review['changes']
