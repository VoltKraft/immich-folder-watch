"""Build a disposable private SDK from WiX sources. Optionally bind inert MSI fixtures. Keep only the receipt."""
import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import Request, urlopen
import zlib
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import wix_sdk_bind as binding
    import wix_sdk_text as text
    import wix_microsoft as audit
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
COPYRIGHT = 'Copyright (c) .NET Foundation and contributors. All rights reserved.'
WINDOWS_CSC_SHA = '89c788f615634094cc441593d167d9fba9a9f049a5d1ddea87d4fde222d6f42c'


def stage(source, root, layout, *, binder=False):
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
        props = ET.fromstring(read('src/Directory.Build.props'))
        require(props.findtext('.//{*}Copyright') == COPYRIGHT, 'Unexpected source attribution')
        put(root / 'Errors.resources', read(f'src/{DTF}/Errors.resources'))
        put(root / 'wix.exe.manifest', read('src/wix/wix/wix.exe.manifest'))
        put(root / 'wix.exe.config', read('src/wix/wix/app.config'))
        if binder:
            return  # Neither merge modules nor ICE databases are used for direct binding.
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


def redirects(metadata, external):
    """Require every static CLI reference to be present or supplied by the target framework or MSBuild."""
    changed = {}
    for caller, identity in metadata.items():
        for name, requested in identity['refs'].items():
            if name not in metadata:
                require(name in external, f'Missing {name} required by {caller}')
                continue
            require(identity['refTokens'][name] == metadata[name]['token'], f'Different public key for {name}')
            actual = metadata[name]['version']
            if requested != actual:
                require(tuple(map(int, requested.split('.'))) < tuple(map(int, actual.split('.'))),
                        f'Older local assembly {name} for {caller}')
                changed[name] = actual
    return changed


def apply_bindings(config, metadata, changed):
    tree = ET.parse(config, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    binding = ET.SubElement(tree.find('runtime'), 'assemblyBinding', xmlns='urn:schemas-microsoft-com:asm.v1')
    for name, version in sorted(changed.items()):
        token = metadata[name]['token']
        require(len(token) == 16, 'Expected a strong-named support assembly')
        entry = ET.SubElement(binding, 'dependentAssembly')
        ET.SubElement(entry, 'assemblyIdentity', name=name, publicKeyToken=token, culture='neutral')
        ET.SubElement(entry, 'bindingRedirect', oldVersion='0.0.0.0-' + version, newVersion=version)
    tree.write(config, encoding='utf-8', xml_declaration=True)


def check_references(root, dotnet, downloads, core_refs, layout):
    # This helper reads PE metadata only. Never load a target assembly into the test process.
    host = dotnet / ('dotnet.exe' if os.name == 'nt' else 'dotnet')
    helper = Path(__file__).with_name('wix_sdk_refs.cs')
    compiler = dotnet / 'sdk/10.0.401/Roslyn/bincore/csc.dll'
    refs = sorted((dotnet / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
    (root / 'refs.rsp').write_text(''.join(f'"-reference:{p}"\n' for p in refs), encoding='utf-8')
    subprocess.run([host, compiler, '-nologo', '-noconfig', '-nostdlib+', '-target:exe', '-out:refs.dll',
                    '@refs.rsp', helper], cwd=root, check=True, stdout=sys.stderr, timeout=120)
    options = dict(tfm='net10.0', framework=dict(name='Microsoft.NETCore.App', version='10.0.0'))
    (root / 'refs.runtimeconfig.json').write_text(json.dumps(dict(runtimeOptions=options)))
    package, = (name for name in framework.PACKAGES if name.startswith('microsoft.netframework.'))
    with ZipFile(original(downloads / (package + '.nupkg'), framework.PACKAGES[package])) as data:
        fx_refs = {Path(p).stem for p in data.namelist() if p.startswith('build/.NETFramework/v4.7.2/')
                   and p.endswith('.dll')}
    tasks = {'Microsoft.Build.Framework', 'Microsoft.Build.Utilities.Core'}
    groups = {'net6.0': core_refs | tasks, 'net472': fx_refs | tasks, **{'net472/' + a: fx_refs for a in ARCHES}}
    report = {}
    for group, external in groups.items():
        folder = layout / 'tools' / group
        result = subprocess.run([host, 'refs.dll', folder], cwd=root, check=True, stdout=subprocess.PIPE, timeout=60)
        metadata = json.loads(result.stdout)
        require(('WixToolset.BuildTasks' if '/' not in group else 'wix') in metadata, 'Missing managed entry')
        changed = redirects(metadata, external)
        if group.startswith('net472/'):
            apply_bindings(folder / 'wix.exe.config', metadata, changed)
        report[group] = dict(count=len(metadata), newerLocalVersions=changed,
                             metadataSha256=sha(json.dumps(metadata, sort_keys=True).encode()))
    return report


def compile_managed(root, downloads, dotnet, sdk6, build472, layout, *, binder=False):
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
    core_refs = {p.stem for p in six}
    six.extend(libraries)
    libraries.extend(core / f'System.Security.Cryptography.{name}.dll' for name in ('Pkcs', 'ProtectedData'))
    tools472 = sdk / 'Sdks/Microsoft.NET.Sdk/tools/net472'
    updates = [tools472 / f'System.{name}.dll' for name in ('Collections.Immutable', 'Reflection.Metadata', 'IO.Pipelines')]
    fx = [p for p in fx if p.name not in {u.name for u in updates}] + updates
    (root / 'SomeVerInfo.cs').write_text(front.VERSION)
    results, references = {}, {}
    for target, marker, defines in [('standard', '.NETStandard,Version=v2.0', 'NETSTANDARD,NETSTANDARD2_0'),
                                    ('net6.0', '.NETCoreApp,Version=v6.0', 'NETCOREAPP,NET6_0,NET'),
                                    ('net472', '.NETFramework,Version=v4.7.2', 'NETFRAMEWORK,NET472')]:
        (root / f'{target}.cs').write_text(
            f'[assembly: System.Runtime.Versioning.TargetFramework("{marker}")]\n'
            f'[assembly: System.Reflection.AssemblyCopyright("{COPYRIGHT}")]\n'
            '[assembly: System.Reflection.AssemblyProduct("WiX Dev Build")]\n'
            '[assembly: System.Reflection.AssemblyCompany("WiX Dev Build")]\n'
            '[assembly: System.Reflection.AssemblyFileVersion("6.0.2.0")]\n'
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
            put(tools / 'wix.deps.json', deps(tools, binder=binder))
            put(tools / 'wix.runtimeconfig.json', json.dumps(dict(runtimeOptions=options)).encode())
        else:
            for arch in ARCHES:
                support = [p for p in fx if p.parent in (root, tools472)]
                for path in cli + support + [root / 'wix.exe.config', root / target / arch / 'wix.exe']:
                    put(tools / arch / path.name, path.read_bytes())
    checks = check_references(root, dotnet, downloads, core_refs, layout)
    return dict(assemblies=results, bindings=checks, references=references, compilerSha256=compiler_sha,
                supportSha256=support_sha, packages=framework.PACKAGES)


def deps(tools, *, binder=False):
    native_files = ('wixnative.exe',) if binder else ('wixnative.exe', 'mergemod.dll')
    runtime = '.NETCoreApp,Version=v6.0'
    key = f'wix/{VERSION}'
    files = {path.name: {} for path in tools.glob('*.dll') if path.name != 'WixToolset.BuildTasks.dll'}
    targets = {f'runtimes/win-{arch}/native/{filename}': dict(rid='win-' + arch, assetType='native')
               for arch in ARCHES for filename in native_files}
    metadata = dict(runtimeTarget=dict(name=runtime, signature=''), compilationOptions={},
                    targets={runtime: {key: dict(runtime=files, runtimeTargets=targets)}},
                    libraries={key: dict(type='project', serviceable=False, sha512='')})
    return json.dumps(metadata, sort_keys=True).encode()


def tool_versions(env):
    """Record only the selected compiler versions, never the developer shell or paths."""
    return {key: env[key].strip('\\/') for key in
            ('VSCMD_ARG_HOST_ARCH', 'VSCMD_ARG_TGT_ARCH', 'VCTOOLSVERSION', 'WINDOWSSDKVERSION', 'UCRTVERSION')}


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
        sdk = Path(env['WINDOWSSDKDIR']) / 'bin' / env['WINDOWSSDKVERSION'].strip('\\/') / 'x64'
        paths.update({name: sdk / (name + '.exe') for name in ('mc', 'rc')})
        result[arch] = dict(helper=helper, burnSha256=sha(stub), versions=tool_versions(env),
                            tools={k: sha(p.read_bytes()) for k, p in paths.items()})
    return result


# Exact compressed spans in the published Windows SDK ZIPs. The shared
# installation root can contain notices from a different installed SDK.
SDK_TEXTS = {
    '6.0.428': (67438, 71513, 71565, 83700, 265214223,
                '410822af03e132e351d238d5cdfaa65334679f7bd82f3226439e5f5d2b6c06a3',
                'd5db0ed54363e40717ae09e746dec99ad5b09223cc1273bb870703176dd226b7'),
    '10.0.401': (61464, 65516, 65568, 77345, 300608304,
                 '667b4847a66df46b3080192a02165d07fed5b0cfc50d5a2b63b5266411991f32',
                 'deb4427a295e1ed474b0d81c5a0d972c1b550b9a715cda939cdfa9236b1b418f'),
}
SDK_LICENSE = '7f6839a61ce892b79c6549e2dc5a81fdbd240a0b260f8881216b45b7fda8b45d'


def windows_texts(layout):
    for version, (a, b, c, end, size, digest, text_hash) in SDK_TEXTS.items():
        url = f'https://builds.dotnet.microsoft.com/dotnet/Sdk/{version}/dotnet-sdk-{version}-win-x64.zip'
        with urlopen(Request(url, headers={'Range': f'bytes={a}-{end}'}), timeout=90) as response:
            require(response.status == 206 and response.headers.get('Content-Range') == f'bytes {a}-{end}/{size}',
                    'Unexpected SDK license byte range for ' + version)
            data = response.read(end-a+2)
        require(len(data) == end-a+1 and sha(data) == digest, 'Different SDK archive bytes for ' + version)
        for name, compressed, expected in [('LICENSE.txt', data[:b-a+1], SDK_LICENSE),
                                            ('ThirdPartyNotices.txt', data[c-a:], text_hash)]:
            raw = zlib.decompress(compressed, -15)
            require(sha(raw) == expected, 'Different SDK notice for ' + version)
            put(layout / 'notices' / ('windows-sdk-' + version) / name, raw)


def notices(downloads, layout):
    for package, digest in framework.PACKAGES.items():
        with ZipFile(original(downloads / (package + '.nupkg'), digest)) as data:
            for name in data.namelist():
                if name.endswith('.nuspec') or name in ('LICENSE.TXT', 'THIRD-PARTY-NOTICES.TXT'):
                    put(layout / 'notices' / package / (Path(name).name + '.txt'), data.read(name))
    # The shared dotnet root can contain notices for an unrelated SDK.
    windows_texts(layout)
    header = (layout.parent / 'api/wix/WixToolset.Data/Json/SimpleJson.cs').read_bytes().split(b'// VERSION:')[0]
    mit = (layout / 'notices/netstandard.library.2.0.3/LICENSE.TXT.txt').read_bytes()
    require(b'Copyright (c) 2011, The Outercurve Foundation.' in header and b'MIT License' in header
            and b'Permission is hereby granted' in mit, 'Unexpected SimpleJson attribution')
    put(layout / 'notices/SimpleJson.txt', header + mit[mit.index(b'Permission is hereby granted'):])
    put(layout / 'README.md', f'''# {ID}

Private source compilation test only. See NOTICES.txt and notices/SimpleJson.txt.
{COPYRIGHT}
'''.encode())
    put(layout / 'NOTICES.txt', f'''Private diagnostic build of WiX at {WIX_REVISION}.
Original source terms and vendor package metadata are preserved in upstream/.
This independent build uses direct compilers, private version resources, local SDK
references and generated runtime metadata. No vendor SDK is used. No agreement
is accepted. The direct binder omits Microsoft merge and validation inputs. The
full layout copies these files from the original source tree. Third-party terms require separate review. Do not distribute.
'''.encode())


def check_package(archive, expected):
    with ZipFile(archive) as data:
        names = data.namelist()
        require(len(names) == len(set(names)), 'Duplicate package entries')
        actual = {}
        for name in names:
            if name in (ID + '.nuspec', '[Content_Types].xml', '_rels/.rels',
                        'package/services/metadata/core-properties/nuget.psmdcp'):
                continue
            actual[name] = sha(data.read(name))
        require(actual == expected, 'Changed package payload or unexpected files')
        metadata = ET.fromstring(data.read(ID + '.nuspec')).find('{*}metadata')
        require(metadata.findtext('{*}id') == ID and metadata.findtext('{*}version') == VERSION
                and metadata.find('{*}packageTypes/{*}packageType').get('name') == 'MSBuildSdk'
                and metadata.find('{*}dependencies') is None, 'Unexpected package metadata')
    return dict(id=ID, version=VERSION, sha256=sha(archive.read_bytes()), files=actual)


def stable_package(raw, destination, expected):
    """Retain every private NuGet member, including metadata, without time or host attributes."""
    original = check_package(raw, expected)
    with ZipFile(raw) as source, ZipFile(destination, 'x') as output:
        for name in sorted(source.namelist()):
            # Stored members avoid a compressor-version dependency. This SDK is never signed.
            entry = ZipInfo(name, (2000, 1, 1, 12, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            output.writestr(entry, source.read(name))
    with ZipFile(raw) as source, ZipFile(destination) as result:
        require(sorted(source.namelist()) == result.namelist()
                and all(source.read(name) == result.read(name) for name in result.namelist()),
                'Changed NuGet metadata or payload during normalization')
    return check_package(destination, expected), original['sha256']


def package(layout, dotnet):
    expected = {p.relative_to(layout).as_posix(): sha(p.read_bytes()) for p in layout.rglob('*') if p.is_file()}
    root = layout.parent
    nuspec = root / (ID + '.nuspec')
    nuspec.write_text(f'''<package>
  <metadata>
    <id>{ID}</id><version>{VERSION}</version><authors>IFW private diagnostic</authors>
    <description>Temporary independent WiX build for source verification only. See NOTICES.txt.</description>
    <readme>README.md</readme>
    <packageTypes><packageType name="MSBuildSdk" /></packageTypes>
  </metadata>
  <files><file src="layout\\**\\*" target="" /></files>
</package>''', encoding='utf-8')
    (root / 'global.json').write_text(json.dumps(dict(sdk=dict(version='10.0.401', rollForward='disable'))))
    host = dotnet / ('dotnet.exe' if os.name == 'nt' else 'dotnet')
    filename = f'{ID}.{VERSION}.nupkg'
    attempts = []
    for label in ('first', 'second'):
        out = root / label
        out.mkdir()
        subprocess.run([host, 'pack', nuspec, '--no-build', '-o', out], cwd=root,
                       check=True, stdout=sys.stderr, timeout=120)
        attempts.append(stable_package(out / filename, out / 'stable.nupkg', expected))
    (report, first), (repeated, second) = attempts
    require(report == repeated, 'Independent private NuGet packages differ')
    (root / 'first/stable.nupkg').rename(root / filename)
    report.update(rawPackSha256=[first, second], repeatedSha256=repeated['sha256'])
    report['nugetSha256'] = sha((dotnet / 'sdk/10.0.401/NuGet.Packaging.dll').read_bytes())
    return report


def build(source, dotnet, vs, *, binder=False, save_private=None, measure=False):
    require(not (measure and save_private is not None), 'Cannot export a measurement')
    require(save_private is None or binder, 'Cannot export the full SDK')
    require(sys.platform == 'win32', 'Requires Windows and Visual Studio')
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        layout = root / 'layout'
        stage(source, root, layout, binder=binder)
        if measure:
            text.prepare(root)
        downloads = root / 'downloads'
        for dependency, digest in framework.PACKAGES.items():
            name, *version = dependency.rsplit('.', 3)
            url = f'https://api.nuget.org/v3-flatcontainer/{name}/{".".join(version)}/{dependency}.nupkg'
            with urlopen(url, timeout=90) as response:
                data = response.read()
            require(sha(data) == digest, 'Unexpected support package ' + dependency)
            put(downloads / (dependency + '.nupkg'), data)
        notices(downloads, layout)
        print('Compiling the SDK assemblies', file=sys.stderr)
        managed = compile_managed(root, downloads, dotnet, dotnet, vs / 'MSBuild/Current/Bin', layout, binder=binder)
        require(len(managed['assemblies']) == 26, 'Incomplete managed build')
        native_report = compile_native(root, source, vs, layout)
        report = dict(sourceRevision=WIX_REVISION, sourceSha256=WIX_SOURCE, managed=managed, native=native_report,
                      package=package(layout, dotnet), sdkExecuted=False, msiBuilt=False, signed=False)
        files = report['package']['files']
        require(audit.notices(files)['matchedVersions'] == sorted(audit.NOTICES), 'Both SDK notice sets required')
        if measure:
            report.update(generatorSha256=text.MODIFIED, layoutSha256=binding.canonical(files),
                          compilerSha256=binding.canonical(audit.host_files(files, 'x64')))
            return report
        if binder:
            archive = root / f'{ID}.{VERSION}.nupkg'
            report['binding'] = binding.qualify(archive, report['package'], root)
            audit.check_binding(report, audit.host_files(files, 'x64'))
            report.update(sdkExecuted=True, msiBuilt=True)
            if save_private is not None:
                verify_layout(report, True)
                require(binding.build.digest(archive) == binding.candidate.PRIVATE_SDK, 'Review normalized SDK digest')
                put(save_private, archive.read_bytes())
        return report


# Derive the full layout from the reviewed fixture (13ff2f92) and the
# 14 extra entries plus the full wix.deps.json from 64a865c5.
LAYOUTS = {
    False: (193, '8b6ca4d460dddc23021686a02f5e6579a2e29bbe12344a91a6dbbe9bf55669ed'),
    True: (179, '0870d05648f74d28ad3046b9b37838991ff943aed2217112523b78f61f877374'),
}


def verify_layout(report, binder):
    package_info = report['package']
    files = package_info['files']
    count, expected = LAYOUTS[binder]
    digest = binding.canonical(files)
    require(len(files) == count and digest == expected, f'Review changed {count}-file SDK layout: {digest}')
    require(package_info['sha256'] == package_info['repeatedSha256']
            and len(package_info['rawPackSha256']) == 2, 'Expected two matching normalized archives')
    require(report['sdkExecuted'] is binder and report['msiBuilt'] is binder
            and ('binding' in report) is binder and report['signed'] is False, 'Unexpected SDK execution')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'dotnet', 'vs'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--bind-fixtures', action='store_true',
                        help='Omit merge and validation assets and bind two synthetic targets twice')
    parser.add_argument('--save-private', type=Path, help='Retain the verified reduced package locally for direct binding')
    parser.add_argument('--measure', action='store_true', help='Compile the text variant without execution or export')
    args = parser.parse_args()
    receipt = build(args.source.resolve(), args.dotnet.resolve(), args.vs.resolve(),
                    binder=args.bind_fixtures, save_private=args.save_private, measure=args.measure)
    if not args.measure:
        verify_layout(receipt, args.bind_fixtures)
    print(json.dumps(receipt, indent=2, sort_keys=True))
