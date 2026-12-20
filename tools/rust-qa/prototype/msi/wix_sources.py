"""Audit the e2845a6c private WiX inputs and save a text-only source selection offline."""
import argparse
import json
from pathlib import Path, PurePosixPath
import struct
import sys
import tarfile
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import private_receipts
import wix_sdk_build as sdk
from archive_rights import original
from installer_terms import NAMED_REVISION as REVISION
from inventory import ROOT, require, sha, write
from license_review import archive, encode
from wix_license import ARCHES, MS_RL

PATHS = 'f0742d76dd68fc79caa30189314c4ede08b0d75b01181f14ac40c2c48aff9f88'
GENERATOR = 'src/' + sdk.text.GENERATOR
PROPS = 'src/' + sdk.SDK + '/tools/wix.props'
CONFIG = 'src/wix/wix/app.config'
ERRORS = 'src/' + sdk.DTF + '/Errors'
ICON = 'src/burn/stub/stub.ico'
STANDARD = 'netstandard.library.2.0.3'


def error_table(text):
    """Reconstruct only the pinned DTF string table format, without deserializing objects."""
    rows = {}
    for line in text.decode('utf-8-sig').splitlines():
        if line and not line.startswith(';'):
            key, value = line.split('=', 1)
            require(len(key) == 4 and key.isascii() and key.isdigit() and key not in rows,
                    'Unexpected or repeated DTF error number')
            rows[key] = value

    def word(value):
        return struct.pack('<I', value)

    def string(raw):
        n = len(raw)
        require(n < 16384, 'Long DTF entry')
        return (bytes([n]) if n < 128 else bytes([128 + n % 128, n // 128])) + raw

    reader = string(b'System.Resources.ResourceReader, mscorlib, Version=2.0.0.0, Culture=neutral, '
                    b'PublicKeyToken=b77a5c561934e089') + string(b'System.Resources.RuntimeResourceSet')
    header = word(0xbeefcace) + word(1) + word(len(reader)) + reader + word(2) + word(len(rows)) + word(0)
    header += b'PADPADP'  # 169-byte header aligned to eight bytes.
    names, values, offsets = bytearray(), bytearray(), {}
    for key, value in sorted(rows.items()):
        index = 5381
        for char in key:
            index = (index * 33 ^ ord(char)) & 0xffffffff
        require(index not in offsets, 'Ambiguous DTF name index')
        offsets[index] = len(names)
        names += string(key.encode('utf-16le')) + word(len(values))
        values += b'\x01' + string(value.encode())
    header += b''.join(word(k) for k in sorted(offsets)) + b''.join(word(offsets[k]) for k in sorted(offsets))
    return len(rows), header + word(len(header) + 4 + len(names)) + names + values


def input_paths(root, source, layout):
    """Map the three staging operations back to source paths. Pin the independent read trace."""
    paths = {'src/' + p.relative_to(root).as_posix() for p in root.rglob('*.cs')}
    for key in sdk.native.sources(source):
        project, leaf = key.split('/', 1)
        paths.add('src/' + sdk.native.PROJECTS[project] + '/' + leaf)
    for key in sdk.burn.sources(source):
        paths.add(('src/' if key.startswith('api/') else 'src/burn/') + key)
    paths.update({'LICENSE.TXT', 'OSMFEULA.txt', 'src/Directory.Build.props', CONFIG,
                  ERRORS + '.resources', 'src/wix/wix/wix.exe.manifest',
                  'src/' + sdk.SDK + '/WixToolset.Sdk.nuspec', 'src/' + sdk.SDK + '/README.md'})
    for p in layout.rglob('*'):
        if p.suffix in ('.targets', '.props'):
            paths.add('src/' + sdk.SDK + '/' + p.relative_to(layout).as_posix().replace(sdk.ID, 'WixToolset.Sdk'))
    trace = ''.join(f'wix-{sdk.WIX_REVISION}/{p}\n' for p in sorted(paths))
    require(len(paths) == 1029 and sha(trace.encode()) == PATHS, 'Review changed WiX source selection')
    return paths


def with_notice(source, result):
    """Preserve the XML prolog comment dropped by ElementTree when writing the old config."""
    marker = b'<configuration>'
    prefix, _, _ = source.partition(marker)
    _, _, body = result.partition(marker)
    require(source.count(marker) == result.count(marker) == 1 and b'Microsoft Reciprocal License' in prefix
            and b'Microsoft Reciprocal License' not in result, 'Review WiX configuration notices')
    return prefix + marker + body


def notices(config, netstandard, texts, report):
    files = report['package']['files']
    with ZipFile(sdk.original(netstandard, sdk.framework.PACKAGES[STANDARD])) as package:
        mit = package.read('LICENSE.TXT')
    simple = texts['src/api/wix/WixToolset.Data/Json/SimpleJson.cs'].split(b'// VERSION:')[0]
    simple += mit[mit.index(b'Permission is hereby granted'):]
    require(sha(simple) == files['notices/SimpleJson.txt'] and sha(texts['LICENSE.TXT']) == MS_RL
            and all(sha(texts[n]) == files['upstream/' + n] for n in ('LICENSE.TXT', 'OSMFEULA.txt')),
            'Different private license evidence')
    changes = report['managed']['bindings']['net472/x64']['newerLocalVersions']
    legacy = {'System.Collections.Immutable', 'System.Runtime.CompilerServices.Unsafe'}
    tokens = {name: dict(token='b03f5f7f11d50a3a' if name in legacy else 'cc7b13ffcd2ddd51') for name in changes}
    sdk.apply_bindings(config, tokens, changes)
    result = config.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    require(len(changes) == 7 and all(sha(result) == files[f'tools/net472/{a}/wix.exe.config'] for a in sdk.ARCHES),
            'Different private CLI redirects')
    return {'notices/SimpleJson.txt': simple, 'adapted/' + CONFIG: with_notice(texts[CONFIG], result)}


def products(archives):
    manifest = ROOT / 'docs/rust/candidate-e2845a6c.sha256'
    pins = {k: v for v, k in (s.split() for s in manifest.read_text().splitlines())}
    hashes, records = {}, []
    for arch, suffix in ARCHES.items():
        name = f'private-rust-msi-{suffix}-{REVISION}.zip'
        with archive(original(archives, name, pins)) as product:
            sdk_record = json.loads(product.read('sdk.json'))
            files = private_receipts.verify(sdk_record, True)
            facts = json.loads(product.read('build.json'))
            hashes[arch] = sha(product.read('prototype.msi'))
        host = sdk.audit.host_files(files, 'x64')
        require(facts['architecture'] == arch and facts['revision'] == REVISION
                and facts['sha256'] == facts['repeatedSha256'] == hashes[arch]
                and facts['sdkSha256'] == sdk_record['package']['sha256']
                and facts['sourceBinder']['generatorSha256'] == sdk.text.MODIFIED
                and facts['sourceBinder']['compilerSha256'] == sdk.binding.canonical(host)
                and 'WixToolset.Dtf.WindowsInstaller.dll' not in host, 'Different product binding')
        payload = [*facts['files'].values(), facts['eventMessages']['sha256'], facts['processGuard']['sha256']]
        require(len(payload) == 13 and set(files.values()).isdisjoint(payload), 'SDK member in product')
        records.append(sdk_record)
    require(records[0]['managed'] == records[1]['managed'], 'Different SDK compilation records')
    return hashes, records[0]


def check_texts(texts):
    for name, data in texts.items():
        path = PurePosixPath(name)
        require(not path.is_absolute() and '..' not in path.parts and '\\' not in name
                and path.suffix.lower() in {'.cs', '.cpp', '.h', '.props', '.vcxproj', '.targets', '.manifest',
                                           '.txt', '.mc', '.rc', '.md', '.nuspec', '.config'}
                and '\0' not in data.decode('utf-8-sig'), 'Unexpected WiX text input ' + name)


def review(archives, source, netstandard, output):
    hashes, record = products(archives)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        layout = root / 'layout'
        sdk.stage(source, root, layout, binder=True)
        paths = input_paths(root, source, layout)
        paths.add(ERRORS + '.txt')
        with tarfile.open(fileobj=sdk.original(source, sdk.WIX_SOURCE), mode='r:gz') as tree:
            texts = {name: tree.extractfile(member).read() for member in tree
                     if (name := member.name.removeprefix(f'wix-{sdk.WIX_REVISION}/')) in paths}
        require(texts.keys() == paths, 'Incomplete WiX text selection')
        excluded = {p: sha(texts.pop(p)) for p in (ICON, ERRORS + '.resources')}
        count, data = error_table(texts[ERRORS + '.txt'])
        require(count == 396 and data.count(b'\n') == 29 and sha(data.replace(b'\n', b'\r\n')) ==
                excluded[ERRORS + '.resources'], 'Different original DTF resource')
        texts.update(notices(root / 'wix.exe.config', netstandard, texts, record))
        texts['adapted/' + GENERATOR] = (root / sdk.text.GENERATOR).read_bytes()
        texts['adapted/' + PROPS] = (layout / 'tools/wix.props').read_bytes()
        require(sha(texts['adapted/' + PROPS]) == record['package']['files']['tools/wix.props'], 'Different props')
    check_texts(texts)
    report = dict(revision=REVISION, msiSha256=hashes, sourceRevision=sdk.WIX_REVISION, sourceSha256=sdk.WIX_SOURCE,
                  selectedPathsSha256=PATHS, excluded=excluded, dtfMessages=count, regeneratedDtfSha256=sha(data),
                  sdkSha256=record['package']['sha256'], configNoticeRestoredInSelectionOnly=True,
                  sdkRebuilt=False, operatorVerified=False, distributionApproved=False, textFiles=len(texts))
    texts['selection.json'] = encode(report)
    texts['SHA256SUMS'] = ''.join(f'{sha(v)}  {k}\n' for k, v in sorted(texts.items())).encode()
    write(output, texts)
    return dict(report, zipSha256=sha(output.read_bytes()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, help='Private QA ZIP or its archives directory')
    parser.add_argument('source', type=Path, help='Pinned upstream WiX 6.0.2 source TAR.GZ')
    parser.add_argument('netstandard', type=Path, help='Pinned NETStandard.Library 2.0.3 NuGet file for MIT text')
    parser.add_argument('output', type=Path, help='New private review ZIP, unsuitable for SDK builds or transfer')
    print(encode(review(**vars(parser.parse_args()))).decode(), end='')
