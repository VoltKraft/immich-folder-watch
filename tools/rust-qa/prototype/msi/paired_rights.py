"""Reconcile both 0.2.2518 products with the decisions on unchanged notice members."""
import argparse
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from license_review import EDITOR, NOTICES, PROJECT, UNKNOWN, WORKER, archive, checked, digest, encode, require
from notice_delta import GENERATED
from notice_documents import AUDIT
from rebuild_imports import ROOT
from validation_readback import CONTROL, NOTICE, PLATFORMS, REFERENCE

CURRENT = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
PREVIOUS = '35097ab0763ca096a4f72f31693caed26507bf6c'
DECISIONS = 'd978a60acf0832e8d05364b4027c5f59f8a28fefe2576fa8aa8315582ffcb1ad'
REPORTS = {
    'apache-rights': '78c8d3a12a02780d9c4cdcb8abb3b5595cd8e12fa10c5a4cc796aac421c983c4',
    'archive-rights': '728662721e8d2f82d8fd1b94a220e5bd47390b1f05a8cc064d658a7064f641f7',
    'composition': '86b354007d669b6b925251d8618c35462806cde26bd664ef835593e91effa76b',
    'delta': '42d34ae62dcd06338b16e3b9b6871373178c04bc4c53aa5fc43812e6eb099d78',
    'editor-lut': '8fbe90612dcd6cabac8ce76ba4ca20d160998aedb866a71196a1ea048a1bffb2',
    'editor-portions': '6f42e3313501a44ec4b92e62fe67152d545e13404ebe910dabd8a3f80add6a6b',
    'editor-rights': '1bfd36181b19bc7628c5d7fffa97a715d0dacd230e0c76f88f15f468a5c4ef87',
    'review': 'dc3a37edc96893e1dc648bb2158aaeb030cae05c4694dc0c727799fc170abc29',
    'strings': '92a5bb33fba44d8120e4b74a26b9d5bb333fda653caa373f4c9d2a69687cd509',
    'validation': 'af3748e3841d0933f067c038f91a42ebcf59c60e56be7f28b6561d025a2d9e90',
    'worker-portions': '0671ad021c141223e4e6488d53a0e1a04d4c2c903adb8f066e5273070c9b8b2d',
    'worker-rights': 'cf5a7d4168f61f9902c1b50e24c00e237842062dd3970d90b74c5957e6cb07ef',
}


def installed(archives, revision, arch):
    manifest = ROOT / f'docs/rust/candidate-{revision[:8]}.sha256'
    pins = {name: sha for sha, name in (line.split() for line in manifest.read_text().splitlines())}
    portable, facts = payload(archives, revision, pins, arch)
    files = {name: facts['installed'][name]['sha256'] for name in (EDITOR, WORKER, NOTICES)}
    with archive(portable) as package:
        raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
    with archive(raw) as z:
        members = {path: digest(z.read(path)) for path in z.namelist()}
        manifest = json.loads(z.read('manifest.json'))
        guide = z.read('NOTICE.txt')
        require(len(members) == len(z.namelist()) and manifest['revision'] == revision
                and manifest['notices'] == {k: v for k, v in members.items() if k not in GENERATED},
                'Different notice manifest')
    return facts['msiSha256'], files, members, guide


def unchanged(before, now, old_guide, guide, generated):
    require(before.keys() == now.keys() and set(generated) == GENERATED
            and all(now[k] == generated.get(k, v) for k, v in before.items()),
            'Changed notice members')
    require(old_guide.count(PREVIOUS.encode()) == 1
            and old_guide.replace(PREVIOUS.encode(), CURRENT.encode()) == guide,
            'Changed notice guide')
    return len(now) - len(generated)


def reconcile(arch, msi, files, target):
    base = target['review']
    require(set(files) == {EDITOR, WORKER, NOTICES} and base['openFiles'] == files
            and base['licenseDeclared'] == PROJECT and base['licenseConcluded'] == UNKNOWN,
            'Different payload or package decision')
    require(all(target[k]['msiSha256'] == msi for k in
                ('review', 'delta', 'composition', 'validation', 'strings', 'apache-rights',
                 'archive-rights', 'worker-rights', 'editor-rights')),
            'Different installer')
    for role, name, field in [('editor', EDITOR, 'imageSha256'), ('worker', WORKER, 'workerSha256')]:
        for suffix in ('-portions', '-rights'):
            require(target[role + suffix][field] == files[name], 'Different application')
    for key in ('editor-portions', 'editor-rights', 'worker-portions', 'worker-rights', 'archive-rights', 'apache-rights', 'delta'):
        require(target[key]['noticesSha256'] == files[NOTICES] and target[key]['licenseConcluded'] == UNKNOWN,
                'Different credit archive or conclusion')
    require(target['composition']['proposedFile']['licenseConcluded'] == UNKNOWN
            and target['editor-lut']['links']['original']['imageSha256'] == files[EDITOR],
            'Different composition or link evidence')
    require(target['strings']['strings'] == 234 and target['strings']['references'] == 887,
            'Different database strings')
    row = target['validation']
    require(row['revision'] == CURRENT and row['rowsSha256'] == CONTROL and row['platform'] == PLATFORMS[arch]
            and row['rowCount'] == 106 and row['comment'] == NOTICE and row['descriptions'] == row['residualMatches'] == 0
            and row['compoundStreams'] == 27 and row['cabinetFiles'] == 12
            and row['noticeMembers'] == target['delta']['members'], 'Different WiX database')


def review(archives, previous, reports, disposition):
    prior = json.loads(checked(disposition, DECISIONS))
    evidence = {k: json.loads(checked(reports / (k + '.json'), v)) for k, v in REPORTS.items()}
    require(all(v['distributionApproved'] is False and set(v['targets']) == set(PLATFORMS)
                and (k == 'validation' or v['revision'] == CURRENT) for k, v in evidence.items()),
            'Different report scope')
    require(evidence['worker-portions']['pairedReviewSha256'] == evidence['editor-portions']['reviewSha256']
            == REPORTS['review'], 'Different application review')
    sweep = evidence['validation']
    require(sweep['referenceSha256'] == REFERENCE and sweep['descriptionsChecked'] == 88
            and sweep['nativeInstallation'] is False and sweep['defaultCommentPrefixChecked'] is True,
            'Different reference or scope')
    mixed = evidence['archive-rights']['documents']
    results = {}
    for arch in PLATFORMS:
        target = {k: v['targets'][arch] for k, v in evidence.items()}
        old = prior['targets'][arch]
        predecessor, original, before, earlier = installed(previous, PREVIOUS, arch)
        require(old['msiSha256'] == predecessor and old['files'] == original, 'Different predecessor')
        msi, files, now, guide = installed(archives, CURRENT, arch)
        reconcile(arch, msi, files, target)
        require(target['strings']['previous']['msiSha256'] == predecessor, 'Different previous database')
        count = unchanged(before, now, earlier, guide, target['delta']['regenerated'])
        apache = target['apache-rights']['documents']
        require(len(apache) == (180 if arch == 'x64' else 179) and all(now[k] == v['sha256'] for k, v in apache.items()),
                'Different standalone Apache documents')
        require(len(mixed) == 20 and all(now[k] == v['sha256'] for k, v in mixed.items())
                and now[AUDIT + 'pxfm-credits.txt'] == old['pxfmCreditsSha256']
                and old['primaryExcerpts'].keys() <= now.keys(), 'Different credited material')
        results[arch] = dict(msiSha256=msi, files=files, combinedPrograms=PROJECT, licenseConcluded=UNKNOWN,
                             fileConclusions=dict.fromkeys(files, UNKNOWN), unchangedNoticeMembers=count,
                             primaryExcerpts=len(old['primaryExcerpts']), excerptTerms=old['excerptTerms'],
                             mixedPassages=sum(len(v['parts']) for v in mixed.values()),
                             selectedDocuments=len(target['composition']['selectedMembers']),
                             standaloneApacheDocuments=len(apache),
                             validation=target['validation'])
    return dict(revision=CURRENT, reports=REPORTS, previousDispositionSha256=DECISIONS, targets=results,
                distributionApproved=False, operatorEntitlementsVerified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('archives', 'previous', 'reports', 'disposition'):
        parser.add_argument(argument, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
