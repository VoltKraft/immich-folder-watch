"""Rebuild only managed WiX components with an empty or regenerated DTF message table. Optional DTF tests on the local VM."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_sdk_notices as notices
import wix_upstream as upstream
from inventory import require, sha, write

sdk, cli, source = upstream.sdk, upstream.cli, upstream.source
offline = notices.offline
canonical = sdk.binding.canonical
ORIGINALS = '754425a1acf925b20bcd9ad8f3575802c640b73689b2ba4164bcddff0d31be4b'
NOTICE = '1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3'
EMPTY = 'a3237a994521c1904b0367691fdafc8b4b309371b845157bd149f27b53849d76'
MESSAGES = '82a682a5a264995dbcaae7562d76ae7abd9e8a6b2c1e8e15b7cea089faf0bb64'
RESTORED = '5bd6452df9025f25a41a908aabc1aad49daaafdd1aa8d36584a0c86f381ea769'
RESTORED_ASSEMBLY = 'dd0b4962c3a2db12ad657667801cdfa08724ec7bfc8d0bb83a8a646f85211779'
RESTORED_LAYOUT = '335a7535b0acc56cefb39136baed5345a08e4026d7fd8ed57ba98e18bff771c5'
DTF = 'WixToolset.Dtf.WindowsInstaller.dll'
ASSEMBLY = '15bc73a9b4bc4ecc88fdc296b009570c10308947e9c41522edd7dd6b1d3235df'
CORRECTED = '761cd4fe9d4d48fdea36db548f2473b8a4d2021d202c520580aaf9fdba3a8b4e'
MANAGED = '83ac3d7f55739391b3857c462b4b585187ea9b306e5311111b84e0425605c2a1'
WINDOWS_REFS = '962af2b390733bd109edd1b6aee3d21f35cda27cc5a27b84446b4bcdf908f28a'
DIRECT = '092be6f7ed767cc1edb7e604df085ea894f7a693be39dfbdebce9e9f7fdb3b53'
# Canonical maps from the original Linux managed control, excluding only the DTF output.
ASSEMBLIES = '5f6677a94ee1d979780f29a310c809584a1e1f31ff099bd5fdb5b5205648cfdc'
LAYOUT = '0799a4c7bdbe95c4d05817142645cfebcc423dfacd85656afc29983785f760b8'


def selected(name):
    if name in ('LICENSE.TXT', 'OSMFEULA.txt', 'src/Directory.Build.props', source.CONFIG, cli.MANIFEST):
        return True
    return (name.startswith('src/') and name.endswith('.cs')) or (
        name.startswith('src/' + sdk.SDK + '/') and name.endswith(('.props', '.targets', '.nuspec', '/README.md')))


def check_notice(archive):
    require(offline.digest(archive.with_name('SimpleJson.txt')) == NOTICE, 'Different SimpleJson notice')


def attach_notice(folder, output, data):
    require(sha(data) == NOTICE, 'Different SimpleJson notice')
    path = folder / 'SimpleJson.txt'
    sdk.put(path, data)
    try:
        os.link(path, output.with_name(path.name))
    except FileExistsError:
        check_notice(output)


def prepare(archive, selection, output):
    with ZipFile(sdk.original(selection, cli.TEXTS)) as index:
        paths = {k for k in index.namelist() if selected(k)}
        notice = index.read('notices/SimpleJson.txt')
    with tarfile.open(fileobj=sdk.original(archive, sdk.WIX_SOURCE), mode='r:gz') as tree:
        files = upstream.originals(tree, paths)
    return publish(files, notice, output)


def acquire(license_file, output):
    """Fetch the managed originals directly, without the DTF messages or operator archives."""
    import wix_git_texts

    require(not output.exists() and not output.is_symlink(), 'Expected a new private ZIP path')
    mit = sdk.original(license_file, upstream.MIT).read()
    with TemporaryDirectory(dir=output.parent) as folder:
        files = wix_git_texts.acquire(Path(folder), 'managed')
    header, marker, _ = files[upstream.SIMPLE].partition(b'// VERSION:')
    require(marker and b'The Outercurve Foundation' in header, 'Missing SimpleJson attribution')
    body = mit[mit.index(b'Permission is hereby granted'):]
    result = publish(files, header + body.replace(b'\n', b'\r\n'), output)
    return dict(result, revision=wix_git_texts.REVISION, distinctBlobs=len(set(files.values())),
                simpleJson=NOTICE, distributionApproved=False, independentRecipient=False, sdkBuilt=False)


def validate(files):
    source.check_texts(files)
    require(len(files) == 787 and all(map(selected, files)), 'Unexpected WiX input')


def publish(files, notice, output):
    validate(files)
    with TemporaryDirectory(dir=output.parent) as folder:
        path = Path(folder) / 'inputs.zip'
        write(path, files)
        require(sha(path.read_bytes()) == ORIGINALS, 'Unexpected managed source selection')
        attach_notice(Path(folder), output, notice)
        os.link(path, output)
    return dict(texts=len(files), sha256=ORIGINALS)


def restored_table(text):
    require(sha(text) == MESSAGES, 'Different DTF message source')
    count, table = source.error_table(text)
    require(count == 396 and sha(table) == RESTORED, 'Different regenerated DTF table')
    return table


def stage(originals, root, messages=None):
    with ZipFile(sdk.original(originals, ORIGINALS)) as archive:
        check_notice(originals)
        files = {k: archive.read(k) for k in archive.namelist()}
    validate(files)
    layout = root / 'layout'
    for name, raw in files.items():
        if name.endswith('.cs'):
            sdk.put(root / name.removeprefix('src/'), raw)
        elif name.startswith('src/' + sdk.SDK + '/') and name.endswith(('.props', '.targets')):
            path = Path(name).relative_to(Path('src') / sdk.SDK)
            if path.parts[0] == 'build':
                path = Path('build') / (sdk.ID + '.targets')
            sdk.put(layout / path, sdk.expand(raw) if name == source.PROPS else raw)
        elif name in ('LICENSE.TXT', 'OSMFEULA.txt') or name.endswith(('.nuspec', '/README.md')):
            sdk.put(layout / 'upstream' / (Path(name).name + ('.txt' if name.endswith('.nuspec') else '')), raw)
    sdk.text.prepare(root)
    sdk.put(root / 'wix.exe.config', files[source.CONFIG])
    sdk.put(root / 'wix.exe.manifest', files[cli.MANIFEST])
    if messages is None:
        count, table = source.error_table(b'')
        require(count == 0 and sha(table) == EMPTY, 'Unexpected empty resource')
    else:
        text = messages.read_bytes()
        table = restored_table(text)
        sdk.put(root / 'Errors.txt', text)
    sdk.put(root / 'Errors.resources', table)
    return files[source.CONFIG]


def sdk_notices(inputs, layout):
    """Use only the two pinned local Windows SDK notice ranges and six original packages."""
    spans = {}
    for version, (start, _, _, end, size, expected, _) in sdk.SDK_TEXTS.items():
        url = f'https://builds.dotnet.microsoft.com/dotnet/Sdk/{version}/dotnet-sdk-{version}-win-x64.zip'
        spans[url, f'bytes={start}-{end}'] = version + '.range', expected, f'bytes {start}-{end}/{size}'
    names = {filename for _, filename, _ in offline.packages(sdk)} | {v[0] for v in spans.values()}
    require({p.name for p in inputs.iterdir()} == names, 'Expected exactly eight support inputs')

    def read(request, *, timeout):
        name, expected, span = spans.pop((request.full_url, request.get_header('Range')))
        result = sdk.original(inputs / name, expected)
        result.status = 206
        result.headers = {'Content-Range': span}
        return result

    with patch.object(sdk, 'urlopen', read):
        sdk.notices(inputs, layout)
    require(not spans, 'Missing SDK notice reads')


def compare(report, files, references=offline.CROSS_REFERENCES, *, restored=False):
    assemblies = report['assemblies'].copy()
    changed = assemblies.pop('standard/' + DTF)['sha256']
    require(changed == (RESTORED_ASSEMBLY if restored else ASSEMBLY), 'Different DTF assembly')
    require(len(assemblies) == 25 and canonical(assemblies) == ASSEMBLIES, 'Other managed outputs changed')
    require(canonical(report['references']) == references
            and canonical(report['bindings']) == offline.BINDINGS, 'Different references or bindings')
    rest = files.copy()
    for target in ('net6.0', 'net472'):
        require(rest.pop('tools/' + target + '/' + DTF, None) == changed, 'Missing or different DTF copy')
    require(len(rest) == 159 and canonical(rest) == LAYOUT, 'Different managed layout')
    return changed


def check_resources(root, dotnet, *, restored=False):
    """Compile a metadata reader with the same references as the pinned SDK inspection tool."""
    host = dotnet / ('dotnet.exe' if os.name == 'nt' else 'dotnet')
    compiler = dotnet / 'sdk/10.0.401/Roslyn/bincore/csc.dll'
    helper = Path(__file__).with_name('wix_dtf_resources.cs').resolve()
    subprocess.run([host, compiler, '-nologo', '-noconfig', '-nostdlib+', '-target:exe', '-out:check.dll',
                    '@refs.rsp', helper], cwd=root, check=True, stdout=sys.stderr, timeout=120)
    sdk.put(root / 'check.runtimeconfig.json', (root / 'refs.runtimeconfig.json').read_bytes())
    args = [host, 'check.dll', root / 'standard' / DTF, root / 'Errors.resources']
    if restored:
        args.append(root / 'Errors.txt')
    subprocess.run(args, cwd=root, check=True, timeout=60)


def check_direct(files, *, restored=False):
    require(canonical(files) == (RESTORED_LAYOUT if restored else CORRECTED), 'Different corrected managed layout')
    prefix = 'tools/net472/x64/'
    host = {k.removeprefix(prefix): v for k, v in files.items() if k.startswith(prefix)}
    reference = json.load(sdk.original(upstream.REFERENCE, upstream.PIN))['originalHost']
    reference.pop('wixnative.exe')
    reference['wix.exe.config'] = cli.CONFIG
    require(len(host) == 33 and host == reference, 'Different corrected x64 CLI')
    return host


def compare_direct(managed, direct):
    report = json.load(sdk.original(managed, MANAGED))
    alternative = json.load(sdk.original(direct, DIRECT))['cliFiles']
    alternative.pop('wixnative.exe')
    require(report['cliFiles'] == alternative and len(alternative) == 33, 'Direct and SDK-based x64 CLI files differ')
    return dict(matched=len(alternative), excluded='wixnative.exe', independentRecipient=False)


def build(originals, inputs, windows, linux, framework, *, messages=None):
    require(sys.platform == 'linux', 'Use the Linux managed comparison host')
    for name, expected in offline.FRAMEWORK.items():
        require(offline.digest(framework / name) == expected, 'Different framework reference')
    return managed_trial(originals, inputs, windows, linux, framework, messages=messages)


def build_sdk(originals, inputs, windows, linux):
    return linux_trial(originals, inputs, windows, linux, None)


def restore_sdk(originals, inputs, windows, linux, messages):
    return linux_trial(originals, inputs, windows, linux, messages)


def linux_trial(originals, inputs, windows, linux, messages):
    """Use the verified Linux reference pair without separate MSBuild packages."""
    from wix_sdk_selected import LINUX_REFS, LINUX_REFERENCE_MAP

    with patch.multiple(offline, FRAMEWORK=LINUX_REFS, CROSS_REFERENCES=LINUX_REFERENCE_MAP):
        result = build(originals, inputs, windows, linux, linux / 'sdk/10.0.401/ref', messages=messages)
    print('Linux SDK reference map SHA-256', LINUX_REFERENCE_MAP, file=sys.stderr)
    return result


def guest(originals, inputs, dotnet, vs, pwsh):
    require(sys.platform == 'win32', 'Only the disconnected Windows x64 VM')
    from offline_msi_private import check_guest
    check_guest()
    desktop = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    return managed_trial(originals, inputs, dotnet, dotnet, vs / 'MSBuild/Current/Bin', (desktop, pwsh))


def managed_trial(originals, inputs, windows, host, framework, shells=(), *, messages=None):
    restored = messages is not None
    require(not restored or not shells, 'Regenerated messages are for offline comparison only')
    with TemporaryDirectory() as temp:
        root = Path(temp)
        layout = root / 'layout'
        config = stage(originals, root, messages)
        sdk_notices(inputs, layout)
        if not shells:
            sdk.put(root / 'default.manifest', offline.default_manifest(windows))
        report = sdk.compile_managed(root, inputs, host, windows, framework, layout, binder=True)

        def inventory():
            return {p.relative_to(layout).as_posix(): offline.digest(p) for p in layout.rglob('*') if p.is_file()}

        files = inventory()
        changed = compare(report, files, WINDOWS_REFS if shells else offline.CROSS_REFERENCES, restored=restored)
        check_resources(root, host, restored=restored)
        notices.restore(layout, config)
        corrected = inventory()
        require({k for k in files if files[k] != corrected[k]} == set(notices.CONFIGS), 'Unexpected notice changes')
        result = dict(originals=ORIGINALS, cliFiles=check_direct(corrected, restored=restored),
                      dtf=changed, unchangedAssemblies=25, unchangedPathsBeforeNoticeRepair=159,
                      correctedLayout=canonical(corrected), sdkBuilt=False, independentRecipient=False,
                      productMsiBuilt=False, distributionApproved=False)
        if restored:
            result.update(messageSource=MESSAGES, restoredResource=RESTORED, verifiedMessages=396)
        else:
            result['emptyResource'] = EMPTY
        if shells:
            script = Path(__file__).with_name('wix_dtf_guest.ps1').resolve()
            observations = []
            for shell, target, major in zip(shells, ('net472', 'net6.0'), ('5.', '7.'), strict=True):
                image = layout / 'tools' / target / DTF
                raw = subprocess.check_output([shell, '-NoProfile', '-NonInteractive', '-File', script, image],
                                              cwd=root, timeout=90)
                obs = json.loads(raw)
                require(obs['hostVersion'].startswith(major) and obs['lookups'] == 6 and obs['rejected'] is True,
                        'Unexpected DTF test result')
                observations.append(obs)
            result['windowsLookups'] = observations
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for func, names in [(prepare, 'archive selection output'), (acquire, 'license_file output'),
                        (build, 'originals inputs windows linux framework'), (build_sdk, 'originals inputs windows linux'),
                        (restore_sdk, 'originals inputs windows linux messages'),
                        (guest, 'originals inputs dotnet vs pwsh'), (compare_direct, 'managed direct')]:
        command = commands.add_parser(func.__name__)
        command.set_defaults(run=func)
        for key in names.split():
            command.add_argument(key, type=Path)
    args = vars(parser.parse_args())
    run = args.pop('run')
    print(json.dumps(run(**{k: v.absolute() for k, v in args.items()}), indent=2, sort_keys=True))
