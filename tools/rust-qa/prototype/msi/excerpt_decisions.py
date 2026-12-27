"""Audit the remaining source credits in the two 6860e960 notice archives, offline."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import tarfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import AUDIT, NOTICES, PROJECT, ROOT, UNKNOWN, archive, checked, digest, encode, original, payload, require
from msi_snippets import CURRENT, stored_offset
from notice_arrangement import rebuild

EVIDENCE = '188ec22f4407774f275aac595a68565994b95e525e39a8361e72118d4912860d'
GOOGLE = 'crypto/poly1305/poly1305_arm.c'
RING = 'ring v0.17.14'
SOURCES = {
    'IJG': ('image v0.25.10', 'src/codecs/jpeg/transform.rs'),
    'neon2-credit': (RING, 'crypto/poly1305/poly1305_arm_asm.S'),
    'Noto-credit': ('read-fonts v0.41.0', 'src/ps/cff/v1.rs'),
    'pxfm-credits': ('pxfm v0.1.30', 'README.md'),
}
W3C = {'winit v0.30.13': ('src/keyboard.rs', '2021', 'winit'),
       'cursor-icon v1.2.0': ('src/lib.rs', '2023', 'cursor-icon')}
MATH = 'AGPL-3.0-only AND BSD-3-Clause AND Zlib AND SunPro AND MIT AND BSD-2-Clause AND BSL-1.0 AND (Apache-2.0 WITH LLVM-exception) AND NCSA'
CHOICES = {
    'IJG': ('MIT AND IJG', 'MIT for the image introduction. IJG for the quoted terms. Keep the 9a README, '
            'changes and acknowledgement. Retain the responsibility and publicity conditions.'),
    'neon2-credit': ('ISC', 'Same two lines as the ISC-licensed Google C comment with different comment markers. '
                     'Retain the 2014 Google header and both donor names. No assembly license inferred.'),
    'Noto-credit': ('MIT', 'Fontations test syntax with a factual SID 393 copyright credit. Preserve it exactly. '
                    'No font program or glyphs in this assertion. Retain the separate OFL notice.'),
    'pxfm-credits': (MATH, 'Project introduction and eight credit sections. Keep all inherited texts including '
                    'libm, both CORE-MATH variants, LLVM exceptions and legacy NCSA. See pxfmSections.'),
    'W3C': ('W3C-20150513', 'Original accompanying short and full notice pair. Retain the source credit, changes '
            'and complete notice in a user-viewable location. No independent template license inferred.'),
}
SECTIONS = {1: PROJECT, 15: 'BSD-3-Clause', 63: 'Zlib', 94: 'SunPro', 111: 'MIT AND BSD-2-Clause AND SunPro',
            419: 'BSL-1.0', 454: 'MIT', 645: '(Apache-2.0 WITH LLVM-exception) AND NCSA'}


def sources(kit):
    """Read only the eight named files in seven crates, including both source projections."""
    wanted = {k: [p] for k, p in SOURCES.values()}
    wanted[RING].append(GOOGLE)
    wanted['futures-channel v0.3.34'] = ['src/mpsc/queue.rs']
    wanted.update({k: [p] for k, (p, _, _) in W3C.items()})
    paths = {k.replace(' v', '-') + '.crate': k for k in wanted}
    sources = {}
    with archive(kit) as z, z.open('windows-x64-sources.tar') as raw, tarfile.open(fileobj=raw, mode='r|') as bundle:
        for entry in bundle:
            name = Path(entry.name).name
            if name not in paths:
                continue
            key = paths[name]
            require(entry.isfile() and key not in sources, 'Duplicate or non-file source')
            data = bundle.extractfile(entry).read()
            with tarfile.open(fileobj=BytesIO(data), mode='r:gz') as crate:
                members = {}
                for info in crate:
                    path = info.name.removeprefix(name[:-6] + '/')
                    if path in wanted[key]:
                        require(info.isfile() and path not in members, 'Duplicate or non-file crate member')
                        members[path] = crate.extractfile(info).read()
            require(set(members) == set(wanted[key]), 'Missing source')
            sources[key] = (digest(data), members)
    require(sources.keys() == wanted.keys(), 'Incomplete source kit')
    return sources


def verify_source(files, manifest, sources, name, key, path):
    record = manifest['packages'][key]
    sha, members = sources[key]
    source = members[path]
    info = record['sourceAttributions'][path]
    rows = [r for r in info['ranges'] if r['sha256'] == digest(files[name])]
    require(name in record['notices'] and sha == record.get('sourceProjection', record)['archiveSha256']
            and digest(source) == info['sha256'] and len(rows) == 1, 'Unverified source origin')
    pos = rows[0]['start']
    require(pos >= 0 and source[pos:pos+rows[0]['bytes']] == files[name], 'Changed source range')
    return dict(package=key, archiveSha256=sha, source=path, sourceSha256=info['sha256'], start=pos)


def ijg(data, credit):
    lines = credit.splitlines(keepends=True)
    require(digest(b''.join(lines[160:541])) == 'c791da525733040e622ed257c7b096b8f5191b332604ead0c6bc2b54cbd8e0d1'
            and b'independent jpeg group' in lines[149].lower(), 'Changed README or credit')
    start = data.index(b'In plain English:')
    require(data.endswith(b'*/\n') and data[start:-3].split() == b''.join(lines[261:306]).split(),
            'Changed IJG terms')


def neon(asm, c, header):
    require(header.startswith(b'/* Copyright (c) 2014, Google Inc.')
            and b'Permission to use, copy, modify, and/or distribute' in header
            and len(asm.splitlines()) == 2 and all(line.startswith(b'# ') for line in asm.splitlines())
            and b''.join(b'//' + line[1:] for line in asm.splitlines(True)) == c, 'Different Google comment')


def appendix(data, files, records):
    credit = files[AUDIT + 'pxfm-credits.txt']
    prefix = b'## Attribution added by Immich Folder Watch on 2026-12-19\n\n```text\n'
    require(data == prefix + credit + b'```\n' and credit[7342:21430] == files['crates/libm-0.2.16/LICENSE.txt']
            and credit[31057:] == files[AUDIT + 'llvm-23.1.8-clang-LICENSE.TXT'], 'Different pxfm texts')
    lines = credit.splitlines(True)
    pos = len(prefix)
    sections = []
    for row in records:
        block = b''.join(lines[row['first']-1:row['last']])
        require(digest(block) == row['sha256'] and data[pos:pos+len(block)] == block, 'Changed section')
        sections.append(dict(first=row['first'], last=row['last'], start=pos, length=len(block),
                             sha256=digest(block), terms=SECTIONS[row['first']]))
        pos += len(block)
    require(pos == len(data)-4 and [r['first'] for r in sections] == list(SECTIONS), 'Incomplete appendix')
    return sections


def w3c(short, full, year, project, credit):
    def fold(text):
        return ' '.join(text.replace('•', ' ').replace(' - ', ' ').replace('(c) [YEAR]', '© [YEAR]').split())

    def render(data):
        return ' '.join(s.removeprefix('//').strip() for s in data.decode().splitlines())

    original = fold('\n'.join(credit.decode().splitlines()[747:762]))
    supplied = fold(render(full)).split('--------- END OF W3C')[0]
    note = fold(render(short)).split('--------- END OF W3C')[0]
    require(supplied[supplied.index('License By'):].strip() == original
            and 'location viewable to users' in original and 'winit: https://github.com/rust-windowing/' + project in note
            and 'Copyright © ' + year + ' World Wide Web Consortium' in note, 'Different W3C pair')
    return note[note.index('Copyright © '):].replace(year, '[YEAR]', 1)


def unpack(raw):
    with archive(raw) as z:
        files = {path: z.read(path) for path in z.namelist()}
        require(len(files) == len(z.namelist()) and rebuild(files) == raw, 'Different archive layout')
        offsets = {k: stored_offset(raw, z.getinfo(k), data) for k, data in files.items()}
    manifest = json.loads(files['manifest.json'])
    require(all(digest(files[k]) == v for k, v in manifest['notices'].items()), 'Invalid manifest')
    return files, offsets, manifest


def compare_successor(raw, original_files, decisions):
    """Only transfer offsets for byte-identical notices and unchanged package inputs."""
    files, offsets, manifest = unpack(raw)
    revision = manifest['revision']
    require(re.fullmatch('[a-f0-9]{40}', revision) and revision != CURRENT, 'Expected successor revision')
    generated = {'NOTICE.txt', 'manifest.json', 'portable.spdx.json'}
    require(files.keys() == original_files.keys() and all(files[k] == original_files[k] for k in files.keys()-generated),
            'Changed source or companion inventory')
    old = json.loads(original_files['manifest.json'])
    for row in decisions:
        key = row['origin']['package']
        require(manifest['packages'][key] == old['packages'][key], 'Changed source attribution')
    return dict(revision=revision, noticesSha256=digest(raw), excludedFromComparison=sorted(generated),
                offsets={r['name']: offsets[r['name']] for r in decisions})


def assess(raw, sources, prior, document, records):
    files, offsets, manifest = unpack(raw)
    require(manifest['revision'] == CURRENT and digest(raw) == prior['noticesSha256'], 'Different original')
    host, = [f['SPDXID'] for f in document['files'] if f['fileName'].endswith('/' + NOTICES)]
    snippets = [s for s in document['snippets'] if s['snippetFromFile'] == host]
    terms = {term for s in snippets if s['licenseConcluded'] != UNKNOWN for term in s['licenseConcluded'].split(' AND ')}
    pending = {r['treatment']: (k, r) for k, r in prior['withoutSnippet'].items() if r['status'] == UNKNOWN}
    require(pending.keys() == SOURCES.keys(), 'Changed pending inventory')
    excerpts, pairs = [], []

    def decide(name, kind, key, path):
        data = files[name]
        require(name == 'source-notices/' + digest(data) + '.txt', 'Wrong source name')
        grant, comment = CHOICES[kind]
        terms.update(t.strip('()') for t in grant.split(' AND '))
        return dict(name=name, offset=offsets[name], length=len(data), sha256=digest(data),
                    origin=verify_source(files, manifest, sources, name, key, path),
                    licenseConcluded=grant, licenseComments=comment)

    for kind, (key, path) in SOURCES.items():
        name, row = pending[kind]
        require(row['offset'] == offsets[name] and row['length'] == len(files[name]) and row['packages'] == [key]
                and all(files.get(k) for k in row['credits']), 'Different pending excerpt')
        excerpts.append(decide(name, kind, key, path))
    def data(kind):
        return files[pending[kind][0]]

    ijg(data('IJG'), files[AUDIT + 'data-followup.md'])
    c = manifest['packages'][RING]['sourceAttributions'][GOOGLE]['ranges']
    header, comment = ['source-notices/' + r['sha256'] + '.txt' for r in c]
    for name in (header, comment):
        verify_source(files, manifest, sources, name, RING, GOOGLE)
        require(any(s['name'] == name and s['licenseConcluded'] == 'ISC' for s in snippets), 'Unknown C terms')
    neon(data('neon2-credit'), files[comment], files[header])
    key, path = SOURCES['Noto-credit']
    require(b'cff.string(Sid::new(393)).unwrap(),\n' + data('Noto-credit') in sources[key][1][path]
            and b'NotoSerifDisplay-Regular' in sources[key][1][path], 'Changed test context')
    sections = appendix(data('pxfm-credits'), files, records)
    normalized = set()
    for key, (path, year, project) in W3C.items():
        rows = [s['name'] for s in snippets if s['licenseConcluded'] == UNKNOWN
                and s.get('licenseInfoInSnippets') == ['W3C-20150513'] and s['name'] in manifest['packages'][key]['notices']]
        require(len(rows) == 2, 'Expected one W3C pair')
        short, full = sorted(rows, key=lambda x: len(files[x]))
        normalized.add(w3c(files[short], files[full], year, project, files[AUDIT + 'portable-source-credits.md']))
        pairs.extend(decide(name, 'W3C', key, path) for name in (short, full))
    require(len(normalized) == 1, 'Unequal W3C short notices')
    total = sum(k.startswith('source-notices/') for k in files)
    covered = {s['name'] for s in snippets if s['name'].startswith('source-notices/')}
    require(total == prior['excerpts'] and len(covered) + len(prior['withoutSnippet']) == total
            and len(prior['withoutSnippet']) == 50, 'Different excerpt coverage')
    return dict(msiSha256=prior['msiSha256'], noticesSha256=digest(raw), excerpts=excerpts, w3c=pairs,
                pxfmSections=sections, concludedSourceMembers=total-46, factualLabels=46,
                scopedTerms=sorted(terms), licenseConcluded=UNKNOWN)


# Include the original scoped permissions. Code mentioned in indexes and
# unselected options are outside this conclusion for accompanying copies.
EXTRACT = {
    'W3C-2023': ('data-supplement.md', 342, 360),
    'Pomax': ('data-resolution.md', 374, 376),
    'WHATWG-HTML-2009': ('dictionary-followup.md', 70, 73),
    'Fossil-BSD2': ('native-followup.md', 135, 165),
    'XCB-Protocol': ('data-followup.md', 546, 1110),
    'Private-Octopus': ('portable-source-credits.md', 425, 444),
    'MinGW-w64-Marshall': ('mingw-w64-credits.txt', 104, 113),
    'MinGW-w64-pseudo-reloc': ('mingw-w64-credits.txt', 32, 47),
}
QUEUE = {
    '9e752188d388918985f0d152d553c7d237d858a9dc2e51b97cb1b20e6c15ec7a':
        ('BSD-2-Clause-Views', 'Keep the final views disclaimer naming Dmitry Vyukov.'),
    'aadff3df64fdf2138232c7e39d84087b31881128f5ed9dfba62545edf9dde192':
        ('MIT', 'futures-channel note on modifying the standard library source. Preserve separate Vyukov terms.'),
}


def supporting(files, offsets, manifest, sources, document, target):
    refs = {r['licenseId']: r for r in document['hasExtractedLicensingInfos']}
    for suffix, (path, first, last) in EXTRACT.items():
        raw = files[AUDIT + path].splitlines(True)
        text = b''.join(raw[first-1:last]).decode()
        ident = 'LicenseRef-' + suffix
        entry = dict(licenseId=ident, extractedText=text)
        if suffix.endswith('Marshall'):
            entry.update(name='Keith Marshall formatting routines', extractedText=text.removeprefix(' * ').rstrip())
        if suffix.endswith('pseudo-reloc'):
            entry.update(name='MinGW-w64 pseudo-relocation public domain permission', extractedText=text.rstrip())
        refs[ident] = entry
    granit, = json.loads(files['portable.spdx.json'])['hasExtractedLicensingInfos']
    require(granit['extractedText'].encode() == files['crates/granit-parser-2.2.0/LICENSE']
            and granit['licenseId'].endswith(digest(granit['extractedText'].encode())), 'Changed Granit terms')
    refs[granit['licenseId']] = granit
    corrections = []
    for sha, (grant, reason) in QUEUE.items():
        name = 'source-notices/' + sha + '.txt'
        old, = [s for s in document['snippets'] if s['name'] == name]
        require(old['licenseConcluded'] == 'BSD-2-Clause' and digest(files[name]) == sha, 'Different queue credit')
        origin = verify_source(files, manifest, sources, name, 'futures-channel v0.3.34', 'src/mpsc/queue.rs')
        corrections.append(dict(name=name, origin=origin, offset=offsets[name], length=len(files[name]),
                                sha256=sha, licenseConcluded=grant, licenseComments=reason))
    terms = set(target['scopedTerms']) | set(refs) | {
        'BSD-2-Clause-Views', '0BSD', 'ZPL-2.1', 'OFL-1.1', 'ICU', 'libpng-2.0', 'SMLNJ', 'Unlicense'}
    require({t for t in terms if t.startswith('LicenseRef-')} == refs.keys(), 'Missing licensing text')
    expression = ' AND '.join('(' + t + ')' if ' WITH ' in t else t for t in sorted(terms))
    return dict(msiSha256=target['msiSha256'], noticesSha256=target['noticesSha256'],
                corrections=corrections, hasExtractedLicensingInfos=[refs[k] for k in sorted(refs)],
                licenseConcluded=expression,
                licenseComments='Applies to the intact notice collection accompanying the works. Terms apply to '
                'their respective portions. Retain all original notices, change records, unselected offers, '
                'patent and name restrictions. No independent template adaptation or cited code is inferred. '
                'See msi-excerpt-decisions.md for the assignment of grants.')


def review(transfer, successor=None, support=None):
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    qa = transfer / 'IFW-6860e960-private-qa.zip'
    kit = sources(original(qa, 'windows-x64-sources-' + CURRENT + '.zip', pins))
    targets = {}
    with archive(checked(transfer / 'IFW-6860e960-msi-obligations.zip', EVIDENCE)) as z:
        scope = json.loads(z.read('reports/scope.json'))
        records = json.loads(z.read('reports/notice.json'))['documents'][AUDIT + 'pxfm-credits.txt']['parts']
        require(scope['revision'] == CURRENT and scope['distributionApproved'] is False, 'Different prior scope')
        for arch in ('x64', 'arm64'):
            portable, inventory = payload(qa, CURRENT, pins, arch)
            prior = scope['targets'][arch]
            require(prior['msiSha256'] == inventory['msiSha256'], 'Changed installer')
            with archive(portable) as package:
                raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
            document = json.loads(z.read('spdx/' + arch + '.spdx.json'))
            targets[arch] = target = assess(raw, kit, prior, document, records)
            if support is not None:
                support[arch] = supporting(*unpack(raw), kit, document, target)
            if successor:
                target['successor'] = compare_successor((successor / (arch + '.zip')).read_bytes(),
                                                        unpack(raw)[0], target['excerpts'] + target['w3c'])
    if successor:
        require(len({t['successor']['revision'] for t in targets.values()}) == 1, 'Mixed successors')
    return dict(revision=CURRENT, priorSha256=EVIDENCE, targets=targets, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transfer', type=Path)
    parser.add_argument('--successor', type=Path)
    parser.add_argument('--supporting', type=Path)
    args = parser.parse_args()
    supplement = {}
    report = review(args.transfer, args.successor, supplement)
    if args.supporting:
        args.supporting.write_bytes(encode(dict(revision=CURRENT, targets=supplement, distributionApproved=False)))
    sys.stdout.buffer.write(encode(report))
