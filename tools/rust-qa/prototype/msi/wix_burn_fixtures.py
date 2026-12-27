"""Account for six historical test images without running them or fetching manifest URLs."""
import argparse
from hashlib import sha1
import json
from pathlib import Path
import struct
import sys
import tarfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import WIX_REVISION, WIX_SOURCE, require, sha
from wix_fixture_actions import extension, extract
from wix_legacy import ARCHIVES, LICENSE
from wix_license import MS_RL, original

SOURCES = {
    '3.11.2.4516': ('473562c0c3904216f2b6963c0ad244a8cc41e9ee',
                    '8cdfb7a52426c2b53d2f0b0455ecfe0b2f4a426352f11c7832887cc39c791212'),
    '3.14.0.1703': ('d8eb5449eacab45d01ca6e300be657cf09dedfdc',
                    '5c17351f70c42dddeeab33210a71e5f1f0975a4e07840face400da54833af398'),
    '3.14.0.4118': ('7ab72f4723397ce8bb76d0e28084468f7b27da96',
                    '0d6b799fc6d35ee3f1288481d9c755b2977f975cd238c84b2d9f08ce4559eae1'),
}
CORE = 'src/wix/test/WixToolsetTest.CoreIntegration/TestData/.Data/'
UTIL = 'src/ext/Util/test/WixToolsetTest.Util/TestData/.Data/burn.exe'
ACTION = 'src/test/msi/TestData/Templates/CustomActionFail.exe'
RESOURCES = 'src/ext/BalExtension/wixstdba/Resources/'
DEBUG = CORE + 'signed_bundle_engine.exe'
SETUP = CORE + 'signed_wix314_4118_engine.exe'
THEME = CORE + 'v3bundle.exe'
REDIST = r'redist\NDP462-KB3151800-x86-x64-AllOS-ENU.exe'


def pe_tables(raw):
    """Read normal and delay-load names and the certificate range in the pinned PE32 images."""
    def uint(pos):
        return struct.unpack_from('<I', raw, pos)[0]

    pe = uint(60)
    opt = pe + 24
    require(raw[pe:pe+4] == b'PE\0\0' and raw[opt:opt+2] == b'\x0b\x01', 'Expected PE32')
    sections = opt + struct.unpack_from('<H', raw, pe+20)[0]
    count = struct.unpack_from('<H', raw, pe+6)[0]

    def offset(rva):
        for pos in range(sections, sections + 40*count, 40):
            start, size, file = struct.unpack_from('<III', raw, pos+12)
            if start <= rva < start+size:
                return file + rva - start
        raise ValueError('Missing PE section')

    def libraries(index, stride, field):
        rva, size = struct.unpack_from('<II', raw, opt+96+8*index)
        start = offset(rva)
        names = []
        for pos in range(start, start+size-stride+1, stride):
            if not uint(pos+field):
                return sorted(names)
            require(index != 13 or uint(pos) == 1, 'Expected delay-load RVAs')
            name = offset(uint(pos+field))
            names.append(raw[name:raw.index(b'\0', name)].decode('ascii').lower())
        raise ValueError('Incomplete import table')

    return dict(imports=libraries(1, 20, 12), delayed=libraries(13, 32, 4),
                certificate=struct.unpack_from('<II', raw, opt+96+8*4))


def diagnostics(engine):
    narrow = (rb'\Debug\x86\burn.pdb', rb'appcrt\misc\dbgrpt.cpp', rb'vcruntime\src\eh\std_type_info.cpp',
              b'HEAP CORRUPTION DETECTED', b'CRT detected that the application wrote to memory')
    wide = (r'appcrt\heap\debug_heap.cpp', '_CrtIsValidHeapPointer')
    offsets = {name.decode(): engine.find(name) for name in narrow}
    offsets.update({name: engine.find(name.encode('utf-16le')) for name in wide})
    require(min(offsets.values()) >= 0, 'Missing runtime evidence')
    return offsets


def cabinet(data, keys):
    require(data[:4] == b'MSCF' and struct.unpack_from('<I', data, 8)[0] == len(data)
            and struct.unpack_from('<H', data, 28)[0] == len(keys), 'Unexpected cabinet extent or count')
    items = {key: extract(data, 'Cab', key) for key in keys}
    require(all(items.values()), 'Missing cabinet member')
    return items


def inventory(items, absent, images, *, v4=False):
    # Burn labels attached packages "embedded" even in a detached engine.
    payloads = ET.fromstring(items['0']).findall('.//{*}Payload')
    entries = {node.attrib['SourcePath']: node.attrib for node in payloads}
    require(len(entries) == len(payloads) and set(entries) == (items.keys() - {'0'}) | absent
            and not absent.intersection(items), 'Manifest and cabinet disagree')
    require({k for k, data in items.items() if data.startswith(b'MZ')} == images, 'Changed PE members')
    records = {}
    for key, node in entries.items():
        record = dict(name=node['FilePath'], packaging=node.get('Packaging'))
        if key in items:
            data = items[key]
            if not v4:
                # Read the historical manifest checksum as metadata only. The outer TAR is pinned.
                require(len(data) == int(node['FileSize'])
                        and sha1(data, usedforsecurity=False).hexdigest() == node['Hash'].lower(),
                        'Burn payload mismatch')
            record.update(size=len(data), sha256=sha(data))
        records[key] = record
    return dict(manifest=sha(items['0']), payloads=records, absent=sorted(absent))


def sources(area, action, version, matches):
    revision, digest = SOURCES[version]
    with tarfile.open(fileobj=original(area / (revision+'.tar.gz'), digest), mode='r:gz') as archive:
        def read(path):
            return archive.extractfile(f'wix3-{revision}/{path}').read()

        require(sha(read('LICENSE.TXT')) == MS_RL, 'Different upstream license')
        require(read('test/data/SharedData/Files/CustomActionFail.exe') == action, 'Different action')
        result = {}
        for key, (path, payload) in matches.items():
            raw = read(path)
            if payload == raw:
                transform = 'exact'
            else:
                require(payload == raw.replace(b'\n', b'\r\n'), 'Different resource ' + path)
                transform = 'CRLF'
            result[key] = dict(path=path, source=sha(raw), match=transform)
    return dict(revision=revision, archive=digest, resources=result, action=sha(action), license=MS_RL)


def review(area):
    with tarfile.open(fileobj=original(area / 'wix6.tar.gz', WIX_SOURCE), mode='r:gz') as archive:
        files = {path: archive.extractfile(f'wix-{WIX_REVISION}/{path}').read()
                 for path in (CORE+'burn.exe', UTIL, ACTION, DEBUG, SETUP, THEME)}
    require(files[UTIL] == files[CORE+'burn.exe'] and '3.14.0.1703'.encode('utf-16le') in files[UTIL],
            'Different Burn copies')
    tables = {path: pe_tables(raw) for path, raw in files.items() if path != ACTION}
    for path, info in tables.items():
        require(info['certificate'] == ((1080528, 8112) if path == SETUP else (0, 0)), 'Different trailer')
    debug = cabinet(files[DEBUG][3013120:], ['0', 'u0', 'u1', 'u2'])
    require(debug['u0'] == b'This is a fakeba.dll', 'Changed placeholder')
    setup = cabinet(files[SETUP][880640:1080528], ['0'] + [f'u{i}' for i in range(33)])
    require(sha(setup['u31']) == LICENSE, 'Missing WiX 3 license')
    theme = cabinet(files[THEME][463360:571971], ['0'] + [f'u{i}' for i in range(7)])
    theme.update(cabinet(files[THEME][571971:], ['a0', 'a1']))
    manifests = {
        DEBUG: inventory(debug, {'a0', 'a1', 'a2'}, set(), v4=True),
        SETUP: inventory(setup, {REDIST} | {f'a{i}' for i in range(16)}, {'u0', 'u1', 'u2', 'u30'}),
        THEME: inventory(theme, set(), {'u0'}),
    }
    action = extract(theme['a0'], 'Compound', 'Binary.WixDepCA')
    product = cabinet(theme['a1'], ['Product.wxs'])['Product.wxs']
    name = 'wix3112rtm.zip'
    with ZipFile(original(area / name, ARCHIVES[name])) as release:
        require(theme['u0'] == extension(release.read('WixBalExtension.dll'), 25348, 231115, '6')
                and action == extension(release.read('WixDependencyExtension.dll'), 31844, 68279, '0'),
                'Changed WiX 3.11.2 extension')
    resources = {}
    for i in range(3, 29):
        key = f'u{i}'
        path = manifests[SETUP]['payloads'][key]['name'].replace('\\', '/')
        resources[key] = RESOURCES+path, setup[key]
    resources['u29'] = 'src/Setup/WixBA/WixBA.BootstrapperCore.config', setup['u29']
    resources['u31'] = 'LICENSE.TXT', setup['u31']
    theme_files = {k: (RESOURCES+path, theme[k]) for k, path in
                   [('u2', 'RtfTheme.wxl'), ('u3', 'logo.png'), ('u4', 'LoremIpsumLicense.rtf')]}
    matches = {'3.14.0.1703': {}, '3.14.0.4118': resources, '3.11.2.4516': theme_files}
    return dict(wix6=WIX_SOURCE, files={k: sha(v) for k, v in files.items()}, tables=tables,
                diagnostics=diagnostics(files[DEBUG][:3013120]), manifests=manifests,
                release=ARCHIVES[name], dependency=sha(action), product=sha(product),
                sources={v: sources(area, files[ACTION], v, refs) for v, refs in matches.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('area', type=Path)
    print(json.dumps(review(parser.parse_args().area), indent=2, sort_keys=True))
