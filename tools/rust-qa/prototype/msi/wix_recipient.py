"""Rehearse the e2845a6c direct CLI from selected texts. No restore, WiX execution or MSI binding."""
import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_sources as source
from inventory import require, sha, write
from license_review import encode

sdk = source.sdk
TEXTS = '1c4cdea2f957c260a0224ca4969cc0220332911d886b13bec1be1380670cf00e'
SELECTION = 'e52099d7133a925ddc0265bb5a6331b2c5f8a57d08f1f7ae63d5373fb36fa4da'
MANIFEST = 'src/wix/wix/wix.exe.manifest'
LINUX_CLI = 'cff70cbeebe6dc57ccccf596824aeee040fcf6cb77ffcecbec4561359eac0793'
CONFIG = '2cc078dd1a2ea157fa74dc618ef618a43aa0b3bf7ccf4902cd2a36b1f16c07a3'
RETAIN = {'LICENSE.TXT', 'OSMFEULA.txt', 'notices/SimpleJson.txt', 'src/Directory.Build.props',
          source.CONFIG, MANIFEST, 'adapted/' + source.CONFIG, 'adapted/' + source.GENERATOR}


def include(name):
    """Keep the CLI source projects, including managed Core.Burn and Dtf.Resources."""
    if name in RETAIN:
        return True
    if name.endswith('.cs'):
        return any(name.startswith('src/' + project + '/') for project in sdk.front.PROJECTS)
    return name.endswith(('.cpp', '.h', '.vcxproj')) and any(
        name.startswith('src/' + project + '/') for project in sdk.native.PROJECTS.values())


def native_files(texts):
    selected = {}
    for key, project in sdk.native.PROJECTS.items():
        prefix = 'src/' + project + '/'
        selected.update({key + '/' + name[len(prefix):]: data for name, data in texts.items()
                         if name.startswith(prefix)})
    for project in sdk.native.PROJECTS:
        sdk.native.inputs(selected, project)
    return selected


def select(archives, texts, output):
    """Bind the smaller private selection to both original MSI receipts and the x64 CLI."""
    hashes, record = source.products(archives)
    with ZipFile(sdk.original(texts, TEXTS)) as z:
        origin = json.loads(z.read('selection.json'))
        files = {name: z.read(name) for name in z.namelist() if include(name)}
    source.check_texts(files)
    native = native_files(files)
    host = sdk.audit.host_files(record['package']['files'], 'x64')
    require(origin['msiSha256'] == hashes and origin['sdkSha256'] == record['package']['sha256']
            and sdk.binding.canonical(host) == sdk.binding.BINDER, 'Unexpected direct binder')
    report = dict(revision=source.REVISION, msiSha256=hashes, sourceRevision=sdk.WIX_REVISION,
                  originalSelectionSha256=TEXTS, originalHost=host, textFiles=len(files), nativeFiles=len(native),
                  bindings=record['managed']['bindings']['net472/x64'], distributionApproved=False)
    files['direct.json'] = encode(report)
    files['SHA256SUMS'] = ''.join(f'{sha(data)}  {name}\n' for name, data in sorted(files.items())).encode()
    write(output, files)
    require(sha(output.read_bytes()) == SELECTION, 'Changed direct binder selection')
    return dict(report, zipSha256=SELECTION)


def read_metadata(root, host, compiler, dotnet, folder):
    """Run only the repository metadata reader. No inspected assembly is loaded."""
    helper = Path(__file__).with_name('wix_sdk_refs.cs').resolve()
    refs = sorted((dotnet / 'packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0').glob('*.dll'))
    (root / 'refs.rsp').write_text(''.join(f'"-reference:{p}"\n' for p in refs), encoding='utf-8')
    subprocess.run([host, compiler, '-nologo', '-noconfig', '-nostdlib+', '-target:exe', '-out:refs.dll',
                    '@refs.rsp', helper], cwd=root, check=True, stdout=sys.stderr, timeout=120)
    options = dict(tfm='net10.0', framework=dict(name='Microsoft.NETCore.App', version='10.0.12'), rollForward='Disable')
    (root / 'refs.runtimeconfig.json').write_bytes(encode(dict(runtimeOptions=options)))
    return json.loads(subprocess.check_output([host, 'refs.dll', folder], cwd=root, timeout=60))


def confirm_bindings(metadata, external, expected):
    """Verify all assembly references against the original Windows metadata."""
    changed = sdk.redirects(metadata, external)
    require(len(metadata) == expected['count'] and changed == expected['newerLocalVersions']
            and sha(json.dumps(metadata, sort_keys=True).encode()) == expected['metadataSha256'],
            'Different CLI assembly identities or references')
    return changed


def redirect_config(config, expected, metadata, changes):
    """Require the retained upstream copyright and the original seven redirects together."""
    raw = config.read_bytes()
    sdk.apply_bindings(config, metadata, changes)
    redirects = config.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    restored = source.with_notice(raw, redirects)
    require(restored == expected, 'Unexpected CLI notices or redirects')
    config.write_bytes(restored)


def compare(actual, expected, windows_inputs, native):
    """Only permit the header correction and previously measured Linux support library differences."""
    original = dict(expected)
    if not native:
        original.pop('wixnative.exe')
    require(actual.keys() == original.keys(), 'Different direct binder layout')
    changed = sorted(name for name, value in actual.items() if original[name] != value)
    original['wix.exe.config'] = CONFIG
    if windows_inputs:
        require(actual == original, 'Changed Windows CLI or support file')
    else:
        require(sdk.binding.canonical(actual) == LINUX_CLI, 'Changed Linux reconstruction')
    return changed


def sdk_references(root, downloads, kit, folder, windows_support, expected):
    fx = sdk.framework.references(root, downloads, kit)
    tools = kit / 'Sdks/Microsoft.NET.Sdk/tools/net472'
    updates = [tools / f'System.{name}.dll' for name in ('Collections.Immutable', 'Reflection.Metadata', 'IO.Pipelines')]
    fx = [p for p in fx if p.name not in {u.name for u in updates}] + updates
    support = {p.name for p in updates} | {name + '.dll' for name in sdk.framework.LOCAL}
    for i, p in enumerate(fx):
        if p.parent in (root, tools):
            if windows_support and p.name in support:
                data = (windows_support / p.name).read_bytes()
                require(sha(data) == expected[p.name], 'Different Windows SDK support library ' + p.name)
                sdk.put(folder / p.name, data)
                fx[i] = folder / p.name
            else:
                sdk.put(folder / p.name, p.read_bytes())
    return fx


def managed(root, files, downloads, dotnet, folder, windows_support, expected, *, package_support=None):
    """Cross-compile the x64 Framework CLI without MSBuild tasks, DTF installer or Burn stub."""
    kit = dotnet / 'sdk/10.0.401'
    host = dotnet / ('dotnet.exe' if os.name == 'nt' else 'dotnet')
    compiler = kit / 'Roslyn/bincore/csc.dll'
    require(sha(compiler.read_bytes()) == (sdk.WINDOWS_CSC_SHA if os.name == 'nt' else sdk.front.CSC_SHA),
            'Unexpected Roslyn compiler')
    for name, data in files.items():
        if name.startswith('src/') and name.endswith('.cs'):
            sdk.put(root / name[4:], data)
    sdk.text.prepare(root)
    require((root / sdk.text.GENERATOR).read_bytes() == files['adapted/' + source.GENERATOR],
            'Different WiX database generator')
    sdk.put(root / 'wix.exe.manifest', files[MANIFEST])
    sdk.put(folder / 'wix.exe.config', files[source.CONFIG])
    if package_support is None:
        fx = sdk_references(root, downloads, kit, folder, windows_support, expected)
    else:
        import wix_nuget
        require(windows_support is None, 'Mixed CLI support sources')
        fx = wix_nuget.references(root, downloads, folder, package_support)
    std = ('api/wix/WixToolset.Data', 'wix/WixToolset.Core.Native', 'dtf/WixToolset.Dtf.Resources')
    projects = [p for p in sdk.front.PROJECTS if p not in std[1:]]
    (root / 'SomeVerInfo.cs').write_text(sdk.front.VERSION, encoding='utf-8')
    for target, marker, defines, group in (
        ('standard', '.NETStandard,Version=v2.0', 'NETSTANDARD,NETSTANDARD2_0', std),
        ('net472', '.NETFramework,Version=v4.7.2', 'NETFRAMEWORK,NET472', projects),
    ):
        (root / f'{target}.cs').write_text(
            f'[assembly: System.Runtime.Versioning.TargetFramework("{marker}")]\n'
            f'[assembly: System.Reflection.AssemblyCopyright("{sdk.COPYRIGHT}")]\n'
            '[assembly: System.Reflection.AssemblyProduct("WiX Dev Build")]\n'
            '[assembly: System.Reflection.AssemblyCompany("WiX Dev Build")]\n'
            '[assembly: System.Reflection.AssemblyFileVersion("6.0.2.0")]\n'
            '[assembly: System.Reflection.AssemblyVersion("6.0.2.0")]\n'
            f'[assembly: System.Reflection.AssemblyInformationalVersion("{sdk.VERSION}")]', encoding='utf-8')
        refs = [root / 'standard/netstandard.dll'] if target == 'standard' else fx
        if target == 'net472':
            refs.extend(root / 'standard' / (Path(p).name + '.dll') for p in std[1:])
        for project in group:
            name = Path(project).name
            # Match the order of the Windows binder build on either host. Order affects PE hashes.
            paths = sorted((p.relative_to(root) for p in (root / project).rglob('*.cs')), key=PureWindowsPath)
            require(paths, 'Missing CLI sources for ' + project)
            if name in ('WixToolset.Core', 'WixToolset.Core.Burn'):
                paths.append(Path('SomeVerInfo.cs'))
            image = root / target / (name + '.dll')
            opts = ['-platform:anycpu', '-target:library']
            if name == 'wix':
                image = root / target / 'x64/wix.exe'
                opts = ['-platform:x64', '-target:exe', '-win32manifest:wix.exe.manifest']
            image.parent.mkdir(exist_ok=True, parents=True)
            args = ['-nostdlib+', '-deterministic+', '-optimize+', *opts, '-out:' + str(image),
                    '-define:' + defines, *('-reference:' + str(p) for p in refs), *paths, target + '.cs']
            (root / 'build.rsp').write_text(''.join(f'"{arg}"\n' for arg in args), encoding='utf-8')
            subprocess.run([host, compiler, '-nologo', '-noconfig', '@build.rsp'], cwd=root,
                           check=True, stdout=sys.stderr, timeout=120)
            data = image.read_bytes()
            require(sdk.COPYRIGHT.encode() in data and marker.encode() in data, 'Missing CLI attribution or target')
            if name == 'wix':
                sdk.framework.check_executable(data, 'x64', files[MANIFEST])
            else:
                refs.append(image)
            if target == 'net472' or project in std[1:]:
                sdk.put(folder / image.name, data)
    return read_metadata(root, host, compiler, dotnet, folder)


def trial(selection, downloads, dotnet, windows_support=None):
    """Use only the pinned projection and provisioned tools. Discard all compiled files."""
    with ZipFile(sdk.original(selection, SELECTION)) as z:
        report = json.loads(z.read('direct.json'))
        files = {name: z.read(name) for name in z.namelist() if include(name)}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        folder = root / 'cli'
        metadata = managed(root, files, downloads, dotnet.resolve(), folder, windows_support, report['originalHost'])
        # Support assemblies can reference framework libraries outside our compile-time subset.
        package, = (name for name in sdk.framework.PACKAGES if name.startswith('microsoft.netframework.'))
        with ZipFile(sdk.original(downloads / (package + '.nupkg'), sdk.framework.PACKAGES[package])) as z:
            external = {Path(p).stem for p in z.namelist()
                        if p.startswith('build/.NETFramework/v4.7.2/') and p.endswith('.dll')}
        changes = confirm_bindings(metadata, external, report['bindings'])
        redirect_config(folder / 'wix.exe.config', files['adapted/' + source.CONFIG], metadata, changes)
        if os.name == 'nt':
            env = sdk.native.compiler_environment(os.environ)
            paths = sdk.native.tools(env, 'x64')
            stage = root / 'helper'
            sdk.native.build(native_files(files), 'x64', paths, env, stage)
            sdk.put(folder / 'wixnative.exe', (stage / 'wixnative/wixnative.exe').read_bytes())
        actual = {f.name: sha(f.read_bytes()) for f in folder.iterdir()}
        native = os.name == 'nt'
        changed = compare(actual, report['originalHost'], native or windows_support is not None, native)
        return dict(revision=source.REVISION, selectionSha256=SELECTION, cliFiles=actual, changed=changed,
                    missing=[] if native else ['wixnative.exe'], bindings=report['bindings'], wixExecuted=False,
                    msiBuilt=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode, fields in [('select', ('archives', 'texts', 'output')), ('trial', ('selection', 'downloads', 'dotnet'))]:
        command = modes.add_parser(mode)
        for field in fields:
            command.add_argument(field, type=Path)
        if mode == 'trial':
            command.add_argument('--windows-support', type=Path, help='Windows .NET SDK net472 support folder')
    args = vars(parser.parse_args())
    result = (select if args.pop('mode') == 'select' else trial)(**args)
    print(encode(result).decode(), end='')
