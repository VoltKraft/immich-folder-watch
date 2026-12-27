"""Prepare the isolated FireGiant distribution comparison without executing any historical program."""
import argparse
import json
from pathlib import Path
import re
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import WIX_REVISION, WIX_SOURCE, require, sha
from wix_fixture_actions import FIXTURES, extract
from wix_legacy import ARCHIVES, FIREGIANT, REVISIONS
from wix_license import MS_RL, original

FORK = 'c4485f107e6a4e85c98c4fc62fbebdc383f22ed7'
FORK_SHA = '2c6c90cbc3004164f1b2302dc466a55f1bcd3602b80dc66d1f49eb9123b75f86'
NET20 = '7f74997fec338dde70f5a8c9fd09aa6fe21286731e7b133cc133d644e4e3c5e8'
UI = 'src/ext/UIExtension/'
ACTION = '7ae5183b4b1db1529528eed37bf1fd953a0ebb3353a45624d197bf96bb72e22e'
ASSETS = {'Bmp_Banner': 'bannrbmp.bmp', 'Bmp_Dialog': 'dlgbmp.bmp', 'Ico_Exclam': 'exclamic.ico',
          'Ico_Info': 'info.ico', 'Bmp_New': 'New.ico', 'Bmp_Up': 'Up.ico'}


def sources(path, digest, revision):
    prefix = 'wix3-' + revision + '/'
    names = {'LICENSE.TXT', 'src/common/wix.rc', 'src/common/WixDistribution.h',
             'src/common/WixDistribution.cs', 'src/tools/candle/candle.cs', 'tools/WixBuild.Version.targets'}
    names.update(UI + 'wixlib/Bitmaps/' + name for name in ASSETS.values())
    result = {}
    with tarfile.open(fileobj=original(path, digest), mode='r:gz') as archive:
        for item in archive:
            name = item.name.removeprefix(prefix)
            if item.isfile() and (name in names or name.startswith(UI + 'ca/')):
                require(item.name == prefix + name and name not in result, 'Unexpected or duplicate source')
                result[name] = archive.extractfile(item).read()
    require(names <= result.keys() and sha(result['LICENSE.TXT']) == MS_RL, 'Missing source or different terms')
    return result


def compare_ui(package, branded, release):
    action = extract(package, 'Compound', FIXTURES['ui'][1])
    require(sha(action) == ACTION, 'Different historical UI action')
    header = branded['src/common/WixDistribution.h'].decode()
    for field in ('COMPANY_NAME', 'LEGAL_COPYRIGHT', 'PRODUCT_NAME'):
        text, = re.findall(r'^#define VER_' + field + r'\s+"([^"]+)"', header, re.M)
        value = text.replace(r'\240', '\xa0') + '\0'
        require(action.count(value.encode('utf-16le')) == 1, 'Different UI ' + field)
    files = {p for tree in (branded, release) for p in tree if p.startswith(UI + 'ca/')}
    require(len(files) == 8, 'Changed UI project')
    files.add('src/common/wix.rc')
    for key, name in ASSETS.items():
        path = UI + 'wixlib/Bitmaps/' + name
        require(extract(package, 'Compound', 'Binary.WixUI_' + key) == branded[path], 'Changed ' + name)
        files.add(path)
    require(all(branded[path] == release[path] for path in files), 'Changed UI sources or graphics')
    return {path: sha(branded[path]) for path in sorted(files)}


def prepare(directory, output):
    fork = sources(directory / 'firegiant.tar.gz', FORK_SHA, FORK)
    release = sources(directory / 'wix3111rtm.tar.gz', ARCHIVES['wix3111rtm.tar.gz'], REVISIONS['wix3111rtm'])
    with tarfile.open(fileobj=original(directory / 'wix6.tar.gz', WIX_SOURCE), mode='r:gz') as archive:
        prefix = 'wix-' + WIX_REVISION + '/'
        candle = archive.extractfile(prefix + FIREGIANT).read()
        ui = archive.extractfile(prefix + FIXTURES['ui'][0]).read()
    matches = compare_ui(ui, fork, release)
    require(b'<MinorBuildNumber>14</MinorBuildNumber>' in fork['tools/WixBuild.Version.targets']
            and b'"arm64"' in fork['src/tools/candle/candle.cs'] and 'arm64'.encode('utf-16le') not in candle,
            'Reassess version and architecture differences')
    files = {'candle.bin': candle, 'WixDistribution.cs': fork['src/common/WixDistribution.cs'],
             'control.cs': release['src/common/WixDistribution.cs']}
    with ZipFile(original(directory / 'net20.nupkg', NET20)) as archive:
        for name in ('mscorlib.dll', 'System.dll'):
            files[name] = archive.read('build/.NETFramework/v2.0/' + name)
    output.mkdir()
    for name, data in files.items():
        (output / name).write_bytes(data)
    return dict(uiMatches=matches, inputs={name: sha(data) for name, data in files.items()},
                exactBuildIdentified=False, sourceDeliveryVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.directory, args.output), indent=2, sort_keys=True))
