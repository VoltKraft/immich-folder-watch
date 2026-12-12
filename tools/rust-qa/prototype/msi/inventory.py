"""Verify the private Windows MSI's cabinet and installer-only code, and emit its source and notice companion."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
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
MESSAGE = 'ImmichFolderWatchMessages.dll'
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


def spdx_document(facts, files, action, portable_spdx, message_source=None):
    portable_doc = json.loads(portable_spdx)
    digest = facts['sha256']
    arch = facts.get('architecture', 'x64')
    name = f'immich-folder-watch-windows-{arch}-msi'
    root = 'SPDXRef-Installer'
    relates = [dict(spdxElementId=root, relationshipType='GENERATED_FROM',
                    relatedSpdxElement='DocumentRef-Portable:'+portable_doc['documentDescribes'][0])]
    spdx_files = []
    def add_file(path, digest, sha1, kind, comment):
        identifier = 'SPDXRef-File-'+str(len(spdx_files)+1)
        spdx_files.append(dict(SPDXID=identifier, fileName='./'+path, checksums=checksums(digest, sha1),
                               fileTypes=[kind], licenseConcluded='NOASSERTION', copyrightText='NOASSERTION',
                               comment=comment))
        relates.append(dict(spdxElementId=root, relationshipType='CONTAINS', relatedSpdxElement=identifier))
        return identifier
    for filename, row in sorted(files.items()):
        kind = 'TEXT'
        if filename.lower().endswith(('.exe', '.dll')):
            kind = 'BINARY'
        elif filename.endswith('.zip'):
            kind = 'ARCHIVE'
        identifier = add_file(row['directory']+'/'+filename, row['sha256'], row['sha1'], kind,
                              'Windows Installer File '+row['cabinetId'])
        if filename == MESSAGE:
            require(message_source is not None, 'Missing message source')
            spdx_files.append(dict(SPDXID='SPDXRef-MessageSource', fileName='./project/Messages.mc',
                              checksums=checksums(sha(message_source), spdx_sha1(message_source)), fileTypes=['SOURCE'],
                              licenseConcluded='NOASSERTION', copyrightText='NOASSERTION'))
            relates.append(dict(spdxElementId=identifier, relationshipType='GENERATED_FROM',
                                relatedSpdxElement='SPDXRef-MessageSource'))
    binary = add_file(ACTION_STREAMS[arch], sha(action), spdx_sha1(action), 'BINARY',
             f'Installer-only WiX 6.0.2 custom action. The identical {arch} image is {ACTION_IMAGES[arch]} '
             'in the NuGet extension. The companion includes the pinned source '
             'archive and its MS-RL license. Native linked inputs require separate review.')
    wix_source = dict(name='WiX Toolset source', SPDXID='SPDXRef-WiXSource', versionInfo=WIX_REVISION,
                      primaryPackagePurpose='SOURCE', downloadLocation=WIX_REPO+'/archive/'+WIX_REVISION+'.tar.gz',
                      filesAnalyzed=False, licenseDeclared='MS-RL', licenseConcluded='NOASSERTION',
                      copyrightText='Copyright (c) .NET Foundation and contributors.', checksums=checksums(WIX_SOURCE))
    relates.append(dict(spdxElementId=binary, relationshipType='GENERATED_FROM', relatedSpdxElement='SPDXRef-WiXSource'))
    file_hashes = sorted([row['sha1'] for row in files.values()] + [spdx_sha1(action)])
    return dict(spdxVersion='SPDX-2.3', dataLicense='CC0-1.0', SPDXID='SPDXRef-DOCUMENT', name=name,
               documentNamespace='https://github.com/VoltKraft/immich-folder-watch/spdx/'+name+'-'+digest,
               creationInfo=dict(created=portable_doc['creationInfo']['created'], creators=['Tool: IFW MSI inventory']),
               documentDescribes=[root], packages=[dict(name=name, SPDXID=root, versionInfo=facts['version'],
               downloadLocation='NOASSERTION', filesAnalyzed=True, licenseConcluded='NOASSERTION',
               licenseInfoFromFiles=['NOASSERTION'],
               packageVerificationCode=dict(packageVerificationCodeValue=spdx_sha1(''.join(file_hashes).encode())),
               licenseDeclared='NOASSERTION', copyrightText='NOASSERTION', checksums=checksums(digest)), wix_source],
               externalDocumentRefs=[dict(externalDocumentId='DocumentRef-Portable',
               spdxDocument=portable_doc['documentNamespace'], checksum=checksums(sha(portable_spdx))[0])],
               files=spdx_files, relationships=relates)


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


def windows_recipe(directory, arch, revision):
    """Reconstruct the bytes emitted by ElementTree on the native WiX host."""
    import candidate
    with tempfile.TemporaryDirectory() as work:
        expected, template = candidate.prepare(directory, Path(work), arch, revision)
        # The XML writer uses native newlines even with encoding='utf-8'.
        # Only the Windows byte stream is admissible, including its derived UUID.
        xml = template.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    expected.pop('packageCode')
    expected['templateSha256'] = sha(xml)
    code = uuid.uuid5(candidate.FAMILIES[arch], json.dumps(expected, sort_keys=True))
    expected['packageCode'] = '{' + str(code).upper() + '}'
    return expected


def verify_candidate(msi, facts, portable, compiler):
    """Repeat the recipe from the original portable ZIP and check the compiled transaction."""
    arch = facts['architecture']
    require(compiler == portable.parent / 'message-resource/compiler.json', 'Use the original candidate inputs')
    expected = windows_recipe(portable.parent, arch, facts['revision'])
    require(expected == {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')},
            'MSI recipe differs from the original product inputs')
    summary = subprocess.check_output(['msiinfo', 'suminfo', msi], text=True, env={**os.environ, 'LC_ALL': 'C'})
    require(re.search(rf'^template:\s*{arch};', summary, re.I | re.M) and
            facts['packageCode'].lower() in summary.lower(), 'Unexpected MSI platform or package code')
    sequence = {r['Action']: int(r['Sequence']) for r in table(msi, 'InstallExecuteSequence')}
    suffix = ACTION_STREAMS[arch].rsplit('_', 1)[1]
    require(sequence['Wix4CloseApplications_' + suffix] < sequence['RefuseActivePrototype']
            < sequence['InstallValidate'] < sequence['InstallInitialize']
            < sequence['RemoveExistingProducts'] < sequence['InstallFinalize'],
            'Installer must refuse active applications before removal inside the rollback transaction')
    return dict(revision=facts['revision'], dllSha256=expected['eventMessages']['sha256'],
                compilerSha256=expected['eventMessages']['compilerSha256'])


def inventory(msi, receipt, portable, util, sources, event_compiler=None):
    facts = json.loads(receipt.read_bytes())
    digest = build.digest(msi)
    require(digest == facts['sha256'] == facts['repeatedSha256'] and
            build.digest(portable) == facts['archiveSha256'] and facts['utilSha256'] == build.UTIL,
            'MSI, portable archive and double-build receipt must agree')
    revision = facts['revision']
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected a full product revision')
    directory = product_directory(msi, facts)
    arch = facts.get('architecture', 'x64')
    action_stream = ACTION_STREAMS[arch]
    action, material = wix_inputs(util, sources, arch)
    streams = subprocess.check_output(['msiinfo', 'streams', msi]).decode('utf-8').splitlines()
    require(sorted(streams) == sorted(['prototype.cab', action_stream, '\x05SummaryInformation']),
            'Unexpected MSI stream inventory')
    with tempfile.TemporaryDirectory() as work:
        # Exporting a binary table writes its stream into the supplied directory.
        binary_rows = table(msi, 'Binary', work)
        require(binary_rows == [{'Name': action_stream.removeprefix('Binary.'), 'Data': action_stream}],
                'Unexpected MSI Binary table')
        require(action == (Path(work)/'Binary'/action_stream).read_bytes(),
                'Installer custom action differs from the WiX extension')
    actions = [row for row in table(msi, 'CustomAction') if int(row['Type']) != 19]
    if facts.get('servicePredecessor'):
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
            ['git', 'show', revision+':tools/rust-qa/platform-logs/Messages.mc'], cwd=ROOT)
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
    material['portable.spdx.json'] = portable_spdx
    doc = spdx_document(facts, files, action, portable_spdx, material.get('project/Messages.mc'))
    report = dict(revision=revision, msiSha256=digest, portableSha256=facts['archiveSha256'],
                  installed=files, installerAction=dict(stream=action_stream, sha256=sha(action),
                  sourceCommit=WIX_REVISION, sourceUrl=WIX_REPO+'/tree/'+WIX_REVISION,
                  sourceSha256=WIX_SOURCE, nugetSha256=build.UTIL, entryPoints=sorted({r['Target'] for r in actions})))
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('msi','build_receipt','portable','util_nupkg','wix_sources','output_zip'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--event-compiler', type=Path, help='original compiler.json for the native event message resource')
    args = parser.parse_args()
    write(args.output_zip, inventory(args.msi, args.build_receipt, args.portable, args.util_nupkg, args.wix_sources,
                                     args.event_compiler))
