"""Build the WiX 6.0.2 .NET Framework CLI from source. Never bind an MSI or fetch a WiX binary."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import wix_source_probe as front
    from wix_license import ARCHES, LISTING, REVISION, WIX_REVISION, WIX_SOURCE, original, require, sha
finally:
    sys.path[:] = search


PACKAGES = {
    'microsoft.netframework.referenceassemblies.net472.1.0.3': 'ffa0a5570a39f911399164d0581ffddef99b5e3dfbaa5f220e5ce22969bcf57c',
    'netstandard.library.2.0.3': '3eb87644f79bcffb3c0331dbdac3c7837265f2cdf58a7bfd93e431776f77c9ba',
    'system.collections.immutable.6.0.1': '6c5ae1476bc513f1a027a78f0f61677ae787ea6ac7d81ee3ec0665d239854ab6',
    'system.io.filesystem.accesscontrol.5.0.0': '73d3250ca25f8fadd846f97b6eb44136ce7da25ae66cbf86d40ea84d2f32b447',
    'system.reflection.metadata.6.0.2': 'f4159fdd1c835e13938212d15f30cf5083d0fb797fdf094918ef691a78e767a8',
    'system.text.encoding.codepages.6.0.1': 'ac5a4f378ce03ca55644c6c0eb96b7b820281e12ed0a3dbc170d3e3b6d513017',
}
FRAMEWORK = ('mscorlib System System.Core System.Xml System.Xml.Linq System.Data System.Runtime.Serialization '
             'System.IO.Compression System.IO.Compression.FileSystem System.Net.Http System.Numerics System.Security '
             'System.Configuration Facades/netstandard Facades/System.Runtime Facades/System.Runtime.InteropServices.RuntimeInformation '
             'Facades/System.IO Facades/System.Threading.Tasks Microsoft.CSharp').split()
LOCAL = ('NuGet.Versioning NuGet.Packaging NuGet.Protocol NuGet.Credentials NuGet.Frameworks NuGet.Configuration '
         'NuGet.Common System.Memory System.Runtime.CompilerServices.Unsafe System.Buffers System.Numerics.Vectors '
         'System.Text.Encodings.Web System.Text.Json System.Threading.Tasks.Extensions Newtonsoft.Json '
         'Microsoft.Bcl.AsyncInterfaces').split()
LOCAL_SHA = 'db3a49db744daf3bc198570969f4c1e15f76489eec122481fe7525d9a01ab6c1'
WINDOWS_LOCAL_SHA = '86c7f4bcdca8f98976c696065ae40fc2b0f629077c5ba08daf995136ab172bcf'
MONO_SHA = '697a9d5dd0a85a093a19944e91641d62fdefa6af00b730a389b10346b4938d7b'
# Sections from the private 6.0.2 managed source comparison with the absolute source name removed.
SECTIONS = {'x64': 'f270e9c41c97ceb62be6757471388882ad1faae2cf2394cbc99dd49af405ada2',
            'arm64': 'ec18e73100465be779fc7bbaebfdef15827683c60b84cda940ad173a0a7604d6'}


def references(work, downloads, sdk):
    """Use only the six pinned NuGet files and the existing .NET SDK's net472 support assemblies."""
    ref, standard = work / 'ref', work / 'standard'
    ref.mkdir()
    standard.mkdir()
    refs = []
    for package, digest in PACKAGES.items():
        with ZipFile(original(downloads / (package + '.nupkg'), digest)) as data:
            if package.startswith('microsoft.'):
                for name in FRAMEWORK:
                    path = ref / (Path(name).name + '.dll')
                    path.write_bytes(data.read('build/.NETFramework/v4.7.2/' + name + '.dll'))
                    refs.append(path)
            elif package.startswith('netstandard.'):
                (standard / 'netstandard.dll').write_bytes(data.read('build/netstandard2.0/ref/netstandard.dll'))
            else:
                member, = [name for name in data.namelist() if name.startswith('lib/net461/') and name.endswith('.dll')]
                path = work / Path(member).name
                path.write_bytes(data.read(member))
                refs.append(path)
    digests = {}
    for name in LOCAL:
        path = work / (name + '.dll')
        raw = (sdk / 'Sdks/Microsoft.NET.Sdk/tools/net472' / path.name).read_bytes()
        digests[path.name] = sha(raw)
        path.write_bytes(raw)
        refs.append(path)
    expected = WINDOWS_LOCAL_SHA if sys.platform == 'win32' else LOCAL_SHA
    require(sha(json.dumps(digests, sort_keys=True).encode()) == expected, 'Unexpected SDK support files')
    return refs


def check_executable(image, arch, manifest):
    require(image.startswith(b'MZ') and len(image) >= 64, 'Expected a Windows executable')
    offset, = struct.unpack_from('<I', image, 60)
    require(image[offset:offset+4] == b'PE\0\0' and offset + 26 <= len(image), 'Missing PE header')
    machine, = struct.unpack_from('<H', image, offset + 4)
    require(machine == {'x64': 0x8664, 'arm64': 0xaa64}[arch]
            and image[offset+24:offset+26] == b'\x0b\x02', 'Different CLI architecture')
    # PE32+ data directory 14 is the CLR runtime header.
    directory = offset + 24 + 112 + 14 * 8
    require(len(image) >= directory + 8, 'Truncated PE data directories')
    rva, size = struct.unpack_from('<II', image, directory)
    require(rva and size == 72 and b'BSJB' in image, 'Missing managed CLR header')
    require(b'.NETFramework,Version=v4.7.2' in image and manifest in image, 'Missing Framework marker or manifest')


def build(work, env, source, downloads):
    sdk = Path(env['DOTNET_ROOT']) / 'sdk/10.0.401'
    compiler = sdk / 'Roslyn/bincore/csc.dll'
    require(sha(compiler.read_bytes()) == front.CSC_SHA, 'Unexpected compiler')
    front.stage(source, work)
    with tarfile.open(fileobj=original(source, WIX_SOURCE), mode='r:gz') as tree:
        folder = f'wix-{WIX_REVISION}/src/wix/wix/'
        manifest = tree.extractfile(folder + 'wix.exe.manifest').read()
        config = tree.extractfile(folder + 'app.config').read()
    (work / 'wix.exe.manifest').write_bytes(manifest)
    (work / 'SomeVerInfo.cs').write_text(front.VERSION)
    (work / 'Probe.cs').write_text(front.PROBE)
    for name, framework in [('Std', '.NETStandard,Version=v2.0'), ('Target', '.NETFramework,Version=v4.7.2')]:
        (work / (name + '.cs')).write_text(f'[assembly: System.Runtime.Versioning.TargetFramework("{framework}")]')
    refs = references(work, downloads, sdk)
    outputs, warnings = {}, Counter()
    # Core.Native needs the netstandard2.0 Data library. The CLI uses the net472 variant.
    for index, project in enumerate(('api/wix/WixToolset.Data', *front.PROJECTS, 'Probe')):
        name = Path(project).name
        standard = index == 0 or name in ('WixToolset.Core.Native', 'WixToolset.Dtf.Resources')
        dependencies = [work / 'standard/netstandard.dll'] if standard else refs
        if name == 'WixToolset.Core.Native':
            dependencies.append(work / 'standard/WixToolset.Data.dll')
        files = [Path('Probe.cs')] if project == 'Probe' else sorted(
            p.relative_to(work) for p in (work / project).rglob('*.cs'))
        require(files, 'Missing sources for ' + project)
        count = len(files)
        files.append(Path('Std.cs' if standard else 'Target.cs'))
        if name in ('WixToolset.Core', 'WixToolset.Core.Burn'):
            files.append(Path('SomeVerInfo.cs'))
        kind = 'exe' if name in ('wix', 'Probe') else 'library'
        defines = 'NETSTANDARD,NETSTANDARD2_0' if standard else 'NETFRAMEWORK,NET472'
        for platform in ARCHES if name == 'wix' else ('anycpu',):
            output = (work / 'standard' if index == 0 else work) / (name + ('.dll' if kind == 'library' else '.exe'))
            extra = []
            if name == 'wix':
                (work / platform).mkdir()
                output = work / platform / 'wix.exe'
                (output.parent / 'wix.exe.config').write_bytes(config)
                extra = ['-win32manifest:wix.exe.manifest']
            result = front.run(work, env, compiler, '-nologo', '-noconfig', '-nostdlib+', '-deterministic+',
                               '-optimize+', '-platform:' + platform, '-target:' + kind, '-out:' + str(output),
                               '-define:' + defines, *extra, *('-reference:' + str(p) for p in dependencies),
                               *files, check=False)
            require(result.returncode == 0, f'Cannot compile {name}\n' + result.stdout)
            warnings.update(re.findall(r'warning (\w+):', result.stdout))
            image = output.read_bytes()
            if name == 'wix':
                check_executable(image, platform, manifest)
            if kind == 'library' and index > 0:
                refs.append(output)
            outputs[str(output.relative_to(work))] = dict(sha256=sha(image), files=count)
    require(warnings == {'CS1701': 1, 'CS1702': 1}, 'Review changed Framework warnings')
    return dict(assemblies=outputs, warnings=dict(warnings), compilerSha256=front.CSC_SHA,
                sdkSupportSha256=LOCAL_SHA, manifestSha256=sha(manifest), configSha256=sha(config))


def fixture(windows):
    """Only substitute the two directories that the Windows drive-root check rejects on Mono."""
    source, count = re.subn(rb'(<Directory Id="(?:INSTALLDIR|EventResourceDirectory)" Name=")[^"]+', rb'\g<1>.', windows)
    require(count == 2 and windows.count(b'$(var.Payload)\\') == 11, 'Unexpected template paths')
    return source


def check_mapped(result):
    require(result.returncode != 0 and re.findall(r'error (WIX\d+):', result.stdout) == ['WIX0389'] * 2
            and result.stdout.count('Directory/@Name') == 2, 'Unexpected mapped path result')


def check_fixture(raw, arch):
    ir = json.loads(raw)
    sections = ir['sections']
    require(ir['level'] == 'compiled;combined' and ir['version'] == '4.0.0.0'
            and len(sections) == 9 and sections[0]['type'] == 'product', 'Unexpected Mono section layout')
    # WiX SectionType.Product is the obsolete alias for Package.
    sections[0]['type'] = 'package'
    changed = 0
    for section in sections:
        for symbol in section['symbols']:
            if 'ln' in symbol:
                require(Path(symbol['ln']['file']).name == 'fixture.wxs', 'Unexpected source name')
                symbol['ln']['file'] = 'fixture.wxs'
            if symbol['type'] == 'File':
                for field in symbol['fields']:
                    value = field.get('data') if field else None
                    if isinstance(value, dict) and value.get('path', '').startswith('files\\'):
                        value['path'] = value['path'].replace('\\', '/', 1)
                        changed += 1
    require(changed == 11, 'Expected eleven original payload separators')
    digest = sha(json.dumps(sections, sort_keys=True).encode())
    require(digest == SECTIONS[arch], 'Different compiler sections')
    return digest


def exercise(work, env, mono, arch, receipt):
    folder = work / ('run-' + arch)
    folder.mkdir()

    def run(*args, mapped=False, check=True):
        settings = {**env, 'MONO_IOMAP': 'all'} if mapped else env
        return subprocess.run([mono, *args], cwd=folder, env=settings, text=True, timeout=60, check=check,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    cli = work / 'x64/wix.exe'
    require(run(cli, '--version').stdout.splitlines()[-1] == '6.0.2-ifw-test+b3f34039', 'Unexpected CLI')
    command = (cli, 'build', '-arch', arch, '-pdbtype', 'none')
    (folder / 'sample.wxs').write_text(front.SAMPLE)
    run(*command, 'sample.wxs', '-o', 'bin/sample.wixlib')
    with ZipFile(folder / 'bin/sample.wixlib') as result:
        front.check_sample(result.read('wix-ir.json'), arch)
    template = front.candidate.source(folder, arch, guarded=True)
    windows = template.read_bytes().replace(b'\n', b'\r\n')
    require(receipt['architecture'] == arch and receipt['revision'] == REVISION
            and receipt['templateSha256'] == sha(windows), 'Candidate template differs from its receipt')
    template.write_bytes(windows)
    variables = dict(ProcessGuard='process-guard.dll', EventMessages='ImmichFolderWatchMessages.dll',
                     Payload='files', Version=receipt['version'], ProductCode=receipt['productCode'])
    run(work / 'Probe.exe', template.name, arch, *(v for pair in variables.items() for v in pair))
    expanded = (folder / 'expanded.xml').read_bytes()
    front.check_expansion(template.read_text(), variables, expanded)
    defines = [arg for key, value in variables.items() for arg in ('-d', key + '=' + value)]
    exact = run(*command, *defines, '-o', 'bin/exact.wixlib', template.name, check=False)
    errors = front.check_linux_boundary(exact)
    mapped = run(*command, *defines, '-o', 'bin/mapped.wixlib', template.name, mapped=True, check=False)
    check_mapped(mapped)
    (folder / 'fixture.wxs').write_bytes(fixture(windows))
    run(*command, *defines, '-o', 'bin/fixture.wixlib', 'fixture.wxs', mapped=True)
    with ZipFile(folder / 'bin/fixture.wixlib') as result:
        sections = check_fixture(result.read('wix-ir.json'), arch)
    return dict(templateSha256=sha(windows), expandedSha256=sha(expanded), errors=errors,
                mappedErrors={'WIX0389': 2}, syntheticSectionsSha256=sections)


def probe(source, downloads, dotnet, root, archives):
    require(sys.platform == 'linux', 'Only the Linux diagnostic is defined')
    root = root.resolve()
    mono = root / 'usr/bin/mono-sgen'
    require(sha(mono.read_bytes()) == MONO_SHA, 'Unexpected Mono runtime')
    listing = {name: digest for digest, name in (line.split() for line in LISTING.read_text().splitlines())}
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        env = dict(HOME=temp, TMPDIR=temp, DOTNET_ROOT=str(dotnet.resolve()), LANG='C.UTF-8',
                   DOTNET_CLI_HOME=temp, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1',
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1')
        report = build(work, env, source, downloads)
        report.update(sourceArchiveSha256=WIX_SOURCE, monoSha256=MONO_SHA, templates={}, nativeSdkBuilt=False)
        env.update(MONO_PATH=f"{work}:{root / 'usr/lib/mono/4.5'}", MONO_GAC_PREFIX=str(root / 'usr'),
                   MONO_CFG_DIR=str(root / 'etc'), LD_LIBRARY_PATH=str(root / 'usr/lib'))
        for arch, suffix in ARCHES.items():
            name = f'private-rust-msi-{suffix}-{REVISION}.zip'
            with ZipFile(original(archives / name, listing[name])) as package:
                report['templates'][arch] = exercise(work, env, mono, arch, json.loads(package.read('build.json')))
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'downloads', 'dotnet', 'mono_root', 'archives'):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    print(json.dumps(probe(args.source, args.downloads, args.dotnet, args.mono_root, args.archives),
                     indent=2, sort_keys=True))
