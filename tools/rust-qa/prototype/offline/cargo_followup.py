"""Reconcile the 94 follow-up keys without changing historical SPDX or double-counting sources."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_license_decisions as earlier
    import cargo_remaining_trees as trees
    from cargo_readme import LOCKS, canonical, native, require, sha
finally:
    sys.path.pop(0)

REVISION = trees.STOP
PINS = {
    'worksheet': trees.CANDIDATES[REVISION].worksheet,
    'previous': 'a8a0e2dde753d68a5dff00f9105dc61b2320a931c69ef77c3693ff2fe92f7e9b',
    'rebuilt': '27c5c6480ba9bd29f7f85743d1445ca328c9e62c61668e3875abdd048f0918a4',
    'wayland': 'e1cb774a04500a689d55df259e90788e62cf78dd3faae0df5290e39c12c49d6c',
}
TABLES = ('reconstructed', 'ports', 'data', 'native')
DECISIONS_SHA = '766fb5192b160a981b664c3f11bf8ed789670ff49175b8b8c4caecda9f58d9e4'


def decisions(tables):
    """Only explicit reviewed rows may select terms. A manifest is never a decision."""
    result = {}
    pattern = r'\| `([^|]+ v[^|]+)` \| ([^|]+) \| `([^|]+)` \| `([0-9a-f]{64})` \|'
    for group, text in tables.items():
        for line in text.splitlines():
            match = re.fullmatch(pattern, line)
            if not match:
                continue
            key, expression, grant, digest = match.groups()
            require(key not in result, 'Duplicate follow-up key ' + key)
            result[key] = dict(group=group, sourceLicense=expression, grant=grant, archiveSha256=digest)
    require(sha(canonical(result)) == DECISIONS_SHA, 'Changed follow-up decision table')
    return result


def notices(key, files, row, decision):
    """Recreate every original notice and byte range, even for still unresolved inputs."""
    prefix = 'crates/' + key.replace(' v', '-') + '/'
    excerpts = {}
    for path, record in row['files'].items():
        excerpts.update(native.source_notices.excerpt_members(record, files[path]))
    expected = row['notices']
    require({p: sha(b) for p, b in excerpts.items()} ==
            {p: h for p, h in expected.items() if p.startswith('source-notices/')}, 'Different excerpts for ' + key)
    for path, digest in expected.items():
        if path in excerpts:
            continue
        if path.startswith('repository/'):
            data = (earlier.ROOT / path.removeprefix('repository/')).read_bytes()
        else:
            require(path.startswith(prefix), 'Unexpected notice origin for ' + key)
            data = files[path.removeprefix(prefix)]
        require(sha(data) == digest, 'Different notice for ' + key)
    if decision:
        grant = decision['grant']
        if grant.startswith(('rust/', 'tools/')):
            grant = 'repository/' + grant
        elif not grant.startswith(('repository/', 'crates/')):
            grant = prefix + grant
        require(grant in expected, 'Missing primary grant for ' + key)
        return expected[grant]


def inspect(key, raw, row, declared, decision, rebuilt):
    digest = sha(raw)
    require(row['archiveSha256'] == digest and not row['grants'], 'Different or protocol input for ' + key)
    files = earlier.unpack(key, raw)
    for filename in ('Cargo.toml', 'Cargo.toml.orig'):
        package = tomllib.loads(files[filename].decode())['package']
        name, version = key.split(' v')
        inherited = {'workspace': True}
        require(package['name'] == name and package['version'] in (version, inherited)
                and (package['license'] == inherited or package['license'].replace('/', ' OR ') == declared),
                'Different Cargo declaration for ' + key)
    require(row['selected'] in declared.split(' OR '), 'Unavailable primary license for ' + key)
    hashes = {path: sha(data) for path, data in files.items()}
    kind = trees.compare_tree(key, hashes, row['compilerTree'], digest)
    if kind != 'unchanged':
        require(rebuilt.get(key) == row['compilerTree'], 'Different reconstructed tree for ' + key)
    grant = notices(key, files, row, decision)
    if decision:
        require(decision['archiveSha256'] == digest, 'Different reviewed archive for ' + key)
        require(row['selected'] in decision['sourceLicense'].split(' AND '),
                'Primary grant absent from source decision for ' + key)
    return dict(archiveSha256=digest, compilerTree=kind, primaryGrantSha256=grant, files=len(files),
                ranges=sum(len(f['ranges']) for f in row['files'].values()), notices=len(row['notices']))


def inventory(worksheet, previous, rebuilt, wayland, additions):
    review = worksheet['fileReview']
    remaining = set(previous['candidate']['remainingSources'])
    protocols = {k for k, r in review.items() if r['grants']}
    require(remaining == review.keys() - previous['records'].keys() and len(remaining) == 94
            and protocols == wayland['records'].keys() and protocols <= remaining
            and additions.keys() <= remaining - protocols, 'Overlapping or changed source groups')
    require(rebuilt['compilerTrees'].keys() == trees.GUI | trees.PATCHED, 'Different reconstruction set')
    locks = {role: tomllib.loads((earlier.ROOT / path).read_text(encoding='utf-8'))['package']
             for role, path in LOCKS.items()}
    cache = earlier.ROOT / 'artifacts/rust'
    paths = [cache/'cargo-home/registry/cache/ifw-originals', cache/'gui-source-inputs', cache/'realtime-sources',
             *sorted(cache.glob('gui-registry/*/registry/cache/reviewed'))]
    checks = {}
    for key in sorted(remaining - protocols):
        row = review[key]
        roles = [role for role, entries in locks.items()
                 if any(p['name'] + ' v' + p['version'] == key for p in entries)]
        require(roles, 'Missing lock entry for ' + key)
        trees.check_locks(key, row['archiveSha256'], {'locked': dict(programs=roles)}, locks)
        archives = [p / (key.replace(' v', '-') + '.crate') for p in paths]
        originals = [p for p in archives if p.is_file()]
        require(originals, 'Missing original for ' + key)
        for path in originals:
            raw = native.authenticated(path, row['archiveSha256'], 32 << 20)
        checks[key] = inspect(key, raw, row, worksheet['openCargo'][key]['declared'], additions.get(key),
                              rebuilt['compilerTrees'])
    for key, entry in wayland['records'].items():
        require(entry['archiveSha256'] == review[key]['archiveSha256']
                and entry['compilerTree'] == review[key]['compilerTree'], 'Different Wayland source ' + key)
    groups = {'previous': previous['records'], 'wayland': wayland['records'], 'additional': additions}
    selected = {k: dict(group=v.get('group', group), sourceLicense=v['sourceLicense'],
                        archiveSha256=v['archiveSha256']) for group, rows in groups.items() for k, v in rows.items()}
    matched = Counter(target for k in selected for target in review[k]['targets'])
    return dict(revision=REVISION, evidence=PINS, records=selected, matched=matched,
                remainingSources=sorted(review.keys() - selected.keys()), originalChecks=checks,
                sourceCounts={g: len(rows) for g, rows in groups.items()}, total=len(selected))


def load(path, kind):
    raw = path.read_bytes()
    require(sha(raw) == PINS[kind], 'Different ' + kind + ' report')
    return json.loads(raw)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in PINS:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    tables = {name: (earlier.ROOT / f'docs/rust/cargo-{name}-review.md').read_text(encoding='utf-8')
              for name in TABLES}
    data = {name: load(getattr(args, name), name) for name in PINS}
    print(json.dumps(inventory(**data, additions=decisions(tables)), indent=2, sort_keys=True))
