"""Private Linux x64 build trial for the WiX 6.0.2 native CLI helper. Never execute it."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import wix_recipient as cli
from inventory import require, sha
from license_review import encode

sys.path.insert(0, str(HERE.parent / 'offline/windows'))
try:
    import gnullvm_probe as gnu
finally:
    sys.path.pop(0)

REPORT = '5a52a91d3d7d5a189d281f24e474729f9cf4c285dc1512b38d9cce5999c18d62'
IMAGE = 'c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5'
DUTIL = ('aclutil apputil cabcutil cabutil certutil conutil cryputil dictutil dirutil dutil '
         'envutil fileutil memutil pathutil path2utl strutil verutil').split()
SYSTEM = ('winsock2 windows windowsx intsafe strsafe wininet msi msiquery psapi shlobj shlwapi '
          'tlhelp32 lm stddef userenv winioctl wtsapi32 commctrl dbt shellscalingapi aclapi softpub wintrust')
HEADERS = ('dutilsources compat dutil verutil aclutil apputil atomutil buffutil cabcutil cabutil '
           'certutil conutil cryputil envutil dirutil dlutil dpiutil fileutil guidutil dictutil '
           'memutil osutil pathutil procutil regutil strutil timeutil')
GUARD = ['-fstack-protector-strong', '-mguard=cf']
FLAGS = ('-std=c++20 -fms-extensions -fno-exceptions -fno-rtti -Os -ffunction-sections -fdata-sections '
         '-DWIN32 -D_WINDOWS -DNDEBUG -D_WIN32_MSI=500 -D_WIN32_WINNT=0x0600 '
         '-D_CRT_STDIO_LEGACY_WIDE_SPECIFIERS -D_WINSOCK_DEPRECATED_NO_WARNINGS -Idutil/inc').split()


def replace(text, old, new):
    require(text.count(old) == 1, 'Expected one source match for ' + old)
    return text.replace(old, new)


def separate(text, numbers):
    """Keep scalar assignments in place. Permit forward jumps over declarations."""
    lines = text.splitlines(True)
    for number in numbers:
        declaration, value = lines[number-1].split(' = ', 1)
        name = declaration.split()[-1].lstrip('*')
        require(name.isidentifier() and value.endswith(';\n'), 'Unexpected declaration')
        lines[number-1] = declaration + '; ' + name + ' = ' + value
    return ''.join(lines)


def adapt(original, units):
    files = {path: raw.decode() for path, raw in original.items()}
    text = '\n'.join(files.values())
    sal = set(re.findall(r'\b__(?:deref\w*|in\w*|out\w*|nullnullterminated|callback|fallthrough|'
                         r'format_string|success|reserved|sql_command)\b', text))
    compat = ''
    for word in sorted(sal):
        suffix = '(...)' if word + '(' in text else ''
        compat += f'#ifndef {word}\n#define {word}{suffix}\n#endif\n'
    files['dutil/inc/compat.h'] = compat
    pre = files['dutil/precomp.h'].split('#include', 1)[0]
    pre += ''.join(f'#include <{x}.h>\n' for x in SYSTEM.split()) + '\n'
    pre += ''.join(f'#include "{x}.h"\n' for x in HEADERS.split())
    files['dutil/precomp.h'] = pre + (
        '\n#ifndef min\n#define min(x,y) (((x)<(y))?(x):(y))\n#define max(x,y) (((x)>(y))?(x):(y))\n#endif\n')
    for path, before, after in (
        ('wixnative/precomp.h', '#include <mergemod.h>\n', ''),
        ('wixnative/precomp.h', '#include "dutil.h"', '#include "compat.h"\n#include "dutil.h"'),
        ('dutil/inc/cabutil.h', 'sys\\stat.h', 'sys/stat.h'),
        ('dutil/cabcutil.cpp', 'const int nAlphabets = 26;', 'enum { nAlphabets = 26 };'),
        ('dutil/fileutil.cpp', 'STRSAFE_MAX_LENGTH', '(STRSAFE_MAX_CCH - 1)'),
        ('dutil/inc/certutil.h', '__out_bcount(*pcbValue) LPVOID pvValue,', '__deref_out_bound LPVOID* ppvValue,'),
        ('wixnative/certhashes.cpp', 'BYTE* pbThumbprint', 'LPVOID pbThumbprint'),
        ('wixnative/certhashes.cpp', 'StrAllocHexEncode(pbThumbprint,', 'StrAllocHexEncode(static_cast<BYTE*>(pbThumbprint),'),
        ('wixnative/smartcab.cpp', 'L"%s\\t%s\\t%s\\r\\n"', 'L"%ls\\t%ls\\t%ls\\r\\n"'),
        ('dutil/fileutil.cpp', 'L"%s%s%05d.%s"', 'L"%ls%ls%05d.%ls"'),
        ('dutil/pathutil.cpp', 'L"%s%s"', 'L"%ls%ls"'),
    ):
        files[path] = replace(files[path], before, after)
    for name, numbers in {'cabcutil': [305, 850], 'conutil': [387, 388, 390],
                          'dictutil': [346, 375, 427, 540, 589, 638], 'fileutil': [117, 697, 698],
                          'pathutil': [476, 513, 1374, 1375]}.items():
        path = 'dutil/' + name + '.cpp'
        files[path] = separate(files[path], numbers)
    for path in units + ['dutil/inc/' + h + '.h' for h in HEADERS.split()]:
        files[path] = re.sub(r', *__VA_ARGS__', r' __VA_OPT__(,) __VA_ARGS__', files[path])
    return {path: text.encode() for path, text in files.items()}


def prepare(archive, work):
    with ZipFile(cli.sdk.original(archive, cli.SELECTION)) as z:
        original = cli.native_files({k: z.read(k) for k in z.namelist() if cli.include(k)})
    units = sorted(k for k in original if k.startswith('wixnative/') and k.endswith('.cpp'))
    units += ['dutil/' + name + '.cpp' for name in DUTIL]
    require(len(original) == 142 and len(units) == 23, 'Different native source selection')
    files = adapt(original, units)
    changed = {}
    for path, raw in files.items():
        dest = work / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        if original.get(path) != raw:
            changed[path] = sha(raw)
    return units, changed


def inspect(path):
    raw = path.read_bytes()
    info = cli.sdk.native.inspect(raw, 'x64')
    opt = struct.unpack_from('<I', raw, 60)[0] + 24
    flags, = struct.unpack_from('<H', raw, opt + 70)
    require(flags & 0x4140 == 0x4140 and info['coffStamp'] == 0, 'Expected ASLR, DEP, CFG and zero timestamp')
    require(struct.unpack_from('<II', raw, opt + 112 + 13*8) == (0, 0), 'Unexpected delayed imports')
    imports = gnu.pe_imports(path, 0x8664)
    expected = {'CRYPT32.dll', 'Cabinet.dll', 'msi.dll', 'WINTRUST.dll', 'KERNEL32.dll'}
    expected.update('api-ms-win-crt-' + name + '-l1-1-0.dll' for name in
                    'stdio string locale runtime heap private math utility environment'.split())
    require(set(imports) == expected, 'Unexpected native imports')
    require(info['sha256'] == IMAGE, 'Different native helper')
    return dict(info, imports=imports)


def link_inputs(log, sizes, llvm, work, objects):
    excluded = json.loads((HERE.parent / 'gnullvm-inputs.json').read_bytes())['excludedX64Objects']
    require(len(excluded) == 34, 'Different VC comparison')
    inputs, sources = {}, defaultdict(list)
    reads = {line.split(': Reading ', 1)[1] for line in log.splitlines() if ': Reading ' in line}
    for name in sorted(reads):
        if name.endswith(')'):
            library, member = name[:-1].rsplit('(', 1)
            sources[member].append(library)
            continue
        path = (work / name).resolve()
        require(name in objects or path.is_relative_to(llvm), 'External link input ' + name)
        require(path.name not in inputs, 'Ambiguous input ' + name)
        digest = gnu.sha(path)
        count = gnu.check_members(path, digest, excluded)
        inputs[path.name] = dict(sha256=digest, members=count)
    require(set(objects) <= reads and len(inputs) == 53, 'Incomplete link inputs')
    retained, archives = {}, {}
    for name, size in sorted(sizes.items()):
        if name in reads:
            origin = 'WiX' if name in objects else 'LLVM-MinGW'
            digest = inputs[Path(name).name]['sha256']
        else:
            require(len(sources[name]) == 1, 'Expected one source for ' + name)
            origin, = sources[name]
            if origin not in archives:
                matches = [Path(p) for p in reads if Path(p).name == origin and Path(p).is_absolute()]
                require(len(matches) == 1, 'Missing archive ' + origin)
                archives[origin] = gnu.archive_members(matches[0])
            hashes = [m['sha256'] for m in archives[origin] if m['name'] == name]
            require(len(hashes) == 1, 'Ambiguous archive member ' + name)
            digest, = hashes
        key = name if name in objects else Path(name).name
        require(key not in retained, 'Duplicate object ' + key)
        retained[key] = dict(origin=origin, sha256=digest, mappedBytes=size)
    require(len(retained) == 49, 'Different mapped object count')
    return dict(inputs=inputs, retained=retained)


def build(archive, llvm, work):
    compiler = llvm / 'bin/x86_64-w64-mingw32-clang++'
    require(gnu.sha(llvm / 'bin/clang-23') == 'e776f194247fcb4e9c2b462f58bb3677bc9c4d38ffefbf2f26745c07141bdb97'
            and gnu.sha(llvm / 'bin/lld') == gnu.LLD, 'Different LLVM toolchain')
    units, changes = prepare(archive, work)

    def compile_unit(unit):
        defines = ['-DUNICODE', '-D_UNICODE'] if unit.startswith('wixnative/') else ['-D_MBCS']
        obj = unit[:-4] + '.o'
        subprocess.run([compiler, *FLAGS, *GUARD, *defines, '-c', unit, '-o', obj], cwd=work, check=True)
        return obj

    with ThreadPoolExecutor(max_workers=3) as pool:
        objects = list(pool.map(compile_unit, units))
    libs = ['-lshlwapi'] + ['-l' + name for name in cli.sdk.native.LIBRARIES]
    args = [compiler, '-static', *GUARD, '-municode',
            '-Wl,--no-insert-timestamp,--build-id=none,--verbose,--gc-sections,-Map=link.map',
            '-o', 'wixnative.exe', *objects, *libs]
    link = subprocess.run(args, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    require(link.returncode == 0, link.stdout[-2000:])
    sizes = gnu.mapped_objects((work / 'link.map').read_text().splitlines())
    receipt = link_inputs(link.stdout, sizes, llvm, work, objects)
    report = encode(dict(selection=cli.SELECTION, changes=changes, image=inspect(work / 'wixnative.exe'), **receipt))
    require(sha(report) == REPORT, 'Changed native build receipt')
    return report


def retain(work, archive, output, report):
    # Keep every selected native source alongside the executable, including unmodified headers.
    require(sha(report) == REPORT, 'Unauthenticated build report')
    with ZipFile(cli.sdk.original(archive, cli.SELECTION)) as z:
        names = list(cli.native_files({k: z.read(k) for k in z.namelist() if cli.include(k)}))
        output.mkdir(mode=0o700)
        for name in ('LICENSE.TXT', 'OSMFEULA.txt'):
            (output / name).write_bytes(z.read(name))
    for name in names + ['dutil/inc/compat.h', 'wixnative.exe']:
        dest = output / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((work / name).read_bytes())
    (output / 'receipt.json').write_bytes(report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('selection', type=Path)
    parser.add_argument('llvm', type=Path)
    parser.add_argument('--private-output', type=Path, help='New directory for an internal, disconnected VM trial only')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        report = build(args.selection, args.llvm.resolve(strict=True), work)
        if args.private_output:
            retain(work, args.selection, args.private_output, report)
        sys.stdout.buffer.write(report)
