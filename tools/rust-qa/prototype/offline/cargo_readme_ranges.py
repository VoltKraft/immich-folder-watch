"""Recheck the 36 single-README Cargo rows and two futures controls at f6ca516c."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tomllib
from zipfile import BadZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_readme as reader
    import cargo_special as special
    from cargo_readme import ledger, native, require, sha
finally:
    sys.path.pop(0)


REVISION = 'f6ca516cc64acf0c6591f03946548c9c3cc12851'
MANIFEST = '17b8a2e106a9dd0679bcf0691df1d5deba878ac0ddb90116b6dfb898de7aa6db'
WORKSHEET = 'b4acc9a0094ece4b023212501d4efcceb4d1927f4327254c27a0da08380546d9'
ARCHIVES = '219ff0e4c21df1beb9f188485b77041db20ac803d41d2ef2755d05e53fba6548'
ROWS = 'fc5c7d077955fb3f73cb680711cfac1fb640ccf14116ace030137dec43858bb6'
KEYS = '6d16402de83c46255ce5164f7ee88108bcce8aacd21da56ab64db8e15841ae44'
LINES = '18889f26e24126f9996a5d5c8057497f72806eb26dd724cf2e9ca9a2cc2594bf'
CONTROLS = {'futures-channel v0.3.34', 'futures-util v0.3.34'}
TEMPLATE = 'downcast-rs v1.2.1'
DIRECT = {'LICENSE-MIT', 'LICENSE-APACHE'}
INHERITED = {'anstyle', 'toml_datetime', 'toml_parser'}
LEGACY = {'core_detect', 'downcast-rs', 'fallible-streaming-iterator', 'guillotiere', 'version_check'}
# Supplementary observations outside the indexed ranges. Include each final LF.
OFFSETS = {
    'const-oid v0.10.3': [('src/db/generated.rs', 0), ('src/db.rs', 27)],
    'crc32fast v1.5.5': [('src/specialized/pclmulqdq.rs', 0)],
    'digest v0.11.3': [('src/dev/rng.rs', 0)],
    'fixedbitset v0.5.9': [('src/range.rs', 56)],
    'hybrid-array v0.4.15': [('src/lib.rs', 2820)],
    'zeroize v1.9.2': [('src/bulk.rs', 3078)],
    'futures-util v0.3.34': [('src/async_await/random.rs', 153), ('src/async_await/random.rs', 520),
                             ('src/io/buf_writer.rs', 4202), ('src/io/buf_writer.rs', 4682),
                             ('src/io/line_writer.rs', 316), ('src/lock/bilock.rs', 10516)],
}


def selection(variants, review, credits):
    history = reader.cargo_history
    previous = history.source_decisions(history.REVIEW.read_text(encoding='utf-8'))
    small = reader.selection(variants, review, credits)
    reader.verify_scope(small, credits)
    known = previous.keys() | small.keys() | special.KEYS
    require(len(known) == 41, 'Changed earlier source review groups')
    selected = set()
    for row in variants:
        key = row['cargo']
        record = review[key]
        direct = {'crates/' + key.replace(' v', '-') + '/' + p for p in DIRECT}
        if (key not in known and row['ranges'] == 1 and row['declared'] in reader.DECLARED
                and record['files'].keys() == {'README.md'} and not record['compilerTree']['transformations']
                and len(record['notices']) == 3 and direct <= record['notices'].keys()):
            selected.add(key)
    require(len(selected) == 36 and sha(''.join(k + '\n' for k in sorted(selected)).encode()) == KEYS,
            'Changed single-README selection')
    matches = [r for r in variants if r['cargo'] in selected | CONTROLS]
    rows = {r['cargo']: r for r in matches}
    require(len(matches) == len(rows) == 38 and sha(reader.canonical(rows)) == ROWS,
            'Different controls, manifest variants or compiler units')
    return rows


def declarations(key, files, expected):
    name, version = key.split(' v')
    if name in LEGACY:
        require(expected == 'MIT OR Apache-2.0', 'Changed normalized declaration for ' + key)
        return {p: special.declaration(key, p, files[p], 'MIT/Apache-2.0') for p in ('Cargo.toml', 'Cargo.toml.orig')}
    if name not in INHERITED:
        return reader.declarations(key, files, expected)
    data = files['Cargo.toml.orig']
    package = tomllib.loads(data.decode())['package']
    require(package['name'] == name and package['version'] == version and 'license-file' not in package
            and package['license'] == {'workspace': True}, 'Expected inherited original license for ' + key)
    return {'Cargo.toml.orig': dict(sha256=sha(data), license=package['license']),
            'Cargo.toml': special.declaration(key, 'Cargo.toml', files['Cargo.toml'], expected)}


def lines(key, files, markers, blocks):
    result = []
    for path, start in OFFSETS.get(key, ()):
        data = files[path]
        end = data.find(b'\n', start) + 1
        spans = markers.get(path, {}).get('ranges', [])
        require((not start or data[start-1:start] == b'\n') and start < end
                and all(end <= r['start'] or start >= r['start'] + r['bytes'] for r in spans),
                f'Expected complete unindexed line at {key}/{path}+{start}')
        block = data[start:end]
        blocks[sha(block)] = block
        result.append(dict(file=path, start=start, bytes=len(block), sha256=sha(block)))
    return result


def inspect(key, files, row, review, blocks, credits):
    hashes = reader.file_hashes(files, review['compilerTree'], row['archiveSha256'])
    require(row['conclusion'] == review['conclusion'] == reader.UNKNOWN and not review['grants'],
            'Changed review for ' + key)
    manifests = declarations(key, files, row['declared'])
    texts = {'crates/' + key.replace(' v', '-') + '/' + p: files[p] for p in DIRECT}
    checks, binary = {}, []
    for path, data in files.items():
        if path in DIRECT:
            continue
        if b'\0' in data:
            binary.append(path)
        else:
            native.source_notices.note_source(checks, path, data, credits.get(path))
    template = []
    if key == TEMPLATE:
        for span in checks.pop('README.tpl')['ranges']:
            block = files['README.tpl'][span['start']:span['start'] + span['bytes']]
            readme = checks['README.md']['ranges'][0]
            offset = files['README.md'].find(block, readme['start'], readme['start'] + readme['bytes'])
            require(offset >= 0 and sha(block) == span['sha256'], 'Template outside packaged README')
            blocks[span['sha256']] = block
            template.append(dict(span, readmeOffset=offset))
        require(len(template) == 2, 'Changed README template ranges')
    require(review['files'] == {p: dict(spec, observedSpdxLines=[]) for p, spec in checks.items()},
            'Changed original attribution ranges for ' + key)
    for path, spec in checks.items():
        texts.update(native.source_notices.excerpt_members(spec, files[path]))
    require(len(texts) == (5 if key in CONTROLS else 3)
            and {p: sha(b) for p, b in texts.items()} == review['notices'],
            'Changed direct notices or excerpts for ' + key)
    return dict(sourceFiles=hashes, manifests=manifests, markers=checks, notices=review['notices'],
                compilerTree=review['compilerTree'], binaryFiles=sorted(binary), templateRanges=template,
                otherLines=lines(key, files, checks, blocks), **row), texts


def sources(kit, rows, review, credits):
    wanted = {k.replace(' v', '-') + '.crate': k for k in rows}
    records, texts, blocks = {}, {}, {}
    with tarfile.open(kit, 'r:') as tar:
        for member in tar:
            key = wanted.get(Path(member.name).name)
            if not key:
                continue
            require(key not in records and member.isfile() and member.size < 32 << 20, 'Ambiguous source for ' + key)
            raw = tar.extractfile(member).read()
            require(sha(raw) == rows[key]['archiveSha256'], 'Different original crate ' + key)
            files = native.unpack(raw, key.replace(' v', '-'))
            comments = credits.get(key, {}).get('files', {})
            record, texts[key] = inspect(key, files, rows[key], review[key], blocks, comments)
            records[key] = dict(record, archiveMember=member.name)
    require(records.keys() == rows.keys(), 'Missing original crates')
    positions = sorted((k, s['file'], s['start'], s['sha256']) for k, r in records.items() for s in r['otherLines'])
    require(sha(reader.canonical(positions)) == LINES, 'Changed supplementary source lines')
    return records, texts, blocks


def compare(target, payload, records, texts, blocks):
    template = records[TEMPLATE]
    readme = template['markers']['README.md']['ranges'][0]['sha256']
    check = reader.compare(target, payload, records, texts, blocks)
    expected = ['source-notices/' + readme + '.txt'] if target in template['units'] else []
    matches = check['otherSourceMatches']
    check['templateMatches'] = {s['sha256']: matches.pop(s['sha256']) for s in template['templateRanges']}
    require(all(paths == expected for paths in check['templateMatches'].values()),
            'Different template matches for ' + target)
    require(not any(matches.values()), 'Review additional line in ' + target)
    return check


def counts(records):
    roles = Counter('+'.join(sorted(u)) for r in records.values() for u in r['units'].values())
    direct = {h for r in records.values() for p, h in r['notices'].items() if p.startswith('crates/')}
    return dict(keys=len(records), files=sum(len(r['sourceFiles']) for r in records.values()),
                roles=roles, targetRows=sum(roles.values()),
                noticeOccurrences=sum(len(r['units']) * len(r['notices']) for r in records.values()),
                directHashes=len(direct),
                readmeHashes=len({r['markers']['README.md']['ranges'][0]['sha256'] for r in records.values()}))


def verify(verified, worksheet):
    require(ledger.notices.digest(ledger.cargo.ROOT/'docs/rust/candidate-f6ca516c.sha256') == MANIFEST,
            'Different candidate archive list')
    raw = worksheet.read_bytes()
    require(sha(raw) == WORKSHEET, 'Expected the original f6ca516c file review worksheet')
    review = json.loads(raw, object_pairs_hook=ledger.excerpts.unique)['fileReview']
    evidence, _ = ledger.collect(verified, worksheet, REVISION, WORKSHEET)
    require(sha(reader.canonical(evidence['archives'])) == ARCHIVES, 'Different original Actions receipts')
    credits = ledger.notices.reviewed_credits(REVISION)
    rows = selection(evidence['variants'], review, {k: credits[k] for k in reader.EXTRA})
    locks = {}
    for role, path in reader.LOCKS.items():
        data = native.git('cat-file', 'blob', REVISION + ':' + path)
        entries = tomllib.loads(data.decode())['package']
        locks[path] = sha(data)
        for key, row in rows.items():
            if any(role in roles for roles in row['units'].values()):
                reader.check_lock(key, row['archiveSha256'], entries)
    archive, used = ledger.notices.originals(verified, REVISION)
    kit = ledger.notices.source_tar(archive('windows-x64-sources'))
    records, texts, blocks = sources(kit, rows, review, credits)
    comparisons = {}
    for arch, machine in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        for platform, read in (('linux', ledger.cargo.linux), ('windows', ledger.cargo.windows)):
            target = platform + '-' + arch
            raw = read(archive, REVISION, arch, machine)[-1]
            require(sha(raw) == evidence['targets'][target]['noticesSha256'], 'Different notice ZIP for ' + target)
            payload = ledger.notices.members(raw)
            comparisons[target] = compare(target, payload, records, texts, blocks)
    require(used == evidence['archives'], 'Changed original archives')
    controls = {key: records.pop(key) for key in CONTROLS}
    futures = {k: r for k, r in records.items() if k.startswith('futures-')}
    common = set.intersection(*(set(r['notices'].values()) for r in [*futures.values(), *controls.values()]))
    require(len(futures) == 4 and len(common) == 3, 'Changed shared futures notices')
    return dict(revision=REVISION, worksheetSha256=WORKSHEET, archives=used, targets=evidence['targets'],
                lockfiles=locks, keysSha256=KEYS, sources=records, controls=controls, comparisons=comparisons,
                selection=counts(records), controlCounts=counts(controls), futures=counts(futures),
                commonFuturesHashes=sorted(common),
                distinctOtherLines=len(blocks) - len(records[TEMPLATE]['templateRanges']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('verified', type=Path, help='Candidate Actions receipt (verified.json)')
    parser.add_argument('worksheet', type=Path, help='Pinned f6ca516c notice file review JSON')
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.verified, args.worksheet), sort_keys=True, indent=2))
    except (ValueError, KeyError, OSError, tarfile.TarError, BadZipFile, subprocess.SubprocessError) as error:
        parser.error(str(error))
