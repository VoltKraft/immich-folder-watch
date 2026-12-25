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
    from cargo_readme import canonical, native, require, sha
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
FOLLOWUP = ('data', 'dictionary', 'native', 'ports')
FOLLOWUP_SHA = 'e08c5846ee304e68635e590259d10a005db3a89b963b158e37993d888a203683'
RESOLUTIONS = ('data', 'libc', 'math', 'ports')
RESOLUTION_SHA = 'f4ad4bac884a181f76f6042f1561b43a6b2063d0072c5531e80d23b282f92e43'
REVIEW_17_SHA = '0dfdc8c4e3db5afc4c374f4dbb14df591d4fb95ffcdd271a19580fad107f9d67'
RING = 'ring v0.17.14'
RING_GRANT = 'b3d734001a94efff3579978d953391aa7115f877657d25eb54037a43875d078a'
WEBPKI = 'rustls-webpki v0.103.17'
WEBPKI_GRANT = '5b698ca13897be3afdb7174256fa1574f8c6892b8bea1a66dd6469d3fe27885a'


def decisions(tables, expected=DECISIONS_SHA):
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
    require(sha(canonical(result)) == expected, 'Changed follow-up decision table')
    return result


def followup_decisions():
    tables = {name + '-followup': (earlier.ROOT / f'docs/rust/cargo-{name}-followup.md').read_text(encoding='utf-8')
              for name in FOLLOWUP}
    return decisions(tables, FOLLOWUP_SHA)


def resolution_decisions():
    tables = {name + '-resolution': (earlier.ROOT / f'docs/rust/cargo-{name}-resolution.md').read_text(encoding='utf-8')
              for name in RESOLUTIONS}
    return decisions(tables, RESOLUTION_SHA)


def review_17_decisions():
    tables = {name + '-17': (earlier.ROOT / f'docs/rust/cargo-{name}-17.md').read_text(encoding='utf-8')
              for name in ('data', 'ports')}
    return decisions(tables, REVIEW_17_SHA)


def primary_license(key, selected, digest, choice):
    # The literal plural disclaimer differs from the SPDX ISC template.
    if key == WEBPKI:
        require(selected == 'ISC' and digest == WEBPKI_GRANT, 'Different webpki grant')
        selected = 'LicenseRef-webpki-plural'
    if key == RING:
        require(selected == 'Apache-2.0 AND ISC' and digest == RING_GRANT, 'Different ring license index')
        require({'Apache-2.0', 'ISC'} <= set(choice.split(' AND ')), 'Incomplete ring selection')
        return
    require(selected in choice.split(' AND '), 'Primary grant absent from source decision for ' + key)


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
        primary_license(key, row['selected'], grant, decision['sourceLicense'])
    return dict(archiveSha256=digest, compilerTree=kind, primaryGrantSha256=grant, files=len(files),
                ranges=sum(len(f['ranges']) for f in row['files'].values()), notices=len(row['notices']))


def inventory(worksheet, previous, rebuilt, wayland, additions, verified=None, followup=None, resolution=None, latest=None):
    review = worksheet['fileReview']
    remaining = set(previous['candidate']['remainingSources'])
    protocols = {k for k, r in review.items() if r['grants']}
    require(remaining == review.keys() - previous['records'].keys() and len(remaining) == 94
            and protocols == wayland['records'].keys() and protocols <= remaining
            and additions.keys() <= remaining - protocols, 'Overlapping or changed source groups')
    if followup is not None:
        pending = remaining - protocols - additions.keys()
        require(len(pending) == 41 and followup.keys() <= pending, 'Different 41-key queue or overlapping decision')
    if resolution is not None:
        require(followup is not None, 'Missing 41-key review')
        unresolved = pending - followup.keys()
        require(len(unresolved) == 25 and resolution.keys() <= unresolved,
                'Different 25-key queue or overlapping decision')
    if latest is not None:
        require(resolution is not None, 'Missing 25-key review')
        final = unresolved - resolution.keys()
        require(len(final) == 17 and latest.keys() <= final, 'Different 17-key queue or overlapping decision')
    reviewed = additions | (followup or {}) | (resolution or {}) | (latest or {})
    require(rebuilt['compilerTrees'].keys() == trees.GUI | trees.PATCHED, 'Different reconstruction set')
    locks = earlier.historical_locks(REVISION)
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
        raw = earlier.original(paths, key, row['archiveSha256'], verified, REVISION)
        checks[key] = inspect(key, raw, row, worksheet['openCargo'][key]['declared'], reviewed.get(key),
                              rebuilt['compilerTrees'])
    for key, entry in wayland['records'].items():
        require(entry['archiveSha256'] == review[key]['archiveSha256']
                and entry['compilerTree'] == review[key]['compilerTree'], 'Different Wayland source ' + key)
    groups = {'previous': previous['records'], 'wayland': wayland['records'], 'additional': additions}
    if followup is not None:
        groups['followup'] = followup
    if resolution is not None:
        groups['resolution'] = resolution
    if latest is not None:
        groups['review17'] = latest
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
    parser.add_argument('--verified', type=Path, help='Read retired dependencies from the original verified kit')
    parser.add_argument('--review-41', action='store_true', help='Include verified decisions after the 230-source review')
    parser.add_argument('--review-25', action='store_true', help='Include the 41-key and subsequent 25-key reviews')
    parser.add_argument('--review-17', action='store_true', help='Include all rounds through the 17-key review')
    args = parser.parse_args()
    tables = {name: (earlier.ROOT / f'docs/rust/cargo-{name}-review.md').read_text(encoding='utf-8')
              for name in TABLES}
    data = {name: load(getattr(args, name), name) for name in PINS}
    report = inventory(**data, additions=decisions(tables), verified=args.verified,
                       followup=followup_decisions() if args.review_41 or args.review_25 or args.review_17 else None,
                       resolution=resolution_decisions() if args.review_25 or args.review_17 else None,
                       latest=review_17_decisions() if args.review_17 else None)
    print(json.dumps(report, indent=2, sort_keys=True))
