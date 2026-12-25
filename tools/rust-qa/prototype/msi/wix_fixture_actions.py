"""Trace four actions nested in test files in the historical WiX 6.0.2 TAR. No Windows execution."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import WIX_REVISION, WIX_SOURCE, require, sha
from wix_legacy import ARCHIVES, REVISIONS
from wix_license import MS_RL

# Version, source commit, original source TAR digest and NuGet digest.
FIREWALL = {
    '4.0.1': ('6e6eb47812742cfb61a1c3328ba662ec2886a4e2',
              '5ee96ff5eee903dc6e9215002b375ad491b8403e5956e1eb06d694eaf0e8db23',
              '3fd5b3bad8f58fd7f4be246a3a814900f5d9d8d7bc3fc3735fb7b7fa590c1e1f'),
    '4.0.6': ('73c897383236ddbbbc6ba257634013c1269ceec2',
              '5526afbd49ad947b60e0c8af6a33a1ac996b8a334ca9ec372800f4dd940f0b29',
              '1a852369fb9c5ea9aa83d29ac40c9bf4d2564b5e516955e28643d6471de56239'),
}
FIXTURES = {
    '4.0.1': ('src/test/msi/TestData/FirewallExtensionTests/CrossVersionMerge/Module401.msm',
              'Binary.Wix4FWCA_X86.4B2C61BF_59F5_453B_98E3_3389F681EA00'),
    '4.0.6': ('src/ext/Firewall/test/WixToolsetTest.Firewall/TestData/DecompileWix4Firewall/Firewall4.msi',
              'Binary.Wix4FWCA_X86'),
    'util': ('src/wix/test/WixToolsetTest.Converters.Symbolizer/TestData/Integration/test.wixout', '0'),
    'ui': ('src/wix/test/WixToolsetTest.CoreIntegration/TestData/Decompile/ui.msi', 'Binary.WixUIWixca'),
}


def checked(path, expected):
    data = path.read_bytes()
    require(sha(data) == expected, f'Different archive {path.name}')
    return data


def extract(data, kind, name):
    # Explicit Compound mode keeps 7-Zip from silently descending into an MSI cabinet.
    with tempfile.TemporaryDirectory() as area:
        file = Path(area) / 'input.bin'
        file.write_bytes(data)
        return subprocess.check_output(['7z', 'x', '-so', '-spd', '-t' + kind, file, '--', name], timeout=60)


def member(data, kind, name):
    result = extract(data, kind, name)
    require(result.startswith(b'MZ'), f'Expected action image in {name}')
    return result


def project(data, root, name):
    """Record the build project and its local C++ compilation units. This is a partial source map."""
    with tarfile.open(fileobj=BytesIO(data), mode='r:gz') as archive:
        def read(path):
            return archive.extractfile(root + '/' + path).read()
        require(sha(read('LICENSE.TXT')) == MS_RL, 'Changed MS-RL')
        raw = read(name)
        paths = [node.get('Include') for node in ET.fromstring(raw).iterfind('.//{*}ClCompile')
                 if node.get('Include')]
        require(paths and len(paths) == len(set(paths)), 'Missing or repeated compilation units')
        # The Windows project spells OsInfo.cpp as osinfo.cpp. Preserve the actual TAR names.
        prefix = root + '/' + name.rsplit('/', 1)[0] + '/'
        files = [item for item in archive if item.isfile() and item.name.startswith(prefix)]
        units = {}
        for unit in paths:
            matches = [item for item in files if item.name.casefold() == (prefix + unit).casefold()]
            require(len(matches) == 1, 'Missing or ambiguous source path')
            item, = matches
            units[unit] = dict(path=item.name[len(prefix):], sha256=sha(archive.extractfile(item).read()))
        return dict(project=name, projectSha256=sha(raw), licenseSha256=MS_RL, units=units)


def firewall(package, version, revision):
    with ZipFile(BytesIO(package)) as archive:
        meta = ET.fromstring(archive.read('WixToolset.Firewall.wixext.nuspec')).find('{*}metadata')
        require(meta.findtext('{*}version') == version and meta.findtext('{*}license') == 'MS-RL'
                and meta.find('{*}repository').get('commit') == revision, 'Unexpected Firewall attribution')
        with ZipFile(BytesIO(archive.read('wixext4/WixToolset.Firewall.wixext.dll'))) as library:
            return library.read('wix-ir/fwca.dll-2')


def extension(dll, offset, size, index):
    cabinet = dll[offset:offset+size]
    require(len(cabinet) == size and cabinet[:4] == b'MSCF' and struct.unpack_from('<I', cabinet, 8)[0] == size,
            'Unexpected WiX 3 extension cabinet')
    return member(cabinet, 'Cab', index)


def compare(actual, other, version, match):
    require(version.encode('utf-16le') in actual, 'Different fixture version')
    require((actual == other) == match, 'Reassess reference match')
    return dict(version=version, sha256=sha(actual), referenceSha256=sha(other), matched=match)


def review(directory):
    original = checked(directory / 'wix6.tar.gz', WIX_SOURCE)
    images, result = {}, {}
    with tarfile.open(fileobj=BytesIO(original), mode='r:gz') as archive:
        for key, (path, stream) in FIXTURES.items():
            raw = archive.extractfile(f'wix-{WIX_REVISION}/{path}').read()
            images[key] = member(raw, 'Cab' if key == 'util' else 'Compound', stream)
            result[key] = dict(path=path, stream=stream, containerSha256=sha(raw))

    for version, (commit, source, nuget) in FIREWALL.items():
        ref = firewall(checked(directory / (version + '.nupkg'), nuget), version, commit)
        info = project(checked(directory / (commit + '.tar.gz'), source),
                       'wix-' + commit, 'src/ext/Firewall/ca/fwca.vcxproj')
        result[version].update(compare(images[version], ref, version + '+' + commit, True),
                               sourceCommit=commit, source=info)
    release = 'wix3111rtm'
    tag = REVISIONS[release]
    with ZipFile(BytesIO(checked(directory / (release + '.zip'), ARCHIVES[release + '.zip']))) as binary:
        util = extension(binary.read('WixUtilExtension.dll'), 212696, 415176, '2')
        ui = extension(binary.read('WixUIExtension.dll'), 9776, 63605, '6')
    info = project(checked(directory / (release + '.tar.gz'), ARCHIVES[release + '.tar.gz']),
                   'wix3-' + tag, 'src/ext/ca/wixca/dll/wixca.vcxproj')
    result['util'].update(compare(images['util'], util, '3.11.1.2318', True), sourceCommit=tag, source=info)
    require('FireGiant'.encode('utf-16le') in images['ui'], 'Different UI credit')
    result['ui'].update(compare(images['ui'], ui, '3.11.100.17619', False), sourceCommit=None)
    return dict(wixTarSha256=WIX_SOURCE, actions=result, sourceDeliveryVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    print(json.dumps(review(parser.parse_args().directory), indent=2, sort_keys=True))
