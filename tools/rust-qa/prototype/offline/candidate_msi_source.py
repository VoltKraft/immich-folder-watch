"""Keep exact project directions and the license beside each private Windows installer."""
import argparse
from contextlib import contextmanager
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from candidate_receipt import PROJECT

ROOT = Path(__file__).resolve().parents[4]
LABELS = {'x64': 'x64', 'arm64': 'arm64-experimental'}
LINKED = ('prototype.msi', 'build.json', 'sdk.json', 'host.json')
ATTACHED = ('SOURCE.txt', 'LICENSE')
FINAL = ('prototype.msi', 'companion.zip', 'build.json', 'sdk.json', 'host.json', *ATTACHED)
MESSAGE = 'ImmichFolderWatchMessages.dll'
GUARD = 'process-guard.dll'
DIRECTIONS_FORMAT = 3
# Product stagers that issued the original text, before the WiX source references.
EARLIER_STAGERS = {
    '662cd60971f56314ec6487367efe3a5a9bdd782dc3c70cc77859a4fe3c0562ab',  # dabdd611
    '1dd0217a102ec7fd65ecd53ccbf0ebd08e516e9abe91fb92d0dccdcb3a6d66db',  # 6aaf2fa3
    '346f2a2e5b02cf4b70df956e461caf5ef8353b7863d787da1a09c5c91d64a77b',  # 32a3361f
    'd36723810a08890a33c60fe5c29fad201c0de5daba93da743096113a5dad1803',  # 729c4ea9
    'ba104377924bf1020a490b5833106e36eb803d9517145df4660b27edf7ab9f40',  # 4e5c443e
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=ROOT,
                                   env=dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1'))


def source_format(revision):
    """Choose directions from the committed producer, never from a supplied installer ZIP."""
    raw = git('cat-file', 'blob', revision + ':tools/rust-qa/prototype/offline/candidate_msi_source.py')
    if digest(raw) in EARLIER_STAGERS:
        return 1
    if digest(raw) == '72b1c5db7ec267732fef1cf58ca32b948e46539faae1951f425deb313d533cd0':  # 56dae546
        return 2
    require(b'DIRECTIONS_FORMAT = 3' in raw.splitlines(), 'Review the MSI directions format')
    return DIRECTIONS_FORMAT


def wix_directions(revision, binder):
    """Bind the retrieval instructions to the project's recipes and the actual generator."""
    saved = sys.path[:]
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'msi'))
        import wix_candidate_sources as editable
        import wix_project_texts as recipes
    finally:
        sys.path[:] = saved
    base = 'tools/rust-qa/prototype/msi/'
    manifest = base + 'wix-edited-recipes.sha256'
    license_path = base + editable.LICENSE.name
    pins = recipes.paths(git('cat-file', 'blob', revision + ':' + manifest))
    # This additional producer is newer than the 52-file recipe list.
    pins[base + 'wix_candidate_sources.py'] = 'd7306380be2f7c94516a25b5eeaf4118a06936bc8c017e1240ca9880141090ba'
    for path, pin in pins.items():
        require(digest(git('cat-file', 'blob', revision + ':' + path)) == pin, 'Different WiX recipe ' + path)
    require(pins[license_path] == editable.paths.MS_RL
            and editable.wix_git_texts.REVISION == editable.sdk.WIX_REVISION
            and binder['sourceSha256'] == editable.sdk.WIX_SOURCE
            and binder['generatorSha256'] == editable.sdk.text.MODIFIED, 'Different WiX SDK source or generator')
    return f"""
WiX 6.0.2 source for the private 179-file SDK
https://github.com/wixtoolset/wix/tree/{editable.sdk.WIX_REVISION}
The project pack supplies the build recipes and the full Microsoft Reciprocal
License (MS-RL). Obtain the matching editable source tree separately.
SHA-256 {recipes.MANIFEST}  {manifest}
SHA-256 {editable.paths.MS_RL}  {license_path}

Follow "Prepare a clean project and editable sources" in the guide above.
Use {base}wix_git_texts.py texts
and wix_candidate_sources.py --original-texts with the separate dotnet/standard MIT text.
https://raw.githubusercontent.com/dotnet/standard/18a36291e48808fa7ef2d00a764ceb1ec95645a5/LICENSE.TXT
SHA-256 {editable.upstream.MIT}  dotnet/standard LICENSE.TXT

Verify SHA256SUMS in the resulting 1,033-file selection before editing a copy.
SHA-256 {editable.MANIFEST}  SHA256SUMS
SHA-256 {binder['generatorSha256']}  adapted/{editable.paths.GENERATOR}
Keep README.md, LICENSE.TXT (MS-RL), OSMFEULA.txt, notices/SimpleJson.txt,
all original notices and the three adaptations together. The credited app.config
differs from the serialized SDK configuration. Keep the SDK and upstream TAR private.
For each distributed file containing WiX code, provide its source under MS-RL
with the complete license. Report missing materials to the provider.

"""


def sdk_checks():
    """Load the observer's reviewed WiX recipes, never code from a download."""
    saved = sys.path[:]
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'msi'))
        import private_receipts
        import wix_sdk_offline
        return private_receipts, wix_sdk_offline
    finally:
        sys.path[:] = saved


def unique(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), 'Repeated MSI receipt field')
    return fields


def verify_sdk_record(record):
    # Both original e2845a6c builds and the native recipient reader agree on
    # every field except the two NuGet container digests before normalization.
    package = record['package'].copy()
    packs = package.pop('rawPackSha256')
    require(isinstance(packs, list) and len(packs) == 2
            and all(isinstance(v, str) and re.fullmatch('[a-f0-9]{64}', v) for v in packs),
            'Invalid SDK pack hashes')
    raw = (json.dumps(dict(record, package=package), sort_keys=True, indent=2) + '\n').encode()
    require(digest(raw) == '1675cf3104b81125a564738fa552ea53bca7ae8a1201130601335348c18d33c4',
            'Review changed SDK compilation inputs')


def check_sdk(facts, sdk_raw, host_raw):
    """Check the actual compiler inputs independently of the hosted image update cycle."""
    checks, offline = sdk_checks()
    host = json.loads(host_raw, object_pairs_hook=unique)
    require(isinstance(host, dict) and host.keys() == checks.HOST.keys()
            and all(isinstance(value, str) for value in host.values())
            and all(host[key] == checks.HOST[key] for key in ('runner', 'image', 'product', 'channel'))
            and re.fullmatch(r'[0-9]{8}\.[0-9]+\.[0-9]+', host['imageVersion'])
            and re.fullmatch(r'18\.[0-9]+\.[0-9]+', host['displayVersion'])
            and re.fullmatch(r'18\.[0-9]+\.[0-9]+\.[0-9]+', host['installationVersion'])
            and host['displayVersion'].split('.')[:2] == host['installationVersion'].split('.')[:2],
            'Review the hosted Visual Studio installation')
    record = json.loads(sdk_raw, object_pairs_hook=unique)
    try:
        # Includes the 179-file layout, normalized package, both fixtures, native
        # tools, managed references and packer. Raw NuGet ZIP hashes can vary.
        files = offline.verify_build(checks, record)
        package = record['package']
        verify_sdk_record(record)
        binder = dict(host='x64', compilerSha256=record['binding']['compilerSha256'],
                      sourceSha256=record['sourceSha256'], creator=checks.sdk.binding.CREATOR,
                      generatorSha256=record['generatorSha256'])
        require(facts['sdkSha256'] == package['sha256'] and facts['sourceBinder'] == binder
                and facts['sha256'] != record['binding']['targets'][facts['architecture']]['sha256'],
                'Different product SDK or binder')
        payload = [*facts['files'].values(), facts['processGuard']['sha256'], facts['eventMessages']['sha256']]
        require(set(files.values()).isdisjoint(payload), 'SDK file in product')
    except (AttributeError, IndexError, KeyError, TypeError) as error:
        raise ValueError('Malformed MSI or SDK receipt') from error


def build_number(revision, first_parent_count=None):
    """Only a one-commit recipient may use a separately authenticated first-parent count."""
    shallow = git('rev-parse', '--is-shallow-repository').strip()
    if first_parent_count is None:
        require(shallow == b'false', 'Use full observer history or supply the independent recipient count')
        count = int(git('rev-list', '--first-parent', '--count', revision))
    else:
        require(shallow == b'true' and git('rev-parse', 'HEAD').decode().strip() == revision
                and git('rev-list', '--count', 'HEAD').strip() == b'1', 'Expected a one-commit recipient checkout')
        count = first_parent_count
    require(type(count) is int and 0 < count <= 65535, 'Invalid MSI first-parent count')
    return count


def files(revision, arch, source, facts, hashes, *, first_parent_count=None):
    require(re.fullmatch('[a-f0-9]{40}', revision) and arch in LABELS
            and all(type(source[key]) is int and source[key] > 0 for key in ('id', 'run'))
            and re.fullmatch('[a-f0-9]{64}', source['sha256']), 'Invalid MSI source reference')
    require(facts['revision'] == revision and facts['architecture'] == arch
            and facts['experimental'] is (arch == 'arm64')
            and facts['sha256'] == facts['repeatedSha256'] == hashes['prototype.msi'], 'Different MSI build')
    count = build_number(revision, first_parent_count)
    require(facts['version'] == f'0.2.{count}', 'Different MSI build number')
    kit = (f'For x64 also verify windows-x64-sources-{revision}.zip.'
           if arch == 'x64' else 'ARM64 is experimental. The separate x64 compiler kit targets x64 only.')
    version = source_format(revision)
    wix = wix_directions(revision, facts['sourceBinder']) if version >= 2 else ''
    if version >= 3 and arch == 'x64':
        kit += '''
For a separate x64 reconstruction using only this final Actions ZIP and the
project Actions ZIP, see "Two-download Windows x64 reconstruction" in
docs/rust/candidate-project-receipts.md and run recipient_installer.py.
Obtain the authenticated Windows listing, full observer history, dependencies
and authorized tools separately. Rebuild the portable and support files locally.'''
    text = f"""Immich Folder Watch private Windows installer for {LABELS[arch]}
Revision {revision}
Version {facts['version']} from first-parent count {count}
SHA-256 {hashes['prototype.msi']}  prototype.msi
SHA-256 {hashes['build.json']}  build.json
SHA-256 {hashes['sdk.json']}  sdk.json
SHA-256 {hashes['host.json']}  host.json

The project code uses GNU AGPL version 3 only. See LICENSE. No warranty.
Download the matching project and build instructions with the same account
https://github.com/VoltKraft/immich-folder-watch/actions/runs/{source['run']}/artifacts/{source['id']}
{PROJECT}-{revision}.zip
SHA-256 {source['sha256']}

Check the original ZIPs against the authenticated Actions listing before use.
Keep the sources and notices with this copy. The link expires. If access
fails, contact the provider of this copy for the matching materials.
Follow README.md in the project ZIP to verify and restore project.pack.
Use tools/rust-qa/prototype/msi/README.md in that tree with the same run's
windows-support-{arch}, windows-compiler-{arch} and windows-payload-{arch}
downloads for this commit. Verify the dependencies in inputs.json separately.
{kit}

The regular MSI builder requires full history for the build number.
For the modified WiX 6.0.2 compiler see docs/rust/wix-candidate-rebuild.md.
Obtain its matching sources and authorized Windows tools separately.
{wix}Check the installed third-party-notices.zip and the final companion.zip.
The final installer download is
private-rust-msi-{LABELS[arch]}-{revision}.zip
This record does not establish complete source delivery or redistribution rights.
"""
    return {'SOURCE.txt': text.encode(), 'LICENSE': git('cat-file', 'blob', revision + ':LICENSE')}


def stage(mode, arch, root):
    """Write once on the Windows binder and compare on Linux before inventory."""
    expected = set(LINKED)
    if mode == 'verify':
        expected.update(ATTACHED)
    require(mode in ('stage', 'verify') and {p.name for p in root.iterdir()} == expected
            and all(p.is_file() and not p.is_symlink() for p in root.iterdir()), 'Unexpected linked MSI files')
    source = dict(run=int(os.environ['GITHUB_RUN_ID']), id=int(os.environ['SOURCE_ID']),
                  sha256=os.environ['SOURCE_DIGEST'].removeprefix('sha256:'))
    records = {name: (root / name).read_bytes() for name in LINKED if name.endswith('.json')}
    hashes = {name: digest(raw) for name, raw in records.items()}
    with (root / 'prototype.msi').open('rb') as stream:
        hashes['prototype.msi'] = hashlib.file_digest(stream, 'sha256').hexdigest()
    facts = json.loads(records['build.json'], object_pairs_hook=unique)
    extra = files(os.environ['GITHUB_SHA'], arch, source, facts, hashes)
    check_sdk(facts, records['sdk.json'], records['host.json'])
    for name, data in extra.items():
        if mode == 'stage':
            with (root / name).open('xb') as out:
                out.write(data)
        else:
            require((root / name).read_bytes() == data, 'Different linked MSI ' + name)


def members(package, names, message='Unexpected MSI download members'):
    require(len(package.namelist()) == len(names) and set(package.namelist()) == names and all(
        item.orig_filename == item.filename and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
        and not item.external_attr & (0x08 | 0x10 | 0x40 | 0x400) for item in package.infolist()),
        message)


def check_payload(payload, facts, source):
    """Bind the matching portable ZIP and both native compiler receipts to this MSI."""
    from candidate_binaries import check_payload_texts
    from candidate_packs import member

    arch, revision = facts['architecture'], facts['revision']
    portable = f'immich-folder-watch-windows-{arch}.zip'
    check_payload_texts(payload, revision, arch, source)
    target = {'x64': 'x86_64', 'arm64': 'aarch64'}[arch] + '-pc-windows-'
    require(facts['target'] == target + 'msvc' and facts['applicationTarget'] == target + 'gnullvm'
            and member(payload, portable) == facts['archiveSha256'], 'Different MSI portable payload')
    if arch == 'x64':
        record = json.loads(payload.read('windows-package.json'))
        require(record['revision'] == revision
                and record['packageSha256'] == record['repeatSha256'] == facts['archiveSha256']
                and record['entries'] == {k: v for k, v in facts['files'].items() if k != 'SHA256SUMS'},
                'Different x64 portable receipt')
    guard = facts['processGuard']
    require(guard == json.loads(payload.read('process-guard/compiler.json'))
            and guard['revision'] == revision and guard['architecture'] == arch
            and guard['target'] == facts['target'] and guard['name'] == GUARD
            and guard['sha256'] == guard['repeatedSha256'] == member(payload, 'process-guard/' + GUARD),
            'Different MSI process guard')
    raw = payload.read('message-resource/compiler.json')
    event = json.loads(raw)
    require(event['revision'] == revision and event['target'] == facts['target']
            and event['dll']['name'] == MESSAGE
            and event['dll']['sha256'] == member(payload, 'message-resource/' + MESSAGE)
            and facts['eventMessages'] == dict(name=MESSAGE, sha256=event['dll']['sha256'], compilerSha256=digest(raw)),
            'Different MSI message resource')


@contextmanager
def spdx_modules():
    """Use only the trusted observer's installer generators."""
    saved = sys.path[:]
    try:
        prototype = Path(__file__).resolve().parents[1]
        sys.path[:0] = [str(prototype / "msi"), str(prototype)]
        import installer_terms
        import inventory
        yield installer_terms, inventory
    finally:
        sys.path[:] = saved


class Portable(BytesIO):
    """Present the same inner ZIP to stream and path readers without unpacking to disk."""
    def read_bytes(self):
        return self.getvalue()


def check_project_sources(facts, event):
    """The companion and build receipt are from one download. Authenticate their claims against Git."""
    revision = facts['revision']
    guard = facts['processGuard']
    require(re.fullmatch('[a-f0-9]{40}', revision) and guard['revision'] == event['revision'] == revision
            and guard['architecture'] == facts['architecture'] and guard['target'] == event['target'] == facts['target'],
            'Different MSI source revision or target')
    sources = {'prototype/msi/candidate.py': facts['builderSha256'],
               'prototype/msi/build.py': facts['baseBuilderSha256'],
               'prototype/msi/process_guard.py': guard['builderSha256'],
               'prototype/msi/process_guard.rs': guard['sourceSha256'],
               'prototype/msi/named_imports.py': guard['importBuilderSha256'],
               'platform-logs/Messages.mc': event['source']['sha256']}
    for path, claimed in sources.items():
        actual = git('cat-file', 'blob', revision + ':tools/rust-qa/' + path)
        require(digest(actual) == claimed, 'Different committed MSI source ' + path)


def check_compilers(image, facts, event):
    """Check the same generated imports and SDK-free tools without the intermediate compiler ZIP."""
    from candidate_binaries import verify_tools

    with ZipFile(image) as package:
        name, = [n for n in package.namelist() if n.endswith('/Start-Immich-Folder-Watch-compiler.json')]
        starter = json.loads(package.read(name), object_pairs_hook=unique)
    require(starter['revision'] == facts['revision'] and starter['target'] == facts['target']
            and not {'windowsSdkVersion', 'vcToolsVersion'} & event.keys(), 'Different MSI compiler inputs')
    verify_tools(facts['architecture'], starter, event, facts['processGuard'])


def check_companion(archive, facts, guard_image, portable_image):
    """Check the final inventory against the same build and compiler inputs as the linked installer."""
    from candidate_packs import member

    members(archive, {'inventory.json', 'installer.spdx.json', 'portable.spdx.json', 'project/Messages.mc',
                      'project/message-compiler.json', 'project/process-guard.json',
                      'project/process_guard.py', 'project/process_guard.rs'})
    inventory_raw = archive.read('inventory.json')
    report = json.loads(inventory_raw, object_pairs_hook=unique)
    require(report.keys() == {'revision', 'msiSha256', 'portableSha256', 'installed', 'installerAction',
                              'projectLicenseEvidence'}, 'Different MSI companion inventory fields')
    installed = facts['files'] | {MESSAGE: facts['eventMessages']['sha256']}
    require(report['revision'] == facts['revision'] and report['msiSha256'] == facts['sha256']
            and report['portableSha256'] == facts['archiveSha256']
            and {k: v['sha256'] for k, v in report['installed'].items()} == installed,
            'Different MSI companion inventory')
    guard = facts['processGuard']
    action = report['installerAction']
    raw = archive.read('project/process-guard.json')
    event = archive.read('project/message-compiler.json')
    compilation = json.loads(event, object_pairs_hook=unique)
    require(digest(guard_image) == guard['sha256'], 'Different MSI process guard')
    require(json.loads(raw, object_pairs_hook=unique) == guard and action['receiptSha256'] == digest(raw)
            and action['sourceCommit'] == facts['revision'] and action['sha256'] == guard['sha256']
            and member(archive, 'project/process_guard.py') == guard['builderSha256']
            and member(archive, 'project/process_guard.rs') == guard['sourceSha256']
            and digest(event) == facts['eventMessages']['compilerSha256']
            and member(archive, 'project/Messages.mc') == compilation['source']['sha256'],
            'Different MSI companion sources')
    check_project_sources(facts, compilation)
    name = 'immich-folder-watch-windows-' + facts['architecture']
    portable_raw = archive.read('portable.spdx.json')
    portable = json.loads(portable_raw, object_pairs_hook=unique)['packages'][0]
    require(portable['name'] == name and portable['versionInfo'] == facts['revision'],
            'Different MSI companion SPDX package')

    # Preserve the producer document, including open decisions. A later assessment is a separate file.
    with spdx_modules() as (terms, inventory):
        import application_licenses

        files = report['installed']
        evidence = inventory.project_evidence(facts, files, compilation)
        require(digest(portable_image) == facts['archiveSha256'], 'Different MSI portable payload')
        with Portable(portable_image) as image:
            _, original = inventory.portable_members(image, facts)
            require(original == portable_raw, 'Different portable SPDX document')
            check_compilers(image, facts, compilation)
            evidence['applications'] = application_licenses.inspect(image, facts, files, evidence['documentGrant'])
        expected_report = dict(report, projectLicenseEvidence=evidence)
        require(inventory_raw == (json.dumps(expected_report, indent=2, sort_keys=True) + '\n').encode()
                and action['license'] == inventory.PROJECT_LICENSE,
                'Different MSI project license evidence')
        material = {key: archive.read(key) for key in (*inventory.GUARD_SOURCES, inventory.GUARD_RECEIPT)}
        expected = inventory.spdx_document(facts, files, guard_image, portable_raw, archive.read('project/Messages.mc'),
                                           material, evidence)
        terms.partition(expected, files, digest(guard_image))
    require(archive.read('installer.spdx.json') == (json.dumps(expected, indent=2, sort_keys=True) + '\n').encode(),
            'Different MSI companion SPDX document')
    return report


def readback(raw, facts, report, guard):
    with spdx_modules():
        import installer_readback
        return installer_readback.verify(raw, facts, report, guard)


def final_download(last, revision, arch, source, license_text, guard_image, portable_image, first=None,
                   *, first_parent_count=None):
    """The recipient may supply a locally compiled guard in place of the intermediate downloads."""
    from candidate_packs import member

    members(last, {*FINAL, 'SHA256SUMS'})
    hashes = {name: member(last, name) for name in FINAL}
    sums = ''.join(f'{value}  {name}\n' for name, value in hashes.items()).encode()
    require(last.read('SHA256SUMS') == sums, 'Different final MSI manifest')
    if first is not None:
        require(all(member(first, name) == hashes[name] for name in (*LINKED, *ATTACHED)),
                'Different linked and final MSI files')
    facts = json.loads(last.read('build.json'), object_pairs_hook=unique)
    require(first_parent_count is None or (arch == 'x64' and first is None),
            'A full MSI import requires observer history')
    extra = files(revision, arch, source, facts, hashes, first_parent_count=first_parent_count)
    require(extra['LICENSE'] == license_text and all(digest(data) == hashes[name]
                                                     for name, data in extra.items()),
            'Different MSI source directions or license')
    check_sdk(facts, last.read('sdk.json'), last.read('host.json'))
    with ZipFile(BytesIO(last.read('companion.zip'))) as companion:
        report = check_companion(companion, facts, guard_image, portable_image)
        guard_record = member(companion, 'project/process-guard.json')
    container = readback(last.read('prototype.msi'), facts, report, guard_image)
    row = dict(revision=revision, sourceId=source['id'], msiSha256=hashes['prototype.msi'], container=container,
               sdkReceiptSha256=hashes['sdk.json'], hostSha256=hashes['host.json'],
               sdkSha256=facts['sdkSha256'],
               buildSha256=hashes['build.json'], portableSha256=facts['archiveSha256'],
               version=facts['version'], directionsSha256=hashes['SOURCE.txt'],
               licenseSha256=hashes['LICENSE'])
    return row, facts, guard_record


def check(directory, records, revision):
    """Compare both stages to the verified early project from candidate_receipt."""
    from candidate_packs import archive

    source = records[PROJECT]
    with archive(directory, source) as project:
        license_text = project.read('LICENSE')
    result = {}
    for arch, label in LABELS.items():
        linked, final = records['windows-linked-' + arch], records['private-rust-msi-' + label]
        payload = records['windows-payload-' + arch]
        require(linked['run'] == final['run'] == payload['run'] == source['run'], 'Different MSI workflow run')
        with archive(directory, linked) as first, archive(directory, final) as last:
            members(first, {*LINKED, *ATTACHED})
            with archive(directory, payload) as package:
                row, facts, _ = final_download(last, revision, arch, source, license_text,
                                               package.read('process-guard/' + GUARD),
                                               package.read(f'immich-folder-watch-windows-{arch}.zip'), first)
                check_payload(package, facts, source)
            result[arch] = row
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'verify'))
    parser.add_argument('arch', choices=LABELS)
    parser.add_argument('linked', type=Path)
    args = parser.parse_args()
    stage(args.mode, args.arch, args.linked)
