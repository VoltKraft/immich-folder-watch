"""Offline NuGet support trial for the direct private WiX 6.0.2 CLI at e2845a6c."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import require, sha
from license_review import encode
import wix_recipient as cli

COMPILER = 'c2c0fbd8209d9100f76525610d7e324c8bd126084e14ef497f2aacc1b2f3332e'
METADATA = 'eee7a5f84a250d5bcf1323ceb082c499d70a1985b3b98afe888448049ea819d8'
EXTENSION = '99643aee0102276d577e3b7445d98fcfa0db74fd7b693406aeedf3dd27e9645f'
NUGET = '977537e19c6be57fead1411e6cf05f936bf1baf4'
MIT = 'cfc21f5e8bd655ae997eec916138b707b1d290b83272c02a95c9f821b8c87310'
RAW = 'https://raw.githubusercontent.com/'
PACKAGES = {
    'Microsoft.Bcl.AsyncInterfaces': ('10.0.12', '60c3bb90cf31fdea8845de44c6f81564677da4f4d4e304398f83cd2a1b243fae'),
    'Newtonsoft.Json': ('13.0.3', '872fc189e638ab1056555b03aaa38f68bcb54286e221aa646eb1129babf63c77'),
    'NuGet.Common': ('7.9.0', '72172f036d334ad8da3f2a7519beffa1bd9cfe4ff7d0967596270dcd9a66f9b8'),
    'NuGet.Configuration': ('7.9.0', 'f9fb02a7597fe974dce307d2095c3cc51213736a37a6da1983f569ea28208e6e'),
    'NuGet.Credentials': ('7.9.0', '8e820e9eb93ae6430a92919e05fc31de80db832718d8765db17f20d3762a6746'),
    'NuGet.Frameworks': ('7.9.0', '9f2876237d5c1056555317e707d98d2d670593844c224f7dcf936bb0958c7aea'),
    'NuGet.Packaging': ('7.9.0', 'cbbcaeb72c6072a042255690e560b4258f9c10ad077d4df48a10debf3069a14f'),
    'NuGet.Protocol': ('7.9.0', '5c783ba9846ae72e84b28d34b293823e131afa7cc4cb9004af88d6e3262638d1'),
    'NuGet.Versioning': ('7.9.0', 'ba541038e91eb3f26435dc88f0f60a8962a51067b28b15fef3ee2aba848d07c8'),
    'System.Buffers': ('4.6.1', 'b00451e91d016fbec091ad1e361f3a7015e1d91d4047f7e48a74455b2a673d79'),
    'System.Collections.Immutable': ('9.0.0', 'fbaab954c7a87396e6e1616ca15ea705703d755e696bf3b8c96fa039d8bcc9a7'),
    'System.IO.Pipelines': ('10.0.12', 'a0c812b8e4d41c1dd24863acd969967fd758c9ab730f26184a534b161026c47e'),
    'System.Memory': ('4.6.3', '26078aeb758c9ae985e8bf851f973026061da6a5eb4837204d0c2d2204c72955'),
    'System.Numerics.Vectors': ('4.6.1', '2bc500a86dcb02f2032d6d877f9e2d6e9e4a79080e57239b4198679d4031f2c7'),
    'System.Reflection.Metadata': ('9.0.0', '6af1166dc0a1ed7829b127ac9d1dff4a0c568bfe82e4ec6347cf497ff49f4634'),
    'System.Runtime.CompilerServices.Unsafe': ('6.1.2', '5f6a7f53af3465f92beb6da873ebe0e496206c313313b98badee4355a6b25937'),
    'System.Text.Encodings.Web': ('10.0.12', 'f2e49800cba426b17aaa1bbe0726843d35081956a48c4aeab9d7a2bf74a9c208'),
    'System.Text.Json': ('10.0.12', '29da5e0ec03835a6af50af533d15d8070530626d2e2ee4f1ef1dd799e94a4207'),
    'System.Threading.Tasks.Extensions': ('4.6.3', '1abc92c7517a021ead7e79d0b7f3c70be75bce0fac7cfe3b38e157d32245ff1a'),
}
NUGET_SOURCE = RAW + 'NuGet/NuGet.Client/' + NUGET + '/'
TEXTS = {
    'Apache-2.0.txt': ('https://www.apache.org/licenses/LICENSE-2.0.txt',
                       'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30'),
    'NuGet-LICENSE.txt': (NUGET_SOURCE + 'LICENSE.txt',
                          'f1e3c903178e459ebd0c25d2dc65ebf11163c0a0d3ae46690943dffd5813040e'),
    'NuGet-NOTICES.txt': (NUGET_SOURCE + 'build/NOTICES.txt',
                          'b5ae9b460fe0c10bd18ff70525b4170388df59f263c2911b89369faecfc4d1d3'),
    'dotnet-10.txt': (RAW + 'dotnet/dotnet/95017c711e6afc1085133d440e42b4bd78155701/src/runtime/LICENSE.TXT', MIT),
    'dotnet-9.txt': (RAW + 'dotnet/runtime/9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3/LICENSE.TXT', MIT),
    'maintenance-1.txt': (RAW + 'dotnet/maintenance-packages/6b84308c9ad012f53240d72c1d716d7e42546483/LICENSE', MIT),
    'maintenance-2.txt': (RAW + 'dotnet/maintenance-packages/f62ca0009b038cab4725a720f386623a969d73ad/LICENSE', MIT),
}
DIRECT = {'System.IO.FileSystem.AccessControl': '5.0.0', 'System.Text.Encoding.CodePages': '6.0.1'}


def inputs():
    for name, (version, digest) in PACKAGES.items():
        filename = name.lower() + '.' + version + '.nupkg'
        yield filename, 'https://api.nuget.org/v3-flatcontainer/' + name.lower() + '/' + version + '/' + filename, digest
    for name, (url, digest) in TEXTS.items():
        yield name, url, digest


def library(package, name, version, framework):
    """Read the implementation and all package terms from an authenticated archive."""
    spec, = (n for n in package.namelist() if n.endswith('.nuspec'))
    metadata = ET.fromstring(package.read(spec)).find('{*}metadata')
    require((metadata.findtext('{*}id'), metadata.findtext('{*}version')) == (name, version),
            'Different NuGet package identity')
    license_id = 'Apache-2.0' if name.startswith('NuGet.') else 'MIT'
    require(metadata.findtext('{*}license') == license_id, 'Unexpected license for ' + name)
    source = metadata.find('{*}repository').attrib
    dll = f'lib/{framework}/{name}.dll'
    require(package.namelist().count(dll) == 1, 'Missing or repeated implementation ' + dll)
    data = package.read(dll)
    texts = {n: package.read(n) for n in (spec, 'LICENSE.TXT', 'LICENSE.md', 'THIRD-PARTY-NOTICES.TXT')
             if n in package.namelist()}
    details = dict(member=dll, sha256=sha(data), license=license_id, source=source,
                   copyright=metadata.findtext('{*}copyright'),
                   requireLicenseAcceptance=metadata.findtext('{*}requireLicenseAcceptance') == 'true')
    return data, texts, details


def review(extra, downloads, original):
    texts = {name: cli.sdk.original(extra / name, digest).read() for name, (_, digest) in TEXTS.items()}
    records, libraries = {}, {}
    direct = {name: (version, cli.sdk.framework.PACKAGES[name.lower() + '.' + version])
              for name, version in DIRECT.items()}
    for name, (version, digest) in {**PACKAGES, **direct}.items():
        dll = name + '.dll'
        filename = name.lower() + '.' + version + '.nupkg'
        path = (downloads if name in DIRECT else extra) / filename
        if name in DIRECT:
            target = 'net461'
        elif name == 'Newtonsoft.Json':
            target = 'net45'
        else:
            target = 'net472' if name.startswith('NuGet.') else 'net462'
        with ZipFile(cli.sdk.original(path, digest)) as archive:
            data, notices, details = library(archive, name, version, target)
        project = details['source']
        if name.startswith('NuGet.'):
            require(project['commit'] == NUGET, 'Unexpected NuGet.Client revision')
        elif name not in DIRECT and name != 'Newtonsoft.Json':
            require(any('/' + project['commit'] + '/' in url for url, value in TEXTS.values() if value == MIT),
                    'Missing upstream MIT text')
        matches = sha(data) == original[dll]
        require(matches == (target in ('net461', 'net462')), 'Unexpected DLL comparison for ' + dll)
        libraries[dll] = data
        records[filename] = dict(details, packageSha256=digest, matchesOriginal=matches)
        texts.update({filename + '/' + n: raw for n, raw in notices.items()})
    require(len(libraries) == 21 and len(records) == 21, 'Incomplete NuGet library selection')
    report = encode(dict(packages=records, notices={k: sha(v) for k, v in texts.items()},
                         upstream={k: url for k, (url, _) in TEXTS.items()}, distributionApproved=False))
    return libraries, texts, report


def references(root, downloads, folder, libraries):
    """Preserve Roslyn reference order without staging the SDK's net472 helper binaries."""
    framework = cli.sdk.framework
    refs = []
    for package, digest in framework.PACKAGES.items():
        if not package.startswith(('microsoft.netframework.', 'netstandard.')):
            continue
        with ZipFile(cli.sdk.original(downloads / (package + '.nupkg'), digest)) as archive:
            if package.startswith('netstandard.'):
                cli.sdk.put(root / 'standard/netstandard.dll', archive.read('build/netstandard2.0/ref/netstandard.dll'))
            else:
                for name in framework.FRAMEWORK:
                    dest = root / 'ref' / (Path(name).name + '.dll')
                    cli.sdk.put(dest, archive.read('build/.NETFramework/v4.7.2/' + name + '.dll'))
                    refs.append(dest)
    names = [*DIRECT, *framework.LOCAL, 'System.Collections.Immutable', 'System.Reflection.Metadata',
             'System.IO.Pipelines']
    require(len(names) == 21 and {name + '.dll' for name in names} == libraries.keys(), 'Unexpected support set')
    for name in names:
        dest = folder / (name + '.dll')
        cli.sdk.put(dest, libraries[dest.name])
        refs.append(dest)
    return refs


def check(host, expected, original, helper):
    binding = cli.sdk.binding
    require(binding.canonical(original) == binding.BINDER, 'Unexpected original compiler')
    proposed = {**expected, 'wix.exe.config': cli.CONFIG, 'wixnative.exe': helper,
                'WixToolset.Core.ExtensionCache.dll': EXTENSION}
    require(host == proposed and binding.canonical(host) == COMPILER, 'Unexpected NuGet compiler')
    return sorted(k for k in host if host[k] != original[k])


def notices(selection, extra, downloads, destination):
    with ZipFile(cli.sdk.original(selection, cli.SELECTION)) as z:
        host = json.loads(z.read('direct.json'))['originalHost']
    _, texts, report = review(extra, downloads, host)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        folder = Path(tmp) / 'notices'
        for name, raw in {**texts, 'review.json': report}.items():
            cli.sdk.put(folder / name, raw)
            require((folder / name).read_bytes() == raw, 'Notice copy changed')
        folder.rename(destination)
    return sha(report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    modes.add_parser('inputs')
    audit = modes.add_parser('notices')
    for key in ('selection', 'extra', 'downloads', 'destination'):
        audit.add_argument(key, type=Path)
    args = parser.parse_args()
    if args.mode == 'inputs':
        for row in inputs():
            print(*row)
    else:
        print(notices(args.selection, args.extra, args.downloads, args.destination))
