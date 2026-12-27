"""Reconcile saved candidate metadata by workflow run, including failed builds and retries."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

# The review stops before the private repository guards. New runs need their own review.
LAST = {'windows': 93, 'linux': 98}
ID = re.compile('[1-9][0-9]*')
PAIRS = {
    'windows': {'private-rust-msi-x64': 'windows-x64-sources',
                'private-rust-msi-arm64-experimental': 'windows-arm64-sources',
                'desktop-consumer-windows-x64': 'windows-x64-sources'},
    'linux': {'desktop-consumer-linux-x64': 'rust-linux-inputs-x86_64'},
}
for arch in ('x86_64', 'aarch64-experimental'):
    for kind in ('portable', 'flatpak'):
        PAIRS['linux'][f'rust-{kind}-{arch}'] = f'rust-linux-inputs-{arch}'
SOURCE = PAIRS['windows'] | PAIRS['linux']
WORKFLOW = {name: system for system, pairs in PAIRS.items() for name in (*pairs, *pairs.values())}


def rows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        yield from csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE)


def compare(items):
    """Report nominal windows for separate downloads. Do not infer copying or license coverage."""
    for name, source in SOURCE.items():
        if name not in items:
            continue
        if source not in items:
            yield dict(binary=name, source=source, missing=True)
            continue
        start, end = items[name]
        available, expires = items[source]
        yield dict(binary=name, source=source, missing=False,
                   beforeSeconds=max(0, int((available - start).total_seconds())),
                   afterSeconds=max(0, int((end - expires).total_seconds())))


def review(directory, limits=LAST):
    """Read the documented TSV snapshot and keep each run's comparisons independent."""
    counts, records, seen, runs = Counter(), [], set(), set()
    for os_name, limit in limits.items():
        numbers = set()
        for number, run, attempt, revision, outcome in rows(directory / f'{os_name}.tsv'):
            number = int(number)
            if number > limit:
                continue
            if (not ID.fullmatch(run) or run in runs or number in numbers
                    or not re.fullmatch('[0-9a-f]{40}', revision) or int(attempt) < 1):
                raise ValueError(f'Unexpected run identity at {os_name} {number}')
            numbers.add(number)
            runs.add(run)
            items = {}
            artifacts = []
            for key, filename, size, digest, created, expiry, expired, head in rows(directory / f'{run}.tsv'):
                name = filename.removesuffix('-' + revision)
                if name in WORKFLOW and WORKFLOW[name] != os_name:
                    raise ValueError(f'Unexpected artifact {name} in {os_name} workflow')
                start, end = (datetime.strptime(t, '%Y-%m-%dT%H:%M:%SZ') for t in (created, expiry))
                if (head != revision or name == filename or not name or name in items or not ID.fullmatch(key)
                        or key in seen or int(size) <= 0 or expired not in ('true', 'false') or start >= end
                        or not re.fullmatch('sha256:[0-9a-f]{64}', digest)):
                    raise ValueError(f'Unexpected artifact identity or dates in run {run}')
                seen.add(key)
                items[name] = start, end
                counts[name] += 1
                artifacts.append(dict(id=key, name=name, bytes=int(size), digest=digest, created=created,
                                      expires=expiry, expired=expired == 'true'))
            records.append(dict(workflow=os_name, number=number, id=run, attempts=int(attempt),
                                revision=revision, outcome=outcome, artifacts=sorted(artifacts, key=lambda a: a['id']),
                                comparisons=list(compare(items))))
        if numbers != set(range(1, limit + 1)):
            raise ValueError(f'Incomplete {os_name} workflow history')
    summary = {}
    for kind in SOURCE:
        tests = [t for run in records for t in run['comparisons'] if t['binary'] == kind]
        summary[kind] = dict(total=len(tests), missing=sum(t['missing'] for t in tests),
                             before=sum(t.get('beforeSeconds', 0) > 0 for t in tests),
                             after=sum(t.get('afterSeconds', 0) > 0 for t in tests))
    return dict(artifacts=len(seen), counts=counts, windows=summary,
                runs=sorted(records, key=lambda r: (r['workflow'], r['number'])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='private directory with both run indexes and artifact TSVs')
    parser.add_argument('output', type=Path, help='new private JSON report')
    args = parser.parse_args()
    result = review(args.directory)
    raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    with args.output.open('xb') as stream:
        stream.write(raw)
    print(hashlib.sha256(raw).hexdigest(), len(result['runs']), result['artifacts'])
    print(json.dumps(result['windows'], sort_keys=True))
