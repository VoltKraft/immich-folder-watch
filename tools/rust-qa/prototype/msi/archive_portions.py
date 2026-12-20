"""Audit the candidate's actual notice excerpts, donor texts and XCB obligations without altering SPDX."""
import argparse
import io
import json
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from license_review import NOTICES, UNKNOWN, archive, checked, digest, encode, require
from notice_documents import AUDIT
from rebuild_imports import ROOT

REVISION = '35097ab0763ca096a4f72f31693caed26507bf6c'
DELTA = 'df252638b1fc1f05179a087dd73f125fb6c61eb0c53b7b920e168549b24622b4'
COMPOSITION = '7095d534439417244b7f87a8e464464b4e7a08f59f4d86ddc6331457cd17b34c'
DONORS = {
    'xcb.tar.xz': '2c1bacd2110f4799f74de6ebb714b94cf6f80fb112316b1219480fd22562148c',
    'COPYING': 'b6385a40be0fd6ff0ccf26a41c7aecf4eb7cc6f05c91b44552f06020450b1def',
    'doc-comment.crate': 'fea41bba32d969b513997752735605054bc0dfa92b4c56bf1189f2e174be7a10',
}
DATA = 'data-followup.md'
KURBO = 'kurbo v0.13.1'
KURBO_GRANT = 'crates/kurbo-0.13.1/LICENSE-MIT'


def source_range(data, item, excerpt):
    """Check length as well as equality because a Python slice can end past EOF."""
    start, size = item['start'], item['bytes']
    require(start >= 0 and size == len(excerpt) and data[start:start+size] == excerpt
            and digest(excerpt) == item['sha256'], 'Different source passage')
    return dict(start=start, bytes=size)


def vector_paragraph(excerpt, original):
    """Only restore the final line's two rustdoc links, retaining the line endings."""
    lines = excerpt.splitlines(keepends=True)
    require(len(lines) == 5, 'Different vector credit')
    restored = lines[4].replace(b' point ', b' [`Point`] ').replace(b' size.', b' [`Size`].')
    donor = b''.join(lines[2:4]) + restored
    require(donor == original[375:582] and len(donor) == 207, 'Different vector paragraph')
    return dict(paragraphSha256=digest(donor), offset=375, bytes=len(donor))


def owner_sources(raw, package, info, files, records):
    """Match every associated range to the kit's regular or projected crate."""
    expected = info.get('sourceProjection', info)['archiveSha256']
    require(digest(raw) == expected, 'Different kit archive for ' + package)
    hits = {}
    result = dict(archiveSha256=expected, excerpts=hits)
    with tarfile.open(fileobj=io.BytesIO(raw)) as crate:
        for path, meta in sorted(info['sourceAttributions'].items()):
            relevant = [(x, 'source-notices/' + x['sha256'] + '.txt') for x in meta['ranges']]
            relevant = [(x, k) for x, k in relevant if k in records]
            if not relevant:
                continue
            data = crate.extractfile(package.replace(' v', '-') + '/' + path).read()
            require(digest(data) == meta['sha256'], 'Different source for ' + path)
            if package == KURBO and path == 'src/vec2.rs':
                vector, = [k for k in records if k.startswith('source-notices/1f2348b2')]
                result['paragraph'] = vector_paragraph(files[vector], data)
            for item, key in relevant:
                require(package in records[key]['packages'] and key in info['notices'], 'Unlisted owner')
                hits.setdefault(key, []).append(dict(source=path, **source_range(data, item, files[key])))
    return result


def kit_sources(original, packages, files, records):
    """Read the common sources once. Both architectures must independently name the same ranges."""
    owners = {p.replace(' v', '-') + '.crate': p for row in records.values() for p in row['packages']}
    result = {}
    with original('windows-x64-sources') as kit, kit.open('windows-x64-sources.tar') as data, \
            tarfile.open(fileobj=data, mode='r|') as inputs:
        for member in inputs:
            name = member.name.rsplit('/', 1)[-1]
            if name not in owners:
                continue
            package = owners[name]
            require(member.isfile() and package not in result, 'Duplicate or non-file source')
            result[package] = owner_sources(inputs.extractfile(member).read(), package, packages[package], files, records)
    for key, row in records.items():
        for package in row['packages']:
            require(package in result and key in result[package]['excerpts'], 'Missing source for ' + key)
    return result


def normalized(data):
    return b' '.join(data.split())


def owner_grants(files, packages, row, reference):
    """An unrelated grant in a combined credit file cannot substitute for the owner's own text."""
    result = {}
    for package in row['packages']:
        info = packages[package]
        matches = [path for path in row['credits'] if path in info['notices']
                   and (path.startswith('crates/') or path.endswith(('MIT', 'google-brotli-LICENSE')))
                   and reference in normalized(files[path])]
        require('MIT' in info['reviewedTopLevelLicense'].split() and matches, 'Missing owner permission for ' + package)
        result[package] = matches
    return result


def direct_choice(text):
    """Recognize only explicit MIT options in this pinned set of source headers."""
    for line in text.splitlines():
        if b'SPDX-License-Identifier:' in line:
            terms = line.split(b'SPDX-License-Identifier:', 1)[1].removesuffix(b'*/').strip()
            return b'MIT' in terms.split(b' OR ')
    return (b'Copyright' in text and b'Licensed under the Apache' in text and b'or the MIT license' in text
            or b'Copyright 2013 Google Inc.' in text and b'Distributed under MIT license.' in text)


def donors(files, packages, records, sources, license_text):
    """Compare Kurbo's vector paragraph and doc-comment's credited lines within the supplied sources."""
    def entry(prefix):
        key, = [k for k in records if k.startswith('source-notices/' + prefix)]
        return key

    vector, credit, header = map(entry, ('1f2348b2', '5a6c068f', '6e8caa37'))
    access = sources['accesskit v0.25.2']['excerpts']
    require(access[vector] == [dict(source='src/geometry.rs', start=18970, bytes=279)]
            and access[credit] == [dict(source='src/geometry.rs', start=222, bytes=219)]
            and KURBO_GRANT in packages[KURBO]['notices'], 'Different Kurbo credit')
    vec = 'src/vec2.rs'
    require(any(hit['source'] == vec and hit['start'] == 0 for hit in sources[KURBO]['excerpts'][header]),
            'Different vector header')
    image = entry('ced9c843')
    lines = files[image].splitlines(keepends=True)[-3:]
    require(b''.join(line.removeprefix(b'//').removeprefix(b' ') for line in lines)
            == b''.join(license_text.splitlines(keepends=True)[:3])
            and AUDIT + DATA in records[image]['credits'], 'Different documentation macro credit')
    return {vector: dict(source=vec, header=header, credit=credit, grant=KURBO_GRANT,
                         **sources[KURBO]['paragraph']),
            image: dict(source='doc-comment-0.3.3/LICENSE', grant=AUDIT + DATA, first=93, last=113,
                        sha256=digest(license_text))}


def composite_terms(lines):
    """Three separate grants occur in composite.xml, including one explicit disclaimer condition."""
    result = []
    for first, last, clause in ((622, 644, b'authorization from the authors'),
                                (646, 665, b'including the next paragraph'),
                                (667, 685, b'name of Keith Packard not be used')):
        data = b''.join(lines[first-1:last])
        require(clause in normalized(data), 'Different composite grant')
        result.append(dict(first=first, last=last, sha256=digest(data)))
    return result


def xcb(lines, parts, upstream, xrm):
    """Compare the original X.Org file set and the separate utility notice including advertising restrictions."""
    result = {}
    for item in parts:
        if item['subject'] != 'XCB notices':
            continue
        start = item['first']
        section = b''.join(lines[start-1:item['last']])
        title = next(x for x in reversed(lines[:start-1]) if x.startswith(b'#### ')).decode()
        names = re.findall(r'[a-z0-9_]+\.xml', title)
        if start == 558:
            names = ['COPYING']
        if start == 1087:
            require(section == xrm, 'Different XRM notice')
            names = ['xcb-util-xrm/COPYING']
        require(names and item['sha256'] == digest(section), 'Different protocol heading or quotation')
        common = b'COPYING' in section
        if not common:
            require(b'advertising' in section, 'Missing promotion restriction')
        for name in names:
            require(name not in result and (name == 'xcb-util-xrm/COPYING' or
                    name in upstream and section in upstream[name]), 'Different XCB file ' + name)
            result[name] = dict(first=start, last=item['last'], sha256=item['sha256'],
                                grantFirst=558 if common else start)
    require(result.keys() == upstream.keys() | {'xcb-util-xrm/COPYING'} and len(result) == 34,
            'Incomplete XCB source coverage')
    return result


def mixed(files, documents, reference, inputs):
    """Check complete MIT wording separately from references and XCB or ICU variants."""
    matches = {}
    for name, doc in documents.items():
        raw = files[AUDIT + name]
        require(doc['sha256'] == digest(raw), 'Different collection ' + name)
        lines = raw.splitlines(keepends=True)
        for part in doc['parts']:
            block = b''.join(lines[part['first']-1:part['last']])
            require(digest(block) == part['sha256'], 'Different quotation')
            count = normalized(block).count(reference)
            if count:
                matches.setdefault(name, []).append(dict(**part, occurrences=count))
    lines = files[AUDIT + DATA].splitlines(keepends=True)
    with tarfile.open(fileobj=io.BytesIO(inputs['doc-comment.crate'])) as crate:
        license_text = crate.extractfile('doc-comment-0.3.3/LICENSE').read()
    require(license_text == b''.join(lines[92:113]), 'Different macro donor terms')
    with tarfile.open(fileobj=io.BytesIO(inputs['xcb.tar.xz'])) as kit:
        protocol = {Path(p.name).name: kit.extractfile(p).read() for p in kit
                    if p.name.endswith('.xml') or p.name == 'xcb-proto-1.17.0/COPYING'}
    return dict(mitBodies=matches, compositeXml=composite_terms(lines),
                xcb=xcb(lines, documents[DATA]['parts'], protocol, inputs['COPYING'])), license_text


def review(artifacts, reports, inputs):
    """Bind the supplemental findings to the two unmodified companion and payload records."""
    delta = json.loads(checked(reports / 'delta.json', DELTA))
    composition = json.loads(checked(reports / 'composition.json', COMPOSITION))
    pins = (ROOT / 'docs/rust/candidate-35097ab0.sha256').read_text().splitlines()
    extra = {name: checked(inputs / name, sha) for name, sha in DONORS.items()}

    def original(stem):
        name = stem + '-' + REVISION + '.zip'
        if artifacts.is_dir():
            data = (artifacts / name).read_bytes()
        else:
            with ZipFile(artifacts) as transfer:
                data = transfer.read('archives/' + name)
        require(digest(data) + '  ' + name in pins, 'Different original ' + name)
        return archive(data)

    targets = {}
    evidence = None
    for arch in ('x64', 'arm64'):
        profile = delta['targets'][arch]
        earlier = composition['targets'][arch]
        prefix = 'immich-folder-watch-windows-' + arch
        with original('windows-payload-' + arch) as payload, archive(payload.read(prefix + '.zip')) as package:
            raw = package.read(prefix + '/' + NOTICES)
        suffix = 'arm64-experimental' if arch == 'arm64' else arch
        with original('private-rust-msi-' + suffix) as installer, archive(installer.read('companion.zip')) as companion:
            inventory = json.loads(companion.read('inventory.json'))
            msi = digest(installer.read('prototype.msi'))
        require(inventory['revision'] == REVISION and inventory['msiSha256'] == msi == earlier['msiSha256']
                and digest(raw) == inventory['installed'][NOTICES]['sha256'] == profile['noticesSha256'],
                'Different installer or notice ZIP')
        with archive(raw) as notices:
            files = {path: notices.read(path) for path in notices.namelist()}
        packages = json.loads(files['manifest.json'])['packages']
        records = {k: v for k, v in profile['excerpts'].items() if v['treatment'] == 'MIT-primary'}
        reference = normalized(files['crates/adler2-2.0.1/LICENSE-MIT']).removesuffix(b'.')
        require(digest(reference) == '380f9badaaa56339a1535576610a246c4114e85f44df6c172c36131b07e26ee9',
                'Different MIT body')
        groups, license_text = mixed(files, profile['documents']['collections']['documents'], reference, extra)
        primary, decisions = {}, {}
        for path, row in records.items():
            text = files[path]
            require('source-notices/' + digest(text) + '.txt' == path, 'Different content-addressed excerpt')
            if path in earlier['donorExcerpts']:
                continue
            primary[path] = owner_grants(files, packages, row, reference)
            if direct_choice(text):
                decisions[path] = 'MIT'
        selected = {p: packages[p] for row in records.values() for p in row['packages']}
        if evidence is None:
            sources = kit_sources(original, packages, files, records)
            evidence = selected, records
        else:
            require((selected, records) == evidence, 'Different ARM64 excerpt origins')
        extra_donors = donors(files, packages, records, sources, license_text)
        decisions.update(dict.fromkeys(extra_donors, 'MIT'))
        require(len(primary) == 183 and len(decisions) == 43, 'Different selection')
        targets[arch] = dict(msiSha256=msi, noticesSha256=digest(raw), ownerGrants=primary,
                             selectedExcerpts=decisions, additionalDonors=extra_donors,
                             otherPrimaryExcerpts=sorted(primary.keys() - decisions.keys()),
                             licenseConcluded=UNKNOWN, **groups)
    return dict(revision=REVISION, targets=targets, sources=sources, delta=DELTA, composition=COMPOSITION,
                donorInputs=DONORS, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('artifacts', 'reports', 'inputs'):
        parser.add_argument(argument, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
