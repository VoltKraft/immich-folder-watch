"""Compile a private Rust candidate MSI from one architecture's current compiler outputs."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile

import build
import wix_sdk_text

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
import windows_codegen

# Normalized reduced SDK at 6e28e922. The full compile-only layout is never executable here.
PRIVATE_SDK = '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0'
TARGETS = {arch: target for target, arch in windows_codegen.ARCHITECTURES.items()}
APPLICATION_TARGETS = {arch: target.removesuffix('msvc') + 'gnullvm' for arch, target in TARGETS.items()}
FAMILIES = {'x64': build.FAMILY, 'arm64': uuid.uuid5(build.FAMILY, 'experimental arm64')}
NAMESPACE = '{http://wixtoolset.org/schemas/v4/wxs}'
MESSAGE = runpy.run_path(str(HERE.parents[1] / 'platform-logs/build_message_dll.py'))


def identity(arch, revision):
    """Use a private monotonically increasing MSI build number on the rewrite branch."""
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()

    if git('rev-parse', 'HEAD') != revision or git('rev-parse', '--is-shallow-repository') != 'false':
        raise ValueError('Use the full candidate checkout at the compiler revision')
    count = int(git('rev-list', '--first-parent', '--count', 'HEAD'))
    if not 0 < count <= 65535:
        raise ValueError('Private MSI build number outside the installer range')
    return dict(revision=revision, architecture=arch, target=TARGETS[arch], experimental=arch == 'arm64',
                upgradeCode=str(FAMILIES[arch]), version=f'0.2.{count}',
                productCode='{' + str(uuid.uuid5(FAMILIES[arch], 'product ' + revision)).upper() + '}')


def use_process_guard(package):
    """Keep the original template reproducible for earlier WiX Util receipts."""
    observers = package.findall(NAMESPACE[:-1] + '/util}CloseApplication')
    if sorted(node.get('Target') for node in observers) != [
            'immich-folder-watch-worker.exe', 'immich-folder-watch.exe']:
        raise ValueError('The template observes different processes')
    for node in observers:
        package.remove(node)
    ET.SubElement(package, NAMESPACE + 'Binary', Id='IfwProcessGuard', SourceFile='$(var.ProcessGuard)')
    ET.SubElement(package, NAMESPACE + 'CustomAction', Id='ObservePrototype', BinaryRef='IfwProcessGuard',
                  DllEntry='IfwObserveProcesses', Execute='immediate', Return='check')
    sequence = package.find(NAMESPACE + 'InstallExecuteSequence')
    observe, refuse = sequence.findall(NAMESPACE + 'Custom')
    if (observe.get('Action') != 'override Wix4CloseApplications_$(sys.BUILDARCHSHORT)'
            or observe.get('Before') != 'RefuseActivePrototype'
            or observe.get('Condition') != 'Installed OR WIX_UPGRADE_DETECTED'
            or refuse.get('Action') != 'RefuseActivePrototype' or refuse.get('Before') != 'InstallValidate'):
        raise ValueError('The original refusal sequence changed')
    observe.set('Action', 'ObservePrototype')
    refuse.set('Condition', '(Installed OR WIX_UPGRADE_DETECTED) AND IfwPrototypeOpen')


def source(work, arch, *, guarded=False, private=False):
    """Preserve the standalone upgrade checks and exclude the opposite architecture."""
    path = build.package_source(work, build.WXS, event_resource=True)
    tree = ET.parse(path)
    package = tree.find(NAMESPACE + 'Package')
    if guarded:
        use_process_guard(package)
    if private:
        if not guarded or package.find(NAMESPACE + 'SummaryInformation') is not None:
            raise ValueError('Expected guarded package without summary overrides')
        ET.SubElement(package, NAMESPACE + 'SummaryInformation', Comments=wix_sdk_text.NOTICE)
    package.set('UpgradeCode', str(FAMILIES[arch]).upper())
    other = 'x64' if arch == 'arm64' else 'arm64'
    upgrade = ET.SubElement(package, NAMESPACE + 'Upgrade', Id=str(FAMILIES[other]).upper())
    ET.SubElement(upgrade, NAMESPACE + 'UpgradeVersion', Minimum='0.0.0', OnlyDetect='yes',
                  Property='IFW_OTHER_ARCH')
    ET.SubElement(package, NAMESPACE + 'Launch', Condition='Installed OR NOT IFW_OTHER_ARCH',
                  Message='Remove the other architecture of the Rust prototype before installing this one.')
    if arch == 'arm64':
        label = 'Immich Folder Watch Rust Prototype (ARM64 experimental)'
        package.set('Name', label)
        tree.find('.//' + NAMESPACE + 'Shortcut').set('Name', label)
        tree.find('.//' + NAMESPACE + 'Directory[@Id="INSTALLDIR"]').set('Name', label)
        event = tree.find('.//' + NAMESPACE + 'Component[@Id="NativeEventLog"]')
        event.set('Guid', str(uuid.uuid5(FAMILIES[arch], 'event messages')).upper())
    tree.write(path, encoding='utf-8', xml_declaration=True)
    return path


def check_program(path, record, arch, *, gnu):
    """The installer helper tools retain their native target for either application ABI."""
    import build_windows_launcher as starter
    target = TARGETS[arch]
    windows_codegen.verify_image(path, [], target)
    if gnu and path.name != starter.BINARY:
        if (record['target'] != APPLICATION_TARGETS[arch] or 'codegen' in record
                or record['compilerUnits']['binary'] != path.name):
            raise ValueError('Expected LLVM-MinGW compiler record for ' + path.name)
        import gnullvm
        gnullvm.validate(record, APPLICATION_TARGETS[arch], path.read_bytes())
    else:
        if record['target'] != target or record['codegen']['linkerSha256'] != windows_codegen.LINKERS[target]:
            raise ValueError('Different native compiler record for ' + path.name)
        expected = starter.IMAGE_SHA256
        if gnu:
            if 'sdkImportLibrarySha256' in record:
                expected = starter.SDK_IMAGE_SHA256
            else:
                starter.verify_named(record, arch)
                from process_guard import verify_codegen
                verify_codegen(record['codegen'], target, named=True)
        if gnu and (record['sha256'] != expected[arch] or record['sourceSha256'] != starter.SOURCE_SHA256
                    or record['entryPoint'] != 'ifw_start' or record['imports'] != starter.inspect_image(path, target)):
            raise ValueError('Different starter for LLVM-MinGW applications')


def prepare(inputs, work, arch, revision, guard=None, *, private=False):
    facts = identity(arch, revision)
    target = facts['target']
    if private:
        if guard is None:
            raise ValueError('The private SDK requires the native guard')
        facts['applicationTarget'] = APPLICATION_TARGETS[arch]
    prefix = 'immich-folder-watch-windows-' + arch
    archive = inputs / (prefix + '.zip')
    payload = work / 'files'
    payload.mkdir()
    with zipfile.ZipFile(archive) as package:
        if sorted(package.namelist()) != sorted(prefix + '/' + name for name in build.FILES):
            raise ValueError('Unexpected or duplicated portable ZIP member')
        for name in build.FILES:
            with package.open(prefix + '/' + name) as incoming, (payload / name).open('xb') as out:
                shutil.copyfileobj(incoming, out)
    files = {name: build.digest(payload / name) for name in sorted(build.FILES)}
    sums = ''.join(f'{files[name]}  {name}\n' for name in sorted(build.FILES - {'SHA256SUMS'}))
    if ((payload / 'SHA256SUMS').read_bytes() != sums.encode()
            or (payload / 'REVISION.txt').read_bytes() != (revision + '\n').encode()):
        raise ValueError('Portable checksums or revision differ')
    with zipfile.ZipFile(payload / 'third-party-notices.zip') as notices:
        manifest = json.loads(notices.read('manifest.json'))
        spdx = json.loads(notices.read('portable.spdx.json'))
        if (manifest['platform'] != 'windows-' + arch or manifest['revision'] != revision
                or spdx['name'] != prefix + '-' + revision):
            raise ValueError('Portable notices identify another product')
    for stem in build.EXES:
        executable = stem + '.exe'
        receipt = stem + '-compiler.json'
        record = json.loads((payload / receipt).read_bytes())
        program = manifest['programs'][executable]
        field = 'executableSha256' if stem == 'immich-folder-watch' else 'sha256'
        check_program(payload / executable, record, arch, gnu=private)
        if (record['revision'] != revision
                or record[field] != files[executable] or program['sha256'] != files[executable]
                or program['compilerReceiptSha256'] != files[receipt]):
            raise ValueError('Program differs from its compiler receipt or notices: ' + stem)
    if private and set(manifest.get('nativeComponents', {})) != {'mingw-w64', 'libunwind', 'windows-rs'}:
        raise ValueError('Missing LLVM-MinGW notices')
    compiler = inputs / 'message-resource/compiler.json'
    event = json.loads(compiler.read_bytes())
    dll = work / build.EVENT_DLL
    shutil.copyfile(inputs / 'message-resource' / build.EVENT_DLL, dll)
    data = dll.read_bytes()
    if (event['revision'] != revision or event['target'] != target
            or event['source']['sha256'] != MESSAGE['SOURCE_SHA256']
            or event.get('resource') != MESSAGE['RESOURCE'] or event.get('commands') != [MESSAGE['command'](target)]
            or set(event['tools']) != {'rust-lld.exe'} or {'windowsSdkVersion', 'vcToolsVersion'} & event.keys()
            or event['tools']['rust-lld.exe']['sha256'] != windows_codegen.LINKERS[target]
            or event['dll'] != dict(name=dll.name, **MESSAGE['describe'](data), **MESSAGE['inspect'](data, target))):
        raise ValueError('Message resource differs from its native compiler receipt')
    stamp = time.mktime((2000, 1, 1, 12, 0, 0, 0, 1, -1))
    for file in [dll, *payload.iterdir()]:
        os.utime(file, (stamp, stamp))
    if guard is None:
        facts['utilSha256'] = build.UTIL
    else:
        if (guard['revision'] != revision or guard['architecture'] != arch or guard['target'] != target
                or guard['sha256'] != guard['repeatedSha256']):
            raise ValueError('Process guard differs from the native candidate')
        facts['processGuard'] = guard
    template = source(work, arch, guarded=guard is not None, private=private)
    facts.update(archiveSha256=build.digest(archive), files=files, sdkSha256=build.WIX,
                 builderSha256=build.digest(Path(__file__)), baseBuilderSha256=build.digest(Path(build.__file__)),
                 templateSha256=build.digest(template),
                 eventMessages=dict(name=dll.name, sha256=build.digest(dll), compilerSha256=build.digest(compiler)))
    if private:
        import wix_sdk_bind as binder
        binder.wix_microsoft.check_template(template.read_bytes(), arch)
        facts.update(sdkSha256=PRIVATE_SDK, sourceBinder=dict(
            host='x64', compilerSha256=binder.BINDER, sourceSha256=binder.wix_microsoft.WIX_SOURCE,
            creator=binder.CREATOR, generatorSha256=wix_sdk_text.MODIFIED))
    facts['packageCode'] = '{' + str(uuid.uuid5(FAMILIES[arch], json.dumps(facts, sort_keys=True))).upper() + '}'
    return facts, template


def private_tools(sdk, folder):
    """Select the reviewed x64 CLI even for ARM64 packages. Never unpack the SDK as a tree."""
    import wix_sdk_bind as binder
    if build.digest(sdk) != PRIVATE_SDK:
        raise ValueError('Different private SDK')
    with zipfile.ZipFile(sdk) as archive:
        files = {name: binder.sha(archive.read(name)) for name in archive.namelist()
                 if name.startswith(binder.HOST)}
    selected = binder.extract(sdk, dict(sha256=PRIVATE_SDK, files=files), folder)
    if binder.canonical(selected) != binder.BINDER:
        raise ValueError('Different private compiler')
    return selected


def compile_msi(inputs, sdk, destination, arch, revision, *, private=False, guard_inputs=None):
    if sys.platform != 'win32' or build.digest(sdk) != (PRIVATE_SDK if private else build.WIX):
        raise ValueError('Native Windows and the pinned WiX 6.0.2 SDK are required')
    import process_guard
    destination.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        area = Path(tmp)
        tools = 'tools/net472/' + arch + '/'
        binary = area / 'process-guard.dll'
        if guard_inputs is None:
            guard = process_guard.compile_guard(area, arch, revision)
        else:
            guard = json.loads((guard_inputs / 'compiler.json').read_bytes())
            shutil.copyfile(guard_inputs / binary.name, binary)
        process_guard.verify_guard(binary, arch, guard)
        if private and 'generatedImportSha256' not in guard:
            raise ValueError('New private builds require the named guard')
        if private:
            tools = 'binder'
            selected = private_tools(sdk, area / tools)
        else:
            with zipfile.ZipFile(sdk) as archive:
                for name in archive.namelist():
                    if name.startswith(tools):
                        archive.extract(name, area)
        results = []
        for iteration in ('1', '2'):
            work = area / iteration
            work.mkdir()
            facts, template = prepare(inputs, work, arch, revision, guard, private=private)
            msi = work / 'prototype.msi'
            command = [area / tools / 'wix.exe', 'build', '-arch', arch, '-pdbtype', 'none',
                       '-d', 'ProcessGuard=' + str(binary),
                       '-d', 'EventMessages=' + str(work / build.EVENT_DLL), '-d', 'Payload=' + str(work / 'files'),
                       '-d', 'Version=' + facts['version'], '-d', 'ProductCode=' + facts['productCode'],
                       '-intermediateFolder', work / 'obj', '-o', msi, template]
            if private and selected != {p.name: build.digest(p) for p in (area / tools).iterdir()}:
                raise ValueError('Compiler files changed')
            subprocess.run(command, cwd=work, check=True, timeout=300,
                           env=dict(os.environ, WIX_EXTENSIONS=str(work / 'extensions')))
            build.normalize_summary(msi, facts['packageCode'])
            build.normalize_root_time(msi)
            results.append((facts, build.digest(msi)))
        if results[0] != results[1]:
            raise ValueError('Independent MSI builds differ')
        facts.update(sha256=results[0][1], repeatedSha256=results[1][1])
        shutil.copyfile(msi, destination / msi.name)
        (destination / 'build.json').write_text(json.dumps(facts, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        print(facts['sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=TARGETS)
    parser.add_argument('revision')
    parser.add_argument('inputs', type=Path)
    parser.add_argument('sdk', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--private', action='store_true', help='Require the independent 179-file SDK')
    parser.add_argument('--guard-inputs', type=Path, help='Native guard and compiler receipt for the target')
    args = parser.parse_args()
    compile_msi(args.inputs.resolve(), args.sdk, args.destination.resolve(), args.arch, args.revision,
                private=args.private, guard_inputs=args.guard_inputs)
