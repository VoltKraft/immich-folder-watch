"""Recheck 16 dual-declared crates, their README licenses and reviewed comments."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import tarfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_history
    import cargo_review_ledger as ledger
    import native_provenance as native
    import notice_reference_matches as refs
    from notice_inventory import SHARED_MIT, UNKNOWN, require, sha
finally:
    sys.path.pop(0)


BASE = cargo_history.CANDIDATE
ROWS = '16aeecb0bf227d3318e866444263ae9df2fa19d6309eacf90b4d2e4dee464123'
COMMENT_ROWS = 'c6ee835e60326793d0ee3af1001dc26dba952e2eb9ad64de773370b8a9dd57a4'
ROLES = 'e11242c98dd3e3f20031a5374516d8618028ac80d01d577b5cb4e6df80478cc4'
CITATIONS = 'cdc491c0bd804417f8dac35e801c3e0183128afa6a03f37e892582137d767735'
SEPARATE = {'atomic-waker v1.1.2', 'parking v2.2.1', 'itoa v1.0.19', 'zmij v1.0.23'}
DECLARED = {'MIT OR Apache-2.0', 'Apache-2.0 OR MIT'}
LOCKS = {'desktop': 'rust/desktop/Cargo.lock', 'worker': 'rust/Cargo.lock'}
# Separate references outside the README license sections. Start at the first
# byte of each line and retain the LF of the final line in each comparison.
EXTRA = {
    'proc-macro2 v1.0.107': [('src/rustc_literal_escaper.rs', 0, 106, 'vendored')],
    'thiserror v1.0.69': [('tests/test_expr.rs', 142, 147, 'rcc'), ('tests/test_expr.rs', 1139, 31, 'rustup')],
    'thiserror v2.0.21': [('tests/test_expr.rs', 166, 147, 'rcc'), ('tests/test_expr.rs', 1163, 31, 'rustup')],
    'displaydoc v0.2.7': [('README.md', 3801, 427, 'technique'), ('src/lib.rs', 3918, 431, 'technique'),
                          ('CHANGELOG.md', 82, 81, 'changelog')],
    'event-listener v5.4.2': [('README.md', 502, 88, 'eventcounts'), ('README.md', 796, 79, 'eventcounts'),
                              ('src/lib.rs', 39, 92, 'eventcounts'), ('src/lib.rs', 355, 83, 'eventcounts')],
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def selection(variants, review, credits=None):
    """Match only the supplying crate's MIT file. A supplement can have identical bytes."""
    previous = cargo_history.source_decisions(cargo_history.REVIEW.read_text(encoding='utf-8'))
    selected = {}
    for row in variants:
        key = row['cargo']
        direct = 'crates/' + key.replace(' v', '-') + '/LICENSE-MIT'
        comments = (credits or {}).get(key, {}).get('files', {})
        expected = 1 + sum(len(spec['ranges']) for spec in comments.values())
        if (key not in previous and row['selected'] == 'MIT' and row['ranges'] == expected
                and review[key]['notices'].get(direct) == SHARED_MIT):
            require(key not in selected, 'Unexpected additional manifest variant for ' + key)
            selected[key] = row
    require(SEPARATE <= selected.keys(), 'Review changes to the four separate cases')
    return {key: selected[key] for key in sorted(selected.keys() - SEPARATE)}


def verify_scope(rows, credits=None):
    pins = ''.join(key + '  ' + row['manifestRowSha256'] + '\n' for key, row in sorted(rows.items()))
    expected = COMMENT_ROWS if credits else ROWS
    require(len(rows) == 16 and sha(pins.encode()) == expected, 'Changed source group or manifest rows')
    require(sha(canonical({key: row['units'] for key, row in rows.items()})) == ROLES,
            'Changed compiler programs, target scope, features or unit kinds')


def check_lock(key, digest, entries):
    matches = [p for p in entries if p['name'] + ' v' + p['version'] == key]
    require(len(matches) == 1 and matches[0].get('source') == native.REGISTRY
            and matches[0].get('checksum') == digest, 'Different registry entry for ' + key)


def declarations(key, files, expected):
    require(expected in DECLARED, 'Expected one of the two dual declarations')
    manifests = {}
    for path in ('Cargo.toml', 'Cargo.toml.orig'):
        package = tomllib.loads(files[path].decode())['package']
        require(package['name'] + ' v' + package['version'] == key and package.get('license') == expected
                and 'license-file' not in package, 'Check original declaration for ' + key + '/' + path)
        manifests[path] = dict(license=expected, sha256=sha(files[path]))
    return manifests


def file_hashes(files, tree, digest):
    hashes = {path: sha(data) for path, data in files.items()}
    require(tree == dict(originalSha256=digest, compilerTreeSha256=sha(canonical(hashes) + b'\n'),
                         files=len(files), transformations=[]), 'Different or transformed compiler tree')
    return hashes


def references(key, files):
    result = []
    for path, start, size, kind in EXTRA.get(key, ()):
        data = files[path]
        text = data[start:start+size]
        require((not start or data[start-1:start] == b'\n') and len(text) == size and text.endswith(b'\n'),
                'Incomplete source citation for ' + key)
        result.append(dict(file=path, start=start, bytes=size, kind=kind, sha256=sha(text)))
    return result


def inspect(key, files, row, review, catalog, credit=None):
    """Compare every original file to the unmodified compiler tree and rerun attribution matching."""
    hashes = file_hashes(files, review['compilerTree'], row['archiveSha256'])
    manifests = declarations(key, files, row['declared'])
    require(row['conclusion'] == review['conclusion'] == UNKNOWN and row['selected'] == review['selected'] == 'MIT'
            and not review['grants'], 'Changed package evidence for ' + key)
    checks, texts, paths = {}, {}, {}
    pending = {}
    if credit:
        require(credit['archiveSha256'] == row['archiveSha256'], 'Different credited archive for ' + key)
        pending = dict(credit['files'])
    for path, data in files.items():
        data.decode('utf-8')
        require(b'\0' not in data, 'Unexpected binary member in ' + key)
        if path in ('LICENSE-MIT', 'LICENSE-APACHE'):
            require(hashes[path] in catalog, 'Unrecognized full notice for ' + key)
            reference, original = catalog[hashes[path]]
            require(data == original and (reference == 'rust/audit/notices/accesskit-MIT' if path == 'LICENSE-MIT'
                    else reference in ('rust/audit/notices/accesskit-Apache-2.0',
                                       'rust/audit/notices/unicode-bidi-LICENSE-APACHE')),
                    'Unexpected license file for ' + key)
            paths[path] = reference
            texts['crates/' + key.replace(' v', '-') + '/' + path] = data
        else:
            native.source_notices.note_source(checks, path, data, pending.pop(path, None))
    require(not pending and len(paths) == 2 and 'README.md' in checks
            and len(checks['README.md']['ranges']) == 1
            and sum(len(spec['ranges']) for spec in checks.values()) == row['ranges']
            and review['files'] == {p: dict(spec, observedSpdxLines=[]) for p, spec in checks.items()},
            'Review changed source attribution for ' + key)
    for path, spec in checks.items():
        texts.update(native.source_notices.excerpt_members(spec, files[path]))
    require(len(texts) == 2 + row['ranges'] and review['notices'] == {p: sha(b) for p, b in texts.items()},
            'Different direct notices or README excerpt for ' + key)
    return dict(manifests=manifests, sourceFiles=hashes, references=paths, notices=review['notices'],
                compilerTree=review['compilerTree'], readme=checks['README.md']['ranges'][0],
                otherSources=references(key, files), **row), texts


def originals(source, rows, review, catalog, credits=None):
    wanted = {k.replace(' v', '-')+'.crate': k for k in rows}
    records, notices, blocks = {}, {}, {}
    with tarfile.open(source, 'r:') as kit:
        for member in kit:
            name = Path(member.name).name
            if name not in wanted:
                continue
            key = wanted[name]
            require(key not in records and member.isfile() and member.size < 32 << 20, 'Ambiguous source for ' + key)
            data = kit.extractfile(member).read()
            require(sha(data) == rows[key]['archiveSha256'], 'Different original crate ' + key)
            files = native.unpack(data, name.removesuffix('.crate'))
            record, notices[key] = inspect(key, files, rows[key], review[key], catalog, (credits or {}).get(key))
            record['archiveMember'] = member.name
            records[key] = record
            for item in record['otherSources']:
                start = item['start']
                blocks[item['sha256']] = files[item['file']][start:start+item['bytes']]
    require(records.keys() == rows.keys(), 'Missing source archive')
    citations = {key: r['otherSources'] for key, r in records.items() if r['otherSources']}
    require(sha(canonical(citations)) == CITATIONS, 'Changed source citations')
    return records, notices, blocks


def compare(target, payload, rows, texts, blocks):
    """Check every applicable member, then search the whole ZIP for other source citations."""
    count = 0
    for key, row in rows.items():
        if target in row['units']:
            for path, original in texts[key].items():
                require(payload.get(path) == original, 'Different packaged bytes for ' + target + '/' + path)
                count += 1
    matches = {digest: sorted(p for p, content in payload.items() if block in content)
               for digest, block in blocks.items()}
    return dict(noticeOccurrences=count, otherSourceMatches=matches)


def verify(verified, worksheet, revision, digest):
    require(revision != BASE or digest == cargo_history.WORKSHEETS[BASE], 'Different historical worksheet pin')
    raw = worksheet.read_bytes()
    require(sha(raw) == digest, 'Different worksheet SHA-256')
    review = json.loads(raw, object_pairs_hook=ledger.excerpts.unique)['fileReview']
    evidence, _ = ledger.collect(verified, worksheet, revision, digest)
    index = ledger.notices.reviewed_credits(revision)
    credits = {key: index[key] for key in EXTRA if key in index}
    require(not credits or credits.keys() == EXTRA.keys(), 'Incomplete set of reviewed comments')
    rows = selection(evidence['variants'], review, credits)
    verify_scope(rows, credits)
    locks = {}
    for role, path in LOCKS.items():
        data = native.git('cat-file', 'blob', revision + ':' + path)
        entries = tomllib.loads(data.decode())['package']
        for key, row in rows.items():
            if any(role in roles for roles in row['units'].values()):
                check_lock(key, row['archiveSha256'], entries)
        locks[path] = sha(data)
    archive, used = ledger.notices.originals(verified, revision)
    source = ledger.notices.source_tar(archive('windows-x64-sources'))
    records, texts, blocks = originals(source, rows, review, refs.references(revision), credits)
    comparisons = {}
    for arch, machine in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        for platform, reader in (('linux', ledger.cargo.linux), ('windows', ledger.cargo.windows)):
            target = platform + '-' + arch
            raw = reader(archive, revision, arch, machine)[-1]
            require(sha(raw) == evidence['targets'][target]['noticesSha256'], 'Different notice ZIP for ' + target)
            comparisons[target] = compare(target, ledger.notices.members(raw), records, texts, blocks)
    require(used == evidence['archives'], 'Original archives changed between comparisons')
    counts = dict(keys=len(records), files=sum(len(r['sourceFiles']) for r in records.values()),
                  distinctReadmeExcerpts=len({r['readme']['sha256'] for r in records.values()}),
                  noticeOccurrences=sum(r['noticeOccurrences'] for r in comparisons.values()),
                  otherSourceLocations=sum(len(r['otherSources']) for r in records.values()),
                  distinctOtherSources=len(blocks), byProgram=Counter(
                      '+'.join(sorted(roles)) for r in records.values() for roles in r['units'].values()))
    return dict(revision=revision, worksheetSha256=digest, archives=used, targets=evidence['targets'],
                lockfiles=locks, manifestRowsSha256=COMMENT_ROWS if credits else ROWS, compilerRolesSha256=ROLES,
                counts=counts, sources=records, comparisons=comparisons)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', default=BASE)
    parser.add_argument('--worksheet-sha256', default=cargo_history.WORKSHEETS[BASE])
    parser.add_argument('verified', type=Path)
    parser.add_argument('worksheet', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.verified, args.worksheet, args.revision, args.worksheet_sha256),
                     sort_keys=True, indent=2))
