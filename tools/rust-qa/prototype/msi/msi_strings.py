"""Reconcile every live MSI string with its table references and the previous product."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import struct
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import original
from inventory import table
from installer_terms import NAMED_REVISION
from license_review import archive, digest, encode, require
from paired_rights import CURRENT, PREVIOUS
from rebuild_imports import ROOT
from validation_readback import NOTICE, members, summary, validation


def parse(pool, data):
    """These UTF-8 products use short string identifiers and no long strings."""
    require(pool[:4] == struct.pack('<I', 65001) and len(pool) % 4 == 0, 'Unexpected MSI string pool')
    offset = 0
    references = {}
    for size, count in struct.iter_unpack('<HH', pool[4:]):
        if not size and not count:
            continue
        require(size and count and offset + size <= len(data), 'Unexpected string length or count')
        value = data[offset:offset + size].decode('utf-8')
        require(value not in references, 'Duplicate pool text')
        references[value] = count
        offset += size
    require(offset == len(data), 'Unaccounted string bytes')
    return references


def uses(tables, columns, rows):
    """Include the schema's own references. Binary.Data is a stream, exported as a synthetic path."""
    result = defaultdict(Counter)
    for row in tables:
        result[row['Name']]['_Tables.Name'] += 1
    for row in columns:
        result[row['Table']]['_Columns.Table'] += 1
        result[row['Name']]['_Columns.Name'] += 1
        name, field = row['Table'], row['Name']
        if not int(row['Type']) & 0x800 or (name, field) == ('Binary', 'Data'):
            continue
        for data in rows[name]:
            value = data[field]
            if value:
                result[value][name + '.' + field] += 1
    return dict(result)


def verify(pool, observed):
    require(pool == {value: sum(refs.values()) for value, refs in observed.items()},
            'Unaccounted string or reference count')


def normalized(observed, product, version, previous):
    result = {}
    removed = 0
    for value, refs in observed.items():
        if previous and '_Validation.Description' in refs:
            require(len(refs) == 1, 'Description also used elsewhere')
            removed += refs['_Validation.Description']
            continue
        key = {product: '<product>', version: '<version>'}.get(value, value)
        require(key not in result, 'Ambiguous product substitution')
        result[key] = refs
    require('<product>' in result and '<version>' in result and removed == (104 if previous else 0),
            'Missing product fields or descriptions')
    return result


# Microsoft Windows Installer Feature, Shortcut and _Validation tables and
# Column Data Types. See docs/rust/wix-readback.md for the four references.
CATEGORIES = """Text UpperCase LowerCase Integer DoubleInteger TimeDate Identifier Property
Filename WildCardFilename Path Paths AnyPath DefaultDir RegPath Formatted FormattedSDDLText
Template Condition Guid Version Language Binary CustomSource Cabinet Shortcut""".split()


def allowed_values(rows):
    # Exclude simultaneous flags 4/8, 8/32 and 1/2. FavorLocal is zero.
    flags = [str(n) for n in range(64) if all(n & pair != pair for pair in (4 | 8, 8 | 32, 1 | 2))]
    sets = {row['Table'] + '.' + row['Column']: row['Set'].split(';') for row in rows if row['Set']}
    categories = sets.pop('_Validation.Category', [])
    require(sorted(categories) == sorted(CATEGORIES), 'Different column categories')
    require(sets == {'Feature.Attributes': flags, 'Shortcut.ShowCmd': ['1', '3', '7'],
                     '_Validation.Nullable': ['Y', 'N']}, 'Different allowed values')
    return {**sets, '_Validation.Category': categories}


def inspect(archives, revision, arch):
    manifest = ROOT / f'docs/rust/candidate-{revision[:8]}.sha256'
    pins = {k: v for v, k in (s.split() for s in manifest.read_text().splitlines())}
    label = arch if arch == 'x64' else 'arm64-experimental'
    with archive(original(archives, f'private-rust-msi-{label}-{revision}.zip', pins)) as product:
        facts = json.loads(product.read('build.json'))
        data = product.read('prototype.msi')
    previous = revision == PREVIOUS
    require(facts['revision'] == revision and facts['architecture'] == arch
            and facts['sha256'] == facts['repeatedSha256'] == digest(data), 'Different product')
    with tempfile.TemporaryDirectory() as work:
        msi = Path(work) / 'product.msi'
        msi.write_bytes(data)
        streams = dict(members(msi, 'Compound'))
        refs = parse(streams['!_StringPool'], streams['!_StringData'])
        tables, columns = table(msi, '_Tables'), table(msi, '_Columns')
        rows = {r['Name']: table(msi, r['Name'], cwd=work) for r in tables}
        fields = summary(msi)
    require(len(tables) == len(rows) == 20 and len(columns) == 104, 'Different schema')
    validation(rows['_Validation'], original=previous)
    sets = allowed_values(rows['_Validation'])
    observed = uses(tables, columns, rows)
    verify(refs, observed)
    properties = {row['Property']: row['Value'] for row in rows['Property']}
    require(properties['ProductCode'] == facts['productCode'] and properties['ProductVersion'] == facts['version']
            and fields.pop('9') == facts['packageCode'], 'Different product or package identifier')
    comment = fields.pop('6')
    require(comment == ('This installer database contains the logic and data required to install ' + fields['3'] + '.'
                        if previous else NOTICE), 'Unexpected summary text')
    retained = normalized(observed, facts['productCode'], facts['version'], previous)
    return dict(msiSha256=digest(data), allowedValues=sets, strings=len(refs), references=sum(refs.values()),
                dataSha256=digest(streams['!_StringData'])), retained, fields


def review(archives, previous, *, named=False):
    first, second = (CURRENT, NAMED_REVISION) if named else (PREVIOUS, CURRENT)
    expected = (0, 0) if named else (88, 104)
    results = {}
    for arch in ('x64', 'arm64'):
        old, before, earlier = inspect(previous, first, arch)
        current, now, fields = inspect(archives, second, arch)
        require(now == before and earlier == fields, 'Changed text, reference locations or summary')
        require((old['strings'] - current['strings'], old['references'] - current['references']) == expected,
                'Unexpected pool difference')
        results[arch] = dict(**current, previous=old, retainedUses=now, retainedSha256=digest(encode(now)))
    return dict(revision=second, previous=first, targets=results, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('--named', action='store_true', help='Compare e2845a6c to 6860e960')
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
