"""Reconstruct retained decoder data from the pinned Google C distribution."""
import codecs
import re
import struct

from license_review import checked, require
from worker_literals import command, padded

INPUTS = {
    'LICENSE': '3d180008e36922a4e8daec11c34c7af264fed5962d07924aea928c38e8663c94',
    'dictionary.bin': '20e42eb1b511c21806d4d227d07e5dd06877d8ce7b3a817f378f313653f35c70',
    'dictionary.c': '03e47c2060c511144045e1cedc0174a8ae076941aaa8060ac3a65bcb33ab392b',
    'context.c': 'ecad01b8542ea42f0f58408cd73ceb2aa24feb814ba2f8c2ace6bb173a8179be',
    'context.h': 'c7dc4baae59379679c57c9eb7019ac82199c9b42cd73ffba509b29529f5c753c',
    'constants.c': 'd3bc1f0582e0f9f4f506518b3d1696510669cd6695b036eb72f4c53d6fb3f7fd',
    'prefix.h': 'ade71fcf2f1e1f8b25ffad1144626dd8e52bf70be775e1b5bd252d1ca563d366',
    'transform.c': '9f91d725dd2e6cbfd886ece385bed079edd2288a610031384f985dba38839486',
    'transform.h': '3a28f38539e661f22b8f7cd6478b76f1916903caa5b6ae708577c62ef3559122',
}


def compact_affixes(data, offsets):
    """The Rust table uses NUL terminators and reuses two suffixes."""
    pool = bytearray(b'\0')
    positions = []
    cursor = 0
    for start in offsets:
        require(start == cursor and start < len(data), 'Different C string offset')
        cursor = start + 1 + data[start]
        require(cursor <= len(data), 'Incomplete affix')
        word = data[start+1:cursor] + b'\0'
        if word not in pool:
            pool.extend(word)
        positions.append(pool.index(word))
    require(cursor == len(data), 'Unused affix bytes')
    return bytes(pool), positions


def transforms(source, header):
    literals = source.split(b'kPrefixSuffix[217] =', 1)[1].split(b';', 1)[0]
    data = b''.join(codecs.escape_decode(x.strip()[1:-1])[0] for x in literals.splitlines()
                    if x.strip().startswith(b'"')) + b'\0'
    index = source.split(b'kPrefixSuffixMap[50] = {')[1].split(b'}')[0]
    offsets = [int(x, 16) for x in re.findall(rb'0x[0-9A-F]+', index)]
    pool, positions = compact_affixes(data, offsets)
    require(len(data) == 217 and len(positions) == 50 and positions[-3:] == [9, 12, 0],
            'Different prefix/suffix map')
    ops = {k: int(v) for k, v in re.findall(rb'(BROTLI_TRANSFORM_\w+) = (\d+)', header)}
    triples = source.split(b'kTransformsData[] = {')[1].split(b'}')[0]
    rows = re.findall(rb'(\d+),\s+(BROTLI_TRANSFORM_\w+),\s+(\d+)', triples)
    require(len(rows) == 121, 'Incomplete transforms')
    return pool, bytes(n for a, op, b in rows for n in (positions[int(a)], ops[op], positions[int(b)]))


def reconstruct(root):
    files = {name: checked(root/name, sha) for name, sha in INPUTS.items()}
    for name in ('dictionary.c', 'context.h', 'constants.c', 'prefix.h', 'transform.c'):
        require(b'Distributed under MIT license.' in files[name], 'Different Google terms')
    raw = files['dictionary.c'].split(b'/* GENERATED CODE START */')[1].split(b'}')[0]
    dictionary = bytes(map(int, re.findall(rb'\d+', raw)))
    require(dictionary == files['dictionary.bin'], 'Different C dictionary')
    body = files['context.c'].split(b'_kBrotliContextLookupTable[2048] = {')[1].split(b'}')[0]
    context = bytes(map(int, re.findall(rb'\d+', re.sub(rb'/\*.*?\*/', b'', body, flags=re.S))))
    blocks = [struct.pack('<HBx', int(a), int(b))
              for a, b in re.findall(rb'{(\d+),\s*(\d+)}', files['constants.c'])]
    commands = [command([int(x, 0) for x in row.split(b',')])
                for row in re.findall(rb'\{ (0x[^{}]+) \}', files['prefix.h'])]
    pool, triples = transforms(files['transform.c'], files['transform.h'])
    return dict(dictionary=dictionary, context=context, commands=padded(commands, 704, 1024),
                blockLengths=padded(blocks, 26, 32), affixes=pool, transforms=triples)
