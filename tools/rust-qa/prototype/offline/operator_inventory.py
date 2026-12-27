"""Join retained rewrite/rust listings and logged Linux copies for private review. No network access."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessment_access as access
import candidate_coverage as candidate

# Fixed observations. An expired or missing item must never silently disappear from this worksheet.
PAGES = '54462cf8d6941190eaa29f14a81c8337f28d7b58e32064bdbf3bd80717770d5f'
RUNS = {'by-run': '1e12e02a337c29501eb2d6861293b5cf307fa05ebf79a0e2fe744097ba96832d',
        'other': '3124f3447624545e20d2350e6ea2db71cd5a19c0512c33a5ec01783b152d59d8'}
BASE = 'b2dae1ef6f100980407b6238ff9bfd7a302dd3ab5bd674f8264d96dea9236810'
REPLAYS = 'ff51474aaf55147d7af1cac8d783abba5aad3c8c2ce692acd949cf537803d9b3'
IDS = '47eb2ee6fce96dca2535c480b17f71549945821b556418799730b82937589372'
COLUMNS = ('artifact_id run_id run_revision archive_bytes digest group observation artifact_name '
           'created_utc expires_utc logged_utc package_revision report_id comparison reference_id '
           'visibility_record delivery_record terms_record notice_record source_record '
           'recipient_trial_record remedy_record').split()


def numbered(directory, pin):
    files = sorted(directory.glob('[0-9]*.tsv'))
    digest = sha256()
    for path in files:
        digest.update(path.name.encode() + b'\n' + path.read_bytes())
    if digest.hexdigest() != pin:
        raise ValueError('Different page or run snapshot')
    return files


def single_runs(paths, heads):
    result = {}
    for path in paths:
        (total, returned), *entries = access.rows(path)
        if total != returned or returned != str(len(entries)) or len(entries) > 100:
            raise ValueError('Incomplete individual listing')
        access.collect(entries, heads, result, path.stem, expected_run=path.stem)
    return result


def merge(items, latest, origin, label):
    """These frozen observations agree on identity, scheduled expiry and expiry flag."""
    for uid, item in latest.items():
        if uid in items:
            if items[uid] != item:
                raise ValueError('Conflicting observation for ' + uid)
        else:
            items[uid] = item
            origin[uid] = label


def logged(row, items):
    # The commit that ran a replay is often different from the package's source revision.
    report, source = row['report_id'], row['source_id']
    for uid, run, revision, digest in (
            (report, row['run'], row['driver'], row['report_sha256']),
            (source, row['source_run'], row['revision'], row['source_sha256'])):
        if uid not in items:
            raise ValueError('Missing replay reference')
        (actual_run, head, _, _, actual_digest, _), _, _ = items[uid]
        if (actual_run, head, actual_digest) != (run, revision, 'sha256:' + digest):
            raise ValueError('Different replay reference')
    if row['package_id'] in items:
        raise ValueError('Replay ID already listed')
    return [row['package_id'], row['run'], row['driver'], row['package_bytes'], 'sha256:' + row['package_sha256'],
            'linux-replay', 'upload-log', '', '', '', row['package_logged'], row['revision'], report,
            row['role'], source]


def render(records):
    lines = ['\t'.join(COLUMNS)]
    for uid in sorted(records):
        values = list(map(str, records[uid]))
        if len(values) != len(COLUMNS) - 7 or values[0] != uid or any(
                '\t' in v or '\n' in v or '\r' in v or v.startswith(('=', '+', '-', '@')) for v in values):
            raise ValueError('Invalid worksheet row')
        lines.append('\t'.join(values + [''] * 7))
    return ('\n'.join(lines) + '\n').encode()


def review(index, updates, replays):
    numbered(index, PAGES)
    baseline = access.review(index)
    if sha256((json.dumps(baseline, sort_keys=True, indent=2) + '\n').encode()).hexdigest() != BASE:
        raise ValueError('Different assessment index')
    workflows = access.indexes(index, access.BROAD)
    heads = {key: value[1] for key, value in workflows.items()}
    items = access.listings(index, heads)[2]
    origin = dict.fromkeys(items, 'baseline')
    for label, pin in RUNS.items():
        root = updates / label
        if access.rows(root / 'repository.tsv') != access.rows(index / 'repository.tsv'):
            raise ValueError('Different repository')
        merge(items, single_runs(numbered(root, pin), heads), origin, label)

    runs = json.loads((index / 'candidate-access.json').read_bytes())['runs']
    table = candidate.worksheet(runs, candidate.coverage(runs))
    references = {row['artifact_id']: row for row in csv.DictReader(io.StringIO(table.decode()), delimiter='\t')}
    records = {}
    for uid, ((run, head, name, size, digest, start), end, _) in items.items():
        group = baseline['entries'].get(uid, {}).get('group')
        if group is None:
            group = workflows[run][0] if origin[uid] == "by-run" else '-'.join(name.split('-')[:2])
        ref = references.get(uid, {})
        records[uid] = [uid, run, head, size, digest, group, origin[uid], name, start, end, '', '', '',
                        ref.get('comparison', ''), ref.get('reference_id', '')]

    raw = replays.read_bytes()
    if sha256(raw).hexdigest() != REPLAYS:
        raise ValueError('Different replay log')
    for row in csv.DictReader(io.StringIO(raw.decode()), delimiter='\t'):
        record = logged(row, items)
        if record[0] in records:
            raise ValueError('Repeated replay ID')
        records[record[0]] = record
    if sha256(''.join(k + '\n' for k in sorted(records)).encode()).hexdigest() != IDS:
        raise ValueError('Different artifact population')
    return render(records), Counter(row[6] for row in records.values())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('index', 'updates', 'replays', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    raw, counts = review(args.index, args.updates, args.replays)
    with args.output.open('xb') as stream:
        stream.write(raw)
    print(sha256(raw).hexdigest(), sum(counts.values()), dict(counts))
