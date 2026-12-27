"""Locate license text and lookalikes in the two 0caf8165 editor/worker pairs."""
import argparse
import json
from pathlib import Path
import runpy
import struct
import sys
from types import SimpleNamespace

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from license_review import EDITOR, WORKER, archive, encode, require
from rebuild_imports import ROOT, REVISION, TARGETS, digest, original_bytes

font_names = runpy.run_path(str(ROOT / 'tools/rust-qa/font-coverage/inputs.py'))['font_names']

# Byte offsets in these specific images. Verify the whole slice against a separate record.
FONTS = {
    'NotoSans-Regular.ttf': (569208, dict(x64=9466775, arm64=7819143)),
    'NotoSansMono-Regular.ttf': (512836, dict(x64=10036017, arm64=8388385)),
    'NotoSansSymbols2-Regular.ttf': (656852, dict(x64=10548894, arm64=8901262)),
    'NotoSansArabic-Regular.ttf': (240456, dict(x64=11205819, arm64=9558187)),
    'NotoSansCJKjp-Regular.otf': (16467736, dict(x64=11446291, arm64=9798659)),
}
DICTIONARY = '20e42eb1b511c21806d4d227d07e5dd06877d8ce7b3a817f378f313653f35c70'
OFFSETS = dict(x64=9753032, arm64=8125184)
ENCODINGS = ('utf-8', 'utf-16-le', 'utf-16-be')
TERMS = (
    'license', 'licence', 'copyright', '© 1', '© 2', '(c) ', 'all rights reserved', 'spdx-',
    'permission is hereby granted', 'permission to use', 'the software is provided',
    'warranty', 'without warranties', 'redistribution and use', 'redistribute', 'distributed under',
    'public domain', 'copyleft', 'apache', 'sil open font', 'gnu general', 'mozilla public',
    'gpl-', 'gpl v', 'agpl', 'lgpl', 'bsd-', 'zlib', 'the author', 'microsoft corporation',
    'gnu.org', 'opensource.org', 'creativecommons.org', 'www.microsoft.com', 'sil.org',
    'ofl-', 'cc0-', 'mpl-', 'wtfpl', 'affero', 'the mit', 'free software', 'may you do good',
    'redistributable', 'microsoft visual', 'visual studio', 'visual c++', 'terms of use',
    'permission granted', 'permission is granted', 'without restriction', 'limitations under',
    'author disclaims', 'openssl project', 'apache.org',
)


def location(regions, offset, size):
    return next((name for name, row in regions.items()
                 if row['offset'] <= offset and offset + size <= row['offset'] + row['size']), None)


def markers(image, components):
    """Report raw hits, including overlapping byte patterns and unassigned matches."""
    lower = image.lower()
    hits = []
    for term in TERMS:
        for encoding in ENCODINGS:
            needle = term.encode(encoding)
            offset = -1
            while (offset := lower.find(needle, offset + 1)) >= 0:
                owner = location(components, offset, len(needle))
                hit = dict(term=term, encoding=encoding, offset=offset, component=owner)
                if owner and 'tables' in components[owner]:
                    hit['table'] = location(components[owner]['tables'], offset, len(needle))
                hits.append(hit)
    return sorted(hits, key=lambda hit: hit['offset'])


def component(image, offset, size, expected):
    data = image[offset:offset + size]
    require(offset >= 0 and size > 0 and len(data) == size and digest(data) == expected,
            'Different embedded data')
    require(image.find(data) == offset and image.find(data, offset + 1) == -1, 'Repeated embedded data')
    return data, dict(offset=offset, size=size, sha256=expected)


def font_tables(data, base):
    """Keep image offsets and preserve the trailing space in the CFF tag."""
    count, = struct.unpack_from('>H', data, 4)
    tables = {}
    for i in range(count):
        raw, _, start, size = struct.unpack_from('>4sIII', data, 12 + 16 * i)
        tag = raw.decode('ascii')
        require(tag not in tables and start + size <= len(data), 'Invalid font table')
        if tag in ('name', 'CFF '):
            tables[tag] = dict(offset=base + start, size=size)
    return tables


def fonts(image, arch, packages, *, positions=None):
    result = {}
    for name, (size, offsets) in FONTS.items():
        package, = [p for p in packages if p['name'] == name and p['SPDXID'].startswith('SPDXRef-Font-')]
        expected, = [c['checksumValue'] for c in package['checksums'] if c['algorithm'] == 'SHA256']
        offset = offsets[arch] if positions is None else positions[name]
        data, row = component(image, offset, size, expected)
        names = font_names(SimpleNamespace(name=name, read_bytes=lambda: data))
        require(package['licenseDeclared'] == package['licenseConcluded'] == 'OFL-1.1'
                and names['0'] == [package['copyrightText']] and names['5'] == [package['versionInfo']]
                and len(names['13']) == 1 and 'licensed under the SIL Open Font License, Version 1.1.' in names['13'][0]
                and names['14'] == ['http://scripts.sil.org/OFL'], 'Different font attribution ' + name)
        row.update(portableId=package['SPDXID'], tables=font_tables(data, row['offset']),
                   copyright=names['0'], description=names['13'],
                   url=names['14'], observed=['OFL-1.1'])
        result[name] = row
    return result


def dictionary(image, arch, packages, *, position=None):
    package, = [p for p in packages if p['name'] == 'brotli-decompressor']
    require(package['versionInfo'] == '6.4.2' and package['sourceInfo'].endswith(
        'RFC 7932 dictionary, SHA-256 ' + DICTIONARY), 'Different dictionary evidence')
    _, row = component(image, OFFSETS[arch] if position is None else position, 122784, DICTIONARY)
    row.update(portableId=package['SPDXID'])
    return {'RFC 7932 dictionary': row}


def inspect_image(image, name, arch, inventory, installer, packages):
    item = inventory['installed'][name]
    path = './' + item['directory'] + '/' + name
    file, = [row for row in installer['files'] if row['fileName'] == path]
    sha = digest(image)
    require(len(image) == item['size'] and sha == item['sha256']
            and [c['checksumValue'] for c in file['checksums'] if c['algorithm'] == 'SHA256'] == [sha],
            'Different installed image ' + name)
    components = {EDITOR: fonts, WORKER: dictionary}[name](image, arch, packages)
    return dict(installerId=file['SPDXID'], sha256=sha, components=components, hits=markers(image, components))


def inspect_target(directory, arch):
    stem = 'private-rust-msi-' + arch + ('-experimental' if arch == 'arm64' else '')
    with archive(original_bytes(directory, stem)) as package:
        msi = digest(package.read('prototype.msi'))
        with archive(package.read('companion.zip')) as companion:
            inventory = json.loads(companion.read('inventory.json'))
            installer = json.loads(companion.read('installer.spdx.json'))
            spdx = companion.read('portable.spdx.json')
    prefix = 'immich-folder-watch-windows-' + arch
    with archive(original_bytes(directory, 'windows-payload-' + arch)) as payload:
        raw = payload.read(prefix + '.zip')
    require(inventory['revision'] == REVISION and inventory['msiSha256'] == msi
            and inventory['portableSha256'] == digest(raw), 'Different MSI or portable payload')
    packages = json.loads(spdx)['packages']
    with archive(raw) as portable:
        files = {name: inspect_image(portable.read(prefix + '/' + name), name, arch, inventory, installer, packages)
                 for name in (EDITOR, WORKER)}
    return dict(msiSha256=msi, portableSpdxSha256=digest(spdx), files=files)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    args = parser.parse_args()
    targets = {target: inspect_target(args.archives, arch) for arch, target in TARGETS.items()}
    sys.stdout.buffer.write(encode(dict(revision=REVISION, encodings=ENCODINGS, terms=TERMS, targets=targets)))
