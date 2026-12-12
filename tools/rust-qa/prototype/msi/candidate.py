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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
import windows_codegen

TARGETS = {arch: target for target, arch in windows_codegen.ARCHITECTURES.items()}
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


def source(work, arch):
    """Preserve the standalone upgrade checks and exclude the opposite architecture."""
    path = build.package_source(work, build.WXS, event_resource=True)
    tree = ET.parse(path)
    package = tree.find(NAMESPACE + 'Package')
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


def prepare(inputs, work, arch, revision):
    facts = identity(arch, revision)
    target = facts['target']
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
        windows_codegen.verify_image(payload / executable, [], target)
        if (record['revision'] != revision or record['target'] != target
                or record['codegen']['linkerSha256'] != windows_codegen.LINKERS[target]
                or record[field] != files[executable] or program['sha256'] != files[executable]
                or program['compilerReceiptSha256'] != files[receipt]):
            raise ValueError('Program differs from its compiler receipt or notices: ' + stem)
    compiler = inputs / 'message-resource/compiler.json'
    event = json.loads(compiler.read_bytes())
    dll = work / build.EVENT_DLL
    shutil.copyfile(inputs / 'message-resource' / build.EVENT_DLL, dll)
    data = dll.read_bytes()
    if (event['revision'] != revision or event['target'] != target
            or event['source']['sha256'] != MESSAGE['SOURCE_SHA256']
            or event['tools']['rust-lld.exe']['sha256'] != windows_codegen.LINKERS[target]
            or event['dll'] != dict(name=dll.name, **MESSAGE['describe'](data), **MESSAGE['inspect'](data, target))):
        raise ValueError('Message resource differs from its native compiler receipt')
    stamp = time.mktime((2000, 1, 1, 12, 0, 0, 0, 1, -1))
    for file in [dll, *payload.iterdir()]:
        os.utime(file, (stamp, stamp))
    template = source(work, arch)
    facts.update(archiveSha256=build.digest(archive), files=files, sdkSha256=build.WIX, utilSha256=build.UTIL,
                 builderSha256=build.digest(Path(__file__)), baseBuilderSha256=build.digest(Path(build.__file__)),
                 templateSha256=build.digest(template),
                 eventMessages=dict(name=dll.name, sha256=build.digest(dll), compilerSha256=build.digest(compiler)))
    facts['packageCode'] = '{' + str(uuid.uuid5(FAMILIES[arch], json.dumps(facts, sort_keys=True))).upper() + '}'
    return facts, template


def compile_msi(inputs, sdk, util, destination, arch, revision):
    if sys.platform != 'win32' or build.digest(sdk) != build.WIX or build.digest(util) != build.UTIL:
        raise ValueError('Native Windows and the pinned WiX 6.0.2 SDK and Util packages are required')
    destination.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        area = Path(tmp)
        tools = 'tools/net472/' + arch + '/'
        extension = 'wixext6/WixToolset.Util.wixext.dll'
        with zipfile.ZipFile(sdk) as archive:
            for name in archive.namelist():
                if name.startswith(tools):
                    archive.extract(name, area)
        with zipfile.ZipFile(util) as archive:
            archive.extract(extension, area)
        results = []
        for iteration in ('1', '2'):
            work = area / iteration
            work.mkdir()
            facts, template = prepare(inputs, work, arch, revision)
            msi = work / 'prototype.msi'
            command = [area / tools / 'wix.exe', 'build', '-arch', arch, '-pdbtype', 'none', '-ext', area / extension,
                       '-d', 'EventMessages=' + str(work / build.EVENT_DLL), '-d', 'Payload=' + str(work / 'files'),
                       '-d', 'Version=' + facts['version'], '-d', 'ProductCode=' + facts['productCode'],
                       '-intermediateFolder', work / 'obj', '-o', msi, template]
            subprocess.run(command, cwd=work, check=True, timeout=300)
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
    parser.add_argument('util', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    compile_msi(args.inputs.resolve(), args.sdk, args.util, args.destination.resolve(), args.arch, args.revision)
