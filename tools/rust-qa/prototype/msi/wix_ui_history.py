"""Static FireGiant UI comparison. Use the pinned test inputs in a private Linux workspace."""
import argparse
import datetime
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
import tempfile
import uuid
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_distribution as ui
import wix_fixture_actions as fixtures
from linked_inputs import require, sha, uint, ushort

UI_MSI = '75decf29c7889e62017bff16785b829c50c8c094e17b2e44602e61115b8f8b42'
LICENSE_RTF = '0b73c0012454f2bf79ed41108ca966efc100515b1fdae767f0b7e93eadaa930a'
PLACEHOLDER = '71cc7b6d461580abf8042f945c8a8f7c460fdce3158c69b4a20e9870f3b47bd3'
VERSION = 'FireGiant - WiX Toolset (3.11.20530.44317)'


def image_info(data):
    pe = uint(data, 60)
    require(data[:2] == b'MZ' and data[pe:pe + 4] == b'PE\0\0', 'Expected PE image')
    start = pe + 24 + ushort(data, pe + 20)
    require(ushort(data, pe + 4) == 332 and ushort(data, pe + 24) == 267, 'Expected PE32 x86')
    sections = [struct.unpack_from('<8s4I', data, start + i * 40) for i in range(ushort(data, pe + 6))]

    def locate(rva):
        for _, _, address, length, offset in sections:
            if address <= rva < address + length:
                return offset + rva - address
        raise ValueError('Unmapped address')

    _, _, _, length, offset = sections[0]
    require(sections[0][0].rstrip(b'\0') == b'.text', 'Wrong first section')
    text = data[offset:offset+length]
    base = pe + 24 + 96
    exports = locate(uint(data, base))
    count, table = uint(data, exports + 24), locate(uint(data, exports + 32))
    names = []
    for index in range(count):
        pos = locate(uint(data, table + index * 4))
        names.append(data[pos:data.index(0, pos)].decode('ascii'))
    require(names == ['PrintEula', 'ValidatePath'], 'Different action names')
    debug, size = struct.unpack_from('<II', data, base + 48)
    first = locate(debug)
    entry, = [i for i in range(first, first + size, 28) if uint(data, i + 12) == 2]
    record = uint(data, entry + 24)
    require(data[record:record+4] == b'RSDS', 'Different debug record')
    identity = str(uuid.UUID(bytes_le=data[record + 4:record + 20]))
    age = uint(data, record + 20)
    path = data[record + 24:data.index(0, record + 24)].decode()
    require(path.endswith('\\x86\\uica.pdb'), 'Different debug path')
    stamp = datetime.datetime.fromtimestamp(uint(data, pe + 8), datetime.timezone.utc)
    return dict(sha256=sha(data), linker=list(data[pe + 26:pe + 28]), peTimeUtc=stamp.isoformat(),
                codeViewGuid=identity, age=age, textBytes=length, textSha256=sha(text), exports=names,
                certificateTableBytes=uint(data, base + 36))


def reference(key, raw, expected):
    require(sha(raw) == fixtures.ARCHIVES[key + '.zip'], 'Release digest differs')
    with ZipFile(BytesIO(raw)) as archive:
        dll = archive.read('WixUIExtension.dll')
        start = dll.index(b'MSCF\0\0\0\0')
        size = uint(dll, start + 8)
        cab = dll[start:start+size]
        for name in ('7', '8', '9'):
            require(fixtures.extract(cab, 'Cab', name) == expected, 'Unexpected RTF')
        return image_info(fixtures.extension(dll, start, size, '6'))


def source_check(raw, expected, version, target, file_hash):
    require(sha(raw) == expected, 'Source digest differs')
    matched, count, occurrences = [], 0, 0
    with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as tree:
        relative = 'src/ext/UI/wixlib/License.rtf' if version.startswith('wix-') else 'src/ext/UIExtension/wixlib/License.rtf'
        require(tree.extractfile(version + '/' + relative).read() == target, 'Different license placeholder')
        for member in tree:
            if not member.isfile():
                continue
            count += 1
            require(member.name.split('/')[-1].lower() != 'cab1.cab', 'Recheck external cabinet')
            if member.size > 2020:
                continue
            data = tree.extractfile(member).read()
            for variant in (data, data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')):
                if len(variant) == 1010:
                    occurrences += 1
                    # Compare only the historical MSI metadata. Authenticate each archive with SHA-256.
                    if hashlib.md5(variant, usedforsecurity=False).digest() == file_hash:
                        matched.append(member.name)
    return dict(regularFiles=count, rawAndCrlfCandidates=occurrences, productMatches=matched)


def inspect(area):
    upstream = fixtures.checked(area / 'wix6.tar.gz', fixtures.WIX_SOURCE)
    with tarfile.open(fileobj=BytesIO(upstream), mode='r:gz') as tree:
        raw = tree.extractfile('wix-' + fixtures.WIX_REVISION + '/' + fixtures.FIXTURES['ui'][0]).read()
    require(sha(raw) == UI_MSI, 'Unexpected test MSI')
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / 'ui.msi'
        path.write_bytes(raw)
        return compare(area, raw, path)


def compare(area, raw, path):
    def read(command, *args):
        return subprocess.check_output(['msiinfo', command, path, *args], timeout=30)
    require(('Application: ' + VERSION).encode() in read('suminfo').splitlines(), 'Different MSI summary')
    require(read('export', 'CustomAction').splitlines()[3:] == [
        b'WixUIValidatePath\t65\tWixUIWixca\tValidatePath\t', b'WixUIPrintEula\t65\tWixUIWixca\tPrintEula\t'],
        'Different calls')
    require(read('export', 'File').splitlines()[3:] == [
        b'Product.wxs\tProductComponent\tProduct.wxs\t1010\t\t\t512\t1'], 'Different file')
    require(read('export', 'Media').splitlines()[3:] == [b'1\t1\t\tcab1.cab\t\t'], 'Different media')
    require(b'cab1.cab' not in read('streams').splitlines(), 'Check storage')
    parts = read('export', 'MsiFileHash').splitlines()[3].split(b'\t')
    file_hash = struct.pack('<4i', *map(int, parts[2:]))
    control = read('export', 'Control')
    rtf = control.split(b'LicenseAgreementDlg\tLicenseText\tScrollableText\t', 1)[1].split(b'\tBannerBitmap\t', 1)[0]
    rtf = rtf[rtf.index(b'{\\rtf1'):]
    require(sha(rtf) == PLACEHOLDER and raw.count(rtf) == 1 and b'Lorem ipsum' in rtf, 'Different RTF')
    expected = rtf[:-1] + b'\0'
    require(sha(expected) == LICENSE_RTF, 'Unexpected substitution')
    image = fixtures.member(raw, 'Compound', fixtures.FIXTURES['ui'][1])
    require(sha(image) == ui.ACTION and '3.11.100.17619'.encode('utf-16le') in image, 'Different action')
    actual = image_info(image)
    pe = uint(image, 60)
    start = uint(image, pe + 24 + 96 + 32)
    blob = image[start + 8:start + uint(image, start)]
    certs = subprocess.check_output(['openssl', 'pkcs7', '-inform', 'DER', '-print_certs', '-noout'],
                                    input=blob, timeout=30)
    require(any(line.startswith(b'subject=') and b'O=FireGiant, CN=FireGiant' in line
                for line in certs.splitlines()), 'Review certificate subject')
    refs = {tag: reference(tag, (area / (tag + '.zip')).read_bytes(), expected)
            for tag in ('wix311rtm', 'wix3111rtm', 'wix3112rtm')}
    for entry in refs.values():
        require(all(actual[k] != entry[k] for k in ('codeViewGuid', 'textSha256')), 'Review new match')
    source = {}
    for filename, pin, prefix in [('wix6.tar.gz', fixtures.WIX_SOURCE, 'wix-' + fixtures.WIX_REVISION),
                                  ('firegiant.tar.gz', ui.FORK_SHA, 'wix3-' + ui.FORK),
                                  ('wix3111rtm.tar.gz', fixtures.ARCHIVES['wix3111rtm.tar.gz'],
                                   'wix3-' + fixtures.REVISIONS['wix3111rtm'])]:
        source[filename] = source_check((area / filename).read_bytes(), pin, prefix, expected, file_hash)
    return dict(fireGiant=actual, references=refs, summaryApplication=VERSION, rtfSha256=sha(rtf),
                sourceRtfSha256=sha(expected), externalProductHash=file_hash.hex(), sources=source,
                signatureVerified=False, buildIdentified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('area', type=Path)
    print(json.dumps(inspect(parser.parse_args().area), indent=2, sort_keys=True))
