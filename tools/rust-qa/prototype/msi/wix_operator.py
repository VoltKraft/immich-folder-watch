"""Read WiX 6.0.2 SDK build declarations and optionally compare isolated NuGet restores with local outputs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tarfile
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import wix_license as evidence
    from inventory import require, sha
finally:
    sys.path.pop(0)


def declarations(sources):
    """Report what the pinned projects declare, without restoring, compiling or running anything."""
    with tarfile.open(fileobj=evidence.original(sources, evidence.WIX_SOURCE), mode='r:gz') as archive:
        def read(name):
            return archive.extractfile(f'wix-{evidence.WIX_REVISION}/{name}').read()

        def project(name):
            return ET.fromstring(read('src/wix/' + name))

        config = ET.fromstring(read('nuget.config'))
        init = 'src/internal/SetBuildNumber/'
        version = ET.fromstring(read(init + 'SomeVerInit.verproj'))
        central = ET.fromstring(read(init + 'Directory.Packages.props.pp'))
        sdk = project('WixToolset.Sdk/WixToolset.Sdk.csproj')
        spec = project('WixToolset.Sdk/WixToolset.Sdk.nuspec').find('{*}metadata')
        tasks = project('WixToolset.BuildTasks/WixToolset.BuildTasks.csproj')
        publish = project('publish_t.proj')
        microsoft = {}
        for folder in ('Win32', 'x64', 'ARM64'):
            name = 'src/wix/wixnative/' + folder + '/mergemod.dll'
            microsoft[name] = read(name)
        for cube in ('darice', 'mergemod'):
            name = 'src/wix/WixToolset.Core.Native/cubes/' + cube + '.cub'
            microsoft[name] = read(name)
        for name, data in microsoft.items():
            require('Microsoft Corporation. All rights reserved.'.encode('utf-16le') in data,
                    'Missing Microsoft notice in ' + name)
        return dict(
            revision=evidence.WIX_REVISION, operatorStatus='unverified',
            termsSha256=sha(read('OSMFEULA.txt')), sourceLicenseSha256=sha(read('LICENSE.TXT')),
            feeds={node.attrib['key']: node.attrib['value'] for node in config.findall('packageSources/add')},
            mappings={node.attrib['key']: [item.attrib['pattern'] for item in node.findall('package')]
                      for node in config.findall('packageSourceMapping/packageSource')},
            versionSdk=version.attrib['Sdk'], versionFeed=version.findtext('.//RestoreSources'),
            sdkVersions=json.loads(read(init + 'global.json.pp'))['msbuild-sdks'],
            taskPackages=[node.attrib['Include'] for node in tasks.findall('.//PackageReference')],
            selectedVersions=[dict(node.attrib, condition=group.get('Condition')) for group in central.findall('ItemGroup')
                              for node in group.findall('PackageVersion')
                              if node.attrib.get('Include', '').startswith(('NuGet.', 'Microsoft.Build.Tasks.Core'))],
            publishes=[node.attrib for node in publish.findall('.//ProjectReference')],
            content=[node.attrib['Include'] for node in sdk.findall('.//Content')],
            updates=[node.attrib['Query'] for node in sdk.findall('.//XmlPoke')],
            licenseFile=spec.findtext('{*}license'), acceptance=spec.findtext('{*}requireLicenseAcceptance'),
            microsoftSha256={name: sha(data) for name, data in microsoft.items()})


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def compare(feed, cache):
    """Compare local WiX package copies after an upstream build and subsequent SDK restore."""
    feed = feed.resolve(strict=True)
    cache = cache.resolve(strict=True)
    require(not feed.is_relative_to(cache) and not cache.is_relative_to(feed), 'Use separate feed and cache')
    packages = {}
    for item in feed.iterdir():
        name = item.name.lower()
        if name.endswith('.nupkg'):
            require(name not in packages and item.is_file() and not item.is_symlink(), 'Ambiguous local package')
            packages[name] = item
    verified = {}
    sdk = False
    for folder in sorted(cache.iterdir()):
        package = folder.name.lower()
        if package != 'wix' and not package.startswith(('wixtoolset.', 'wixinternal.')):
            continue
        require(folder.is_dir() and not folder.is_symlink(), 'Unexpected WiX cache entry')
        for version in sorted(folder.iterdir()):
            name = f'{package}.{version.name.lower()}.nupkg'
            require(version.is_dir() and not version.is_symlink() and name not in verified and name in packages,
                    'Missing or ambiguous local package for ' + name)
            metadata = version / '.nupkg.metadata'
            copy = version / name
            require(all(p.is_file() and not p.is_symlink() for p in (metadata, copy)), 'Incomplete restore for ' + name)
            source = Path(json.loads(metadata.read_text(encoding='utf-8-sig'))['source'])
            require(source.is_absolute() and source.resolve() == feed, 'Restore outside local feed for ' + name)
            value = digest(copy)
            require(value == digest(packages[name]), 'Different restored bytes for ' + name)
            require(value != evidence.build.WIX, 'Original precompiled SDK in local feed')
            verified[name] = value
            sdk |= package == 'wixtoolset.sdk'
    require(sdk, 'No WiX SDK restored')
    return verified


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', type=Path, help='Pinned upstream source tarball')
    parser.add_argument('--compare', type=Path, nargs=2, metavar=('LOCAL_FEED', 'NUGET_PACKAGES'))
    args = parser.parse_args()
    report = declarations(args.sources)
    if args.compare:
        report['matchingRestores'] = compare(*args.compare)
    print(json.dumps(report, indent=2, sort_keys=True))
