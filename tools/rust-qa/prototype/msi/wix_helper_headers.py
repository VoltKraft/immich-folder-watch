"""Reproduce the 23 C++ objects and linked helper with six alternative header inputs on Linux x64."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_edit_build as build

TREE = 'df97df5ad6a0990445af79ca26ca8ef07d0f9514aa4e82bef832484f6eaafbff'
LLVM = '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be'
IMAGE = 'c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5'
REPORT = '7e588f8f3edef3e8488dc1dab16ffa5fc65c6f54b0d6329209cdb3bae3e5de04'
OMIT = 'generic-w64-mingw32/include/stdarg.h'
FORWARD = 'generic-w64-mingw32/include/msxml.h'
BLANK = ['lib/clang/23/include/' + k + 'intrin.h' for k in
         ('avx512vlvp2intersect', 'avx512vp2intersect', 'avxvnni', 'keylocker')]


def dependencies(path, work, llvm):
    # The pinned file names and private temporary directory contain no make escapes or spaces.
    target, rows = path.read_text().replace('\\\n', ' ').split(': ', 1)
    if target != path.relative_to(work).with_suffix('.o').as_posix() or not rows.strip():
        raise ValueError('Different compiler dependency target')
    paths = {(work / name).resolve(strict=True) for name in rows.split()}
    return sorted('tool/' + p.relative_to(llvm).as_posix() if p.is_relative_to(llvm) else
                  'native/' + p.relative_to(work).as_posix() for p in paths)


def compile_units(root, sources, llvm, recipe):
    work = shutil.copytree(sources / 'native', root / 'native')
    build.build_native(work, llvm, dict(recipe, flags=recipe['flags'] + ['-MD']), root)
    if build.digest(root / 'wixnative.exe') != IMAGE:
        raise ValueError('Different native helper')
    result = {}
    for unit in recipe['units']:
        obj = (work / unit).with_suffix('.o')
        result[unit] = dict(object=build.digest(obj), inputs=dependencies(obj.with_suffix('.d'), work, llvm))
    return result


def compare(before, after):
    expected = {unit: dict(row, inputs=[k for k in row['inputs'] if k != 'tool/' + OMIT])
                for unit, row in before.items()}
    if expected != after:
        raise ValueError('Changed native object or dependency list')


def review(sources, archive):
    if sys.platform != 'linux' or platform.machine() != 'x86_64':
        raise ValueError('Use an isolated Linux x64 host')
    if build.digest(sources / 'SHA256SUMS') != TREE:
        raise ValueError('Different editable tree')
    build.check_sources(sources, [])
    recipe = json.loads((sources / 'recipe.json').read_bytes())
    raw = archive.read_bytes()
    if sha256(raw).hexdigest() != LLVM:
        raise ValueError('Different LLVM-MinGW archive')
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        llvm = root / 'llvm'
        llvm.mkdir()
        subprocess.run(['tar', '-xJf', '-', '--strip-components=1', '-C', llvm], input=raw,
                       check=True, timeout=180)
        original = compile_units(root / 'original', sources, llvm, recipe)
        headers = {n for row in original.values() for n in row['inputs'] if n.startswith('tool/')}
        if len(original) != 23 or len(headers) != 400 or any('tool/' + p not in headers for p in [OMIT, FORWARD, *BLANK]):
            raise ValueError('Different helper inputs')
        pins = {k: build.digest(llvm / k[5:]) for k in sorted(headers)}
        # Change only this disposable extraction. The declaration is sufficient for pointer parameters.
        (llvm / OMIT).unlink()
        (llvm / FORWARD).write_bytes(b'struct IXMLDOMNode;\n')
        for path in BLANK:
            (llvm / path).write_bytes(b'')
        compare(original, compile_units(root / 'control', sources, llvm, recipe))
    report = build.encode(dict(headers=pins, units=original, omitted=OMIT, blank=BLANK, forward=FORWARD,
                               distributionApproved=False, windowsExecuted=False))
    if sha256(report).hexdigest() != REPORT:
        raise ValueError('Different helper report')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', type=Path)
    parser.add_argument('archive', type=Path)
    sys.stdout.buffer.write(review(**vars(parser.parse_args())))
