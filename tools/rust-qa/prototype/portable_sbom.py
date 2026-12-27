"""Describe the actual programs, compiler inputs and original notices in a portable package."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

from package import (LAUNCHER_TARGETS, NAMES, ROOT, WINDOWS_LAUNCHER, WINDOWS_LAUNCHER_SOURCE,
                     application_target, linux_image)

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
CREDIT_FILE = 'rust/audit/notices/portable-source-credits.md'
CREDIT_PATH = 'repository/' + CREDIT_FILE
CREDIT_SHA = '8ed259823c6ef0667d47c19a8596db4997ac58ebc5d9f318da7e07cdc9ce1ea6'
LGPL = 'LGPL-2.1-or-later'
PLASMA = 'crates/wayland-protocols-plasma-0.3.12/plasma-wayland-protocols/'
BLUR = PLASMA + 'src/protocols/blur.xml'
BLUR_SHA = 'a8a8aaf9f9284d55960b0ca628469cd7c06646a5d69c5362a03a525f0ea773b7'
LGPL_PATH = PLASMA + 'LICENSES/' + LGPL + '.txt'
LGPL_SHA = '1ccf09bf2f598308df4bed9cd8e9657dc5cd0973d2800318f2e241486e2edf3f'
DIVISION_FILE = 'docs/rust/windows-division-notice.txt'
DIVISION_SHA = '98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c'
RUNTIME_FILE = 'rust/audit/notices/rust-runtime-credits.txt'
RUNTIME_SHA = '255666dd04fbb2f5549d820ce947ca808b3a89a0ce45910049b66bbb273735e3'
LEGACY_NATIVE_SHA = '6056f7275588b92b10e97dde03bb9f6e7745de3bb2340d7623cb08454a061962'
SUPPLEMENTS = {
    'rust/audit/notices/data-supplement.md':
        '93f1996d454625521e48a27c86c20a3f2fde0fd8042c13deaa42bfc3200fc3aa',
    'rust/audit/notices/native-supplement.md':
        '0b941eb4ca6a7058b557598a8aa4682bfbcf65c3f5dbbd775460daa15119c419',
    'rust/audit/notices/ports-supplement.md':
        '36ecf3e5e57ec53d3440446368acbc810b98f855172533bb35b24b904770ab31',
    'rust/audit/notices/reconstructed-supplement.md':
        '6d117e9bdff6a0bb19e9c22c546e575242ab7dbe4076328510a33692cf3ee81f',
    'tools/rust-qa/storage-faults/windows-image/COPYING.dosfstools':
        '8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903',
}
FOLLOWUP_CREDITS = {
    'rust/audit/notices/data-followup.md':
        '56f835a66bdc7b0e8838553ee813f819b8e5a5192dbfffe8def9501f02856d53',
    'rust/audit/notices/dictionary-followup.md':
        'cd29bdbb6d2cd5930c61864cd40cfab5df24795edd818724496bd67df8cd3eb4',
    'rust/audit/notices/native-followup.md':
        '6664bed012b751c19e5d7134b3c1b67886c195ba9e04ca21b714b35357a0d017',
    'rust/audit/notices/ports-followup.md':
        'a77781a70c5f56ad52279591f7fd56fb1e8029bdf527dfba681883ec26378d71',
}
RESOLUTION_CREDITS = {
    'rust/audit/notices/data-resolution.md':
        'e54fad12b1abbe542415d9590273972871436611d66da77233248f936c94a7e8',
    'rust/audit/notices/libc-resolution.md':
        '3805891ebce08390b73219fa42261d6e729e7b30c9ae6bd5c3f778bcbeebb3d2',
    'rust/audit/notices/math-resolution.md':
        'e9335e1add1072d3885bf26bde85653ecbd4774314678568e22107be4f021c80',
    'rust/audit/notices/ports-resolution.md':
        'e8ea65b894fea6bc820a965addf16a2c92e48935a3d7a43249993d7efecd690c',
}
REVIEW_17_CREDITS = {
    'rust/audit/notices/data-17.md':
        'c20bd71e5e2231fc23f08bfe9c9c9e2dd779f410e700b252120659db0d2c1f24',
    'rust/audit/notices/ports-17.md':
        'b57f9a2ed329fc6e646b39708c204e74f5139127b5d0addb07f828436bbe6969',
}
LINUX_CREDITS = {'async-broadcast v0.7.2', 'async-signal v0.2.14', 'crossbeam-utils v0.8.23',
                 'fixedbitset v0.5.9', 'memmap2 v0.9.12', 'polling v3.11.0', 'thiserror v1.0.69',
                 'toml_edit v0.25.19+spec-1.1.0', 'wayland-scanner v0.31.11'}


def credit_index(data, crates):
    """Match the reviewed document to exact Cargo inputs, including host and test source credits."""
    sbom.require(sbom.sha(data) == CREDIT_SHA, 'Changed source credits require review')
    text = data.decode()
    headings = set(re.findall(r'^#{2,3} (.+)$', text, re.M))
    rows = re.findall(r'^\| `([^|]+)` \| `([a-f0-9]{64})` \| ([^|]+) \|$', text, re.M)
    sbom.require(len(rows) == len({row[0] for row in rows}) == 40, 'Different source credit table')
    result = {}
    for key, digest, section in rows:
        sbom.require(section in headings, 'Missing credit section for ' + key)
        if key in crates:
            sbom.require(crates[key]['archiveSha256'] == digest, 'Different credited Cargo source: ' + key)
            result[key] = section
    return result


def additional_notices(platform, revision, members, crates):
    """Use only the binary revision's documentation. Preserve older archives byte for byte."""
    if not uses_package_inventory(revision):
        return {}, ''
    generator = sbom.blob(revision, FORMAT_SOURCE)
    if CREDIT_FILE.encode() not in generator:
        return {}, ''
    data = sbom.blob(revision, CREDIT_FILE)
    sections = credit_index(data, crates)
    linux = platform.startswith('linux-')
    expected = 40 if linux else 40 - len(LINUX_CREDITS)
    sbom.require(len(sections) == expected and (linux or LINUX_CREDITS.isdisjoint(sections)),
                 'Review changed source credit coverage for ' + platform)
    sbom.require(CREDIT_PATH not in members, 'Conflicting portable credit inputs')
    guide = f'Additional source credits and license terms are in {CREDIT_PATH}.\n'
    grants = {path: grant['text'] for record in crates.values()
              for path, grant in record.get('protocolGrants', {}).items() if grant['license'] == LGPL}
    supplements = b'rust/audit/notices/reconstructed-supplement.md' in generator
    if supplements:
        guide = 'All paths below are relative to third-party-notices.zip.\n' + guide
    if linux:
        sbom.require(len(grants) == 18 and grants.get(BLUR) == LGPL_PATH
                     and sbom.sha(members.get(BLUR, b'')) == BLUR_SHA
                     and set(grants.values()) == {LGPL_PATH} and sbom.sha(members.get(LGPL_PATH, b'')) == LGPL_SHA,
                     'Review the Wayland LGPL notice for this platform')
        guide += ('\nThe Linux editor uses Wayland bindings generated from KDE Plasma protocol definitions, '
                  'including KWin blur (© 2015 Martin Gräßlin and Marco Martin). The protocol and its use here '
                  'are covered by the GNU Lesser General Public '
                  'License, version 2.1 or later (LGPL-2.1-or-later). See the license in this archive at\n'
                  + LGPL_PATH + '\n')
    else:
        sbom.require(not grants, 'Unexpected Wayland LGPL input')
    # Earlier versions included only the source credit index.
    if supplements:
        guide += ('\nFurther source credits, including documentation, examples and tests across targets, '
                  'and the GPL version 3 text are in the following files. The GPL terms concern specific '
                  'adaptations identified in ports-supplement.md.\n')
        selected = SUPPLEMENTS
        if b'rust/audit/notices/native-followup.md' in generator:
            selected = SUPPLEMENTS | FOLLOWUP_CREDITS
            if b'rust/audit/notices/libc-resolution.md' in generator:
                selected |= RESOLUTION_CREDITS
                if b'rust/audit/notices/data-17.md' in generator:
                    selected |= REVIEW_17_CREDITS
                    if revision == 'b9a91db0d7e174f1d8b6337cee902aaf736a87c8':
                        # The first reduced build predates the WyRand and Lemire supplement.
                        selected['rust/audit/notices/data-17.md'] = (
                            '189929dcc44a18a73d3de52b1b185739845ab0600de7d39ce436256989602f82')
            # This private checkpoint predates the second FreeType text.
            if revision == '648cb682ddeca7a7d6772ebc0419dec150ad1383':
                selected['rust/audit/notices/data-followup.md'] = (
                    '8080302a8b1430474564ee59b337e1de1e216305389694a2c74fe382c77f0098')
        # The shared IETF reference and the Windows Rust credits arrived together.
        # Older recipes must reproduce the original notice archive byte for byte.
        if RUNTIME_FILE.encode() not in generator:
            selected = selected | {'rust/audit/notices/native-supplement.md': LEGACY_NATIVE_SHA}
        elif not linux and REVIEW_17_CREDITS.keys() <= selected.keys():
            selected = selected | {RUNTIME_FILE: RUNTIME_SHA}
            # The first runtime credits predate the x64 division notice.
            if platform == 'windows-x64' and DIVISION_FILE.encode() in generator:
                selected[DIVISION_FILE] = DIVISION_SHA
        for path, digest in selected.items():
            name = 'repository/' + path
            content = sbom.blob(revision, path)
            sbom.require(name not in members and sbom.sha(content) == digest,
                         'Missing, changed or conflicting notice supplement: ' + path)
            members[name] = content
            guide += name + '\n'
    if any('sourceProjection' in info for info in crates.values()):
        note = 'repository/rust/audit/notices/reduced-sources.md'
        sbom.require(note in members, 'Missing modified-source notice')
        guide += ('\nSome credits describe the original upstream archives. For changes and exclusions '
                  'in the supplied source kit see ' + note + '.\n')
    members[CREDIT_PATH] = data
    return sections, guide


def encoded(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()


def uses_package_inventory(revision):
    return bool(subprocess.check_output(['git', 'ls-tree', '--name-only', revision, '--', FORMAT_SOURCE], cwd=ROOT))


def spdx_creator(revision):
    # Match the format of the selected source tree during historical replay.
    tool = 'Tool: immich-folder-watch-portable-sbom'
    if uses_package_inventory(revision) and b'def spdx_creator(' in sbom.blob(revision, FORMAT_SOURCE):
        return tool + '-' + revision
    return tool


def program_inputs(stage, platform, revision):
    windows = platform.startswith('windows-')
    machine = ARM64 if platform == 'windows-arm64' else AMD64
    programs = {}
    target = application_target(platform, revision)
    for stem in NAMES:
        name = stem + ('.exe' if windows else '')
        filename = stem + '-compiler.json' if windows else 'compiler.json'
        raw = (stage / filename).read_bytes()
        receipt = json.loads(raw)
        image = stage / name
        binary = image.read_bytes()
        digest = sbom.sha(binary)
        if windows:
            field = 'executableSha256' if stem == NAMES[0] else 'sha256'
            expected = receipt[field].lower()
            units = receipt['compilerUnits']
            if target.endswith('-gnullvm'):
                import gnullvm
                gnullvm.validate(receipt, target, binary)
            imports = sorted({dll.lower() for dll in pe_imports(image, machine)})
        else:
            if not linux_image(binary[:20], platform):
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
        starter_target = LAUNCHER_TARGETS[platform]
        digest = sbom.sha(image.read_bytes())
        if target.endswith('-gnullvm'):
            from build_windows_launcher import IMAGE_SHA256, SOURCE_SHA256, inspect_image, verify_named
            verify_named(receipt, platform.removeprefix('windows-'))
            imports = inspect_image(image, starter_target)
            if receipt['sourceSha256'] != SOURCE_SHA256 or digest != IMAGE_SHA256[platform.removeprefix('windows-')]:
                raise ValueError('Starter differs from the independent generated-import build')
        else:
            imports = {dll.lower(): sorted(names) for dll, names in pe_imports(image, machine).items()}
        if (receipt['revision'] != revision or receipt['target'] != starter_target or
                receipt['sha256'] != digest or receipt['imports'] != imports or
                sbom.sha(sbom.blob(revision, WINDOWS_LAUNCHER_SOURCE)) != receipt['sourceSha256']):
            raise ValueError('The standalone launcher differs from its compiler evidence')
        programs[WINDOWS_LAUNCHER] = dict(sha256=digest, source=WINDOWS_LAUNCHER_SOURCE,
                                         sourceSha256=receipt['sourceSha256'], compilerReceipt=filename,
                                         compilerReceiptSha256=sbom.sha(raw), imports=sorted(imports))
    return programs


def windows_components(target, revision, programs, members, packages, edge):
    """Include the selected static runtimes and distinguish the windows-rs import archive."""
    import gnullvm_notices
    components = gnullvm_notices.add(members, target, lambda path: sbom.blob(revision, path))
    if components.keys() != {'mingw-w64', 'libunwind', 'windows-rs'}:
        raise ValueError('Review the Windows runtime inventory')
    selected = f"windows_{target.split('-')[0]}_gnullvm v0.52.6"
    for component, record in sorted(components.items()):
        paths = record['notices']
        if not paths or not set(paths) <= members.keys():
            raise ValueError('Missing Windows attribution for ' + component)
        ident = sbom.ident('Native', component)
        entry = sbom.package(ident, component, 'LIBRARY', concluded=record['licenseConcluded'])
        entry.update(versionInfo=record['version'], sourceInfo=record['source'],
                     licenseComments='See the original notices in ' + ', '.join(paths))
        packages.append(entry)
        for stem in NAMES:
            name = stem + '.exe'
            image = sbom.ident('Executable', name)
            if component == 'windows-rs':
                imports = {key for key, roles in programs[name]['cargo'].items()
                           if key.startswith('windows_') and target in roles}
                expected = {selected} if stem == NAMES[0] or target.startswith('aarch64-') else set()
                if imports != expected:
                    raise ValueError('Review the windows-rs import archive for ' + name)
                if imports:
                    edge(ident, 'BUILD_DEPENDENCY_OF', image, 'Import descriptions from ' + selected)
            else:
                edge(image, 'STATIC_LINK', ident)
    return components, gnullvm_notices.GUIDE


def create(stage, platform, revision, baseline, destination):
    from portable_notices import assemble
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected the complete compiler source revision')
    programs = program_inputs(stage, platform, revision)
    target = application_target(platform, revision)
    keys = {key for info in programs.values() for key in info.get('cargo', {})}
    members, crates, fonts = assemble(platform, revision, keys, baseline)
    if crates.keys() != keys:
        raise ValueError('The notice inventory differs from the observed Cargo packages')
    credits, guide = additional_notices(platform, revision, members, crates)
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
        if key in credits:
            entry['licenseComments'] = f'Additional source credits in {CREDIT_PATH}, section {credits[key]}'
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
        if target.endswith('-gnullvm') and exe == WINDOWS_LAUNCHER:
            entry.update(licenseConcluded=LICENSE,
                         licenseComments='Project starter matches a single-object build with generated OS imports. '
                                         'Preserve the Rust MIT permission and attribution in ' + CREDIT_PATH + '.')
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

    native = {}
    if target.endswith('-gnullvm'):
        native, text = windows_components(target, revision, programs, members, packages, edge)
        guide += '\n' + text
    epoch = int(sbom.git('show', '-s', '--format=%ct', revision))
    title = name + '-' + revision
    document = dict(spdxVersion='SPDX-2.3', dataLicense='CC0-1.0', SPDXID='SPDXRef-DOCUMENT', name=title,
                    creationInfo=dict(created=datetime.fromtimestamp(epoch, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                                      creators=[spdx_creator(revision)]),
                    documentDescribes=[ROOT_ID], packages=packages, relationships=edges)
    if grants:
        document['hasExtractedLicensingInfos'] = [grants[key] for key in sorted(grants)]
    document['documentNamespace'] = SOURCE + '/spdx/' + title + '-' + sbom.sha(encoded(document))
    sbom.validate_references(document)
    manifest = dict(platform=platform, revision=revision, programs=programs, packages=crates, fonts=fonts,
                    notices={path: sbom.sha(data) for path, data in sorted(members.items())})
    if native:
        manifest['nativeComponents'] = native
    if credits:
        manifest['additionalSourceCredits'] = dict(path=CREDIT_PATH, sections=credits)
    if members.keys() & {'manifest.json', 'portable.spdx.json', 'NOTICE.txt'}:
        raise ValueError('Original notice collides with package metadata')
    members.update({'portable.spdx.json': encoded(document), 'manifest.json': encoded(manifest),
                    'NOTICE.txt': (name + ' at ' + revision + '\n\n' + (guide + '\n' if guide else '') +
                        'portable.spdx.json describes the programs in this package. The manifest lists their '
                        'SHA-256 digests, Cargo compiler inputs, OS imports, embedded fonts and original notices. '
                        'Build inputs include tools used only by the compiler host. Platform libraries are '
                        'resolved at run time. See the accompanying compiler receipts for features and unit types.\n').encode()})
    return notices.write_archive(destination, members)
