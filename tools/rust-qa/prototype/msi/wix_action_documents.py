"""Read the three public debug databases for pinned historical action images offline."""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import struct
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_fixture_actions as fixtures
from linked_inputs import pdb_streams, require, sha, string, uint, ushort

CREDIT = 'dcaaaa6e2ec5fb13429aeae77b1d3f052379da5ce9a64d706af165f4b0b5b0ed'
REPORT = '70e9669441a9cb83ea84f48c10c1b8bf9833aecb2715fa94a51c7d540bfd674f'
RELEASES = {
    '4.0.1': '3ba38cc76853c1df912d705170206c09bad80f75ca5636082e22c7f228d3d275',
    '4.0.6': '411f1a842b8522bcacbb64355bf24aa34cfdaaa9ba48fc4150edd5f526bbeb1d',
}
DATABASES = {
    '4.0.1': '0471cc22c94fd636eb23be277fc132e1b44736c0577df7fcaccb9fdaca2f9102',
    '4.0.6': '95d5f7f325a3b4b7e004d25aab8d6228befdb71a2bb52b8f5b7231ef081529a4',
    'util': 'ef5809cdcadac64eee4a46c743444d37e631e8f61fd49d8a658d553f74cb3d85',
}
COUNTS = {'4.0.1': 27, '4.0.6': 78, 'util': 42}
LEGACY_COUNTS = {'4.0.1': 14, '4.0.6': 0, 'util': 42}
LIBS = ('dutil.lib', 'wcautil.lib', 'libcmt.lib', 'libvcruntime.lib', 'libucrt.lib')


def inputs(area, key):
    if key == 'util':
        tag = 'wix3111rtm'

        def archive(suffix):
            return BytesIO(fixtures.checked(area / (tag + suffix), fixtures.ARCHIVES[tag + suffix]))

        with ZipFile(archive('.zip')) as z:
            image = fixtures.extension(z.read('WixUtilExtension.dll'), 212696, 415176, '2')
        with ZipFile(archive('-dbg.zip')) as z:
            database = z.read('pdbs/x86/wixca.pdb')
        return image, database, archive('.tar.gz'), 'wix3-' + fixtures.REVISIONS[tag]
    revision, source, _ = fixtures.FIREWALL[key]
    with ZipFile(BytesIO(fixtures.checked(area / (key + '-artifacts.zip'), RELEASES[key]))) as z:
        with ZipFile(BytesIO(z.read('wix-pdbs.' + key + '.zip'))) as symbols:
            database = symbols.read('x86/fwca.pdb')
        package = z.read('WixToolset.Firewall.wixext.' + key + '.nupkg')
        image = fixtures.firewall(package, key, revision)
    archive = BytesIO(fixtures.checked(area / (revision + '.tar.gz'), source))
    return image, database, archive, 'wix-' + revision


def document_path(path, key):
    prefix = 'c:/agent/_work/8/s/' if key == 'util' else 'd:/a/wix/wix/'
    if path.startswith(prefix + 'src/'):
        return path[len(prefix):]
    if key != 'util':
        for name in ('dutil', 'wcautil'):
            prefix = f'c:/users/runneradmin/.nuget/packages/wixtoolset.{name}/{key}/build/native/include/'
            if path.startswith(prefix):
                return f'src/libs/{name}/wixtoolset.{name}/inc/' + path[len(prefix):]
    return None


def documents(streams, key):
    dbi = streams[3]
    names, = [s for s in streams if s.startswith(bytes.fromhex('feeffeef'))]
    paths, libraries = {}, Counter()
    offset = 64
    while offset < 64 + uint(dbi, 24):
        name = string(dbi, offset + 64)
        obj = string(dbi, offset + 65 + len(name))
        libraries[PureWindowsPath(obj).name.lower()] += 1
        index, symbols, c11, c13 = struct.unpack_from('<HIII', dbi, offset + 34)
        offset = (offset + 66 + len(name) + len(obj) + 3) & ~3
        pos = symbols + c11
        while pos < symbols + c11 + c13:
            data = streams[index]
            kind, size = struct.unpack_from('<II', data, pos)
            end = pos + 8 + size
            if kind == 0xf4:
                cursor = pos + 8
                while cursor < end:
                    path, length, algorithm = struct.unpack_from('<IBB', data, cursor)
                    filename = document_path(string(names, 12 + path).replace('\\', '/').lower(), key)
                    if filename is not None:
                        require((algorithm, length) in ((1, 16), (3, 32)), 'Unexpected checksum')
                        record = (algorithm, data[cursor + 6:cursor + 6 + length].hex())
                        require(paths.setdefault(filename, record) == record, 'Conflicting source records')
                    cursor = (cursor + 6 + length + 3) & ~3
            pos = (end + 3) & ~3
    require(len(paths) == COUNTS[key] and all(libraries[name] for name in LIBS), 'Different document set or libraries')
    require(sum(a == 1 for a, _ in paths.values()) == LEGACY_COUNTS[key], 'Changed document checksum coverage')
    return paths, {name: libraries[name] for name in LIBS}


def check_credit(data, path):
    prefix = b'; ' if path.lower().endswith('.def') else b'// '
    lines = data.removeprefix(b'\xef\xbb\xbf').splitlines()
    require(sum(line.startswith(prefix) and sha(line[len(prefix):]) == CREDIT for line in lines) == 1,
            'Missing or duplicate MS-RL credit')


def match_sources(archive, root, paths):
    # MD5 here only compares legacy source metadata inside SHA-256-pinned archives.
    files = {}
    with tarfile.open(fileobj=archive, mode='r:gz') as tree:
        for member in tree:
            prefix, _, path = member.name.partition('/')
            if path.lower() not in paths:
                continue
            require(prefix == root and member.isfile() and path.lower() not in files, 'Unexpected source entry')
            raw = tree.extractfile(member).read()
            check_credit(raw, path)
            text = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            algorithm, expected = paths[path.lower()]
            actual = hashlib.md5(text, usedforsecurity=False).hexdigest() if algorithm == 1 else sha(text)
            require(actual == expected, 'Source record differs')
            files[path.lower()] = dict(path=path, sha256=sha(raw), document=actual,
                                       algorithm='MD5' if algorithm == 1 else 'SHA-256')
    require(files.keys() == paths.keys(), 'Missing source files')
    return [files[name] for name in sorted(files)]


def compare(image, database, key, expected):
    require(sha(database) == DATABASES[key] and sha(image) == expected, 'Unexpected image or database')
    streams = list(pdb_streams(database))
    info, dbi = streams[1], streams[3]
    pe = uint(image, 60)
    start = pe + 24 + ushort(image, pe + 20)
    debug = 64 + sum(uint(dbi, i) for i in (24, 28, 32, 36, 40, 52))
    sections = streams[ushort(dbi, debug + 10)]
    require(ushort(image, pe + 4) == ushort(dbi, 58) == 332 and ushort(image, pe + 6) == 5
            and image.count(b'RSDS' + info[12:28] + info[8:12]) == 1
            and image[start:start + 200] == sections, 'Different x86 debug identity')
    return documents(streams, key)


def project_units(source, matched):
    folder = source['project'].rsplit('/', 1)[0]
    by_name = {row['path']: row['sha256'] for row in matched}
    for unit in source['units'].values():
        require(by_name.get(folder + '/' + unit['path']) == unit['sha256'], 'Missing project source')


def review(area):
    actions = json.loads(fixtures.checked(area / 'actions.json', REPORT))['actions']
    records = {}
    for key in DATABASES:
        image, database, archive, root = inputs(area, key)
        paths, libraries = compare(image, database, key, actions[key]['sha256'])
        matched = match_sources(archive, root, paths)
        project_units(actions[key]['source'], matched)
        records[key] = dict(imageSha256=sha(image), databaseSha256=sha(database), root=root,
                            libraries=libraries, documents=matched)
    return dict(actions=records, fireGiantUiVerified=False, sourceDeliveryVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('area', type=Path)
    print(json.dumps(review(parser.parse_args().area), sort_keys=True, indent=2))
