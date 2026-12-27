"""Verify the private Windows MSI's cabinet and installer-only code, and emit its source and notice companion."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import tarfile
import tempfile
import uuid
import zipfile

import build


WIX_REVISION = 'b3f340393117094a75ea8ced77f2357e4aa095e7'
WIX_SOURCE = '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
WIX_REPO = 'https://github.com/wixtoolset/wix'
ACTION_STREAMS = {'x64': 'Binary.Wix4UtilCA_X64', 'arm64': 'Binary.Wix4UtilCA_A64'}
ACTION_IMAGES = {'x64': 'wix-ir/utilca.dll-1', 'arm64': 'wix-ir/utilca.dll'}
GUARD_STREAM = 'Binary.IfwProcessGuard'
GUARD_CONDITION = 'Installed OR WIX_UPGRADE_DETECTED'
GUARD_SOURCES = {'project/process_guard.rs': 'sourceSha256', 'project/process_guard.py': 'builderSha256'}
GUARD_RECEIPT = 'project/process-guard.json'
PROJECT_LICENSE = 'AGPL-3.0-only'
DECLARATION = 'This repository is licensed under **AGPL-3.0-only**. See [LICENSE](./LICENSE).'
LICENSE_SHA256 = '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef'
GUIDE_SOURCE = 'docs/rust/prototype.md'
VERBATIM = 'LicenseRef-FSF-Verbatim'
DOCUMENT_LICENSES = {'README.md': PROJECT_LICENSE, 'LICENSE': VERBATIM,
                     'REVISION.txt': 'NONE', 'SHA256SUMS': 'NONE'}
MESSAGE = 'ImmichFolderWatchMessages.dll'
MESSAGE_SOURCE = 'tools/rust-qa/platform-logs/Messages.mc'
# Resource-only images and their single message source in the b97c7ae0 payloads.
MESSAGE_SOURCE_SHA256 = '98e6addd39ecf7b92874f11df2950f0b398a43f6ec919a7cc41502ce0a256d5e'
MESSAGE_IMAGES = {
    'x64': '1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54',
    'arm64': '6e9ef97d7e2f595d319e0e607472ef5a3d805e401c6a3dd5523f1e10b349f82e',
}
ROOT = Path(__file__).resolve().parents[4]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def table(msi, name, cwd=None):
    text = subprocess.check_output(['msiinfo', 'export', msi.resolve(), name], cwd=cwd).decode('utf-8')
    columns, _, _, *rows = csv.reader(text.splitlines(), delimiter='\t', quoting=csv.QUOTE_NONE)
    return [dict(zip(columns, row, strict=True)) for row in rows]


def stream(msi, name):
    return subprocess.check_output(['msiinfo', 'extract', msi, name])


def spdx_sha1(data):
    # SPDX 2.3 defines packageVerificationCode using the SHA-1 of each file.
    return hashlib.sha1(data, usedforsecurity=False).hexdigest()


def wix_inputs(util, sources, arch='x64'):
    require(build.digest(util) == build.UTIL and build.digest(sources) == WIX_SOURCE,
            'Unexpected WiX extension or original source archive')
    with zipfile.ZipFile(util) as nuget:
        # The managed extension carries a ZIP of its compiled WiX library as an embedded resource.
        with zipfile.ZipFile(io.BytesIO(nuget.read('wixext6/WixToolset.Util.wixext.dll'))) as library:
            action = library.read(ACTION_IMAGES[arch])
        terms = nuget.read('OSMFEULA.txt')
    with tarfile.open(sources, 'r:gz') as source:
        license_text = source.extractfile(f'wix-{WIX_REVISION}/LICENSE.TXT').read()
    return action, {'wix/LICENSE.TXT': license_text, 'wix/OSMFEULA.txt': terms,
                    f'wix/wix-{WIX_REVISION}.tar.gz': sources.read_bytes()}


def cabinet_files(msi, originals, product_directory):
    media = table(msi, 'Media')
    require(len(media) == 1 and media[0]['Cabinet'] == '#prototype.cab', 'Unexpected MSI media')
    rows = table(msi, 'File')
    names = {r['File']: r['FileName'].rsplit('|', 1)[-1] for r in rows}
    require(len(set(names.values())) == len(names) == len(rows) and set(names.values()) == originals.keys(),
            'MSI File table differs from the original payload')
    locations = {r['Component']: r['Directory_'] for r in table(msi, 'Component')}
    directories = {r['Directory']: r for r in table(msi, 'Directory')}
    with tempfile.TemporaryDirectory() as work:
        cab = Path(work)/'prototype.cab'
        cab.write_bytes(stream(msi, 'prototype.cab'))
        listing = subprocess.check_output(['7z', 'l', '-slt', '-ba', '--', cab], text=True)
        cabinet_ids = re.findall(r'^Path = (.+)$', listing, re.MULTILINE)
        require(sorted(cabinet_ids) == sorted(names), 'Cabinet member set differs from MSI File table')
        files = {}
        for row in rows:
            file_id = row['File']
            require(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9.]*', file_id), 'Unexpected MSI File identifier')
            name = names[file_id]
            data = subprocess.check_output(['7z', 'x', '-so', '--', cab, file_id])
            require(len(data) == int(row['FileSize']) and sha(data) == originals[name],
                    f'Installed bytes differ from the original {name}')
            directory = locations[row['Component_']]
            location = directories[directory]
            require(location['Directory_Parent'] in ('ProgramFiles64Folder', 'CommonFiles64Folder'),
                    f'Unexpected installation directory for {name}')
            folder = location['DefaultDir'].split(':')[0].rsplit('|', 1)[-1]
            target = f"[{location['Directory_Parent']}]/{folder}"
            expected = '[CommonFiles64Folder]/Immich Folder Watch' if name == MESSAGE else product_directory
            require(target == expected, f'Unexpected installation destination for {name}: {target}')
            files[name] = dict(sha256=sha(data), sha1=spdx_sha1(data), size=len(data), cabinetId=file_id,
                               directory=target)
    return files


def checksums(digest, sha1=None):
    values = [dict(algorithm='SHA256', checksumValue=digest)]
    if sha1 is not None:
        values.append(dict(algorithm='SHA1', checksumValue=sha1))
    return values


def portable_members(portable, facts):
    with zipfile.ZipFile(portable) as package:
        names = [name for name in package.namelist() if not name.endswith('/')]
        portable_files = {Path(name).name: sha(package.read(name)) for name in names}
        require(len(names) == len(portable_files) and portable_files == facts['files'],
                'Portable members differ from the native MSI recipe')
        prefix, = [name.removesuffix('REVISION.txt') for name in names if name.endswith('/REVISION.txt')]
        require(package.read(prefix+'REVISION.txt').decode().strip() == facts['revision'], 'Different portable revision')
        with zipfile.ZipFile(io.BytesIO(package.read(prefix+'third-party-notices.zip'))) as notices:
            require('portable.spdx.json' in notices.namelist(), 'This archive predates the portable SPDX inventory')
            portable_spdx = notices.read('portable.spdx.json')
    return portable_files, portable_spdx


def portable_documents(revision, arch, files):
    """Reconstruct the four text files from the product commit and the actual cabinet."""
    require(files.keys() == build.FILES | {MESSAGE}, 'Review changed portable file set')
    source = subprocess.check_output(['git', 'show', revision+':'+GUIDE_SOURCE], cwd=ROOT)

    def absolute_link(match):
        path = posixpath.normpath(posixpath.join('docs/rust', match.group(1)))
        return f'](https://github.com/VoltKraft/immich-folder-watch/blob/{revision}/{path})'

    guide = re.sub(r'\]\((\.\./[^)]+)\)', absolute_link, source.decode()).encode()
    if arch == 'arm64':
        guide += (b'\n## Experimental ARM64 build\n\nOnly package creation is required on ARM64. '
                  b'Native runtime behavior remains unqualified.\n')
    sums = ''.join(f"{files[name]['sha256']}  {name}\n" for name in sorted(build.FILES - {'SHA256SUMS'}))
    expected = {'README.md': sha(guide), 'LICENSE': LICENSE_SHA256,
                'REVISION.txt': sha((revision+'\n').encode()), 'SHA256SUMS': sha(sums.encode())}
    for name, digest in expected.items():
        require(files[name]['sha256'] == digest, f'Unexpected installed document {name}')
    return dict(guideSource=GUIDE_SOURCE, guideSourceSha256=sha(source), documentSha256=expected)


def project_evidence(facts, files, compilation):
    """Bind the repository declaration to the actual Git revision and installed license text."""
    revision = facts['revision']
    readme = subprocess.check_output(['git', 'show', revision+':README.md'], cwd=ROOT)
    license_text = subprocess.check_output(['git', 'show', revision+':LICENSE'], cwd=ROOT)
    sections = re.findall(r'^## License\n(.*?)(?=^## |\Z)', readme.decode('utf-8'), re.M | re.S)
    require(len(sections) == 1 and sections[0].strip() == DECLARATION
            and sha(license_text) == LICENSE_SHA256 == files.get('LICENSE', {}).get('sha256'),
            'Repository license declaration or installed license text requires review')
    require(compilation['revision'] == revision and compilation['source']['path'] == MESSAGE_SOURCE
            and compilation['target'] == facts['target'] and compilation['dll']['sha256'] == files[MESSAGE]['sha256'],
            'Different event message source, target or installed DLL')
    # The candidate recipe already checks the actual .rsrc, lack of executable code
    # and imports, and the original source hash. Never extend the conclusion by name.
    source = compilation['source']['sha256']
    image = files[MESSAGE]['sha256']
    # The license document grants permission to copy its own text separately
    # from the terms it defines for the application.
    copyright_line, permission = license_text.decode().split('\n\n')[1].strip().split('\n', 1)
    return dict(revision=revision, license=PROJECT_LICENSE, declaration=DECLARATION,
                declarationPath='README.md', readmeSha256=sha(readme), licenseSha256=LICENSE_SHA256,
                documentCopyright=copyright_line, documentGrant=permission,
                **portable_documents(revision, facts['architecture'], files),
                messageSource=MESSAGE_SOURCE, messageSourceSha256=source, messageDllSha256=image,
                reviewedSource=source == MESSAGE_SOURCE_SHA256,
                reviewedResource=source == MESSAGE_SOURCE_SHA256 and image == MESSAGE_IMAGES[facts['architecture']])


def spdx_creator(facts, creation):
    # Both generators adopted revision identifiers together. Keep the
    # original creator when verifying older byte-identical companions.
    legacy = 'Tool: immich-folder-watch-portable-sbom'
    if creation.get('creators') == [legacy]:
        return 'Tool: IFW MSI inventory'
    revision = facts['revision']
    require(creation.get('creators') == [legacy + '-' + revision], 'Different portable SPDX tool revision')
    return 'Tool: IFW-MSI-inventory-' + revision


def spdx_document(facts, files, action, portable_spdx, message_source=None, guard_material=None, evidence=None):
    require((guard_material is None) == (evidence is None), 'Unexpected project license evidence')
    if evidence is not None:
        require(evidence['revision'] == facts['revision'] and message_source is not None
                and evidence['messageSourceSha256'] == sha(message_source)
                and evidence['messageDllSha256'] == files[MESSAGE]['sha256']
                and evidence['documentSha256'] == {n: files[n]['sha256'] for n in DOCUMENT_LICENSES},
                'Project license evidence does not describe the selected files')
    portable_doc = json.loads(portable_spdx)
    digest = facts['sha256']
    arch = facts.get('architecture', 'x64')
    name = f'immich-folder-watch-windows-{arch}-msi'
    root = 'SPDXRef-Installer'
    relates = [dict(spdxElementId=root, relationshipType='GENERATED_FROM',
                    relatedSpdxElement='DocumentRef-Portable:'+portable_doc['documentDescribes'][0])]
    spdx_files = []
    def add_file(path, digest, sha1, kind, comment, license_id='NOASSERTION'):
        identifier = 'SPDXRef-File-'+str(len(spdx_files)+1)
        spdx_files.append(dict(SPDXID=identifier, fileName='./'+path, checksums=checksums(digest, sha1),
                               fileTypes=[kind], licenseConcluded=license_id, copyrightText='NOASSERTION',
                               comment=comment))
        relates.append(dict(spdxElementId=root, relationshipType='CONTAINS', relatedSpdxElement=identifier))
        return identifier
    for filename, row in sorted(files.items()):
        kind = 'TEXT'
        if filename.lower().endswith(('.exe', '.dll')):
            kind = 'BINARY'
        elif filename.endswith('.zip'):
            kind = 'ARCHIVE'
        conclusion = 'NOASSERTION'
        if evidence:
            if filename == MESSAGE and evidence['reviewedResource']:
                conclusion = PROJECT_LICENSE
            elif filename in DOCUMENT_LICENSES:
                conclusion = DOCUMENT_LICENSES[filename]
        identifier = add_file(row['directory']+'/'+filename, row['sha256'], row['sha1'], kind,
                              'Windows Installer File '+row['cabinetId'], conclusion)
        if conclusion == VERBATIM:
            spdx_files[-1].update(copyrightText=evidence['documentCopyright'],
                                  licenseInfoInFiles=[VERBATIM, PROJECT_LICENSE],
                                  licenseComments='The FSF copying permission covers the license document itself.')
        elif conclusion == 'NONE':
            spdx_files[-1].update(copyrightText='NONE', licenseInfoInFiles=['NONE'],
                                  licenseComments='Only generated identifiers and digests. No separate license applies.')
        if filename == MESSAGE:
            require(message_source is not None, 'Missing message source')
            spdx_files.append(dict(SPDXID='SPDXRef-MessageSource', fileName='./project/Messages.mc',
                              checksums=checksums(sha(message_source), spdx_sha1(message_source)), fileTypes=['SOURCE'],
                              licenseConcluded=PROJECT_LICENSE if evidence and evidence['reviewedSource'] else 'NOASSERTION',
                              copyrightText='NOASSERTION'))
            relates.append(dict(spdxElementId=identifier, relationshipType='GENERATED_FROM',
                                relatedSpdxElement='SPDXRef-MessageSource'))
    sources = []
    if guard_material is not None:
        binary = add_file(GUARD_STREAM, sha(action), spdx_sha1(action), 'BINARY',
                          'First-party process guard for Windows Installer.', PROJECT_LICENSE)
        for path, identifier in zip((*GUARD_SOURCES, GUARD_RECEIPT), ('Source', 'Builder', 'Receipt'), strict=True):
            data = guard_material[path]
            ref = 'SPDXRef-Guard' + identifier
            spdx_files.append(dict(SPDXID=ref, fileName='./'+path, checksums=checksums(sha(data), spdx_sha1(data)),
                                   fileTypes=['SOURCE' if path in GUARD_SOURCES else 'TEXT'],
                                   licenseConcluded=PROJECT_LICENSE, copyrightText='NOASSERTION'))
            if path in GUARD_SOURCES:
                relates.append(dict(spdxElementId=binary, relationshipType='GENERATED_FROM', relatedSpdxElement=ref))
            else:
                relates.append(dict(spdxElementId=ref, relationshipType='DOCUMENTATION_OF', relatedSpdxElement=binary))
        for item in spdx_files:
            if item['licenseConcluded'] == PROJECT_LICENSE:
                item['licenseComments'] = ('Repository declaration in README.md at ' + facts['revision']
                                           + '. See projectLicenseEvidence in inventory.json.')
    else:
        binary = add_file(ACTION_STREAMS[arch], sha(action), spdx_sha1(action), 'BINARY',
                 f'Installer-only WiX 6.0.2 custom action. The identical {arch} image is {ACTION_IMAGES[arch]} '
                 'in the NuGet extension. The companion includes the pinned source '
                 'archive and its MS-RL license. Native linked inputs require separate review.')
        sources.append(dict(name='WiX Toolset source', SPDXID='SPDXRef-WiXSource', versionInfo=WIX_REVISION,
                            primaryPackagePurpose='SOURCE', downloadLocation=WIX_REPO+'/archive/'+WIX_REVISION+'.tar.gz',
                            filesAnalyzed=False, licenseDeclared='MS-RL', licenseConcluded='NOASSERTION',
                            copyrightText='Copyright (c) .NET Foundation and contributors.', checksums=checksums(WIX_SOURCE)))
        relates.append(dict(spdxElementId=binary, relationshipType='GENERATED_FROM', relatedSpdxElement='SPDXRef-WiXSource'))
    file_hashes = sorted([row['sha1'] for row in files.values()] + [spdx_sha1(action)])
    document = dict(spdxVersion='SPDX-2.3', dataLicense='CC0-1.0', SPDXID='SPDXRef-DOCUMENT', name=name,
               documentNamespace='https://github.com/VoltKraft/immich-folder-watch/spdx/'+name+'-'+digest,
               creationInfo=dict(created=portable_doc['creationInfo']['created'],
                                 creators=[spdx_creator(facts, portable_doc['creationInfo'])]),
               documentDescribes=[root], packages=[dict(name=name, SPDXID=root, versionInfo=facts['version'],
               downloadLocation='NOASSERTION', filesAnalyzed=True, licenseConcluded='NOASSERTION',
               licenseInfoFromFiles=[PROJECT_LICENSE, VERBATIM] if evidence else ['NOASSERTION'],
               packageVerificationCode=dict(packageVerificationCodeValue=spdx_sha1(''.join(file_hashes).encode())),
               licenseDeclared='NOASSERTION', copyrightText='NOASSERTION', checksums=checksums(digest)), *sources],
               externalDocumentRefs=[dict(externalDocumentId='DocumentRef-Portable',
               spdxDocument=portable_doc['documentNamespace'], checksum=checksums(sha(portable_spdx))[0])],
               files=spdx_files, relationships=relates)
    if evidence:
        document['hasExtractedLicensingInfos'] = [dict(licenseId=VERBATIM,
                name='FSF permission to copy the license document verbatim', extractedText=evidence['documentGrant'])]
        if 'applicationTarget' in facts:
            import application_licenses
            application_licenses.conclude(document, evidence['applications'])
        # A revised inventory for an unchanged MSI needs a separate SPDX namespace.
        document['documentNamespace'] += '-' + sha(json.dumps(document, sort_keys=True).encode())
    return document


def product_directory(msi, facts):
    properties = {row['Property']: row['Value'] for row in table(msi, 'Property')}
    family = uuid.UUID(properties['UpgradeCode'])
    require(properties['ProductVersion'] == facts['version'] and family == uuid.UUID(facts['upgradeCode'])
            and uuid.UUID(properties['ProductCode']) == uuid.UUID(facts['productCode']),
            'MSI product identity differs from its native build receipt')
    if facts.get('architecture') == 'arm64':
        import candidate
        require(family == candidate.FAMILIES['arm64'], 'Wrong experimental ARM64 family')
        return '[ProgramFiles64Folder]/Immich Folder Watch Rust Prototype (ARM64 experimental)'
    return {build.FAMILY: '[ProgramFiles64Folder]/Immich Folder Watch Rust Prototype',
            build.SHIPPING_FAMILY: '[ProgramFiles64Folder]/Immich Folder Watch Rust Successor'}[family]


def resource_pin(facts):
    archive = facts['archiveSha256']
    if archive in build.EVENT_PACKAGES:
        return build.EVENT_PACKAGES[archive]
    import build_event_update as update
    require(archive == update.ARCHIVE and facts['version'] == update.VERSION
            and facts['productCode'] == build.guid('product ' + update.VERSION)
            and uuid.UUID(facts['upgradeCode']) == build.FAMILY,
            'Unexpected standalone event-log update identity')
    require(facts['baseBuilderSha256'] == update.BASE_FILES['build.py']
            and facts['fileManifestSha256'] == update.BASE_FILES['Prototype.wxs']
            and facts['eventMessages']['templateSha256'] == update.BASE_FILES['NativeEventLog.wxs']
            and facts['builderSha256'] == build.digest(Path(update.__file__)),
            'Unexpected standalone event-log build recipe')
    return update.RESOURCE


def windows_recipe(directory, arch, revision, guard=None, *, private=False):
    """Reconstruct the bytes emitted by ElementTree on the native WiX host."""
    import candidate
    with tempfile.TemporaryDirectory() as work:
        expected, template = candidate.prepare(directory, Path(work), arch, revision, guard=guard, private=private)
        # The XML writer uses native newlines even with encoding='utf-8'.
        # Only the Windows byte stream is admissible, including its derived UUID.
        xml = template.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    expected.pop('packageCode')
    expected['templateSha256'] = sha(xml)
    code = uuid.uuid5(candidate.FAMILIES[arch], json.dumps(expected, sort_keys=True))
    expected['packageCode'] = '{' + str(code).upper() + '}'
    return expected


def guard_registration(rows):
    """Permit only the immediate process observation and the conditional error."""
    actions = {r['Action']: r for r in rows}
    require(len(rows) == 2 and set(actions) == {'ObservePrototype', 'RefuseActivePrototype'}
            and all(r.get('ExtendedType', '') == '' for r in rows), 'Unexpected process guard actions')
    observe, refuse = actions['ObservePrototype'], actions['RefuseActivePrototype']
    require(observe['Type'] == '1' and observe['Source'] == 'IfwProcessGuard'
            and observe['Target'] == 'IfwObserveProcesses', 'Unexpected process guard entry point or type')
    require(refuse['Type'] == '19' and not refuse['Source']
            and refuse['Target'] == 'Quit the Rust prototype in every session before changing this installation.',
            'Expected an immediate refusal of the active prototype')
    return [observe]


def guard_upgrade(msi, arch, version):
    """Only the current family's earlier versions may set the guard's upgrade property."""
    check_upgrade_rows(arch, version, table(msi, 'Upgrade'), table(msi, 'Property'), table(msi, 'LaunchCondition'))


def check_upgrade_rows(arch, version, rows, properties_rows, conditions):
    import candidate
    own = candidate.FAMILIES[arch]
    other = candidate.FAMILIES['arm64' if arch == 'x64' else 'x64']
    # WiX MajorUpgrade migrates features from earlier products. Its downgrade
    # and opposite-architecture rows only detect, never schedule removal.
    expected = {
        'WIX_UPGRADE_DETECTED': (own, '', version, '1033', '1', ''),
        'WIX_DOWNGRADE_DETECTED': (own, version, '', '1033', '2', ''),
        'IFW_OTHER_ARCH': (other, '0.0.0', '', '', '258', ''),
    }
    ranges = {row['ActionProperty']: (uuid.UUID(row['UpgradeCode']), row['VersionMin'], row['VersionMax'],
                                      row['Language'], row['Attributes'], row['Remove']) for row in rows}
    require(len(rows) == len(expected) and ranges == expected,
            'Unexpected Upgrade families, version ranges or detection properties')
    # In a UI installation Windows Installer can skip the second search.
    # Its public results must survive the transition to the elevated sequence.
    rows = properties_rows
    properties = {row['Property']: row['Value'] for row in rows}
    require(len(properties) == len(rows), 'Duplicate installer property')
    # The next package searches for this language. Keep shutdown disabled
    # even when an application starts after the process snapshot.
    require(properties.get('ProductLanguage') == '1033', 'Unexpected ProductLanguage for upgrade detection')
    require(properties.get('MSIRESTARTMANAGERCONTROL') == 'DisableShutdown',
            'Expected MSIRESTARTMANAGERCONTROL to disable automatic shutdown')
    secure = set(properties.get('SecureCustomProperties', '').split(';'))
    require(expected.keys() <= secure and expected.keys().isdisjoint(properties),
            'Expected secure, initially unset upgrade detection properties')
    require(len(conditions) == 2 and {row['Condition'] for row in conditions} == {
        'NOT WIX_DOWNGRADE_DETECTED', 'Installed OR NOT IFW_OTHER_ARCH'},
        'Missing downgrade or opposite-architecture refusal')


def guard_search(rows, before):
    """Check both entry paths, including a silent installation without UI actions."""
    actions = {r['Action']: r for r in rows}
    require(len(actions) == len(rows)
            and all(name in actions and not actions[name]['Condition']
                    for name in ('FindRelatedProducts', 'LaunchConditions')),
            'Expected unconditional FindRelatedProducts and LaunchConditions')
    require(before in actions, f'Missing {before} after upgrade detection')
    search = int(actions['FindRelatedProducts']['Sequence'])
    launch = int(actions['LaunchConditions']['Sequence'])
    require(0 < search < launch < int(actions[before]['Sequence']),
            f'FindRelatedProducts must precede launch conditions and {before}')
    if before == 'ExecuteAction':
        require(actions[before]['Condition'] == '', 'Expected unconditional ExecuteAction')


def guard_sequence(msi, rows):
    conditions = {r['Action']: r['Condition'] for r in rows}
    require(len(rows) == len(conditions) and not any(name.startswith('Wix4') for name in conditions),
            'Unexpected duplicate or WiX action in the execute sequence')
    expected = {
        'ObservePrototype': GUARD_CONDITION,
        'RefuseActivePrototype': f'({GUARD_CONDITION}) AND IfwPrototypeOpen',
        'InstallValidate': '',
        'InstallInitialize': '',
        'RemoveExistingProducts': '',
        'InstallFinalize': '',
    }
    for action, condition in expected.items():
        require(conditions.get(action) == condition, f'Missing action or unexpected condition for {action}')
    tables = subprocess.check_output(['msiinfo', 'tables', msi]).decode('utf-8').splitlines()
    require('Wix4CloseApplication' not in tables, 'Unexpected WiX close-application table')
    require('InstallUISequence' in tables, 'Missing interactive upgrade detection')
    guard_search(rows, 'ObservePrototype')
    for name in tables:
        if name.endswith('Sequence') and name != 'InstallExecuteSequence':
            other = table(msi, name)
            require(not any(row['Action'] in ('ObservePrototype', 'RefuseActivePrototype') for row in other),
                    'Unexpected additional process guard sequence')
            if name == 'InstallUISequence':
                guard_search(other, 'ExecuteAction')


def guard_inputs(image, facts):
    """Compare the MSI stream to both native builds and the sources at the payload revision."""
    from process_guard import verify_guard
    receipt, revision, arch = facts['processGuard'], facts['revision'], facts['architecture']
    require(receipt.get('revision') == revision and receipt.get('architecture') == arch
            and receipt.get('target') == facts['target']
            and receipt.get('sha256') == receipt.get('repeatedSha256') == build.digest(image)
            and receipt.get('export') == 'IfwObserveProcesses' and receipt.get('property') == 'IfwPrototypeOpen',
            'Process guard receipt does not match the candidate and the embedded DLL')
    verify_guard(image, arch, receipt)
    material = {}
    for name, field in GUARD_SOURCES.items():
        source = 'tools/rust-qa/prototype/msi/' + Path(name).name
        data = subprocess.check_output(['git', 'show', revision+':'+source], cwd=ROOT)
        require(sha(data) == receipt.get(field), 'Different process guard source: '+source)
        material[name] = data
    material[GUARD_RECEIPT] = (json.dumps(receipt, sort_keys=True, indent=2)+'\n').encode()
    return material


def verify_candidate(msi, facts, portable, compiler):
    """Repeat the recipe from the original portable ZIP and check the compiled transaction."""
    arch = facts['architecture']
    require(compiler == portable.parent / 'message-resource/compiler.json', 'Use the original candidate inputs')
    expected = windows_recipe(portable.parent, arch, facts['revision'], facts.get('processGuard'),
                              private='sourceBinder' in facts)
    require(expected == {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')},
            'MSI recipe differs from the original product inputs')
    summary = subprocess.check_output(['msiinfo', 'suminfo', msi], text=True, env={**os.environ, 'LC_ALL': 'C'})
    require(re.search(rf'^template:\s*{arch};', summary, re.I | re.M) and
            facts['packageCode'].lower() in summary.lower(), 'Unexpected MSI platform or package code')
    if 'sourceBinder' in facts:
        from validation_readback import check_database
        require(facts['sourceBinder']['creator'] in summary, 'Unexpected source-built MSI creator')
        check_database(msi, arch)
    rows = table(msi, 'InstallExecuteSequence')
    sequence = {r['Action']: int(r['Sequence']) for r in rows}
    if 'processGuard' in facts:
        guard_upgrade(msi, arch, facts['version'])
        guard_sequence(msi, rows)
        observer = 'ObservePrototype'
    else:
        observer = 'Wix4CloseApplications_' + ACTION_STREAMS[arch].rsplit('_', 1)[1]
    require(sequence[observer] < sequence['RefuseActivePrototype']
            < sequence['InstallValidate'] < sequence['InstallInitialize']
            < sequence['RemoveExistingProducts'] < sequence['InstallFinalize'],
            'Installer must refuse active applications before removal inside the rollback transaction')
    return dict(revision=facts['revision'], dllSha256=expected['eventMessages']['sha256'],
                compilerSha256=expected['eventMessages']['compilerSha256'])


def inventory(msi, receipt, portable, util=None, sources=None, event_compiler=None, *, process_guard=False):
    facts = json.loads(receipt.read_bytes())
    require(process_guard == ('processGuard' in facts), 'Use --process-guard only with the matching build receipt')
    if process_guard:
        require(isinstance(facts['processGuard'], dict) and 'utilSha256' not in facts
                and facts.get('architecture') in ACTION_STREAMS and facts.get('eventMessages')
                and util is None and sources is None and event_compiler is not None,
                'Expected a candidate process guard with original event compiler and no WiX Util inputs')
    else:
        require(util is not None and sources is not None and facts.get('utilSha256') == build.UTIL,
                'Expected the original WiX Util inputs and receipt')
    digest = build.digest(msi)
    require(digest == facts['sha256'] == facts['repeatedSha256'] and
            build.digest(portable) == facts['archiveSha256'],
            'MSI, portable archive and double-build receipt must agree')
    revision = facts['revision']
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected a full product revision')
    directory = product_directory(msi, facts)
    arch = facts.get('architecture', 'x64')
    action_stream = GUARD_STREAM if process_guard else ACTION_STREAMS[arch]
    streams = subprocess.check_output(['msiinfo', 'streams', msi]).decode('utf-8').splitlines()
    require(sorted(streams) == sorted(['prototype.cab', action_stream, '\x05SummaryInformation']),
            'Unexpected MSI stream inventory')
    with tempfile.TemporaryDirectory() as work:
        # Exporting a binary table writes its stream into the supplied directory.
        binary_rows = table(msi, 'Binary', work)
        require(binary_rows == [{'Name': action_stream.removeprefix('Binary.'), 'Data': action_stream}],
                'Unexpected MSI Binary table')
        image = Path(work)/'Binary'/action_stream
        rows = table(msi, 'CustomAction')
        if process_guard:
            actions = guard_registration(rows)
            material = guard_inputs(image, facts)
            action = image.read_bytes()
        else:
            action, material = wix_inputs(util, sources, arch)
            require(action == image.read_bytes(), 'Installer custom action differs from the WiX extension')
            actions = [row for row in rows if int(row['Type']) != 19]
    if not process_guard and facts.get('servicePredecessor'):
        resets = [r for r in actions if int(r['Type']) == 51]
        require(sorted((r['Action'], r['Source'], r['Target']) for r in resets) == [
            ('ResetServiceGate', 'IFW_SERVICE_GATE', ''), ('ResetServiceProduct', 'IFW_SERVICE_163', '')],
            'Unexpected service trial property reset')
        actions = [r for r in actions if r not in resets]
    require(actions and all(r['Source'] == action_stream.removeprefix('Binary.') and
                            int(r['Type']) & 0x3f == 1 for r in actions), 'Unexpected executable action')
    installed, portable_spdx = portable_members(portable, facts)
    if resource := facts.get('eventMessages'):
        pin = (verify_candidate(msi, facts, portable, event_compiler)
               if 'architecture' in facts else resource_pin(facts))
        require(resource['sha256'] == pin['dllSha256'] and resource['compilerSha256'] == pin['compilerSha256']
                and revision == pin['revision'], 'Unrecognized native message resource')
        installed[MESSAGE] = resource['sha256']
        material['project/Messages.mc'] = subprocess.check_output(
            ['git', 'show', revision+':'+MESSAGE_SOURCE], cwd=ROOT)
        require(event_compiler is not None and build.digest(event_compiler) == pin['compilerSha256'],
                'Expected the original message compiler receipt')
        material['project/message-compiler.json'] = event_compiler.read_bytes()
        compilation = json.loads(material['project/message-compiler.json'])
        require(compilation['revision'] == revision and compilation['dll']['sha256'] == installed[MESSAGE]
                and compilation['source']['sha256'] == sha(material['project/Messages.mc']),
                'The message source does not match the compiled resource')
    elif event_compiler is not None:
        raise ValueError('This MSI has no compiled message resource')
    files = cabinet_files(msi, installed, directory)
    evidence = project_evidence(facts, files, compilation) if process_guard else None
    if 'applicationTarget' in facts:
        import application_licenses
        require(process_guard and 'sourceBinder' in facts, 'LLVM-MinGW requires the private SDK and process guard')
        evidence['applications'] = application_licenses.inspect(portable, facts, files, evidence['documentGrant'])
    material['portable.spdx.json'] = portable_spdx
    doc = spdx_document(facts, files, action, portable_spdx, material.get('project/Messages.mc'),
                        material if process_guard else None, evidence)
    entry = dict(stream=action_stream, sha256=sha(action), entryPoints=sorted({r['Target'] for r in actions}))
    if process_guard:
        entry.update(sourceCommit=revision, sourceSha256=facts['processGuard']['sourceSha256'],
                     builderSha256=facts['processGuard']['builderSha256'], license=PROJECT_LICENSE,
                     receiptSha256=sha(material[GUARD_RECEIPT]))
    else:
        entry.update(sourceCommit=WIX_REVISION, sourceUrl=WIX_REPO+'/tree/'+WIX_REVISION,
                     sourceSha256=WIX_SOURCE, nugetSha256=build.UTIL)
    report = dict(revision=revision, msiSha256=digest, portableSha256=facts['archiveSha256'],
                  installed=files, installerAction=entry)
    if evidence:
        report['projectLicenseEvidence'] = evidence
    for leaf, obj in [('installer.spdx.json', doc), ('inventory.json', report)]:
        material[leaf] = (json.dumps(obj, indent=2, sort_keys=True)+'\n').encode()
    return material


def write(path, members):
    with tempfile.TemporaryDirectory(dir=path.parent) as stage:
        candidate = Path(stage)/'companion.zip'
        with zipfile.ZipFile(candidate, 'x') as archive:
            for name, data in sorted(members.items()):
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data)
        os.link(candidate, path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('msi','build_receipt','portable'):
        parser.add_argument(field, type=Path)
    parser.add_argument('util_nupkg', nargs='?', type=Path)
    parser.add_argument('wix_sources', nargs='?', type=Path)
    parser.add_argument('output_zip', type=Path)
    parser.add_argument('--event-compiler', type=Path, help='original compiler.json for the native event message resource')
    parser.add_argument('--process-guard', action='store_true', help='verify the first-party process guard')
    args = parser.parse_args(argv)
    if args.process_guard:
        if args.util_nupkg or args.wix_sources or not args.event_compiler:
            parser.error('Use --process-guard with --event-compiler and no Util or WiX source archive.')
    elif not args.util_nupkg or not args.wix_sources:
        parser.error('Supply the original Util and WiX source archives or select --process-guard.')
    write(args.output_zip, inventory(args.msi, args.build_receipt, args.portable, args.util_nupkg, args.wix_sources,
                                     args.event_compiler, process_guard=args.process_guard))


if __name__ == '__main__':
    main()
