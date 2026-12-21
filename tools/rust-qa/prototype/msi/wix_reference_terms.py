"""Retain the original Microsoft reference notices for a private WiX comparison, offline."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

# Product inputs at e2845a6c and the two optional Linux comparison routes.
SUPPORT = {
    'inputs/microsoft.netframework.referenceassemblies.net472.1.0.3.nupkg':
        'ffa0a5570a39f911399164d0581ffddef99b5e3dfbaa5f220e5ce22969bcf57c',
    'inputs/netstandard.library.2.0.3.nupkg':
        '3eb87644f79bcffb3c0331dbdac3c7837265f2cdf58a7bfd93e431776f77c9ba',
    'inputs/system.collections.immutable.6.0.1.nupkg':
        '6c5ae1476bc513f1a027a78f0f61677ae787ea6ac7d81ee3ec0665d239854ab6',
    'inputs/system.io.filesystem.accesscontrol.5.0.0.nupkg':
        '73d3250ca25f8fadd846f97b6eb44136ce7da25ae66cbf86d40ea84d2f32b447',
    'inputs/system.reflection.metadata.6.0.2.nupkg':
        'f4159fdd1c835e13938212d15f30cf5083d0fb797fdf094918ef691a78e767a8',
    'inputs/system.text.encoding.codepages.6.0.1.nupkg':
        'ac5a4f378ce03ca55644c6c0eb96b7b820281e12ed0a3dbc170d3e3b6d513017',
}
MSBUILD = {
    'microsoft.build.framework.nupkg':
        'c7f0afdb50eb097079a40d2604d6acb3f846ccca8b108e0c0c4b301c129b11dd',
    'microsoft.build.utilities.core.nupkg':
        '44b29cfb0771d022b35b2d6408c305fe5c306493c8337be8b8b25f2c65860265',
}
SDK_REFS = {
    'linux/sdk/10.0.401/ref/Microsoft.Build.Framework.dll':
        'ce746c4f60f8a01fd2203f9d46ac29d87fad8ba22d69fbaa38daa0f02342a971',
    'linux/sdk/10.0.401/ref/Microsoft.Build.Utilities.Core.dll':
        '5feeacde632534bcbe78808816ae25b886325b9228a8a933ef528c7a6176757f',
}
FRAMEWORK = 'd4610d405ef708b4af60529fcbe8e61ece6f8a3b9ed1988b6cd0274abd406f97'
LINUX = {
    'linux/LICENSE.txt': 'cfc21f5e8bd655ae997eec916138b707b1d290b83272c02a95c9f821b8c87310',
    'linux/ThirdPartyNotices.txt': '2dc8f8c5a39401e928b5784ab564eb8b3ceb99ead3df8f260e0cab7e0bbecc7a',
    'terms/msbuild-MIT.txt': '9aebac42398b50e652a84a7b92d70e85cd1a9c8746558a743dc6cec11b8d7d3e',
}
NOTICES = {
    'linux-packages': '1b558b1506eff1c66d76ec2ae80592dff268512647f499113f27d36f7e3f6a02',
    'linux-sdk': 'cf828c217178e21c3da418193a49f4f2aaabf038524f53cabb14e8f45c400b3b',
}


def digest(raw):
    return sha256(raw).hexdigest()


def checked(path, expected):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Missing or indirect file ' + path.name)
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError('Different ' + path.name)
    return raw


def package_texts(raw, name, upstream):
    # Call only after matching the complete original archive.
    with ZipFile(BytesIO(raw)) as archive:
        spec, = [p for p in archive.namelist() if p.endswith('.nuspec')]
        texts = {spec: archive.read(spec)}
        if name in MSBUILD:
            notice = 'notices/THIRDPARTYNOTICES.txt'
            texts[notice] = archive.read(notice)
            if texts[notice].replace(b'\r\n', b'\n') != upstream:
                raise ValueError('MSBuild notices differ from the corresponding source')
        elif not name.startswith('inputs/microsoft.netframework.'):
            for notice in ('LICENSE.TXT', 'THIRD-PARTY-NOTICES.TXT'):
                texts[notice] = archive.read(notice)
        return {name + '/' + key: data for key, data in texts.items()}


def collect(profile, area):
    pins = {'terms/framework-MIT.txt': FRAMEWORK}
    packages = SUPPORT.copy()
    if profile != 'windows':
        pins.update(LINUX)
        pins['terms/msbuild-notices.txt'] = NOTICES[profile]
    if profile == 'linux-packages':
        packages.update(MSBUILD)
    refs = SDK_REFS if profile == 'linux-sdk' else {}
    for name, expected in refs.items():
        checked(area / name, expected)
    texts = {name: checked(area / name, expected) for name, expected in pins.items()}
    for name, expected in packages.items():
        raw = checked(area / name, expected)
        texts.update(package_texts(raw, name, texts.get('terms/msbuild-notices.txt')))
    report = dict(profile=profile, packages=packages, linuxReferences=refs,
                  texts={name: digest(data) for name, data in texts.items()},
                  distributionApproved=False, independentRecipientVerified=False)
    texts['comparison.json'] = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    return texts


def retain(profile, area):
    texts = collect(profile, area)
    # Only the fixed output beside inputs. Do not add files to either build input set.
    output = area / ('reference-terms-' + profile + '.zip')
    with ZipFile(output, 'x') as archive:
        for name, data in sorted(texts.items()):
            info = ZipInfo(name)
            info.create_system = 3
            archive.writestr(info, data)
    return len(texts), digest(output.read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=['windows', *NOTICES])
    parser.add_argument('area', type=Path)
    args = parser.parse_args()
    print(*retain(args.profile, args.area))
