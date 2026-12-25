"""Reconcile private GitHub metadata for Windows VM runs through the public upload guards."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re


# Each endpoint includes its first guarded run. Do not silently include later pushes.
LAST = {'x64-build': 399, 'x64-gui-build': 390, 'x64-tray-build': 190,
        'x64-combined-build': 423, 'x64-storage-build': 304, 'x64-yaml-build': 46,
        'device-recovery': 7}
GUARD = '141a3aad1dcf83a9ebf6e5b7797977a4bbe825ad'
CANDIDATES = '421a22c0b2f191851dc931967d01101b86851ba5c223b00ff1e1a5f5368eceb2'
REPOSITORY = '1152889808'


def rows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE))


def date(text):
    return datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ')


def compare(item, candidate):
    """Compare nominal times only. The product archive cannot prove coverage for VM inputs."""
    if candidate is None:
        return {'comparison': 'noCandidateRun'}
    by_name = {a['name']: a for a in candidate['artifacts']}
    result = dict(candidateRun=candidate['id'], comparison='noListedKit')
    if other := by_name.get(item['name']):
        result.update(sameName=other['id'], sameDigest=other['digest'] == item['digest'])
    if source := by_name.get('windows-x64-sources'):
        result.update(comparison='sameRevision', kit=source['id'],
                      beforeSeconds=max(0, int((date(source['created']) - date(item['created'])).total_seconds())),
                      afterSeconds=max(0, int((date(item['expires']) - date(source['expires'])).total_seconds())))
    return result


def review(directory, limits=LAST, expected=CANDIDATES):
    """Return a deterministic inventory. Reject gaps, mixed workflow identities and partial pages."""
    repository, = rows(directory / 'repository.tsv')
    if (repository[:2] != [REPOSITORY, 'VoltKraft/immich-folder-watch']
            or repository[2:] not in (['public', 'false'], ['private', 'true'])):
        raise ValueError('Unexpected repository identity or visibility')
    raw = (directory / 'candidate-access.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('Unexpected candidate snapshot')
    candidates = json.loads(raw)['runs']
    windows = {run['revision']: run for run in candidates if run['workflow'] == 'windows'}
    seen = {a['id'] for run in candidates for a in run['artifacts']}
    runs = {run['id'] for run in candidates}
    records = []
    for key, limit in limits.items():
        numbers = set()
        for seq, run, attempt, revision, outcome, branch, path, start in rows(directory / f'{key}.tsv'):
            number = int(seq)
            if (not re.fullmatch('[1-9][0-9]*', run) or run in runs or number in numbers
                    or branch != 'rewrite/rust' or path != f'.github/workflows/rust-windows-{key}.yaml'
                    or not re.fullmatch('[0-9a-f]{40}', revision) or int(attempt) < 1
                    or outcome not in ('success', 'failure', 'startup_failure', 'skipped')):
                raise ValueError(f'Unexpected run in {key} {seq}')
            numbers.add(number)
            runs.add(run)
            started = date(start)
            (count,), *entries = rows(directory / f'{run}.tsv')
            if int(count) != len(entries):
                raise ValueError(f'Incomplete artifact page in run {run}')
            if number == limit and (revision != GUARD or outcome != 'skipped' or entries):
                raise ValueError(f'Unexpected upload guard result for {key}')
            artifacts = []
            names = set()
            for uid, filename, size, digest, created, expiry, expired, head, owner, ref, repo in entries:
                name = filename.removesuffix('-' + revision)
                if (owner != run or repo != REPOSITORY or ref != branch or head != revision
                        or not re.fullmatch('[1-9][0-9]*', uid) or uid in seen or int(size) <= 0
                        or name == filename or not name or name in names
                        or not re.fullmatch('sha256:[0-9a-f]{64}', digest)
                        or expired not in ('true', 'false') or not started <= date(created) < date(expiry)):
                    raise ValueError(f'Unexpected artifact in run {run}')
                seen.add(uid)
                names.add(name)
                item = dict(id=uid, name=name, bytes=int(size), digest=digest, created=created,
                            expires=expiry, expired=expired == 'true')
                item.update(compare(item, windows.get(revision)))
                artifacts.append(item)
            records.append(dict(workflow=key, number=number, id=run, attempts=int(attempt),
                                revision=revision, outcome=outcome, created=start,
                                artifacts=sorted(artifacts, key=lambda a: a['id'])))
        if numbers != set(range(1, limit + 1)):
            raise ValueError(f'Incomplete workflow history for {key}')
    items = [a for run in records for a in run['artifacts']]
    return dict(visibility=repository[2], candidateSha256=expected, artifacts=len(items),
                counts=Counter(a['name'] for a in items), comparisons=Counter(a['comparison'] for a in items),
                before=sum(a.get('beforeSeconds', 0) > 0 for a in items),
                after=sum(a.get('afterSeconds', 0) > 0 for a in items),
                sameName=sum('sameName' in a for a in items),
                sameDigest=sum(a.get('sameDigest', False) for a in items),
                earliestUnexpired=min((a['expires'] for a in items if not a['expired']), default=None),
                runs=sorted(records, key=lambda run: (run['workflow'], run['number'])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='private directory with TSVs and the candidate snapshot')
    parser.add_argument('output', type=Path, help='new private JSON report')
    args = parser.parse_args()
    result = review(args.directory)
    raw = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    with args.output.open('xb') as stream:
        stream.write(raw)
    print(hashlib.sha256(raw).hexdigest(), len(result['runs']), result['artifacts'])
    print(json.dumps({key: value for key, value in result.items() if key != 'runs'}, sort_keys=True))
