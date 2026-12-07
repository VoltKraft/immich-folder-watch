"""Bind the authenticated pre-signing client to the bytes of one verified private MSI."""
import ctypes
from ctypes import wintypes
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import tempfile


RT_RCDATA = 10
PACKAGE_DIGEST = 24001
NEUTRAL = 0


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require_unsigned_x64(path):
    with path.open('rb') as stream:
        dos = stream.read(64)
        if len(dos) != 64 or dos[:2] != b'MZ':
            raise ValueError('Expected an unsigned x64 Windows client.')
        stream.seek(struct.unpack_from('<I', dos, 60)[0])
        pe = stream.read(24)
        if len(pe) != 24 or pe[:6] != b'PE\x00\x00\x64\x86':
            raise ValueError('The upgrade client is not an x64 PE.')
        optional = stream.read(struct.unpack_from('<H', pe, 20)[0])
        if (len(optional) < 152 or struct.unpack_from('<H', optional)[0] != 0x20b or
                struct.unpack_from('<I', optional, 108)[0] < 5 or any(optional[144:152])):
            raise ValueError('Bind the unmodified PE32+ compiler product before signing.')


def resource_api():
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    ptr = ctypes.c_void_p
    for name, result, args in (
        ('LoadLibraryExW', ptr, [wintypes.LPCWSTR, ptr, wintypes.DWORD]),
        ('FreeLibrary', wintypes.BOOL, [ptr]),
        ('FindResourceExW', ptr, [ptr, ptr, ptr, wintypes.WORD]),
        ('SizeofResource', wintypes.DWORD, [ptr, ptr]),
        ('LoadResource', ptr, [ptr, ptr]),
        ('LockResource', ptr, [ptr]),
        ('BeginUpdateResourceW', ptr, [wintypes.LPCWSTR, wintypes.BOOL]),
        ('UpdateResourceW', wintypes.BOOL, [ptr, ptr, ptr, wintypes.WORD, ptr, wintypes.DWORD]),
        ('EndUpdateResourceW', wintypes.BOOL, [ptr, wintypes.BOOL]),
    ):
        function = getattr(api, name)
        function.restype, function.argtypes = result, args
    return api


def checked(value):
    if not value:
        raise ctypes.WinError(ctypes.get_last_error())
    return value


def package_digest(api, path):
    # Map resources only. Never invoke the input program while constructing its package.
    module = checked(api.LoadLibraryExW(str(path), None, 0x40))  # LOAD_LIBRARY_AS_DATAFILE_EXCLUSIVE
    try:
        record = api.FindResourceExW(module, RT_RCDATA, PACKAGE_DIGEST, NEUTRAL)
        if not record and ctypes.get_last_error() in (1812, 1813, 1814, 1815):
            return None
        checked(record)
        if api.SizeofResource(module, record) != 32:
            raise ValueError('Expected one binary SHA-256 resource.')
        data = checked(api.LoadResource(module, record))
        return ctypes.string_at(checked(api.LockResource(data)), 32)
    finally:
        checked(api.FreeLibrary(module))


def seal_client(client, receipt, output, installer_sha256):
    compiler = json.loads(receipt.read_bytes())
    if (compiler['target'] != 'x86_64-pc-windows-msvc' or
            not re.fullmatch('[0-9a-f]{40}', compiler['revision']) or
            not re.fullmatch('[0-9a-f]{64}', compiler['sha256'])):
        raise ValueError('Unexpected installer client compiler receipt.')
    content = bytes.fromhex(installer_sha256)
    if len(content) != 32:
        raise ValueError('Expected one complete MSI SHA-256.')
    api = resource_api()
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / output.name
        shutil.copyfile(client, candidate)
        if sha(candidate) != compiler['sha256']:
            raise ValueError('The unsealed client differs from its compiler receipt.')
        require_unsigned_x64(candidate)
        if package_digest(api, candidate) is not None:
            raise ValueError('The compiler client already contains a package digest.')
        update = checked(api.BeginUpdateResourceW(str(candidate), False))
        try:
            data = (ctypes.c_ubyte * len(content)).from_buffer_copy(content)
            checked(api.UpdateResourceW(update, RT_RCDATA, PACKAGE_DIGEST, NEUTRAL, data, len(content)))
        except BaseException:
            api.EndUpdateResourceW(update, True)
            raise
        checked(api.EndUpdateResourceW(update, False))
        if package_digest(api, candidate) != content:
            raise ValueError('The sealed client does not identify the built MSI.')
        candidate.rename(output)
    return dict(revision=compiler['revision'], compilerReceiptSha256=sha(receipt),
                unsealedSha256=compiler['sha256'], sealedSha256=sha(output),
                resourceType=RT_RCDATA, resourceId=PACKAGE_DIGEST, language=NEUTRAL,
                embeddedMsiSha256=content.hex())
