"""Measure DUtil build directory effects. The fixed-path objects never enter the library."""
import shutil
import struct
import subprocess

from inventory import require, sha
from wix_locale_trial import object_digest
from wix_sdk_notices import is_digest

# Same length as a default CPython tmpXXXXXXXX directory. Refuse an occupied path.
CONTROL = 'ifw-dutil01'
PARTS = ('stamp', 'headers', 'code', 'body', 'symbols')


def describe(raw, arch, directory):
    digest = object_digest(raw, arch)
    count, _, symbols = struct.unpack_from('<HII', raw, 2)
    start = 20 + count * 40
    end = symbols or len(raw)
    body = bytearray(raw[start:end])
    code = bytearray()
    for pos in range(20, start, 40):
        size, offset, flags = struct.unpack_from('<16xII12xI', raw, pos)
        if size and flags & 0x20:
            # object_digest already checked bounds. Frame the sections before hashing.
            code.extend(struct.pack('<I', size))
            code.extend(raw[offset:offset + size])
            body[offset - start:offset - start + size] = bytes(size)
    parts = dict(stamp=raw[4:8], headers=raw[:4] + raw[8:start], code=code,
                 body=body, symbols=raw[end:])
    # Test literal path dependence separately, without ever exporting the host path.
    masked = raw
    for encoding in ('utf-8', 'utf-16le'):
        path = str(directory).encode(encoding)
        masked = masked.replace(path, bytes(len(path)))
    return dict(sha256=digest, bytes=len(raw), parts={k: sha(v) for k, v in parts.items()},
                containsPath=masked != raw, maskedSha256=sha(masked),
                maskedWithoutStampSha256=sha(masked[:4] + masked[8:]))


def verify(record, objects):
    require(isinstance(record, dict) and record.keys() == objects.keys(), 'Different path targets')
    for arch, pairs in objects.items():
        group = record[arch]
        require(isinstance(group, dict) and group.keys() == pairs.keys(), 'Different path objects')
        for name, pair in pairs.items():
            rows = group[name]
            require(isinstance(rows, dict) and rows.keys() == {'temporary', 'fixed'}, 'Missing path control')
            for row in rows.values():
                require(isinstance(row, dict) and row.keys() == {
                    'sha256', 'bytes', 'parts', 'containsPath', 'maskedSha256', 'maskedWithoutStampSha256'}
                    and type(row['bytes']) is int and row['bytes'] > 60 and type(row['containsPath']) is bool
                    and isinstance(row['parts'], dict) and row['parts'].keys() == set(PARTS)
                    and all(is_digest(v) for v in [row['sha256'], row['maskedSha256'],
                                                   row['maskedWithoutStampSha256'], *row['parts'].values()])
                    and row['containsPath'] == (row['sha256'] != row['maskedSha256']),
                    'Invalid path observation')
            a, b = rows['temporary'], rows['fixed']
            require(a['sha256'] == pair['edited'], 'Different linked input')
            require((a['sha256'] == b['sha256']) == (a['parts'] == b['parts'] and a['bytes'] == b['bytes']),
                    'Inconsistent object parts')


def observe(cwd, args, options, arch, pairs):
    root = cwd.parents[2] / CONTROL
    other = root / cwd.parent.name / cwd.name
    root.mkdir(mode=0o700)
    try:
        # Keep the original command and environment (including TMP and TEMP).
        # Only the working directory changes. No objects are copied into it.
        for path in cwd.rglob('*'):
            if path.suffix in ('.h', '.cpp', '.vcxproj') and path.is_file():
                dest = other / path.relative_to(cwd)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(path.read_bytes())
        subprocess.run(args, **dict(options, cwd=other))
        rows = {}
        for name, pair in pairs.items():
            a = describe((cwd / name).read_bytes(), arch, cwd)
            require(a['sha256'] == pair['edited'], 'Changed library input')
            rows[name] = dict(temporary=a, fixed=describe((other / name).read_bytes(), arch, other))
        return rows
    finally:
        shutil.rmtree(root)
