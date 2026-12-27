"""Trace KB2937592 in the historical Util companions. Offline Linux only. No execution of archive members."""
import argparse
from base64 import b64decode
import ctypes as c
from hashlib import sha1
import json
from pathlib import Path
import re
import sys
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch
import xml.etree.ElementTree as ET

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import util_sources
import wix_sources
from inventory import require, sha, WIX_SOURCE, WIX_REVISION
from license_review import archive
from wix_license import original

HISTORICAL = '486cd390430486f5a620dc331fb10c632f58a11b579b369e3355ed57d21d15b3'
UPDATE = 'af4622499f3a054c8eef2ced379b24f95af95eca1b8582c22935ed6ceddd1553'
BASE = 'src/wix/test/WixToolsetTest.CoreIntegration/TestData/'
STEM = 'Windows8.1-KB2937592-x86'
REAL = BASE + '.Data/' + STEM + '.msu'
FAKE = BASE + 'MsuPackage/data/test.msu'
CAB = STEM + '.cab'
DIAGNOSTIC = '023ae508b2342fc95152a7207a9094a3dbf4f09cd34b2c4f1743345ca0308515'
TERMS = re.compile(rb'eula|licen[cs]e agreement|license terms|terms of use|redistribution', re.I)


def occurrences(record):
    """Only the final ZIPs in the authenticated comparison carried the source TAR."""
    require(record['sourceSha256'] == WIX_SOURCE and len(record['pairs']) == 26,
            'Different historical coverage')
    items = [dict(run=row['number'], arch=row['arch'], id=row['final'])
             for row in record['pairs'] if row['final'] is not None]
    expected = {(n, arch) for n in range(2, 14) for arch in ('x64', 'arm64')}
    require(len(items) == len({item['id'] for item in items}) == 24
            and {(item['run'], item['arch']) for item in items} == expected,
            'Incomplete final archive list')
    return items


def fixture(source):
    files = {}
    prefix = 'wix-' + WIX_REVISION + '/'
    with tarfile.open(fileobj=original(source, WIX_SOURCE), mode='r|gz') as tree:
        for member in tree:
            if member.name.lower().endswith('.msu'):
                name = member.name.removeprefix(prefix)
                require(member.isfile() and member.name == prefix + name and name not in files,
                        'Unexpected update member')
                files[name] = tree.extractfile(member).read()
    require(files.keys() == {REAL, FAKE} and files[FAKE] == b'This is a fake MSU package\n',
            'Different WiX update fixtures')
    return files[REAL]


def cabinet(raw):
    """Read a verified Microsoft cabinet in memory without using its paths for extraction."""
    lib = c.CDLL('libarchive.so.13')

    def api(name, result, *args):
        fn = getattr(lib, 'archive_' + name)
        fn.restype, fn.argtypes = result, args
        return fn

    ptr = c.c_void_p
    reader = api('read_new', ptr)()
    support = api('read_support_format_cab', c.c_int, ptr)
    start = api('read_open_memory', c.c_int, ptr, c.c_char_p, c.c_size_t)
    header = api('read_next_header', c.c_int, ptr, c.POINTER(ptr))
    name = api('entry_pathname', c.c_char_p, ptr)
    size = api('entry_size', c.c_int64, ptr)
    read = api('read_data', c.c_ssize_t, ptr, ptr, c.c_size_t)
    close = api('read_free', c.c_int, ptr)
    entry, items = ptr(), {}
    require(reader, 'No archive reader')
    try:
        require(support(reader) == 0 and start(reader, raw, len(raw)) == 0, 'Invalid cabinet')
        while True:
            status = header(reader, c.byref(entry))
            if status == 1:
                break
            require(status == 0, 'Unexpected cabinet record')
            key, length = name(entry).decode(), size(entry)
            require(key not in items and 0 <= length <= 16000000, 'Unexpected cabinet member')
            data = c.create_string_buffer(length)
            require(read(reader, data, length) == length, 'Incomplete cabinet member')
            items[key] = data.raw
    finally:
        close(reader)
    return items


def metadata(data):
    require(len(data) == 309544 and sha(data) == UPDATE
            and sha1(data, usedforsecurity=False).hexdigest() == '96a3416d480bd2b54803df26b8e76cd1d0008d43',
            'Different Microsoft update')
    outer = cabinet(data)
    scan = cabinet(outer['WSUSSCAN.cab'])
    catalog = cabinet(scan['package.cab'])
    payload = cabinet(outer[CAB])
    groups = {'msu': outer, 'scan': scan, 'catalog': catalog, 'payload': payload}
    require([len(group) for group in groups.values()] == [4, 1, 4952, 248], 'Different cabinet inventory')
    manifest = ET.fromstring(payload['update.mum'])
    catalog_entry = ET.fromstring(b'<root>' + catalog['core/2858'] + b'</root>').find('.//{*}assembly')
    identity = ET.fromstring(outer[STEM + '.xml']).find('.//{*}assemblyIdentity').attrib
    require(identity['name'] == 'Package_for_KB2937592' and identity['processorArchitecture'] == 'x86'
            and identity['version'] == '6.3.1.0', 'Different package')
    for item in (manifest, catalog_entry):
        require(item.attrib['copyright'] == 'Microsoft Corporation'
                and item.find('{*}assemblyIdentity').attrib == identity
                and item.find('{*}package').attrib['releaseType'] == 'Feature Pack', 'Different publisher or identity')
    file = ET.fromstring(b'<root>' + catalog['extended/2858'] + b'</root>').find('Files/File')
    value = file.find('AdditionalDigest')
    require(file.attrib['FileName'] == CAB and int(file.attrib['Size']) == len(outer[CAB])
            and value.attrib['Algorithm'] == 'SHA256'
            and b64decode(value.text, validate=True).hex() == sha(outer[CAB]), 'Different catalog payload')
    hits = [name for group in groups.values() for name, raw in group.items()
            if TERMS.search(name.encode()) or TERMS.search(raw.replace(b'\x00', b''))]
    return dict(identity=identity, copyright=manifest.attrib['copyright'], bytes=len(data), sha256=UPDATE,
                cabinetSha256=sha(outer[CAB]), entries={key: len(value) for key, value in groups.items()},
                pa30Deltas=sum(raw.startswith(b'PA30') for raw in payload.values()), licensePhraseHits=hits,
                signatureChecked=False, deltasReconstructed=False)


def selections(source):
    """Observe actual staging operations. Do not infer exclusion from filename extensions."""
    sdk = wix_sources.sdk
    extract = tarfile.TarFile.extractfile
    paths = set()

    def record(tree, member):
        paths.add(member if isinstance(member, str) else member.name)
        return extract(tree, member)

    counts = {}
    for reduced, label, expected in ((True, 'product', wix_sources.PATHS), (False, 'diagnostic', DIAGNOSTIC)):
        paths.clear()
        with TemporaryDirectory() as work, patch.object(tarfile.TarFile, 'extractfile', record):
            sdk.stage(source, Path(work) / 'src', Path(work) / 'layout', binder=reduced)
            sdk.burn.sources(source)
            sdk.native.sources(source)
        require(not any(p.lower().endswith('.msu') for p in paths)
                and sha(('\n'.join(sorted(paths)) + '\n').encode()) == expected, 'Unexpected SDK source selection')
        counts[label] = len(paths)
    texts = util_sources.sources(source)
    require(len(texts) == 245 and REAL not in texts and UPDATE not in {sha(v) for v in texts.values()},
            'Unexpected Util selection')
    return dict(counts, util=len(texts))


def products(transfer):
    """Compare complete file hashes. Embedded or transformed fragments are outside this check."""
    pins = {name: digest for digest, name in (s.split() for s in
            (wix_sources.ROOT / 'docs/rust/candidate-e2845a6c.sha256').read_text().splitlines())}
    results = {}
    for arch, suffix in wix_sources.ARCHES.items():
        name = f'private-rust-msi-{suffix}-{wix_sources.REVISION}.zip'
        with archive(wix_sources.original(transfer, name, pins)) as product:
            sdk = wix_sources.private_receipts.verify(json.loads(product.read('sdk.json')), True)
            facts = json.loads(product.read('build.json'))
            digest = sha(product.read('prototype.msi'))
        files = [*facts['files'].values(), facts['eventMessages']['sha256'], facts['processGuard']['sha256']]
        require(facts['revision'] == wix_sources.REVISION and facts['architecture'] == arch
                and digest == facts['sha256'] == facts['repeatedSha256']
                and len(files) == 13 and UPDATE not in files and UPDATE not in sdk.values(),
                'Unexpected product or update match')
        results[arch] = dict(msiSha256=digest, sdkFiles=len(sdk), payloadFiles=len(files))
    return results


def review(report, source, transfer, reference=None):
    copies = occurrences(json.load(original(report, HISTORICAL)))
    raw = fixture(source)
    if reference is not None:
        require(raw == reference.read_bytes(), 'Different external update')
    return dict(sourceSha256=WIX_SOURCE, historicalReportSha256=HISTORICAL, finalArchives=copies,
                member=REAL, placeholder=FAKE, update=metadata(raw), externalBytesCompared=reference is not None,
                excludedFromSelections=selections(source), noWholeFileMatch=products(transfer),
                distributionApproved=False, accessVerified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('report', 'source', 'transfer'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reference', type=Path, help='optional separately authorized Microsoft update file')
    print(json.dumps(review(**vars(parser.parse_args())), indent=2, sort_keys=True))
