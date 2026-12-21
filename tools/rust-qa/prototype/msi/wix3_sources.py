"""Prepare only the managed WiX 3.11.1 library sources and separate comparison inputs."""
import argparse
from hashlib import sha256
import io
from pathlib import Path
import sys
import tarfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ARCHIVE = '24163dccb53f5a614b34d51c77053cf4c68e655a4e7415c5e31c4fffa220b16a'
REVISION = 'eb1da27165e5cbfdff664158d03b41bce01ca0da'
SOURCES = '2a22348aca09120c496de996dbfdddc434dfd365b8ca22a3068affffa7bc33bd'
COMPARISON = '92c0e450919160551ea73c66efc4824d0c11252a2ab8abd220adbb50aad206d6'
TAG = 'wix3111rtm'
PROJECTS = {
    'src/DTF/Libraries/WindowsInstaller/WindowsInstaller.csproj': 43,
    'src/DTF/Libraries/Resources/Resources.csproj': 13,
    'src/tools/wix/Wix.csproj': 182,
    'tools/src/FlattenXml/FlattenXml.csproj': 2,
    'tools/src/XsdGen/XsdGen.csproj': 3,
    'tools/src/MsgGen/MsgGen.csproj': 3,
}
LIBRARIES = {'Microsoft.Deployment.Resources': 11, 'Microsoft.Deployment.WindowsInstaller': 40, 'wix': 175}
COMMON = 'src/common/WixDistribution.cs'
EXTRA = ('tools/src/MsgGen/Xsd/messages.xsd',
         'src/tools/wix/Data/messages.xml', 'LICENSE.TXT')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def manifest(files):
    return ''.join(f'{sha(raw)}  {name}\n' for name, raw in sorted(files.items())).encode()


def check_directory(root, expected):
    files = {}
    require(not root.is_symlink() and root.is_dir(), 'Expected a private directory')
    for path in root.rglob('*'):
        require(not path.is_symlink(), 'Unexpected link')
        if not path.is_dir():
            require(path.is_file(), 'Unexpected file type')
            files[path.relative_to(root).as_posix()] = path.read_bytes()
    sums = files.pop('SHA256SUMS', None)
    require(sha(manifest(files)) == expected and manifest(files) == sums, 'Unexpected files or checksums')


def selection(files):
    names = {p.lower(): p for p in files}
    require(len(names) == len(files), 'Ambiguous source paths')
    chosen = set(EXTRA) | {COMMON}
    for project, count in PROJECTS.items():
        chosen.add(project)
        base = project.rsplit('/', 1)[0] + '/'
        root = ET.fromstring(files[project])
        units = root.findall('.//{*}Compile')
        require(len(units) == count, 'Unexpected compile count')
        if project.endswith('/Wix.csproj'):
            units += root.findall('.//{*}EmbeddedFlattenedResource') + root.findall('.//{*}EmbeddedResource')
            require(len(units) == count + 12, 'Unexpected resource count')
        for item in units:
            path = names[(base + item.attrib['Include'].replace('\\', '/')).lower()]
            require(path not in chosen and path.endswith(('.cs', '.xml', '.xsd', '.resx')), 'Unexpected file')
            chosen.add(path)
    return {p: files[p] for p in chosen}


def source_files(area):
    raw = (area / (TAG + '.tar.gz')).read_bytes()
    require(sha(raw) == ARCHIVE, 'Different Git archive')
    prefix = 'wix3-' + REVISION + '/'
    folders = tuple(p.rsplit('/', 1)[0] + '/' for p in PROJECTS)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|gz') as archive:
        for item in archive:
            path = item.name.removeprefix(prefix)
            if item.isfile() and (path.startswith(folders) or path in (COMMON, 'LICENSE.TXT')):
                files[path] = archive.extractfile(item).read()
    texts = selection(files)
    for path, content in texts.items():
        if path.startswith('src/'):
            texts[path] = content.replace(b'\n', b'\r\n')
    require(sha(manifest(texts)) == SOURCES, 'Unexpected WiX source set')
    return texts


def comparison(area, wix6, texts):
    # Only the observer needs the repository, the binaries and the symbol files.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import wix_legacy as legacy
    from wix_license import original
    historical, _ = legacy.historical(wix6)
    binary, symbols = TAG + '.zip', TAG + '-dbg.zip'
    with (ZipFile(original(area / binary, legacy.ARCHIVES[binary])) as release,
          ZipFile(original(area / symbols, legacy.ARCHIVES[symbols])) as debug):
        for path, data in texts.items():
            if path.startswith('src/'):
                require(debug.read(path) == data, path)
        images = {k + '.dll': release.read(k + '.dll') for k in LIBRARIES}
        require(images['wix.dll'] == historical[legacy.REFERENCE], 'Different Symbolizer library')
        expected = {k.lower(): v for k, v in texts.items()}
        for name, count in LIBRARIES.items():
            streams = list(legacy.pdb_streams(debug.read('pdbs/x86/' + name + '.pdb')))
            records = legacy.documents(streams, images[name + '.dll'])
            if name == 'wix':
                legacy.compare_documents(records, expected, True)
                continue
            seen = set()
            for path, checksum in records.items():
                key = 'src/' + path.split('/src/')[-1]
                require(key in expected and key not in seen, 'Missing or duplicate document')
                require(legacy.sha1(expected[key], usedforsecurity=False).digest() == checksum, key)
                seen.add(key)
            require(len(seen) == count, 'Unexpected PDB coverage')
    require(sha(manifest(images)) == COMPARISON, 'Different archived libraries')
    return images


def prepare(area, destination, wix6=None):
    texts = source_files(area)
    groups = {'sources': texts}
    if wix6:
        groups['comparison'] = comparison(area, wix6, texts)
    destination.mkdir(mode=0o700)
    for group, files in groups.items():
        for name, raw in files.items():
            path = destination / group / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as out:
                out.write(raw)
        sums = manifest(files)
        (destination / group / 'SHA256SUMS').write_bytes(sums)
        print(group, len(files), sha(sums))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('area', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--wix6', type=Path, help='observer only, also stage the archived DLLs for comparison')
    args = parser.parse_args()
    prepare(**vars(args))
