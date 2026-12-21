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


def fixtures(root, folder, original):
    require(os.name == 'nt' and platform.machine().lower() == 'amd64', 'Local Windows x64 VM required')
    results = {}
    for arch in ('x64', 'arm64'):
        attempts = []
        for n in ('1', '2'):
            check(inventory(folder), original)
            attempts.append(binding.compile_one(root / (arch + n), arch, folder, BINDER))
        require(attempts[0] == attempts[1], 'Different synthetic packages for ' + arch)
        results[arch] = dict(attempts[0], repeatedSha256=attempts[1]['sha256'])
    check(inventory(folder), original)
    return results


def trial(selection, helper, downloads, dotnet, windows_support, bind_fixtures=False):
    with ZipFile(sdk.original(selection, cli.SELECTION)) as z:
        report = json.loads(z.read('direct.json'))
        files = {k: z.read(k) for k in z.namelist() if cli.include(k)}
    original = report['originalHost']
    image = sdk.original(helper, native.IMAGE).read()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        folder = root / 'cli'
        metadata = cli.managed(root, files, downloads, dotnet.resolve(), folder, windows_support, original)
        package, = (name for name in sdk.framework.PACKAGES if name.startswith('microsoft.netframework.'))
        with ZipFile(sdk.original(downloads / (package + '.nupkg'), sdk.framework.PACKAGES[package])) as z:
            external = {Path(p).stem for p in z.namelist()
                        if p.startswith('build/.NETFramework/v4.7.2/') and p.endswith('.dll')}
        redirects = cli.confirm_bindings(metadata, external, report['bindings'])
        cli.redirect_config(folder / 'wix.exe.config', files['adapted/' + cli.source.CONFIG], metadata, redirects)
        sdk.put(folder / 'wixnative.exe', image)
        host = inventory(folder)
        changed = check(host, original)
        results = fixtures(root, folder, original) if bind_fixtures else {}
        return dict(compilerSha256=BINDER, cliFiles=host, changed=changed, targets=results,
                    wixExecuted=bind_fixtures, installed=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('selection', 'helper', 'downloads', 'dotnet', 'windows_support'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--bind-fixtures', action='store_true', help='Local offline Windows x64 VM only')
    sys.stdout.buffer.write(encode(trial(**vars(parser.parse_args()))))
