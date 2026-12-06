"""Build the private x64 MSI twice from an authenticated portable Rust archive."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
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
WIX = 'bbb8627d4914333b6b4b91e6d1fc94eea96e28349968550248d8da95cfe80ca0'
UTIL = '19166934d5bcb47857869e943bc55822955d95a0cac17c9dd9956a4705335b3b'
FAMILY = uuid.UUID('5cc2816a-e16b-505c-9063-12526abf607f')
VERSIONS = {
    '8cb9d94242de355f62a84a8083ec690cc258a48342e8a7c4e347cc723e37d098':
        ('0.1.1', '37e3c37c34615a39285dd168b948ee133ca76ac7'),
    'eea68b9c88c3569aaf3f74bc6bb28e711547eee867cd047c4a14e7deadadbeb2':
        ('0.1.2', 'd97ff1e118eaa48fc67f2952f723d2ad16839393'),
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


def prepare(archive, directory):
    checksum = digest(archive)
    if checksum not in VERSIONS:
        raise ValueError('The ZIP does not match an approved portable package.')
    version, revision = VERSIONS[checksum]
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
    return dict(version=version, revision=revision, productCode=guid('product ' + version), archiveSha256=checksum, files=files)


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


def build(archive, sdk, extension, output):
    if sys.platform != 'win32' or struct.calcsize('P') != 8:
        raise ValueError('Use native x64 Python and Windows Installer on the private Windows guest.')
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        area = Path(temp)
        wix, util = extract_tools(sdk, extension, area)
        binaries = []
        for iteration in (1, 2):
            work = area / str(iteration)
            work.mkdir()
            payload = work / 'files'
            facts = prepare(archive, payload)
            package_code = guid(' '.join([facts['archiveSha256'], digest(WXS), digest(Path(__file__)), WIX, UTIL]))
            msi = work / 'prototype.msi'
            args = [wix, 'build', '-arch', 'x64', '-pdbtype', 'none', '-ext', util, '-d', 'Payload=' + str(payload),
                    '-d', 'Version=' + facts['version'], '-d', 'ProductCode=' + facts['productCode'],
                    '-intermediateFolder', work / 'obj', '-o', msi, WXS]
            log_path = output / f'wix-{iteration}.log'
            with log_path.open('wb') as log:
                status = subprocess.run(args, cwd=work, stdout=log, stderr=subprocess.STDOUT, timeout=300)
            if status.returncode:
                raise RuntimeError(f'WiX exited with {status.returncode}: {log_path.read_text(errors="replace")[-2000:]}')
            normalize_summary(msi, package_code)
            normalize_root_time(msi)
            binaries.append(msi)
        hashes = [digest(file) for file in binaries]
        if hashes[0] != hashes[1]:
            for index, file in enumerate(binaries, start=1):
                shutil.copyfile(file, output / f'differing-build-{index}.msi')
            raise ValueError('Two independent MSI builds produced distinct digests: ' + ', '.join(hashes))
        shutil.copyfile(binaries[0], output / 'prototype.msi')
        facts.update(sha256=hashes[0], repeatedSha256=hashes[1], packageCode=package_code, upgradeCode=str(FAMILY),
                     sdkSha256=WIX, utilSha256=UTIL, templateSha256=digest(WXS), builderSha256=digest(Path(__file__)))
        (output / 'build.json').write_text(json.dumps(facts, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        print(hashes[0], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sdk', type=Path, nargs='?')
    parser.add_argument('extension', type=Path, nargs='?')
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--check-input', action='store_true', help='check ZIP, compiler receipts and MSI file mapping')
    args = parser.parse_args()
    if args.check_input and not any((args.sdk, args.extension, args.output)):
        with tempfile.TemporaryDirectory() as work:
            print(json.dumps(prepare(args.archive, Path(work) / 'files'), indent=2))
    elif not args.check_input and all((args.sdk, args.extension, args.output)):
        build(args.archive.resolve(), args.sdk.resolve(), args.extension.resolve(), args.output.resolve())
    else:
        parser.error('Pass ARCHIVE --check-input, or ARCHIVE SDK_NUPKG UTIL_NUPKG OUTPUT.')
