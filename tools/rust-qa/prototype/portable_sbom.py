"""Describe the actual programs, compiler inputs and original notices in a portable package."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

from package import NAMES, ROOT, TARGETS, WINDOWS_LAUNCHER, WINDOWS_LAUNCHER_SOURCE, linux_image

sys.path.insert(0, str(ROOT / 'tools/rust-qa/combined-profile'))
sys.path.insert(0, str(ROOT / 'tools/rust-qa/windows-imports'))
import notices
import sbom
from formats import AMD64, ARM64, pe_imports

SOURCE = 'https://github.com/VoltKraft/immich-folder-watch'
LICENSE = 'AGPL-3.0-only'
ROOT_ID = 'SPDXRef-PortablePackage'
FORMAT_SOURCE = 'tools/rust-qa/prototype/portable_sbom.py'
ROOT_PACKAGES = {NAMES[0]: 'immich-folder-watch-desktop', NAMES[1]: 'immich-folder-watch'}


def encoded(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()


def uses_package_inventory(revision):
    return bool(subprocess.check_output(['git', 'ls-tree', '--name-only', revision, '--', FORMAT_SOURCE], cwd=ROOT))


def program_inputs(stage, platform, revision):
    windows = platform.startswith('windows-')
    machine = ARM64 if platform == 'windows-arm64' else AMD64
    programs = {}
    for stem in NAMES:
        name = stem + ('.exe' if windows else '')
        filename = stem + '-compiler.json' if windows else 'compiler.json'
        raw = (stage / filename).read_bytes()
        receipt = json.loads(raw)
        target = TARGETS[platform]
        image = stage / name
        digest = sbom.sha(image.read_bytes())
        if windows:
            field = 'executableSha256' if stem == NAMES[0] else 'sha256'
            expected = receipt[field].lower()
            units = receipt['compilerUnits']
            imports = sorted({dll.lower() for dll in pe_imports(image, machine)})
        else:
            with image.open('rb') as binary:
                header = binary.read(20)
            if not linux_image(header, platform):
                raise ValueError(f'Wrong ELF architecture for {name}')
            expected = receipt['executables'][name]['sha256']
            units = receipt['compilerUnits'][name]
            imports = sorted(re.findall(r'\(NEEDED\).*?\[([^\]]+)\]', subprocess.check_output(
                ['readelf', '-d', image], text=True)))
            if imports != sorted(receipt['runtime'][name]['needed']):
                raise ValueError(f'ELF imports differ from the compiler receipt for {name}')
        if (receipt['revision'] != revision or receipt['target'] != target or expected != digest
                or units['binary'] != name or units['target'] != target or not imports):
            raise ValueError(f'Inconsistent program, compiler receipt or target for {name}')
        root = units['rootPackage']
        if (root.rsplit(' v', 1)[0] != ROOT_PACKAGES[stem] or
                [u['package'] for u in units['units'] if 'bin' in u['kinds'] and u['targetName'] == stem
                 and u['compiledFor'] == [target]] != [root]):
            raise ValueError(f'Compiler receipt does not identify the root package of {name}')
        inputs = {}
        for unit in units['units']:
            roles = set(unit['compiledFor'])
            if not roles or not roles <= {'host', target} or not unit['kinds']:
                raise ValueError(f'Unknown Cargo unit role in {name}')
            inputs.setdefault(unit['package'], set()).update(roles)
        programs[name] = dict(sha256=digest, compilerReceipt=filename, compilerReceiptSha256=sbom.sha(raw),
                              rootPackage=root, cargo={k: sorted(v) for k, v in inputs.items()},
                              imports=imports, nativeBuildDirectives=units['nativeBuildDirectives'])
    if windows:
        filename = Path(WINDOWS_LAUNCHER).stem + '-compiler.json'
        raw = (stage / filename).read_bytes()
        receipt = json.loads(raw)
        image = stage / WINDOWS_LAUNCHER
        imports = {dll.lower(): sorted(names) for dll, names in pe_imports(image, machine).items()}
        digest = sbom.sha(image.read_bytes())
        if (receipt['revision'] != revision or receipt['target'] != TARGETS[platform] or
                receipt['sha256'] != digest or receipt['imports'] != imports or
                sbom.sha(sbom.blob(revision, WINDOWS_LAUNCHER_SOURCE)) != receipt['sourceSha256']):
            raise ValueError('The standalone launcher differs from its compiler evidence')
        programs[WINDOWS_LAUNCHER] = dict(sha256=digest, source=WINDOWS_LAUNCHER_SOURCE,
                                         sourceSha256=receipt['sourceSha256'], compilerReceipt=filename,
                                         compilerReceiptSha256=sbom.sha(raw), imports=sorted(imports))
    return programs


def create(stage, platform, revision, baseline, destination):
    from portable_notices import assemble
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected the complete compiler source revision')
    programs = program_inputs(stage, platform, revision)
    keys = {key for info in programs.values() for key in info.get('cargo', {})}
    members, crates, fonts = assemble(platform, revision, keys, baseline)
    if crates.keys() != keys:
        raise ValueError('The notice inventory differs from the observed Cargo packages')
    name = 'immich-folder-watch-' + platform
    packages = [sbom.package(ROOT_ID, name, 'ARCHIVE', LICENSE)]
    packages[0]['versionInfo'] = revision
    edges = []
    grants = {}

    def edge(origin, relation, dest, comment=None):
        row = dict(spdxElementId=origin, relationshipType=relation, relatedSpdxElement=dest)
        if comment:
            row['comment'] = comment
        edges.append(row)

    for key, info in sorted(crates.items()):
        crate, version = key.rsplit(' v', 1)
        checksum = info.get('archiveSha256')
        # A checksum here identifies the original crate archive. sourceInfo records
        # any reconstruction or replacement used for compilation.
        transformed = info.get('verifiedReconstruction') or info.get('compilerTree', {}).get('transformations')
        origin = info.get('upstreamArchive', sbom.UNKNOWN)
        entry = sbom.package(sbom.ident('Cargo', key), crate, 'SOURCE', info['licenseDeclared'],
                             info['licenseConcluded'], sbom.UNKNOWN if transformed else origin,
                             None if transformed else checksum)
        entry.update(versionInfo=version, sourceInfo=info['sourceInfo'])
        packages.append(entry)
        for ref, grant in info.get('extractedLicenses', {}).items():
            if grants.setdefault(ref, grant) != grant:
                raise ValueError('Conflicting extracted license texts')
        for path, grant in sorted(info.get('protocolGrants', {}).items()):
            ident = sbom.ident('Protocol', path)
            protocol = sbom.package(ident, path, 'SOURCE', concluded=grant['license'], checksum=sbom.sha(members[path]))
            protocol['licenseComments'] = 'Original licensing text: ' + grant['text']
            packages.append(protocol)
            edge(entry['SPDXID'], 'CONTAINS', ident)
        if crate == 'granit-parser':
            ref, = (r for r in info['extractedLicenses'] if r.startswith('LicenseRef-GranitParserNotice-'))
            path = f'crates/granit-parser-{version}/LICENSE'
            grant = sbom.package(sbom.ident('Notice', path), path, 'SOURCE',
                                 concluded=ref, checksum=sbom.sha(members[path]))
            packages.append(grant)
            edge(entry['SPDXID'], 'CONTAINS', grant['SPDXID'])
        if not info['notices'] or not set(info['notices']) <= members.keys():
            raise ValueError(f'Missing original notice for {key}')

    imports = {lib for info in programs.values() for lib in info['imports']}
    for lib in sorted(imports):
        entry = sbom.package(sbom.ident('Runtime', lib), lib, 'LIBRARY')
        entry['sourceInfo'] = 'Dynamic import named in the executable. Resolved by the operating system at runtime.'
        packages.append(entry)
    for exe, info in sorted(programs.items()):
        image = sbom.ident('Executable', exe)
        entry = sbom.package(image, exe, 'APPLICATION', LICENSE, checksum=info['sha256'])
        entry.update(versionInfo=revision, packageFileName=exe,
                     sourceInfo=f"Compiler receipt {info['compilerReceipt']}, SHA-256 {info['compilerReceiptSha256']}.")
        packages.append(entry)
        edge(ROOT_ID, 'CONTAINS', image)
        for lib in info['imports']:
            edge(image, 'DYNAMIC_LINK', sbom.ident('Runtime', lib))
        for key, roles in sorted(info.get('cargo', {}).items()):
            ident = sbom.ident('Cargo', key)
            if key == info['rootPackage']:
                edge(image, 'GENERATED_FROM', ident)
            else:
                edge(ident, 'BUILD_DEPENDENCY_OF', image, 'Cargo compiled for: ' + ', '.join(roles))
        if 'source' in info:
            ident = sbom.ident('Source', info['source'])
            packages.append(sbom.package(ident, info['source'], 'SOURCE', LICENSE, LICENSE,
                                         SOURCE + '/blob/' + revision + '/' + info['source'], info['sourceSha256']))
            edge(image, 'GENERATED_FROM', ident)
    desktop = NAMES[0] + ('.exe' if platform.startswith('windows-') else '')
    image_bytes = (stage / desktop).read_bytes()
    for filename, info in sorted(fonts.items()):
        if filename in {'NotoSans-Regular.ttf', 'NotoSansMono-Regular.ttf'}:
            data = sbom.blob(revision, 'rust/assets/fonts/' + filename)
        else:
            data = (ROOT / 'tools/rust-qa/gui/artifacts/fonts' / filename).read_bytes()
        if sbom.sha(data) != info['assetSha256'] or data not in image_bytes or info['notice'] not in members:
            raise ValueError(f'Cannot verify the original font and its notice in the desktop: {filename}')
        ident = sbom.ident('Font', filename)
        entry = sbom.package(ident, filename, 'OTHER', info['license'], info['license'], checksum=info['assetSha256'])
        entry.update(versionInfo=info['version'], copyrightText=info['copyright'], sourceInfo=info['source'])
        packages.append(entry)
        edge(sbom.ident('Executable', desktop), 'CONTAINS', ident)

    epoch = int(sbom.git('show', '-s', '--format=%ct', revision))
    title = name + '-' + revision
    document = dict(spdxVersion='SPDX-2.3', dataLicense='CC0-1.0', SPDXID='SPDXRef-DOCUMENT', name=title,
                    creationInfo=dict(created=datetime.fromtimestamp(epoch, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                                      creators=['Tool: immich-folder-watch-portable-sbom']),
                    documentDescribes=[ROOT_ID], packages=packages, relationships=edges)
    if grants:
        document['hasExtractedLicensingInfos'] = [grants[key] for key in sorted(grants)]
    document['documentNamespace'] = SOURCE + '/spdx/' + title + '-' + sbom.sha(encoded(document))
    sbom.validate_references(document)
    manifest = dict(platform=platform, revision=revision, programs=programs, packages=crates, fonts=fonts,
                    notices={path: sbom.sha(data) for path, data in sorted(members.items())})
    if members.keys() & {'manifest.json', 'portable.spdx.json', 'NOTICE.txt'}:
        raise ValueError('Original notice collides with package metadata')
    members.update({'portable.spdx.json': encoded(document), 'manifest.json': encoded(manifest),
                    'NOTICE.txt': (name + ' at ' + revision + '\n\n'
                        'portable.spdx.json describes the programs in this package. The manifest lists their '
                        'SHA-256 digests, Cargo compiler inputs, OS imports, embedded fonts and original notices. '
                        'Build inputs include tools used only by the compiler host. Platform libraries are '
                        'resolved at run time. See the accompanying compiler receipts for features and unit types.\n').encode()})
    return notices.write_archive(destination, members)
