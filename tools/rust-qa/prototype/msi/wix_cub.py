"""Read the Microsoft validation streams inside the historical WiX TAR without running them."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import WIX_REVISION, WIX_SOURCE, require, sha


ROOT = f'wix-{WIX_REVISION}/src/wix/WixToolset.Core.Native/cubes/'
CUBES = {
    'darice.cub': '92195fd2028f10fe7e829eac52c8a166909dca1d7dfff1a4231e25ea7d16abd0',
    'mergemod.cub': 'c52bca648e00053b7684dd2422db4a3388d43a3904d0d0294bc940e34fe7961e',
}
LIBRARIES = {
    'darice.cub': {name: name for name in ('msiice.dll', 'msiice11.dll', 'msiice15.dll')},
    'mergemod.cub': {'ModuleIce': 'modice.dll', 'SharedIce': 'shrice.dll',
                     'Shared11Ice': 'shrice11.dll', 'Shared15Ice': 'shrice15.dll'},
}
SCRIPTS = {'darice.cub': ('08', '09', '32', '61'), 'mergemod.cub': ('08', '32')}
VERSION = '5.0.22621.755'
CREDIT = '© Microsoft Corporation. All rights reserved.'


def read_streams(data, expected):
    """Use 7-Zip's Compound reader on a Linux memory file. Extract only named streams to stdout."""
    reader = shutil.which('7z')
    require(reader, '7-Zip with Compound support required')
    with os.fdopen(os.memfd_create('validation.cub'), 'wb') as stream:
        stream.write(data)
        stream.flush()
        fd = stream.fileno()

        def run(command, *options):
            return subprocess.check_output([reader, command, '-tCompound', f'/proc/self/fd/{fd}', *options],
                                           pass_fds=(fd,), timeout=30)

        lines = run('l', '-ba', '-slt').decode('utf-8').splitlines()
        names = [line.removeprefix('Path = Binary.') for line in lines if line.startswith('Path = Binary.')]
        require(sorted(names) == sorted(expected), 'Unexpected or repeated Binary streams')
        return {name: run('x', '-so', '-spd', '--', 'Binary.' + name) for name in names}


def library(data, filename):
    """Check the x86 DLL header, fixed file version and identifying UTF-16 strings."""
    require(data.startswith(b'MZ') and len(data) >= 64, 'Missing image header')
    offset, = struct.unpack_from('<I', data, 60)
    require(64 <= offset <= len(data) - 24 and data[offset:offset+6] == b'PE\0\0L\x01'
            and struct.unpack_from('<H', data, offset + 22)[0] & 0x2000, 'Expected an x86 DLL')
    major, minor, build, revision = map(int, VERSION.split('.'))
    fixed = struct.pack('<IIHHHH', 0xfeef04bd, 0x10000, minor, major, revision, build)
    require(data.count(fixed) == 1 and all((text + '\0').encode('utf-16le') in data
                                          for text in (filename, VERSION, CREDIT)), 'Different DLL identity')
    return dict(filename=filename, version=VERSION, machine='x86', copyright=CREDIT)


def inspect(name, data):
    require(sha(data) == CUBES[name], 'Changed validation database')
    scripts = {f'ice{number}.vbs': f'ICE{number}' for number in SCRIPTS[name]}
    streams = read_streams(data, set(LIBRARIES[name]) | set(scripts))
    records = {}
    for key, raw in streams.items():
        if key in scripts:
            entry = scripts[key]
            require(raw.isascii() and raw.lstrip().startswith(f'Function {entry}()\r\n'.encode())
                    and b'End Function' in raw, 'Different validation script')
            metadata = dict(function=entry, filename=key)
        else:
            metadata = library(raw, LIBRARIES[name][key])
        records['Binary.' + key] = dict(metadata, bytes=len(raw), sha256=sha(raw))
    return dict(sha256=sha(data), streams=records)


def review(path):
    """Report per-TAR identities only. Keep access and permission evidence separate."""
    original = path.read_bytes()
    require(sha(original) == WIX_SOURCE, 'Different WiX TAR')
    with tarfile.open(fileobj=BytesIO(original), mode='r:gz') as archive:
        cubes = {name: inspect(name, archive.extractfile(ROOT + name).read()) for name in CUBES}
    records = [row for cube in cubes.values() for row in cube['streams'].values()]
    files = {row['filename']: row['sha256'] for row in records}
    require(len(set(files.values())) == len(files) == 11
            and all(files[row['filename']] == row['sha256'] for row in records), 'Different shared ICE scripts')
    return dict(wixTarSha256=WIX_SOURCE, cubes=cubes, distinctFiles=len(files),
                dllStreams=sum('machine' in row for row in records),
                scriptStreams=sum('function' in row for row in records),
                sourceDeliveryVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='original WiX 6.0.2 source TAR.GZ')
    print(json.dumps(review(parser.parse_args().archive), indent=2, sort_keys=True))
