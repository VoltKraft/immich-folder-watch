"""Reproduce WiX database text in two authenticated MSIs and test an isolated pre-bind alternative."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_source_probe as front
from license_review import encode
from wix_license import ARCHES, MS_RL, ROOT, WIX_REVISION, WIX_SOURCE, original, require, sha

PRODUCT = '35097ab0763ca096a4f72f31693caed26507bf6c'
GENERATOR = 'wix/WixToolset.Core.WindowsInstaller/Bind/GenerateDatabaseCommand.cs'
DEFINITIONS = 'api/wix/WixToolset.Data/WindowsInstaller/WindowsInstallerTableDefinitions.cs'
COMPILER = 'wix/WixToolset.Core/Compiler_Package.cs'
NOTICE = 'Immich Folder Watch private setup'
PROBE = Path(__file__).with_name('wix_validation.cs')


def rows(text):
    """Preserve empty IDT columns, including an empty Description."""
    result = {}
    for line in text.splitlines():
        fields = line.split('\t')
        key = tuple(fields[:2])
        require(len(fields) == 10 and all(key) and key not in result, 'Invalid validation row')
        result[key] = fields[2:]
    require(result, 'Empty validation table')
    return result


def compare(actual, generated, omit):
    require(generated.keys() == actual.keys(), 'Different column inventory')
    for key, fields in actual.items():
        expected = fields[:-1] + [''] if omit else fields
        require(generated[key] == expected, 'Changed column definition ' + '.'.join(key))


def variant(source):
    """Change one assignment in a disposable copy. Keep the validation constraints intact."""
    select = b'row[9] = columnDef.Description;'
    require(source.count(select) == 1, 'Review changed WiX generator')
    return source.replace(select, b'row[9] = null;')


def export(msi, table):
    data = subprocess.check_output(['msiinfo', 'export', msi, table], timeout=30)
    header, types, key, values = data.decode('utf-8').split('\n', 3)
    require(key.split('\t')[0] == table, 'Wrong table export')
    return values


def readback(archives, work, arch, manifest):
    name = f'private-rust-msi-{ARCHES[arch]}-{PRODUCT}.zip'
    with ZipFile(original(archives / name, manifest[name])) as package:
        facts = json.loads(package.read('build.json'))
        data = package.read('prototype.msi')
    require(facts['sourceBinder']['sourceSha256'] == WIX_SOURCE and facts['architecture'] == arch
            and facts['revision'] == PRODUCT and sha(data) == facts['sha256'] == facts['repeatedSha256'],
            'Different MSI or binder source')
    msi = work / (arch + '.msi')
    msi.write_bytes(data)
    actual = rows(export(msi, '_Validation'))
    summary = dict(line.split('\t', 1) for line in export(msi, '_SummaryInformation').splitlines())
    require(summary['18'] == facts['sourceBinder']['creator'] and summary['9'] == facts['packageCode'],
            'Different summary')
    return actual, summary, dict(msiSha256=sha(data), templateSha256=facts['templateSha256'],
                                 creator=summary['18'], commentSha256=sha(summary['6'].encode()))


def compile_probe(work, env):
    dotnet = Path(env['DOTNET_ROOT'])
    csc = dotnet / 'sdk/10.0.401/Roslyn/bincore/csc.dll'
    refs = sorted((dotnet / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
    front.run(work, env, csc, '-nologo', '-noconfig', '-nostdlib+', '-deterministic+', '-optimize+',
              '-target:exe', '-out:Validation.dll', *('-reference:' + str(p) for p in refs),
              '-reference:WixToolset.Data.dll', PROBE)
    (work / 'Validation.runtimeconfig.json').write_bytes((work / 'Probe.runtimeconfig.json').read_bytes())


def check_comment(work, env, arch, summary, omit):
    """Compare field 6 in WiX intermediate data. This fixture has no product files."""
    extra = f'<SummaryInformation Comments="{NOTICE}" />' if omit else ''
    fixture = ('<Wix xmlns="http://wixtoolset.org/schemas/v4/wxs">'
               f'<Package Name="{summary["3"]}" Manufacturer="VoltKraft" Version="0.2.2511" '
               'UpgradeCode="5CC2816A-E16B-505C-9063-12526ABF607F">'
               f'{extra}<Feature Id="Main" Title="IFW"/></Package></Wix>')
    (work / 'summary.wxs').write_text(fixture)
    output = 'bin/' + arch + '.wixlib'
    front.run(work, env, 'wix.dll', 'build', '-arch', arch, '-pdbtype', 'none', '-o', output, 'summary.wxs')
    with ZipFile(work / output) as library:
        section, = [s for s in json.loads(library.read('wix-ir.json'))['sections'] if s['type'] == 'package']
    comment, = [s['fields'][1]['data'] for s in section['symbols']
                if s['type'] == 'SummaryInformation' and s['fields'][0]['data'] == 6]
    require(comment == (NOTICE if omit else summary['6']) and NOTICE != summary['6'], 'Different summary comment')


def source_trial(work, sources, dotnet, actual, summaries, omit):
    """Execute only the managed compiler and table generator on Linux."""
    work.mkdir()
    env = dict(HOME=str(work), TMPDIR=str(work), DOTNET_ROOT=str(dotnet.resolve()), LANG='C.UTF-8',
               DOTNET_CLI_HOME=str(work), DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1',
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1', DOTNET_PROCESSOR_COUNT='2')
    front.stage(sources, work)
    generator = work / GENERATOR
    if omit:
        generator.write_bytes(variant(generator.read_bytes()))
    report = front.compile_managed(work, env)
    compile_probe(work, env)
    tables = sorted({key[0] for key in actual})
    generated = rows(front.run(work, env, 'Validation.dll', *tables).stdout)
    compare(actual, generated, omit)
    for arch, summary in summaries.items():
        check_comment(work, env, arch, summary, omit)
    return dict(generatorSha256=sha(generator.read_bytes()), compilerSha256=report['compilerSha256'],
                tables=tables, rowCount=len(generated), descriptions=sum(bool(x[-1]) for x in generated.values()),
                rowsSha256=sha(encode([list(k) + v for k, v in sorted(generated.items())])),
                summaryComments='project' if omit else 'default')


def review(archives, sources, dotnet):
    require(sys.platform == 'linux', 'Only the Linux diagnostic is defined')
    manifest = {n: h for h, n in (line.split() for line in
                (ROOT / f'docs/rust/candidate-{PRODUCT[:8]}.sha256').read_text().splitlines())}
    with tarfile.open(fileobj=original(sources, WIX_SOURCE), mode='r:gz') as archive:
        hashes = {n: sha(archive.extractfile(f'wix-{WIX_REVISION}/{n}').read()) for n in
                  ['LICENSE.TXT', 'src/' + DEFINITIONS, 'src/' + COMPILER, 'src/' + GENERATOR]}
    require(hashes['LICENSE.TXT'] == MS_RL, 'Different WiX terms')
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        tables, summaries, targets = {}, {}, {}
        for arch in ARCHES:
            tables[arch], summaries[arch], targets[arch] = readback(archives, work, arch, manifest)
        actual = tables['x64']
        compare(actual, tables['arm64'], False)
        baseline = source_trial(work / 'original', sources, dotnet, actual, summaries, False)
        control = source_trial(work / 'control', sources, dotnet, actual, summaries, True)
        descriptions = {v[-1] for v in actual.values() if v[-1]}
        require(len(actual) == 106 and len(descriptions) == 88 and baseline['descriptions'] == 104
                and control['descriptions'] == 0, 'Review validation text coverage')
        return dict(revision=PRODUCT, targets=targets, wixRevision=WIX_REVISION, sourceSha256=WIX_SOURCE,
                    sourceFiles=hashes, sourceLicense='MS-RL', probeSha256=sha(PROBE.read_bytes()),
                    original=baseline, preBindControl=control, distinctDescriptions=len(descriptions),
                    nativeBinding=False, licenseConcluded='NOASSERTION', distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('archives', 'sources', 'dotnet'):
        parser.add_argument(argument, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
