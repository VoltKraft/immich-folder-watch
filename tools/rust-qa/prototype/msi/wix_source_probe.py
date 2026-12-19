"""Compile the managed WiX front end from source for an isolated Linux test. No SDK package or MSI output."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import candidate
    from wix_license import ARCHES, LISTING, REVISION, WIX_REVISION, WIX_SOURCE, original, require, sha
finally:
    sys.path[:] = search


PROJECTS = ('libs/WixToolset.Versioning', 'dtf/WixToolset.Dtf.Resources', 'api/wix/WixToolset.Data',
            'api/wix/WixToolset.Extensibility', 'wix/WixToolset.Core.Native', 'wix/WixToolset.Core',
            'wix/WixToolset.Converters', 'wix/WixToolset.Core.WindowsInstaller', 'wix/WixToolset.Core.ExtensionCache',
            'wix/WixToolset.Core.Burn', 'wix/wix')
CSC_SHA = '28a84f96c8d4c768fd3b620b3e312c281316d3392390b609b03dd9356ae098df'
# A private marker replaces the generated SomeVer constants. Never identify this as an official WiX build.
VERSION = '''internal static class SomeVerInfo {
    public const string Major = "6", Minor = "0", Patch = "2", Commits = "0",
                        Label = "-ifw-test", ShortSha = "b3f34039";
}
'''
SEVEN_REVISION = '642f1a0f7c857ffa4fc9fa3f9d1433aab895dd29'
SEVEN_SOURCE = 'bf8f96c5a6bf503160e4cd225caf628eb25a50e178e808f35364d0a741debebe'
SEVEN_VERSION = """internal static class SomeVerInfo {
    public const string Major = "7", Minor = "0", Patch = "1", Commits = "0",
                        InformationalVersion = "7.0.1-ifw-test", Label = "-ifw-test", ShortSha = "642f1a0f";
}
"""
PROBE = '''using System.Collections.Generic;
using System.IO;
using WixToolset.Core;
using WixToolset.Data;
using WixToolset.Extensibility.Data;
using WixToolset.Extensibility.Services;

var provider = WixToolsetServiceProviderFactory.CreateServiceProvider();
var context = provider.GetService<IPreprocessContext>();
context.SourcePath = Path.GetFullPath(args[0]);
context.Platform = args[1] == "x64" ? Platform.X64 : Platform.ARM64;
context.Variables = new Dictionary<string, string>();
for (int i = 2; i < args.Length; i += 2)
    context.Variables.Add(args[i], args[i + 1]);

var result = provider.GetService<IPreprocessor>().Preprocess(context);
result.Document.Save("expanded.xml");
'''
SAMPLE = ('<Wix xmlns="http://wixtoolset.org/schemas/v4/wxs"><Fragment>'
          '<Property Id="IFWTEST" Value="$(sys.BUILDARCH)" /></Fragment></Wix>')


def stage(sources, work, *, seven=False):
    """Select only original C# source files. Never unpack the repository's precompiled assets."""
    prefix = f'wix-{SEVEN_REVISION if seven else WIX_REVISION}/src/'
    with tarfile.open(fileobj=original(sources, SEVEN_SOURCE if seven else WIX_SOURCE), mode='r:gz') as archive:
        for member in archive:
            if not member.isfile() or not member.name.startswith(prefix) or not member.name.endswith('.cs'):
                continue
            path = Path(member.name.removeprefix(prefix))
            if not any(path.is_relative_to(project) for project in PROJECTS):
                continue
            require('..' not in path.parts, 'Unexpected source path')
            target = work / path
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open('xb') as f:
                f.write(archive.extractfile(member).read())


def run(work, env, *arguments, check=True):
    return subprocess.run([Path(env['DOTNET_ROOT']) / 'dotnet', *arguments], cwd=work, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=check, timeout=120)


def compile_managed(work, env, *, seven=False):
    """Use only the local .NET SDK compiler and reference assemblies, with no restore or MSBuild."""
    root = Path(env['DOTNET_ROOT'])
    sdk = root / 'sdk/10.0.401'
    compiler = sdk / 'Roslyn/bincore/csc.dll'
    require(sha(compiler.read_bytes()) == CSC_SHA, 'Unexpected compiler')
    refs = sorted((root / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
    for package in ('Common', 'Configuration', 'Credentials', 'Frameworks', 'Packaging', 'Protocol', 'Versioning'):
        library = sdk / f'NuGet.{package}.dll'
        shutil.copyfile(library, work / library.name)
        refs.append(library)
    inputs = {path.name: sha(path.read_bytes()) for path in refs}
    (work / 'SomeVerInfo.cs').write_text(SEVEN_VERSION if seven else VERSION)
    (work / 'Probe.cs').write_text(PROBE)
    assemblies = {}
    warnings = Counter()
    for project in (*PROJECTS, 'Probe'):
        name = Path(project).name
        files = [Path('Probe.cs')] if project == 'Probe' else sorted(
            p.relative_to(work) for p in (work / project).rglob('*.cs'))
        count = len(files)
        require(count > 0, 'No source files for ' + project)
        if name in ('WixToolset.Core', 'WixToolset.Core.Burn'):
            files.append(Path('SomeVerInfo.cs'))
        kind = 'exe' if name in ('wix', 'Probe') else 'library'
        image = name + '.dll'
        result = run(work, env, compiler, '-nologo', '-noconfig', '-nostdlib+', '-deterministic+', '-optimize+',
                     '-target:' + kind, '-out:' + image, *('-reference:' + str(p) for p in refs), *files, check=False)
        require(result.returncode == 0, f'Cannot compile {name}\n' + result.stdout)
        warnings.update(re.findall(r'warning (\w+):', result.stdout))
        if kind == 'exe':
            (work / (name + '.runtimeconfig.json')).write_text(json.dumps(dict(runtimeOptions=dict(
                tfm='net10.0', framework=dict(name='Microsoft.NETCore.App', version='10.0.12'), rollForward='Disable'))))
        if name != 'Probe':
            assemblies[name] = dict(files=count, sha256=sha((work / image).read_bytes()))
            refs.append(Path(image))
    return dict(assemblies=assemblies, warnings=dict(warnings), compilerSha256=CSC_SHA,
                referencesSha256=sha(json.dumps(inputs, sort_keys=True).encode()))


def check_sample(raw, arch):
    ir = json.loads(raw)
    section, = ir['sections']
    symbol, = section['symbols']
    require(ir['level'] == 'compiled;combined' and section['type'] == 'fragment' and symbol['type'] == 'Property'
            and symbol['id']['id'] == 'IFWTEST' and symbol['fields'] == [dict(data=arch)],
            'Incorrect architecture in compiled WiX fragment')


def check_expansion(source, variables, expanded):
    for name, value in variables.items():
        source = source.replace('$(var.' + name + ')', value)
    require('$(' not in source and ET.canonicalize(source, strip_text=True) == ET.canonicalize(expanded, strip_text=True),
            'Expanded installer differs from the original guarded template')


def check_linux_boundary(result):
    errors = Counter(re.findall(r'error (WIX\d+):', result.stdout))
    require(result.returncode != 0 and errors == {'WIX0389': 2, 'WIX0027': 11},
            'Review changed Linux path handling or unexpected compiler failure\n' + result.stdout)
    return dict(errors)


def exercise(work, env, arch, receipt):
    folder = work / arch
    folder.mkdir()
    (folder / 'sample.wxs').write_text(SAMPLE)
    command = ('../wix.dll', 'build', '-arch', arch, '-pdbtype', 'none')
    run(folder, env, *command, 'sample.wxs', '-o', 'bin/sample.wixlib')
    with ZipFile(folder / 'bin/sample.wixlib') as result:
        check_sample(result.read('wix-ir.json'), arch)
    template = candidate.source(folder, arch, guarded=True)
    windows = template.read_bytes().replace(b'\n', b'\r\n')
    require(receipt['architecture'] == arch and receipt['revision'] == REVISION
            and receipt['templateSha256'] == sha(windows), 'Candidate template differs from its receipt')
    template.write_bytes(windows)
    variables = dict(ProcessGuard='process-guard.dll', EventMessages='ImmichFolderWatchMessages.dll',
                     Payload='files', Version=receipt['version'], ProductCode=receipt['productCode'])
    run(folder, env, '../Probe.dll', template.name, arch, *(v for pair in variables.items() for v in pair))
    expanded = (folder / 'expanded.xml').read_bytes()
    check_expansion(template.read_text(), variables, expanded)
    defines = [arg for key, value in variables.items() for arg in ('-d', key + '=' + value)]
    result = run(folder, env, *command, *defines, '-o', 'bin/template.wixlib', template.name, check=False)
    return dict(templateSha256=sha(windows), expandedSha256=sha(expanded), linuxErrors=check_linux_boundary(result))


def probe(sources, archives, dotnet):
    """Keep the CLI, fixture files and private HOME inside one disposable directory."""
    require(sys.platform == 'linux', 'Only the Linux diagnostic is defined')
    listing = {name: digest for digest, name in (line.split() for line in LISTING.read_text().splitlines())}
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        env = dict(HOME=temp, TMPDIR=temp, DOTNET_ROOT=str(dotnet.resolve()), LANG='C.UTF-8',
                   DOTNET_CLI_HOME=temp, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1',
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1')
        stage(sources, work)
        report = compile_managed(work, env)
        banner = run(work, env, 'wix.dll', '--version').stdout.splitlines()
        require('WIX0000' in banner[0] and banner[-1] == '6.0.2-ifw-test+b3f34039', 'Unexpected CLI identification')
        report.update(version=banner[-1], sourceArchiveSha256=WIX_SOURCE, templates={}, nativeSdkBuilt=False)
        for arch, suffix in ARCHES.items():
            name = f'private-rust-msi-{suffix}-{REVISION}.zip'
            with ZipFile(original(archives / name, listing[name])) as package:
                report['templates'][arch] = exercise(work, env, arch, json.loads(package.read('build.json')))
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', type=Path, help='Pinned upstream WiX source TAR.GZ')
    parser.add_argument('archives', type=Path, help='Both original private MSI Actions ZIPs')
    parser.add_argument('dotnet', type=Path, help='Local .NET 10.0.401 SDK root')
    args = parser.parse_args()
    print(json.dumps(probe(args.sources, args.archives, args.dotnet), indent=2, sort_keys=True))
