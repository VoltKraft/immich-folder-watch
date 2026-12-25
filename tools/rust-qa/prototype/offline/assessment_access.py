"""Reconcile branch-filtered artifact listings, workflow indexes and earlier delivery reviews."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re


# Last run numbers before the new upload guards. Ubuntu editor used ci.yaml dispatch 427.
ASSESSMENTS = {'rust-compatibility': 96, 'rust-legacy-install': 46, 'rust-linux-arm64-combined': 1,
               'rust-linux-notification': 11, 'rust-linux-ordinary-combined': 159, 'rust-linux-plasma': 150,
               'rust-linux-worker-budget': 1, 'rust-realtime': 60, 'ci': 427,
               'rust-windows-arm64-display': 74, 'rust-windows-arm64-notification': 16,
               'rust-windows-arm64-ordinary-combined': 369, 'rust-windows-arm64-writer': 6,
               'rust-windows-installed-upload': 71, 'rust-windows-msi-interop': 82}
BROAD = {'rust-desktop-assessment': 870, 'rust-feasibility': 871}
EARLIER = {'candidate': '421a22c0b2f191851dc931967d01101b86851ba5c223b00ff1e1a5f5368eceb2',
           'vm': '06ea674f1873ca5f4bd002e180d22163124cecfbb6417bfa97acfbf2c3527ea8'}
REPOSITORY = '1152889808'


def rows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE))


def indexes(directory, limits):
    """Match the exact run ID, branch and workflow path even when commits coincide."""
    runs = {}
    for key, limit in limits.items():
        numbers = set()
        for seq, run, attempt, head, result, branch, path, start in rows(directory / f'{key}.yaml.tsv'):
            if (not re.fullmatch('[1-9][0-9]*', run) or run in runs or int(seq) in numbers
                    or int(attempt) < 1 or not re.fullmatch('[0-9a-f]{40}', head)
                    or branch != 'rewrite/rust' or path != f'.github/workflows/{key}.yaml'
                    or key == 'ci' and run != '46127122015'):
                raise ValueError(f'Unexpected run in {key}')
            numbers.add(int(seq))
            runs[run] = key, head, result
        if numbers != ({427} if key == 'ci' else set(range(1, limit + 1))):
            raise ValueError(f'Incomplete run sequence in {key}')
    return runs


def previous(directory, expected, heads):
    """Index earlier records by artifact ID without assuming that any are still available."""
    known = {}
    for key, digest in expected.items():
        raw = (directory / f'{key}-access.json').read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f'Changed {key} baseline')
        for run in json.loads(raw)['runs']:
            if heads.setdefault(run['id'], run['revision']) != run['revision']:
                raise ValueError('Earlier run revision differs')
            for item in run['artifacts']:
                uid = item['id']
                if uid in known:
                    raise ValueError('Overlapping baseline IDs')
                known[uid] = key, run, item
    return known


def summarize(items):
    return dict(listed=len(items), runs=len({a['run'] for a in items}),
                commits=len({a['revision'] for a in items}),
                earliest=min((a['expiry'] for a in items if not a['expired']), default=None),
                expiries=Counter(a['expiry'][:10] for a in items if not a['expired']),
                outcomes=Counter(a['outcome'] for a in items))


def collect(entries, heads, items, context, *, expected_run=None):
    """Apply the same identity checks to repository pages and single-run observations."""
    for uid, name, size, digest, start, end, expired, head, run, branch, repo, origin in entries:
        if (uid in items or not re.fullmatch('[1-9][0-9]*', uid) or not name or int(size) < 1
                or not re.fullmatch('sha256:[0-9a-f]{64}', digest) or expired not in ('true', 'false')
                or not re.fullmatch('[1-9][0-9]*', run) or not re.fullmatch('[0-9a-f]{40}', head)
                or branch != 'rewrite/rust' or repo != REPOSITORY or origin != REPOSITORY
                or datetime.strptime(start, '%Y-%m-%dT%H:%M:%SZ') >= datetime.strptime(end, '%Y-%m-%dT%H:%M:%SZ')):
            raise ValueError(f'Unexpected artifact in {context}')
        if expected_run is not None and run != expected_run:
            raise ValueError('Artifact in the wrong run listing')
        if heads.setdefault(run, head) != head:
            raise ValueError('Artifact run revision differs')
        identity = run, head, name, int(size), digest, start
        items[uid] = identity, end, expired == 'true'


def listings(directory, heads):
    """Read consecutive pages and enforce one revision per run across snapshots."""
    if rows(directory / 'repository.tsv') != [[REPOSITORY, 'VoltKraft/immich-folder-watch', 'public', 'false']]:
        raise ValueError('Different repository or visibility')
    pages = {p.name for p in directory.glob('[0-9]*.tsv')}
    if pages != {f'{i}.tsv' for i in range(1, len(pages) + 1)}:
        raise ValueError('Incomplete or ambiguous pagination')
    items = {}
    returned = 0
    total = None
    for page in range(1, len(pages) + 1):
        (reported, count), *entries = rows(directory / f'{page}.tsv')
        if total is None:
            total = int(reported)
        if (total != int(reported) or not len(entries) <= int(count) <= 100
                or page < len(pages) and int(count) != 100):
            raise ValueError(f'Inconsistent page {page}')
        returned += int(count)
        collect(entries, heads, items, f'page {page}')
    if not total or len(pages) != (total + 99) // 100 or returned > total:
        raise ValueError('Incomplete pagination')
    return total, returned, items


def pending_runs(directory, baseline, limits=BROAD):
    """Recheck only runs with blank conclusions in the saved indexes, even if previously empty."""
    runs = indexes(baseline, limits)
    heads = {run: head for run, (_, head, _) in runs.items()}
    prior = listings(baseline, heads)[2]
    if rows(directory / 'repository.tsv') != rows(baseline / 'repository.tsv'):
        raise ValueError('Repository or visibility changed')
    selected = {run for run, (_, _, conclusion) in runs.items() if not conclusion}
    if {p.name for p in directory.glob('[0-9]*.tsv')} != {run + '.tsv' for run in selected}:
        raise ValueError('Expected exactly the previously pending runs')
    current = {}
    for run in sorted(selected):
        (total, returned), *entries = rows(directory / (run + '.tsv'))
        if total != returned or total != str(len(entries)) or len(entries) > 100:
            raise ValueError('Incomplete single-run listing for ' + run)
        collect(entries, heads, current, run, expected_run=run)
    changes = {}
    for uid, (identity, expiry, expired) in current.items():
        run, revision, name, size, digest, start = identity
        if uid in prior:
            if identity != prior[uid][0]:
                raise ValueError('Changed retained artifact ' + uid)
            continue
        changes[uid] = dict(run=run, revision=revision, workflow=runs[run][0], name=name,
                            bytes=size, digest=digest, created=start, expiry=expiry, expired=expired)
    earlier = {uid for uid, (identity, _, _) in prior.items() if identity[0] in selected}
    return dict(runs=len(selected), earlier=len(earlier), listed=len(current),
                missing=sorted(earlier - current.keys()), additional=changes)


def review(directory, limits=ASSESSMENTS | BROAD, expected=EARLIER, *, baseline=None):
    """Compare retained IDs with optional older pages. Keep current expiry and counts."""
    runs = indexes(directory, limits)
    heads = {run: head for run, (_, head, _) in runs.items()}
    known = previous(directory, expected, heads)
    prior = listings(baseline, heads)[2] if baseline is not None else {}
    total, returned, current = listings(directory, heads)
    groups = defaultdict(list)
    items = {}
    for uid, (identity, end, expired) in current.items():
        if uid in prior and prior[uid][0] != identity:
            raise ValueError(f'Changed artifact identity for {uid}')
        run, head, name, size, digest, start = identity
        group, _, outcome = runs.get(run, ('other', head, 'unknown'))
        if uid in known:
            group, old, item = known[uid]
            if (run in runs or old['id'] != run or old['revision'] != head
                    or item['digest'] != digest or item['bytes'] != size
                    or item.get('created') != start or item['name'] + '-' + head != name):
                raise ValueError('Changed or overlapping earlier listing')
            outcome = old['outcome']
        entry = dict(run=run, revision=head, group=group, outcome=outcome or 'pending',
                     expiry=end, expired=expired)
        items[uid] = entry
        groups[group].append(entry)
    return dict(reported=total, returned=returned, unaccounted=total - returned,
                all=summarize(list(items.values())), assessments=summarize(
                    [item for key in limits if key not in BROAD for item in groups[key]]),
                groups={key: summarize(groups[key]) for key in (*limits, *expected, 'other')},
                earlierMissing=sorted(known.keys() - items.keys()), entries=items)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='private directory with filtered TSVs and the two earlier inventories')
    parser.add_argument('output', type=Path, help='new private JSON report')
    parser.add_argument('--baseline', type=Path, help='earlier verified directory with repository.tsv and numbered pages')
    parser.add_argument('--pending-runs', action='store_true',
                        help='compare single-run TSVs for the two broad workflows pending in the baseline')
    args = parser.parse_args()
    if args.pending_runs:
        if args.baseline is None:
            parser.error('--pending-runs requires --baseline')
        result = pending_runs(args.directory, args.baseline)
    else:
        result = review(args.directory, baseline=args.baseline)
    raw = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    with args.output.open('xb') as stream:
        stream.write(raw)
    if args.pending_runs:
        print(hashlib.sha256(raw).hexdigest(), result['runs'], result['earlier'], result['listed'],
              len(result['additional']), len(result['missing']))
    else:
        print(hashlib.sha256(raw).hexdigest(), result['all']['listed'], result['assessments']['listed'],
              result['unaccounted'], result['all']['earliest'])
