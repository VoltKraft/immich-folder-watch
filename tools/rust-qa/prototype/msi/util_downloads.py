"""Read the 50 historical WiX Util installer downloads offline without executing Windows code."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
import tarfile
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import ACTION_STREAMS, WIX_REVISION, WIX_SOURCE, build, require, sha, stream
from wix_license import AGREEMENT, MS_RL

SNAPSHOT = '421a22c0b2f191851dc931967d01101b86851ba5c223b00ff1e1a5f5368eceb2'
DLL = {'x64': '54febbd1f0a3875df16a4b88621cc0a10729b3c94b9a68639aab27d36fe39381',
       'arm64': 'c621fa148e401a8c71b77f59108988a37dd1a204f3224b2a4af2e557b2a63576'}
SOURCE = f'wix/wix-{WIX_REVISION}.tar.gz'
COMPANION = {'installer.spdx.json', 'inventory.json', 'portable.spdx.json', 'project/Messages.mc',
             'project/message-compiler.json', 'wix/LICENSE.TXT', 'wix/OSMFEULA.txt', SOURCE}
VERSIONS = (1858, 1861, 1863, 1867, 1870, 1875, 1877, 1895, 1901, 1907, 1910, 1917, 1932)


def entries(raw, expected):
    with ZipFile(BytesIO(raw)) as archive:
        require(sorted(archive.namelist()) == sorted(expected), 'Unexpected or repeated ZIP member')
        return {name: archive.read(name) for name in expected}


def candle_manifests(files):
    """Read the two RT_MANIFEST resources at known offsets in the pinned WiX TAR."""
    base = 'src/wix/test/WixToolsetTest.CoreIntegration/TestData/'
    outputs = {}
    for folder, offset, size, notice, filename, digest in (
        ('Assembly1x', 21832, 1009, b'Common Public License 1.0', b'CPL.TXT',
         'b7e0120ec7abb0a96e9aa9e217328d47b4554796ed552c4d14931201dae2f07d'),
        ('Assembly', 21516, 730, b'Microsoft Reciprocal License', b'LICENSE.TXT',
         'f785eba3c1beb2ed1fd943500aaf5a35cf03e97586f48228e0672b78a9c21af1'),
    ):
        name = base + folder + '/data/candle.exe'
        manifest = files[name][offset:offset + size]
        require(sha(manifest) == digest and notice in manifest and filename in manifest,
                'Different Candle manifest')
        outputs[name] = dict(offset=offset, bytes=size, sha256=digest, notice=notice.decode(),
                             licenseFile=filename.decode())
    return outputs


def archive_inputs(source):
    """Count MZ-prefixed files and validation databases, independently of the target CPU."""
    require(sha(source) == WIX_SOURCE, 'Unexpected WiX source archive')
    prefix = f'wix-{WIX_REVISION}/'
    files, count = {}, 0
    with tarfile.open(fileobj=BytesIO(source), mode='r|gz') as archive:
        for item in archive:
            if not item.isfile():
                continue
            count += 1
            name = item.name.removeprefix(prefix)
            require(name.split('/')[-1].lower() != 'cpl.txt', 'Reassess attached CPL text')
            handle = archive.extractfile(item)
            first = handle.read(2)
            if first == b'MZ' or name.endswith('.cub') or name in ('LICENSE.TXT', 'OSMFEULA.txt'):
                require(item.name == prefix + name and name not in files, 'Unexpected WiX source member')
                files[name] = first + handle.read()
    require(sha(files.pop('LICENSE.TXT')) == MS_RL
            and sha(files.pop('OSMFEULA.txt').replace(b'\n', b'\r\n')) == AGREEMENT, 'Different original WiX terms')
    paths = {f'src/wix/wixnative/{arch}/mergemod.dll' for arch in ('ARM', 'ARM64', 'Win32', 'x64')}
    paths.update('src/wix/WixToolset.Core.Native/cubes/' + name for name in ('mergemod.cub', 'darice.cub'))
    require(all('Microsoft Corporation. All rights reserved.'.encode('utf-16le') in files[k] for k in paths),
            'Missing Microsoft notice')
    candle = files['src/wix/test/WixToolsetTest.CoreIntegration/TestData/Assembly1x/data/candle.exe']
    require(all(text.encode('utf-16le') in candle for text in ('Microsoft Corporation', '2.0.5805.0')),
            'Different historical Candle input')
    require(count == 4620 and len(files) == 15, 'Different WiX archive coverage')
    return dict(regularFiles=count, imagesAndCubes={name: sha(data) for name, data in files.items()},
                candle=candle_manifests(files), cplFilenamePresent=False)


def installer_files(raw, final, number):
    names = {'build.json', 'prototype.msi'}
    if final:
        names.add('companion.zip')
        if number >= 4:
            names.add('SHA256SUMS')
    files = entries(raw, names)
    if 'SHA256SUMS' in files:
        order = ('prototype.msi', 'companion.zip', 'build.json')
        require(files['SHA256SUMS'] == ''.join(f'{sha(files[k])}  {k}\n' for k in order).encode(),
                'Different inner MSI checksums')
    return files


def companion(raw, facts, arch):
    files = entries(raw, COMPANION)
    require(sha(files[SOURCE]) == WIX_SOURCE and sha(files['wix/LICENSE.TXT']) == MS_RL
            and sha(files['wix/OSMFEULA.txt']) == AGREEMENT, 'Different WiX companion inputs')
    record = json.loads(files['inventory.json'])
    action = record['installerAction']
    require(record['revision'] == facts['revision'] and record['msiSha256'] == facts['sha256']
            and record['portableSha256'] == facts['archiveSha256'] and action['stream'] == ACTION_STREAMS[arch]
            and action['sha256'] == DLL[arch] and action['nugetSha256'] == build.UTIL
            and action['sourceCommit'] == WIX_REVISION and action['sourceSha256'] == WIX_SOURCE,
            'Unmatched companion inventory')
    doc = json.loads(files['installer.spdx.json'])
    binary, = [f for f in doc['files'] if f['fileName'] == './' + ACTION_STREAMS[arch]]
    source, = [p for p in doc['packages'] if p['SPDXID'] == 'SPDXRef-WiXSource']
    relation = dict(spdxElementId=binary['SPDXID'], relationshipType='GENERATED_FROM',
                    relatedSpdxElement=source['SPDXID'])
    require(binary['licenseConcluded'] == source['licenseConcluded'] == 'NOASSERTION'
            and source['licenseDeclared'] == 'MS-RL' and relation in doc['relationships']
            and source['versionInfo'] == WIX_REVISION, 'Changed SPDX source or action decision')
    for node, digest in ((binary, DLL[arch]), (source, WIX_SOURCE)):
        require([c['checksumValue'] for c in node['checksums'] if c['algorithm'] == 'SHA256'] == [digest],
                'Different SPDX checksum')
    return files[SOURCE]


def inspect(folder, item, arch, number, revision, final):
    raw = (folder / (item['id'] + '.zip')).read_bytes()
    require(len(raw) == item['bytes'] and 'sha256:' + sha(raw) == item['digest'], 'Different original download')
    files = installer_files(raw, final, number)
    facts = json.loads(files['build.json'])
    msi = files['prototype.msi']
    require(facts['revision'] == revision and facts['architecture'] == arch
            and facts['experimental'] is (arch == 'arm64') and facts['version'] == f'0.2.{VERSIONS[number-1]}'
            and facts['sha256'] == facts['repeatedSha256'] == sha(msi)
            and facts['sdkSha256'] == build.WIX and facts['utilSha256'] == build.UTIL,
            'Unexpected linked installer record')
    with tempfile.TemporaryDirectory() as temp:
        installer = Path(temp) / 'original.msi'
        installer.write_bytes(msi)
        require(sha(stream(installer, ACTION_STREAMS[arch])) == DLL[arch], 'Different Util program')
    result = dict(msiSha256=facts['sha256'], buildSha256=sha(files['build.json']), actionSha256=DLL[arch])
    source = None
    if final:
        source = companion(files['companion.zip'], facts, arch)
        result['companionSha256'] = sha(files['companion.zip'])
    return result, source


def review(inventory, directory):
    raw = inventory.read_bytes()
    require(sha(raw) == SNAPSHOT, 'Unexpected candidate inventory')
    runs = {r['number']: r for r in json.loads(raw)['runs'] if r['workflow'] == 'windows'}
    rows, inputs = [], None
    for number in range(1, len(VERSIONS) + 1):
        run = runs[number]
        by_name = {item['name']: item for item in run['artifacts']}
        for arch, ending in [('x64', 'x64'), ('arm64', 'arm64-experimental')]:
            link = by_name['windows-linked-' + arch]
            final = by_name.get('private-rust-msi-' + ending)
            require((final is None) == (number == 1), 'Unexpected final download coverage')
            key = (arch, number, run['revision'])
            result, _ = inspect(directory, link, *key, False)
            row = dict(number=number, revision=run['revision'], arch=arch, link=link['id'], final=None, **result)
            if final:
                other, source = inspect(directory, final, *key, True)
                require(all(result[k] == other[k] for k in result), 'Different intermediate and final bytes')
                if inputs is None:
                    inputs = archive_inputs(source)
                row.update(final=final['id'], companionSha256=other['companionSha256'])
            rows.append(row)
    return dict(inventory=SNAPSHOT, pairs=rows, archiveInputs=inputs, sourceSha256=WIX_SOURCE,
                msRlSha256=MS_RL, binaryTermsSha256=AGREEMENT, accessVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('directory', type=Path, help='original ZIPs named by decimal artifact ID')
    options = parser.parse_args()
    print(json.dumps(review(options.inventory, options.directory), indent=2, sort_keys=True))
