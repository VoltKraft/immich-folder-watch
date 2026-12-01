"""Observe NTFS file names and link state through the same shared read handle across removal."""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import tempfile


class StandardInfo(ctypes.Structure):
    _fields_ = [('allocation', ctypes.c_int64), ('size', ctypes.c_int64),
                ('links', wintypes.DWORD), ('delete_pending', ctypes.c_ubyte),
                ('directory', ctypes.c_ubyte)]


class LinkInfo(ctypes.Structure):
    _fields_ = [('accessible', wintypes.ULONG), ('total', wintypes.ULONG),
                ('delete_pending', ctypes.c_ubyte), ('directory', ctypes.c_ubyte)]


class IoStatus(ctypes.Structure):
    _fields_ = [('status', ctypes.c_void_p), ('information', ctypes.c_size_t)]


def observe(root):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                          wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    open_file.restype = wintypes.HANDLE
    query = kernel.GetFileInformationByHandleEx
    query.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    query.restype = wintypes.BOOL
    final_name = kernel.GetFinalPathNameByHandleW
    final_name.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    final_name.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.DeleteFileW.argtypes = [wintypes.LPCWSTR]
    kernel.DeleteFileW.restype = wintypes.BOOL
    kernel.SetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    kernel.SetFileInformationByHandle.restype = wintypes.BOOL
    query_native = ctypes.WinDLL('ntdll').NtQueryInformationFile
    query_native.argtypes = [wintypes.HANDLE, ctypes.POINTER(IoStatus), wintypes.LPVOID, wintypes.ULONG, ctypes.c_int]
    query_native.restype = wintypes.LONG

    def snapshot(handle):
        raw = ctypes.create_string_buffer(65540)
        ctypes.set_last_error(0)
        name_ok = bool(query(handle, 2, raw, len(raw)))
        name_error = ctypes.get_last_error()
        size = int.from_bytes(raw.raw[:4], 'little')
        assert not name_ok or size <= len(raw) - 4 and size % 2 == 0
        info = StandardInfo()
        ctypes.set_last_error(0)
        standard_ok = bool(query(handle, 1, ctypes.byref(info), ctypes.sizeof(info)))
        standard_error = ctypes.get_last_error()
        normalized = ctypes.create_unicode_buffer(32768)
        ctypes.set_last_error(0)
        chars = final_name(handle, normalized, len(normalized), 4)  # VOLUME_NAME_NONE
        final_error = ctypes.get_last_error()
        assert chars < len(normalized)
        ios, links = IoStatus(), LinkInfo()
        status = query_native(handle, ctypes.byref(ios), ctypes.byref(links), ctypes.sizeof(links), 54)
        return {'name': raw.raw[4:4+size].decode('utf-16-le') if name_ok else None,
                'nameOk': name_ok, 'nameLastError': name_error, 'standardOk': standard_ok,
                'finalName': normalized.value if chars else None, 'finalNameLastError': final_error,
                'standardLastError': standard_error, 'links': info.links if standard_ok else None,
                'deletePending': bool(info.delete_pending) if standard_ok else None,
                'fileStandardLink': {'ntstatus': hex(status & 0xFFFFFFFF), 'returned': ios.information,
                                     'accessible': links.accessible if status == 0 else None,
                                     'total': links.total if status == 0 else None,
                                     'deletePending': bool(links.delete_pending) if status == 0 else None}}

    assert ctypes.sizeof(StandardInfo) == 24 and ctypes.sizeof(LinkInfo) == 12
    media, outside = root / 'media', root / 'outside'
    media.mkdir()
    outside.mkdir()
    observations = {}
    for mode in ('unlink', 'move-then-unlink', 'hard-link', 'win32-delete', 'legacy-disposition', 'legacy-hard-link'):
        source = media / (mode + '.jpg')
        other = outside / source.name
        source.write_bytes(b'isolated NTFS name observation')
        file = open_file(str(source), 0x80000000, 7, None, 3, 0x00200000, None)
        if file == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            states = {'before': snapshot(file)}
            assert states['before']['nameOk'] and states['before']['links'] == 1
            if mode == 'move-then-unlink':
                source.rename(other)
                states['afterMove'] = snapshot(file)
                other.unlink()
            elif mode in ('hard-link', 'legacy-hard-link'):
                other.hardlink_to(source)
                states['twoNames'] = snapshot(file)
                if mode == 'hard-link':
                    source.unlink()
            elif mode == 'win32-delete':
                if not kernel.DeleteFileW(str(source)):
                    raise ctypes.WinError(ctypes.get_last_error())
            elif mode == 'unlink':
                source.unlink()
            if mode in ('legacy-disposition', 'legacy-hard-link'):
                delete = open_file(str(source), 0x10000, 7, None, 3, 0x00200000, None)
                if delete == wintypes.HANDLE(-1).value:
                    raise ctypes.WinError(ctypes.get_last_error())
                flag = ctypes.c_ubyte(1)
                try:
                    if not kernel.SetFileInformationByHandle(delete, 4, ctypes.byref(flag), 1):
                        raise ctypes.WinError(ctypes.get_last_error())
                finally:
                    kernel.CloseHandle(delete)
            states['afterUnlink'] = snapshot(file)
            if mode == 'hard-link':
                assert other.read_bytes() == b'isolated NTFS name observation'
                other.rename(source)
                states['restoredName'] = snapshot(file)
            for sample in states.values():
                assert sample['fileStandardLink']['ntstatus'] == '0x0' and sample['fileStandardLink']['returned'] == 12
            expected = 1 if mode in ('hard-link', 'legacy-hard-link') else 0
            unlinked = states['afterUnlink']['fileStandardLink']
            assert unlinked['deletePending'] and unlinked['accessible'] == expected
            if mode == 'hard-link':
                assert states['restoredName']['fileStandardLink']['accessible'] == 1
            observations[mode] = states
        finally:
            if not kernel.CloseHandle(file):
                raise ctypes.WinError(ctypes.get_last_error())
    return observations


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as area:
        print(json.dumps(observe(Path(area))))
