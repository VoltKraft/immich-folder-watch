"""Reproduction of complete non-Apache standalone notices accompanying both private installers."""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tomllib
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import isc, original, payload, template_copies, visible
from license_review import NOTICES, UNKNOWN, archive, checked, digest, encode, require
from notice_documents import AUDIT, BOOST, UNICODE, UNLICENSE, font_notices, mit_template
from paired_rights import CURRENT, REPORTS, ROOT

INDEX = {'x64': 'b5221a2df79cdec58f7298166dd7c60863dcfca849d5befa0b3daeca370eb912',
         'arm64': '0a9a7aa3e66a88730d256377e51340fabc502c0b1f4f24e3a1704031dd5ba915'}
EXCLUDE = {'Apache-2.0', 'Apache reference', 'selected member', 'collection', 'composite', 'Rust credits'}
MIT = 'fe2a9817987f862eaced948f0468c7f51d2fedfc48c5c505b246a49a3870e9a5'
OFL = '1d361a8f8e8ce6e68457dcd93fb56e162e6baa3bbb7e7573a290d44399f6b57e'
FONTS = 'b40e0c3dbb3aeb5767757253d0120712deff082d1e73fb3a0343c113e1bc4ed4'


def compact(raw):
    return ' '.join(raw.decode().split())


def authorities(inputs):
    def page(name):
        return visible((inputs / name).read_bytes()).replace('“', '"').replace('”', '"')

    osi = page('mitosi')
    require('Opensource.org is not the author of any of the licenses reproduced on this site.' in osi,
            'Check OSI scope')
    start = osi.index('Permission is hereby granted, free of charge')
    end = 'OTHER DEALINGS IN THE SOFTWARE.'
    body = osi[start:osi.index(end, start) + len(end)]
    require(digest(body.encode()) == MIT, 'Different MIT reference')
    xorg = ' '.join(page('xorg').replace('*', '').split())
    require('The X.Org Foundation has chosen the following format of the MIT License' in xorg
            and body.replace('permission notice', 'permission notice (including the next paragraph)') in xorg,
            'Missing X.Org reference')
    unlicense = page('dedication')
    require('The Unlicense is a template for disclaiming' in unlicense
            and compact(checked(inputs / 'unlicense', UNLICENSE)) in unlicense, 'Changed dedication')
    ofl = compact(checked(inputs / 'ofl', OFL))
    return dict(mit=body, zlib=page('zlib'), isc=isc((inputs / 'isc').read_bytes()),
                ofl=ofl[ofl.index('SIL OPEN FONT LICENSE Version'):],
                boost=checked(inputs / 'bsl', BOOST), unicode=checked(inputs / 'unicode', UNICODE))


def mit(raw, reference, group):
    if raw.startswith(b'/*'):
        raw = b'\n'.join(line.removeprefix(b' *') for line in raw.splitlines()[1:-1])
    require(mit_template(raw, reference) == group, 'Different MIT conditions')
    prefix = compact(raw).partition('Permission is hereby granted')[0].strip()
    title, marker, credit = prefix.partition('Copyright')
    require(title.strip() in ('', 'MIT License', 'The MIT License (MIT)'), 'Extra MIT text')
    return dict(title=title.strip(), attribution=marker + credit,
                basis='MIT associated documentation and mandatory inclusion of notices')


def treatment(path, data, group, refs, copies):
    if group.startswith('MIT'):
        return mit(data, refs['mit'], group)
    if group.startswith('BSD-') or group == 'ZPL-2.1':
        body = ' '.join(compact(data).replace('//', '').split())
        article = 'accompanying' if group == 'ZPL-2.1' else 'above'
        require(f'Redistributions in binary form must reproduce the {article} copyright notice' in body
                and 'following disclaimer' in body and 'documentation' in body, 'Missing binary condition')
        basis = 'Reproduce copyright, conditions and disclaimer in accompanying materials'
    elif group == 'Zlib':
        body = compact(data)
        require(body[body.index('This software'):] in refs['zlib']
                and 'may not be removed or altered from any source distribution.' in body, 'Different zlib text')
        basis = 'Preserve source notice unchanged under condition 3'
    elif group.startswith('Unicode-3.0'):
        head = b''.join(data.splitlines(keepends=True)[:39])
        require(re.sub(rb'1991-2023|2020-2024', b'1991-2026', head) == refs['unicode'], 'Different Unicode terms')
        basis = 'Unicode associated documentation and required notice, including IBM where present'
    elif group in {'ISC', '0BSD', 'LicenseRef-webpki-plural', 'LicenseRef-untrusted-0.9.0'}:
        variant = {'ISC': 'singular', '0BSD': '0BSD'}.get(group, 'plural')
        require(copies[variant][path] == digest(data), 'Different ISC wording')
        basis = 'ISC permission for the license text, preserve exact donor variant'
    elif group == 'BSL-1.0':
        require(data == refs['boost'], 'Different Boost notice')
        basis = 'Boost accompanying documentation and mandatory inclusion of entire statement'
    elif group == 'Unlicense':
        require(digest(data.replace(b'http://unlicense.org/', b'https://unlicense.org/')) == UNLICENSE,
                'Different dedication')
        basis = 'Unlicense publisher template for dedication'
    elif group == 'OFL with font credits':
        require(compact(data).endswith(refs['ofl']), 'Different SIL text')
        basis = 'OFL condition 2, preserve complete license and each accompanying font credit'
    else:
        require(group == 'MinGW public domain statement' and b'This file has no copyright assigned and is placed'
                b' in the Public Domain.' in data, 'Unreviewed standalone material')
        basis = 'MinGW express dedication of this file, keep full disclaimer'
    return dict(basis=basis)


def donor_for(sources, packages, name):
    package = packages[name]
    sha = package.get('sourceProjection', package)['archiveSha256']
    donor = sources.setdefault(name, dict(sha256=sha, members={}))
    require(sha == donor['sha256'], 'Different package archive')
    return donor


def associate(source, package, name, files, manifest):
    require(source.setdefault('declared', package['licenseDeclared']) == package['licenseDeclared'],
            'Different license declarations')
    credits = []
    for path in package['notices']:
        if path.startswith('crates/') and re.search('notice|authors|copyright', path.split('/')[-1], re.I):
            member = path.removeprefix('crates/')
        elif name == 'unicode-bidi v0.3.18' and path in (
                AUDIT + 'unicode-bidi-AUTHORS', AUDIT + 'unicode-bidi-COPYRIGHT'):
            member = 'unicode-bidi-0.3.18/' + path.removeprefix(AUDIT + 'unicode-bidi-')
        else:
            continue
        sha = digest(files[path])
        require(sha == manifest['notices'][path] == source['members'].setdefault(member, sha),
                'Different supporting credit')
        credits.append(path)
    return credits


def check_source(raw, donor):
    require(digest(raw) == donor['sha256'], 'Different donor')
    expected, seen = donor['members'], set()
    license_field = None
    with tarfile.open(fileobj=BytesIO(raw), mode='r|gz') as package:
        for member in package:
            if 'declared' in donor:
                parent, _, name = member.name.rpartition('/')
                if '/' not in parent and name == 'Cargo.toml':
                    require(member.isfile() and license_field is None, 'Unexpected Cargo manifest')
                    license_field = tomllib.loads(package.extractfile(member).read().decode())['package']['license']
                if re.search('notice|authors|copyright', name, re.I):
                    require(member.name in expected, 'Check accompanying notice ' + member.name)
            if member.name in expected:
                require(member.name not in seen and member.isfile()
                        and digest(package.extractfile(member).read()) == expected[member.name],
                        'Different donor document ' + member.name)
                seen.add(member.name)
    require(expected.keys() == seen, 'Missing donor document')
    if 'declared' in donor:
        require(license_field and license_field.replace('/', ' OR ') == donor['declared'],
                'Different Cargo declaration')


def check_kit(kit, sources):
    wanted = {name.replace(' v', '-') + '.crate': row for name, row in sources.items()}
    seen = set()
    with archive(kit) as source, source.open('windows-x64-sources.tar') as raw:
        with tarfile.open(fileobj=raw, mode='r|') as bundle:
            for item in bundle:
                filename = item.name.rsplit('/', 1)[-1]
                if filename in wanted:
                    require(filename not in seen and item.isfile(), 'Duplicate or non-file source')
                    check_source(bundle.extractfile(item).read(), wanted[filename])
                    seen.add(filename)
    require(seen == wanted.keys() and len(seen) == len(sources), 'Missing kit sources')


def select(target, files, packages, arch):
    rows = {}
    for key in ('cargoDocuments', 'repositoryDocuments'):
        for group, members in target[key].items():
            if group in EXCLUDE:
                continue
            for path in members:
                require(path not in rows, 'Overlapping treatments')
                owners = sorted(name for name, pkg in packages.items() if path in pkg['notices'])
                rows[path] = dict(group=group, sha256=digest(files[path]), packages=owners)
    require(digest(encode(rows)) == INDEX[arch], 'Changed document, credit or owner')
    return rows


def installed(archives, pins, arch, target, refs, sources):
    portable, inventory = payload(archives, CURRENT, pins, arch)
    require(inventory['msiSha256'] == target['msiSha256'], 'Different MSI')
    with archive(portable) as package:
        raw = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
    with archive(raw) as z:
        files = {path: z.read(path) for path in z.namelist()}
        require(len(files) == len(z.namelist()), 'Repeated ZIP path')
        copies = template_copies(z, refs['isc'])
    manifest = json.loads(files['manifest.json'])
    packages = manifest['packages']
    require(manifest['revision'] == CURRENT and manifest['platform'] == 'windows-' + arch
            and digest(encode(manifest['fonts'])) == FONTS, 'Wrong product or missing font credits')
    fonts = font_notices(files, manifest['fonts'])
    rows = select(target, files, packages, arch)
    mit_sources = {}
    for path, row in rows.items():
        require(manifest['notices'][path] == row['sha256'], 'Missing notice in manifest')
        row.update(treatment(path, files[path], row['group'], refs, copies))
        if 'attribution' in row:
            for name in row['packages']:
                pkg = packages[name]
                donor = donor_for(sources, packages, name)
                for credit in associate(donor, pkg, name, files, manifest):
                    row.setdefault('retain', []).append(credit)
                mit_sources[name] = donor['declared']
        if path.startswith('repository/'):
            source = CURRENT + ':' + path.removeprefix('repository/')
            require(files[path] == subprocess.check_output(['git', '--no-replace-objects', 'show', source], cwd=ROOT),
                    'Different repository document')
            row['gitSource'] = source
        else:
            name, = row['packages']
            donor = donor_for(sources, packages, name)
            member = path.removeprefix('crates/')
            require(member.startswith(name.replace(' v', '-') + '/')
                    and donor['members'].setdefault(member, row['sha256']) == row['sha256'], 'Wrong source')
            row['donorSha256'] = donor['sha256']
    return dict(msiSha256=inventory['msiSha256'], noticesSha256=digest(raw), licenseConcluded=UNKNOWN,
                documents=rows, mitPackageDeclarations=mit_sources,
                counts=Counter(r['group'] for r in rows.values()), fontCredits=fonts)


def review(archives, evidence, inputs):
    manifest = ROOT / f'docs/rust/candidate-{CURRENT[:8]}.sha256'
    pins = {name: sha for sha, name in (line.split() for line in manifest.read_text().splitlines())}
    with ZipFile(evidence) as transfer:
        raw = transfer.read('reports/composition.json')
    require(digest(raw) == REPORTS['composition'], 'Different original composition')
    refs = authorities(inputs)
    sources = {}
    targets = {arch: installed(archives, pins, arch, json.loads(raw)['targets'][arch], refs, sources)
               for arch in INDEX}
    kit = original(archives, f'windows-x64-sources-{CURRENT}.zip', pins)
    check_kit(kit, sources)
    return dict(revision=CURRENT, targets=targets, sourceKitSha256=digest(kit), sourceCrates=len(sources),
                compositionSha256=digest(raw), distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('inputs', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
