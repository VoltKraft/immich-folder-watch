"""Index the frozen linked and final MSI listings, x64 kit times and separate local media references."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import hashlib
import io
from pathlib import Path

PINS = {
    'base': '2c99409c37e15a48aa3306c6255628502fa69c2b1226495da8bcec4925913299',
    'candidate': '1166e4f814958b5cd227d555f799d5d23e29cd28136945b88dcca835149afeb7',
    'dvd': '8e6d0b81fba3025da635fde1043448b8f4f91797286023ec8cf6b5d6fc2a11d5',
}
VENDOR = 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0'
HEADER = ('run_number run_id revision sdk action target stage artifact_id digest payload_id '
          'x64_kit_id comparison scheduled_after_kit_seconds local_x64_dvd_sha256').split()


def read(path, pin):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('Different frozen worksheet')
    return csv.DictReader(io.StringIO(raw.decode()), delimiter='\t')


def unique(rows, key):
    result = {}
    for row in rows:
        identity = row[key]
        if identity in result:
            raise ValueError('Repeated ' + key)
        result[identity] = row
    return result


def clocks(item, kit):
    if not kit:
        if item['reference_id'] or item['comparison'] != 'no-separate-kit' or item['later_seconds']:
            raise ValueError('Unexpected kit reference')
        return ''
    if item['reference_id'] != kit['artifact_id'] or item['run_id'] != kit['run_id']:
        raise ValueError('Different source reference')
    expiry = datetime.fromisoformat
    seconds = (expiry(item['expires_utc']) - expiry(kit['expires_utc'])).total_seconds()
    if seconds <= 0 or str(int(seconds)) != item['later_seconds']:
        raise ValueError('Different expiry comparison')
    return item['later_seconds']


def media_digest(record, payload):
    if not record:
        return ''
    if (any(record[k] != payload[k] for k in ('revision', 'run_id', 'run_number'))
            or record['payload_id'] != payload['artifact_id']
            or 'sha256:' + record['payload_sha256'] != payload['digest']
            or payload['name'] != 'windows-payload-x64' or record['wix_nupkg_sha256'] != VENDOR):
        raise ValueError('Different local media reference')
    return record['dvd_sha256']


def join(base, candidate, dvd):
    inventory = unique(base, 'artifact_id')
    media = unique(dvd, 'run_id')
    rows = unique((r for r in candidate if r['workflow'] == 'windows'), 'artifact_id')
    runs = {}
    for uid, item in rows.items():
        fields = {k: item[k] for k in ('run_id', 'digest', 'created_utc', 'expires_utc', 'comparison', 'reference_id')}
        fields.update(run_revision=item['revision'], artifact_name=item['name'] + '-' + item['revision'])
        if any(inventory[uid][k] != v for k, v in fields.items()):
            raise ValueError('Different inventory record')
        group = runs.setdefault(int(item['run_number']), {})
        if item['name'] in group:
            raise ValueError('Repeated workflow output')
        group[item['name']] = item
    if len(rows) != 905 or len(inventory) != 22484 or set(runs) != set(range(1, 94)):
        raise ValueError('Different run coverage')
    out = io.StringIO()
    table = csv.writer(out, delimiter='\t', lineterminator='\n')
    table.writerow(HEADER)
    counts = Counter()
    for number, group in sorted(runs.items()):
        kit = group.get('windows-x64-sources')
        for target in ('x64', 'arm64'):
            payload = group.get('windows-payload-' + target)
            if not payload:
                continue
            run = payload['run_id']
            disc = media_digest(media.pop(run, None), payload) if target == 'x64' else ''
            sdk = 'vendor' if number <= 81 else 'source'
            action = 'Util' if number <= 13 else 'guard'
            for stage, name in [('linked', 'windows-linked-' + target),
                                ('final', 'private-rust-msi-' + ('x64' if target == 'x64' else 'arm64-experimental'))]:
                if name not in group and stage == 'final':
                    continue
                item = group[name]
                if (item['run_id'], item['revision']) != (run, payload['revision']):
                    raise ValueError('Different payload reference')
                gap = clocks(item, kit)
                table.writerow([number, run, item['revision'], sdk, action, target, stage, item['artifact_id'],
                                item['digest'], payload['artifact_id'], item['reference_id'], item['comparison'], gap, disc])
                counts[sdk + '-' + action] += 1
    if media or counts != {'vendor-Util': 50, 'vendor-guard': 272, 'source-guard': 29}:
        raise ValueError('Incomplete media or installer coverage')
    return out.getvalue().encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in (*PINS, 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    result = join(*(read(getattr(args, key), pin) for key, pin in PINS.items()))
    with args.output.open('xb') as stream:
        stream.write(result)
    print(hashlib.sha256(result).hexdigest(), len(result.splitlines()) - 1)
