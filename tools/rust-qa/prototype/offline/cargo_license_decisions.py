"""Replay explicit source decisions against the original Cargo archives and optionally a package worksheet."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import tomllib

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cargo_history
    import notice_excerpt_index
    from cargo_readme import LOCKS, canonical, check_lock, native, require, sha
    sys.path.insert(0, str(native.QA / 'combined-profile'))
    import licenses
finally:
    sys.path[:] = search

ROOT = native.QA.parents[1]
TABLE = ROOT / 'docs/rust/cargo-license-decisions.md'
TABLE_SHA = '3d18e740030a0a520de5c9e3386d462dc684d3d597352b9d07af158728380409'
RECORDS_SHA = '427463ec383532f63b6bcad636d60fb7170c3b71f26efcebcde7b149429ba91e'
TARGETS_SHA = '04b5a9b84c7e62fc51225af2792e79ed62efb6a67222c7a1474dbdb6c6c8e8ae'
OPEN_KEYS_SHA = '9b5ff82caf14a811103454c42df252819827552e840378102d03e7b5ec1b8da2'


def decisions(text):
    """Use only the two reviewed lists. Neither a Cargo string nor a marker scan selects new keys."""
    prior = cargo_history.source_decisions(cargo_history.REVIEW.read_text(encoding='utf-8'))
    rows = [line for line in text.splitlines() if line.startswith('| `')]
    require(sha(('\n'.join(rows)+'\n').encode()) == TABLE_SHA, 'Changed source decision table')
    for line in rows:
        _, key, group, license_id, grant, digest, _ = (value.strip(' `') for value in line.split('|'))
        require(key not in prior, 'Duplicate source decision for '+key)
        prior[key] = dict(sourceLicense=license_id, archiveSha256=digest, group=group, grant=grant)
    return prior


def verify_grant(key, decision, files):
    """Compare the complete permission and warranty terms. Preserve the original, including all credits."""
    def normalized(data):
        return b' '.join(data.split())

    grant = decision['grant']
    if grant.startswith('rust/audit/notices/'):
        require(grant in licenses.supplements(key.split(' v')[0]), 'Unrelated supplement for '+key)
        actual = normalized((ROOT/grant).read_bytes())
    else:
        actual = normalized(files[grant])
    choice = decision['sourceLicense'].split(' AND ')[0]
    if choice == 'MIT':
        reference = normalized((ROOT / 'rust/audit/notices/accesskit-MIT').read_bytes())
        if key == 'bytemuck v1.25.2':
            # SPDX MIT explicitly permits this insertion. Preserve it in the actual notice.
            reference = reference.replace(b'permission notice shall',
                                          b'permission notice (including the next paragraph) shall')
        require(actual.endswith(reference), 'Different MIT terms for '+key)
        if key == 'uuid v1.29.3':
            require(reference in normalized(files['src/rng.rs']), 'Missing getrandom grant')
    elif choice == 'Unicode-3.0':
        reference = (ROOT / 'tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt').read_bytes()
        terms = normalized(reference).partition(b'NOTICE TO USER:')[2]
        require(terms and terms in actual and b'SPDX-License-Identifier: Unicode-3.0' in actual,
                'Different Unicode terms for '+key)
    else:
        reference = normalized((ROOT / 'rust/audit/notices/egui-Apache-2.0').read_bytes())
        require(decision['sourceLicense'] == 'Apache-2.0' and actual == reference,
                'Different Apache terms for '+key)


def inspect(key, decision, files, credits):
    prefix = key.replace(' v', '-')
    name, version = key.split(' v')
    manifest = tomllib.loads(files['Cargo.toml'].decode())['package']
    original = tomllib.loads(files['Cargo.toml.orig'].decode())['package']
    inherited = {'workspace': True}
    declared = manifest['license']
    require(manifest['name'] == original['name'] == name and manifest['version'] == version
            and original['version'] in (version, inherited) and original['license'] in (declared, inherited)
            and 'license-file' not in manifest and 'license-file' not in original,
            'Changed Cargo declaration for '+key)
    declared = declared.replace('/', ' OR ')
    require(decision['sourceLicense'].split(' AND ')[0] in declared.split(' OR '), 'Unavailable license choice for '+key)
    if 'grant' in decision:
        verify_grant(key, decision, files)

    hashes = {path: sha(data) for path, data in files.items()}
    tree = dict(originalSha256=decision['archiveSha256'], compilerTreeSha256=sha(canonical(hashes)+b'\n'),
                files=len(files), transformations=[])
    attribution, notices = {}, {}
    source = native.source_notices
    pending = {}
    if credits:
        require(credits['archiveSha256'] == decision['archiveSha256'], 'Changed source credit for '+key)
        pending = dict(credits['files'])
    for path, data in files.items():
        member = Path(path)
        require(not source.audit.protocol_input(name, member), 'Protocol grant needs separate review')
        if source.package_notice(member):
            notices['crates/'+prefix+'/'+path] = hashes[path]
        elif member.suffix.lower() in source.SOURCE_SUFFIXES:
            source.note_source(attribution, path, data, pending.pop(path, None))
    require(attribution and not pending, 'Missing attribution or credit for '+key)
    for path, record in attribution.items():
        notices.update({p: sha(b) for p, b in source.excerpt_members(record, files[path]).items()})
    row = dict(name=name, version=version, archiveSha256=decision['archiveSha256'])
    for path in licenses.supplements(name):
        notices['repository/'+path] = sha((ROOT/path).read_bytes())
    for path, digest in licenses.upstream_notices(row, hashes).items():
        notices['repository/'+path] = digest
    # A source decision can include additional terms beyond the top-level Cargo choice.
    if decision['sourceLicense'] == 'MIT AND BSD-3-Clause':
        require('repository/rust/audit/notices/accesskit-Chromium-BSD' in notices
                and any(b'LICENSE.chromium' in files[p] for p in attribution), 'Missing Chromium terms')
    if decision['sourceLicense'] == 'MIT AND CC0-1.0':
        require(any(b'creativecommons.org/publicdomain/zero/1.0/' in files[p] for p in attribution),
                'Missing test dedication')
    return dict(**decision, declared=declared, compilerTree=tree, notices=notices, files=attribution)


def sources():
    locks = [tomllib.loads((ROOT/path).read_text(encoding='utf-8'))['package'] for path in LOCKS.values()]
    credits = json.loads((native.QA/'combined-profile/source-credits.json').read_bytes())
    cache = ROOT / 'artifacts/rust'
    paths = [cache/'cargo-home/registry/cache/ifw-originals', *sorted(cache.glob('gui-registry/*/registry/cache/reviewed'))]
    records = {}
    for key, decision in sorted(decisions(TABLE.read_text(encoding='utf-8')).items()):
        prefix = key.replace(' v', '-')
        matches = [rows for rows in locks if any(p['name']+' v'+p['version'] == key for p in rows)]
        require(matches, 'Missing locked source for '+key)
        for entries in matches:
            check_lock(key, decision['archiveSha256'], entries)
        archives = [p/(prefix+'.crate') for p in paths if (p/(prefix+'.crate')).is_file()]
        require(archives, 'Missing original archive for '+key)
        for path in archives:
            raw = native.authenticated(path, decision['archiveSha256'], 32 << 20)
        records[key] = inspect(key, decision, native.unpack(raw, prefix), credits.get(key))
    require(sha(canonical(records)) == RECORDS_SHA, 'Review changed source, attribution or notice bytes')
    return records


def compare(records, report):
    """Reject changed source, selected terms, attribution scope or transformations across all applicable targets."""
    review = report['fileReview']
    require(sha(canonical(sorted(review))) == OPEN_KEYS_SHA, 'Different open Cargo key set')
    targets = {k: sorted(review[k]['targets']) for k in records}
    require(sha(canonical(targets)) == TARGETS_SHA, 'Different target selection')
    counts = Counter()
    for key, item in records.items():
        package, row = report['openCargo'][key], review[key]
        files = {path: dict(sha256=record['sha256'], ranges=record['ranges'])
                 for path, record in row['files'].items()}
        require(row['archiveSha256'] == item['archiveSha256'] and row['compilerTree'] == item['compilerTree']
                and row['selected'] == item['sourceLicense'].split(' AND ')[0]
                and package['declared'] == item['declared']
                and not row['grants'] and row['notices'] == item['notices'] and files == item['files'],
                'Changed candidate evidence for '+key)
        counts.update(row['targets'].keys())
    return dict(revision=report['revision'], matched=counts, remainingSources=sorted(review.keys()-records.keys()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worksheet', type=Path, help='Private notice_inventory.py --file-review report')
    parser.add_argument('--revision', help='Full candidate commit')
    parser.add_argument('--sha256', help='Expected worksheet digest')
    args = parser.parse_args()
    if any(vars(args).values()) and not all(vars(args).values()):
        parser.error('Supply --worksheet, --revision and --sha256 together')
    records = sources()
    result = dict(records=records, licenses=Counter(row['sourceLicense'] for row in records.values()),
                  files=sum(r['compilerTree']['files'] for r in records.values()),
                  ranges=sum(len(f['ranges']) for r in records.values() for f in r['files'].values()))
    if args.worksheet:
        raw = args.worksheet.read_bytes()
        notice_excerpt_index.index(raw, args.revision, args.sha256)
        result['candidate'] = compare(records, json.loads(raw))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
