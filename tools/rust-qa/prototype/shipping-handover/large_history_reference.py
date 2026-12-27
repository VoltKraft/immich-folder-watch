"""Reconstruct the synthetic retired account independently of SQLite and both workers."""
import argparse
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path


COUNT = 320_000


def reference():
    """Stream ordered v1 records including the final account row."""
    digest = hashlib.sha256()
    scope = hashlib.sha256(b'http://127.0.0.1:9/api\nsynthetic-retired-account').hexdigest()
    folder = '/tmp/retired/Photos/Archive of uploaded originals/Family camera library'
    start = datetime(2015, 1, 1)
    size = 0
    for i in range(1, COUNT + 1):
        captured = start + timedelta(minutes=i * 7)
        day = captured.date().isoformat()
        album = 'Camera roll ' + day[:7]
        path = f'{album}/{day}/IMG_{captured:%Y%m%d_%H%M%S}_{i:06}.jpg'
        asset = f'6ad66723-f5af-4f34-963c-{i:012x}'
        modified = captured.isoformat() + '.0000000+00:00'
        completed = captured + timedelta(minutes=1)
        synced = completed.isoformat() + '.0000000+00:00'
        row = (i, scope, folder, folder, path, path, asset, album, 1048576 + (i * 7919) % 8388608,
               modified, i % 2, 0, synced, None)
        size += sum(len(value) for value in row if isinstance(value, str))
        digest.update((repr(row) + '\n').encode('ascii'))
    digest.update(repr((1, scope, synced)).encode('ascii'))
    elapsed = completed - datetime.min
    ticks = (elapsed.days * 86400 + elapsed.seconds) * 10_000_000
    return dict(historicalRows=COUNT, historicalTextBytes=size, historicalRowsAndIdsSha256=digest.hexdigest(),
                retiredClockUtcTicks=ticks)


def compare(report, expected):
    """Check only the former account and the two live row IDs in a completed trial."""
    fields = dict(expected)
    ticks = fields.pop('retiredClockUtcTicks')
    fields.update(historyAccountClockPreserved=True, importedRowId=COUNT + 1, uploadedRowId=COUNT + 1)
    for name, value in fields.items():
        if type(report.get(name)) is not type(value) or report[name] != value:
            raise ValueError(f'Unexpected or missing {name}')
    if 'shippingReturn' in report:
        reader = report['shippingReturn']['shippingReadback']
        if reader['retiredPoints'] != COUNT or reader['retiredClockUtcTicks'] != ticks:
            raise ValueError('Shipping reader count or clock mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reports', type=Path, nargs='*', help='Optional retired-account trial JSON files')
    args = parser.parse_args()
    expected = reference()
    if expected != dict(historicalRows=320000, historicalTextBytes=143680000,
                        historicalRowsAndIdsSha256='1ad2c3b6b64321da9172faa2ec22b06ac5203bb5eff0f97384a4050240e77110',
                        retiredClockUtcTicks=636900672600000000):
        raise ValueError('Reconstruction differs from the reviewed v1 history')
    for path in args.reports:
        compare(json.loads(path.read_bytes()), expected)
    print(json.dumps(dict(expected, reportsCompared=len(args.reports)), indent=2))


if __name__ == '__main__':
    main()
