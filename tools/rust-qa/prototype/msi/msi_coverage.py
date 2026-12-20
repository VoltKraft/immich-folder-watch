"""Reconcile installed notice members, executable portions and database evidence for 6860e960."""
import argparse
from collections import Counter, defaultdict
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import tarfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import original, payload
from license_review import EDITOR, NOTICES, PROJECT, UNKNOWN, WORKER, archive, checked, digest, encode, require
from notice_delta import GENERATED
from paired_rights import CURRENT
from rebuild_imports import ROOT

EVIDENCE = '29dfaa662adb3ba0436deee540d33e67710ca935a47a180e4092cb855f1a5277'
REPORTS = {
    'composite': '519dfba2ba52b9b82e6e996fa42b47bf690caa1b822c18cdea4600f5da28dfa1',
    'editor': '7b937bbff59fbcde5ec0052b91945aba4ae5b0e3743fc66d2676b8c6dfb8bc7c',
    'operator': '39f5a7d0de64fab010b6dd20d41170e45f29003cd902a9547838a440c83fd7ac',
    'origin': 'ab3c367279ce817744fe3ee6fdf1358e5d2d67423ef00fc88179726aca41e65a',
    'standalone': 'bb03d527873fa7eca6fe204b8dcada3e9b6517738128db7f443fb4bc0753caf7',
    'worker': 'b15dff71a15a83379a161be2b54bb9ac23724ab3890b5e10d0ae9186e8ed38e3',
}
LIBM = 'libm-0.2.16'
GRANT = 'crates/' + LIBM + '/LICENSE.txt'
LIBM_SHA = 'b474e03b0d92681de49e6e8432a8b2ec4b316eef21f22744059b7a60090f94a8'
GRANT_SHA = '3823dda7cf046602f4b4e77ec8e227863dc4736037cc85bb33d9f19febe16bb7'
PORT = b' Ported to generic Rust algorithm in 2025, TG. */\n'
PORT_FILES = {'src/math/fma.rs', 'src/math/generic/fma.rs', 'src/math/generic/sqrt.rs'}


def sources(kit):
    """Read the actual reduced source shipped for rebuilding, without extracting the TAR."""
    crates = []
    with archive(kit) as z, z.open('windows-x64-sources.tar') as raw, tarfile.open(fileobj=raw, mode='r|') as bundle:
        for info in bundle:
            if info.name.endswith('/' + LIBM + '.crate'):
                require(info.isfile(), 'Expected libm source')
                crates.append(bundle.extractfile(info).read())
    require(len(crates) == 1 and digest(crates[0]) == LIBM_SHA, 'Different libm source kit')
    lines = defaultdict(list)
    grants = 0
    with tarfile.open(fileobj=BytesIO(crates[0]), mode='r:gz') as crate:
        for info in crate:
            if not info.isfile():
                continue
            path = info.name.removeprefix(LIBM + '/')
            if path == 'LICENSE.txt':
                grants += 1
                require(digest(crate.extractfile(info).read()) == GRANT_SHA, 'Different libm grant')
            if path.startswith('src/') and path.endswith('.rs'):
                for n, line in enumerate(crate.extractfile(info), 1):
                    if line.startswith(b'/* origin: '):
                        lines[line].append(dict(source=path, line=n))
    require(grants == 1, 'Expected one libm license')
    return lines


def origin(raw, donors):
    require(raw in donors and donors[raw], 'Missing libm source line')
    if raw.endswith(PORT):
        require(len(donors[raw]) == 1 and donors[raw][0]['source'] in PORT_FILES, 'Unexpected port attribution')
        return dict(kind='port attribution', selection='MIT', retain=[GRANT], origins=donors[raw])
    require(re.fullmatch(rb'/\* origin: (?:FreeBSD /usr/src/lib/msun/src/|musl src/math/)[\w.]+\.c \*/\n', raw),
            'Review additional text in origin line')
    return dict(kind='source location', origins=donors[raw])


def excerpts(files, records, donors, manifest):
    package = manifest['packages']['libm v0.2.16']
    require(package['reviewedTopLevelLicense'] == 'MIT' and package['sourceProjection']['archiveSha256'] == LIBM_SHA
            and GRANT in package['notices'] and digest(files[GRANT]) == GRANT_SHA, 'Different installed libm credit')
    result = {}
    for path, row in records.items():
        require(path == 'source-notices/' + digest(files[path]) + '.txt', 'Wrong excerpt bytes')
        if row['credits']:
            require(set(row['credits']) <= files.keys(), 'Missing notice dependency')
            continue
        if row['treatment'] == 'source-path':
            require(row['packages'] == ['libm v0.2.16'] and path in package['notices'], 'Wrong source owner')
            result[path] = origin(files[path], donors)
        else:
            require(row['treatment'] == 'identifier' and files[path] in (b'    Copyright,\n', b'    "COPYRIGHT",\n'),
                    'Unaccounted excerpt without companion')
            result[path] = dict(kind='identifier', packages=row['packages'])
    require(Counter(row['kind'] for row in result.values()) ==
            {'port attribution': 3, 'source location': 44, 'identifier': 2}
            and {row['origins'][0]['source'] for row in result.values() if row['kind'] == 'port attribution'}
            == PORT_FILES, 'Different source coverage')
    return result


def partition(files, groups):
    indexes = {}
    for name, members in groups.items():
        for path in members:
            require(path in files, 'Uninstalled notice member')
            reviews = indexes.setdefault(path, [])
            require(name not in reviews, 'Duplicate within one review')
            reviews.append(name)
    require(indexes.keys() == files.keys(), 'Unaccounted notice member')
    return dict(counts=Counter(row[0] for row in indexes.values()),
                overlaps={k: v for k, v in indexes.items() if len(v) > 1},
                members={k: dict(sha256=digest(files[k]), reviews=v) for k, v in indexes.items()})


def reconcile(facts, old, target, files):
    msi = facts['msiSha256']
    hashes = {k: v['sha256'] for k, v in facts['installed'].items() if k in (EDITOR, WORKER, NOTICES)}
    require(old['paired']['files'] == hashes and old['paired']['msiSha256'] == msi
            and old['paired']['licenseConcluded'] == UNKNOWN, 'Different paired evidence')
    for role, record in target.items():
        require(record['msiSha256'] == msi, 'Different MSI for ' + role)
        if role != 'origin':
            require(record['noticesSha256'] == hashes[NOTICES], 'Different notices for ' + role)
        if role not in ('operator', 'origin'):
            require(record['licenseConcluded'] == UNKNOWN, 'Review new whole-file conclusion')
    require(target['editor']['imageSha256'] == hashes[EDITOR] and target['worker']['workerSha256'] == hashes[WORKER],
            'Different executable')
    require(all(target['operator']['images'][name]['sha256'] == hashes[name] for name in (EDITOR, WORKER)),
            'Different operator image')
    require(target['origin']['stringsSha256'] == old['strings']['retainedSha256']
            and target['origin']['groups'].keys() == old['strings']['retainedUses'].keys(), 'Different MSI strings')
    for name, records in [('standalone', target['standalone']), ('composite', target['composite']),
                          ('apache', old['apache-rights'])]:
        require(all(digest(files[k]) == v['sha256'] for k, v in records['documents'].items()),
                'Changed document in ' + name)
    return hashes


def review(archives, evidence, reports):
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    with archive(checked(evidence, EVIDENCE)) as z:
        old = {k: json.loads(z.read('reports/' + k + '.json')) for k in
               ['paired', 'composition', 'strings', 'delta', 'archive-rights', 'apache-rights']}
    proofs = {k: json.loads(checked(reports / (k + '.json'), v)) for k, v in REPORTS.items()}
    require(all(v['revision'] == CURRENT and v['distributionApproved'] is False
                and set(v['targets']) == {'x64', 'arm64'} for v in [*proofs.values(), *old.values()]),
            'Different revision or report scope')
    require(proofs['operator']['operatorEntitlementsVerified'] is False
            and proofs['operator']['installedDisplayVerified'] is False, 'Different operator status')
    donors = sources(original(archives, f'windows-x64-sources-{CURRENT}.zip', pins))
    targets = {}
    for arch in ('x64', 'arm64'):
        portable, facts = payload(archives, CURRENT, pins, arch)
        with archive(portable) as package:
            raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
        require(digest(raw) == facts['installed'][NOTICES]['sha256'], 'Different installed archive')
        with archive(raw) as z:
            files = {path: z.read(path) for path in z.namelist()}
            require(len(z.namelist()) == len(files), 'Duplicate member')
        previous = {k: v['targets'][arch] for k, v in old.items()}
        target = {k: v['targets'][arch] for k, v in proofs.items()}
        hashes = reconcile(facts, previous, target, files)
        doc = previous['composition']
        records = previous['delta']['excerpts']
        special = excerpts(files, records, donors, json.loads(files['manifest.json']))
        coverage = partition(files, dict(generated=sorted(GENERATED), source=records,
                                         mixed=old['archive-rights']['documents'],
                                         composite=target['composite']['documents'],
                                         standalone=target['standalone']['documents'],
                                         apache=previous['apache-rights']['documents'],
                                         runtime=doc['repositoryDocuments']['Rust credits'],
                                         selected=doc['selectedMembers']))
        targets[arch] = dict(msiSha256=facts['msiSha256'], files=hashes, noticeCoverage=coverage,
                             excerptReview=special, licenseDeclared=PROJECT, licenseConcluded=UNKNOWN,
                             fileConclusions=dict.fromkeys(hashes, UNKNOWN))
    require(targets['x64']['excerptReview'] == targets['arm64']['excerptReview'], 'Different origin decisions')
    return dict(revision=CURRENT, evidenceSha256=EVIDENCE, reports=REPORTS, targets=targets,
                operatorEntitlementsVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archives', 'evidence', 'reports'):
        parser.add_argument(name, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
