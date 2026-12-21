"""Compare a single WiX DUtil object in a private Windows VM. No link or install."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_header_trial as trial
import wix_native_probe as native
import wix_vs_inputs as vs_inputs

FLAGS = ('/nologo /c /MP2 /O1 /MT /Gy /Gw /Oi /Brepro /guard:cf /Zc:threadSafeInit- '
         '/DWIN32 /D_WINDOWS /DNDEBUG /D_WIN32_MSI=500 /D_WIN32_WINNT=0x0600 '
         '/D_CRT_STDIO_LEGACY_WIDE_SPECIFIERS /D_WINSOCK_DEPRECATED_NO_WARNINGS /D_MBCS /Iinc').split()


def sources(archive):
    raw = trial.checked(archive, trial.ZIP_PINS['texts-originals.zip'])
    with ZipFile(BytesIO(raw)) as z:
        prefix = trial.LOCALE.removesuffix('locutil.cpp')
        files = {'dutil/' + p.removeprefix(prefix): z.read(p) for p in z.namelist() if p.startswith(prefix)}
    if 'locutil.cpp' not in native.inputs(files, 'dutil'):
        raise ValueError('Unexpected DUtil project')
    return {k.removeprefix('dutil/'): v for k, v in files.items() if k.endswith('.h') or k == 'dutil/locutil.cpp'}


def compare(files, compile_one):
    original = files['locutil.cpp']
    edited, _ = trial.edit(original, trial.RANGES[trial.LOCALE])
    with TemporaryDirectory() as temp:
        root = Path(temp)
        for name, raw in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        source = root / 'locutil.cpp'
        obj = root / 'locutil.obj'
        hashes = []
        for content in (original, edited):
            source.write_bytes(content)
            if obj.exists():
                raise ValueError('Previous object remains')
            compile_one(root)
            if not obj.is_file() or obj.is_symlink() or not obj.stat().st_size:
                raise ValueError('Missing object')
            hashes.append(trial.digest(obj.read_bytes()))
            obj.rename(root / str(len(hashes)))
        if hashes[0] != hashes[1]:
            raise ValueError('Different native objects')
    return dict(original=trial.digest(original), edited=trial.digest(edited), objectSha256=hashes[0],
                sdkBuilt=False, productMsiBuilt=False, distributionApproved=False)


def build(archive, vs):
    if sys.platform != 'win32':
        raise ValueError('Use the offline Windows x64 VM')
    from offline_msi_private import check_guest
    check_guest()
    vs = vs.resolve(strict=True)
    vs_inputs.installed(vs)
    # Start from a clean shell. Keep all developer settings inside the child process.
    env = dict(os.environ, VSROOT=str(vs))
    for key in ('CL', '_CL_', 'LINK', '_LINK_'):
        env.pop(key, None)
    compiler = native.tools(vs_inputs.defaults(vs, 'x64'), 'x64')['cl']
    env['IFW_COMPILER'] = str(compiler)

    def compile_one(root):
        command = root / 'compile.cmd'
        command.write_text('@echo off\ncall "%VSROOT%\\Common7\\Tools\\VsDevCmd.bat" '
                           '-no_logo -host_arch=x64 -arch=x64 >nul\nif errorlevel 1 exit /b 1\n'
                           '"%IFW_COMPILER%" ' + ' '.join(FLAGS) + ' locutil.cpp\nexit /b %errorlevel%\n',
                           encoding='ascii')
        subprocess.run([env['COMSPEC'], '/d', '/c', command.name], cwd=root, check=True, timeout=180,
                       env=dict(env, TMP=str(root), TEMP=str(root)), stdout=sys.stderr, stderr=sys.stderr)

    return compare(sources(archive), compile_one)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('vs', type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.archive, args.vs), sort_keys=True, indent=2))
