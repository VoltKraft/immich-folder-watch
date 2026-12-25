"""Trace separate credits for the 34 MIT notices lacking a preceding attribution."""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_portions import source_range
from archive_rights import original, payload
from license_review import NOTICES, UNKNOWN, archive, digest, encode, require
from msi_coverage import CURRENT, REPORTS, ROOT
from notice_documents import AUDIT

# Compare the identified publisher objects to the same source files or repository copies.
DONORS = {
    'half': 'crates/half-2.7.1/.reuse/dep5',
    'color': 'crates/color-0.3.3/src/lib.rs',
    'linebender': 'crates/linebender_resource_handle-0.1.1/AUTHORS',
    'tinystr': AUDIT + 'tinystr-0.8.5-earlier-tinystr-MIT',
    'accesskit': AUDIT + 'accesskit-MIT',
    'accesskit-header': 'crates/accesskit-0.25.2/src/lib.rs',
    'adler': 'crates/adler2-2.0.1/LICENSE-0BSD',
    'once': 'crates/once_cell-1.21.4/LICENSE-MIT',
    'json': 'crates/serde_json-1.0.154/src/lexical/mod.rs',
    'ring': 'crates/ring-0.17.14/src/polyfill/once_cell/LICENSE-MIT',
    'image': 'crates/image-0.25.10/src/lib.rs',
    'atomic': 'crates/atomic-waker-1.1.2/LICENSE-THIRD-PARTY',
}
MARK = re.compile(rb'copyright|\xc2\xa9|\(c\)\s+(?:19|20)\d{2}|\bauthor:', re.I)


# These are dispositions for the pinned sources, not a way of inferring authorship.
CREDITS = {
    'accesskit': 'Retain the dated AccessKit source headers and separate Chromium and kurbo attributions.',
    'color': 'Keep the 2024 Color Authors credit including generated code.',
    'half': 'Keep Kathryn Long in DEP5, including the 2021 all-files entry.',
    'linebender_resource_handle': 'Keep the Raw Resource Handle Authors headers with the contributor list.',
    'rustc-hash': 'Keep the Rust Project Developers 2015 header with version 1.1.0.',
}
RELATED = {
    'adler2': 'Jonas Schievink appears on the 0BSD option.',
    'atomic-waker': 'Alex Crichton and The Tokio Authors apply to the separately credited input.',
    'image': 'Keep the JPEG terms apart from the Guillaume Gomez MIT attribution.',
    'serde-saphyr': 'Retain cho-minsung and bradleyd for the cited tests.',
    'serde_json': 'Alexander Huszagh is credited for the lexical adaptation.',
    'unicode-ident': 'Keep the Unicode credit with the data.',
    'tinystr': 'Keep Unicode and IBM credits separate from the historical MIT tests.',
    'tracing-core': 'Do not transfer the Tokio or spin credit to the once_cell comparison.',
}


def disposition(row, sources):
    marks = [m for name in row['packages'] for m in sources[name]['markers'] if m['kind'] != 'other']
    row['namedLines'] = len(marks)
    if not marks:
        row.update(scope='no separate claim found', action='Retain the supplied grant without adding a holder.')
        return
    name = row['packages'][0].split()[0]
    if name in CREDITS:
        row.update(scope='source credit', action=CREDITS[name])
    else:
        require(name in RELATED, 'Unreviewed named source')
        row.update(scope='separate material', action=RELATED[name])


def installed(archives, pins, arch, prior):
    portable, inventory = payload(archives, CURRENT, pins, arch)
    with archive(portable) as package:
        raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
    require(inventory['msiSha256'] == prior['msiSha256'] and digest(raw) == prior['noticesSha256'],
            'Different product')
    with archive(raw) as z:
        files = {path: z.read(path) for path in z.namelist()}
        require(len(files) == len(z.namelist()), 'Repeated notice')
    manifest = json.loads(files['manifest.json'])
    rows = {k: v for k, v in prior['documents'].items() if v.get('attribution') == ''}
    require(len(rows) == 34 and manifest['revision'] == CURRENT, 'Expected 34 notices')
    packages = {}
    for path, row in rows.items():
        require(row['group'].startswith('MIT') and digest(files[path]) == row['sha256']
                and row['packages'], 'Different permission')
        for owner in row['packages']:
            package = manifest['packages'][owner]
            require(path in package['notices'] and all(digest(files[k]) == manifest['notices'][k]
                    for k in package['notices']), 'Changed package notices')
            packages[owner] = {k: v for k, v in package.items() if k != 'ringTargetSelection'}
    records = dict(msiSha256=inventory['msiSha256'], noticesSha256=digest(raw), licenseConcluded=UNKNOWN)
    return rows, packages, {k: files[k] for pkg in packages.values() for k in pkg['notices']}, records


def intervals(path, raw, data, package, files):
    pieces = []
    key = 'crates/' + path
    if key in package['notices']:
        require(files[key] == data, 'Different whole-file credit')
        pieces.append((0, len(data), key))
    meta = package.get('sourceAttributions', {}).get(raw)
    if meta:
        require(digest(data) == meta['sha256'], 'Different credited source')
        for row in meta['ranges']:
            key = 'source-notices/' + row['sha256'] + '.txt'
            require(key in package['notices'], 'Missing package association')
            source_range(data, row, files[key])
            pieces.append((row['start'], row['start'] + row['bytes'], key))
    return pieces


def trace(path, data, pieces):
    found = []
    offset = 0
    for number, line in enumerate(data.splitlines(keepends=True), 1):
        content = line.rstrip(b'\r\n')
        if MARK.search(content):
            matches = [key for start, end, key in pieces if start <= offset and offset + len(content) <= end]
            require(matches, f'Missing credit {path}:{number} {content[:66]!r}')
            text = content.decode().strip()
            kind = 'other'
            if re.search(r'Copyright[: ]+(?:\(c\)|\d|©|Kathryn|Alexander)|© 1995', text, re.I):
                kind = 'copyright'
            elif 'Author:' in text:
                kind = 'author'
            found.append(dict(source=path, line=number, retain=matches, text=text, kind=kind))
        offset += len(line)
    return found


def publisher(path, data, inputs, verified):
    for name, key in DONORS.items():
        if path == key:
            other = (inputs / name).read_bytes()
            require(data.replace(b'\r\n', b'\n') == other.replace(b'\r\n', b'\n'), 'Different donor ' + name)
            verified[name] = dict(path=path, kitOrNoticeSha256=digest(data), publisherSha256=digest(other))


def scan(raw, owner, package, files, inputs, verified):
    require(digest(raw) == package.get('sourceProjection', package)['archiveSha256'], 'Different source archive')
    prefix = owner.replace(' v', '-') + '/'
    marks = []
    seen = set()
    with tarfile.open(fileobj=BytesIO(raw), mode='r|gz') as crate:
        for member in crate:
            if not member.isfile():
                continue
            require(member.name.startswith(prefix), 'Different crate folder')
            path = member.name.removeprefix(prefix)
            if owner == 'ring v0.17.14' and not path.startswith('src/polyfill/once_cell/'):
                continue
            require(path not in seen, 'Repeated source')
            seen.add(path)
            data = crate.extractfile(member).read()
            publisher('crates/' + member.name, data, inputs, verified)
            pieces = intervals(member.name, path, data, package, files)
            marks.extend(trace(path, data, pieces))
    return dict(archiveSha256=digest(raw), files=len(seen), markers=marks)


def review(archives, evidence, inputs):
    manifest = ROOT / f'docs/rust/candidate-{CURRENT[:8]}.sha256'
    pins = {name: sha for sha, name in (line.split() for line in manifest.read_text().splitlines())}
    with ZipFile(evidence) as z:
        prior = z.read('reports/standalone.json')
    require(digest(prior) == REPORTS['standalone'], 'Different original document report')
    original_rows = json.loads(prior)['targets']
    rows, packages, files, x64 = installed(archives, pins, 'x64', original_rows['x64'])
    peer, other, copies, arm64 = installed(archives, pins, 'arm64', original_rows['arm64'])
    require(rows == peer and packages == other and files == copies and len(packages) == 37,
            'Different owners or supporting notices')
    verified, sources = {}, {}
    for path, data in files.items():
        publisher(path, data, inputs, verified)
    wanted = {name.replace(' v', '-') + '.crate': name for name in packages}
    kit = original(archives, f'windows-x64-sources-{CURRENT}.zip', pins)
    with archive(kit) as source, source.open('windows-x64-sources.tar') as raw:
        with tarfile.open(fileobj=raw, mode='r|') as bundle:
            for item in bundle:
                filename = item.name.rsplit('/', 1)[-1]
                if filename in wanted:
                    owner = wanted[filename]
                    require(item.isfile() and owner not in sources, 'Duplicate or non-file source')
                    sources[owner] = scan(bundle.extractfile(item).read(), owner, packages[owner], files, inputs, verified)
    require(sources.keys() == packages.keys() and verified.keys() == DONORS.keys(), 'Missing evidence')
    for row in rows.values():
        disposition(row, sources)
        row['retain'] = sorted({path for owner in row['packages'] for path in packages[owner]['notices']})
    counts = Counter(m['kind'] for row in sources.values() for m in row['markers'])
    require(counts == {'copyright': 74, 'author': 2, 'other': 397}, 'Changed source markers')
    scopes = Counter(row['scope'] for row in rows.values())
    require(scopes == {'source credit': 5, 'separate material': 8, 'no separate claim found': 21},
            'Different disposition')
    return dict(revision=CURRENT, targets=dict(x64=x64, arm64=arm64), documents=rows, sources=sources,
                markerCounts=counts, scopeCounts=scopes,
                publisherCopies=verified, sourceKitSha256=digest(kit), distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('inputs', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
