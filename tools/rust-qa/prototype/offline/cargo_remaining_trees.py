"""Reconcile the remaining Cargo archives with the two locks and unchanged compiler trees."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
import tomllib
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_single_ranges as singles
    from cargo_readme import canonical, ledger, native, require, sha
finally:
    sys.path.pop(0)


class Pins(NamedTuple):
    manifest: str
    receipt: str
    worksheet: str


REVISION = 'bc7b7918849bf5d16f182fd3b583315599b774b5'
DISCONNECT = 'd0e8d92e854256ad7416fcade700aa41049c9293'
SESSION = 'bcb582c189ec9a4f81e98ce75241614e716cdd5d'
GRANT = '6db1b8ece884a478711654c55f791936b1730699'
RECHECK = '56a250079d0ebbe4f2751c9714648ad801ea706e'
STOP = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
CANDIDATES = {
    STOP: Pins('c3d81d2acc3335b9b54961f6dc314a6ab3e7c2415e7a26989185e576f7934722',
               '5063c9e3576038b20f6f4248a66b76a5a8a7266ea9cebb61235c68e531c241e1',
               'e41a2570764769a5ccb1aae9ad689ebd9e427fd954d8987b1401f6479e024eef'),
    RECHECK: Pins('9da73195d1a46cc50b51bebd3bdd807ea295df3a6c7eca7276167bd282c76099',
                  'a0a1e4252c3aa40aec91535c1093a20329e1e88c436373003058f5e06001421e',
                  '580b86d3bff6414fc99c22c2c02ea587aac84f83d5ae7c10eca517cd515aeac8'),
    GRANT: Pins('98d1bdc6e00f0e71283286a2071b6718badfa30bd603fc66fb08893ebd344ce8',
                 'f68761cf7b86aea82cf3f40456cc79f30c2c00ebbe374a44631c853efdb8ca44',
                 '578ba1905673e2513a1f00e0d9e3934312a9e96317c28c7ffe1ec67eaefbe058'),
    REVISION: Pins('7a52182aa4ff46650b544010ea62bbd2428b25ef3c15f820e9fc73bda145d0c3',
                   '34027018c6ab0640168bab7d9fdb0b6e5d12be8c2839252141268a13afe77dd6',
                   'bc21b181e0510e653503bf2e2d88a2d7e4622a967fc6dcbf25abdb2092c97068'),
    DISCONNECT: Pins('97c2a06a0bda110f29a66cc62dc9146cbfce0bd02d7caf6142ae57ff2f231ec0',
                     '9fe133fde882c57315cb7fb63f265c4be259cf0fbe04994f65598901b989127b',
                     'b4a266f03d0313740cf1d53b33a27557f17a5e9911b0765931fdb174c4c841a9'),
    SESSION: Pins('466138be10f3280e4279f51da66c42daed207b60dd7b6ece5573857fb744c320',
                  'e1d18abd784ba9a1c3f42b4b42552855b5caeacb3c3993e8d67aea45439b0142',
                  '0232f8cf86334a745962970d8b428a3bee3eb9f68cc2bca585a823b27d6e0eb3'),
}
KEYS = 'f9bcaac9d4ff7febf33eee711e21bbf69065ae056e450736bef38eed199da3b0'
VARIANTS = '9227a4b318b121a68bf13d7c2db832287615079f328050c6ab28fda0518f8b1d'
GUI = {'egui v0.37.0', 'epaint v0.37.0', 'unicode-bidi v0.3.18'}
HYPER = 'hyper-util v0.1.21'
PATCHED = {HYPER, 'accesskit_unix v0.24.1'}


def selection(variants, review, credits):
    """Use the same five source groups as the single-range coverage report."""
    reader = singles.reader
    history = reader.cargo_history
    earlier = history.source_decisions(history.REVIEW.read_text(encoding='utf-8')).keys()
    earlier |= reader.selection(variants, review, credits).keys() | singles.special.KEYS
    earlier |= singles.ranges.selection(variants, review, credits).keys() - singles.ranges.CONTROLS
    earlier |= singles.selection(variants, review, credits).keys()
    keys = review.keys() - earlier
    require(len(earlier) == 94 and sha(canonical(sorted(keys))) == KEYS, 'Changed source groups')
    return [v for v in variants if v['cargo'] in keys]


def group(variants, review):
    """A single archive can supply distinct manifest rows and multiple compiler roles."""
    grouped = {}
    for row in variants:
        key = row['cargo']
        record = review[key]
        require(row['archiveSha256'] == record['archiveSha256'] and row['units'],
                'Different archive or missing compiler units for ' + key)
        targets = grouped.setdefault(key, {})
        for target, roles in row['units'].items():
            require(target not in targets and roles and roles.keys() <= singles.reader.LOCKS.keys(),
                    'Duplicate target or unknown program for ' + key)
            require(all(units and all(u['package'] == key for u in units) for units in roles.values()),
                    'Different compiler unit for ' + key)
            targets[target] = dict(manifestRowSha256=row['manifestRowSha256'],
                                   programs={role: len(units) for role, units in roles.items()})
    for key, targets in grouped.items():
        require(targets.keys() == review[key]['targets'].keys(), 'Different target set for ' + key)
    require(sha(canonical(variants)) == VARIANTS, 'Changed manifest variants, roles or compiler features')
    return grouped


def check_locks(key, digest, targets, locks):
    """Local source entries have no registry checksum. Never count them as checksum matches."""
    result = {}
    for role in sorted({p for target in targets.values() for p in target['programs']}):
        if key in GUI or key == HYPER:
            matches = [p for p in locks[role] if p['name'] + ' v' + p['version'] == key]
            require(len(matches) == 1 and 'source' not in matches[0] and 'checksum' not in matches[0],
                    'Different local lock entry for ' + key)
            result[role] = 'localWithoutChecksum'
        else:
            singles.reader.check_lock(key, digest, locks[role])
            result[role] = 'registryChecksum'
    return result


def file_hashes(key, raw):
    """Hash one regular member at a time. windows 0.62.2 expands to over 100 MiB."""
    prefix = key.replace(' v', '-')
    hashes = {}
    size = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as archive:
        for item in archive:
            path = PurePosixPath(item.name).relative_to(prefix)
            size += item.size
            require(item.isfile() and path.parts and '..' not in path.parts and item.name == prefix + '/' + str(path)
                    and str(path) not in hashes and len(hashes) < 1024 and size <= 128 << 20,
                    'Unexpected source member for ' + key)
            with archive.extractfile(item) as stream:
                if str(path) == 'Cargo.toml':
                    require(item.size < 1 << 20, 'Oversized manifest for ' + key)
                    data = stream.read()
                    package = tomllib.loads(data.decode())['package']
                    require(package['name'] + ' v' + package['version'] == key,
                            'Different original manifest for ' + key)
                    hashes[str(path)] = sha(data)
                else:
                    hashes[str(path)] = hashlib.file_digest(stream, 'sha256').hexdigest()
    require('Cargo.toml' in hashes, 'Missing original manifest for ' + key)
    return hashes


def compare_tree(key, hashes, tree, digest):
    if key in GUI:
        require(tree.keys() == {'files', 'sha256'}, 'Different GUI reconstruction receipt for ' + key)
        return 'reconstructedGui'
    if key in PATCHED:
        require(tree['originalSha256'] == digest and tree['transformations'], 'Missing patch record for ' + key)
        before = 'originalSha256' if key == HYPER else 'before'
        for change in tree['transformations']:
            path = change['path']
            require(hashes.get(path) == change[before], 'Different patch input for ' + key)
        return 'patched'
    expected = dict(originalSha256=digest, compilerTreeSha256=sha(canonical(hashes) + b'\n'),
                    files=len(hashes), transformations=[])
    require(tree == expected, 'Different or transformed compiler tree for ' + key)
    return 'unchanged'


def sources(kit, grouped, review, locks):
    wanted = {k.replace(' v', '-') + '.crate': k for k in grouped}
    require(len(wanted) == len(grouped), 'Ambiguous Cargo filenames')
    results = {}
    with tarfile.open(kit, 'r:') as tar:
        for member in tar:
            name = Path(member.name).name
            key = wanted.get(name)
            if not key:
                continue
            require(key not in results and member.isfile() and member.size < 32 << 20,
                    'Unexpected archive member for ' + key)
            raw = tar.extractfile(member).read()
            digest = sha(raw)
            require(digest == review[key]['archiveSha256'], 'Different original crate for ' + key)
            targets = grouped[key]
            roles = check_locks(key, digest, targets, locks)
            hashes = file_hashes(key, raw)
            tree = review[key]['compilerTree']
            status = compare_tree(key, hashes, tree, digest)
            results[key] = dict(archiveMember=member.name, archiveSha256=digest, originalFiles=len(hashes),
                                manifestSha256=hashes['Cargo.toml'], locks=roles, targets=targets,
                                compilerTree=tree, comparison=status)
    require(results.keys() == grouped.keys(), 'Missing original crates')
    return results


def check_inputs(verified, revision):
    require(revision in CANDIDATES, 'Unreviewed candidate revision')
    pins = CANDIDATES[revision]
    listing = ledger.cargo.ROOT / 'docs/rust' / f'candidate-{revision[:8]}.sha256'
    require(ledger.notices.digest(listing) == pins.manifest, 'Different candidate archive list')
    require(ledger.notices.digest(verified) == pins.receipt, 'Different candidate Actions receipt')
    return pins


def verify(verified, worksheet, revision=REVISION):
    pins = check_inputs(verified, revision)
    raw = worksheet.read_bytes()
    require(sha(raw) == pins.worksheet, 'Different candidate worksheet')
    review = json.loads(raw, object_pairs_hook=ledger.excerpts.unique)['fileReview']
    evidence, _ = ledger.collect(verified, worksheet, revision, pins.worksheet)
    credits = ledger.notices.reviewed_credits(revision)
    rows = selection(evidence['variants'], review, {k: credits[k] for k in singles.reader.EXTRA})
    grouped = group(rows, review)
    locks, lockfiles = {}, {}
    for role, path in singles.reader.LOCKS.items():
        data = native.git('cat-file', 'blob', revision + ':' + path)
        locks[role] = tomllib.loads(data.decode())['package']
        lockfiles[path] = sha(data)
    archive, used = ledger.notices.originals(verified, revision)
    kit = ledger.notices.source_tar(archive('windows-x64-sources'))
    require(used['windows-x64-sources'] == evidence['archives']['windows-x64-sources'], 'Different source kit')
    records = sources(kit, grouped, review, locks)
    excluded = {k: r['comparison'] for k, r in records.items() if r['comparison'] != 'unchanged'}
    require(excluded.keys() == GUI | PATCHED, 'Different compiler tree exclusions')
    counts = dict(keys=len(records), variants=len(rows), targetRows=sum(map(len, grouped.values())),
                  programs=Counter(p for targets in grouped.values() for t in targets.values() for p in t['programs']),
                  locks=Counter(status for r in records.values() for status in r['locks'].values()),
                  trees=Counter(r['comparison'] for r in records.values()),
                  unchangedFiles=sum(r['originalFiles'] for k, r in records.items() if k not in excluded),
                  protocolOnlyKeys=sum(not review[k]['files'] and bool(review[k]['grants']) for k in records))
    return dict(revision=revision, worksheetSha256=pins.worksheet, keysSha256=KEYS, variantsSha256=VARIANTS,
                archives=evidence['archives'], lockfiles=lockfiles, counts=counts, excludedFromTreeEquality=excluded,
                sources=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=CANDIDATES, default=REVISION)
    parser.add_argument('verified', type=Path)
    parser.add_argument('worksheet', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.verified, args.worksheet, args.revision), sort_keys=True, indent=2))
