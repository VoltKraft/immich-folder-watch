"""Build the isolated WiX 6.0.2 native helper twice in a Windows developer prompt. No restore or packaging."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET


REVISION = 'b3f340393117094a75ea8ced77f2357e4aa095e7'
SOURCE = '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30'
PROJECTS = {'dutil': 'libs/dutil/WixToolset.DUtil', 'wixnative': 'wix/wixnative'}
MACHINES = {'x86': 0x14c, 'x64': 0x8664, 'arm64': 0xaa64}
LIBRARIES = ('crypt32 cabinet msi wintrust advapi32 comdlg32 user32 oleaut32 gdi32 shell32 ole32 version '
             'kernel32 uuid winspool odbc32 odbccp32').split()


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sources(path):
    raw = path.read_bytes()
    require(sha(raw) == SOURCE, 'Unexpected WiX source archive')
    selected = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tree:
        for member in tree:
            if not member.isfile():
                continue
            for name, folder in PROJECTS.items():
                prefix = f'wix-{REVISION}/src/{folder}/'
                if member.name.startswith(prefix):
                    relative = member.name[len(prefix):]
                    if not re.fullmatch(r'(?:inc/)?[\w.-]+\.(?:h|cpp|vcxproj)', relative):
                        continue
                    key = f'{name}/{relative}'
                    require(key not in selected, 'Duplicate source')
                    selected[key] = tree.extractfile(member).read()
    return selected


def inputs(selected, project):
    xml = ET.fromstring(selected[f'{project}/{project}.vcxproj'])
    entries = xml.findall('{*}ItemGroup/{*}ClCompile')
    conditional = [item.get('Include') for item in entries if item.get('Condition')]
    require(conditional == (['sceutil.cpp'] if project == 'dutil' else []), 'Unexpected conditional sources')
    files = [item.attrib['Include'] for item in entries if not item.get('Condition')]
    require(len(files) == len(set(files)) == (68 if project == 'dutil' else 6)
            and all(f'{project}/{name}' in selected for name in files), 'Incomplete native source list')
    return files


def compiler_environment(values):
    # Windows normalizes keys to uppercase. A plain os.environ.copy() loses
    # the case-insensitive lookup used by the developer command prompt.
    return {key.upper(): value for key, value in values.items()}


def tools(env, arch):
    require(env['VSCMD_ARG_TGT_ARCH'].lower() == arch, 'Developer prompt targets a different architecture')
    host = env['VSCMD_ARG_HOST_ARCH'].lower()
    require(host in ('x64', 'arm64'), 'Use an x64 or ARM64 host compiler')
    folder = Path(env['VCTOOLSINSTALLDIR']) / 'bin' / ('Host' + host) / arch
    paths = {tool: folder / (tool + '.exe') for tool in ('cl', 'lib', 'link')}
    require(all(p.is_file() for p in paths.values()), 'Developer tools missing')
    return paths


def inspect(image, arch):
    require(len(image) >= 64 and image.startswith(b'MZ'), 'Expected a Windows executable')
    offset, = struct.unpack_from('<I', image, 60)
    opt = offset + 24
    require(len(image) >= opt + 240 and image[offset:offset+4] == b'PE\0\0', 'Incomplete PE')
    machine, count, stamp = struct.unpack_from('<HHI', image, offset + 4)
    magic, = struct.unpack_from('<H', image, opt)
    subsystem, = struct.unpack_from('<H', image, opt + 68)
    pe32 = arch == 'x86'
    clr = struct.unpack_from('<II', image, opt + (96 if pe32 else 112) + 14 * 8)
    require(machine == MACHINES[arch] and count > 0 and magic == (0x10b if pe32 else 0x20b) and subsystem == 3 and clr == (0, 0),
            'Expected the target native PE console program')
    require(all(command.encode('utf-16le') in image for command in ('smartcab', 'extractcab', 'enumcab', 'certhashes')),
            'Missing WiX native commands')
    return dict(sha256=sha(image), bytes=len(image), machine=hex(machine), sections=count, coffStamp=stamp)


def build(selected, arch, paths, env, work):
    for name, data in selected.items():
        path = work / PurePosixPath(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    local = dict(env, TEMP=str(work), TMP=str(work))
    for key in ('CL', '_CL_', 'LINK', '_LINK_'):
        local.pop(key, None)

    def run(project, tool, *args):
        subprocess.run([paths[tool], '/nologo', *args], cwd=work / project, env=local, check=True,
                       stdout=sys.stderr, stderr=sys.stderr, timeout=600)

    base = ['/c', '/MP2', '/O1', '/MT', '/Gy', '/Gw', '/Oi', '/Brepro', '/guard:cf', '/Zc:threadSafeInit-',
            '/DWIN32', '/D_WINDOWS', '/DNDEBUG', '/D_WIN32_MSI=500', '/D_WIN32_WINNT=0x0600',
            '/D_CRT_STDIO_LEGACY_WIDE_SPECIFIERS', '/D_WINSOCK_DEPRECATED_NO_WARNINGS']
    if arch == 'x86':
        base.extend(['/Gz', '/arch:IA32'])
    dutil = inputs(selected, 'dutil')
    native = inputs(selected, 'wixnative')
    run('dutil', 'cl', *base, '/D_MBCS', '/Iinc', *dutil)
    run('dutil', 'lib', '/Brepro', '/OUT:dutil.lib', *(Path(p).with_suffix('.obj') for p in dutil))
    run('wixnative', 'cl', *base, '/DUNICODE', '/D_UNICODE', '/I..\\dutil\\inc', *native)
    run('wixnative', 'link', '/Brepro', '/INCREMENTAL:NO', '/OPT:REF', '/OPT:ICF', '/GUARD:CF',
        '/SUBSYSTEM:CONSOLE', '/MACHINE:' + arch, '/OUT:wixnative.exe',
        *(Path(p).with_suffix('.obj') for p in native), '..\\dutil\\dutil.lib', *(p + '.lib' for p in LIBRARIES))
    return inspect((work / 'wixnative/wixnative.exe').read_bytes(), arch)


def probe(source, arch):
    require(sys.platform == 'win32', 'Requires a Windows developer prompt')
    env = compiler_environment(os.environ)
    paths = tools(env, arch)
    selected = sources(source)
    result = []
    for _ in range(2):
        with tempfile.TemporaryDirectory() as work:
            result.append(build(selected, arch, paths, env, Path(work)))
    require(result[0] == result[1], 'Two independent helper builds differ')
    versions = {key: env[key.upper()].strip('\\/') for key in ('WindowsSDKVersion', 'VCToolsVersion')}
    require(all(re.fullmatch(r'[0-9.]+', v) for v in versions.values()), 'Unexpected compiler version')
    return dict(sourceRevision=REVISION, sourceSha256=SOURCE, target=arch, host=env['VSCMD_ARG_HOST_ARCH'].lower(),
                versions=versions, tools={k: sha(p.read_bytes()) for k, p in paths.items()},
                compiled={p: len(inputs(selected, p)) for p in PROJECTS}, helper=result[0],
                repeatedSha256=result[1]['sha256'], sdkBuilt=False, msiBuilt=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('arch', choices=MACHINES)
    args = parser.parse_args()
    print(json.dumps(probe(args.source, args.arch), sort_keys=True, indent=2))
