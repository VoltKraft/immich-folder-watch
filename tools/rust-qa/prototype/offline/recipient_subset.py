"""Recreate the recipient's temporary WiX archive from verified data without importing its build scripts."""
import gzip
from hashlib import sha256
from io import BytesIO
import json
import struct
import tarfile
from zipfile import ZipFile

PREFIX = 'wix-b3f340393117094a75ea8ced77f2357e4aa095e7/'
ERRORS = 'src/dtf/WixToolset.Dtf.WindowsInstaller/Errors'
ICON = 'src/burn/stub/stub.ico'
RESOURCE = 'eaa880aa657c889822aa74d0faefcd4c530bb3bc3de294c1f0c4ea8382559edc'
CONTENTS = {
    'selected': 'e10b5cbefeb07dcbcfa621f5500f363a43a341ccccc750b30dafa16a5e8c05a9',
    'edited': '172ee7cf1c6fdf5bbfd93c6baa3144db217f8fadb103359d855989b338724566',
}


def sha(data):
    return sha256(data).hexdigest()


def string(data):
    length = len(data)
    if length >= 16384:
        raise ValueError('Long DTF string')
    size = bytes([length]) if length < 128 else bytes([128 | (length & 127), length >> 7])
    return size + data


def resource(text):
    """Independently encode the 396 DTF strings as data. Never load a .NET resource."""
    messages = {}
    for line in text.decode('utf-8-sig').splitlines():
        if line and not line.startswith(';'):
            key, value = line.split('=', 1)
            if len(key) != 4 or not key.isascii() or not key.isdigit() or key in messages:
                raise ValueError('Invalid DTF error number')
            messages[key] = value
    if len(messages) != 396:
        raise ValueError('Expected 396 DTF messages')

    types = (string(b'System.Resources.ResourceReader, mscorlib, Version=2.0.0.0, Culture=neutral, '
                    b'PublicKeyToken=b77a5c561934e089') + string(b'System.Resources.RuntimeResourceSet'))
    header = struct.pack('<III', 0xBEEFCACE, 1, len(types)) + types + struct.pack('<III', 2, len(messages), 0)
    header += b'PADPADP'[:(-len(header)) % 8]
    names, values, index = bytearray(), bytearray(), {}
    for key in sorted(messages):
        code = 5381
        for char in key:
            code = ((code * 33) ^ ord(char)) & 0xFFFFFFFF
        if code in index:
            raise ValueError('Repeated DTF index')
        index[code] = len(names)
        names.extend(string(key.encode('utf-16le')) + struct.pack('<I', len(values)))
        values.extend(b'\x01' + string(messages[key].encode()))
    ordered = sorted(index)
    header += struct.pack('<396I', *ordered) + struct.pack('<396I', *(index[k] for k in ordered))
    data = header + struct.pack('<I', len(header) + 4 + len(names)) + names + values
    # Match the historical line-ending conversion, including bytes in the header.
    return data.replace(b'\n', b'\r\n')


def source_files(route, folder, pins):
    def checked(name):
        data = (folder / name).read_bytes()
        if sha(data) != pins[name]:
            raise ValueError('Changed subset input ' + name)
        return data

    if route not in CONTENTS:
        raise ValueError('Expected a WiX subset route')
    name = 'texts-edited.zip' if route == 'edited' else 'texts-originals.zip'
    with ZipFile(BytesIO(checked(name))) as archive:
        paths = archive.namelist()
        if len(set(paths)) != len(paths):
            raise ValueError('Repeated WiX ZIP member')
        files = {path: archive.read(path) for path in paths
                 if route == 'selected' or path.startswith('src/') or path in ('LICENSE.TXT', 'OSMFEULA.txt')}
    table = resource(files.pop(ERRORS + '.txt'))
    if sha(table) != RESOURCE or ICON in files or ERRORS + '.resources' in files:
        raise ValueError('Different historical resource or extra binary')
    files[ERRORS + '.resources'] = table
    files[ICON] = checked('stub.ico')
    hashes = {path: sha(data) for path, data in files.items()}
    manifest = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
    if len(files) != 1029 or sha(manifest) != CONTENTS[route]:
        raise ValueError('Different WiX subset contents')
    return files


def compressed_digest(files):
    """Mirror the pinned GNU TAR layout and the build interpreter's gzip defaults."""
    output = BytesIO()
    with gzip.GzipFile(filename='', mode='wb', fileobj=output, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w', format=tarfile.GNU_FORMAT) as archive:
            for name, data in sorted(files.items()):
                entry = tarfile.TarInfo(PREFIX + name)
                entry.size = len(data)
                archive.addfile(entry, BytesIO(data))
    return sha(output.getbuffer())


def verify(route, folder, pins, expected):
    actual = compressed_digest(source_files(route, folder, pins))
    if actual != expected:
        raise ValueError('Different regenerated WiX archive. Check the source route and compression environment')
    return actual
