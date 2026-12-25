"""Build the private x64 MSI twice from an authenticated portable Rust archive."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile


HERE = Path(__file__).resolve().parent
WXS = HERE / 'Prototype.wxs'
EVENT_WXS = HERE / 'NativeEventLog.wxs'
EVENT_DLL = 'ImmichFolderWatchMessages.dll'
# Exact product and resource compiler outputs admitted to the private installer.
EVENT_PACKAGES = {
    '6cfcd9ba8dd71e60d6c673a736c1206ec13f7f04c54de3fd433e3945f5cacf60': {
        'revision': 'cb1668f976fc7ac9593d7769a20c7487e1959be0',
        'dllSha256': '1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54',
        'compilerSha256': 'ab41831707e35256c77a0e6666b144d557ab00136a1765d08b524f4a4c2d8916',
    },
}
SUCCESSOR_WXS = HERE / 'ShippingSuccessor.wxs'
SERVICE_WXS = HERE / 'ServiceSuccessor.wxs'
SUCCESSOR_PACKAGES = {
    '748edbfd4f5f783ddd4c1b2dae63bf7d41f92864fbe07c22fc6b377cc29b51b2':
        ('3.0.5', '8c1996c23e1127bf22f6e94b9f0e0e60c5503477'),
    '0bee7a1b3f87dbe0a5e4417dce5758d90451813aa08c288f5e6b78e0334c78f8':
        ('3.0.5', 'e3342ff61005d7f672e8564edeba423c8d602a1b'),
}
MINOR_WXS = HERE / 'RustMinorUpdate.wxs'
MINOR_PACKAGES = {
    '045b08965d4706490e462d56253a62b7a1b094b31d1e1fc4374b8774a4e44cba':
        ('3.0.6', '585aef446109c60de744f2f714b605a5a689c3d1'),
}
SUCCESSOR_PRODUCT = '{49CDD0D7-6CB8-57BF-9755-A302B1363355}'
SHIPPING_FAMILY = uuid.UUID('f82e51d6-6d61-4a5d-b8aa-9d84a5d0d57d')
WIX = 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0'
UTIL = '19166934d5bcb47857869e943bc55822955d95a0cac17c9dd9956a4705335b3b'
FAMILY = uuid.UUID('5cc2816a-e16b-505c-9063-12526abf607f')
VERSIONS = {
    '8cb9d94242de355f62a84a8083ec690cc258a48342e8a7c4e347cc723e37d098':
        ('0.1.1', '37e3c37c34615a39285dd168b948ee133ca76ac7'),
    'eea68b9c88c3569aaf3f74bc6bb28e711547eee867cd047c4a14e7deadadbeb2':
        ('0.1.2', 'd97ff1e118eaa48fc67f2952f723d2ad16839393'),
}
LEGACY_PACKAGES = {
    '0.1.1': ('{D35A2082-D8DE-5E1C-A1ED-E5C50E6F47FD}', '2c13d4ee7d4ae65523da971e2b34371574f7538c693124fe5ee83f81b60c8c6c'),
    '0.1.2': ('{6FBF0DA7-21C6-5AB5-B48F-F0CC1F6FAAA5}', 'ae65980160834a11b2262589028468befdf570cda1c804250e8296b364e195f9'),
}
EXES = ('Start-Immich-Folder-Watch', 'immich-folder-watch', 'immich-folder-watch-worker')
FILES = {'LICENSE', 'README.md', 'REVISION.txt', 'SHA256SUMS', 'third-party-notices.zip',
         *(name + '.exe' for name in EXES), *(name + '-compiler.json' for name in EXES)}
FIXED_FILETIME = (946728000 + 11644473600) * 10000000


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def guid(value):
    return '{' + str(uuid.uuid5(FAMILY, value)).upper() + '}'


def check_event_resource(resource, approved):
    original, compiler = resource
    if digest(original) != approved['dllSha256'] or digest(compiler) != approved['compilerSha256']:
        raise ValueError('Different native message resource or compiler receipt.')
    receipt = json.loads(compiler.read_bytes())
    if (receipt['revision'] != approved['revision'] or receipt['target'] != 'x86_64-pc-windows-msvc' or
            receipt['dll']['name'] != EVENT_DLL or receipt['dll']['sha256'] != approved['dllSha256'] or
            receipt['dll']['size'] != original.stat().st_size):
        raise ValueError('The message resource does not match its x64 compiler receipt.')
    return dict(name=EVENT_DLL, sha256=approved['dllSha256'], compilerSha256=approved['compilerSha256'],
                templateSha256=digest(EVENT_WXS))


def service_package(authorization):
    receipt, pin = authorization
    if not re.fullmatch('[a-f0-9]{64}', pin) or digest(receipt) != pin:
        raise ValueError('Expected the Windows portable package receipt pinned on the private test media.')
    record = json.loads(receipt.read_bytes())
    if (not re.fullmatch('[0-9a-f]{40}', record['revision'])
            or not re.fullmatch('[0-9a-f]{64}', record['packageSha256'])
            or record['packageSha256'] != record['repeatSha256']
            or record['inventory']['standardPackaging'] is not True):
        raise ValueError('Expected the verified, repeated x64 portable build.')
    return record


def prepare(archive, directory, *, shipping_successor=False, minor_update=False, event_resource=None, service=None):
    checksum = digest(archive)
    versions = SUCCESSOR_PACKAGES if shipping_successor else VERSIONS
    if minor_update:
        versions = MINOR_PACKAGES
    if event_resource:
        version = '3.0.6' if minor_update else '3.0.5' if shipping_successor else '0.1.3'
        versions = {sha: (version, row['revision']) for sha, row in EVENT_PACKAGES.items()}
    if service:
        if shipping_successor or minor_update or event_resource:
            raise ValueError('Use the separate service upgrade recipe.')
        proven = service_package(service)
        versions = {proven['packageSha256']: ('3.0.5', proven['revision'])}
    if checksum not in versions:
        raise ValueError('The ZIP does not match an approved portable package.')
    version, revision = versions[checksum]
    root = 'immich-folder-watch-windows-x64/'
    directory.mkdir()
    with zipfile.ZipFile(archive) as source:
        expected = [root + name for name in FILES]
        if sorted(source.namelist()) != sorted(expected):
            raise ValueError('Unexpected or duplicated portable ZIP member.')
        for name in sorted(FILES):
            dest = directory / name
            with source.open(root + name) as incoming, dest.open('xb') as out:
                shutil.copyfileobj(incoming, out)
            # Cabinet file dates are DOS local time with two-second precision.
            fixed_time = time.mktime((2000, 1, 1, 12, 0, 0, 0, 1, -1))
            os.utime(dest, (fixed_time, fixed_time))
    files = {name: digest(directory / name) for name in sorted(FILES)}
    sums = ''.join(f'{files[name]}  {name}\n' for name in sorted(FILES - {'SHA256SUMS'}))
    if (directory / 'SHA256SUMS').read_bytes() != sums.encode() or (directory / 'REVISION.txt').read_text('ascii').strip() != revision:
        raise ValueError('The archive manifest or revision differs from the original.')
    for name in EXES:
        executable = directory / (name + '.exe')
        with executable.open('rb') as stream:
            header = stream.read(64)
            if header[:2] != b'MZ' or len(header) != 64:
                raise ValueError('Expected a PE executable.')
            stream.seek(struct.unpack_from('<I', header, 60)[0])
            if stream.read(6) != b'PE\x00\x00\x64\x86':
                raise ValueError(f'{name} is not a Windows x64 executable.')
        receipt = json.loads((directory / (name + '-compiler.json')).read_bytes())
        key = 'executableSha256' if name == 'immich-folder-watch' else 'sha256'
        if (receipt['revision'], receipt['target'], receipt[key]) != (revision, 'x86_64-pc-windows-msvc', files[executable.name]):
            raise ValueError(f'{name} differs from its compiler receipt.')
    ns = {'w': 'http://wixtoolset.org/schemas/v4/wxs'}
    document = ET.parse(WXS)
    authored = [file.attrib['Source'] for file in document.findall('.//w:File', ns)]
    if sorted(authored) != sorted('$(var.Payload)\\' + name for name in FILES):
        raise ValueError('The installer must contain every portable archive member exactly once.')
    if uuid.UUID(document.find('w:Package', ns).attrib['UpgradeCode']) != FAMILY:
        raise ValueError('The installer must use its private prototype family.')
    if shipping_successor or minor_update or service:
        template = SERVICE_WXS if service else MINOR_WXS if minor_update else SUCCESSOR_WXS
        package = ET.parse(template).find('w:Package', ns)
        if uuid.UUID(package.attrib['UpgradeCode']) != SHIPPING_FAMILY or package.attrib['Scope'] != 'perMachine':
            raise ValueError('Expected the per-machine shipping MSI family.')
    product = SUCCESSOR_PRODUCT if shipping_successor or minor_update or service else guid('product ' + version)
    facts = dict(version=version, revision=revision, productCode=product, archiveSha256=checksum, files=files)
    if service:
        if {name: files[name] for name in FILES - {'SHA256SUMS'}} != proven['entries']:
            raise ValueError('The service-upgrade payload differs from the original portable package receipt.')
        facts['servicePredecessor'] = '{6763A86C-D420-4F63-8AF1-966E66548DEA}'
        facts['portableReceiptSha256'] = service[1]
    if event_resource:
        facts['eventMessages'] = check_event_resource(event_resource, EVENT_PACKAGES[checksum])
    return facts


def extract_tools(sdk, extension, directory):
    if digest(sdk) != WIX or digest(extension) != UTIL:
        raise ValueError('The WiX 6.0.2 SDK or Util extension differs from the pinned offline input.')
    with zipfile.ZipFile(sdk) as archive:
        for record in archive.infolist():
            if record.filename.startswith('tools/net472/x64/'):
                archive.extract(record, directory)
    with zipfile.ZipFile(extension) as archive:
        archive.extract('wixext6/WixToolset.Util.wixext.dll', directory)
    return directory / 'tools/net472/x64/wix.exe', directory / 'wixext6/WixToolset.Util.wixext.dll'


def normalize_summary(path, package_code):
    """Use Windows Installer to fix only its build UUID and creation/save timestamps."""
    api = ctypes.WinDLL('msi')
    handle = wintypes.UINT()
    api.MsiGetSummaryInformationW.argtypes = [wintypes.UINT, wintypes.LPCWSTR, wintypes.UINT, ctypes.POINTER(wintypes.UINT)]
    api.MsiSummaryInfoSetPropertyW.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.UINT, ctypes.c_int,
                                               ctypes.POINTER(wintypes.FILETIME), wintypes.LPCWSTR]
    api.MsiSummaryInfoPersist.argtypes = [wintypes.UINT]
    api.MsiCloseHandle.argtypes = [wintypes.UINT]

    def checked(status):
        if status:
            raise OSError(status, 'Windows Installer could not normalize the summary information')

    checked(api.MsiGetSummaryInformationW(0, str(path), 3, ctypes.byref(handle)))
    try:
        # Windows Installer PID_REVNUMBER, PID_CREATE_DTM and PID_LASTSAVE_DTM.
        stamp = wintypes.FILETIME(FIXED_FILETIME & 0xffffffff, FIXED_FILETIME >> 32)
        checked(api.MsiSummaryInfoSetPropertyW(handle, 9, 30, 0, None, package_code))
        for prop in (12, 13):
            checked(api.MsiSummaryInfoSetPropertyW(handle, prop, 64, 0, ctypes.byref(stamp), None))
        checked(api.MsiSummaryInfoPersist(handle))
    finally:
        checked(api.MsiCloseHandle(handle))


def normalize_root_time(path):
    """Set the modification time that Windows writes when closing the MSI storage."""
    with path.open('r+b') as image:
        header = image.read(512)
        if len(header) != 512 or header[:8] != bytes.fromhex('d0cf11e0a1b11ae1'):
            raise ValueError('Expected a Compound File Binary header.')
        version, byte_order, shift = struct.unpack_from('<HHH', header, 26)
        if (version, shift) not in ((3, 9), (4, 12)) or byte_order != 0xfffe:
            raise ValueError('Unsupported compound file sector format.')
        first_directory, = struct.unpack_from('<I', header, 48)
        root_offset = (1 + first_directory) << shift
        image.seek(root_offset)
        entry = image.read(128)
        name = 'Root Entry\0'.encode('utf-16le')
        installer_clsid = uuid.UUID('000c1084-0000-0000-c000-000000000046').bytes_le
        if len(entry) != 128 or entry[:len(name)] != name or entry[64:67] != struct.pack('<HB', len(name), 5) or entry[80:96] != installer_clsid:
            raise ValueError('Expected the Windows Installer root directory entry.')
        # MS-CFB directory entry modification FILETIME at byte 108.
        image.seek(root_offset + 108)
        image.write(struct.pack('<Q', FIXED_FILETIME))


def package_source(work, template, *, event_resource=False):
    """Keep the portable file manifest and reference only the new source inside the shared channel."""
    namespace = 'http://wixtoolset.org/schemas/v4/wxs'
    if template == WXS and not event_resource:
        return WXS
    root = ET.parse(template).getroot()
    if template != WXS:
        fragment = ET.parse(WXS).find(f'{{{namespace}}}Fragment')
        shortcut, = fragment.iter(f'{{{namespace}}}Shortcut')
        shortcut.set('Name', 'Immich Folder Watch Rust Successor')
        root.append(fragment)
    if event_resource:
        feature, = root.iter(f'{{{namespace}}}Feature')
        ET.SubElement(feature, f'{{{namespace}}}ComponentRef', Id='NativeEventLog')
        root.append(ET.parse(EVENT_WXS).find(f'{{{namespace}}}Fragment'))
    ET.register_namespace('', namespace)
    ET.register_namespace('util', 'http://wixtoolset.org/schemas/v4/wxs/util')
    source = work / 'complete-successor.wxs'
    ET.ElementTree(root).write(source, encoding='utf-8', xml_declaration=True)
    return source


def build(archive, sdk, extension, output, *, client=None, receipt=None, minor_update=False, event_resource=None, service=None):
    if sys.platform != 'win32' or struct.calcsize('P') != 8:
        raise ValueError('Use native x64 Python and Windows Installer on the private Windows guest.')
    output.mkdir(parents=True, exist_ok=False)
    successor = client is not None or minor_update or bool(service)
    template = WXS
    if successor:
        template = SERVICE_WXS if service else MINOR_WXS if minor_update else SUCCESSOR_WXS
    family = SHIPPING_FAMILY if successor else FAMILY
    with tempfile.TemporaryDirectory(dir=output) as temp:
        area = Path(temp)
        wix, util = extract_tools(sdk, extension, area)
        binaries = []
        for iteration in (1, 2):
            work = area / str(iteration)
            work.mkdir()
            payload = work / 'files'
            facts = prepare(archive, payload, shipping_successor=client is not None, minor_update=minor_update,
                            event_resource=event_resource, service=service)
            source = package_source(work, template, event_resource=bool(event_resource))
            resource_args = []
            if event_resource:
                original, _ = event_resource
                messages = work / EVENT_DLL
                shutil.copyfile(original, messages)
                stamp = (payload / 'REVISION.txt').stat().st_mtime
                os.utime(messages, (stamp, stamp))
                resource_args = ['-d', 'EventMessages=' + str(messages)]
                if digest(messages) != facts['eventMessages']['sha256']:
                    raise ValueError('Native message resource changed while staging it.')
            if successor or event_resource:
                parts = [facts['archiveSha256'], digest(source), digest(Path(__file__)), WIX, UTIL]
                if event_resource:
                    parts.extend([facts['eventMessages']['sha256'], facts['eventMessages']['compilerSha256']])
                recipe = ' '.join(parts)
                package_code = '{' + str(uuid.uuid5(family, recipe)).upper() + '}'
            else:
                package_code = LEGACY_PACKAGES[facts['version']][0]
            msi = work / 'prototype.msi'
            args = [wix, 'build', '-arch', 'x64', '-pdbtype', 'none', '-ext', util, *resource_args, '-d', 'Payload=' + str(payload),
                    '-d', 'Version=' + facts['version'], '-d', 'ProductCode=' + facts['productCode'],
                    '-intermediateFolder', work / 'obj', '-o', msi, source]
            log_path = output / f'wix-{iteration}.log'
            with log_path.open('wb') as log:
                status = subprocess.run(args, cwd=work, stdout=log, stderr=subprocess.STDOUT, timeout=300)
            if status.returncode:
                raise RuntimeError(f'WiX exited with {status.returncode}: {log_path.read_text(errors="replace")[-2000:]}')
            normalize_summary(msi, package_code)
            normalize_root_time(msi)
            binaries.append(msi)
        hashes = [digest(file) for file in binaries]
        if hashes[0] != hashes[1] or (not successor and not event_resource and hashes[0] != LEGACY_PACKAGES[facts['version']][1]):
            for index, file in enumerate(binaries, start=1):
                shutil.copyfile(file, output / f'differing-build-{index}.msi')
            raise ValueError('The independent MSI builds differ from the expected package: ' + ', '.join(hashes))
        facts.update(sha256=hashes[0], repeatedSha256=hashes[1], packageCode=package_code, upgradeCode=str(family),
                     sdkSha256=WIX, utilSha256=UTIL, templateSha256=digest(source), builderSha256=digest(Path(__file__)))
        if successor:
            facts.update(packageSourceSha256=digest(template), fileManifestSha256=digest(WXS))
        if client is not None:
            seal = runpy.run_path(str(HERE/'seal_client.py'))['seal_client']
            clients = [msi.parent / 'immich-folder-watch-upgrade.exe' for msi in binaries]
            first, second = [seal(client, receipt, path, checksum) for path, checksum in zip(clients, hashes)]
            if first != second:
                raise ValueError('Two independent bindings of the same installer produced different clients.')
            facts['client'] = dict(first, repeatedSha256=second['sealedSha256'])
            shutil.copyfile(clients[0], output / clients[0].name)
        shutil.copyfile(binaries[0], output / 'prototype.msi')
        (output / 'build.json').write_text(json.dumps(facts, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        print(hashes[0], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sdk', type=Path, nargs='?')
    parser.add_argument('extension', type=Path, nargs='?')
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--check-input', action='store_true', help='check ZIP, compiler receipts and MSI file mapping')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--minor-update', action='store_true', help='build the private installed Rust 3.0.5 to 3.0.6 minor update')
    mode.add_argument('--shipping-successor', action='store_true', help='build the private original WPF 3.0.4 upgrade')
    mode.add_argument('--service-successor', nargs=2, metavar=('PORTABLE_RECEIPT','RECEIPT_SHA256'),
                      help='build the private 1.6.3 service upgrade from the pinned test-media receipt')
    parser.add_argument('--client', type=Path, help='unsealed x64 Rust installer client from verified compiler media')
    parser.add_argument('--compiler-receipt', type=Path, help='client build receipt from the same verified media')
    parser.add_argument('--event-resource', nargs=2, type=Path, metavar=('DLL', 'COMPILER_JSON'),
                        help='install the authenticated native Event Viewer message resource')
    args = parser.parse_args()
    service = (Path(args.service_successor[0]), args.service_successor[1]) if args.service_successor else None
    if args.check_input and not any((args.sdk, args.extension, args.output, args.client, args.compiler_receipt)):
        with tempfile.TemporaryDirectory() as work:
            print(json.dumps(prepare(args.archive, Path(work) / 'files', shipping_successor=args.shipping_successor,
                                     minor_update=args.minor_update, event_resource=args.event_resource, service=service), indent=2))
    elif (not args.check_input and all((args.sdk, args.extension, args.output)) and
          args.shipping_successor == bool(args.client) == bool(args.compiler_receipt)):
        build(args.archive.resolve(), args.sdk.resolve(), args.extension.resolve(), args.output.resolve(),
              client=args.client.resolve() if args.client else None,
              receipt=args.compiler_receipt.resolve() if args.compiler_receipt else None, minor_update=args.minor_update,
              event_resource=[p.resolve() for p in args.event_resource] if args.event_resource else None,
              service=service)
    else:
        parser.error('Pass ARCHIVE --check-input, or ARCHIVE SDK_NUPKG UTIL_NUPKG OUTPUT.')
