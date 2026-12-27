"""Measure upload and expiry offsets for the frozen candidate runs, including intermediate copies."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess


SNAPSHOT = '421a22c0b2f191851dc931967d01101b86851ba5c223b00ff1e1a5f5368eceb2'
WINDOWS_KIT = 'windows-x64-sources'
LABELS = {'windows': {'x64': 'x64', 'arm64': 'arm64-experimental'},
          'linux': {'x64': 'x86_64', 'arm64': 'aarch64-experimental'}}
LINUX_KITS = {arch: f'rust-linux-inputs-{label}' for arch, label in LABELS['linux'].items()}
REPORTS = {'rust-gnome-flatpak', 'rust-gnome-portable', 'rust-immich-linux-x64'}
PROGRAMS = {'windows': {'desktop-consumer-windows-x64': 'x64', 'private-rust-msi-x64': 'x64',
                        'private-rust-msi-arm64-experimental': 'arm64'},
            'linux': {'desktop-consumer-linux-x64': 'x64'}}
for arch, label in LABELS['linux'].items():
    for stage in ('support', 'compiler', 'payload', 'linked'):
        PROGRAMS['windows'][f'windows-{stage}-{arch}'] = arch
    for stage in ('portable', 'flatpak'):
        PROGRAMS['linux'][f'rust-{stage}-{label}'] = arch


def compare(run, label, programs, reference):
    """Measure one listing or a target's full span against a reference in the same run."""
    row = dict(number=run['number'], run=run['id'], outcome=run['outcome'], label=label,
               ids=sorted(item['id'] for item in programs), reference=None)
    if reference is not None:
        first = min(item['created'] for item in programs)
        last = max(item['expires'] for item in programs)
        parse = datetime.fromisoformat
        row.update(reference=reference['id'],
                   before=max(0, int((parse(reference['created']) - parse(first)).total_seconds())),
                   after=max(0, int((parse(last) - parse(reference['expires'])).total_seconds())))
    return row


def summarize(rows):
    summary = dict(total=len(rows), failed=sum(r['outcome'] == 'failure' for r in rows),
                   missing=sorted(r['number'] for r in rows if r['reference'] is None),
                   both=sum(bool(r.get('before') and r.get('after')) for r in rows))
    for field in ('before', 'after'):
        gaps = [r[field] for r in rows if r.get(field)]
        summary[field] = dict(count=len(gaps), minimum=min(gaps, default=None), maximum=max(gaps, default=None))
    return summary


def reference_name(system, arch):
    return WINDOWS_KIT if system == 'windows' else LINUX_KITS[arch]


def coverage(runs):
    """Classify each ID once. ARM64 Windows comparisons use x64 only as a timing reference."""
    categories = Counter()
    details = defaultdict(list)
    spans = defaultdict(list)
    for run in runs:
        system = run['workflow']
        index = {item['name']: item for item in run['artifacts']}
        if len(index) != len(run['artifacts']):
            raise ValueError('Duplicate artifact name within a run')
        targets = defaultdict(list)
        for name, item in index.items():
            if system == 'windows' and name == WINDOWS_KIT:
                categories['windowsKitWithProgramZips' if run['number'] > 1 else 'windowsKitTar'] += 1
            elif system == 'linux' and name in REPORTS:
                categories['linuxJsonReports'] += 1
            elif system == 'linux' and name in LINUX_KITS.values():
                categories['linuxInputs'] += 1
            elif name in PROGRAMS[system]:
                arch = PROGRAMS[system][name]
                reference = reference_name(system, arch)
                details[name].append(compare(run, name, [item], index.get(reference)))
                targets[arch].append(item)
                categories[system + 'Programs'] += 1
            else:
                raise ValueError(f'Unrecognized {system} archive {name}')
        for arch, programs in targets.items():
            label = f'{system}-{arch}'
            reference = reference_name(system, arch)
            spans[label].append(compare(run, label, programs, index.get(reference)))
    return dict(categories=categories, listings={k: summarize(v) for k, v in details.items()},
                targetRuns={k: summarize(v) for k, v in spans.items()}, details=details, spans=spans)


def upload_paths(run, workflow):
    """Read the literal path selectors of the pinned workflows without evaluating their code."""
    blocks = workflow.split('- uses: actions/upload-artifact@')[1:]
    paths = {}
    for block in blocks:
        _, step, selection = block.partition('\n          name: ')
        name, separator, body = selection.partition('-${{ github.sha }}\n          path: ')
        selected, stop, _ = body.partition('\n          if-no-files-found: error')
        if not step or not separator or not stop or name in paths or not selected.removeprefix('|').strip():
            raise ValueError('Unexpected historical upload step')
        paths[name] = selected.removeprefix('|').split()
    available = set()
    for name in paths:
        for arch, label in LABELS[run['workflow']].items():
            expanded = name.replace('${{ matrix.arch }}', arch).replace('${{ matrix.label }}', label)
            available.update(expanded.replace('${{ matrix.package }}', kind) for kind in ('portable', 'flatpak'))
    if any(item['name'] not in available for item in run['artifacts']):
        raise ValueError('Listing without matching workflow upload')
    if run['workflow'] == 'windows':
        expected = ['artifacts/windows-x64-sources.tar']
        if run['number'] >= 5:
            expected.append('artifacts/SHA256SUMS')
        if run['number'] >= 2:
            expected.extend(['artifacts/desktop.zip', 'artifacts/worker.zip'])
        if paths.get(WINDOWS_KIT) != expected:
            raise ValueError('Unexpected Windows source selection')
    else:
        flatpak = paths['rust-flatpak-${{ matrix.label }}']
        for suffix in ('project.pack', 'originals.tar', 'portable/*.tar.gz'):
            if ('artifacts/rust/candidate/' + suffix in flatpak) != (run['number'] == 1):
                raise ValueError('Unexpected Linux Flatpak selection')
        for name, selected in paths.items():
            if name.startswith(('rust-gnome-', 'rust-immich-')) and not all(s.endswith('.json') for s in selected):
                raise ValueError('Unexpected Linux report selection')
    return paths


def worksheet(runs, result):
    """Build a private working copy. A timing reference supplies no proof of access."""
    columns = ('expires_utc workflow run_number run_id revision outcome artifact_id name digest '
               'created_utc comparison reference_id earlier_seconds later_seconds '
               'visibility_record delivery_record terms_record notice_record source_record '
               'recipient_trial_record remedy_record').split()
    index = {row['ids'][0]: row for rows in result['details'].values() for row in rows}
    lines = []
    seen = set()
    for run in runs:
        system = run['workflow']
        for item in run['artifacts']:
            number = item['id']
            if number in seen:
                raise ValueError('Duplicate worksheet ID')
            seen.add(number)
            name = item['name']
            row = index.get(number, {})
            if row:
                if not row['reference']:
                    scope = 'no-separate-kit'
                elif system == 'windows' and PROGRAMS[system][name] == 'arm64':
                    scope = 'x64-clock-only'
                else:
                    scope = 'same-target-clock'
            elif name == WINDOWS_KIT and run['number'] > 1:
                scope = 'kit-with-program-zips'
            elif name in REPORTS:
                scope = 'json-report'
            else:
                scope = 'inputs'
            values = [item['expires'], system, run['number'], run['id'], run['revision'], run['outcome'],
                      number, name, item['digest'], item['created'], scope, row.get('reference') or '',
                      row.get('before', ''), row.get('after', '')]
            lines.append('\t'.join(map(str, values + [''] * (len(columns) - len(values)))))
    return ('\n'.join(['\t'.join(columns), *sorted(lines)]) + '\n').encode()


def review(path, *, table=False):
    """Require the original report and locally available Git history. Do not fetch missing objects."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SNAPSHOT:
        raise ValueError('Expected the original candidate inventory')
    runs = json.loads(raw)['runs']
    result = coverage(runs)
    selections = {}
    for run in runs:
        workflow = f".github/workflows/rust-candidate-{run['workflow']}.yaml"
        spec = f"{run['revision']}:{workflow}"
        content = subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects',
                                           'cat-file', 'blob', spec], text=True)
        selections[spec] = upload_paths(run, content)
    result['inputSha256'] = SNAPSHOT
    result['runCount'] = len(runs)
    result['uploadPaths'] = selections
    return worksheet(runs, result) if table else result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path, help='original candidate-access.json')
    parser.add_argument('output', type=Path, help='new private JSON report')
    parser.add_argument('--worksheet', action='store_true', help='write the private TSV worksheet instead of JSON')
    args = parser.parse_args()
    result = review(args.inventory, table=args.worksheet)
    raw = result if args.worksheet else (json.dumps(result, sort_keys=True) + '\n').encode()
    with args.output.open('xb') as stream:
        stream.write(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if args.worksheet:
        print(digest, len(raw.splitlines()) - 1)
    else:
        print(digest, result['runCount'], len(result['uploadPaths']), sum(result['categories'].values()))
        print(json.dumps(result['categories'], sort_keys=True))
