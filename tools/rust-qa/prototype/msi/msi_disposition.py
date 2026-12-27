"""Reconcile the 35097ab0 MSI reviews, preserving the original companions and scoped donor choices."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path
import sys
import tarfile
import tomllib

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_portions import AUDIT, COMPOSITION, DELTA, REVISION, ROOT
from license_review import EDITOR, NOTICES, PROJECT, UNKNOWN, WORKER, archive, checked, digest, encode, require

REPORTS = {
    'review': 'b234c35a107c897b4f678d5319b21537d1d7785b71f00df355761fb766e2c400',
    'delta': DELTA, 'composition': COMPOSITION,
    'archive-portions': 'a4ae27bf6af8b446382a9a3d07db8774d44dcebb311db83fd045adc4b509d5b1',
    'editor-lut': '3864f91b2faa70f911073c302a856402f41c8710c71c085780e8a406b12d0c68',
    'editor-portions': 'cb0b7e5fad1ca4f0d82aa1ece12a6c362b521c45fb589357c01db4b4465953ca',
    'worker-portions': 'c124d6ae5d5331ded8a23f3a5fc18cd2e7502eabb60cc27a6a946f4efea191bb',
    'wix-output': '507ae64cc0b3f06fba43eded8987332782ff5a3afb92c33063c60451fc5acbba',
}
ARBOARD = 'f14312abfe1856a4d28d49ba81568b66064b3f65a002f9707a90f43c98f09fd9'
# Manual choices for the actual passages. Resolve each abbreviation to exactly one
# full content address in the authenticated report. Never infer choices by keyword.
CATEGORIES = {
    'readme': (
        '12648c98 26efc986 2eb0faee 45a93954 4ff71d61 58c3c066 5cc29b7a 5eae45f9 82b436b1 86223642 '
        '9ad289bd a27f6fce a5753dfa ac787502 c886dd0b c8f5ae72 c94f001d c9ad20dd dc4fc538 dfdf141f '
        'eaf5c924 f839c5bd'),
    'history-quotation': 'bd4d3a65',
    'contribution-guidance': '178a4b41 259f351e 470931de 757ba3f9',
    'change-log': '1a888973 8c3e09f1',
    'api-notes': (
        '1fef5ded 531c4799 5c26bfe8 6b68a9c4 72f8c501 94e862bb b03a954d b2e6c44e b335d618 b933056f '
        'dc1bfe5f 7888a5db ff43083f 22834c12 7caeec55 88c4c82d f543e188 049321c2 11fda12a 300e42e2 '
        'ac76ce3c d17a104b eaa365f2 03772312 0f53654e 248675ea 2c8ddee9 730330ca 9a40f422 9a8ed293 '
        'a9b00a2f ac1eb49b c1255edc c14a7fc4 d73426c9 da3b2cbe e413d60d eb3b917f f007c823 feb02704'),
    'standards-links': '32702203 4abbf22c e4ac60ac 4e98b5ec ba11c434 e5fe6e3e',
    'algorithm-credits': (
        '05092cc5 df5c13df 757afe4e 015890bb 103835bb 2a948c26 2d8e04f3 4e681f8e 60876660 63fc0858 '
        '6443aaf8 812ccaeb 957e1223 9a86c7ed bcc30bb6 c1c3a3cf eabf499d'),
    'source-links': (
        '02b60ab0 08df0baa 0b3d101f 111b55ac 1777118c 1d22b664 1ed17a09 3948ff0c 3fc567ad 47a2d7e4 '
        '4b9176e8 52ccfdb4 5c893040 5d648bd3 7676d2a3 8ee8a83c a27d4035 a60d5b50 b5e41709 dd285aba'),
    'test-and-example-links': (
        '0642d3c2 09a982ec 2e7ca747 2fbd4193 36ea3ffb 53f53549 54a825bf 62971895 80789ad7 970cd42c '
        'a455241d ae9ea130 b296ae3a b473b2cb fbdfaee4'),
    'question-links': '09d9232a b75d8705 e8dbd82c',
    'identifiers': '0133df0f 1a0e6bdb 2bc3ad40 3c1ea859 6d6a08c2 df62e1b6',
    'post-names': 'ccbfba72',
    'source-credits': 'd9e979b0 f19171d4',
    'hexf-grammar': '789daf1d',
}


def groups(paths, categories):
    prefixes = {}
    for path in paths:
        prefix = Path(path).stem[:8]
        require(prefix not in prefixes, 'Ambiguous excerpt prefix')
        prefixes[prefix] = path
    choices = {}
    for reason, keys in categories.items():
        for key in keys.split():
            require(key in prefixes, 'Unreviewed or duplicate excerpt ' + key)
            choices[prefixes.pop(key)] = reason
    require(not prefixes, 'Missing excerpt choices')
    return choices


def quotation(text, readme, grant, supplement):
    """Match the historical quote after line folding, and its complete unmodified permission."""
    raw, end, _ = text.partition(b'noted that "')[2].partition(b'"')
    quote = b' '.join(raw.split())
    require(end and len(quote) == 180 and readme[929:1109] == quote, 'Different historical arboard quotation')
    require(grant and supplement[17019:17019 + len(grant)] == grant, 'Missing historical arboard grant')
    return dict(quoteSha256=digest(quote), readmeOffset=929, bytes=len(quote), grantSha256=digest(grant),
                installedOffset=17019, notice=AUDIT + 'ports-followup.md', sourceSha256=ARBOARD)


def arboard(path):
    with tarfile.open(fileobj=io.BytesIO(checked(path, ARBOARD))) as crate:
        def read(name):
            return crate.extractfile('arboard-0.1.0/' + name).read()
        require(tomllib.loads(read('Cargo.toml').decode())['package']['license'] == 'MIT OR Apache-2.0',
                'Different original arboard choice')
        return read('README.md'), read('LICENSE-MIT.txt')


def coverage(primary, earlier, selected, new):
    all_paths = [*earlier, *selected, *new]
    require(len(all_paths) == len(set(all_paths)) and set(all_paths) == set(primary),
            'Missing or overlapping source excerpt decisions')


def passages(credits, target, donor):
    prior = target['archive-portions']
    earlier = target['composition']['donorExcerpts']
    primary = {k: v for k, v in target['delta']['excerpts'].items() if v['treatment'] == 'MIT-primary'}
    decisions = groups(prior['otherPrimaryExcerpts'], CATEGORIES)
    coverage(primary, earlier, prior['selectedExcerpts'], decisions)
    result = {k: dict(selection=v['selection'], basis='donorExcerpts') for k, v in earlier.items()}
    for key in sorted(prior['ownerGrants']):
        text = credits.read(key)
        require(key == 'source-notices/' + digest(text) + '.txt', 'Wrong source excerpt')
        owners = prior['ownerGrants'][key]
        require(owners.keys() == set(primary[key]['packages']) and all(owners.values()),
                'Missing owner grants for ' + key)
        basis = decisions.get(key, 'selectedExcerpts')
        record = dict(basis=basis, selection='MIT', ownerGrants=owners)
        if basis == 'history-quotation':
            record['historicalGrant'] = quotation(text, *donor, credits.read(AUDIT + 'ports-followup.md'))
        if basis == 'hexf-grammar':
            require(b'hexf (0BSD)' in text and b'Hexadecimal literal parser adapted from hexf-parse'
                    in credits.read(AUDIT + 'data-resolution.md'), 'Missing parser terms')
            record['retainForParser'] = '0BSD'
        result[key] = record
    require(result.keys() == primary.keys() and len(result) == 186, 'Incomplete decision set')
    return result


def reconcile(target, hashes):
    """Require one pair of applications and one notice ZIP across all independent observations."""
    base = target['review']
    require(base['openFiles'] == hashes and set(hashes) == {EDITOR, WORKER, NOTICES},
            'Different payload or open files')
    for role, name, field in [('editor-portions', EDITOR, 'imageSha256'),
                              ('worker-portions', WORKER, 'workerSha256')]:
        require(target[role][field] == hashes[name] and target[role]['noticesSha256'] == hashes[NOTICES]
                and target[role]['licenseConcluded'] == UNKNOWN, 'Different application evidence')
    require(target['editor-lut']['links']['original']['imageSha256'] == hashes[EDITOR], 'Different editor link')
    require(base['msiSha256'] == target['wix-output']['msiSha256'] == target['archive-portions']['msiSha256']
            and target['archive-portions']['noticesSha256'] == hashes[NOTICES]
            and target['archive-portions']['licenseConcluded'] == UNKNOWN
            and base['licenseDeclared'] == PROJECT and base['licenseConcluded'] == UNKNOWN,
            'Different MSI or license conclusion')


def review(archives, reports, historical):
    evidence = {k: json.loads(checked(reports / (k + '.json'), v)) for k, v in REPORTS.items()}
    require(all(v['revision'] == REVISION and v['distributionApproved'] is False
                and v['targets'].keys() == {'x64', 'arm64'} for v in evidence.values()), 'Wrong report scope')
    wix = evidence['wix-output']
    require(wix['licenseConcluded'] == UNKNOWN and wix['nativeBinding'] is False,
            'Changed scope of WiX observation')
    donor = arboard(historical)
    manifest = {n: h for h, n in (line.split() for line in
                (ROOT / 'docs/rust/candidate-35097ab0.sha256').read_text().splitlines())}
    results = {}
    for label in ('x64', 'arm64'):
        target = {k: v['targets'][label] for k, v in evidence.items()}
        name = f'windows-payload-{label}-{REVISION}.zip'
        prefix = 'immich-folder-watch-windows-' + label
        with archive(checked(archives / name, manifest[name])) as payload, archive(payload.read(prefix + '.zip')) as z:
            hashes = {k: digest(z.read(prefix + '/' + k)) for k in (EDITOR, WORKER, NOTICES)}
            reconcile(target, hashes)
            with archive(z.read(prefix + '/' + NOTICES)) as credits:
                credit = digest(credits.read(AUDIT + 'pxfm-credits.txt'))
                require(credit == 'e34eb34dd9f9c7c5d76fa45443a39a89b209a22d0201aa26007d1e1fb4fec8e8',
                        'Missing pxfm terms')
                choices = passages(credits, target, donor)
        results[label] = dict(msiSha256=target['review']['msiSha256'], files=hashes,
                              combinedPrograms=PROJECT, licenseConcluded=UNKNOWN, pxfmCreditsSha256=credit,
                              fileConclusions=dict.fromkeys(hashes, UNKNOWN), primaryExcerpts=choices,
                              excerptTerms=Counter(v['selection'] for v in choices.values()))
    require(results['x64']['primaryExcerpts'] == results['arm64']['primaryExcerpts'], 'Different excerpt choices')
    return dict(revision=REVISION, reports=REPORTS, targets=results, distributionApproved=False,
                operatorEntitlementsVerified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('archives', 'reports', 'historical'):
        parser.add_argument(argument, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
