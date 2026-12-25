"""Reconcile the 34 late Linux program listings with authenticated downloads and build logs."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_coverage as coverage
import candidate_donors as donors
import candidate_packs as packs
import candidate_project as project
import candidate_receipt as receipt
import linux_source_clocks as clocks
import operator_msi as operator

require = project.require
TIME = r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[.]\d+Z '
DIGEST = r'[0-9a-f]{64}'


def references(rows):
    """Include the other ARM64 portable download needed by the Flatpak from run 86."""
    programs = list(clocks.comparisons(rows))
    late = {p['artifact_id'] for p, groups in programs if groups[-1][1] == 'later'}
    sources = {p['reference_id'] for p, _ in programs if p['artifact_id'] in late}
    wanted = sources | {p['artifact_id'] for p, _ in programs if p['reference_id'] in sources}
    require((len(late), len(sources), len(wanted)) == (34, 13, 48), 'Different Linux retention cases')
    return wanted, late


def records(rows, entries, directory):
    wanted, late = references(rows)
    by_id = operator.unique(rows, 'artifact_id')
    require(all(type(e['id']) is int for e in entries)
            and {str(i) for i in operator.unique(entries, 'id')} == wanted, 'Different Linux listing IDs')
    groups = {}
    for entry in entries:
        key = str(entry['id'])
        row = by_id[key]
        revision, kind = row['revision'], row['name']
        run = int(row['run_id'])
        origin = entry['workflow_run']
        name = kind + '-' + revision
        require(origin['head_sha'] == revision and origin['head_branch'] == 'rewrite/rust'
                and origin['repository_id'] == origin['head_repository_id'] == receipt.REPOSITORY
                and origin['id'] == run and entry['name'] == name and entry['digest'] == row['digest']
                and entry['created_at'] == row['created_utc'] and entry['expires_at'] == row['expires_utc'],
                'Different Linux source listing or run')
        size = entry['size_in_bytes']
        archive = name + '.zip'
        require(type(size) is int and size == (directory / archive).stat().st_size, 'Different ZIP size')
        arch = (coverage.PROGRAMS['linux'].get(kind) or
                next(label for label, source in coverage.LINUX_KITS.items() if source == kind))
        group = groups.setdefault((run, arch), {})
        require(kind not in group, 'Repeated Linux program or source')
        group[kind] = dict(id=entry['id'], revision=revision, number=int(row['run_number']), archive=archive,
                           late=key in late, sha256=row['digest'].removeprefix('sha256:'))
    return groups


def match_log(job, group, arch, hashes, reports):
    label = coverage.LABELS['linux'][arch]
    source = group[coverage.LINUX_KITS[arch]]
    require(job['conclusion'] == 'success' and job['number'] == source['number']
            and job['name'].endswith(f', linux-{arch}, {label})'), 'Different Linux build job')
    expected = {f'{value}  {path}' for path, value in hashes.items() if path != 'job-notebook'}
    require(len(expected) == len(job['lines']) == 6 and
            {re.sub('^' + TIME, '', line) for line in job['lines'] if re.match(TIME, line)} == expected,
            'Different logged source or build hashes')
    names = [coverage.LINUX_KITS[arch], 'rust-portable-' + label, 'rust-flatpak-' + label]
    if arch == 'x64':
        names.append('desktop-consumer-linux-x64')
    require(set(names) == set(group), 'Incomplete Linux job')
    uploads = [group[name]['sha256'] for name in names]
    if arch == 'x64':
        # The fifth upload is the Immich test report. Check its listing, not its contents.
        uploads.append(reports[job['run_id']])
    lines = job['digests']
    require(len(lines) == len(uploads) and all(
        re.fullmatch(TIME + 'SHA256 digest of uploaded artifact is ' + DIGEST, line)
        and line.endswith(value) for line, value in zip(lines, uploads)), 'Different logged upload hashes')


def pins(revision, inputs):
    _, expected = donors.pins(revision)
    names = {Path(path).name: digest for path, digest in expected.items()}
    require(len(names) == len(expected) == inputs['names']
            and inputs['filesSha256'] == project.digest(project.encoded(names)), 'Different acquisition inputs')


def verify(run, arch, group, job, reports, directory):
    source_name = coverage.LINUX_KITS[arch]
    revision = group[source_name]['revision']
    require(all(row['revision'] == revision for row in group.values()), 'Mixed Linux revisions')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pack = root / 'project.pack'
        with packs.archive(directory, group[source_name]) as source:
            hashes = packs.linux(source, pack, coverage.LABELS['linux'][arch], directory, group, revision)
            match_log(job, group, arch, hashes, reports)
            with source.open('candidate/originals.tar') as data:
                inputs = packs.inputs(data)
            pins(revision, inputs)
        repository = root / 'restored'
        project.check_pack(pack, revision, repository)
        tree = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=repository)
        require(tree == donors.git('rev-parse', revision + '^{tree}'), 'Different Linux project tree')
    return dict(revision=revision, run=run, job=job['id'], arch=arch, tree=tree.decode().strip(),
                downloads=group, hashes=hashes, inputs=inputs)


def review(worksheet, listing, logs, directory):
    rows = list(operator.read(worksheet, operator.PINS['candidate']))
    groups = records(rows, json.loads(listing.read_bytes()), directory)
    reports = {int(r['run_id']): r['digest'].removeprefix('sha256:') for r in rows if r['name'] == 'rust-immich-linux-x64'}
    jobs = operator.unique(json.loads(logs.read_bytes()), 'id')
    require(len(jobs) == len(groups) == 13 and all(type(i) is int and i > 0 for i in jobs), 'Different Linux job count')
    result = []
    for (run, arch), group in sorted(groups.items()):
        job, = [j for j in jobs.values() if j['run_id'] == run and f', linux-{arch}, ' in j['name']]
        result.append(verify(run, arch, group, job, reports, directory))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('worksheet', 'listing', 'logs', 'directory'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(review(args.worksheet, args.listing, args.logs, args.directory), indent=2, sort_keys=True))
