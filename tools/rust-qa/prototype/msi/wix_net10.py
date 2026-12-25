"""Trial a direct WiX 6.0.2 CLI with no package restore, extension cache or copied SDK libraries."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_mingw_cli as combined
from inventory import require, sha, write
from license_review import encode

cli = combined.cli
sdk = cli.sdk
binding = sdk.binding
front = sdk.front
PROGRAM = 'wix/wix/Program.cs'
VALIDATOR = '2470d2070d240372623969a1f2ced622de33196c15f70bbafbeb64ed283d6592'
OMIT = 'wix/WixToolset.Core.ExtensionCache'
REFS = '31cd8f732d759cb2aaf9c65bbe3775d251c4fc4d3b34ccfe39625353d0ecf000'
METADATA = '09bb017eae402734f559cd6e24fc1d02daaad2951c4d87072fcc614616094a03'
CLI = '09d8109002777f84fab9513f92bfa3edbe5e72495b0f4a10f169a32f4ad64fb5'
LINUX_CORE = '3406409a6883a40879372abfbc2cdff8ecbdb71a1aaafd96b321e235aac27bfb'
SOURCE_MANIFEST = 'c3db717dad9c54deef969e90635481dab384b47a3ed157067fab89e7833c083f'
LINUX_MANIFEST = 'affe378a02c1942ba6916821bce45847d3c8e81549a423cbc13d77ed5c3591a0'
IR = {'x64': 'c823b2ab849f661d4e03349f378a8f616dd1f1b0d1731a0f6b4ac0c40032a234',
      'arm64': 'cb47ec822b374b10c4a08afe6e20985e0f7d4f7fc505e0e3949984c6d005ea19'}
ATTRIBUTES = f"""[assembly: System.Runtime.Versioning.TargetFramework(".NETCoreApp,Version=v10.0")]
[assembly: System.Reflection.AssemblyCopyright("{sdk.COPYRIGHT}")]
[assembly: System.Reflection.AssemblyProduct("WiX Dev Build")]
[assembly: System.Reflection.AssemblyCompany("WiX Dev Build")]
[assembly: System.Reflection.AssemblyFileVersion("6.0.2.0")]
[assembly: System.Reflection.AssemblyVersion("6.0.2.0")]
[assembly: System.Reflection.AssemblyInformationalVersion("{sdk.VERSION}")]
"""


def without_cache(data):
    for clause in (b'using WixToolset.Core.ExtensionCache;', b'.AddExtensionCacheManager()'):
        data, count = re.subn(rb'(?m)^ *' + re.escape(clause) + rb'\n', b'', data)
        require(count == 1, 'Different extension cache registration')
    return data


def prepare(selection, root):
    with ZipFile(sdk.original(selection, cli.SELECTION)) as z:
        for name in z.namelist():
            if name.startswith('src/') and name.endswith('.cs') and not name.startswith('src/' + OMIT + '/'):
                data = z.read(name)
                if name == 'src/' + PROGRAM:
                    data = without_cache(data)
                sdk.put(root / name[4:], data)
        sdk.text.prepare(root)
        require((root / sdk.text.GENERATOR).read_bytes() == z.read('adapted/' + cli.source.GENERATOR),
                'Different database generator')
    sdk.put(root / 'SomeVerInfo.cs', front.VERSION.encode())
    sdk.put(root / 'Attributes.cs', ATTRIBUTES.encode())


def compile_managed(root, folder, dotnet):
    host = dotnet / ('dotnet.exe' if os.name == 'nt' else 'dotnet')
    compiler = dotnet / 'sdk/10.0.401/Roslyn/bincore/csc.dll'
    sdk.original(compiler, sdk.WINDOWS_CSC_SHA if os.name == 'nt' else front.CSC_SHA)
    refs = sorted((dotnet / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'), key=lambda p: p.name)
    trace = ''.join(f'{sha(p.read_bytes())}  {p.name}\n' for p in refs)
    require(sha(trace.encode()) == REFS, 'Unexpected .NET reference pack')
    framework = {p.stem for p in refs}
    warnings = Counter()
    folder.mkdir()
    for project in front.PROJECTS:
        if project == OMIT:
            continue
        name = Path(project).name
        files = sorted(p.relative_to(root).as_posix() for p in (root / project).rglob('*.cs'))
        require(files, 'Missing ' + project)
        if name in ('WixToolset.Core', 'WixToolset.Core.Burn'):
            files.append('SomeVerInfo.cs')
        kind = 'exe' if name == 'wix' else 'library'
        dest = folder / (name + '.dll')
        args = ['-nostdlib+', '-deterministic+', '-optimize+', '-platform:anycpu', '-target:' + kind,
                '-define:NETCOREAPP,NET,NET10_0,NET6_0_OR_GREATER', '-out:' + str(dest),
                *('-reference:' + str(p) for p in refs), *files, 'Attributes.cs']
        if name == 'WixToolset.Core':
            core_args = args
        warnings.update(compile_one(root, host, compiler, args))
        refs.append(dest)
    runtime = dict(tfm='net10.0', framework=dict(name='Microsoft.NETCore.App', version='10.0.12'), rollForward='Disable')
    sdk.put(folder / 'wix.runtimeconfig.json', encode(dict(runtimeOptions=runtime)))
    metadata = cli.read_metadata(root, host, compiler, dotnet, folder)
    missing = {n for item in metadata.values() for n in item['refs'] if n not in framework and n not in metadata}
    require(not missing, str(missing))
    require(len(metadata) == 10 and binding.canonical(metadata) == METADATA, 'Changed CLI dependencies')
    return host, compiler, core_args, dict(warnings)


def compile_one(root, host, compiler, args):
    (root / 'build.rsp').write_bytes(''.join(f'"{v}"\n' for v in args).encode())
    result = subprocess.run([host, compiler, '-nologo', '-noconfig', '@build.rsp'], cwd=root,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
    require(result.returncode == 0, result.stdout[-2200:])
    return Counter(re.findall(r'warning (\w+):', result.stdout))


def linux_paths(root):
    """Only on Linux, handle Windows separators and the two single-component fixture directories."""
    edits = [
        ('Compiler.cs', b'Path.GetFileName(source);', rb"""Path.GetFileName(source.Replace('\\', '/'));"""),
        ('ExtensibilityServices/BundleValidator.cs', b'const string root = @"C:\\";', rb"""const string root = "/ifw/";
            if (relativePath == "." || relativePath == ".." || String.IsNullOrEmpty(relativePath)
                || relativePath.IndexOfAny(new[] { '/', '\\', ':' }) >= 0)
            {
@diagnostic@
            }""")]
    pending = []
    for name, before, after in edits:
        path = root / 'wix/WixToolset.Core' / name
        source = path.read_bytes()
        require(source.count(before) == 1, 'Changed Linux path handling')
        if path.name == 'BundleValidator.cs':
            # Reuse lines 170-171 from the authenticated MS-RL source in the private build only.
            require(sha(source) == VALIDATOR, 'Different BundleValidator.cs')
            diagnostic = b''.join(b'    ' + line for line in source.splitlines(keepends=True)[169:171])
            after = after.replace(b'@diagnostic@\n', diagnostic)
        pending.append((path, source.replace(before, after)))
    for path, data in pending:
        path.write_bytes(data)


def verify_ir(ir, template, arch):
    """Drop only the transient library ID and the checked absolute path, keeping line numbers."""
    require(re.fullmatch(r'[a-zA-Z0-9_.]{22}', ir.pop('id', '')), 'Different library identifier')
    counts = Counter()
    for section in ir['sections']:
        for symbol in section['symbols']:
            require(symbol['ln'].pop('file') == str(template), 'Unexpected WiX source')
            counts[symbol['type']] += 1
    digest = binding.canonical(ir)
    require(digest == IR[arch], 'Changed compiled installer symbols for ' + arch + ': ' + digest)
    return dict(symbols=sum(counts.values()), files=counts['File'], upgrades=counts['Upgrade'],
                actions=counts['CustomAction'], sha256=digest)


def exercise(work, arch, host, folder, *, control=False, bind=False):
    require(not bind or os.name == 'nt', 'Local Windows x64 VM required for binding')
    facts, template = binding.fixture(work, arch, CLI)
    msi = work / 'prototype.msi'
    library = work / 'bin/template.wixlib'
    temp = work / 'temp'
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), WIX_EXTENSIONS=str(work / 'extensions'))
    args = [host, folder / 'wix.dll', 'build', '-arch', arch, '-pdbtype', 'none',
            '-d', 'ProcessGuard=process-guard.dll', '-d', 'EventMessages=' + binding.build.EVENT_DLL,
            '-d', 'Payload=files', '-d', 'Version=' + binding.VERSION, '-d', 'ProductCode=' + facts['product'],
            '-intermediateFolder', work / 'obj', '-o', msi if bind else library, template.name]
    result = subprocess.run(args, cwd=work, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=120)
    if control:
        return front.check_linux_boundary(result)
    require(result.returncode == 0, result.stdout[-2000:])
    if not bind:
        with ZipFile(library) as z:
            require(z.namelist() == ['wix-ir.json'], 'Unexpected embedded material')
            return verify_ir(json.loads(z.read('wix-ir.json')), template, arch)
    binding.build.normalize_summary(msi, facts['package'])
    binding.build.normalize_root_time(msi)
    facts.update(sha256=binding.build.digest(msi), tables=binding.readback(msi, facts))
    return facts


def reject_invalid(root, host, folder):
    """Invalid directory names must stay invalid in the Linux-only diagnostic."""
    errors = {}
    for index, name in enumerate(('..', 'parent/child', r'parent\child', 'C:root')):
        work = root / f'invalid-{index}'
        work.mkdir()
        (work / 'bad.wxs').write_text(
            '<Wix xmlns="http://wixtoolset.org/schemas/v4/wxs"><Fragment>'
            f'<StandardDirectory Id="ProgramFiles64Folder"><Directory Id="Bad" Name="{name}"/>'
            '</StandardDirectory></Fragment></Wix>', encoding='utf-8')
        output = work / 'bin/bad.wixlib'
        result = subprocess.run([host, folder / 'wix.dll', 'build', 'bad.wxs', '-o', output],
                                cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
        codes = re.findall(r'error (WIX\d+):', result.stdout)
        expected = 'WIX0346' if name in ('..', 'C:root') else 'WIX0389'
        require(result.returncode != 0 and codes == [expected] and not output.exists(), 'Unexpected directory check')
        errors[name] = codes
    return errors


def sources(root, selection):
    """Preserve exact compiler source files, generated attributes and separate attribution."""
    texts = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*.cs')}
    with ZipFile(sdk.original(selection, cli.SELECTION)) as z:
        for name in ('LICENSE.TXT', 'OSMFEULA.txt', 'notices/SimpleJson.txt'):
            texts[name] = z.read(name)
    cli.source.check_texts(texts)
    return texts


def check_layout(folder, expected):
    require(combined.inventory(folder) == expected, 'Different CLI layout')


def trial(selection, helper, dotnet, bind_fixtures=False, private_sources=None):
    windows = os.name == 'nt' and platform.machine().lower() == 'amd64'
    dotnet = dotnet.resolve()
    require(windows or (sys.platform == 'linux' and not bind_fixtures), 'Local Windows x64 VM required for binding')
    image = sdk.original(helper, combined.native.IMAGE).read()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        folder = root / 'cli'
        prepare(selection, root)
        texts = sources(root, selection)
        host, compiler, args, warnings = compile_managed(root, folder, dotnet)
        sdk.put(folder / 'wixnative.exe', image)
        files = combined.inventory(folder)
        require(binding.canonical(files) == CLI, 'Different .NET 10 compiler')
        expected = files.copy()
        controls, invalid = {}, {}
        if not windows:
            for arch in IR:
                controls[arch] = exercise(root / ('control-' + arch), arch, host, folder, control=True)
            linux_paths(root)
            compile_one(root, host, compiler, args)
            expected['WixToolset.Core.dll'] = LINUX_CORE
            check_layout(folder, expected)
            invalid = reject_invalid(root, host, folder)
            for name in ('Compiler.cs', 'ExtensibilityServices/BundleValidator.cs'):
                path = 'wix/WixToolset.Core/' + name
                texts['linux-diagnostic/' + path] = (root / path).read_bytes()
        results = {}
        for arch in IR:
            runs = []
            for number in ('1', '2'):
                check_layout(folder, expected)
                runs.append(exercise(root / (arch + number), arch, host, folder, bind=bind_fixtures))
            require(runs[0] == runs[1], 'Different repeated result for ' + arch)
            results[arch] = dict(runs[0], repeatedSha256=runs[1]['sha256'])
        check_layout(folder, expected)
        manifest = ''.join(f'{sha(raw)}  {k}\n' for k, raw in sorted(texts.items())).encode()
        require(sha(manifest) == (SOURCE_MANIFEST if windows else LINUX_MANIFEST), 'Different source manifest')
        if private_sources:
            write(private_sources, dict(texts, SHA256SUMS=manifest))
        return dict(texts=len(texts), sourceManifestSha256=sha(manifest), rejected=invalid,
                    compilerSha256=CLI, cliFiles=files, targets=results, metadataSha256=METADATA, referencesSha256=REFS,
                    warnings=warnings, linuxControl=controls, diagnosticCoreSha256=None if windows else LINUX_CORE,
                    msiBound=bind_fixtures, installed=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('selection', 'helper', 'dotnet'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--private-sources', type=Path, help='New private ZIP for checking adapted source inputs')
    parser.add_argument('--bind-fixtures', action='store_true', help='Only on the local offline Windows x64 VM')
    sys.stdout.buffer.write(encode(trial(**vars(parser.parse_args()))))
