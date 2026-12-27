"""Recompile the 30 external x64 runtime objects in the private WiX helper. No Windows execution."""
import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZipInfo

# The original paths are part of CodeView and DWARF data. Use a private tmpfs in the offline namespace.
ROOT = Path('/home/runner/work/llvm-mingw/llvm-mingw')
LLVM = ROOT / 'install/llvm-mingw'
MINGW = ROOT / 'mingw-w64'
CRT = MINGW / 'mingw-w64-crt'
BUILD = CRT / 'build-x86_64'
RT = ROOT / 'compiler-rt'
REPORT = '5a52a91d3d7d5a189d281f24e474729f9cf4c285dc1512b38d9cce5999c18d62'
ARCHIVES = {
    'mingw.tar.gz': '923b77197fc91a1e16eac5130d64fb205af626bc55e469b0038cfca4b7662e04',
    'llvm.tar.xz': '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be',
}
BUILTINS = {
    'LICENSE.TXT': '1a8f1058753f1ba890de984e48f0242a3a5c29a6a8f2ed9fd813f36985387e8d',
    'lib/builtins/assembly.h': '1bb51fc4748e44a6026c5546fa0526e71e5cf7c5111d46a8bbcd9dcb5c125cef',
    'lib/builtins/x86_64/chkstk.S': 'eadb9b028c8fc2ea1c685c61f61a84bd3defe82f8441a6845b14123de3b478c5',
}
STACK = 'chkstk.S.obj'
COUNTS = {'LLVM-MinGW': 1, 'libmingw32.a': 12, 'libmingwex.a': 7, 'libmsvcrt.a': 9,
          'libclang_rt.builtins-x86_64.a': 1}


MINGW_INCLUDE = 'install/llvm-mingw/generic-w64-mingw32/include/'
CLANG = 'install/llvm-mingw/lib/clang/23/include/'
OMIT = MINGW_INCLUDE + 'stdarg.h'
EMPTY = {MINGW_INCLUDE + 'msxml.h', MINGW_INCLUDE + 'pthread_signal.h'}
EMPTY.update(CLANG + k + 'intrin.h' for k in ('avx512vlvp2intersect', 'avx512vp2intersect', 'avxvnni', 'keylocker'))
CLANG_BLOBS = '67fb5518d95e702cce6dca7722fdfe87fb8089cbcb82b65b669010d80bab3f5a'


def digest(data):
    return sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError('Unexpected SHA-256 for ' + path.name)
    return data


def objects(report):
    result = {k: v for k, v in report['retained'].items() if v['origin'] != 'WiX'}
    if len(report['retained']) != 49 or Counter(row['origin'] for row in result.values()) != COUNTS:
        raise ValueError('Changed native link inputs')
    return result


def target(name):
    if name == 'crt2u.o':
        return Path('lib64/crt2u.o')
    stem = name.split('_a-', 1)[1].removesuffix('.o')
    choices = [p for p in CRT.glob('*/' + stem + '.*') if p.suffix in ('.c', '.S')]
    source, = choices
    return Path(source.parent.name) / name


def inputs(path, root):
    # The recorded dependency paths contain no whitespace or make substitutions.
    target_name, paths = path.read_text().replace('\\\n', ' ').split(': ', 1)
    if not target_name.endswith(('.o', '.obj')):
        raise ValueError('Missing compiler target')
    result = set()
    for item in paths.split():
        source = (root / item).resolve(strict=True)
        if not source.is_relative_to(ROOT) or not source.is_file():
            raise ValueError('Unexpected external header')
        result.add(source.relative_to(ROOT).as_posix())
    if not result:
        raise ValueError('No compiler dependencies')
    return sorted(result)


def compile_objects(names):
    env = dict(PATH=f'{LLVM}/bin:/usr/bin:/bin', HOME='/tmp', LC_ALL='C')
    BUILD.mkdir()
    tasks = {k: target(k) for k in names if k != STACK}
    for folder in {p.parent for p in tasks.values()}:
        (BUILD / folder).mkdir()

    def run(*args):
        subprocess.run(args, cwd=BUILD, env=env, stdout=sys.stderr, check=True, timeout=180)

    run('../configure', '--build=x86_64-pc-linux-gnu', '--host=x86_64-w64-mingw32', '--prefix=' + str(LLVM / 'x86_64-w64-mingw32'),
        '--disable-lib32', '--enable-lib64', '--with-default-msvcrt=ucrt', '--enable-cfguard',
        '--disable-dependency-tracking')
    cc = 'x86_64-w64-mingw32-gcc -MD'
    run('make', '-j3', 'CC=' + cc, 'CCAS=' + cc, *tasks.values())
    run('x86_64-w64-mingw32-clang', '-MD', '-mguard=cf', '-c', RT / 'lib/builtins/x86_64/chkstk.S',
        '-o', STACK)
    tasks[STACK] = Path(STACK)
    results = {}
    for name, path in tasks.items():
        raw = checked(BUILD / path, names[name]['sha256'])
        dep = Path('lib64/crt1u.d') if name == 'crt2u.o' else path.with_suffix('.d')
        results[name] = dict(names[name], bytes=len(raw), inputs=inputs(BUILD / dep, BUILD))
    return results


def collect(paths):
    # Keep original notices and local sources. Inventory installed toolchain headers separately.
    names = {k for k in paths if not k.startswith('install/') and k != 'mingw-w64/mingw-w64-crt/build-x86_64/config.h'}
    names.update('mingw-w64/' + k for k in ('AUTHORS', 'COPYING', 'DISCLAIMER', 'DISCLAIMER.PD',
                 'COPYING.MinGW-w64/COPYING.MinGW-w64.txt', 'COPYING.MinGW-w64-runtime/COPYING.MinGW-w64-runtime.txt'))
    names.add('compiler-rt/LICENSE.TXT')
    texts = {}
    for name in sorted(names):
        data = (ROOT / name).read_bytes()
        if b'\0' in data or Path(name).suffix not in ('', '.PD', '.txt', '.TXT', '.c', '.S', '.h'):
            raise ValueError('Unexpected source material ' + name)
        texts[name] = data
    return texts


def mingw_source(name):
    if name == 'pthread_signal.h':
        return MINGW / 'mingw-w64-libraries/winpthreads/include' / name
    if name == '_mingw.h':
        return MINGW / 'mingw-w64-headers/crt/_mingw.h.in'
    matches = [MINGW / 'mingw-w64-headers' / d / name for d in ('include', 'crt', 'defaults')]
    source, = (p for p in matches if p.is_file() and p.read_bytes() == (ROOT / MINGW_INCLUDE / name).read_bytes())
    return source


def provenance(paths):
    blobs, origins = {}, {}
    for path in sorted(paths):
        if path.startswith(CLANG):
            key = 'clang/lib/Headers/' + path[len(CLANG):]
            data = (ROOT / path).read_bytes()
            blobs[key] = sha1(b'blob %d\0' % len(data) + data).hexdigest()
            origins[path] = key
        elif path.startswith(MINGW_INCLUDE):
            name = path[len(MINGW_INCLUDE):]
            source = mingw_source(name)
            raw = source.read_bytes()
            if name == '_mingw.h':
                raw = raw.replace(b'@DEFAULT_MSVCRT_VERSION@', b'0xE00').replace(b'@DEFAULT_WIN32_WINNT@', b'0x601')
            if raw != (ROOT / path).read_bytes():
                raise ValueError('Different installed header')
            origins[path] = source.relative_to(ROOT).as_posix()
    rows = ''.join(f'{value}  {key}\n' for key, value in sorted(blobs.items())).encode()
    if digest(rows) != CLANG_BLOBS or len(origins) != 337:
        raise ValueError('Review the Clang or MinGW header list')
    return origins, rows


def compare(before, after):
    if before.keys() != after.keys():
        raise ValueError('Changed object set')
    for name, row in before.items():
        expected = dict(row, inputs=[p for p in row['inputs'] if p != OMIT])
        if after[name] != expected:
            raise ValueError('Different control object or include list for ' + name)


def repeat(names, results, paths):
    # These files exist only inside our freshly extracted temporary toolchain.
    if not paths.issuperset(EMPTY | {OMIT}):
        raise ValueError('Missing original control headers')
    BUILD.rename(CRT / 'original-build')
    for name in sorted(EMPTY | {OMIT}):
        path = ROOT / name
        path.rename(path.with_suffix('.original'))
        if name != OMIT:
            path.touch(exist_ok=False)
    compare(results, compile_objects(names))


def review(directory, destination):
    report = json.loads(checked(directory / 'native.json', REPORT))
    names = objects(report)
    ROOT.mkdir(parents=True)
    for key, expected in BUILTINS.items():
        path = RT / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(checked(directory / 'compiler-rt' / key, expected))
    for key, folder in (('llvm.tar.xz', LLVM), ('mingw.tar.gz', MINGW)):
        folder.mkdir(parents=True)
        # Supply tar only the byte stream that passed the pin.
        subprocess.run(['tar', '-xJf' if key.endswith('xz') else '-xzf', '-', '--strip-components=1', '-C', folder],
                       input=checked(directory / key, ARCHIVES[key]), check=True, timeout=180)
    results = compile_objects(names)
    paths = {k for row in results.values() for k in row['inputs']}
    files = collect(paths)
    origins, rows = provenance(paths)
    count = len(files)
    files['clang-blobs.txt'] = rows
    details = dict(headerOrigins=origins, omitted=OMIT, empty=sorted(EMPTY), nativeReport=REPORT, objects=results, archives=ARCHIVES, sources=count,
                   dependencies={k: digest((ROOT / k).read_bytes()) for k in sorted(paths)},
                   toolchainHeaders=sum(k.startswith('install/') for k in paths),
                   windowsExecuted=False, distributionApproved=False)
    repeat(names, results, paths)
    raw = (json.dumps(details, sort_keys=True, indent=2) + '\n').encode()
    files['runtime.json'] = raw
    files['SHA256SUMS'] = ''.join(f'{digest(data)}  {name}\n' for name, data in sorted(files.items())).encode()
    if digest(raw) != '119b6553159aa5b6ba225acbae276ef88fdb437ad01ad12bbc99f05789ff3bba':
        raise ValueError('Review changed sources, tools or compiler inputs')
    with ZipFile(destination, 'x') as z:
        for name, data in sorted(files.items()):
            z.writestr(ZipInfo(name), data)
    with ZipFile(destination) as z:
        if z.namelist() != sorted(files) or any(z.read(k) != v for k, v in files.items()):
            raise ValueError('Different runtime review ZIP')
    return raw


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('destination', type=Path)
    sys.stdout.buffer.write(review(**vars(parser.parse_args())))
