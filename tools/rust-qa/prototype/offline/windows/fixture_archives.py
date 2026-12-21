"""Private e2845a6c source trial. Transform only the three pinned nested archives in memory."""
import hashlib
import io
import json
from pathlib import PurePosixPath
import struct
import tarfile
import zlib

LIB = 'libloading-0.8.9'
WIT = 'wit-bindgen-0.57.1'
VENDOR = 'desktop-vendor.tar'
ORIGINALS = {
    LIB + '.crate': 'd7c4b02199fee7c5d21a5ae7d8cfa79a6ef5bb2fc834d6e9058e89c825efdc55',
    WIT + '.crate': '1ebf944e87a7c253233ad6766e082e3cd714b5d03812acc24c318f549614536e',
    VENDOR: '7996c09f24301a02d6724595e0f59a6f30fe8287f1bc03193c9b9458ba073b59',
}
REDUCED = {
    LIB + '.crate': '4f06b19588878c9163d2d59674bedcb14b5f82728c4999f364032849ae425661',
    WIT + '.crate': 'a5cb12cb6f294bab7deb574cc2a0e2b3ed2f7818b29adedc0134e27407cd0ad0',
    VENDOR: '5386750a87a5c09946bc50a85b48f513e7f90c524347c0c73bdf397f37177318',
}
REMOVALS = {
    LIB: {
        'tests/nagisa32.dll': '5c69b2bd9c8a6ad04165c221075fc9fade1dd66ca697399ace528a5a62328e36',
        'tests/nagisa64.dll': 'e20b95e3036f3289421abd100760874d4f455afd33c3b5b64fec56b191f7d477',
    },
    WIT: {
        'src/rt/libwit_bindgen_cabi.a': 'a18a4de12821dd777e6003625cc33896984a91a55bbf03c70abc5675842c60c1',
        'src/rt/wit_bindgen_cabi_realloc.o': 'f5bef0033f3baaada79949e9c8e506d1de1722259c24dc752d2084784317f8de',
        'src/rt/wit_bindgen_cabi_wasip3.o': '76a7b6bf1529c2657f0e7620a443db23294647b009916df1b3b55646879ef61a',
        'wasi-cli@0.2.0.wasm': '60b274319c9dce183269a0e3ad922b8ee4ead915f34d171de9da23a390863119',
    },
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _stored_gzip(raw):
    """Match kit_sources._pack without depending on the producer checkout or a gzip timestamp."""
    encoded = bytearray.fromhex('1f8b08000000000000ff')
    for offset in range(0, len(raw), 65535):
        block = raw[offset:offset + 65535]
        final = offset + len(block) == len(raw)
        encoded.extend(struct.pack('<BHH', final, len(block), 65535 - len(block)))
        encoded.extend(block)
    encoded.extend(struct.pack('<II', zlib.crc32(raw), len(raw)))
    return bytes(encoded)


def _checksum(package, raw):
    record = json.loads(raw)
    require(set(record) == {'package', 'files'} and record['package'] == ORIGINALS[package + '.crate'],
            'Wrong original package checksum')
    for name, digest in REMOVALS[package].items():
        require(record['files'].pop(name, None) == digest, 'Different fixture checksum ' + name)
    # Cargo.lock retains the upstream package identity. Only the directory file map changes.
    return (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()


def _transform(name, data):
    vendor = name == VENDOR
    packages = set(REMOVALS) if vendor else {name.removesuffix('.crate')}
    pending = {p + '/' + key: digest for p in packages for key, digest in REMOVALS[p].items()}
    checksums = {p + '/.cargo-checksum.json' for p in packages}
    result = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:' if vendor else 'r:gz') as src, tarfile.open(
            fileobj=result, mode='w:', format=tarfile.PAX_FORMAT if vendor else tarfile.USTAR_FORMAT) as dst:
        seen = set()
        members = src if vendor else sorted(src, key=lambda member: member.name)
        for member in members:
            path = PurePosixPath(member.name)
            require(member.isfile() and len(path.parts) >= 2 and path.as_posix() == member.name
                    and not path.is_absolute() and '..' not in path.parts and member.name not in seen
                    and (vendor or path.parts[0] in packages), 'Unexpected or duplicate archive member')
            seen.add(member.name)
            stream = src.extractfile(member)
            if member.name in pending:
                require(sha(stream.read()) == pending.pop(member.name), 'Different fixture ' + member.name)
                continue
            if member.name in checksums:
                checksums.remove(member.name)
                raw = _checksum(path.parts[0], stream.read())
                member.size = len(raw)
                stream = io.BytesIO(raw)
            if not vendor:
                # The regular projected crate format uses fresh deterministic USTAR metadata.
                entry = tarfile.TarInfo(member.name)
                entry.size = member.size
                member = entry
            dst.addfile(member, stream)
    require(not pending and (not vendor or not checksums), 'Missing fixture or vendor checksum')
    return result.getvalue() if vendor else _stored_gzip(result.getvalue())


def reduce_archive(name: str, data: bytes) -> bytes:
    """Require the exact nested basename and original bytes. Reject other versions or repeats."""
    require(name in ORIGINALS and sha(data) == ORIGINALS[name], 'Unexpected original archive')
    result = _transform(name, data)
    require(sha(result) == REDUCED[name], 'Different reduced archive')
    return result
