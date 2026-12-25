"""Verify the WiX build input, source terms and two original 07e3a7ef MSI inventories offline."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from inventory import ROOT, WIX_REVISION, WIX_SOURCE, WIX_REPO, GUARD_STREAM, build, require, sha
finally:
    sys.path.pop(0)


REVISION = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
LISTING = ROOT / 'docs/rust/candidate-07e3a7ef.sha256'
ARCHES = {'x64': 'x64', 'arm64': 'arm64-experimental'}
MS_RL = 'dfdf2048787635215a6baf3b9d461dee89a2904d246787258a44f072a98d4786'
NUSPEC = '7e20e5d50f2bab8443c92c11429c247ea7e935d8c216d3d1def6c32f9f52cbaf'
AGREEMENT = 'd7383eccaa4f11f856ce5767864315265f164f85f03e50a5be8cf1e7da302996'


def original(path, expected):
    """Authenticate each local file before reading any archive fields."""
    data = path.read_bytes()
    require(sha(data) == expected, 'Unexpected archive SHA-256 for ' + path.name)
    return BytesIO(data)


def copied_inputs(arch):
    """Map files already in the source archive to their SDK paths under tools/net472."""
    folder = 'ARM64' if arch == 'arm64' else 'x64'
    return {'mergemod.dll': f'src/wix/wixnative/{folder}/mergemod.dll',
            'cubes/darice.cub': 'src/wix/WixToolset.Core.Native/cubes/darice.cub',
            'cubes/mergemod.cub': 'src/wix/WixToolset.Core.Native/cubes/mergemod.cub'}


def source_inputs(path):
    names = {'LICENSE.TXT', 'OSMFEULA.txt'}
    for arch in ARCHES:
        names.update(copied_inputs(arch).values())
    with tarfile.open(fileobj=original(path, WIX_SOURCE), mode='r:gz') as archive:
        files = {name: archive.extractfile(f'wix-{WIX_REVISION}/{name}').read() for name in sorted(names)}
    require(sha(files['LICENSE.TXT']) == MS_RL, 'Different WiX source license')
    require(sha(files['OSMFEULA.txt'].replace(b'\n', b'\r\n')) == AGREEMENT, 'Different WiX agreement')
    for name in names - {'LICENSE.TXT', 'OSMFEULA.txt'}:
        require('Microsoft Corporation. All rights reserved.'.encode('utf-16le') in files[name],
                'Missing Microsoft notice in ' + name)
    return files


def verify_package(sdk, inputs):
    """Check the NuGet link to the source and compare existing files without running WiX."""
    metadata = sdk.read('WixToolset.Sdk.nuspec')
    require(sha(metadata) == NUSPEC, 'Different SDK metadata')
    fields = ET.fromstring(metadata).find('{*}metadata')
    repo = fields.find('{*}repository')
    require(fields.findtext('{*}id') == 'WixToolset.Sdk' and fields.findtext('{*}version') == '6.0.2'
            and fields.findtext('{*}requireLicenseAcceptance') == 'true'
            and fields.findtext('{*}license') == 'OSMFEULA.txt' and fields.find('{*}license').get('type') == 'file'
            and repo.get('url') == WIX_REPO and repo.get('commit') == WIX_REVISION, 'Unexpected SDK declaration')
    terms = sdk.read('OSMFEULA.txt')
    require(sha(terms) == AGREEMENT and terms.replace(b'\r\n', b'\n') == inputs['OSMFEULA.txt'],
            'SDK agreement differs from source')
    tools = {}
    for arch in ARCHES:
        prefix = f'tools/net472/{arch}/'
        for target, source in copied_inputs(arch).items():
            require(sdk.read(prefix + target) == inputs[source], 'Different SDK copy of ' + source)
        tools[arch] = dict(files=sum(name.startswith(prefix) for name in sdk.namelist()),
                           wixExeSha256=sha(sdk.read(prefix + 'wix.exe')))
    return tools, {sha(sdk.read(name)) for name in sdk.namelist()}


def check_installation(arch, receipt, manifest, msi_digest, sdk_files):
    """Compare the SDK with complete files from the authenticated archive list, including the guard."""
    require(receipt['architecture'] == arch and receipt['revision'] == manifest['revision'] == REVISION
            and receipt['sdkSha256'] == build.WIX, 'Different build or SDK')
    require(msi_digest == receipt['sha256'] == receipt['repeatedSha256'] == manifest['msiSha256'],
            'Different MSI image')
    guard = receipt['processGuard']
    action = manifest['installerAction']
    require(action['stream'] == GUARD_STREAM and action['sourceCommit'] == guard['revision'] == REVISION
            and guard['architecture'] == arch and guard['sha256'] == guard['repeatedSha256'] == action['sha256']
            and guard['sourceSha256'] == action['sourceSha256'], 'Different installer action')
    installed = {key: item['sha256'] for key, item in manifest['installed'].items()}
    message = receipt['eventMessages']
    require(len(installed) == 12 and installed == {**receipt['files'], message['name']: message['sha256']},
            'Different installed file list')
    if sdk_files is not None:
        require(sdk_files.isdisjoint([*installed.values(), action['sha256']]), 'SDK file in MSI inventory')
    return dict(msiSha256=msi_digest, installedFiles=len(installed), guardSha256=action['sha256'])


def review(archives, sources, sdk):
    """A missing SDK selects source and receipt checks only, without acquiring the binary."""
    inputs = source_inputs(sources)
    report = dict(revision=REVISION, sourceCommit=WIX_REVISION, sourceArchiveSha256=WIX_SOURCE,
                  sourceFiles={p: sha(data) for p, data in inputs.items()}, receiptSdkSha256=build.WIX,
                  operatorStatus='unverified', installers={}, sdkCompared=sdk is not None)
    sdk_files = None
    if sdk is not None:
        with ZipFile(original(sdk, build.WIX)) as package:
            report['tools'], sdk_files = verify_package(package, inputs)
            report['sdkMembers'] = len(package.namelist())
            report['sdkAgreementSha256'] = AGREEMENT
    listing = {name: digest for digest, name in (line.split() for line in LISTING.read_text().splitlines())}
    for arch, suffix in ARCHES.items():
        name = f'private-rust-msi-{suffix}-{REVISION}.zip'
        with ZipFile(original(archives / name, listing[name])) as package:
            receipt = json.loads(package.read('build.json'))
            digest = sha(package.read('prototype.msi'))
            with ZipFile(BytesIO(package.read('companion.zip'))) as companion:
                manifest = json.loads(companion.read('inventory.json'))
        report['installers'][arch] = check_installation(arch, receipt, manifest, digest, sdk_files)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, help='Directory with both original private MSI Actions ZIPs')
    parser.add_argument('sources', type=Path, help='Original WiX 6.0.2 source TAR.GZ')
    parser.add_argument('--sdk', type=Path, help='Optional existing WiX SDK 6.0.2 NuGet package')
    args = parser.parse_args()
    print(json.dumps(review(args.archives, args.sources, args.sdk), sort_keys=True, indent=2))
