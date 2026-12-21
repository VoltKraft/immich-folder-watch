"""Compare the WiX 6 TAR's older compiler fixtures and Symbolizer reference with WiX 3 releases."""
import argparse
from hashlib import sha1
import json
from pathlib import Path
import struct
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import WIX_REVISION, WIX_SOURCE, require, sha
from linked_inputs import pdb_streams, string, uint
from wix_license import MS_RL, original
from util_downloads import candle_manifests


# Official archives are read only after matching these SHA-256 values.
ARCHIVES = {
    'wix311rtm.zip': 'da034c489bd1dd6d8e1623675bf5e899f32d74d6d8312f8dd125a084543193de',
    'wix3111rtm.zip': '37f0a533b0978a454efb5dc3bd3598becf9660aaf4287e55bf68ca6b527d051d',
    'wix3112rtm.zip': '2c1888d5d1dba377fc7fa14444cf556963747ff9a0a289a3599cf09da03b9e2e',
    'wix311rtm-dbg.zip': '3231e82f58c97e78bab243707f4cc4c99dfe5ae4cb2ee2bfbe3b8b9d036c6f2d',
    'wix3111rtm-dbg.zip': '3dd74715f9ace22a14b88fad9fc267ac5dcf0679532ab1295afc8375f397c090',
    'wix311rtm.tar.gz': '876a857cd4343a1160c377f08e9e8082bb1b0130b850fbfa73ccb0791637c616',
    'wix3111rtm.tar.gz': '24163dccb53f5a614b34d51c77053cf4c68e655a4e7415c5e31c4fffa220b16a',
}
REVISIONS = {'wix311rtm': '549a864f1fa0ff736faa1f861987de17f0230090',
             'wix3111rtm': 'eb1da27165e5cbfdff664158d03b41bce01ca0da'}
VERSIONS = {'wix311rtm': '3.11.0.1701', 'wix3111rtm': '3.11.1.2318', 'wix3112rtm': '3.11.2.4516'}
LICENSE = '4004370957cfc16afa52582f0cbd56c98a2f00846d6dadc51c7c7ab0500c0000'
ASSEMBLY = 'src/wix/test/WixToolsetTest.CoreIntegration/TestData/Assembly'
FIREGIANT = ASSEMBLY + '/data/candle.exe'
MICROSOFT = ASSEMBLY + '1x/data/candle.exe'
REFERENCE = 'src/wix/deps/wix.dll'
ROOTS = ('src/tools/candle/', 'src/tools/wix/', 'src/tools/wconsole/', 'src/common/')
GENERATORS = ('tools/src/MsgGen/', 'tools/src/XsdGen/')
BUILD = ('tools/WixBuild.Tools.targets', 'tools/WixBuild.Version.targets', 'tools/WixBuild.props',
         'tools/Version.proj')


def version(image, expected):
    """Keep VS_FIXEDFILEINFO and the localized version string distinct."""
    signature = bytes.fromhex('bd04effe')
    require(image.count(signature) == 1 and expected.encode('utf-16le') in image, 'Unexpected version resource')
    minor, major, revision, build = struct.unpack_from('<4H', image, image.index(signature) + 8)
    return f'{major}.{minor}.{build}.{revision}'


def historical(path):
    names = (FIREGIANT, MICROSOFT, REFERENCE, 'LICENSE.TXT')
    with tarfile.open(fileobj=original(path, WIX_SOURCE), mode='r:gz') as archive:
        files = {name: archive.extractfile(f'wix-{WIX_REVISION}/{name}').read() for name in names}
    require(sha(files['LICENSE.TXT']) == MS_RL, 'Different WiX 6 license')
    for name, notice in ((FIREGIANT, 'FireGiant and .NET Foundation and contributors.'),
                         (MICROSOFT, 'Microsoft Corporation 2003.')):
        require(notice.encode('utf-16le') in files[name], 'Different compiler credit')
    notices = candle_manifests(files)
    for name, text in ((FIREGIANT, '3.11.0.11810'), (MICROSOFT, '2.0.5805.0'), (REFERENCE, '3.11.1.2318')):
        notices.setdefault(name, {}).update(imageSha256=sha(files[name]), textVersion=text,
                                            fixedVersion=version(files[name], text))
    return files, notices


def documents(streams, image):
    """Read named C# source records from a pinned classic PDB. No external symbol lookup."""
    info = streams[1]
    require(image.count(b'RSDS' + info[12:28] + info[8:12]) == 1, 'PDB identity differs from release image')
    end = 32 + uint(info, 28)
    count = uint(info, end)
    cursor = end + 8
    # Skip present and deleted bit vectors in the named stream hash table.
    for _ in range(2):
        cursor += 4 + 4 * uint(info, cursor)
    result = {}
    for index in range(count):
        offset, number = struct.unpack_from('<II', info, cursor + index * 8)
        key = string(info, 32 + offset).replace('\\', '/')
        if not key.startswith('/src/files/'):
            continue
        record = streams[number]
        require(len(record) == 92 and record[48:64] == bytes.fromhex('ec1618ff5eaa104d87f76f4963833460')
                and uint(record, 64) == 20 and key not in result, 'Unexpected C# checksum record')
        result[key] = record[72:]
    return result


def compare_documents(records, files, library):
    matched, generated = {}, {}
    for path, checksum in records.items():
        if '/build/obj/ship/x86/wix/' in path:
            name = path.rsplit('/', 1)[1]
            require(library and name in ('wix.cs', 'messages.cs') and name not in generated,
                    'Unexpected generated source')
            generated[name] = checksum.hex()
            continue
        name = 'src/' + path.split('/src/')[-1]
        require('/src/files/' in path and name in files and name not in matched, 'Missing or repeated source')
        # SHA-1 is the compiler's original document field. All archives are independently SHA-256 pinned.
        require(sha1(files[name], usedforsecurity=False).digest() == checksum, 'Different compiler source')
        matched[name] = sha(files[name])
    require((len(matched), len(generated)) == ((175, 2) if library else (3, 0)), 'Unexpected source coverage')
    return dict(matched=matched, generatedSha1=generated)


def source_set(area, tag, debug):
    name = tag + '.tar.gz'
    prefix = 'wix3-' + REVISIONS[tag] + '/'
    sources, tools = {}, {}
    with tarfile.open(fileobj=original(area / name, ARCHIVES[name]), mode='r|gz') as archive:
        for member in archive:
            if not member.isfile():
                continue
            path = member.name.removeprefix(prefix)
            if path.startswith(ROOTS):
                content = archive.extractfile(member).read()
                raw = debug.read(path)
                require(path.lower() not in sources and raw in (content, content.replace(b'\n', b'\r\n')),
                        'Different debug source ' + path)
                sources[path.lower()] = raw
            elif path.startswith(GENERATORS) or path in BUILD or path == 'LICENSE.TXT':
                tools[path] = sha(archive.extractfile(member).read())
    require(len(sources) == 219 and len(tools) == 20 and tools['LICENSE.TXT'] == MS_RL,
            'Unexpected source archive selection')
    return sources, tools


# Only the compile items and schema listed in MsgGen.csproj and XsdGen.csproj,
# plus the two generator inputs listed in Wix.csproj. No projects or archived tools run.
GENERATOR_INPUTS = (
    'LICENSE.TXT', 'src/tools/wix/Data/messages.xml', 'src/tools/wix/Xsd/wix.xsd',
    'tools/src/MsgGen/AssemblyInfo.cs', 'tools/src/MsgGen/GenerateMessageFiles.cs',
    'tools/src/MsgGen/MsgGen.cs', 'tools/src/MsgGen/Xsd/messages.xsd',
    'tools/src/XsdGen/AssemblyInfo.cs', 'tools/src/XsdGen/StronglyTypedClasses.cs',
    'tools/src/XsdGen/XsdGen.cs',
)


def prepare_generators(area, report, destination):
    tag = 'wix3111rtm'
    data = report['releases'][tag]
    require(data['matchesReferenceDll'], 'Wrong reference library')
    expected = data['generatorAndLicenseSha256']
    name = tag + '.tar.gz'
    prefix = 'wix3-' + REVISIONS[tag] + '/'
    files = {}
    debug = tag + '-dbg.zip'
    with (tarfile.open(fileobj=original(area / name, ARCHIVES[name]), mode='r:gz') as archive,
          ZipFile(original(area / debug, ARCHIVES[debug])) as symbols):
        for path in GENERATOR_INPUTS:
            if path.startswith('src/'):
                # Preserve the line endings in the already compared debug sources.
                files[path] = symbols.read(path)
            else:
                member = archive.getmember(prefix + path)
                require(member.isfile(), 'Unexpected generator input')
                raw = archive.extractfile(member).read()
                require(sha(raw) == expected[path], 'Changed generator input')
                files[path] = raw
    write_inputs(destination, files)


def write_inputs(destination, files):
    require(set(files) == set(GENERATOR_INPUTS), 'Unexpected generator selection')
    destination.mkdir(mode=0o700)
    for path, raw in files.items():
        output = destination / path
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as f:
            f.write(raw)


def compare(area, wix):
    files, notices = historical(wix)
    results = {}
    for tag, text in VERSIONS.items():
        filename = tag + '.zip'
        with ZipFile(original(area / filename, ARCHIVES[filename])) as release:
            images = {name: release.read(name) for name in ('wix.dll', 'candle.exe')}
            terms = release.read('LICENSE.TXT')
        require(sha(terms) == LICENSE and terms == files['LICENSE.TXT'].replace(b'\n', b'\r\n'),
                'Different MS-RL text')
        same = images['wix.dll'] == files[REFERENCE]
        require(same == (tag == 'wix3111rtm') and images['candle.exe'] != files[FIREGIANT],
                'Unexpected historical binary comparison')
        row = dict(textVersion=text, matchesReferenceDll=same, matchesFireGiantCandle=False,
                   images={key: dict(sha256=sha(data), fixedVersion=version(data, text)) for key, data in images.items()})
        if tag in REVISIONS:
            filename = tag + '-dbg.zip'
            with ZipFile(original(area / filename, ARCHIVES[filename])) as debug:
                require(debug.read('LICENSE.TXT') == terms, 'Different debug license')
                sources, tools = source_set(area, tag, debug)
                manifest = sources['src/tools/candle/candle.exe.manifest']
                require(sha(manifest) == notices[FIREGIANT]['sha256'], 'Different Candle XML')
                for member, image in images.items():
                    pdb = debug.read('pdbs/x86/' + Path(member).stem + '.pdb')
                    records = documents(list(pdb_streams(pdb)), image)
                    row['images'][member].update(pdbSha256=sha(pdb),
                                                 **compare_documents(records, sources, member == 'wix.dll'))
                row.update(revision=REVISIONS[tag], filesCompared=len(sources), generatorAndLicenseSha256=tools)
        results[tag] = row
    return dict(wix6=WIX_SOURCE, historical=notices, archives=ARCHIVES, releases=results, licenseSha256=LICENSE,
                historicalCandleSourcesConfirmed=False, programsExecuted=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('wix6', type=Path)
    parser.add_argument('--prepare-generators', type=Path, help='new private directory for the WiX 3.11.1 generator inputs')
    args = parser.parse_args()
    report = compare(args.directory, args.wix6)
    if args.prepare_generators:
        prepare_generators(args.directory, report, args.prepare_generators)
    print(json.dumps(report, sort_keys=True, indent=2))
