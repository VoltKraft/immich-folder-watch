"""Private SPDX conclusions for the intact paired installers and accompanying notices."""
import argparse
from bisect import bisect_right
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from archive_rights import original, payload
from excerpt_decisions import unpack
from installer_terms import INSTALLED, GUARD_STREAM, NAMED_REVISION as SUCCESSOR, partition, checksum
from license_review import (EDITOR, NOTICES, STARTER, WORKER, PROJECT, UNKNOWN, archive, checked,
                            digest, encode, receipt, require)
from msi_obligations import link_program
from msi_snippets import snippet, verify_ranges
from paired_rights import CURRENT
from rebuild_imports import ROOT
from worker_literals import EVIDENCE

PRIOR = '188ec22f4407774f275aac595a68565994b95e525e39a8361e72118d4912860d'
REPORTS = dict(editor='bb512b44eda7cd6433e09d4a69c3dde8f5ee04992e5730d644eb3443176af1ee',
               worker='080d252f06311d7c82e5c1718ad89df2b3a08dae06d94062be3ac8887311f46c',
               excerpts='252300b0939195e376d87e930c349008fbcdcded01ef990c63028f36a8f0b91b',
               supporting='4ee5327b74631bdecd8d528d589cddb7cfd4ca4d115eefa7c8ace8eaeb24d821')
HOSTS = {EDITOR: 'editor', WORKER: 'worker', NOTICES: 'supporting'}


def inputs(transfer, revision, arch, *, names=HOSTS):
    pins = ROOT / 'docs/rust' / ('candidate-' + revision[:8] + '.sha256')
    hashes = {k: v for v, k in (s.split() for s in pins.read_text().splitlines())}
    path = transfer / ('IFW-' + revision[:8] + '-private-qa.zip')
    portable, facts = payload(path, revision, hashes, arch)
    with archive(portable) as z:
        data = {n: z.read(f'immich-folder-watch-windows-{arch}/' + n) for n in names}
    label = arch if arch == 'x64' else 'arm64-experimental'
    with archive(original(path, f'private-rust-msi-{label}-{revision}.zip', hashes)) as product:
        with archive(product.read('companion.zip')) as companion:
            raw = companion.read('installer.spdx.json')
    return facts, data, raw


def references(document, additions):
    by_id = {}
    for ref in document['hasExtractedLicensingInfos'] + additions:
        previous = by_id.setdefault(ref['licenseId'], ref)
        require(ref['extractedText'] and previous['extractedText'] == ref['extractedText'],
                'Conflicting local grant')
    document['hasExtractedLicensingInfos'] = [by_id[k] for k in sorted(by_id)]
    return set(by_id)


def excerpts(document, host, raw, targets):
    records = document['snippets']
    by_name = {s['name']: s for s in records if s['snippetFromFile'] == host}
    additional = targets['excerpts']['excerpts']
    updates = targets['excerpts']['w3c'] + targets['supporting']['corrections']
    require(len(additional) == 4 and len(updates) == 6, 'Incomplete excerpt decisions')
    for item in additional + updates:
        name = item['name']
        row = snippet(host, raw, name, item['offset'], item['length'], item['sha256'],
                      item['licenseConcluded'], item['licenseComments'])
        if item in additional:
            require(name not in by_name, 'Excerpt already present')
            records.append(row)
        else:
            old = by_name[name]
            require(old['ranges'] == row['ranges'] and old['comment'] == row['comment'], 'Different old excerpt')
            old.update(licenseConcluded=row['licenseConcluded'], licenseComments=row['licenseComments'])
    verify_ranges(records)


def conclude(document, rows, targets):
    package, = document['packages']
    require(package['licenseDeclared'] == PROJECT and package['licenseConcluded'] == UNKNOWN,
            'Unexpected declaration or prior conclusion')
    grants = []
    for name, key in HOSTS.items():
        report = targets[key]
        rows[name].update(licenseConcluded=report['licenseConcluded'], licenseComments=report['licenseComments'])
        grants.extend(report['hasExtractedLicensingInfos'])
    refs = references(document, grants)
    terms = set()
    for name in INSTALLED | {GUARD_STREAM}:
        value = rows[name]['licenseConcluded']
        if value != 'NONE':
            terms.update(value.split(' AND '))
    require(terms.isdisjoint({'', 'NONE', UNKNOWN}) and refs == {s for s in terms if s.startswith('LicenseRef-')},
            'Incomplete package expression or local grants')
    package.update(licenseConcluded=' AND '.join(sorted(terms)), licenseComments=(
        'AGPL-3.0-only governs the combined programs. AND retains concurrent conditions on their respective '
        'portions for the intact installer with its accompanying notices. Preserve the full texts and credits. '
        'This assessment excludes separate reuse, build host rights and authorization to distribute.'))
    return len(terms), len(refs)


def finish(document, rows, targets, facts, source):
    size, refs = conclude(document, rows, targets)
    created = '2026-12-20T19:34:07Z' if facts['revision'] == SUCCESSOR else '2026-12-20T19:11:00Z'
    document['creationInfo'] = dict(created=created, creators=['Tool: IFW-MSI-decision-1.0'],
                                    comment='Private analysis of ' + digest(source) + '. Reports ' + digest(encode(REPORTS)))
    document['documentNamespace'] += '-decision-' + digest(encode(document))
    data = encode(document)
    return data, dict(msiSha256=facts['msiSha256'], sourceSha256=digest(source), spdxSha256=digest(data),
                      packageTerms=size, localGrants=refs, snippets=len(document['snippets']),
                      files={n: checksum(rows[n], 'SHA256') for n in HOSTS})


def review(transfer, reports, prior, arch, link_review=None):
    facts, data, _ = inputs(transfer, CURRENT, arch)
    document = json.loads(prior)
    rows, _ = partition(document, facts['installed'], facts['installerAction']['sha256'])
    require(checksum(document['packages'][0], 'SHA256') == facts['msiSha256'], 'Different MSI')
    targets = {}
    for key, sha in REPORTS.items():
        report = json.loads(checked(reports / (key + '.json'), sha))
        row = report['targets'][arch]
        require(report['revision'] == CURRENT and report['distributionApproved'] is False
                and row['msiSha256'] == facts['msiSha256'] and row['noticesSha256'] == digest(data[NOTICES]),
                'Different report scope')
        targets[key] = row
    require(targets['editor']['imageSha256'] == digest(data[EDITOR])
            and targets['worker']['workerSha256'] == digest(data[WORKER]), 'Different executable')
    excerpts(document, rows[NOTICES]['SPDXID'], data[NOTICES], targets)
    result = finish(document, rows, targets, facts, prior)
    if link_review is not None:
        return successor(transfer, result[0], data, targets, arch, link_review)
    return result


def remap_ranges(items, old, new, hosts, *, source=CURRENT, revision=SUCCESSOR):
    """Match every binary occurrence and every stored ZIP member independently."""
    before, offsets, _ = unpack(old[NOTICES])
    after, starts, _ = unpack(new[NOTICES])
    generated = {'NOTICE.txt', 'manifest.json', 'portable.spdx.json'}
    require(before.keys() == after.keys() and all(before[n] == after[n] for n in before.keys() - generated),
            'Changed notice or source inventory')
    require(before['NOTICE.txt'].replace(source.encode(), revision.encode()) == after['NOTICE.txt'],
            'Changed notice guide')
    positions = sorted((offset, name) for name, offset in offsets.items())
    bounds = [pos for pos, _ in positions]
    result = []
    for item in items:
        host = item['snippetFromFile']
        key = hosts[host]
        pair, = item['ranges']
        start = pair['startPointer']['offset'] - 1
        end = pair['endPointer']['offset']
        block = old[key][start:end]
        require(block and item['comment'] == 'SHA-256 ' + digest(block), 'Different source range')
        if key == NOTICES:
            base, name = positions[bisect_right(bounds, start)-1]
            require(base <= start < end <= base + len(before[name]), 'Range outside stored member')
            pos = starts[name] + start - base
            if name in generated:
                require(name == 'NOTICE.txt' and block == before[name]
                        and item['licenseConcluded'] == PROJECT, 'Unexpected generated excerpt')
                block = after[name]
        else:
            pos = occurrence(old[key], new[key], start, block)
        decision = snippet(host, new[key], item['name'], pos, len(block), digest(block),
                           item['licenseConcluded'], item['licenseComments'], copyright_text=item['copyrightText'])
        if 'licenseInfoInSnippets' in item:
            decision['licenseInfoInSnippets'] = item['licenseInfoInSnippets']
        result.append(decision)
    verify_ranges(result)
    return result


def occurrence(before, after, offset, block):
    def positions(image):
        found = []
        start = 0
        while (pos := image.find(block, start)) >= 0:
            found.append(pos)
            start = pos + 1
        return found

    require(block and before[offset:offset+len(block)] == block, 'Wrong original program slice')
    old, new = positions(before), positions(after)
    require(len(old) == len(new), 'Changed program slice multiplicity')
    return new[old.index(offset)]


def align_manifest(original, current, files):
    expected = json.loads(encode(original).replace(CURRENT.encode(), SUCCESSOR.encode()))
    require(expected['programs'].keys() == {STARTER, EDITOR, WORKER}, 'Unexpected program inventory')
    for image, row in expected['programs'].items():
        row.update(sha256=checksum(files[image], 'SHA256'),
                   compilerReceiptSha256=checksum(files[receipt(image)], 'SHA256'))
    require(expected == current, 'Changed notice manifest beyond build identities')


def align_native(before, after):
    """The pinned report independently verifies fresh compiled objects and the header control."""
    require(before.keys() == after.keys(), 'Changed native object set')
    for key, old in before.items():
        new = after[key]
        expected = old if old['exactObject'] else dict(old, memberSha256=new['memberSha256'])
        require(new == expected, 'Changed native source, generator or preassembled object')


def align_programs(previous, current, data):
    for field in ('sourceDecisions', 'sourceVariants', 'cargoPackages'):
        require(previous[field] == current[field], 'Changed source selections')
    for image in (EDITOR, WORKER):
        before, after = [item['programs'][image] for item in (previous, current)]
        require(after['combinedWork']['license'] == PROJECT
                and after['combinedWork']['imageSha256'] == after['rustRuntime']['imageSha256'] == digest(data[image])
                and after['rustRuntime']['revision'] == SUCCESSOR, 'Different program evidence')
        align_native(before['nativeMembers'], after['nativeMembers'])
        if image == WORKER:
            require(before['cargoEvidence'] == after['cargoEvidence'], 'Different worker compilation')
        for key in ('inputs', 'counts', 'unresolved'):
            require(before[key] == after[key], 'Changed link evidence for ' + key)
        for key in ('libraries', 'target', 'runtimeCreditsSha256', 'nativeSupplementSha256'):
            require(before['rustRuntime'][key] == after['rustRuntime'][key], 'Different runtime ' + key)


def successor(transfer, previous, old, targets, arch, review):
    facts, data, raw = inputs(transfer, SUCCESSOR, arch)
    document = json.loads(raw)
    rows, _ = partition(document, facts['installed'], facts['installerAction']['sha256'])
    require(checksum(document['packages'][0], 'SHA256') == facts['msiSha256'] == review['msiSha256'],
            'Different successor package')
    source = json.loads(previous)
    hosts = {rows[n]['SPDXID']: n for n in HOSTS}
    for key in HOSTS:
        prior, = [f for f in source['files'] if f['fileName'] == rows[key]['fileName']]
        require(prior['SPDXID'] == rows[key]['SPDXID'] and checksum(prior, 'SHA256') == digest(old[key]),
                'Different transfer source')
        rows[key]['copyrightText'] = prior['copyrightText']
    files, _, manifest = unpack(data[NOTICES])
    align_manifest(json.loads(unpack(old[NOTICES])[0]['manifest.json']), manifest, rows)
    with archive(checked(transfer / 'IFW-6860e960-msi-review.zip', EVIDENCE)) as bundle:
        baseline = json.loads(bundle.read('reports/review.json'))['targets'][arch]
    align_programs(baseline, review, data)
    portable = json.loads(files['portable.spdx.json'])
    reference, = document['externalDocumentRefs']
    require(reference == dict(externalDocumentId='DocumentRef-Portable',
                              spdxDocument=portable['documentNamespace'],
                              checksum=dict(algorithm='SHA256', checksumValue=digest(files['portable.spdx.json']))),
            'Different portable inventory')
    for image, root in [(EDITOR, 'immich-folder-watch-desktop'), (WORKER, 'immich-folder-watch')]:
        link_program(document, portable, rows[image], image, root)
    references(document, source['hasExtractedLicensingInfos'])
    document['snippets'] = remap_ranges(source['snippets'], old, data, hosts)
    return finish(document, rows, targets, facts, raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('transfer', 'reports', 'destination'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--successor', type=Path, help='Reviewed LLVM link and program report for e2845a6c')
    args = parser.parse_args()
    links = {}
    if args.successor:
        audit = json.loads(checked(args.successor, '76fd5b29e6e43870ea961a92f6e031aee1b988c75f4a5fea60058559c8f71fa7'))
        require(audit['revision'] == SUCCESSOR and audit['distributionApproved'] is False,
                'Wrong successor link report')
        links = audit['targets']
        require(links.keys() == {'x64', 'arm64'}, 'Missing link target')
    args.destination.mkdir(parents=True, exist_ok=False)
    results = {}
    with archive(checked(args.transfer / 'IFW-6860e960-msi-obligations.zip', PRIOR)) as bundle:
        for arch in ('x64', 'arm64'):
            name = arch + '.spdx.json'
            data, results[arch] = review(args.transfer, args.reports, bundle.read('spdx/' + name), arch,
                                         links.get(arch))
            (args.destination / name).write_bytes(data)
    sys.stdout.buffer.write(encode(dict(revision=SUCCESSOR if links else CURRENT,
                                        distributionApproved=False, targets=results)))


if __name__ == '__main__':
    main()
