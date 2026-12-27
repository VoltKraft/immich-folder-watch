"""Check whole, standalone Apache notices in both installer payloads. Emit private review evidence."""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import original, payload, visible
from license_review import NOTICES, UNKNOWN, archive, checked, digest, encode, require
from notice_composition import APACHE, APACHE_SHA, CORE, normalized
from notice_documents import AUDIT
from rebuild_imports import ROOT

# Bind each complete path, its unnormalized bytes and the exact list of package associations.
INDEX = {'x64': 'eba5dd499b6dc089c462a5abcba92384c2f3d658c2d844e24bff021242256fe5',
         'arm64': 'c89b5640d667b2627fe242ceeb59aeebfa71691f5dfde83ad4ac297c1286f0fb'}
# The mixed documents have additional terms. Their separate reviews still apply.
MIXED = {
    'crates/atomic-waker-1.1.2/LICENSE-THIRD-PARTY', 'crates/libm-0.2.16/LICENSE.txt',
    'crates/ring-0.17.14/LICENSE-BoringSSL', 'crates/type-map-0.5.1/LICENSE-APACHE',
    'repository/docs/rust/windows-division-notice.txt', AUDIT + 'data-resolution.md',
    AUDIT + 'llvm-23.1.8-clang-LICENSE.TXT', AUDIT + 'llvm-23.1.8-libunwind-LICENSE.TXT',
    AUDIT + 'pxfm-credits.txt', AUDIT + 'rust-runtime-credits.txt'}
FAQ = {
    'My-License': ('Certainly. Version 2.0', 'May I re-use (and modify) the ASF',
                   '60e52d4c7352923f4979a99da8acfaf4e77d69951853aea1f05e981dc5a579bb'),
    'mod-license': ('You may re-use our license', "I've made improvements to the Apache code;",
                    '9571682e6c1059198fe6bfed2f1e8bc646ba658f90a961b885ceca86ab5e6b48'),
    'httpsVhttp': ('Yes. When the LICENSE text', 'Another place to Look',
                   '2c238ef242c035468ca9f47a5d74dca2b638aacbb50ca091a1181fa0fa6d36a3')}
COMPANIONS = {
    'ring v0.17.14': ('ring-0.17.14-fiat-AUTHORS', 'ad74c036a6afaedc418fed65f171c877c2f74a4c70938a03930aa11c98a20508'),
    'tower v0.5.3': ('tower-0.5.3-finagle-NOTICE', '834671219aab8f95be5f5dfd6db3891a6b256c133c68bd065c417e1f358d4086')}
FIELD = 'Copyright [yyyy] [name of copyright owner]'
TITLE = 'The Apache License, Version 2.0 (Apache-2.0) '


def authority(inputs):
    text = normalized(checked(inputs / 'apachetext', APACHE_SHA))
    checked(inputs / 'license-page', APACHE_SHA)
    page = visible((inputs / 'apache').read_bytes())
    for name, (start, end, sha) in FAQ.items():
        require(page.count(start) == 1, 'Expected one ASF answer ' + name)
        answer = page[page.index(start):page.index(end, page.index(start))].strip()
        require(digest(answer.encode()) == sha, 'Changed ASF answer ' + name)
    # The publisher renders the four clause markers as a list style in HTML.
    html = (inputs / 'notice-html').read_text(encoding='utf-8')
    opening = '<ol style="list-style: lower-latin;">'
    section = html.split('<a name="redistribution">')[1].split('<a name="contributions">')[0]
    clauses = section.split(opening)[1].split('</ol>')[0]
    items = re.findall(r'<li>(.*?)</li>', clauses, re.S)
    marked = ' '.join(f'({letter}) {visible(item.encode())}' for letter, item in zip('abcd', items, strict=True))
    require(marked == text[text.index('(a) You must'):text.index(' You may add Your own copyright')],
            'Changed HTML redistribution list')
    return text


def describe(body, reference):
    """Match the entire document. The separately pinned index authenticates every attribution."""
    core, example = reference.split(' APPENDIX: ')
    directions, header = example.split(' ' + FIELD + ' ')
    forms = {core: 'sections 1–9',
             core.replace('http://www.apache.org/licenses/', 'http://www.apache.org/licenses/LICENSE-2.0', 1):
                 'direct URL',
             re.sub(r'\([abcd]\) ', '', core): 'four unlabelled conditions'}
    record = dict(terms='header only', appendix='absent')
    match = CORE.search(body)
    if match:
        before, after = body[:match.start()].strip(), body[match.end():].strip()
        require(match[0] in forms and not (before and after), 'Different Apache terms or composite')
        record['terms'] = forms[match[0]]
        if not (before or after):
            return record
        body = before or after
        record['headerPosition'] = 'before' if before else 'after'
    for label, instruction in [('square', directions), ('curly', directions.replace('[]', '{}'))]:
        prefix = 'APPENDIX: ' + instruction
        if body == prefix:
            record['appendix'] = 'directions only'
            record.pop('headerPosition', None)
            return record
        if body.startswith(prefix + ' '):
            record['appendix'] = label
            body = body.removeprefix(prefix + ' ')
            break
    require(body.endswith(' ' + header), 'Different Apache boilerplate')
    credit = body.removesuffix(' ' + header)
    if credit.startswith(TITLE):
        record['title'] = TITLE.strip()
        credit = credit.removeprefix(TITLE)
    require(credit.startswith('Copyright '), 'Missing copyright field')
    if credit in (FIELD, FIELD.replace('[', '{').replace(']', '}')):
        record['placeholder'] = credit
    else:
        record['credit'] = credit
    return record


def records(files, manifest, arch, reference):
    header = reference.split(' ' + FIELD + ' ')[1]
    selected = {}
    packages = manifest['packages']
    for path, data in files.items():
        if path in MIXED or not path.startswith(('crates/', 'repository/')):
            continue
        text = normalized(data)
        if CORE.search(text) or header in text:
            owners = sorted(name for name, pkg in packages.items() if path in pkg['notices'])
            require(owners and digest(data) == manifest['notices'][path], 'Missing or changed notice ' + path)
            selected[path] = dict(sha256=digest(data), packages=owners)
    require(digest(encode(selected)) == INDEX[arch], 'Changed standalone documents or package assignments')
    require(selected[APACHE]['sha256'] == APACHE_SHA, 'Missing complete reference copy')
    for path, row in selected.items():
        row.update(describe(normalized(files[path]), reference))
    return selected


def companions(files, manifest):
    result = {}
    for package, (name, expected) in COMPANIONS.items():
        path = AUDIT + name
        require(path in manifest['packages'][package]['notices']
                and expected == manifest['notices'][path] == digest(files[path]), 'Changed companion ' + name)
        result[path] = dict(package=package, sha256=expected)
    return result


def installed(archives, revision, pins, arch, reference):
    portable, inventory = payload(archives, revision, pins, arch)
    with archive(portable) as package:
        raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
    with archive(raw) as z:
        require(len(z.namelist()) == len(set(z.namelist())), 'Duplicate notice member')
        files = {path: z.read(path) for path in z.namelist()}
    manifest = json.loads(files['manifest.json'])
    require(manifest['revision'] == revision and manifest['platform'] == 'windows-' + arch, 'Wrong product')
    rows = records(files, manifest, arch, reference)
    extra = companions(files, manifest)
    sources = {}
    for name in sorted({p for row in rows.values() for p in row['packages']}):
        pkg = manifest['packages'][name]
        sources[name] = dict(sha256=pkg.get('sourceProjection', pkg)['archiveSha256'], members={})
    for path, row in {**rows, **extra}.items():
        if path.startswith('repository/'):
            source = revision + ':' + path.removeprefix('repository/')
            require(files[path] == subprocess.check_output(['git', '--no-replace-objects', 'show', source], cwd=ROOT),
                    'Different repository document')
            row['gitSource'] = source
        else:
            name, = row['packages']
            member = path.removeprefix('crates/')
            require(member.startswith(name.replace(' v', '-') + '/'), 'Wrong owner ' + path)
            sources[name]['members'][member] = row['sha256']
    return dict(msiSha256=inventory['msiSha256'], noticesSha256=digest(raw), licenseConcluded=UNKNOWN,
                documents=rows, sources=sources, supportingNotices=extra,
                terms=Counter(r['terms'] for r in rows.values()),
                appendix=Counter(r['appendix'] for r in rows.values()))


def check_crate(data, donor):
    require(digest(data) == donor['sha256'], 'Different source archive')
    expected = donor['members']
    seen = set()
    with tarfile.open(fileobj=BytesIO(data), mode='r|gz') as crate:
        for item in crate:
            require('notice' not in item.name.rsplit('/', 1)[-1].lower(), 'Review notice in ' + item.name)
            if item.name in expected:
                require(item.isfile() and item.name not in seen
                        and digest(crate.extractfile(item).read()) == expected[item.name], 'Changed ' + item.name)
                seen.add(item.name)
    require(seen == expected.keys(), 'Missing donor notice')


def review(archives, revision, inputs, manifest=None):
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected full product revision')
    manifest = manifest or ROOT / f'docs/rust/candidate-{revision[:8]}.sha256'
    pins = {name: value for value, name in (line.split() for line in manifest.read_text().splitlines())}
    reference = authority(inputs)
    targets = {arch: installed(archives, revision, pins, arch, reference) for arch in INDEX}
    x64, arm64 = (targets[arch]['sources'] for arch in ('x64', 'arm64'))
    require(all(x64[k] == arm64[k] for k in x64.keys() & arm64.keys()), 'Different shared sources')
    donors = x64 | arm64
    wanted = {name.replace(' v', '-') + '.crate': name for name in donors}
    kit = original(archives, f'windows-x64-sources-{revision}.zip', pins)
    seen = set()
    with archive(kit) as source, source.open('windows-x64-sources.tar') as raw:
        with tarfile.open(fileobj=raw, mode='r|') as bundle:
            for item in bundle:
                filename = item.name.rsplit('/', 1)[-1]
                if filename in wanted:
                    require(filename not in seen and item.isfile(), 'Duplicate or non-file source')
                    check_crate(bundle.extractfile(item).read(), donors[wanted[filename]])
                    seen.add(filename)
    require(seen == wanted.keys() and len(seen) == len(donors), 'Missing kit sources')
    return dict(revision=revision, targets=targets, sourceKitSha256=digest(kit), sourceCrates=len(donors),
                completeReference=APACHE, licenseSha256=APACHE_SHA, faqAnswers={k: v[2] for k, v in FAQ.items()},
                treatment='Retain each complete donor notice with the covered material and full license copy.',
                distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('revision')
    parser.add_argument('inputs', type=Path)
    parser.add_argument('--manifest', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
