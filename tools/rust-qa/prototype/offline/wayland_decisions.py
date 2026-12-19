"""Reconcile Wayland source grants with the two Linux kits, packaged notices and portable SPDX."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tarfile
import tomllib
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_link_evidence as links
    import cargo_link_inputs
    import notice_excerpt_index
    from cargo_readme import canonical, check_lock, file_hashes, native, require, sha
finally:
    sys.path.pop(0)


CORE = 'wayland-client v0.31.15'
BASE = 'wayland-protocols v0.32.13'
EXPERIMENTAL = 'wayland-protocols-experimental v20250721.0.1'
MISC = 'wayland-protocols-misc v0.3.12'
PLASMA = 'wayland-protocols-plasma v0.3.12'
WLR = 'wayland-protocols-wlr v0.3.12'
TARGETS = {'linux-x64': 'x86_64', 'linux-arm64': 'aarch64-experimental'}
ARCHIVES = {
    CORE: 'e3c36a0f861ad76d0901f2800b46321410d9f73f2ea88aac0650d86c32688073',
    BASE: '23d0c813de3daa2ed6520af85a3bd49b0e722a3078506899aa9686fea58dc4b6',
    EXPERIMENTAL: '40a1f863128dcaaec790d7b4b396cc9b9a7a079e878e18c47e6c2d2c5a8dcbb1',
    MISC: '6e9567599ef23e09b8dad6e429e5738d4509dfc46b3b21f32841a304d16b29c8',
    PLASMA: '2b6d8cf1eb2c1c31ed1f5643c88a6e53538129d4af80030c8cabd1f9fa884d91',
    WLR: 'eb04e52f7836d7c7976c78ca0250d61e33873c34156a2a1fc9474828ec268234',
}
HPND = 'HPND-sell-variant'
LGPL = 'LGPL-2.1-or-later'
XML_TERMS = {
    CORE: {'MIT': 1}, BASE: {'MIT': 49, HPND: 5}, EXPERIMENTAL: {'MIT': 2},
    MISC: {'MIT': 3, LGPL: 1}, PLASMA: {'MIT': 1, HPND: 1, LGPL: 17, 'MIT-CMU': 10, 'BSD-3-Clause': 1},
    WLR: {'MIT': 4, HPND: 6},
}
# Reviewed permission and disclaimer bodies, after case and whitespace normalization.
INLINE = {
    'abb345952b84d7de8c42b680f36772e3cfdc7551e2ea6e2a10c693e4c3964c98': 'MIT',
    '56959050891f7b737ac4e803051170c7197f02df73d80bd9a78d968e305bf558': 'MIT',
    'f260dfe37bd3edccc3da1d85943ace2e1e01970086da4a3281bb5032f6ee6bd4': HPND,
}
KDE = 'crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/'
WESTON = 'repository/rust/audit/notices/weston-1.5.0-COPYING'
NOTICE_HASH = '62cedc4a534c03a36e36e1ee59a0d75d59298987509704b65e035fee0a8941fe'
COPYRIGHT_HASH = 'a88340ad21f681c3fc46b68ca18b9f5b28c740774779293102f505d05bd3b91b'
SCANNER_HASH = '0504fcc17edfa4b8d934db7014d26f6d937d8ba2c1368122fa117556a0d3e556'


def archive_names(revision):
    cache = (native.PROJECTED_CACHE if native.projected_sources(revision)
             else 'artifacts/rust/assessment-cache/registry/cache/reviewed/')
    return {cache + k.replace(' v', '-') + '.crate': k for k in ARCHIVES}


def source_kit(archive, label, rows, revision):
    """Read only the six locked archives from the authenticated source kit, without extracting files."""
    names = archive_names(revision)
    result = {}
    with ZipFile(archive('rust-linux-inputs-' + label)) as kit:
        trees = json.loads(links.get(kit, 'combined-profile/runs/candidate/source-trees.json'))
        require(kit.namelist().count('candidate/originals.tar') == 1, 'Expected one source TAR')
        with kit.open('candidate/originals.tar') as raw, tarfile.open(fileobj=raw, mode='r|') as inputs:
            for item in inputs:
                if item.name not in names:
                    continue
                key = names[item.name]
                prefix = key.replace(' v', '-')
                require(item.isfile() and item.size < 8 << 20 and key not in result, 'Unexpected source ' + key)
                data = inputs.extractfile(item).read()
                require(sha(data) == ARCHIVES[key] == rows[key]['archiveSha256']
                        and trees[prefix] == rows[key]['compilerTree'], 'Different source ' + key)
                files = native.unpack(data, prefix)
                file_hashes(files, trees[prefix], ARCHIVES[key])
                result[key] = files
    require(result.keys() == ARCHIVES.keys(), 'Missing original Wayland archive')
    return result


def inline_terms(notice):
    start = re.search(r'Permission (?:is hereby|to use)', notice, re.I)
    body = ' '.join(notice[start.start():].lower().split()) if start else ''
    digest = sha(body.encode())
    require(digest in INLINE, 'Unreviewed XML permission or disclaimer')
    return INLINE[digest]


def xml_grant(path, data, copyrights):
    info = native.source_notices.audit.protocol_record(data)
    require(info is not None, 'Expected protocol XML')
    notice = info['copyright']
    if not notice:
        require(path == KDE + 'src/protocols/fullscreen-shell.xml'
                and sha(data) == 'ed7ded0629f9f05adb9326a378258255d623522b85ec4d47c787742da7fd5c7c',
                'Unreviewed protocol without attribution')
        return dict(license=HPND, text=WESTON)
    copyrights[path] = sha(notice.encode())
    if info['licenseIds']:
        require(len(info['licenseIds']) == 1, 'Multiple protocol grants')
        term = info['licenseIds'][0]
        require(term in XML_TERMS[PLASMA] and term != HPND, 'Unreviewed XML license identifier')
        return dict(license=term, text=KDE + 'LICENSES/' + term + '.txt')
    return dict(license=inline_terms(notice), text=path)


def scanner_paths(key, files):
    root = files['src/lib.rs']
    if key == CORE:
        require(all(root.count(b'wayland_scanner::' + name + b'!("wayland.xml")') == 1 for name in
                    [b'generate_interfaces', b'generate_client_code']), 'Changed core scanner calls')
        return {'wayland.xml'}
    # Follow the module declarations. The experimental crate has an unused src/xx.rs.
    modules = re.findall(rb'(?m)^(?:pub )?mod (\w+);', root)
    sources = [root, *(files['src/' + name.decode() + '.rs'] for name in modules)]
    require(b'protocol_macro' in modules and
            b'wayland_scanner::generate_client_code!($path)' in files['src/protocol_macro.rs'],
            'Changed Wayland protocol macro')
    return {path.decode().removeprefix('./') for data in sources
            for path in re.findall(rb'wayland_protocol!\(\s*"([^"]+\.xml)"', data)}


def additional_terms(key, files, evidence, notices):
    """The build scripts, CI and test sources in Plasma have their own SPDX lines."""
    tagged = {}
    for path, data in files.items():
        if path.endswith('.xml'):
            continue
        identifiers = re.findall(rb'SPDX-License-Identifier:[ \t]*([^\r\n]+)', data)
        if not identifiers:
            continue
        require(path in evidence and len(identifiers) == 1, 'Unreviewed auxiliary source ' + path)
        term = identifiers[0].decode().strip()
        item = evidence[path]
        require(item['observedSpdxLines'] == [term] and KDE + 'LICENSES/' + term + '.txt' in notices,
                'Different auxiliary license or missing text')
        excerpts = native.source_notices.excerpt_members(item, data)
        require(len(excerpts) == 1 and all(notices.get(p) == sha(block) and identifiers[0] in block
                                            for p, block in excerpts.items()), 'Missing auxiliary source notice')
        tagged[path] = term
    expected = {'BSD-3-Clause': 5, 'CC0-1.0': 2} if key == PLASMA else {}
    require(tagged.keys() == evidence.keys() and Counter(tagged.values()) == expected, 'Changed auxiliary scope')
    return tagged


def verify_backup(files):
    # The experimental archive also retains a stale merge file outside the scanner graph.
    xml = 'protocols/xx-input-method/xx-input-method-v2.xml'
    block = re.compile(rb'<copyright>.*?</copyright>', re.S)
    original = block.findall(files[xml])
    require(len(original) == 1 and block.findall(files[xml + '.orig']) == original,
            'Changed experimental backup attribution')


def inspect(key, files, row, copyrights):
    prefix = 'crates/' + key.replace(' v', '-') + '/'
    for filename in ['Cargo.toml', 'Cargo.toml.orig']:
        package = tomllib.loads(files[filename].decode())['package']
        require(package['name'] + ' v' + package['version'] == key and package['license'] == 'MIT'
                and 'license-file' not in package, 'Changed declaration ' + key)
    require(sha(files['LICENSE.txt']) == '1cb6f4dee8c649f175736380495f0af0c753c87f22d50931692968bb24bf2161',
            'Changed Wayland MIT license')
    if key == EXPERIMENTAL:
        verify_backup(files)
    grants = {prefix + path: xml_grant(prefix + path, data, copyrights)
              for path, data in files.items() if path.endswith('.xml')}
    terms = Counter(g['license'] for g in grants.values())
    require(grants == row['grants'] and terms == XML_TERMS[key]
            and all(g['text'] in row['notices'] for g in grants.values()), 'Changed XML grant or notice path')
    paths = sorted(prefix + path for path in scanner_paths(key, files))
    require(set(paths) <= grants.keys(), 'Scanner path missing from original XMLs')
    other = additional_terms(key, files, row['files'], row['notices'])
    expression = ' AND '.join(['MIT', *sorted((terms.keys() | set(other.values())) - {'MIT'})])
    return dict(sourceLicense=expression, archiveSha256=ARCHIVES[key], compilerTree=row['compilerTree'],
                xml=grants, scannerPaths=paths, auxiliary=other, targets=sorted(row['targets']))


def sources(crates, rows):
    copyrights = {}
    result = {k: inspect(k, files, rows[k], copyrights) for k, files in crates.items()}
    scans = sorted(path for record in result.values() for path in record['scannerPaths'])
    require(sha(('\n'.join(scans) + '\n').encode()) == SCANNER_HASH, 'Changed XML scanner paths')
    require(sha(canonical(copyrights) + b'\n') == COPYRIGHT_HASH, 'Different XML attributions')
    notices = {}
    by_prefix = {k.replace(' v', '-'): files for k, files in crates.items()}
    for row in rows.values():
        for path, digest in row['notices'].items():
            require(notices.setdefault(path, digest) == digest, 'Conflicting notice ' + path)
            if path.startswith('crates/'):
                _, owner, filename = path.split('/', 2)
                require(sha(by_prefix[owner][filename]) == digest, 'Changed crate notice ' + path)
    require(sha(canonical(notices) + b'\n') == NOTICE_HASH, 'Changed Wayland notice set')
    return result, notices


def verify_spdx(document, parents, rows):
    """Match each XML to exactly one Cargo owner and the full license text for its portion."""
    protocols = {path: (parents[key], grant, row['notices'][path]) for key, row in rows.items()
                 for path, grant in row['grants'].items()}
    entries = [p for p in document['packages'] if p['SPDXID'].startswith('SPDXRef-Protocol-')]
    require(len(entries) == len(protocols) and {e['name'] for e in entries} == protocols.keys(),
            'Missing or repeated protocol')
    children = {}
    for entry in entries:
        parent, grant, digest = protocols[entry['name']]
        require(entry['licenseConcluded'] == grant['license']
                and entry['licenseComments'] == 'Original licensing text: ' + grant['text']
                and entry['checksums'] == [dict(algorithm='SHA256', checksumValue=digest)],
                'Changed SPDX protocol ' + entry['name'])
        children[entry['SPDXID']] = parent
    edges = [(e['relatedSpdxElement'], e['spdxElementId']) for e in document['relationships']
             if e['relationshipType'] == 'CONTAINS' and e['relatedSpdxElement'] in children]
    require(len(children) == len(entries) and sorted(edges) == sorted(children.items()),
            'Wrong SPDX protocol owner')


def package(archive, platform, report, rows, notices):
    revision = report['revision']
    receipt, files = links.portable(archive, platform, revision)
    packages, manifest, parents, executables, edges = links.dependencies(files, platform, revision, receipt, report)
    members = links.members(files['third-party-notices.zip'])
    verify_spdx(json.loads(members['portable.spdx.json']), parents, rows)
    # The libbacklight-specific second part of COPYING applies to a different file.
    main, separator, _ = members[WESTON].decode().partition('For libbacklight.c:')
    require(separator and inline_terms(main) == HPND, 'Different Weston terms')
    require(all(sha(members[path]) == digest for path, digest in notices.items()), 'Changed portable notices')
    for key, row in rows.items():
        record = packages[key]
        pin = report['openCargo'][key]['manifestRowSha256'][platform]
        require(links.notices.manifest_row_sha256(record) == pin and record['licenseDeclared'] == 'MIT'
                and record['reviewedTopLevelLicense'] == 'MIT' and record['compilerTree'] == row['compilerTree']
                and record['protocolGrants'] == row['grants'] and set(record['notices']) == row['notices'].keys()
                and record.get('sourceAttributions', {}) == {
                    path: dict(sha256=item['sha256'], ranges=item['ranges']) for path, item in row['files'].items()},
                'Changed packaged input ' + key)
    target = TARGETS[platform].removesuffix('-experimental') + '-unknown-linux-gnu'
    for role in ('worker', 'desktop'):
        app, _, units = links.program_receipt(files, revision, target, role, manifest, executables, None)
        program = manifest['programs'][app['exe']]['cargo']
        for key in rows:
            selected = [u for u in units['units'] if u['package'] == key]
            if role == 'worker':
                require(not selected and key not in program, 'Unexpected Wayland worker dependency')
                continue
            links.roles_for(selected, program[key], edges, parents[key], executables[app['exe']]['SPDXID'], target)
            expected = [] if key == CORE else ['client', 'wayland-client']
            if key == BASE:
                expected += ['unstable', 'staging']
            require(all(sorted(u['features']) == sorted(expected) for u in selected),
                    'Different Wayland features ' + key)
    return sha(files['third-party-notices.zip'])


def review(verified, worksheet, revision, digest):
    raw = worksheet.read_bytes()
    notice_excerpt_index.index(raw, revision, digest)
    report = json.loads(raw)
    rows = {k: v for k, v in report['fileReview'].items() if v['grants']}
    require(rows.keys() == ARCHIVES.keys(), 'Review changed Wayland package set')
    lock = cargo_link_inputs.manifest(revision, 'rust/desktop/Cargo.lock')['package']
    for key, row in rows.items():
        check_lock(key, ARCHIVES[key], lock)
        require(row['targets'].keys() == TARGETS.keys() and row['selected'] == report['openCargo'][key]['declared']
                == 'MIT', 'Different Wayland source selection')
    archive, used = links.notices.originals(verified, revision)
    records, packages = {}, {}
    for platform, label in TARGETS.items():
        crates = source_kit(archive, label, rows, revision)
        current, notices = sources(crates, rows)
        require(not records or records == current, 'Different Linux source evidence')
        records = current
        packages[platform] = package(archive, platform, report, rows, notices)
        name = 'rust-portable-' + label
        require(used[name] == report['archives'][name], 'Different portable archive')
    candidate = dict(revision=revision, worksheetSha256=digest, matched={t: len(records) for t in TARGETS},
                     noticesSha256=packages, archives=used)
    return dict(records=records, candidate=candidate, files=sum(r['compilerTree']['files'] for r in records.values()),
                noticeSetSha256=NOTICE_HASH, scannerPathsSha256=SCANNER_HASH, copyrightsSha256=COPYRIGHT_HASH)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--sha256', required=True, dest='digest')
    parser.add_argument('--worksheet', required=True, type=Path)
    parser.add_argument('verified', type=Path)
    print(json.dumps(review(**vars(parser.parse_args())), indent=2, sort_keys=True))
