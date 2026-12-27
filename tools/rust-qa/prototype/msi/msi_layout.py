"""Reconstruct the physical order and summary of both 0.2.2518 installer databases."""
import argparse
import json
from pathlib import Path
import struct
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import msi_strings
from archive_rights import original
from build import FIXED_FILETIME
from inventory import GUARD_STREAM, table
from license_review import PROJECT, archive, digest, encode, require
from paired_rights import CURRENT
from rebuild_imports import ROOT
from validation_readback import NOTICE, PLATFORMS, members, validation
from wix_sdk_bind import CREATOR

# These databases use two-byte string ids, one unused slot and a single binary column.
SYSTEM = {'_Tables': {'Name': 0x2800}, '_Columns': {'Table': 0x2800, 'Number': 0x2002, 'Name': 0x800, 'Type': 2}}
SUMMARY = '[5]SummaryInformation'
SUBJECTS = {'x64': 'Immich Folder Watch Rust Prototype (x64)',
            'arm64': 'Immich Folder Watch Rust Prototype (ARM64 experimental)'}


def summary_bytes(arch, code):
    """Emit the observed single property set with typed, four-byte-aligned fields."""
    text = {2: 'Installation Database', 3: SUBJECTS[arch], 4: 'VoltKraft', 5: 'Installer',
            6: NOTICE, 7: PLATFORMS[arch], 18: CREATOR, 9: code}
    numbers = {14: 500, 15: 2, 19: 2}
    records = {1: struct.pack('<IHH', 2, 1252, 0)}
    for key, value in text.items():
        raw = value.encode('cp1252') + b'\0'
        records[key] = struct.pack('<II', 30, len(raw)) + raw + bytes(-len(raw) % 4)
    for key, value in numbers.items():
        records[key] = struct.pack('<II', 3, value)
    records[12] = records[13] = struct.pack('<IQ', 64, FIXED_FILETIME)
    order = [1, 2, 3, 4, 5, 6, 7, 14, 15, 18, 19, 9, 12, 13]
    directory = bytearray()
    data = bytearray()
    base = 8 + 8 * len(order)
    for key in order:
        directory.extend(struct.pack('<II', key, base + len(data)))
        data.extend(records[key])
    header = struct.pack('<HHI16sI16sI', 0xfffe, 0, 0x2000a, bytes(16), 1,
                         bytes.fromhex('e0859ff2f94f6810ab9108002b27b3d9'), 48)
    return header + struct.pack('<II', base + len(data), len(order)) + directory + data


def indexes(pool, data):
    counts = msi_strings.parse(pool, data)
    slots = list(struct.iter_unpack('<HH', pool[4:]))
    vacant = [i for i, (n, _) in enumerate(slots, 1) if not n]
    require(vacant == [3], 'Different unoccupied string slot')
    return {s: i for s, i in zip(counts, (i for i in range(1, len(slots) + 1) if i != 3), strict=True)}


def field(kind, value, ids):
    if kind == 0x900:
        require(value == GUARD_STREAM, 'Different binary stream')
        return b'\x01\x00'
    string = kind & 0x800
    width = 2 if string else kind & 0xff
    require(width in (2, 4), 'Unknown column width')
    if not value:
        require(kind & 0x1000, 'Unexpected null field')
        return bytes(width)
    number = ids[value] if string else int(value) + (1 << (8 * width - 1))
    require(0 < number < 1 << (8 * width), 'Out-of-range value')
    return number.to_bytes(width, 'little')


def serialize(columns, rows, ids):
    """SQL exports carry values. Recalculate the order using encoded primary keys."""
    keys = [name for name, kind in columns.items() if kind & 0x2000]
    require(keys and rows and all(list(row) == list(columns) for row in rows), 'Different table schema')
    records = {}
    for row in rows:
        encoded = {k: field(t, row[k], ids) for k, t in columns.items()}
        key = tuple(int.from_bytes(encoded[k], 'little') for k in keys)
        require(key not in records, 'Duplicate primary key')
        records[key] = encoded
    order = sorted(records)
    return b''.join(records[key][column] for column in columns for key in order)


def constraints(columns, rows):
    nullable = {(c['Table'], c['Name']): 'Y' if int(c['Type']) & 0x1000 else 'N' for c in columns}
    require(len(nullable) == len(columns), 'Duplicate column')
    nullable.update({('_SummaryInformation', key): 'N' for key in ('Value', 'PropertyId')})
    require(len(rows) == len(nullable) and all(not row['Description'] for row in rows)
            and {(r['Table'], r['Column']): r['Nullable'] for r in rows} == nullable,
            'Different constraints or extra description')


def layout(msi, arch, facts):
    streams = dict(members(msi, 'Compound'))
    tables, columns = table(msi, '_Tables'), table(msi, '_Columns')
    schema = {t['Name']: {} for t in tables}
    require(len(schema) == len(tables) == 20 and len(columns) == 104, 'Different schema')
    for col in columns:
        fields = schema[col['Table']]
        require(int(col['Number']) == len(fields) + 1, 'Different column order')
        fields[col['Name']] = int(col['Type'])
    require(set(streams) == {'!' + k for k in SYSTEM | schema} |
            {SUMMARY, GUARD_STREAM, 'prototype.cab', '!_StringPool', '!_StringData'}, 'Different stream set')
    require(facts['sourceBinder']['creator'] == CREATOR and streams[SUMMARY] == summary_bytes(arch, facts['packageCode']),
            'Different summary')
    require(digest(streams[GUARD_STREAM]) == facts['processGuard']['sha256'], 'Different action')
    pool, data = streams['!_StringPool'], streams['!_StringData']
    ids = indexes(pool, data)
    rows = {k: table(msi, k, cwd=msi.parent) for k in schema}
    msi_strings.verify(msi_strings.parse(pool, data), msi_strings.uses(tables, columns, rows))
    validation(rows['_Validation'])
    constraints(columns, rows['_Validation'])
    rows.update(_Tables=tables, _Columns=columns)
    results = {}
    for name, kinds in (SYSTEM | schema).items():
        raw = serialize(kinds, rows[name], ids)
        require(raw == streams['!' + name], 'Different physical bytes in ' + name)
        results[name] = dict(rows=len(rows[name]), bytes=len(raw), sha256=digest(raw),
                             keys=[key for key, kind in kinds.items() if kind & 0x2000])
    return dict(msiSha256=facts['sha256'], packageCode=facts['packageCode'], tables=results,
                otherStreams={k: digest(v) for k, v in streams.items() if k.removeprefix('!') not in results},
                summaryBytes=len(streams[SUMMARY]), projectPackaging=PROJECT)


def review(archives):
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    results = {}
    for arch, label in [('x64', 'x64'), ('arm64', 'arm64-experimental')]:
        with archive(original(archives, f'private-rust-msi-{label}-{CURRENT}.zip', pins)) as product:
            data = product.read('prototype.msi')
            facts = json.loads(product.read('build.json'))
        require(facts['revision'] == CURRENT and facts['architecture'] == arch
                and facts['sha256'] == facts['repeatedSha256'] == digest(data), 'Different build')
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'candidate.msi'
            path.write_bytes(data)
            results[arch] = layout(path, arch, facts)
    return dict(revision=CURRENT, targets=results, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    sys.stdout.buffer.write(encode(review(parser.parse_args().archives)))
