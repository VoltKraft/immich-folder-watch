"""Rebuild the retained LLVM libunwind objects from their pinned source and header set."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import mingw_crt_headers as crt
from mingw_crt_headers import require, digest

SOURCES = 'Unwind-seh.cpp UnwindLevel1-gcc-ext.c UnwindLevel1.c UnwindRegistersSave.S libunwind.cpp'.split()
HEADERS = '''AddressSpace.hpp CompactUnwinder.hpp DwarfInstructions.hpp DwarfParser.hpp EHHeaderParser.hpp
RWMutex.hpp Registers.hpp Unwind-EHABI.h UnwindCursor.hpp assembly.h config.h dwarf2.h libunwind_ext.h shadow_stack_unwind.h'''
PUBLIC = '__libunwind_config.h libunwind.h unwind.h unwind_itanium.h'
FILES = ['src/' + name for name in SOURCES + HEADERS.split()] + ['include/' + name for name in PUBLIC.split()]
TREE = '9c52fc852e2682e5eaa0626629441acf1e7a2607eaa3d45d5b2f54014e308271'
UPSTREAM = 'https://raw.githubusercontent.com/llvm/llvm-project/8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3/libunwind/'
# __FILE__ in the ARM64 assert references this literal POSIX build path.
ORIGIN = Path(crt.RUNNER) / 'llvm-project/libunwind'


def sources(path, fetch=False):
    result = {}
    for name in sorted(FILES):
        item = path / name
        if fetch and not item.exists():
            item.parent.mkdir(parents=True, exist_ok=True)
            data = subprocess.check_output(['curl', '-fsSL', '--retry', '3', '--proto', '=https',
                                            '--proto-redir', '=https', UPSTREAM + name])
            with item.open('xb') as f:
                f.write(data)
        data = item.read_bytes()
        require(b'SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception' in data, 'Review source ' + name)
        result[name] = digest(data)
    require(digest(json.dumps(result, sort_keys=True).encode()) == TREE, 'Different libunwind inputs')
    return result


def compare(rows, objects, role):
    observed = [row for row in objects if row['library'] == 'libunwind.a']
    require(len(observed) == len(rows) == 5 and
            {o['object']: o['objectSha256'] for o in observed} == rows, 'Different libunwind members for ' + role)


def compile_one(root, arch, name):
    member = name + '.obj'
    args = ['-I' + str(ORIGIN / 'include'), '-D_LIBUNWIND_IS_NATIVE_ONLY', '-UNDEBUG', '-O3',
            '-funwind-tables', '-D_LIBUNWIND_HIDE_SYMBOLS', '-fvisibility=hidden',
            '-fvisibility-global-new-delete=force-hidden', '-ffunction-sections', '-fdata-sections',
            '-marm64x' if arch == 'aarch64' else '-D__USE_MINGW_ANSI_STDIO=1']
    if name.endswith('.cpp'):
        args += ['-std=c++17', '-fno-exceptions', '-fno-rtti', '-mguard=cf', '-nostdinc++']
    elif name.endswith('.c'):
        args += ['-std=c99', '-fexceptions', '-mguard=cf']

    with tempfile.TemporaryDirectory(dir=root) as work:
        def run(tool, *options):
            return subprocess.check_output([root / 'bin' / tool, *options], cwd=work,
                                           env=dict(PATH='/usr/bin:/bin', TMPDIR=work))
        triple = arch + '-w64-mingw32'
        run(triple + '-clang', *args, '-MD', '-MF', 'inputs.d', '-c', ORIGIN / 'src' / name, '-o', member)
        expected = run('llvm-ar', 'p', root / triple / 'lib/libunwind.a', member)
        if arch == 'aarch64':
            run('llvm-ar', 'rcD', 'split.a', member)
            compiled = run('llvm-ar', 'p', 'split.a', member)
        else:
            compiled = (Path(work) / member).read_bytes()
        require(expected and expected == compiled, 'Different upstream object ' + member)
        paths = (Path(work) / 'inputs.d').read_text().replace('\\\n', ' ').split()
        inputs = set()
        for item in map(Path, paths[1:]):
            if item.is_relative_to(ORIGIN):
                require(str(item.relative_to(ORIGIN)) in FILES, 'Unexpected libunwind header ' + str(item))
            else:
                relative = str(item.resolve(strict=True).relative_to(root))
                require(relative.startswith(('lib/clang/23/include/', 'generic-w64-mingw32/include/')),
                        'Unexpected external header')
                inputs.add(relative)
        return digest(compiled), inputs


def audit(root, arch):
    rows = {}
    headers = set()
    for name in SOURCES:
        sha, deps = compile_one(root, arch, name)
        rows[name + '.obj'] = sha
        headers.update(deps)
    return rows, headers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', type=Path, help='only acquire the 23 source files')
    parser.add_argument('--llvm', type=Path)
    parser.add_argument('--revision')
    parser.add_argument('--x64', type=Path)
    parser.add_argument('--arm64', type=Path)
    args = parser.parse_args()
    if args.fetch:
        sources(args.fetch, fetch=True)
        return
    require(args.llvm and bool(args.revision) == bool(args.x64) == bool(args.arm64), 'Supply both compiler ZIPs')
    report = dict(sources=sources(ORIGIN), objects={}, headers={}, images={})
    with args.llvm.open('rb') as f:
        pin = json.loads((HERE.parents[1] / 'gnullvm-inputs.json').read_bytes())['llvm']
        require(hashlib.file_digest(f, 'sha256').hexdigest() == pin, 'Different LLVM toolchain')
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        subprocess.run(['tar', '-xJf', args.llvm, '--strip-components=1', '-C', root], check=True)
        # Omit the MinGW stdarg.h entirely. Every result must still match the distributed library.
        header = root / 'generic-w64-mingw32/include/stdarg.h'
        header.unlink()
        for arch, archive in [('x86_64', args.x64), ('aarch64', args.arm64)]:
            rows, headers = audit(root, arch)
            crt.review_headers(root, headers, {crt.WINE})
            report['objects'][arch] = rows
            report['headers'][arch] = {name: digest((root / name).read_bytes()) for name in sorted(headers)}
            if archive:
                report['images'][arch] = crt.check_links(archive, args.revision, arch, rows, compare=compare)
    print(json.dumps(dict(report, revision=args.revision, omitted='mingw-w64 stdarg.h'), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
