"""Reconcile the historical ten open sources with the reviewed nine-archive kit."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import notice_inventory as audit
    from notice_inventory import kit_source, require, sha
finally:
    sys.path.pop(0)

HISTORY = '63888df8d5eff284b487ba89d4f5d1960a79a2cea6afcef76fa324e1d2b3d56d'
KIT = '63aa2e70fdbfb20ca9708b6a375f5805b6bb595a6db900b7bccf0e9b4c391a88'
PREVIOUS = {'zbus-lockstep v0.5.2', 'libm v0.2.16'}
OPEN = {'pxfm v0.1.30', 'vello_common v0.2.0'}
REVIEW = {
    'egui-wgpu v0.37.0': 'MIT',
    'memchr v2.8.3': 'MIT',
    'read-fonts v0.41.0': 'MIT AND BSD-3-Clause AND FTL AND LicenseRef-W3C-2023',
    'x11rb v0.13.2': 'MIT and the additional X11 grants in x11rb-credits.txt',
    'xkeysym v0.2.1': 'MIT, public domain mapping and header terms in xkeysym-credits.txt',
    'zerocopy v0.8.63': 'MIT',
}


def reconcile(history, inventory, archive):
    require(sha(history) == HISTORY, 'Different historical worksheet')
    historical = json.loads(history)
    remaining = set(historical['remainingSources'])
    require(remaining == PREVIOUS | OPEN | REVIEW.keys(), 'Unexpected open sources')
    require(sha(inventory) == audit.PROJECTED_INVENTORY, 'Different package inventory')
    packages = {p['name'] + ' v' + p['version']: p for p in json.loads(inventory)['packages']}
    require('zbus-lockstep v0.5.2' not in packages, 'Retired lockstep dependency')
    with archive.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == KIT, 'Different source TAR')
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r:') as tar:
            audit.check_retired_inputs(tar, projected=True)
    records = {}
    for key in sorted(remaining - PREVIOUS):
        row = packages[key]
        name = key.replace(' v', '-')
        record = dict(upstreamSha256=row['archiveSha256'], components=row['components'])
        if key in REVIEW:
            require(row['archiveSha256'] == kit_source.PINS[name] and row['selected'] == 'MIT',
                    'Unexpected source selection for ' + key)
            require(row['sourceProjection']['archiveSha256'] == kit_source.DERIVED[name]
                    and row['compilerTree']['transformations'] == kit_source.changes(name),
                    'Different source projection for ' + key)
            for path, digest in row['supplementalNotices'].items():
                require(sha((audit.fonts.ROOT/path).read_bytes()) == digest, 'Different notice ' + path)
            record.update(kitSha256=kit_source.DERIVED[name], retainedTerms=REVIEW[key],
                          notices=row['supplementalNotices'], compilerTree=row['compilerTree']['compilerTreeSha256'])
        else:
            require(name not in kit_source.PINS, 'Unexpected replacement for ' + key)
        records[key] = record
    return dict(records=records, remainingSources=sorted(OPEN), previousExclusions=sorted(PREVIOUS),
                historicalWorksheet=HISTORY, sourceTar=KIT, inventory=audit.PROJECTED_INVENTORY,
                projectAdditions='AGPL-3.0-only', distributionApproved=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('history', type=Path)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    canonical = json.dumps(json.loads(args.inventory.read_bytes()), sort_keys=True, separators=(',', ':'))
    print(json.dumps(reconcile(args.history.read_bytes(), canonical.encode(), args.archive),
                     sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
