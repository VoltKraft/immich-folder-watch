"""Recheck the 17 remaining single-range Cargo keys against one authenticated candidate."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import tarfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_readme_ranges as ranges
    from cargo_readme import canonical, ledger, native, require, sha, UNKNOWN
    from cargo_readme_ranges import reader, special
finally:
    sys.path.pop(0)


CONTROL = '9bd98eb0b94a4d401a4d246d66b240247d0b6395'
CANDIDATE = 'eb9e9adba31ff29759aae2d7de31d744235dcedb'
REVISIONS = (CONTROL, CANDIDATE, '89770be31685d810e66b12843d9d9a5d41d1a5ae',
             '586c6c36fd6116e6927dae12b23f188ab5b7ae96',
             'bc7b7918849bf5d16f182fd3b583315599b774b5',
             'd0e8d92e854256ad7416fcade700aa41049c9293',
             'bcb582c189ec9a4f81e98ce75241614e716cdd5d',
             '6db1b8ece884a478711654c55f791936b1730699',
             '56a250079d0ebbe4f2751c9714648ad801ea706e',
             '07e3a7efc245916cccf2236985b6cb91d56fd93c')
WORKSHEET = 'ace6528bb3b311c76e7921a149069413834d64901d5884938c1d13ac0f4a0f7c'
MANIFEST = '68e37cd76ac54f668ee2c475c0df8336d57b790541efa584a51ddb1ef36bc96a'
ARCHIVES = 'c39a130c7d20e5d9cad919282cbd3941ea45623ea481082276d047ca8f3e6a41'
KEYS = '6eabb8509d0a967002c352e81cc3448b14d452ef9bf5cafe588d09cf52912af7'
ROWS = '2d475b928819bb91233f30812570ae638d7f1cea3eb24d05649baef7c5e91db6'
PAIRS = '4a7db3ee8a72a176904a7f2756727f1a0dd8d8ea7e9c7abe2e2f383993dd38fe'
SUPPLEMENTS = {
    'egui-wgpu v0.37.0': ('egui-Apache-2.0', 'egui-MIT'),
    'profiling v1.0.18': ('profiling-MIT',),
    'simd-adler32 v0.3.10': ('simd-adler32-0.3.10-Chromium-BSD', 'simd-adler32-0.3.10-Chromium-header'),
    'tracing-core v0.1.36': ('tracing-core-0.1.36-once_cell-MIT', 'tracing-core-0.1.36-once_cell-credit'),
}


def selection(variants, review, credits):
    history = reader.cargo_history
    previous = history.source_decisions(history.REVIEW.read_text(encoding='utf-8'))
    small = reader.selection(variants, review, credits)
    readmes = ranges.selection(variants, review, credits).keys() - ranges.CONTROLS
    known = previous.keys() | small.keys() | special.KEYS | readmes
    singles = [r for r in variants if r['ranges'] == 1]
    require(len(known) == 77 and len(singles) == 87, 'Changed earlier groups or single-range population')
    matches = [r for r in singles if r['cargo'] not in known]
    rows = {r['cargo']: r for r in matches}
    require(len(matches) == len(rows) == 17 and sha(''.join(k + '\n' for k in sorted(rows)).encode()) == KEYS,
            'Changed single-range selection')
    pairs = ''.join(f"{key}  {target}  {row['manifestRowSha256']}\n"
                    for key, row in sorted(rows.items()) for target in sorted(row['units']))
    require(sha(pairs.encode()) == PAIRS and sha(canonical(rows)) == ROWS,
            'Changed target rows, compiler roles or features')
    return rows


def declarations(key, files, expected):
    if key == 'arraydeque v0.5.1':
        require(expected == 'MIT OR Apache-2.0', 'Changed normalized declaration for ' + key)
        expected = 'MIT/Apache-2.0'
    manifests = {'Cargo.toml': special.declaration(key, 'Cargo.toml', files['Cargo.toml'], expected)}
    original = files['Cargo.toml.orig']
    if key in {'egui-wgpu v0.37.0', 'wgpu v30.0.0', 'winnow v1.0.5'}:
        package = tomllib.loads(original.decode())['package']
        name, version = key.split(' v')
        inherited = dict(workspace=True)
        require(package['name'] == name and 'license-file' not in package and package['license'] == inherited
                and package['version'] == (version if name == 'winnow' else inherited),
                'Changed original workspace declaration for ' + key)
        manifests['Cargo.toml.orig'] = dict(sha256=sha(original), version=package['version'], license=inherited)
    else:
        manifests['Cargo.toml.orig'] = special.declaration(key, 'Cargo.toml.orig', original, expected)
    return manifests


def inspect(key, files, row, review, revision):
    hashes = reader.file_hashes(files, review['compilerTree'], row['archiveSha256'])
    require(row['conclusion'] == review['conclusion'] == UNKNOWN and row['selected'] == review['selected']
            and not review['grants'], 'Changed source review for ' + key)
    manifests = declarations(key, files, row['declared'])
    checks, texts = {}, {}
    for path, data in files.items():
        if Path(path).name.startswith('LICENSE') or path == '.reuse/dep5':
            texts['crates/' + key.replace(' v', '-') + '/' + path] = data
        else:
            native.source_notices.note_source(checks, path, data)
    require(sum(len(spec['ranges']) for spec in checks.values()) == row['ranges'] == 1
            and review['files'] == {p: dict(spec, observedSpdxLines=[]) for p, spec in checks.items()},
            'Changed attribution range for ' + key)
    for path, spec in checks.items():
        texts.update(native.source_notices.excerpt_members(spec, files[path]))
    for name in SUPPLEMENTS.get(key, ()):
        path = 'rust/audit/notices/' + name
        texts['repository/' + path] = native.git('cat-file', 'blob', revision + ':' + path)
    require({p: sha(b) for p, b in texts.items()} == review['notices'], 'Changed notice set for ' + key)
    return dict(sourceFiles=hashes, manifests=manifests, markers=checks, notices=review['notices'],
                compilerTree=review['compilerTree'], **row), texts


def sources(kit, rows, reviews, revision):
    wanted = {k.replace(' v', '-') + '.crate': k for k in rows}
    records, texts = {}, {}
    with tarfile.open(kit, 'r:') as tar:
        for member in tar:
            name = Path(member.name).name
            key = wanted.get(name)
            if not key:
                continue
            require(key not in records and member.isfile() and member.size < 32 << 20, 'Ambiguous source for ' + key)
            raw = tar.extractfile(member).read()
            require(sha(raw) == rows[key]['archiveSha256'], 'Different original crate ' + key)
            files = native.unpack(raw, name.removesuffix('.crate'))
            record, texts[key] = inspect(key, files, rows[key], reviews[key], revision)
            records[key] = dict(record, archiveMember=member.name)
    require(records.keys() == rows.keys(), 'Missing original crates')
    return records, texts


def compare(target, payload, rows, texts, revision):
    manifest = json.loads(payload['manifest.json'], object_pairs_hook=ledger.excerpts.unique)
    require(manifest['platform'] == target and manifest['revision'] == revision, 'Different notice target')
    packages = manifest['packages']
    owners = {k for k in rows if target in rows[k]['units']}
    require(packages.keys() & rows.keys() == owners, 'Different Cargo owner set for ' + target)
    for key in owners:
        package = packages[key]
        require(ledger.notices.manifest_row_sha256(package) == rows[key]['manifestRowSha256']
                and sorted(package['notices']) == sorted(texts[key]), 'Changed manifest row for ' + key)
        for path, data in texts[key].items():
            require(payload.get(path) == data, 'Different packaged bytes for ' + target + '/' + path)
    return dict(owners=sorted(owners), noticeOccurrences=sum(len(texts[key]) for key in owners))


def verify(verified, worksheet, revision, digest):
    require(revision in REVISIONS, 'Unreviewed revision')
    if revision == CONTROL:
        require(digest == WORKSHEET, 'Different control worksheet pin')
        require(ledger.notices.digest(ledger.cargo.ROOT/'docs/rust/candidate-9bd98eb0.sha256') == MANIFEST,
                'Different control archive list')
    raw = worksheet.read_bytes()
    require(sha(raw) == digest, 'Different worksheet SHA-256')
    review = json.loads(raw, object_pairs_hook=ledger.excerpts.unique)['fileReview']
    evidence, _ = ledger.collect(verified, worksheet, revision, digest)
    require(revision != CONTROL or sha(canonical(evidence['archives'])) == ARCHIVES, 'Different control receipts')
    credits = ledger.notices.reviewed_credits(revision)
    rows = selection(evidence['variants'], review, {k: credits[k] for k in reader.EXTRA})
    locks = {}
    for role, path in reader.LOCKS.items():
        data = native.git('cat-file', 'blob', revision + ':' + path)
        entries = tomllib.loads(data.decode())['package']
        locks[path] = sha(data)
        for key, row in rows.items():
            if any(role in roles for roles in row['units'].values()):
                reader.check_lock(key, row['archiveSha256'], entries)
    archive, used = ledger.notices.originals(verified, revision)
    kit = ledger.notices.source_tar(archive('windows-x64-sources'))
    records, texts = sources(kit, rows, review, revision)
    comparisons = {}
    for arch, machine in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        for platform, read in (('linux', ledger.cargo.linux), ('windows', ledger.cargo.windows)):
            target = platform + '-' + arch
            raw = read(archive, revision, arch, machine)[-1]
            require(sha(raw) == evidence['targets'][target]['noticesSha256'], 'Different notice ZIP for ' + target)
            comparisons[target] = compare(target, ledger.notices.members(raw), records, texts, revision)
    require(used == evidence['archives'], 'Original archives changed between comparisons')
    counts = dict(keys=len(records), files=sum(len(r['sourceFiles']) for r in records.values()),
                  bySuffix=Counter(Path(p).suffix for r in records.values() for p in r['markers']),
                  byOrigin=Counter(p.split('/')[0] for r in records.values() for p in r['notices']),
                  targetRows=sum(len(c['owners']) for c in comparisons.values()),
                  noticeOccurrences=sum(c['noticeOccurrences'] for c in comparisons.values()))
    return dict(revision=revision, worksheetSha256=digest, archives=used, targets=evidence['targets'],
                lockfiles=locks, keysSha256=KEYS, keyTargetSha256=PAIRS, variantsSha256=ROWS,
                counts=counts, sources=records, comparisons=comparisons)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=REVISIONS, required=True)
    parser.add_argument('--worksheet-sha256', required=True)
    parser.add_argument('verified', type=Path)
    parser.add_argument('worksheet', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.verified, args.worksheet, args.revision, args.worksheet_sha256),
                     sort_keys=True, indent=2))
