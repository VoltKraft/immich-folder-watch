"""Reconstruct the private alternative binder. Optional inert fixture binding on the local Windows VM."""
import argparse
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_mingw as native
from inventory import require, sha
from license_review import encode

cli = native.cli
sdk = cli.sdk
binding = sdk.binding
BINDER = 'cc284cc87d3df627faaba9fc66cf1051a191ccbe43f207a5f11d44130627089d'


def check(host, original):
    require(binding.canonical(original) == binding.BINDER, 'Unexpected original compiler')
    expected = dict(original, **{'wixnative.exe': native.IMAGE, 'wix.exe.config': cli.CONFIG})
    require(host == expected and binding.canonical(host) == BINDER, 'Unexpected alternative compiler')
    return sorted(k for k in host if host[k] != original[k])


def inventory(folder):
    return {path.name: sha(path.read_bytes()) for path in folder.iterdir()}


def fixtures(root, folder, original, expected_digest=BINDER):
    require(os.name == 'nt' and platform.machine().lower() == 'amd64', 'Local Windows x64 VM required')

    def verify():
        host = inventory(folder)
        if expected_digest == BINDER:
            check(host, original)
        else:
            import wix_nuget
            require(expected_digest == wix_nuget.COMPILER and binding.canonical(host) == expected_digest,
                    'Unexpected NuGet compiler')

    results = {}
    for arch in ('x64', 'arm64'):
        attempts = []
        for n in ('1', '2'):
            verify()
            attempts.append(binding.compile_one(root / (arch + n), arch, folder, expected_digest))
        require(attempts[0] == attempts[1], 'Different synthetic packages for ' + arch)
        results[arch] = dict(attempts[0], repeatedSha256=attempts[1]['sha256'])
    verify()
    return results


def trial(selection, helper, downloads, dotnet, windows_support=None, bind_fixtures=False, nuget_support=None):
    require((windows_support is None) != (nuget_support is None), 'Select exactly one support source')
    with ZipFile(sdk.original(selection, cli.SELECTION)) as z:
        report = json.loads(z.read('direct.json'))
        files = {k: z.read(k) for k in z.namelist() if cli.include(k)}
    original = report['originalHost']
    image = sdk.original(helper, native.IMAGE).read()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        folder = root / 'cli'
        libraries, digest = None, BINDER
        bindings = report['bindings']
        if nuget_support is not None:
            import wix_nuget
            libraries, _, review = wix_nuget.review(nuget_support, downloads, original)
            expected = {**original, **{name: sha(raw) for name, raw in libraries.items()}}
            bindings = dict(bindings, metadataSha256=wix_nuget.METADATA)
            digest = wix_nuget.COMPILER
        metadata = cli.managed(root, files, downloads, dotnet.resolve(), folder, windows_support, original,
                               package_support=libraries)
        package, = (name for name in sdk.framework.PACKAGES if name.startswith('microsoft.netframework.'))
        with ZipFile(sdk.original(downloads / (package + '.nupkg'), sdk.framework.PACKAGES[package])) as z:
            external = {Path(p).stem for p in z.namelist()
                        if p.startswith('build/.NETFramework/v4.7.2/') and p.endswith('.dll')}
        redirects = cli.confirm_bindings(metadata, external, bindings)
        cli.redirect_config(folder / 'wix.exe.config', files['adapted/' + cli.source.CONFIG], metadata, redirects)
        sdk.put(folder / 'wixnative.exe', image)
        host = inventory(folder)
        if nuget_support is None:
            changed = check(host, original)
        else:
            changed = wix_nuget.check(host, expected, original, native.IMAGE)
        results = fixtures(root, folder, original, digest) if bind_fixtures else {}
        receipt = dict(compilerSha256=digest, cliFiles=host, changed=changed, targets=results,
                       wixExecuted=bind_fixtures, installed=False, distributionApproved=False)
        if nuget_support is not None:
            receipt.update(supportReviewSha256=sha(review), bindings=bindings)
        return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('selection', 'helper', 'downloads', 'dotnet'):
        parser.add_argument(name, type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('windows_support', type=Path, nargs='?', help='Original Windows SDK support folder')
    source.add_argument('--nuget-support', type=Path, help='Stable support package and notice directory')
    parser.add_argument('--bind-fixtures', action='store_true', help='Local offline Windows x64 VM only')
    sys.stdout.buffer.write(encode(trial(**vars(parser.parse_args()))))
