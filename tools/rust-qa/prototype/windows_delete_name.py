"""Observe NTFS file names and link state through the same shared read handle across removal."""
import ctypes
from ctypes import wintypes
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile


class StandardInfo(ctypes.Structure):
    _fields_ = [('allocation', ctypes.c_int64), ('size', ctypes.c_int64),
                ('links', wintypes.DWORD), ('delete_pending', ctypes.c_ubyte),
                ('directory', ctypes.c_ubyte)]


class LinkInfo(ctypes.Structure):
    _fields_ = [('accessible', ctypes.c_uint32), ('total', ctypes.c_uint32),
                ('delete_pending', ctypes.c_ubyte), ('directory', ctypes.c_ubyte)]


class IoStatus(ctypes.Structure):
    _fields_ = [('status', ctypes.c_void_p), ('information', ctypes.c_size_t)]


def link_alignment(handle, query, dos_error):
    """Keep the handle and aligned IO_STATUS_BLOCK fixed, varying only the class 54 output address."""
    storage = (ctypes.c_uint64 * 2)()
    ios = IoStatus()
    if ctypes.sizeof(LinkInfo) != 12 or ctypes.addressof(storage) % 8 or ctypes.addressof(ios) % 8:
        raise RuntimeError('Unexpected class 54 test buffer layout.')
    samples = []
    for offset in (0, 4):
        # Both views fit the allocation. Pass the record size, never the surrounding 16 bytes.
        ctypes.memset(ctypes.addressof(storage), 0, ctypes.sizeof(storage))
        ctypes.memset(ctypes.addressof(ios), 0, ctypes.sizeof(ios))
        links = LinkInfo.from_buffer(storage, offset)
        size = ctypes.sizeof(links)
        status = query(handle, ctypes.byref(ios), ctypes.byref(links), size, 54)
        valid = status == 0 and ios.information == size
        samples.append(dict(bufferMod8=ctypes.addressof(links) % 8, ioStatusMod8=ctypes.addressof(ios) % 8,
                            requested=size, ntstatus=hex(status & 0xFFFFFFFF), returned=ios.information,
                            win32Error=dos_error(status) if status else 0,
                            accessible=links.accessible if valid else None, total=links.total if valid else None,
                            deletePending=bool(links.delete_pending) if valid else None))
    return samples


def worker_handle(path, pid):
    """Query this synthetic NTFS file and report whether the selected watcher holds it."""
    class FileUsers(ctypes.Structure):
        _fields_ = [('count', wintypes.ULONG), ('pids', ctypes.c_size_t * 64)]

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    query = ctypes.WinDLL('ntdll').NtQueryInformationFile
    query.argtypes = [wintypes.HANDLE, ctypes.POINTER(IoStatus), wintypes.LPVOID, wintypes.ULONG, ctypes.c_int]
    query.restype = wintypes.LONG
    file = kernel.CreateFileW(str(path), 0x80000000, 7, None, 3, 0x00200000, None)
    if file == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        ios, users = IoStatus(), FileUsers()
        status = query(file, ctypes.byref(ios), ctypes.byref(users), ctypes.sizeof(users), 47)
        stride = ctypes.sizeof(ctypes.c_size_t)
        payload = users.count * stride
        valid = (status == 0 and users.count <= len(users.pids)
                 and ios.information in (payload, FileUsers.pids.offset + payload))
        pids = users.pids[:users.count] if valid else []
        return {'ntstatus': hex(status & 0xFFFFFFFF), 'returned': ios.information,
                'processCount': users.count if valid else None,
                'identifiedObserver': os.getpid() in pids,
                'workerHoldsFile': pid in pids if valid else None}
    finally:
        if not kernel.CloseHandle(file):
            raise ctypes.WinError(ctypes.get_last_error())


@contextmanager
def cancelable_disposition(path):
    """Keep the Windows delete disposition set until the observer finishes, then cancel it."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.SetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    kernel.SetFileInformationByHandle.restype = wintypes.BOOL
    delete = kernel.CreateFileW(str(path), 0x10000, 7, None, 3, 0x00200000, None)
    if delete == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        def set_disposition(value):
            flag = ctypes.c_ubyte(value)
            if not kernel.SetFileInformationByHandle(delete, 4, ctypes.byref(flag), ctypes.sizeof(flag)):
                raise ctypes.WinError(ctypes.get_last_error())

        set_disposition(True)
        try:
            yield
        finally:
            set_disposition(False)
    finally:
        if not kernel.CloseHandle(delete):
            raise ctypes.WinError(ctypes.get_last_error())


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
    volume_info = kernel.GetVolumeInformationByHandleW
    volume_info.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.LPDWORD,
                            wintypes.LPDWORD, wintypes.LPDWORD, wintypes.LPWSTR, wintypes.DWORD]
    volume_info.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.DeleteFileW.argtypes = [wintypes.LPCWSTR]
    kernel.DeleteFileW.restype = wintypes.BOOL
    kernel.SetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    kernel.SetFileInformationByHandle.restype = wintypes.BOOL
    query_native = ctypes.WinDLL('ntdll').NtQueryInformationFile
    query_native.argtypes = [wintypes.HANDLE, ctypes.POINTER(IoStatus), wintypes.LPVOID, wintypes.ULONG, ctypes.c_int]
    query_native.restype = wintypes.LONG
    dos_error = ctypes.WinDLL('ntdll').RtlNtStatusToDosError
    dos_error.argtypes = [wintypes.LONG]
    dos_error.restype = wintypes.ULONG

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
        guid_name = ctypes.create_unicode_buffer(32768)
        ctypes.set_last_error(0)
        guid_size = final_name(handle, guid_name, len(guid_name), 1)  # VOLUME_NAME_GUID
        guid_error = ctypes.get_last_error()
        assert guid_size < len(guid_name)
        filesystem = ctypes.create_unicode_buffer(64)
        ctypes.set_last_error(0)
        volume_ok = bool(volume_info(handle, None, 0, None, None, None, filesystem, len(filesystem)))
        volume_error = ctypes.get_last_error()
        ios, links = IoStatus(), LinkInfo()
        status = query_native(handle, ctypes.byref(ios), ctypes.byref(links), ctypes.sizeof(links), 54)
        return {'name': raw.raw[4:4+size].decode('utf-16-le') if name_ok else None,
                'nameOk': name_ok, 'nameLastError': name_error, 'standardOk': standard_ok,
                'finalName': normalized.value if chars else None, 'finalNameLastError': final_error,
                'guidName': guid_name.value if guid_size else None, 'guidLastError': guid_error,
                'filesystem': filesystem.value if volume_ok else None, 'volumeLastError': volume_error,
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
    for mode in ('unlink', 'move-then-unlink', 'hard-link', 'win32-delete', 'legacy-disposition', 'legacy-hard-link',
                 'cancel-disposition', 'delete-both-links', 'cancel-final-link'):
        source = media / (mode + '.jpg')
        other = outside / source.name
        source.write_bytes(b'isolated NTFS name observation')
        file = open_file(str(source), 0x80000000, 7, None, 3, 0x00200000, None)
        if file == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            states = {'before': snapshot(file)}
            assert states['before']['nameOk'] and states['before']['links'] == 1
            if mode == 'delete-both-links':
                states['before']['alignment54'] = link_alignment(file, query_native, dos_error)
            if mode == 'move-then-unlink':
                source.rename(other)
                states['afterMove'] = snapshot(file)
                other.unlink()
            elif mode in ('hard-link', 'legacy-hard-link', 'delete-both-links', 'cancel-final-link'):
                other.hardlink_to(source)
                states['twoNames'] = snapshot(file)
                if mode in ('hard-link', 'delete-both-links', 'cancel-final-link'):
                    source.unlink()
                if mode == 'delete-both-links':
                    states['afterFirstRemoval'] = snapshot(file)
                    assert other.read_bytes() == b'isolated NTFS name observation'
                    other.unlink()
                if mode == 'cancel-final-link':
                    states['afterFirstRemoval'] = snapshot(file)
                    with cancelable_disposition(other):
                        states['markedWithDeleterOpen'] = snapshot(file)
                    assert other.read_bytes() == b'isolated NTFS name observation'
                    states['survivingLink'] = snapshot(file)
                    observations[mode] = states
                    continue
            elif mode == 'win32-delete':
                if not kernel.DeleteFileW(str(source)):
                    raise ctypes.WinError(ctypes.get_last_error())
            elif mode == 'unlink':
                source.unlink()
            if mode in ('legacy-disposition', 'legacy-hard-link', 'cancel-disposition'):
                delete = open_file(str(source), 0x10000, 7, None, 3, 0x00200000, None)
                if delete == wintypes.HANDLE(-1).value:
                    raise ctypes.WinError(ctypes.get_last_error())
                flag = ctypes.c_ubyte(1)
                try:
                    if not kernel.SetFileInformationByHandle(delete, 4, ctypes.byref(flag), 1):
                        raise ctypes.WinError(ctypes.get_last_error())
                    states['markedWithDeleterOpen'] = snapshot(file)
                    if mode == 'cancel-disposition':
                        flag.value = 0
                        if not kernel.SetFileInformationByHandle(delete, 4, ctypes.byref(flag), 1):
                            raise ctypes.WinError(ctypes.get_last_error())
                        states['clearedWithDeleterOpen'] = snapshot(file)
                finally:
                    kernel.CloseHandle(delete)
            if mode == 'cancel-disposition':
                source.rename(other)
                assert other.read_bytes() == b'isolated NTFS name observation'
                states['movedOutsideAfterCancel'] = snapshot(file)
                for sample in states.values():
                    assert sample['fileStandardLink']['ntstatus'] == '0x0' and sample['fileStandardLink']['returned'] == 12
                assert states['movedOutsideAfterCancel']['fileStandardLink']['accessible'] == 1
                observations[mode] = states
                continue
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
