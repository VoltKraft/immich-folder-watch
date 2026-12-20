"""Locate literal copyright references and classic version resources in both private products."""
import argparse
import json
from pathlib import Path
import re
import runpy
import struct
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import original, payload
from inventory import MESSAGE
from license_review import EDITOR, NOTICES, STARTER, WORKER, archive, digest, encode, require
from paired_rights import CURRENT
from rebuild_imports import GUARD, ROOT, TARGETS

# File offsets in 6860e960 only. Authenticate each entire range against its shipped manifest.
BASE = {'x64': (9047207, 9386144), 'arm64': (7605719, 8092696)}
FONTS = {
    'NotoSans-Regular.ttf': (0, 569208),
    'NotoSansMono-Regular.ttf': (569242, 512836),
    'NotoSansSymbols2-Regular.ttf': (1082119, 656852),
    'NotoSansArabic-Regular.ttf': (1739044, 240456),
    'NotoSansCJKjp-Regular.otf': (1979516, 16467736),
}


def resources(data, arch, name):
    pe, = struct.unpack_from('<I', data, 60)
    opt = pe + 24
    require(data[:2] == b'MZ' and data[pe:pe+4] == b'PE\0\0'
            and struct.unpack_from('<H', data, pe+4)[0] == {'x64': 0x8664, 'arm64': 0xaa64}[arch]
            and struct.unpack_from('<H', data, pe+20)[0] >= 136
            and struct.unpack_from('<H', data, opt)[0] == 0x20b
            and struct.unpack_from('<I', data, opt+108)[0] >= 3, 'Unexpected PE header')
    directory = struct.unpack_from('<II', data, opt+128)
    if name == MESSAGE:
        inspector = runpy.run_path(str(ROOT / 'tools/rust-qa/platform-logs/build_message_dll.py'))
        inspector['inspect'](data, TARGETS[arch])
        return ['RT_MESSAGETABLE']
    require(directory == (0, 0), 'Unexpected PE resources')
    return []


def attribute(data, ranges):
    """Count the C byte once even if a wide match can be read in both byte orders."""
    lower = data.lower()
    hits = {}
    for encoding in ('ascii', 'utf-16be', 'utf-16le'):
        pattern = 'copyright'.encode(encoding)
        for match in re.finditer(pattern, lower):
            offset = match.start() + int(encoding == 'utf-16be')
            matches = [name for name, (start, end) in ranges.items()
                       if start <= match.start() and match.end() <= end]
            require(len(matches) == 1, 'Unattributed or ambiguous copyright marker')
            hits[offset] = matches[0]
    return {name: sorted(i for i, subject in hits.items() if subject == name) for name in ranges}


def account(arch, name, data, manifest):
    base, dictionary = BASE[arch]
    ranges = {}
    if name == EDITOR:
        for font, (delta, length) in FONTS.items():
            first = base + delta
            raw = data[first:first+length]
            item = manifest['fonts'][font]
            require(digest(raw) == item['assetSha256'] and item['copyright'].encode('utf-16be') in raw,
                    'Different font or credit ' + font)
            ranges[font] = (first, first+length)
    elif name == WORKER:
        entry = manifest['packages']['brotli-decompressor v6.4.2']['standardDictionary']
        end = dictionary + entry['bytes']
        require(digest(data[dictionary:end]) == entry['sha256'], 'Different Brotli dictionary')
        ranges['Brotli'] = (dictionary, end)
    markers = attribute(data, ranges)
    require(all(len(hits) == (5 if name == WORKER else 1) for hits in markers.values()),
            'Different copyright count')
    return dict(sha256=digest(data), resourceTypes=resources(data, arch, name), copyrightOffsets=markers)


def readback(archives, arch, pins):
    portable, info = payload(archives, CURRENT, pins, arch)
    prefix = 'immich-folder-watch-windows-' + arch + '/'
    with archive(portable) as package:
        images = {name: package.read(prefix + name) for name in (EDITOR, WORKER, STARTER)}
        with archive(package.read(prefix + NOTICES)) as notices:
            manifest = json.loads(notices.read('manifest.json'))
    with archive(original(archives, f'windows-support-{arch}-{CURRENT}.zip', pins)) as support:
        images[MESSAGE] = support.read('message-resource/' + MESSAGE)
        images[GUARD] = support.read('process-guard/' + GUARD)
        require(support.read('prototype-worker/' + STARTER) == images[STARTER]
                and digest(images[MESSAGE]) == info['installed'][MESSAGE]['sha256']
                and digest(images[GUARD]) == info['installerAction']['sha256'], 'Different support images')
        libraries = {}
        for name, receipt, second in [(STARTER, 'prototype-worker/launcher-compiler.json', 'user32.lib'),
                                      (GUARD, 'process-guard/compiler.json', 'msi.lib')]:
            libraries[name] = json.loads(support.read(receipt))['sdkImportLibrarySha256']
            require(set(libraries[name]) == {'kernel32.lib', second}, 'Different SDK import libraries')
    return dict(msiSha256=info['msiSha256'], noticesSha256=info['installed'][NOTICES]['sha256'],
                sdkImportLibrarySha256=libraries,
                images={k: account(arch, k, v, manifest) for k, v in images.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    args = parser.parse_args()
    lines = (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines()
    pins = {name: sha for sha, name in (line.split() for line in lines)}
    result = dict(revision=CURRENT, targets={k: readback(args.archives, k, pins) for k in BASE},
                  installedDisplayVerified=False, operatorEntitlementsVerified=False, distributionApproved=False)
    sys.stdout.buffer.write(encode(result))
