"""Compare the pre-OSMF SDK with a managed source build, without linking an installer."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import wix_source_probe as front
    from wix_license import ARCHES, LISTING, MS_RL, REVISION, WIX_REPO, copied_inputs, original, require, sha
finally:
    sys.path[:] = search

COMMIT = 'aa65968c419420d32e3e1b647aea0082f5ca5b78'
SOURCE = '9902f552b00a100a07f33c82eb3052d870a2e5cafce1548c543b8ea467eab474'
SDK = 'e0f1f6003babb38772e5791b0f41705dd324c74dced9da5f6e67d20a411867d8'


def check_declaration(nuspec):
    fields = ET.fromstring(nuspec).find('{*}metadata')
    repo = fields.find('{*}repository')
    require(fields.findtext('{*}id') == 'WixToolset.Sdk' and fields.findtext('{*}version') == '5.0.2'
            and fields.findtext('{*}requireLicenseAcceptance') == 'false'
            and fields.findtext('{*}license') == 'MS-RL' and fields.find('{*}license').get('type') == 'expression'
            and repo.get('url') == WIX_REPO and repo.get('commit') == COMMIT, 'Unexpected SDK declaration')


def stage_five(source, package, work):
    with tarfile.open(fileobj=original(source, SOURCE), mode='r:gz') as archive, ZipFile(original(package, SDK)) as sdk:
        def read(name):
            return archive.extractfile(f'wix-{COMMIT}/{name}').read()

        require(sha(read('LICENSE.TXT')) == MS_RL and 'OSMFEULA.txt' not in sdk.namelist(),
                'Unexpected license files')
        check_declaration(sdk.read('WixToolset.Sdk.nuspec'))
        executables = {}
        for arch in ARCHES:
            prefix = f'tools/net472/{arch}/'
            executables[arch] = sha(sdk.read(prefix + 'wix.exe'))
            for target, path in copied_inputs(arch).items():
                require(sdk.read(prefix + target) == read(path), 'Different Microsoft input ' + path)
        for name in sdk.namelist():
            path = Path(name)
            if path.parent == Path('tools/net6.0') and path.suffix in ('.dll', '.json', '.config'):
                (work / path.name).write_bytes(sdk.read(name))
    return dict(executables=executables, managedCli=sha((work / 'wix.dll').read_bytes()))


def compile_helper(five, six, env):
    """Compile the same preprocessor observer against the 5.0.2 API."""
    root = Path(env['DOTNET_ROOT'])
    compiler = root / 'sdk/10.0.401/Roslyn/bincore/csc.dll'
    require(sha(compiler.read_bytes()) == front.CSC_SHA, 'Unexpected compiler')
    refs = sorted((root / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
    refs.extend(sorted(five.glob('WixToolset*.dll')))
    shutil.copyfile(six / 'Probe.runtimeconfig.json', five / 'Probe.runtimeconfig.json')
    front.run(five, env, compiler, '-nologo', '-noconfig', '-nostdlib+', '-deterministic+', '-optimize+',
              '-target:exe', '-out:Probe.dll', *('-reference:' + str(p) for p in refs), six / 'Probe.cs')


def synthetic_paths(windows):
    """A throwaway compiler fixture only. Its two directory names cannot be installed."""
    marker = b'$(var.Payload)\\'
    result, count = re.subn(rb'(<Directory Id="[^"]+" Name=")[^"]+', rb'\g<1>.', windows)
    require(count == 2 and result.count(marker) == 11, 'Unexpected template paths')
    return result.replace(marker, b'$(var.Payload)/')


def compile_fixture(tool, folder, env, arch, receipt):
    variables = dict(ProcessGuard='process-guard.dll', EventMessages='ImmichFolderWatchMessages.dll',
                     Payload='files', Version=receipt['version'], ProductCode=receipt['productCode'])
    defines = [arg for key, value in variables.items() for arg in ('-d', key + '=' + value)]
    output = 'bin/' + tool.name + '.wixlib'
    front.run(folder, env, tool / 'wix.dll', 'build', '-arch', arch, '-pdbtype', 'none',
              *defines, '-o', output, 'fixture.wxs')
    with ZipFile(folder / output) as library:
        return json.loads(library.read('wix-ir.json'))


def compare_symbols(five, six):
    for version, ir in ((5, five), (6, six)):
        del ir['id']  # Random library ID, unrelated to the ProductCode and UpgradeCode.
        symbols = [symbol for section in ir['sections'] for symbol in section['symbols']]
        counts = Counter(symbol['type'] for symbol in symbols)
        require(ir['level'] == 'compiled;combined' and len(ir['sections']) == 9 and len(symbols) == 109
                and counts['File'] == counts['Component'] == 12 and counts['CustomAction'] == 2
                and counts['Binary'] == 1, 'Unexpected fixture symbols')
        package, = [symbol for symbol in symbols if symbol['type'] == 'WixPackage']
        suffix = ([{'data': 1, 'prev': {'data': 1}}, None] if version == 5
                  else [None, None, {'data': 0}, {'data': 1}])
        require(package['fields'][6:] == suffix, 'Unexpected package scope or upgrade layout')
        del package['fields'][6:]
    require(five == six, 'Different compiler symbols')
    return dict(counts=dict(counts), packageLayoutCompared=True)


def probe(package, source, source_six, archives, dotnet):
    require(sys.platform == 'linux', 'Only the Linux diagnostic is defined')
    listing = {name: digest for digest, name in (line.split() for line in LISTING.read_text().splitlines())}
    with tempfile.TemporaryDirectory() as temp:
        five, six = Path(temp) / 'five', Path(temp) / 'six'
        five.mkdir()
        six.mkdir()
        env = dict(HOME=temp, TMPDIR=temp, DOTNET_ROOT=str(dotnet.resolve()), LANG='C.UTF-8',
                   DOTNET_CLI_HOME=temp, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1',
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1')
        tools = stage_five(source, package, five)
        front.stage(source_six, six)
        front.compile_managed(six, env)
        compile_helper(five, six, env)
        banner = front.run(five, env, 'wix.dll', '--version').stdout.splitlines()
        require('WIX0000' in banner[0] and banner[-1] == '5.0.2+aa65968c', 'Unexpected CLI identification')
        report = dict(sdkSha256=SDK, licenseSha256=MS_RL, sourceSha256=SOURCE, sourceSixSha256=front.WIX_SOURCE,
                      tools=tools, originalTemplates={}, syntheticComparison={}, nativeMsiBuilt=False)
        for arch, suffix in ARCHES.items():
            name = f'private-rust-msi-{suffix}-{REVISION}.zip'
            with ZipFile(original(archives / name, listing[name])) as package_zip:
                receipt = json.loads(package_zip.read('build.json'))
            exact = front.exercise(five, env, arch, receipt)
            require(exact == front.exercise(six, env, arch, receipt), 'Different template observations')
            report['originalTemplates'][arch] = exact
            folder = Path(temp) / arch
            folder.mkdir()
            template, = (five / arch).glob('complete-*.wxs')
            (folder / 'fixture.wxs').write_bytes(synthetic_paths(template.read_bytes()))
            report['syntheticComparison'][arch] = compare_symbols(
                *(compile_fixture(tool, folder, env, arch, receipt) for tool in (five, six)))
        return report


def check_eula_refusal(result):
    require(result.returncode != 0 and re.findall(r'error (WIX\d+):', result.stdout) == ['WIX7015']
            and 'OSMF' in result.stdout, 'Unexpected SDK 7 command result\n' + result.stdout)


def probe_seven(sources, dotnet):
    """Stop at the unmodified command line's consent check. Never accept terms for the operator."""
    require(sys.platform == 'linux', 'Only the Linux diagnostic is defined')
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        env = dict(HOME=temp, TMPDIR=temp, DOTNET_ROOT=str(dotnet.resolve()), LANG='C.UTF-8',
                   DOTNET_CLI_HOME=temp, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1',
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1')
        front.stage(sources, work, seven=True)
        report = front.compile_managed(work, env, seven=True)
        banner = front.run(work, env, 'wix.dll', '--version').stdout.splitlines()
        require(banner[-1] == '7.0.1-ifw-test+642f1a0f', 'Unexpected CLI identification')
        (work / 'sample.wxs').write_text(front.SAMPLE)
        for arch in ARCHES:
            result = front.run(work, env, 'wix.dll', 'build', '-arch', arch, 'sample.wxs',
                               '-o', 'bin/sample.wixlib', check=False)
            check_eula_refusal(result)
            require(not (work / 'bin/sample.wixlib').exists(), 'Unexpected library output')
        report.update(version=banner[-1], sourceArchiveSha256=front.SEVEN_SOURCE, nativeSdkBuilt=False,
                      refused={arch: 'WIX7015' for arch in ARCHES})
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    compare = modes.add_parser('compare')
    for name in ('sdk_five', 'source_five', 'source_six', 'archives', 'dotnet'):
        compare.add_argument(name, type=Path)
    seven = modes.add_parser('seven')
    seven.add_argument('source_seven', type=Path)
    seven.add_argument('dotnet', type=Path)
    args = parser.parse_args()
    result = (probe_seven(args.source_seven, args.dotnet) if args.mode == 'seven'
              else probe(args.sdk_five, args.source_five, args.source_six, args.archives, args.dotnet))
    print(json.dumps(result, indent=2, sort_keys=True))
