"""Issue a separate SPDX review of the two immutable 0caf8165 installers."""
import argparse
from collections import Counter
import io
import json
from pathlib import Path, PurePosixPath
import sys
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebuild_imports as rebuild
from rebuild_imports import REVISION, STARTER, checked, digest

IMPORTS = 'a669a8ec018df80286693495e934f51bdbc5892ec120a3e770eba2b8461c1bb9'
EDITOR = 'immich-folder-watch.exe'
WORKER = 'immich-folder-watch-worker.exe'
NOTICES = 'third-party-notices.zip'
PROJECT = 'AGPL-3.0-only'
UNKNOWN = 'NOASSERTION'
COMPILERS = {STARTER: 'prototype-worker/launcher-compiler.json',
             EDITOR: 'prototype-desktop/compiler.json', WORKER: 'prototype-worker/build.json'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def archive(data):
    return ZipFile(io.BytesIO(data))


def receipt(exe):
    return exe.removesuffix('.exe') + '-compiler.json'


def find_grants(notices, spdx, permission):
    """Compare selected full grant texts. Their presence does not license a whole member."""
    def norm(text):
        return ' '.join(text.split())

    ring = notices.read('crates/ring-0.17.14/build.rs').decode()
    sqlite = notices.read('crates/libsqlite3-sys-0.40.0/sqlite3/sqlite3.h').decode()
    isc = norm(ring[ring.index('Permission'):ring.index('//!')].replace('//', ''))
    blessing = norm(sqlite[sqlite.index('The author'):sqlite.index('give.') + 5].replace('**', ''))
    require(digest(isc.encode()) == '4829cc8e654be69dd1edcebedbda21758a239c230e38f532d6bf4b0adc1a0427'
            and digest(blessing.encode()) == 'e013aba031f1bc725615f99a72eb37aa16bb17a754b41328fe4e7dae3a21a15e',
            'Changed ISC or SQLite text')
    granit = notices.read('crates/granit-parser-2.2.0/LICENSE')
    ref = 'LicenseRef-GranitParserNotice-' + digest(granit)
    require(any(row['licenseId'] == ref and row['extractedText'] == granit.decode()
                for row in spdx['hasExtractedLicensingInfos']), 'Different Granit notice')
    manifest = json.loads(notices.read('manifest.json'))
    hashes = manifest['notices']
    names = notices.namelist()
    require(len(names) == len(set(names)) and set(names) == hashes.keys() | {
        'portable.spdx.json', 'NOTICE.txt', 'manifest.json'}, 'Unexpected notice archive members')
    matches = {}
    for name in names:
        data = notices.read(name)
        if name in hashes:
            require(digest(data) == hashes[name], 'Different notice ' + name)
        text = data.decode(errors='replace')
        found = []
        if norm(permission) in norm(text):
            found.append('LicenseRef-FSF-Verbatim')
        if isc in norm(text.replace('//', '')):
            found.append('ISC')
        if blessing in norm(text.replace('**', '')):
            found.append('blessing')
        if data == granit:
            found.append(ref)
        if found:
            matches[name] = dict(sha256=digest(data), observed=found)
    return manifest, matches, ref


def notice_matches(notices, spdx, permission):
    manifest, matches, ref = find_grants(notices, spdx, permission)
    counts = Counter(grant for row in matches.values() for grant in row['observed'])
    require(counts == {'LicenseRef-FSF-Verbatim': 4, 'ISC': 43, 'blessing': 138, ref: 1},
            'Review changed notice text matches')
    return manifest, matches


def programs(compiler, files, manifest, target, images):
    results = {}
    for exe, path in COMPILERS.items():
        name = receipt(exe)
        raw = files[name]
        data = json.loads(raw)
        entry = manifest['programs'][exe]
        require(entry['compilerReceipt'] == name and digest(raw) == entry['compilerReceiptSha256']
                and raw == compiler.read(path) and data['revision'] == REVISION and data['target'] == target,
                'Unmatched compiler receipt ' + name)
        image = compiler.read(str(PurePosixPath(path).with_name(exe)))
        require(image == files[exe] and digest(image) == entry['sha256']
                == data['executableSha256' if exe == EDITOR else 'sha256'], 'Different executable ' + exe)
        if exe == STARTER:
            require(images[exe]['sha256'] == entry['sha256'] and
                    images[exe]['sourceSha256'] == data['sourceSha256'] == entry['sourceSha256'],
                    'Different starter rebuild')
        else:
            units = data['compilerUnits']
            require(units['binary'] == exe and units['target'] == target
                    and units['nativeBuildDirectives'] == entry['nativeBuildDirectives'],
                    'Different compiler units')
        results[name] = dict(sha256=digest(raw), executableSha256=digest(image), size=len(raw),
                             fields=sorted(data), units=len(data.get('compilerUnits', {}).get('units', [])),
                             imports=entry['imports'], nativeBuildDirectives=entry.get('nativeBuildDirectives', {}))
    return results


def revise(document, portable, inventory, files):
    """Apply the review only after authenticating the exact archived inputs and rebuild."""
    package, = document['packages']
    root, = [p for p in portable['packages'] if p['SPDXID'] == 'SPDXRef-PortablePackage']
    require(root['versionInfo'] == inventory['revision'] == REVISION
            and root['licenseDeclared'] == inventory['projectLicenseEvidence']['license']
            == inventory['installerAction']['license'] == PROJECT
            and package['licenseDeclared'] == package['licenseConcluded'] == UNKNOWN
            and package['checksums'] == [dict(algorithm='SHA256', checksumValue=inventory['msiSha256'])],
            'Different project declaration or package')
    unresolved = {f['fileName']: f for f in document['files'] if f['licenseConcluded'] == UNKNOWN}
    names = {NOTICES, *COMPILERS, *map(receipt, COMPILERS)}
    require(len(unresolved) == len(names) == sum(f['licenseConcluded'] == UNKNOWN for f in document['files']),
            'Different unresolved file set')
    rows = {}
    for name in names:
        item = inventory['installed'][name]
        row = unresolved.get('./' + item['directory'] + '/' + name)
        require(row and [c['checksumValue'] for c in row['checksums'] if c['algorithm'] == 'SHA256']
                == [digest(files[name])] == [item['sha256']], 'Different installed file ' + name)
        rows[name] = row
    for exe in COMPILERS:
        rows[receipt(exe)].update(licenseConcluded='NONE', licenseInfoInFiles=['NONE'], copyrightText='NONE',
            licenseComments='Generated build facts only. No separate license found. '
                            'This finding does not cover the recorded executable or its inputs.')
        document['relationships'].append(dict(spdxElementId=rows[receipt(exe)]['SPDXID'],
            relationshipType='DOCUMENTATION_OF', relatedSpdxElement=rows[exe]['SPDXID']))
    rows[STARTER].update(licenseConcluded=PROJECT,
        licenseComments='First-party starter at ' + REVISION + '. Identical single-object rebuild with '
                        'generated OS imports. Preserve the MIT notice for Rust contributions. '
                        'Original SDK use requires separate review.')
    for exe in (EDITOR, WORKER):
        rows[exe]['licenseComments'] = (
            'Project code is AGPL-3.0-only. Review linked native and Rust contributions, '
            'including CRT startup code, separately from dynamic Windows imports.')
    rows[NOTICES]['licenseComments'] = (
        'Mixed grants for notices, source excerpts, license texts and a patch. '
        'CC0-1.0 applies to the embedded SPDX data. Selected matches are recorded separately.')
    package.update(licenseDeclared=PROJECT, licenseInfoFromFiles=[UNKNOWN],
        licenseComments='The repository and portable package declare AGPL-3.0-only for the project. '
                        'The editor, worker and mixed notice archive remain unresolved. '
                        'No complete list of licenses found in all files is asserted.')
    document['creationInfo'] = dict(created='2026-12-19T21:08:00Z', creators=['Tool: IFW MSI license review'])
    document['documentNamespace'] += '-review-' + digest(encode(document))


def review(directory, arch, imports):
    target = rebuild.TARGETS[arch]
    images = imports['targets'][target]['images']
    prefix = 'immich-folder-watch-windows-' + arch
    final = 'private-rust-msi-' + arch + ('-experimental' if arch == 'arm64' else '')
    with archive(rebuild.original_bytes(directory, final)) as package:
        msi = digest(package.read('prototype.msi'))
        companion = package.read('companion.zip')
    with archive(companion) as original:
        inventory = json.loads(original.read('inventory.json'))
        document = json.loads(original.read('installer.spdx.json'))
        spdx = original.read('portable.spdx.json')
    require(inventory['msiSha256'] == msi and inventory['installerAction']['sha256']
            == images[rebuild.GUARD]['sha256'], 'Different MSI or guard')
    with archive(rebuild.original_bytes(directory, 'windows-payload-' + arch)) as payload:
        raw = payload.read(prefix + '.zip')
    require(digest(raw) == inventory['portableSha256'], 'Different portable archive')
    with archive(raw) as portable:
        files = {name: portable.read(prefix + '/' + name)
                 for name in (NOTICES, *COMPILERS, *map(receipt, COMPILERS))}
    portable_doc = json.loads(spdx)
    with archive(files[NOTICES]) as notices:
        require(notices.read('portable.spdx.json') == spdx, 'Different portable SPDX')
        manifest, matches = notice_matches(notices, portable_doc, inventory['projectLicenseEvidence']['documentGrant'])
    require(manifest['platform'] == 'windows-' + arch and manifest['revision'] == REVISION, 'Different platform')
    with archive(rebuild.original_bytes(directory, 'windows-compiler-' + arch)) as compiler:
        evidence = programs(compiler, files, manifest, target, images)
    revise(document, portable_doc, inventory, files)
    report = dict(revision=REVISION, target=target, msiSha256=msi, companionSha256=digest(companion),
                  importsSha256=IMPORTS, reviewedSpdxSha256=digest(encode(document)), receipts=evidence,
                  noticeArchiveSha256=digest(files[NOTICES]), verifiedNotices=len(manifest['notices']),
                  selectedTextMatches=matches, fileConclusions=Counter(f['licenseConcluded'] for f in document['files']))
    return document, report


EVIDENCE = {
    'embedded.json': 'e6bfb16dfea38a19a0bfc8e144903315a4bbaa9486fe0ee1cee4247551c025cc',
    'terms.json': '5d0f044a3870fa05871f481dfbb8071d96d3644cf3d1b2cea6d5d99656704426',
}


def observations(document, report, embedded, terms):
    """Record actual text separately from the conclusions for the linked programs."""
    require(embedded['msiSha256'] == report['msiSha256'] == terms['msiSha256'], 'Different installer')
    rows = {PurePosixPath(row['fileName']).name: row for row in document['files']}
    for name in (EDITOR, WORKER, NOTICES):
        row = rows[name]
        if name == NOTICES:
            fingerprint = terms['noticesSha256']
        else:
            image = embedded['files'][name]
            fingerprint = image['sha256']
            require(image['installerId'] == row['SPDXID'], 'Different installer identifier')
        require(row['licenseConcluded'] == UNKNOWN and
                [c['checksumValue'] for c in row['checksums'] if c['algorithm'] == 'SHA256'] == [fingerprint],
                'Different reviewed file ' + name)
    fonts = embedded['files'][EDITOR]['components']
    require(len(fonts) == 5 and all(any('SIL Open Font License, Version 1.1' in line
                                        for line in font['description']) for font in fonts.values()),
            'Missing font license')
    rows[EDITOR]['licenseInfoInFiles'] = ['OFL-1.1']
    rows[EDITOR]['licenseComments'] += ' OFL-1.1 identifies five embedded Noto font notices only.'
    rows[WORKER]['licenseComments'] += (' The license and copyright words occur in the RFC 7932 dictionary.'
                                        ' They supply no permission for the program.')
    rows[NOTICES]['licenseComments'] += (
        f" Traced {terms['counts']['members']} members. Assess copying of IETF excerpts, ABNF, data and prose"
        " separately from the license of each complete source package.")
    package, = document['packages']
    package['licenseComments'] += (
        ' Treat separately packaged documentation and the linked images according to their respective terms.'
        ' No permission for static VC code is inferred from OS imports or alternative builds.')
    document['creationInfo']['created'] = '2026-12-19T21:38:00Z'
    document['documentNamespace'] = document['documentNamespace'].rsplit('-review-', 1)[0] + '-terms-' + digest(encode(document))
    report.update(evidenceSha256=EVIDENCE, reviewedSpdxSha256=digest(encode(document)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('imports', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--evidence', type=Path, help='Directory with both authenticated text reports')
    args = parser.parse_args()
    imports = json.loads(checked(args.imports, IMPORTS))
    results = {arch: review(args.archives, arch, imports) for arch in rebuild.TARGETS}
    require(results['x64'][1]['selectedTextMatches'] == results['arm64'][1]['selectedTextMatches'],
            'Recheck architecture-specific grants')
    if args.evidence:
        embedded, terms = [json.loads(checked(args.evidence/name, value))['targets']
                           for name, value in EVIDENCE.items()]
        for arch, (document, report) in results.items():
            observations(document, report, embedded[report['target']], terms[arch])
    args.output.mkdir()
    for arch, (document, evidence) in results.items():
        (args.output / (arch + '.spdx.json')).write_bytes(encode(document))
        (args.output / (arch + '.review.json')).write_bytes(encode(evidence))


if __name__ == '__main__':
    main()
