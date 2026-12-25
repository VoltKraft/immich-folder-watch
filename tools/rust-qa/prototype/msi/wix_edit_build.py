"""Build the private WiX trial from editable inputs and two local toolchains. No restore or install."""
# SPDX-License-Identifier: AGPL-3.0-only
# See build.LICENSE for the recipe and LICENSE.TXT for the WiX sources.
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_sources(root, edits):
    expected = {}
    for row in (root / 'SHA256SUMS').read_text().splitlines():
        value, name = row.split('  ', 1)
        expected[name] = value
    actual = {}
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('Unexpected source link')
        if path.is_dir() or path == root / 'SHA256SUMS':
            continue
        if not path.is_file():
            raise ValueError('Unexpected source entry')
        actual[path.relative_to(root).as_posix()] = digest(path)
    if expected.keys() != actual.keys():
        raise ValueError('Missing or extra source files')
    changes = {key: value for key, value in actual.items() if value != expected[key]}
    if set(changes) != set(edits) or any(not k.endswith(('.cs', '.cpp', '.h')) for k in changes):
        raise ValueError('List the exact edited source paths')
    return changes


def build_native(work, llvm, recipe, out):
    compiler = llvm / 'bin/x86_64-w64-mingw32-clang++'

    def compile_one(unit):
        obj = unit[:-4] + '.o'
        defines = ['-DUNICODE', '-D_UNICODE'] if unit.startswith('wixnative/') else ['-D_MBCS']
        subprocess.run([compiler, *recipe['flags'], *recipe['guard'], *defines, '-c', unit, '-o', obj],
                       cwd=work, timeout=120, check=True)
        return obj

    with ThreadPoolExecutor(max_workers=3) as pool:
        objects = list(pool.map(compile_one, recipe['units']))
    subprocess.run([compiler, '-static', *recipe['guard'], '-municode',
                    '-Wl,--no-insert-timestamp,--build-id=none,--gc-sections',
                    '-o', out / 'wixnative.exe', *objects, *('-l' + name for name in recipe['libraries'])],
                   cwd=work, timeout=120, check=True)


def build_managed(work, dotnet, recipe, out):
    compiler = dotnet / 'sdk/10.0.401/Roslyn/bincore/csc.dll'
    refs = sorted((dotnet / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
    rows = ''.join(f'{digest(p)}  {p.name}\n' for p in refs).encode()
    if digest(compiler) != recipe['compiler'] or sha256(rows).hexdigest() != recipe['references']:
        raise ValueError('Unexpected SDK compiler or references')
    for project in recipe['projects']:
        name = Path(project).name
        sources = sorted(p.relative_to(work).as_posix() for p in (work / project).rglob('*.cs'))
        if name in ('WixToolset.Core', 'WixToolset.Core.Burn'):
            sources.append('SomeVerInfo.cs')
        kind = 'exe' if name == 'wix' else 'library'
        dest = out / (name + '.dll')
        args = ['-nostdlib+', '-deterministic+', '-optimize+', '-platform:anycpu', '-target:' + kind,
                '-define:NETCOREAPP,NET,NET10_0,NET6_0_OR_GREATER', '-out:' + str(dest),
                *('-reference:' + str(p) for p in refs), *sources, 'Attributes.cs']
        (work / 'build.rsp').write_bytes(''.join(f'"{arg}"\n' for arg in args).encode())
        subprocess.run([dotnet / 'dotnet', compiler, '-nologo', '-noconfig', '@build.rsp'],
                       cwd=work, stdout=sys.stderr, timeout=120, check=True)
        refs.append(dest)
    runtime = dict(tfm='net10.0', framework=dict(name='Microsoft.NETCore.App', version='10.0.12'), rollForward='Disable')
    (out / 'wix.runtimeconfig.json').write_bytes(encode(dict(runtimeOptions=runtime)))


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2) + '\n').encode()


def build(root, llvm, dotnet, output, edit):
    changes = check_sources(root, edit)
    recipe = json.loads((root / 'recipe.json').read_bytes())
    output = output.absolute()
    if output.resolve().is_relative_to(root):
        raise ValueError('Keep output outside the source tree')
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        out = stage / 'cli'
        out.mkdir()
        build_native(shutil.copytree(root / 'native', stage / 'native'), llvm.resolve(), recipe, out)
        build_managed(shutil.copytree(root / 'managed', stage / 'managed'), dotnet.resolve(), recipe, out)
        files = {p.name: digest(p) for p in out.iterdir()}
        key = sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        if not changes and key != recipe['original']:
            raise ValueError('Original compiler did not reproduce')
        shutil.copytree(out, output)
    return dict(editedSources=changes, cliFiles=files, compilerSha256=key)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('llvm', 'dotnet', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--edit', action='append', default=[], help='Relative name of an intentionally edited input')
    sys.stdout.buffer.write(encode(build(Path(__file__).resolve().parent, **vars(parser.parse_args()))))
