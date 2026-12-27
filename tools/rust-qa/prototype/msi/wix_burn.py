"""Compile the private WiX 6.0.2 Burn stub with the previously built DUtil. Never run the stub."""
import io
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET

import wix_native_probe as native
from wix_native_probe import MACHINES, require

VERSION = '6.0.2-ifw-test+b3f34039'
# Replace the upstream build-number task, matching the private managed probe.
HEADER = f'''#pragma once
#define szVerMajorMinorBuild "6.0.2.0"
#define wzVerMajorMinorBuild L"6.0.2.0"
#define rmj 6
#define rmm 0
#define rup 2
#define rpr 0
#define szInformationalVersion "{VERSION}"
#define wzInformationalVersion L"{VERSION}"
'''
# Use the original icon and manifest. Mark this unsigned test build explicitly.
RESOURCE = f'''#include "stub.rc"
1 24 "stub.manifest"
1 VERSIONINFO
FILEVERSION 6,0,2,0
PRODUCTVERSION 6,0,2,0
FILEOS 4
FILETYPE 1
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904b0"
    BEGIN
      VALUE "FileDescription", "Burn (IFW private source build)"
      VALUE "FileVersion", "6.0.2.0"
      VALUE "OriginalFilename", "burn.exe"
      VALUE "ProductName", "Burn"
      VALUE "ProductVersion", "{VERSION}"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 1033, 1200
  END
END
'''


def sources(source):
    raw = source.read_bytes()
    require(native.sha(raw) == native.SOURCE, 'Unexpected WiX source archive')
    selected = {}
    prefix = f'wix-{native.REVISION}/src/'
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as tree:
        for member in tree:
            if not member.isfile() or not member.name.startswith(prefix):
                continue
            path = member.name[len(prefix):]
            if not re.fullmatch(r'api/burn/inc/\w+\.h|burn/(?:engine|stub)/(?:inc/)?\w+\.(?:cpp|h|vcxproj|mc|ico|rc|manifest)', path):
                continue
            key = path.removeprefix('burn/')
            require(key not in selected, 'Repeated Burn source')
            selected[key] = tree.extractfile(member).read()
    require(len(selected) == 99 and {'stub/stub.rc', 'stub/stub.ico', 'stub/stub.manifest',
                                     'engine/engine.mc'} <= selected.keys(), 'Incomplete Burn source')
    return selected


def inputs(selected, project):
    root = ET.fromstring(selected[f'{project}/{project}.vcxproj'])
    entries = root.findall('{*}ItemGroup/{*}ClCompile')
    names = [e.attrib['Include'] for e in entries if not e.get('Condition')]
    # The Win32 project spells netfxchainer.cpp as NetFxChainer.cpp.
    expected = {key.split('/')[1].lower() for key in selected if key.startswith(project + '/') and key.endswith('.cpp')}
    require(len(entries) == len(names) == len(set(names)) == (42 if project == 'engine' else 3)
            and {name.lower() for name in names} == expected, 'Unexpected Burn compilation units')
    return names


def inspect(image, arch):
    """Check the target and writable bundle metadata layout read by BurnCommon.cs."""
    require(len(image) >= 64 and image.startswith(b'MZ'), 'Expected Burn executable')
    offset, = struct.unpack_from('<I', image, 60)
    opt = offset + 24
    require(opt <= len(image) and image[offset:offset+4] == b'PE\0\0', 'Invalid Burn PE')
    machine, count, size, flags = struct.unpack_from('<HH12xHH', image, offset + 4)
    header = opt + size
    require(machine == MACHINES[arch] and flags & 0x2002 == 2 and size == (224 if arch == 'x86' else 240)
            and header + 40 * count <= len(image), 'Wrong Burn architecture or incomplete PE')
    magic, = struct.unpack_from('<H', image, opt)
    subsystem, = struct.unpack_from('<H', image, opt + 68)
    require(magic == (0x10b if arch == 'x86' else 0x20b) and subsystem == 2
            and image[header-16:header-8] == bytes(8), 'Expected a native Windows GUI program')
    sections = [p for p in range(header, header + 40 * count, 40) if image[p:p+8] == b'.wixburn']
    require(len(sections) == 1, 'Expected one .wixburn section')
    length, start = struct.unpack_from('<II', image, sections[0] + 16)
    expected = struct.pack('<II32xIII', 0x00f14300, 2, 1, 0, 0)
    require(length >= len(expected) and header + count * 40 <= start <= len(image) - length
            and image[start:start+len(expected)] == expected, 'Invalid empty Burn section')
    require(VERSION.encode('utf-16le') in image and b'WixToolset.Burn' in image, 'Missing private Burn resources')


def build(source: Path, arch: str, paths: dict, env: dict, work: Path) -> Path:
    require(arch in MACHINES and env['VSCMD_ARG_TGT_ARCH'].lower() == arch, 'Wrong Burn compiler target')
    host = env['VSCMD_ARG_HOST_ARCH'].lower()
    require(host in ('x64', 'arm64'), 'Unexpected SDK host')
    sdk = Path(env['WINDOWSSDKDIR']) / 'bin' / env['WINDOWSSDKVERSION'].strip('\\/') / host
    tools = {**paths, 'mc': sdk / 'mc.exe', 'rc': sdk / 'rc.exe'}
    require(all(tools[name].is_file() for name in ('mc', 'rc', 'cl', 'lib', 'link')), 'Missing Burn compiler tools')
    require((work / 'dutil/dutil.lib').is_file() and (work / 'dutil/inc').is_dir(), 'Build DUtil first')
    selected = sources(source)
    engine, stub = (inputs(selected, project) for project in ('engine', 'stub'))
    root = work.resolve() / 'burn'
    root.mkdir()
    for key, data in selected.items():
        path = root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (root / 'engine/engine.version.h').write_text(HEADER, encoding='ascii')
    (root / 'stub/private.rc').write_text(RESOURCE, encoding='ascii')
    local = dict(env, TEMP=str(root), TMP=str(root))
    for key in ('CL', '_CL_', 'LINK', '_LINK_'):
        local.pop(key, None)

    def run(project, tool, *args):
        subprocess.run([tools[tool], *args], cwd=root / project, env=local, check=True,
                       stdout=sys.stderr, stderr=sys.stderr, timeout=600)

    run('engine', 'mc', '-h', '.', '-r', '.', '-A', '-c', '-z', 'engine.messages', 'engine.mc')
    run('engine', 'rc', '/fo', 'engine.res', 'engine.messages.rc')
    run('stub', 'rc', '/l', '409', '/fo', 'stub.res', 'private.rc')
    base = ['/nologo', '/c', '/MP2', '/O1', '/MT', '/Gy', '/Oi', '/Brepro', '/guard:cf', '/Zc:threadSafeInit-',
            '/DWIN32', '/D_WINDOWS', '/DNDEBUG', '/D_WIN32_MSI=500', '/D_WIN32_WINNT=0x0600',
            '/D_CRT_STDIO_LEGACY_WIDE_SPECIFIERS', '/D_WINSOCK_DEPRECATED_NO_WARNINGS', '/DUNICODE', '/D_UNICODE',
            '/I.', r'/I..\..\dutil\inc', r'/I..\engine\inc', r'/I..\api\burn\inc']
    if arch == 'x86':
        base.extend(['/Gz', '/arch:IA32'])
    run('engine', 'cl', *base, *engine)
    run('engine', 'lib', '/nologo', '/Brepro', '/OUT:engine.lib', *(Path(p).with_suffix('.obj') for p in engine))
    # StubSection.cpp must retain the unreferenced .wixburn data (see stub.vcxproj).
    run('stub', 'cl', *base, '/Gw-', *stub)
    delayed = 'cabinet crypt32 msi rpcrt4 shlwapi userenv version wininet wintrust'.split()
    libraries = [*native.LIBRARIES, 'rpcrt4', 'shlwapi', 'userenv', 'wininet', 'wuguid', 'delayimp']
    run('stub', 'link', '/nologo', '/Brepro', '/INCREMENTAL:NO', '/OPT:REF', '/OPT:ICF', '/GUARD:CF',
        '/SUBSYSTEM:WINDOWS', '/MACHINE:' + arch, '/OUT:burn.exe', '/MANIFEST:NO', '/DEPENDENTLOADFLAG:0x800',
        '/SWAPRUN:CD', '/SWAPRUN:NET', *('/DELAYLOAD:' + dll + '.dll' for dll in delayed),
        *(Path(p).with_suffix('.obj') for p in stub), 'stub.res', r'..\engine\engine.res',
        r'..\engine\engine.lib', r'..\..\dutil\dutil.lib', *(p + '.lib' for p in libraries))
    image = root / 'stub/burn.exe'
    inspect(image.read_bytes(), arch)
    return image
