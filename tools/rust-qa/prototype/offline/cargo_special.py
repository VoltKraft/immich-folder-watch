"""Reconcile seven source reviews and a pin-project-lite control with the original packages."""
import argparse
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import tomllib
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_readme as reader
    import cargo_review_ledger as ledger
    import native_provenance as native
    from notice_inventory import digest, members, originals, require, sha, source_tar
finally:
    sys.path.pop(0)


REVISION = '2d37d9187c717f32d2100b5fd269165bedfc8515'
WORKSHEET = '1a902740c291ed52fa769fccb7f20506fe877313d2be825607c28e869a60dcd8'
MANIFEST = '9b5660cba1c03808f0dd598e503b8f9e94865890debaf77d55a6761e23e88674'
ARCHIVES = '975a04c5f1065b0e447713b37e823e09ed5f97f057638b9b4ad410fdb35e42d5'
CITATIONS = '5a3da2cf7ebf7c4ce9249f4c9d7f2ea872b1ae2132c00a7bca8d460cc427d74d'
ROWS = '0699a631e25f8ccaef184a40863b505fe4ac8c3129328b15db451420ed102c27'
NIX_LICENSE = '66e3ee1fa7f909ad3c612d556f2a0cdabcd809ad6e66f3b0605015ac64841b70'
ICU = 'icu_provider v2.4.0'
BODY = 'http-body-util v0.1.5'
PIPE = 'os_pipe v1.2.3'
PIN = 'pin-project-lite v0.2.18'
ZMIJ = 'zmij v1.0.23'
SUPPLEMENT = 'rust/audit/notices/zmij-1.0.23-vitaut-MIT'
KEYS = reader.SEPARATE | {BODY, ICU, PIPE}
# Zero-based byte positions in the original LF-terminated files, outside the indexed notices.
REFERENCES = {
    'itoa v1.0.19': [
        ('README.md', 805, 127, 'libcore'), ('README.md', 992, 95, 'libcore-link'),
        ('src/lib.rs', 564, 144, 'libcore'), ('src/lib.rs', 778, 99, 'libcore-link'),
        ('src/lib.rs', 16415, 280, 'Granlund and Montgomery'), ('src/lib.rs', 16931, 158, 'multiplier')],
    ZMIJ: [
        ('README.md', 834, 227, 'port and upstream commit'), ('src/lib.rs', 568, 135, 'port'),
        ('src/lib.rs', 489, 75, 'algorithms'), ('src/lib.rs', 707, 153, 'algorithm links'),
        ('src/lib.rs', 14455, 82, 'Dougall Johnson'), ('src/lib.rs', 34523, 53, 'Dougall Johnson'),
        ('src/lib.rs', 38260, 45, 'Xiang JunBo'), ('src/lib.rs', 52219, 39, 'Xiang JunBo')],
    BODY: [('src/either.rs', 507, 190, 'projection'), ('src/either.rs', 2482, 611, 'altered expansion')],
    ICU: [('src/hello_world.rs', 3889, 73, 'Wiktionary')],
}


def references(key, files):
    result = []
    for path, start, size, label in REFERENCES.get(key, ()):
        data = files[path]
        block = data[start:start + size]
        require(data[start-1:start] == b'\n' and len(block) == size and block.endswith(b'\n'),
                'Incomplete original lines for ' + key)
        result.append(dict(file=path, start=start, bytes=size, source=label, sha256=sha(block)))
    return result


def translations(files):
    require(b'#[cfg(feature = "alloc")]\npub mod hello_world;' in files['src/lib.rs'],
            'Changed hello_world gate')
    data = files['src/hello_world.rs']
    require(data.count(b'    const DATA:') == 1, 'Expected one translation table')
    body, end, _ = data.split(b'    const DATA:')[1].partition(b'\n    ];')
    require(end, 'Unterminated translation table')
    table = body.splitlines()[1:]
    values = []
    for line in table:
        if line.strip().startswith(b'//'):
            continue
        match = re.fullmatch(rb'        \("[^"]+", "[^"]*", "([^"\\]+)"\),', line)
        require(match, 'Unrecognized translation row')
        values.append(match[1])
    require(len(set(values)) == len(values) == 35, 'Different translation count')
    return values


def declaration(key, path, raw, expected):
    package = tomllib.loads(raw.decode('utf-8'))['package']
    name, version = key.split(' v')
    # ICU inherits both fields in its unnormalized manifest.
    inherited = key == ICU and path == 'Cargo.toml.orig'
    require(package['name'] == name and 'license-file' not in package
            and package['license'] == (dict(workspace=True) if inherited else expected)
            and package['version'] == (dict(workspace=True) if inherited else version),
            'Changed Cargo declaration for ' + key)
    return dict(sha256=sha(raw), version=package['version'], license=package['license'])


def inspect(key, files, row, review):
    hashes = reader.file_hashes(files, review['compilerTree'], row['archiveSha256'])
    require(row['conclusion'] == review['conclusion'] == reader.UNKNOWN and not review['grants'],
            'Different source review for ' + key)
    manifests = {p: declaration(key, p, files[p], row['declared']) for p in ('Cargo.toml', 'Cargo.toml.orig')}
    checks, texts = {}, {}
    for path, data in files.items():
        if path.startswith('LICENSE'):
            texts['crates/' + key.replace(' v', '-') + '/' + path] = data
        else:
            native.source_notices.note_source(checks, path, data)
    observed = {p: dict(spec, observedSpdxLines=['Apache-2.0 OR MIT'] if key == PIN and p != 'README.md' else [])
                for p, spec in checks.items()}
    require(review['files'] == observed, 'Changed attribution locations for ' + key)
    for path, spec in checks.items():
        texts.update(native.source_notices.excerpt_members(spec, files[path]))
    if key == ZMIJ:
        texts['repository/' + SUPPLEMENT] = native.git('cat-file', 'blob', REVISION + ':' + SUPPLEMENT)
    require({p: sha(b) for p, b in texts.items()} == review['notices'], 'Changed notice set for ' + key)
    return dict(sourceFiles=hashes, manifests=manifests, notices=review['notices'], attributions=checks,
                references=references(key, files), **row), texts


def sources(kit, rows, reviews):
    wanted = {k.replace(' v', '-') + '.crate': k for k in rows}
    records, texts, blocks = {}, {}, {}
    values = None
    with tarfile.open(kit, 'r:') as tar:
        for member in tar:
            key = wanted.get(Path(member.name).name)
            if not key:
                continue
            require(key not in records and member.isfile() and member.size < 16 << 20,
                    'Unexpected source member for ' + key)
            raw = tar.extractfile(member).read()
            require(sha(raw) == rows[key]['archiveSha256'], 'Different original archive for ' + key)
            files = native.unpack(raw, key.replace(' v', '-'))
            record, texts[key] = inspect(key, files, rows[key], reviews[key])
            records[key] = dict(record, archiveMember=member.name)
            for item in record['references']:
                start = item['start']
                blocks[item['sha256']] = files[item['file']][start:start + item['bytes']]
            if key == ICU:
                values = translations(files)
    require(records.keys() == rows.keys() and values, 'Missing original sources')
    citations = {k: record['references'] for k, record in records.items()}
    require(sha(reader.canonical(citations)) == CITATIONS, 'Different citation ranges')
    return records, texts, blocks, values


def worker(archive, platform, arch, machine):
    prefix = 'immich-folder-watch-' + platform + '-' + arch
    binary = 'immich-folder-watch-worker' + ('.exe' if platform == 'windows' else '')
    path = prefix + '/' + binary
    if platform == 'windows':
        with ZipFile(archive('windows-payload-' + arch)) as source:
            with ZipFile(io.BytesIO(source.read(prefix + '.zip'))) as payload:
                require(payload.namelist().count(path) == 1, 'Ambiguous PE worker')
                return binary, payload.read(path)
    suffix = machine if arch == 'x64' else machine + '-experimental'
    with ZipFile(archive('rust-portable-' + suffix)) as source:
        with source.open(prefix + '.tar.gz') as stream, tarfile.open(fileobj=stream, mode='r|gz') as payload:
            data = None
            for member in payload:
                if member.name == path:
                    require(data is None and member.isfile(), 'Ambiguous ELF worker')
                    data = payload.extractfile(member).read()
            require(data, 'Missing ELF worker')
            return binary, data


def compare(target, payload, rows, texts, blocks, values, binary, image):
    manifest = json.loads(payload['manifest.json'], object_pairs_hook=ledger.excerpts.unique)
    packages = manifest['packages']
    require(manifest['platform'] == target and manifest['revision'] == REVISION
            and manifest['programs'][binary]['sha256'] == sha(image), 'Different worker or target')
    owners = {k for k in rows if target in rows[k]['units']}
    require(packages.keys() & rows.keys() == owners, 'Different Cargo owner set')
    for key in owners:
        require(sorted(packages[key]['notices']) == sorted(texts[key])
                and all(payload.get(p) == data for p, data in texts[key].items()),
                'Changed notice ownership or bytes for ' + key)
    matches = {h: sorted(p for p, data in payload.items() if block in data) for h, block in blocks.items()}
    require(not any(matches.values()), 'Review additional packaged citations')
    names = {name: sorted(path for path, data in payload.items() if name.encode() in data)
             for name in ('Dougall Johnson', 'Xiang JunBo', 'Victor Zverovich')}
    require(names == {'Dougall Johnson': [], 'Xiang JunBo': [], 'Victor Zverovich': ['repository/' + SUPPLEMENT]},
            'Review named references')
    require(not any(sha(data) == NIX_LICENSE for data in payload.values()), 'Review the nix notice')
    require(not any(value in image for value in values), 'Example translation found in worker')
    return dict(workerSha256=sha(image), literalMatches=0, fullNixLicenseMembers=0,
                otherSourceMatches=matches, nameMatches=names,
                noticeOccurrences=sum(len(texts[k]) for k in owners - {PIN}), owners=sorted(owners - {PIN}))


def verify(verified, worksheet):
    require(digest(ledger.cargo.ROOT/'docs/rust/candidate-2d37d918.sha256') == MANIFEST,
            'Different Actions manifest')
    raw = worksheet.read_bytes()
    require(sha(raw) == WORKSHEET, 'Different worksheet')
    report = json.loads(raw, object_pairs_hook=ledger.excerpts.unique)
    evidence, _ = ledger.collect(verified, worksheet, REVISION, WORKSHEET)
    require(sha(reader.canonical(evidence['archives'])) == ARCHIVES, 'Different original Actions receipts')
    selected = [r for r in evidence['variants'] if r['cargo'] in KEYS | {PIN}]
    rows = {r['cargo']: r for r in selected}
    require(len(selected) == len(rows) == 8 and sha(reader.canonical(rows)) == ROWS,
            'Changed manifest rows or compilation units')
    for target, roles in rows[ICU]['units'].items():
        require(roles.keys() == {'worker'} and len(roles['worker']) == 1
                and roles['worker'][0]['features'] == ['baked']
                and roles['worker'][0]['compiledFor'] == [evidence['targets'][target]['triple']],
                'Changed ICU unit or features')
    locks = {}
    for role, path in reader.LOCKS.items():
        data = native.git('cat-file', 'blob', REVISION + ':' + path)
        entries = tomllib.loads(data.decode())['package']
        locks[path] = sha(data)
        for key, row in rows.items():
            if any(role in roles for roles in row['units'].values()):
                reader.check_lock(key, row['archiveSha256'], entries)
    archive, used = originals(verified, REVISION)
    kit = source_tar(archive('windows-x64-sources'))
    records, texts, blocks, values = sources(kit, rows, report['fileReview'])
    comparisons = {}
    for arch, machine in (('x64', 'x86_64'), ('arm64', 'aarch64')):
        for platform, read in (('linux', ledger.cargo.linux), ('windows', ledger.cargo.windows)):
            target = platform + '-' + arch
            raw = read(archive, REVISION, arch, machine)[-1]
            require(sha(raw) == evidence['targets'][target]['noticesSha256'], 'Different notice ZIP')
            binary, image = worker(archive, platform, arch, machine)
            comparisons[target] = compare(target, members(raw), records, texts, blocks, values, binary, image)
    require(used == evidence['archives'], 'Changed original archives')
    control = records.pop(PIN)
    counts = dict(keys=len(records), files=sum(len(r['sourceFiles']) for r in records.values()),
                  targetRows=sum(len(r['units']) for r in records.values()), distinctReferences=len(blocks),
                  noticeOccurrences=sum(v['noticeOccurrences'] for v in comparisons.values()))
    return dict(revision=REVISION, worksheetSha256=WORKSHEET, archives=used, lockfiles=locks, sources=records,
                projectionControl=control, translationSha256=[sha(v) for v in values], comparisons=comparisons,
                targets=evidence['targets'], counts=counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('verified', type=Path)
    parser.add_argument('worksheet', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.verified, args.worksheet), sort_keys=True, indent=2))
