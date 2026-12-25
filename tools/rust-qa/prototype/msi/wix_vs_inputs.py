"""Compare Visual Studio defaults with the e2845a6c WiX tool inputs before compilation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

# Same canonical map pins as wix_sdk_offline.verify_build. Keep this reader standalone.
NATIVE = 'd0f9e9859e094f8d4ebf3d192efa30f62a93772ebf3fefe7ab62b203b3b24329'
MANAGED = '952339d459d8764fbb40521dde790e54a084ce35cab01a25c763e05a30144ee0'
MSBUILD = {
    'Microsoft.Build.Framework.dll': '0f5ed51e26c055ccc15e5430e794eb5d80bfd872a7c8e25f1cd3c3376aa8bfc3',
    'Microsoft.Build.Utilities.Core.dll': '62f5c5956d66e341d6ea5fba4abb60759e09496bf22fb965aafa9d98dc8e4630',
}
ARCHES = ('x86', 'x64', 'arm64')
VERSIONS = ('VSCMD_ARG_HOST_ARCH', 'VSCMD_ARG_TGT_ARCH', 'VCTOOLSVERSION', 'WINDOWSSDKVERSION', 'UCRTVERSION')
KEYS = (*VERSIONS, 'VCTOOLSINSTALLDIR', 'WINDOWSSDKDIR')


def canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def compare(native, references):
    for name, expected in MSBUILD.items():
        if references.get(name) != expected:
            raise ValueError('Different Visual Studio reference ' + name)
    if canonical(native) != NATIVE:
        raise ValueError('Different VC or Windows SDK tools or versions')
    return dict(nativeSha256=NATIVE, msbuildSha256=MSBUILD, sdkBuilt=False, entitlementVerified=False)


def receipt(path):
    data = json.loads(path.read_bytes())
    if canonical(data['managed']) != MANAGED:
        raise ValueError('Different historical managed inputs or outputs')
    native = {a: dict(tools=v['tools'], versions=v['versions']) for a, v in data['native'].items()}
    return compare(native, data['managed']['references']['net472'])


def defaults(vs, arch):
    # Match the original fresh prompt per target. Request only the seven relevant settings.
    with tempfile.TemporaryDirectory() as folder:
        batch = Path(folder) / 'developer.cmd'
        batch.write_text('@echo off\ncall "%VSROOT%\\Common7\\Tools\\VsDevCmd.bat" -no_logo -host_arch=x64 '
                         f'-arch={arch} >nul\nif errorlevel 1 exit /b 1\n' +
                         ''.join(f'set {key}\n' for key in KEYS), encoding='ascii')
        result = subprocess.run([os.environ['COMSPEC'], '/d', '/c', batch.name], cwd=folder,
                                env={**os.environ, 'VSROOT': str(vs)}, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, check=True, encoding='mbcs', timeout=120)
    values = {}
    for line in result.stdout.splitlines():
        key, _, value = line.partition('=')
        if key.upper() in KEYS:
            values[key.upper()] = value
    return values


def tool_map(vs, arch, env):
    versions = {key: env[key].strip('\\/') for key in VERSIONS}
    if versions['VSCMD_ARG_HOST_ARCH'] != 'x64' or versions['VSCMD_ARG_TGT_ARCH'] != arch:
        raise ValueError('Different compiler architecture for ' + arch)
    vc = Path(env['VCTOOLSINSTALLDIR'])
    sdk = Path(env['WINDOWSSDKDIR'])
    if not vc.is_absolute() or not vc.resolve().is_relative_to(vs) or not sdk.is_absolute():
        raise ValueError('Check selected tool directories for ' + arch)
    compiler = vc / 'bin/Hostx64' / arch
    resources = sdk / 'bin' / versions['WINDOWSSDKVERSION'] / 'x64'
    tools = {name: digest(compiler / (name + '.exe')) for name in ('cl', 'lib', 'link')}
    tools.update({name: digest(resources / (name + '.exe')) for name in ('mc', 'rc')})
    return dict(tools=tools, versions=versions)


def installed(path):
    if sys.platform != 'win32' or os.environ.get('PROCESSOR_ARCHITECTURE') != 'AMD64' or sys.maxsize <= 2**32:
        raise ValueError('Use a disconnected Windows x64 guest')
    vs = path.resolve(strict=True)
    references = {name: digest(vs / 'MSBuild/Current/Bin' / name) for name in MSBUILD}
    native = {arch: tool_map(vs, arch, defaults(vs, arch)) for arch in ARCHES}
    return compare(native, references)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('receipt', 'installed'))
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    report = receipt(args.path) if args.mode == 'receipt' else installed(args.path)
    sys.stdout.buffer.write((json.dumps(report, indent=2, sort_keys=True) + '\n').encode())
