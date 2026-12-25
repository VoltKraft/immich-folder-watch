"""Reconcile later listings for the previously unfinished runs with frozen operator worksheets."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import operator_inventory as inventory
import operator_msi

INDEX = {'rust-desktop-assessment': '6d79850b3eac06e42bb7938038015349624eebcdb59396a07c5234fe60d33fef',
         'rust-feasibility': '937bed8a66edd7e69b00dd3dfc1185edb8f9c3ac8a9aa8057eb55b835e8219f9'}
PINS = (operator_msi.PINS['base'], '2a7a34d172694bfdc01db7dbcb294e0cdbeb2bac2449caeca5c340c694863f2c',
        '8f7c2cc5ed35719d62bb0db920af2bb146b5f672dc532255f5d1593a41367d06')


def frozen(sheets):
    records = {}
    for path, digest in sheets:
        rows = operator_msi.read(path, digest)
        if rows.fieldnames != inventory.COLUMNS:
            raise ValueError('Different operator columns')
        for row in rows:
            uid = row['artifact_id']
            if not uid or uid in records or None in row or any(row[k] != '' for k in inventory.COLUMNS[-7:]):
                raise ValueError('Expected disjoint original worksheets with empty evidence fields')
            records[uid] = row
    return records


def selected(index, directory):
    access = inventory.access
    for name, pin in INDEX.items():
        if sha256((index / (name + '.yaml.tsv')).read_bytes()).hexdigest() != pin:
            raise ValueError('Different run index')
    runs = access.indexes(index, access.BROAD)
    pending = {key: (name, head) for key, (name, head, result) in runs.items() if not result}
    if access.rows(directory / 'repository.tsv') != [[access.REPOSITORY, 'VoltKraft/immich-folder-watch', 'public', 'false']]:
        raise ValueError('Review repository or visibility change')
    paths = sorted(directory.glob('*.tsv'))
    paths.remove(directory / 'repository.tsv')
    if {p.name for p in paths} != {run + '.tsv' for run in pending}:
        raise ValueError('Expected one listing for every previously unfinished run')
    return pending, inventory.single_runs(paths, {key: head for key, (_, head) in pending.items()})


def reconcile(records, pending, current):
    """Preserve old IDs even after expiry. Never treat a missing row as proof of deletion."""
    earlier = {uid for uid, r in records.items() if r['run_id'] in pending}
    additions, changed = {}, {}
    expired = []
    for uid, ((run, head, name, size, digest, start), end, gone) in current.items():
        workflow, revision = pending[run]
        if head != revision:
            raise ValueError('Run revision changed')
        if gone:
            expired.append(uid)
        if uid in records:
            old = records[uid]
            fields = ('run_id', 'run_revision', 'artifact_name', 'archive_bytes', 'digest', 'created_utc')
            if [old[k] for k in fields] != [run, head, name, str(size), digest, start]:
                raise ValueError('Different retained listing ' + uid)
            if old['expires_utc'] != end:
                changed[uid] = dict(previous=old['expires_utc'], observed=end)
        else:
            additions[uid] = [uid, run, head, size, digest, workflow, 'late-run', name, start, end, '', '', '', '', '']
    rows = inventory.render(additions)
    result = dict(runs=len(pending), listed=len(current), earlier=len(earlier), retained=len(earlier & current.keys()),
                  missing=sorted(earlier - current.keys()), changedExpiry=changed, markedExpired=sorted(expired),
                  additional=len(additions), observedIds=len(records)+len(additions),
                  observedRuns=len({r['run_id'] for r in records.values()} | {v[1] for v in additions.values()}),
                  supplementSha256=sha256(rows).hexdigest(), accessVerified=False, distributionApproved=False)
    return rows, result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('index', 'directory', 'base', 'wix', 'supplement', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--previous', nargs=2, action='append', metavar=('WORKSHEET', 'SHA256'), default=[])
    args = parser.parse_args()
    prior = list(zip((args.base, args.wix, args.supplement), PINS, strict=True))
    prior.extend((Path(path), digest) for path, digest in args.previous)
    content, report = reconcile(frozen(prior), *selected(args.index, args.directory))
    with args.output.open('xb') as stream:
        stream.write(content)
    print(json.dumps(report, indent=2, sort_keys=True))
