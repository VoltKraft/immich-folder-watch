"""Build a disposable private SDK from WiX sources. Never run or publish the SDK."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen
import xml.etree.ElementTree as ET
from zipfile import ZipFile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import wix_burn as burn
    import wix_framework_probe as framework
    import wix_native_probe as native
    import wix_source_probe as front
    from wix_license import WIX_SOURCE, WIX_REVISION, copied_inputs, original, require, sha
finally:
    sys.path[:] = search

DTF = 'dtf/WixToolset.Dtf.WindowsInstaller'
TASKS = 'wix/WixToolset.BuildTasks'
BASE = 'internal/WixInternal.BaseBuildTasks.Sources'
SDK = 'wix/WixToolset.Sdk'
ID = 'Ifw.Private.WixSdk'
VERSION = '6.0.2-ifw-test'
ARCHES = ('x86', 'x64', 'arm64')
WINDOWS_CSC_SHA = '89c788f615634094cc441593d167d9fba9a9f049a5d1ddea87d4fde222d6f42c'


def stage(source, root, layout):
    front.stage(source, root)
    prefix = f'wix-{WIX_REVISION}/'
    with tarfile.open(fileobj=original(source, WIX_SOURCE), mode='r:gz') as tree:
        def read(name):
            return tree.extractfile(prefix + name).read()

        for member in tree.getmembers():
            if not member.isfile() or not member.name.startswith(prefix + 'src/'):
                continue
            path = Path(member.name.removeprefix(prefix + 'src/'))
            if path.suffix == '.cs' and any(path.is_relative_to(project) for project in (DTF, TASKS, BASE)):
                put(root / path, tree.extractfile(member).read())
            elif path.suffix in ('.targets', '.props') and path.is_relative_to(SDK):
                data = tree.extractfile(member).read()
                if path.name == 'wix.props':
                    data = expand(data)
                relative = path.relative_to(SDK)
                if relative.parts[0] == 'build':
                    relative = Path('build') / (ID + '.targets')
                put(layout / relative, data)
        for name in ('LICENSE.TXT', 'OSMFEULA.txt', f'src/{SDK}/WixToolset.Sdk.nuspec', f'src/{SDK}/README.md'):
            filename = Path(name).name + ('.txt' if name.endswith('.nuspec') else '')
            put(layout / 'upstream' / filename, read(name))
        put(root / 'Errors.resources', read(f'src/{DTF}/Errors.resources'))
        put(root / 'wix.exe.manifest', read('src/wix/wix/wix.exe.manifest'))
        put(root / 'wix.exe.config', read('src/wix/wix/app.config'))
        for target in ('net6.0', 'net472'):
            tools = layout / 'tools' / target
            for arch in ARCHES:
                folder = tools if target == 'net6.0' else tools / arch
                assets = copied_inputs(arch)
                if arch == 'x86':
                    assets['mergemod.dll'] = 'src/wix/wixnative/Win32/mergemod.dll'
                for name, member in assets.items():
                    if target == 'net6.0' and name != 'mergemod.dll' and arch != 'x86':
                        continue
                    dest = folder / name
                    if target == 'net6.0' and name == 'mergemod.dll':
                        dest = folder / 'runtimes' / ('win-' + arch) / 'native' / name
                    put(dest, read(member))


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)


def expand(data):
    for part, value in zip(('Major', 'Minor', 'Patch', 'MajorMinor', ''), ('6', '0', '2', '6.0', '6.0.2')):
        key = f'$$WixToolset{part}Version$$'.encode()
        require(data.count(key) == 1, 'Unexpected SDK version placeholders')
        data = data.replace(key, value.encode())
    ET.fromstring(data)
    return data


def compile_managed(root, downloads, dotnet, sdk6, build472, layout):
    sdk = dotnet / 'sdk/10.0.401'
    compiler = sdk / 'Roslyn/bincore/csc.dll'
    compiler_sha = WINDOWS_CSC_SHA if sys.platform == 'win32' else front.CSC_SHA
    support_sha = framework.WINDOWS_LOCAL_SHA if sys.platform == 'win32' else framework.LOCAL_SHA
    require(sha(compiler.read_bytes()) == compiler_sha, 'Unexpected Roslyn compiler')
    fx = framework.references(root, downloads, sdk)
    std = [root / 'standard/netstandard.dll']
    six = sorted((sdk6 / 'packs/Microsoft.NETCore.App.Ref/6.0.36/ref/net6.0').glob('*.dll'))
    require(len(six) > 100, 'Missing .NET 6 reference pack')
    core = sdk6 / 'sdk/6.0.428'
    libraries = [core / f'NuGet.{name}.dll' for name in
                 'Common Configuration Credentials Frameworks Packaging Packaging.Core Protocol Versioning'.split()]
    libraries.append(core / 'Newtonsoft.Json.dll')
    six.extend(libraries)
    (root / 'SomeVerInfo.cs').write_text(front.VERSION)
    results, references = {}, {}
    for target, marker, defines in [('standard', '.NETStandard,Version=v2.0', 'NETSTANDARD,NETSTANDARD2_0'),
                                    ('net6.0', '.NETCoreApp,Version=v6.0', 'NETCOREAPP,NET6_0,NET'),
                                    ('net472', '.NETFramework,Version=v4.7.2', 'NETFRAMEWORK,NET472')]:
        (root / f'{target}.cs').write_text(
            f'[assembly: System.Runtime.Versioning.TargetFramework("{marker}")]\n'
            '[assembly: System.Reflection.AssemblyVersion("6.0.2.0")]\n'
            f'[assembly: System.Reflection.AssemblyInformationalVersion("{VERSION}")]')
        refs = {'standard': std, 'net472': fx, 'net6.0': six}[target].copy()
        projects = ('api/wix/WixToolset.Data', 'wix/WixToolset.Core.Native', 'dtf/WixToolset.Dtf.Resources', DTF)
        if target != 'standard':
            projects = (*[p for p in front.PROJECTS if p not in projects[1:]], TASKS)
            refs.extend(root / 'standard' / (Path(p).name + '.dll') for p in
                        ('wix/WixToolset.Core.Native', 'dtf/WixToolset.Dtf.Resources', DTF))
        folder = root / target
        folder.mkdir(exist_ok=True)
        for project in projects:
            name = Path(project).name
            files = sorted(p.relative_to(root) for p in (root / project).rglob('*.cs'))
            require(files, 'Missing C# sources for ' + project)
            extra = []
            if project == TASKS:
                files.extend(sorted(p.relative_to(root) for p in (root / BASE).rglob('*.cs')))
                build = build472 if target == 'net472' else core
                refs.extend(build / f'Microsoft.Build.{lib}.dll' for lib in ('Framework', 'Utilities.Core'))
            elif project == DTF:
                extra.append('-resource:Errors.resources,WixToolset.Dtf.WindowsInstaller.Errors.resources')
            elif name in ('WixToolset.Core', 'WixToolset.Core.Burn'):
                files.append(Path('SomeVerInfo.cs'))
            kind = 'exe' if name == 'wix' else 'library'
            arch_specific = name == 'wix' and target == 'net472'
            for arch in ARCHES if arch_specific else ('anycpu',):
                output = folder / (name + '.dll')
                if arch_specific:
                    output = folder / arch / 'wix.exe'
                    output.parent.mkdir()
                    extra = ['-win32manifest:wix.exe.manifest']
                # Some source lists exceed Windows' command line length limit.
                args = ['-nostdlib+', '-deterministic+', '-optimize+', '-platform:' + arch, '-target:' + kind,
                        '-out:' + str(output), '-define:' + defines, *extra, *('-reference:' + str(p) for p in refs),
                        *files, target + '.cs']
                (root / 'build.rsp').write_text(''.join(f'"{arg}"\n' for arg in args), encoding='utf-8')
                subprocess.run([dotnet / ('dotnet.exe' if os.name == 'nt' else 'dotnet'), compiler,
                                '-nologo', '-noconfig', '@build.rsp'], cwd=root, check=True,
                               stdout=sys.stderr, timeout=120)
                image = output.read_bytes()
                require(marker.encode() in image and b'BSJB' in image, 'Missing CLR marker')
                if arch_specific:
                    pe, = struct.unpack_from('<I', image, 60)
                    require(struct.unpack_from('<H', image, pe + 4)[0] == native.MACHINES[arch]
                            and (root / 'wix.exe.manifest').read_bytes() in image, 'Different managed CLI target')
                results[output.relative_to(root).as_posix()] = dict(sha256=sha(image), files=len(files))
                if kind == 'library':
                    refs.append(output)
        references[target] = {p.name: sha(p.read_bytes()) for p in refs if not p.is_relative_to(root)}
    common = [root / 'standard' / (Path(p).name + '.dll') for p in
              ('wix/WixToolset.Core.Native', 'dtf/WixToolset.Dtf.Resources')]
    dtf = root / 'standard/WixToolset.Dtf.WindowsInstaller.dll'
    for target in ('net6.0', 'net472'):
        tools = layout / 'tools' / target
        tasks = root / target / 'WixToolset.BuildTasks.dll'
        for path in (tasks, dtf):
            put(tools / path.name, path.read_bytes())
        cli = [p for p in (root / target).glob('*.dll') if p != tasks] + common
        if target == 'net6.0':
            for path in cli + libraries:
                put(tools / path.name, path.read_bytes())
            options = dict(tfm=target, rollForward='Major', framework=dict(name='Microsoft.NETCore.App', version='6.0.0'))
            put(tools / 'wix.deps.json', deps(tools))
            put(tools / 'wix.runtimeconfig.json', json.dumps(dict(runtimeOptions=options)).encode())
        else:
            for arch in ARCHES:
                for path in cli + [p for p in fx if p.parent == root] + [root / 'wix.exe.config', root / target / arch / 'wix.exe']:
                    put(tools / arch / path.name, path.read_bytes())
    return dict(assemblies=results, references=references, compilerSha256=compiler_sha,
                supportSha256=support_sha, packages=framework.PACKAGES)


def deps(tools):
    runtime = '.NETCoreApp,Version=v6.0'
    key = f'wix/{VERSION}'
    files = {path.name: {} for path in tools.glob('*.dll') if path.name != 'WixToolset.BuildTasks.dll'}
    targets = {f'runtimes/win-{arch}/native/{filename}': dict(rid='win-' + arch, assetType='native')
               for arch in ARCHES for filename in ('wixnative.exe', 'mergemod.dll')}
    metadata = dict(runtimeTarget=dict(name=runtime, signature=''), compilationOptions={},
                    targets={runtime: {key: dict(runtime=files, runtimeTargets=targets)}},
                    libraries={key: dict(type='project', serviceable=False, sha512='')})
    return json.dumps(metadata, sort_keys=True).encode()


def compile_native(root, source, vs, layout):
    selected = native.sources(source)
    result = {}
    for arch in ARCHES:
        folder = root / ('native-' + arch)
        folder.mkdir()
        # A fresh environment per target keeps the three sets of LIB and INCLUDE paths separate.
        cmd = folder / 'developer.cmd'
        cmd.write_text('@echo off\ncall "%VSROOT%\\Common7\\Tools\\VsDevCmd.bat" -no_logo -host_arch=x64 '
                       f'-arch={arch} >nul\nif errorlevel 1 exit /b 1\nset\n', encoding='ascii')
        environ = subprocess.run([os.environ['COMSPEC'], '/d', '/c', cmd.name], cwd=folder, check=True,
                                 env={**os.environ, 'VSROOT': str(vs)}, stdout=subprocess.PIPE,
                                 encoding='mbcs', errors='replace', timeout=120).stdout.splitlines()
        env = native.compiler_environment(dict(s.split('=', 1) for s in environ if '=' in s and not s.startswith('=')))
        paths = native.tools(env, arch)
        print('Building DUtil and wixnative for ' + arch, file=sys.stderr)
        helper = native.build(selected, arch, paths, env, folder)
        image = (folder / 'wixnative/wixnative.exe').read_bytes()
        put(layout / 'tools/net472' / arch / 'wixnative.exe', image)
        put(layout / 'tools/net6.0/runtimes' / ('win-' + arch) / 'native/wixnative.exe', image)
        print('Building Burn for ' + arch, file=sys.stderr)
        stub = burn.build(source, arch, paths, env, folder).read_bytes()
        for tools in [layout / 'tools/net6.0', *(layout / 'tools/net472' / host for host in ARCHES)]:
            put(tools / arch / 'burn.exe', stub)
        result[arch] = dict(helper=helper, burnSha256=sha(stub), tools={k: sha(p.read_bytes()) for k, p in paths.items()})
    return result


def notices(downloads, dotnet, layout):
    for package, digest in framework.PACKAGES.items():
        with ZipFile(original(downloads / (package + '.nupkg'), digest)) as data:
            for name in data.namelist():
                if name.endswith('.nuspec') or name in ('LICENSE.TXT', 'THIRD-PARTY-NOTICES.TXT'):
                    put(layout / 'notices' / package / (Path(name).name + '.txt'), data.read(name))
    for name in ('LICENSE.txt', 'ThirdPartyNotices.txt'):
        put(layout / 'notices/dotnet' / name, (dotnet / name).read_bytes())
    put(layout / 'NOTICES.txt', f'''Private diagnostic build of WiX at {WIX_REVISION}.
Original source terms and vendor package metadata are preserved in upstream/.
This independent build uses direct compilers, private version resources, local SDK
references and generated runtime metadata. No vendor SDK is used. No agreement
is accepted. Microsoft merge and validation inputs are copied from the original
source tree. Third-party terms require separate review. Do not distribute.
'''.encode())


def check_package(archive, expected):
    with ZipFile(archive) as data:
        names = data.namelist()
        require(len(names) == len(set(names)), 'Duplicate package entries')
        actual = {}
        for name in names:
            if name in (ID + '.nuspec', '[Content_Types].xml', '_rels/.rels') or re.fullmatch(
                    r'package/services/metadata/core-properties/[0-9a-fA-F-]+\.psmdcp', name):
                continue
            actual[name] = sha(data.read(name))
        require(actual == expected, 'Changed package payload or unexpected files')
        metadata = ET.fromstring(data.read(ID + '.nuspec')).find('{*}metadata')
        require(metadata.findtext('{*}id') == ID and metadata.findtext('{*}version') == VERSION
                and metadata.find('{*}packageTypes/{*}packageType').get('name') == 'MSBuildSdk'
                and metadata.find('{*}dependencies') is None, 'Unexpected package metadata')
    return dict(id=ID, version=VERSION, sha256=sha(archive.read_bytes()), files=actual)


def package(layout):
    expected = {p.relative_to(layout).as_posix(): sha(p.read_bytes()) for p in layout.rglob('*') if p.is_file()}
    root = layout.parent
    nuspec = root / (ID + '.nuspec')
    nuspec.write_text(f'''<package>
  <metadata>
    <id>{ID}</id><version>{VERSION}</version><authors>IFW private diagnostic</authors>
    <description>Temporary independent WiX build for source verification only. See NOTICES.txt.</description>
    <packageTypes><packageType name="MSBuildSdk" /></packageTypes>
  </metadata>
  <files><file src="**\\*" target="" /></files>
</package>''', encoding='utf-8')
    nuget = Path(shutil.which('nuget.exe')).resolve()
    subprocess.run([nuget, 'pack', nuspec, '-BasePath', layout, '-OutputDirectory', root, '-NonInteractive',
                    '-NoDefaultExcludes', '-NoPackageAnalysis'], cwd=root, check=True, stdout=sys.stderr, timeout=120)
    report = check_package(root / f'{ID}.{VERSION}.nupkg', expected)
    report['nugetSha256'] = sha(nuget.read_bytes())
    return report


def build(source, dotnet, vs):
    require(sys.platform == 'win32', 'Requires Windows and Visual Studio')
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        layout = root / 'layout'
        stage(source, root, layout)
        downloads = root / 'downloads'
        for package, digest in framework.PACKAGES.items():
            name, *version = package.rsplit('.', 3)
            url = f'https://api.nuget.org/v3-flatcontainer/{name}/{".".join(version)}/{package}.nupkg'
            with urlopen(url, timeout=90) as response:
                data = response.read()
            require(sha(data) == digest, 'Unexpected support package ' + package)
            put(downloads / (package + '.nupkg'), data)
        notices(downloads, dotnet, layout)
        print('Compiling the SDK assemblies', file=sys.stderr)
        managed = compile_managed(root, downloads, dotnet, dotnet, vs / 'MSBuild/Current/Bin', layout)
        require(len(managed['assemblies']) == 26, 'Incomplete managed build')
        native_report = compile_native(root, source, vs, layout)
        return dict(sourceRevision=WIX_REVISION, sourceSha256=WIX_SOURCE, managed=managed, native=native_report,
                    package=package(layout), sdkExecuted=False, msiBuilt=False, signed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'dotnet', 'vs'):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.source.resolve(), args.dotnet.resolve(), args.vs.resolve()), indent=2, sort_keys=True))
