"""Reproduce the two sets of retained MinGW-w64 CRT objects on Linux x64."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
RELEASE = 'llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64'
RUNNER = '/home/runner/work/llvm-mingw/llvm-mingw'
CRT_TREE = '7a845ce3ca6f5167abcf867e9ae9d6fbb7428abfd23ef4f4f389690558f420d7'
ARCHES = {'x86_64': 'lib64', 'aarch64': 'libarm64'}
SOURCES = {
    'startup': ['crt/crtexe.c'],
    'mingw32': '''crt/_newmode.c crt/dllargv.c crt/gccmain.c crt/merr.c crt/pseudo-reloc.c
        crt/pseudo-reloc-list.c crt/tlssup.c crt/wildcard.c crt/xncommod.c crt/xthdloc.c
        crt/xtxtmode.c crt/cinitexe.c'''.split(),
    'mingwex': '''misc/__mingw_setusermatherr.c crt/loadcfg.S cfguard/mingw_cfguard_support.c
        math/hypotf.c'''.split(),
    'ucrt_extra': '''misc/__initenv.c misc/__p___initenv.c stdio/ucrt___local_stdio_printf_options.c
        misc/ucrt__getmainargs.c misc/ucrt_amsg_exit.c stdio/ucrt_fprintf.c stdio/ucrt_vfprintf.c'''.split(),
}
X64 = '''crt/CRT_fp10.c cfguard/guard_dispatch.S stdio/mingw_fprintf.c stdio/mingw_pformat.c
    gdtoa/dmisc.c gdtoa/gdtoa.c gdtoa/gmisc.c gdtoa/misc.c'''.split()
EDITOR_ONLY = {'math/hypotf.c', 'math/sincos.c', 'math/sincosf.c'}
HEADERS = '''crt/seh_signal_dispatcher.h gdtoa/gd_arith.h gdtoa/gd_qnan.h gdtoa/gdtoa.h
    gdtoa/gdtoaimp.h include/internal.h include/sect_attribs.h complex/complex_internal.h
    stdio/mingw_pformat.h'''.split()
GCC = 'generic-w64-mingw32/include/stdarg.h'
WINE = 'generic-w64-mingw32/include/corecrt_stdio_config.h'
CLANG = 'lib/clang/23/include/stdarg.h'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources(arch):
    result = {src: group for group, files in SOURCES.items() for src in files}
    if arch == 'x86_64':
        result.update(dict.fromkeys(X64, 'mingwex'))
    result.update(dict.fromkeys(['math/sincos.c', 'math/sincosf.c'],
                                'ucrt_extra' if arch == 'x86_64' else 'mingwex'))
    return result


def prepare(root, llvm, crt):
    """Use only the pinned toolchain and 43 reviewed source files in a private directory."""
    pins = json.loads((HERE.parents[1] / 'gnullvm-inputs.json').read_bytes())
    require(digest(llvm.read_bytes()) == pins['llvm'], 'Unexpected LLVM-MinGW compiler archive')
    files = ['bin', 'lib/libLLVM.so.23.1', 'lib/libclang-cpp.so.23.1', 'lib/clang/23/include',
             'generic-w64-mingw32/include']
    for arch in ARCHES:
        files += [arch + '-w64-mingw32/' + name for name in
                  ('include', 'lib/libmingw32.a', 'lib/libmingwex.a', 'lib/libucrt.a', 'lib/crt2.o')]
    subprocess.run(['tar', '-xJf', llvm.resolve(), '--strip-components=1',
                    *(RELEASE + '/' + name for name in files)], cwd=root, check=True,
                   env={'PATH': '/usr/bin:/bin'})
    hashes = {}
    for path in [*sources('x86_64'), *HEADERS]:
        data = (crt / path).read_bytes()
        dest = root / 'crt' / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        hashes[path] = digest(data)
    require(digest(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()) == CRT_TREE,
            'Unexpected CRT source set')


def flags(arch, group, source, root):
    args = ['-mguard=cf', '-DHAS_CFGUARD', '-I../include', '-O2', '-g',
            f'-fdebug-prefix-map={root}={RUNNER}/install/llvm-mingw',
            f'-fdebug-compilation-dir={RUNNER}/mingw-w64/mingw-w64-crt/build-{arch}']
    if source.endswith('.c'):
        args += ['-std=gnu99', '-fno-builtin', '-D_CRTBLD', '-D_WIN32_WINNT=0x0f00',
                 '-D__MSVCRT_VERSION__=0x600', '-D__USE_MINGW_ANSI_STDIO=0']
    if arch == 'aarch64':
        args.append('-marm64x')
    if group in ('startup', 'mingw32'):
        args.append('-D_SYSCRT=1')
    if group == 'ucrt_extra':
        args.append('-D__LIBMSVCRT__')
    return args


def dependencies(root, cwd, source):
    # The controlled input tree has no spaces or Make metacharacters.
    names = (cwd / 'inputs.d').read_text().replace('\\\n', ' ').split()
    require(names[0] == 'result.o:' and names[1] == '../' + source, 'Unexpected dependency rule')
    paths = sorted({str((cwd / name).resolve(strict=True).relative_to(root)) for name in names[1:]})
    require(all(p.startswith(('crt/', 'lib/clang/23/include/', 'generic-w64-mingw32/include/'))
                for p in paths), 'Undeclared compiler input')
    return paths


def rebuild(root, arch, source, group):
    cwd = root / 'crt' / ('build-' + arch)
    cwd.mkdir(exist_ok=True)
    libdir = root / (arch + '-w64-mingw32') / 'lib'

    def run(tool, *args):
        return subprocess.check_output([root / 'bin' / tool, *args], cwd=cwd,
                                       env={'PATH': '/usr/bin:/bin', 'TMPDIR': str(cwd)})

    run(arch + '-w64-mingw32-clang', *flags(arch, group, source, root), '-MD', '-MF', 'inputs.d',
        '-c', '../' + source, '-o', 'result.o')
    actual = (cwd / 'result.o').read_bytes()
    member = 'crt2.o'
    if group == 'startup':
        expected = (libdir / member).read_bytes()
    else:
        member = f'{ARCHES[arch]}_lib{group}_a-{Path(source).stem}.o'
        archive = 'lib' + group.removesuffix('_extra') + '.a'
        expected = run('llvm-ar', 'p', libdir / archive, member)
        if arch == 'aarch64':
            # ARM64X embeds the ARM64EC object. llvm-ar splits it when creating a library.
            (cwd / 'split.a').unlink(missing_ok=True)
            run('llvm-ar', 'rcD', 'split.a', 'result.o')
            actual = run('llvm-ar', 'p', 'split.a', 'result.o')
    require(expected and actual == expected, f'{arch} differs from upstream {member}')
    return dict(member=member, objectSha256=digest(actual), inputs=dependencies(root, cwd, source))


def review_headers(root, names, expected):
    pattern = rb'\bWine project\b|GNU (?:Lesser |Library )?General Public License|\b(?:GPL|LGPL)-[23]'
    marked = {p for p in names if re.search(pattern, (root / p).read_bytes(), re.I)}
    require(marked == expected and b'placed in the Public Domain' in (root / WINE).read_bytes(),
            'Review changed license markers in compiler inputs')


def audit(root, arch):
    groups = sources(arch)
    rows = {src: rebuild(root, arch, src, group) for src, group in groups.items()}
    review_headers(root, {path for row in rows.values() for path in row['inputs']}, {GCC, WINE})
    # Force quoted includes to fall through to Clang's resource headers, too.
    gcc = root / GCC
    hidden = root / 'unused-header'
    gcc.rename(hidden)
    try:
        for src, row in rows.items():
            if GCC in row['inputs']:
                check = rebuild(root, arch, src, groups[src])
                require(set(check['inputs']) == set(row['inputs']) - {GCC} and CLANG in check['inputs']
                        and check['objectSha256'] == row['objectSha256'], 'Unexpected stdarg.h control')
                row['withoutGccHeader'] = check['inputs']
    finally:
        hidden.rename(gcc)
    counts = [sum(name in r['inputs'] for r in rows.values()) for name in (GCC, WINE)]
    require(counts == ([10, 9] if arch == 'x86_64' else [7, 7]), 'Review changed header consumers')
    return rows


def compare_objects(rows, objects, role):
    expected = {row['member']: row['objectSha256'] for src, row in rows.items()
                if role == 'desktop' or src not in EDITOR_ONLY}
    actual = [obj for obj in objects if obj['library'] != 'libunwind.a'
              and not (obj['library'] or '').endswith('.rlib')]
    require(len(actual) == len(expected)
            and {o['object']: o['objectSha256'] for o in actual} == expected,
            'Changed retained MinGW objects for ' + role)


def check_links(path, revision, arch, rows, *, compare=compare_objects):
    sys.path.insert(0, str(HERE.parents[1]))
    try:
        import gnullvm
    finally:
        del sys.path[:1]
    result = {}
    with ZipFile(path) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), 'Duplicate compiler ZIP path')
        for role, name in gnullvm.BINARY.items():
            prefix = 'prototype-' + role + '/'
            receipt = json.loads(archive.read(prefix + ('compiler.json' if role == 'desktop' else 'build.json')))
            require(receipt['revision'] == revision, 'Different compiler revision')
            image = archive.read(prefix + name)
            gnullvm.validate(receipt, arch + '-pc-windows-gnullvm', image)
            compare(rows, receipt['gnullvm']['objects'], role)
            result[role] = digest(image)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--llvm', type=Path, required=True, help='Pinned LLVM-MinGW Linux .tar.xz')
    parser.add_argument('--crt', type=Path, required=True, help='Upstream mingw-w64-crt directory')
    parser.add_argument('--revision', help='Full product revision for the two private compiler ZIPs')
    parser.add_argument('--x64', type=Path)
    parser.add_argument('--arm64', type=Path)
    args = parser.parse_args()
    packages = {'x86_64': args.x64, 'aarch64': args.arm64}
    if args.revision or any(packages.values()):
        require(all(packages.values()) and re.fullmatch('[a-f0-9]{40}', args.revision or ''),
                'Expected both compiler ZIPs and the full source revision')
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        require(re.fullmatch('/[a-zA-Z0-9._/-]+', str(root)), 'Use a simple temporary path')
        prepare(root, args.llvm, args.crt)
        rows = {arch: audit(root, arch) for arch in ARCHES}
        report = dict(objects=rows)
        if args.revision:
            report.update(revision=args.revision, images={
                arch: check_links(path, args.revision, arch, rows[arch]) for arch, path in packages.items()})
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
