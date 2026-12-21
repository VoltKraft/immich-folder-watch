"""Compare the 818 historical Windows program listings with same-commit project inputs.

The private TSV records clock offsets only. A Linux listing cannot demonstrate
Windows input coverage, permission, actual delivery or recipient access.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_coverage as coverage
import candidate_donors as donors
sys.path.pop(0)


def clocks(item, inputs):
    """Report separate timing extremes only for overlapping same-revision listings."""
    if not inputs:
        return 'missing', '', '', ''
    start, end = interval(item)
    spans = []
    for row in inputs:
        if row['revision'] != item['revision']:
            raise ValueError('Different source revision')
        spans.append(interval(row))
    spans.sort()
    first, last = spans[0]
    for left, right in spans[1:]:
        if left > last:
            raise ValueError('Disjoint source windows')
        last = max(last, right)
    earlier = max(0, int((first - start).total_seconds()))
    later = max(0, int((end - last).total_seconds()))
    single = sum(left <= start and right >= end for left, right in spans)
    label = ('both' if earlier and later else 'earlier' if earlier else 'later' if later else 'within')
    return label, earlier, later, single


def interval(item):
    result = tuple(datetime.fromisoformat(item[k]) for k in ('created', 'expires'))
    if result[0] >= result[1]:
        raise ValueError('Invalid source or program times')
    return result


def selection(runs):
    """Keep distinct runs and the first combined Linux download in the index."""
    programs, inputs = [], defaultdict(list)
    for run in runs:
        system = run['workflow']
        for item in run['artifacts']:
            row = dict(item, number=run['number'], revision=run['revision'])
            name = row['name']
            if system == 'windows' and name in coverage.PROGRAMS[system]:
                programs.append(row)
            elif (system == 'windows' and name == coverage.WINDOWS_KIT
                  or system == 'linux' and (name in coverage.LINUX_KITS.values()
                                            or run['number'] == 1 and name == 'rust-flatpak-aarch64-experimental')):
                inputs[row['revision']].append(row)
    return programs, inputs


def manifests(runs, transfers):
    """Verify every revision's external file requirements against two preserved acquisition caches."""
    caches = {}
    root = {}
    for run in runs:
        if run['workflow'] != 'windows':
            continue
        revision = run['revision']
        paths = donors.pins(revision)[1]
        donor = 81 if run['number'] <= 81 else 93
        if donor == run['number']:
            kit, = (r for r in run['artifacts'] if r['name'] == coverage.WINDOWS_KIT)
            donors.check_cache(transfers / f'IFW-{revision[:8]}-private-qa.zip', revision, kit, paths)
        if caches.setdefault(donor, paths) != paths:
            raise ValueError('Different source pins within a group')
        tree = donors.git('rev-parse', '--verify', revision + '^{tree}').decode().strip()
        entries = donors.sha(donors.git('ls-tree', '-r', '-t', '-z', revision))
        root[revision] = f'{revision}\t{tree}\t{entries}\n'
    return ''.join(sorted(root.values())).encode()


def review(snapshot, trees, transfers):
    raw = snapshot.read_bytes()
    if donors.sha(raw) != coverage.SNAPSHOT:
        raise ValueError('Different candidate inventory')
    runs = json.loads(raw)['runs']
    programs, inputs = selection(runs)
    if trees.read_bytes() != manifests(runs, transfers):
        raise ValueError('Different project tree manifest')
    result = io.StringIO()
    table = csv.writer(result, delimiter='\t', lineterminator='\n')
    table.writerow('number revision artifact_id name input_ids timing earlier_seconds later_seconds single_span_count'.split())
    counts = Counter()
    for item in programs:
        refs = inputs[item['revision']]
        timing = clocks(item, refs)
        counts[timing[0]] += 1
        table.writerow([item['number'], item['revision'], item['id'], item['name'],
                        ','.join(sorted(x['id'] for x in refs)), *timing])
    return result.getvalue().encode(), dict(counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('snapshot', 'trees', 'transfers', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    raw, counts = review(args.snapshot, args.trees, args.transfers)
    with args.output.open('xb') as stream:
        stream.write(raw)
    print(hashlib.sha256(raw).hexdigest(), counts)
