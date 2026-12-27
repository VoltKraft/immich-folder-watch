"""Check the e2845a6c reduced WiX inputs offline. Optionally build on a disconnected Windows VM."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

PROVIDER = '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40'
BUILDER = 'f0acce160436539217e93cb9df3a644744abf52d68b413b7bb5fd9927c072e3d'
# Sorted compact JSON maps from both product records. No private receipt is needed by the reader.
STAGED = 'efd1e82c244dae68e2a96aacbe71bf5d00d445e5b9ac5ba9962d3788d8225d6d'
SUPPLIED = 'cfcabc40e4a64d46b017b6fdf94d24682748444861ec15e7a43fdbb284367982'
NATIVE = 'd0f9e9859e094f8d4ebf3d192efa30f62a93772ebf3fefe7ab62b203b3b24329'
MANAGED = '952339d459d8764fbb40521dde790e54a084ce35cab01a25c763e05a30144ee0'
PACKER = '634860396d6941beb5b007ff0e467e3817b4582dd8e7a15ab089fa6aec66375c'
PATCH = '353a642c55b8bbf983b33af3b5bf3523f87ab98706a456df0aa60cd7c391dd17'
ASSEMBLIES = '34b7a3a2f040cc9594b2ecf578f33f9c9d0e58a33aa70b8cc5ad3e99405d97ca'
BINDINGS = 'e4ee26536a2959e5a6a03940b40615ded83e99c6228ddbd7e13e54d3370698c9'
LAYOUT = 'b08362b8c2a73ba41a4bc1ad205b64e3e9c183811f0f29b2db9438c43b3968c0'
CROSS_REFERENCES = 'a4184b53e3b383654108f77c46a745ea8084e43bbfb0b91cde5b1b9df8ccdfe7'
FRAMEWORK = {
    'Microsoft.Build.Framework.dll': 'ea89e5ec25f930372f0b15ebe1ca81defae70fe4759e930b9af1ea910bf3c8d9',
    'Microsoft.Build.Utilities.Core.dll': '81ac522dc0cdff77fbc85c080b9333ef7a9af710f4900ebaaf6ebc5cc6a75a28',
}
REDIRECTS = {
    'System.Buffers': '4.0.5.0',
    'System.Collections.Immutable': '9.0.0.0',
    'System.Memory': '4.0.5.0',
    'System.Runtime.CompilerServices.Unsafe': '6.0.3.0',
    'System.Text.Encodings.Web': '10.0.0.12',
    'System.Text.Json': '10.0.0.12',
    'System.Threading.Tasks.Extensions': '4.2.4.0',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    require(path.is_file() and not path.is_symlink(), 'Expected regular file ' + path.name)
    return sha256(path.read_bytes()).hexdigest()


def packages(sdk):
    for name, expected in sdk.framework.PACKAGES.items():
        package, *version = name.rsplit('.', 3)
        url = f'https://api.nuget.org/v3-flatcontainer/{package}/{".".join(version)}/{name}.nupkg'
        yield url, name + '.nupkg', expected


class Inputs:
    """Satisfy only the historical builder's six package and two byte-range reads from local files."""

    def __init__(self, sdk, folder):
        self.cache = {}
        self.reads = set()
        self.hashes = {'wix.tar.gz': sdk.WIX_SOURCE}
        for url, filename, expected in packages(sdk):
            self.hashes[filename] = expected
            self.cache[url, None] = folder / filename, None
        for version, (start, _, _, end, size, expected, _) in sdk.SDK_TEXTS.items():
            filename = version + '.range'
            self.hashes[filename] = expected
            url = f'https://builds.dotnet.microsoft.com/dotnet/Sdk/{version}/dotnet-sdk-{version}-win-x64.zip'
            self.cache[url, f'bytes={start}-{end}'] = folder / filename, f'bytes {start}-{end}/{size}'
        require(folder.is_dir() and not folder.is_symlink() and
                {p.name for p in folder.iterdir()} == self.hashes.keys(), 'Expected exactly nine SDK inputs')
        for name, expected in self.hashes.items():
            require(digest(folder / name) == expected, 'Different SDK input ' + name)

    def open(self, request, *, timeout):
        key = (request, None) if isinstance(request, str) else (request.full_url, request.get_header('Range'))
        require(key in self.cache, 'Unrecognized offline SDK request')
        path, span = self.cache[key]
        # The unmodified builder authenticates these bytes again immediately after each read.
        response = BytesIO(path.read_bytes())
        if span:
            response.status = 206
            response.headers = {'Content-Range': span}
        self.reads.add(key)
        return response


def support(sdk, folder, dotnet, files):
    """Hash the two selected net461 DLLs and 30 .NET SDK support DLLs without loading them."""
    framework = {}
    for _, filename, expected in packages(sdk):
        if filename.startswith(('system.io.filesystem.accesscontrol.', 'system.text.encoding.codepages.')):
            with ZipFile(sdk.original(folder / filename, expected)) as package:
                member, = [n for n in package.namelist() if n.startswith('lib/net461/') and n.endswith('.dll')]
                framework[Path(member).name] = sdk.sha(package.read(member))
    for name in [*sdk.framework.LOCAL, 'System.Collections.Immutable', 'System.Reflection.Metadata',
                 'System.IO.Pipelines']:
        dll = name + '.dll'
        framework[dll] = digest(dotnet / 'sdk/10.0.401/Sdks/Microsoft.NET.Sdk/tools/net472' / dll)
    require(len(framework) == 21, 'Different CLI support set')
    for arch in sdk.ARCHES:
        files.update({f'tools/net472/{arch}/{k}': v for k, v in framework.items()})
    components = 'Common Configuration Credentials Frameworks Packaging Packaging.Core Protocol Versioning'
    six = ['NuGet.' + n for n in components.split()]
    six.extend(['Newtonsoft.Json', 'System.Security.Cryptography.Pkcs', 'System.Security.Cryptography.ProtectedData'])
    for name in six:
        dll = name + '.dll'
        files['tools/net6.0/' + dll] = digest(dotnet / 'sdk/6.0.428' / dll)


def metadata(sdk, root, files):
    """Recreate historical metadata from target names and recorded redirects, without fabricating DLLs."""
    legacy = {'System.Collections.Immutable', 'System.Runtime.CompilerServices.Unsafe'}
    tokens = {n: dict(token='b03f5f7f11d50a3a' if n in legacy else 'cc7b13ffcd2ddd51') for n in REDIRECTS}
    config = root / 'preview.config'
    sdk.put(config, (root / 'wix.exe.config').read_bytes())
    sdk.apply_bindings(config, tokens, REDIRECTS)
    raw = config.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    for arch in sdk.ARCHES:
        files[f'tools/net472/{arch}/wix.exe.config'] = sdk.sha(raw)
    options = dict(tfm='net6.0', rollForward='Major', framework=dict(name='Microsoft.NETCore.App', version='6.0.0'))
    files['tools/net6.0/wix.runtimeconfig.json'] = sdk.sha(json.dumps(dict(runtimeOptions=options)).encode())

    class RuntimeNames:
        @staticmethod
        def glob(pattern):
            require(pattern == '*.dll', 'Review changed dependency selection')
            support = [Path(p) for p in files if p.startswith('tools/net6.0/') and p.endswith('.dll')]
            outputs = [Path(p + '.dll') for p in (*sdk.front.PROJECTS, sdk.TASKS, sdk.DTF)]
            return support + outputs

    files['tools/net6.0/wix.deps.json'] = sdk.sha(sdk.deps(RuntimeNames(), binder=True))


def inspect(sdk, root, folder, dotnet):
    layout = root / 'layout'
    source = folder / 'wix.tar.gz'
    sdk.stage(source, root, layout, binder=True)
    sdk.notices(folder, layout)
    files = {p.relative_to(layout).as_posix(): digest(p) for p in layout.rglob('*') if p.is_file()}
    require(len(files) == 34 and sdk.binding.canonical(files) == STAGED, 'Different staged texts or notices')
    units = {}
    for module, names in ((sdk.native, ('dutil', 'wixnative')), (sdk.burn, ('engine', 'stub'))):
        selected = module.sources(source)
        units.update({name: len(module.inputs(selected, name)) for name in names})
    support(sdk, folder, dotnet, files)
    metadata(sdk, root, files)
    require(len(files) == 113 and sdk.binding.canonical(files) == SUPPLIED, 'Different SDK inputs or metadata')
    return dict(files=files, nativeUnits=units, stagedSha256=STAGED, suppliedSha256=SUPPLIED)


def default_manifest(dotnet):
    """Use the Windows compiler's embedded XML as data. Its Linux counterpart has LF line endings."""
    library = dotnet / 'sdk/10.0.401/Roslyn/bincore/Microsoft.CodeAnalysis.dll'
    raw = library.read_bytes()
    require(sha256(raw).hexdigest() == '03b3ab9d73d477d259fbc0ae167dd8caf4775c3c8688f1fdc5e0d3603255c3f4',
            'Different Windows Roslyn library')
    marker = raw.index(b'requestedExecutionLevel')
    xml = raw[raw.rindex(b'\xef\xbb\xbf<?xml', 0, marker):raw.index(b'</assembly>', marker) + len(b'</assembly>')]
    require(sha256(xml).hexdigest() == '539dc26a14b6277e87348594ab7d6e932d16aabb18612d77f29fe421a9f1d46a',
            'Different Windows default manifest')
    return xml


def compare_managed(canonical, report, files):
    require(canonical(report['assemblies']) == ASSEMBLIES and canonical(report['bindings']) == BINDINGS,
            'Different managed outputs or assembly bindings')
    require(canonical(report['references']) == CROSS_REFERENCES, 'Different cross-build reference files')
    require(len(files) == 161 and canonical(files) == LAYOUT, 'Different managed SDK layout')


def cross_build(sdk, root, folder, dotnet, linux, framework):
    """Compile the original 26 outputs, with two different MSBuild reference DLLs. Never run WiX."""
    for name, expected in FRAMEWORK.items():
        require(digest(framework / name) == expected, 'Different framework reference ' + name)
    sdk.put(root / 'default.manifest', default_manifest(dotnet))
    layout = root / 'layout'
    managed = sdk.compile_managed(root, folder, linux.resolve(), dotnet.resolve(), framework.resolve(),
                                  layout, binder=True)
    files = {p.relative_to(layout).as_posix(): digest(p) for p in layout.rglob('*') if p.is_file()}
    compare_managed(sdk.binding.canonical, managed, files)
    return dict(managed=managed, layout=files, layoutSha256=LAYOUT, patchSha256=PATCH)


def verify_build(checks, record):
    files = checks.verify(record, True)
    canonical = checks.sdk.binding.canonical
    tools = {a: dict(tools=v['tools'], versions=v['versions']) for a, v in record['native'].items()}
    require(canonical(tools) == NATIVE, 'Different VC or Windows SDK tools')
    require(canonical(record['managed']) == MANAGED and record['package']['nugetSha256'] == PACKER,
            'Different managed compiler, references or packer')
    return files


def compile_private(checks, inputs, root, source, dotnet, vs, output):
    from offline_msi_private import check_guest
    check_guest()
    output.mkdir(mode=0o700)
    inputs.reads.clear()
    archive = root / 'private.nupkg'
    sdk = checks.sdk
    record = sdk.build(source, dotnet.resolve(), vs.resolve(), binder=True, save_private=archive)
    require(inputs.reads == inputs.cache.keys(), 'Incomplete offline input replay')
    verify_build(checks, record)
    require(digest(archive) == checks.candidate.PRIVATE_SDK, 'Unexpected SDK package')
    # The local record contains this run's raw pack hashes, even when normalized packages match.
    text = json.dumps(record, indent=2, sort_keys=True) + '\n'
    sdk.put(output / 'sdk.json', text.replace('\n', '\r\n').encode())
    sdk.put(output / archive.name, archive.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('pack', 'inputs', 'dotnet'):
        parser.add_argument(name, type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--managed', type=Path, nargs=2, metavar=('LINUX_DOTNET', 'FRAMEWORK_17_3_2'))
    mode.add_argument('--build', type=Path, nargs=2, metavar=('VS', 'NEW_OUTPUT'))
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, 'Use python -IB')
    here = Path(__file__).resolve().parent
    require(digest(here / 'recipient_msi.py') == PROVIDER, 'Different checkout provider')
    sys.path.insert(0, str(here))
    import recipient_msi as provider
    sys.path.pop(0)
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        project = root / 'project'
        env = provider.restore(args.pack, project)
        base = project / provider.BASE
        require(digest(base / 'wix_sdk_build.py') == BUILDER, 'Different builder')
        if args.managed:
            patch = here / 'wix_sdk_linux.patch'
            require(sys.platform == 'linux' and digest(patch) == PATCH, 'Expected Linux and the reviewed patch')
            subprocess.run(['git', 'apply', '--index', patch], cwd=project, env=env, check=True)
        sys.path.insert(0, str(base))
        import private_receipts as checks
        sdk = checks.sdk
        require(Path(sdk.__file__) == base / 'wix_sdk_build.py' and checks.candidate.ROOT == project,
                'Use only the restored checkout')
        if args.build:
            from offline_msi_private import check_guest
            check_guest()
        folder = args.inputs.absolute()
        inputs = Inputs(sdk, folder)
        sdk.urlopen = inputs.open
        report = inspect(sdk, root, folder, args.dotnet)
        if args.managed:
            report.update(cross_build(sdk, root, folder, args.dotnet, *args.managed))
        if args.build:
            compile_private(checks, inputs, root, folder / 'wix.tar.gz', args.dotnet, *args.build)
        report.update(inputs=inputs.hashes, revision=provider.REVISION, sdkBuilt=bool(args.build),
                      productMsiBuilt=False, distributionApproved=False)
        sys.stdout.buffer.write((json.dumps(report, indent=2, sort_keys=True) + "\n").encode())


if __name__ == '__main__':
    main()
