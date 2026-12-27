"""Trace 0caf8165 MSI notice members to source bytes, retained terms and grant texts."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from license_review import NOTICES, PROJECT, UNKNOWN, archive, notice_matches, require
from rebuild_imports import ROOT, REVISION, TARGETS, checked, digest, original_bytes

sys.path.insert(0, str(ROOT / 'tools/rust-qa/realtime'))
try:
    import hyper_util_source as connector
finally:
    sys.path.pop(0)

WORKSHEETS = {
    'history': '63888df8d5eff284b487ba89d4f5d1960a79a2cea6afcef76fa324e1d2b3d56d',
    'regular': 'd7981c220285f3570c3511cb63f3b03fb1c037b8cb7ea2aa61a710b8f71b7625',
    'inventory': 'c15c0391b39417767df55472589f667924880c050f78f0b8219d376e2cd2faf3',
}
PATCH = 'repository/tools/rust-qa/realtime/hyper-util-connect.patch'
LIBC = '539367c15ccb891b8bf2303cae2c8c2fe6407989721a8c8dfeecb1c72e003e92'
LIBM = 'b474e03b0d92681de49e6e8432a8b2ec4b316eef21f22744059b7a60090f94a8'
# Full reference members in the authenticated archive. Extra terms may coexist.
COPIES = {
    'BSD-3-Clause': ['alloc-no-stdlib-3.0.0/LICENSE', 'encoding_rs-0.8.44/LICENSE-WHATWG',
                     'moxcms-0.8.1/LICENSE.md', 'subtle-2.6.1/LICENSE'],
    'LicenseRef-webpki-plural': ['rustls-webpki-0.103.17/LICENSE'],
    'LicenseRef-untrusted-0.9.0': ['untrusted-0.9.0/LICENSE.txt'],
    'Unicode-3.0': ['icu_collections-2.4.0/LICENSE', 'unicode-ident-1.0.27/LICENSE-UNICODE',
                    'unicode-properties-0.1.5/LICENSE-UNICODE'],
    'BSL-1.0': ['error-code-3.4.0/LICENSE'],
    'Zlib': ['foldhash-0.2.0/LICENSE'],
}


def spdx_lines(text):
    # Preserve the wording including punctuation. Skip quoted grep patterns.
    return [line.strip() for line in text.splitlines()
            if line.strip().startswith(('// SPDX-License-Identifier:', '/* SPDX-License-Identifier:',
                                        '# SPDX-License-Identifier:', 'SPDX-License-Identifier:'))]


def observations(notices, spdx, permission):
    manifest, prior = notice_matches(notices, spdx, permission)
    hashes = manifest['notices']
    copies = {hashes['crates/' + path]: term for term, paths in COPIES.items() for path in paths}
    copies[hashes['repository/LICENSE']] = PROJECT
    for font in manifest['fonts'].values():
        copies[hashes[font['notice']]] = font['license']

    def norm(path):
        return ' '.join(notices.read(path).decode().split())

    mit = norm('crates/hyper-util-0.1.21/LICENSE')
    mit = mit[mit.index('Permission'):]
    bytemuck = mit.replace('notice shall', 'notice (including the next paragraph) shall')
    end = 'END OF TERMS AND CONDITIONS'
    apache = norm('crates/ahash-0.8.12/LICENSE-APACHE').split(end)[0] + end
    plural = norm('crates/untrusted-0.9.0/LICENSE.txt')
    plural = ' '.join(plural[plural.index('Permission'):].replace('//', '').split())
    require(digest(plural.encode()) == 'fdd174ae5e78842e48537789dc835e14e0c8afac47128ae52d686adc079e7082',
            'Different plural disclaimer')
    guide = norm('NOTICE.txt')
    members = {}
    for path in notices.namelist():
        raw = notices.read(path)
        text = ' '.join(raw.decode().split())
        matches = set(prior.get(path, {}).get('observed', []))
        sha = digest(raw)
        if sha in copies:
            matches.add(copies[sha])
        if mit in text or bytemuck in text or text.endswith(mit.removesuffix('.')):
            matches.add('MIT')
        if apache in text:
            matches.add('Apache-2.0')
        entry = members[path] = dict(sha256=sha, observed=sorted(matches), packages=[])
        if plural in ' '.join(text.replace('//', '').split()):
            entry['pluralDisclaimer'] = True
        if path.startswith('source-notices/') and (lines := spdx_lines(raw.decode())):
            entry['spdxLines'] = lines
        if path.startswith('repository/'):
            source = path.removeprefix('repository/')
            data = subprocess.check_output(['git', '--no-replace-objects', 'show', REVISION + ':' + source], cwd=ROOT)
            require(digest(data) == sha, 'Different Git notice ' + path)
            entry['inGuide'] = path in guide
    for font, row in manifest['fonts'].items():
        members[row['notice']].setdefault('fonts', []).append(font)
    credits = manifest['additionalSourceCredits']
    require(credits['sections'].keys() <= manifest['packages'].keys(), 'Unidentified credit')
    members[credits['path']]['sections'] = credits['sections']
    granit = manifest['packages']['granit-parser v2.2.0']['extractedLicenses']
    ref, = granit
    require(granit[ref]['extractedText'].encode() == notices.read('crates/granit-parser-2.2.0/LICENSE'),
            'Different embedded Granit terms')
    members['manifest.json']['observed'].append(ref)
    require(spdx['dataLicense'] == 'CC0-1.0', 'Unexpected SPDX data license')
    members['portable.spdx.json']['dataLicense'] = spdx['dataLicense']
    return manifest, members


def decision(name, row, platform, members, sheets):
    """Preserve historical source scope and the original conclusion separately."""
    selected = row['reviewedTopLevelLicense'] if 'archiveSha256' in row else row['licenseConcluded']
    observed = {term for path in row['notices'] for term in members[path]['observed']}
    # Two archives declare ISC but carry the plural disclaimer reviewed separately.
    required = {'untrusted v0.9.0': 'LicenseRef-untrusted-0.9.0',
                'rustls-webpki v0.103.17': 'LicenseRef-webpki-plural'}.get(name, selected)
    require(set(required.split(' AND ')) <= observed, 'Missing selected grant for ' + name)
    conclusion = row['licenseConcluded']
    original = row.get('archiveSha256')
    kit = row.get('sourceProjection', row).get('archiveSha256')
    evidence = dict(selected=selected, manifestConclusion=conclusion, upstreamSha256=original, kitSha256=kit)
    if conclusion != UNKNOWN:
        return dict(evidence, basis='manifest' if original else 'project', terms=conclusion)

    review = sheets['inventory']['fileReview'][name]
    require(review['archiveSha256'] == original and row['compilerTree'] == review['compilerTree']
            and selected == review['selected'] and platform in review['targets']
            and all(review['notices'][path] == members[path]['sha256'] for path in row['notices']),
            'Different inventory for ' + name)
    if name in sheets['regular']['records']:
        result = sheets['regular']['records'][name]
        require(result['upstreamSha256'] == original and result['kitSha256'] == kit
                and result['compilerTree'] == row['compilerTree']['compilerTreeSha256'],
                'Different projection for ' + name)
        return dict(evidence, basis='regular', terms=result['retainedTerms'], projectAdditions=PROJECT)
    if name == 'libm v0.2.16':
        require(kit == LIBM, 'Unreviewed libm archive')
        return dict(evidence, basis='cargo-math-resolution', projectAdditions=PROJECT,
                    terms='MIT AND BSD-2-Clause AND SunPro AND LicenseRef-Sun-2004')
    result = sheets['history']['records'][name]
    require(result['archiveSha256'] == original and kit == (LIBC if name == 'libc v0.2.191' else original),
            'Different historical source for ' + name)
    if original != kit or PATCH in row['notices']:
        evidence['projectAdditions'] = PROJECT
    return dict(evidence, basis='history', terms=result['sourceLicense'])


def verify_ranges(name, path, data, source, members):
    require(digest(data) == source['sha256'], 'Different source ' + path)
    for interval in source['ranges']:
        start, size, sha = interval['start'], interval['bytes'], interval['sha256']
        member = members['source-notices/' + sha + '.txt']
        require(name in member['packages'] and 0 <= start < start + size <= len(data)
                and digest(data[start:start + size]) == sha == member['sha256'], 'Different range in ' + path)
        member.setdefault('ranges', []).append(dict(package=name, path=path, start=start, bytes=size,
                                                    sourceSha256=source['sha256']))


def verify_crate(name, data, rows):
    prefix = name.replace(' v', '-') + '/'
    wanted = defaultdict(list)
    for row, members in rows:
        require(digest(data) == row.get('sourceProjection', row)['archiveSha256'], 'Different kit source ' + name)
        for notice in row['notices']:
            if notice.startswith('crates/'):
                require(notice.startswith('crates/' + prefix), 'Different crate owner')
                wanted[notice.removeprefix('crates/')].append((members, None))
        for path, source in row.get('sourceAttributions', {}).items():
            wanted[prefix + path].append((members, source))
    with tarfile.open(fileobj=BytesIO(data), mode='r|gz') as crate:
        for item in crate:
            if item.name not in wanted:
                continue
            require(item.isfile(), 'Expected ordinary file in ' + name)
            raw = crate.extractfile(item).read()
            for members, source in wanted.pop(item.name):
                if source is None:
                    require(digest(raw) == members['crates/' + item.name]['sha256'], 'Changed ' + item.name)
                else:
                    verify_ranges(name, item.name.removeprefix(prefix), raw, source, members)
    require(not wanted, 'Missing sources for ' + name)
    if name == 'hyper-util v0.1.21':
        with tempfile.TemporaryDirectory() as work:
            original = Path(work) / 'hyper-util.crate'
            original.write_bytes(data)
            result = connector.reconstruct(original, Path(work) / 'source')
            for row, members in rows:
                require(result == row['verifiedReconstruction'] and result['patchSha256'] == members[PATCH]['sha256']
                        and PATCH in row['notices'], 'Different connector patch')


def collect(archives, arch, sheets, sources):
    platform = 'windows-' + arch
    audit = sheets['inventory']['targets'][platform]
    stem = 'private-rust-msi-' + arch + ('-experimental' if arch == 'arm64' else '')
    with archive(original_bytes(archives, stem)) as package, archive(package.read('companion.zip')) as companion:
        inventory = json.loads(companion.read('inventory.json'))
        spdx = companion.read('portable.spdx.json')
        require(digest(package.read('prototype.msi')) == inventory['msiSha256'] == audit['msiSha256'],
                'Different installer')
    prefix = 'immich-folder-watch-' + platform
    with archive(original_bytes(archives, 'windows-payload-' + arch)) as payload:
        raw = payload.read(prefix + '.zip')
    require(digest(raw) == inventory['portableSha256'] == audit['portableSha256'], 'Different portable ZIP')
    with archive(raw) as portable:
        data = portable.read(prefix + '/' + NOTICES)
    require(digest(data) == inventory['installed'][NOTICES]['sha256'] == audit['noticesSha256'],
            'Different installed archive')
    with archive(data) as notices:
        require(notices.read('portable.spdx.json') == spdx and digest(spdx) == audit['spdxSha256']
                and digest(notices.read('manifest.json')) == audit['manifestSha256'], 'Different notice records')
        manifest, members = observations(notices, json.loads(spdx), inventory['projectLicenseEvidence']['documentGrant'])
    require(manifest['platform'] == platform and manifest['revision'] == REVISION, 'Different platform')
    packages = {}
    for name, row in manifest['packages'].items():
        for path in row['notices']:
            members[path]['packages'].append(name)
        packages[name] = decision(name, row, platform, members, sheets)
        if 'archiveSha256' in row:
            sources[name].append((row, members))
    for path in manifest['notices']:
        entry = members[path]
        require(entry['packages'] or entry.get('fonts') or entry.get('inGuide'), 'Unassigned notice ' + path)
    return dict(msiSha256=audit['msiSha256'], noticesSha256=digest(data), licenseConcluded=UNKNOWN,
                packages=packages, members=members)


def review(archives, sheets):
    sources = defaultdict(list)
    targets = {arch: collect(archives, arch, sheets, sources) for arch in TARGETS}
    folders = {'inputs/artifacts/rust/assessment-cache/registry/cache/reviewed',
               'inputs/artifacts/rust/gui-source-inputs', 'inputs/artifacts/rust/realtime-sources'}
    wanted = {name.replace(' v', '-') + '.crate': name for name in sources}
    with archive(original_bytes(archives, 'windows-x64-sources')) as kit, kit.open('windows-x64-sources.tar') as raw:
        with tarfile.open(fileobj=raw, mode='r|') as bundle:
            for item in bundle:
                folder, _, filename = item.name.rpartition('/')
                if folder in folders and filename in wanted:
                    name = wanted.pop(filename)
                    require(item.isfile(), 'Unexpected kit member')
                    verify_crate(name, bundle.extractfile(item).read(), sources[name])
    require(not wanted, 'Missing kit sources')
    for target in targets.values():
        members = target['members']
        for path, row in members.items():
            if path.startswith('source-notices/'):
                require({r['package'] for r in row.get('ranges', [])} == set(row['packages']),
                        'Unmatched source owner ' + path)
        target['counts'] = dict(members=len(members), ranges=sum(len(m.get('ranges', [])) for m in members.values()),
                                pluralDisclaimer=sum(m.get('pluralDisclaimer', False) for m in members.values()),
                                spdxLines=sum(len(m.get('spdxLines', [])) for m in members.values()),
                                observations=Counter(t for m in members.values() for t in m['observed']),
                                decisions=Counter(p['basis'] for p in target['packages'].values()))
    return dict(revision=REVISION, worksheets=WORKSHEETS, targets=targets, distributionApproved=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    for name in WORKSHEETS:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    sheets = {name: json.loads(checked(getattr(args, name), sha)) for name, sha in WORKSHEETS.items()}
    with ExitStack() as stack:
        archives = args.archives
        if archives.is_file():
            archives = zipfile.Path(stack.enter_context(zipfile.ZipFile(archives)), 'archives/')
        print(json.dumps(review(archives, sheets), sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
