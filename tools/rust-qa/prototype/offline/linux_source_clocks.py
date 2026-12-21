"""Index same-revision source listing times for historical Linux program downloads.

The private report preserves the original same-run reference. Other targets
and overlapping intervals are timing evidence only, not a source offer.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_coverage as coverage
from candidate_sources import clocks
import operator_msi

SCOPES = ('target', 'linux', 'all')
MIXED = '16621976946'
FIELDS = 'run_number run_id revision artifact_id name created_utc expires_utc reference_id later_seconds'.split()


def timing(program, inputs):
    label, early, late, single = clocks(program, inputs)
    if label == 'within':
        if any(i['artifact_id'] == program['artifact_id'] for i in inputs):
            label = 'bundled'
        else:
            label = 'single' if single else 'combined'
    return [','.join(sorted(i['artifact_id'] for i in inputs)), label, early, late]


def comparisons(rows):
    by_id = operator_msi.unique(rows, 'artifact_id')
    sources = defaultdict(list)
    programs = []
    for row in by_id.values():
        item = dict(row, created=row['created_utc'], expires=row['expires_utc'])
        name = item['name']
        if item['workflow'] == 'windows':
            if name == coverage.WINDOWS_KIT:
                sources[item['revision']].append(item)
        elif item['workflow'] == 'linux':
            if name in coverage.LINUX_KITS.values() or item['artifact_id'] == MIXED:
                sources[item['revision']].append(item)
            if name in coverage.PROGRAMS['linux']:
                programs.append(item)
    for program in programs:
        arch = coverage.PROGRAMS['linux'][program['name']]
        same_commit = sources[program['revision']]
        linux = [r for r in same_commit if r['workflow'] == 'linux']
        target = [r for r in linux if r['name'] == coverage.LINUX_KITS[arch] or r['artifact_id'] == MIXED and arch == 'arm64']
        if program['artifact_id'] == MIXED:
            if (program['name'] != 'rust-flatpak-aarch64-experimental' or program['run_number'] != '1'
                    or program['reference_id'] or program['later_seconds']):
                raise ValueError('Different first mixed download')
        else:
            original = [row for row in target if row['run_id'] == program['run_id']]
            if len(original) != 1 or original[0]['artifact_id'] != program['reference_id']:
                raise ValueError('Different target or run reference')
            _, early, late, _ = clocks(program, original)
            if early or str(late) != program['later_seconds']:
                raise ValueError('Different original offset')
        yield program, [timing(program, refs) for refs in (target, linux, same_commit)]


def review(path):
    rows = operator_msi.read(path, operator_msi.PINS['candidate'])
    output = io.StringIO()
    table = csv.writer(output, delimiter='\t', lineterminator='\n')
    table.writerow(FIELDS + [scope + '_' + key for scope in SCOPES
                            for key in ('input_ids', 'timing', 'earlier_seconds', 'later_seconds')])
    counts = {scope: Counter() for scope in SCOPES}
    for program, groups in comparisons(rows):
        table.writerow([program[key] for key in FIELDS] + [v for group in groups for v in group])
        for scope, group in zip(SCOPES, groups):
            counts[scope][group[1]] += 1
    if sum(counts['all'].values()) != 476 or counts['all']['bundled'] != 1:
        raise ValueError('Incomplete Linux inventory')
    return output.getvalue().encode(), counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worksheet', type=Path, help='Original private candidate worksheet TSV')
    parser.add_argument('output', type=Path, help='New private report TSV')
    args = parser.parse_args()
    data, summary = review(args.worksheet)
    with args.output.open('xb') as stream:
        stream.write(data)
    print(hashlib.sha256(data).hexdigest(), json.dumps(summary, sort_keys=True))
