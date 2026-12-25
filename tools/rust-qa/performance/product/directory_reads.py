"""Observe directory reads on private tmpfs without consuming the desktop's inotify quota."""
import ctypes
import os
import select
import struct
import threading
import time

# Linux UAPI, linux/fanotify.h. No permission events, child events or mount marks.
ACCESS_DIR = 0x40000001  # FAN_ONDIR | FAN_ACCESS
HEADER = struct.Struct('=IBBHQii')
FID = struct.Struct('=BBH8sIi')


def decode(data, watches):
    while data:
        size, version, _, metadata, mask, fd, _ = HEADER.unpack_from(data)
        if (version != 3 or metadata != HEADER.size or size > len(data)
                or size < metadata+FID.size or fd != -1 or mask != ACCESS_DIR):
            raise ValueError('Unexpected directory record or queue overflow')
        kind, _, length, _, count, handle_type = FID.unpack_from(data, metadata)
        if (kind != 1 or length != size-metadata or not 0 < count <= length-FID.size):
            raise ValueError('Invalid directory file handle')
        start = metadata+FID.size
        yield watches[handle_type, data[start:start+count]]
        data = data[size:]


class DirectoryReads:
    def __init__(self, stack, tree):
        libc = ctypes.CDLL(None, use_errno=True)
        fd = libc.fanotify_init(0x203, 0)  # FAN_REPORT_FID | FAN_NONBLOCK | FAN_CLOEXEC
        if fd < 0:
            raise OSError(ctypes.get_errno(), 'fanotify_init')
        stack.callback(os.close, fd)
        watches = {}
        for index, directory in enumerate(sorted(tree.iterdir())):
            path = os.fsencode(directory)
            handle = ctypes.create_string_buffer(8+128)
            struct.pack_into('=I', handle, 0, 128)
            mount_id = ctypes.c_int()
            if libc.name_to_handle_at(-100, path, handle, ctypes.byref(mount_id), 0):
                raise OSError(ctypes.get_errno(), 'name_to_handle_at')
            count, kind = struct.unpack_from('=Ii', handle)
            key = kind, handle.raw[8:8+count]
            if key in watches or not 0 < count <= 128:
                raise ValueError('Non-unique fixture directory')
            # FAN_MARK_ADD | FAN_MARK_ONLYDIR, AT_FDCWD
            if libc.fanotify_mark(fd, 9, ctypes.c_uint64(ACCESS_DIR), -100, path):
                raise OSError(ctypes.get_errno(), 'fanotify_mark')
            watches[key] = index
        self.count = len(watches)
        self.events = []
        self.overflow = False
        stopped = threading.Event()

        def observe():
            try:
                while not stopped.is_set():
                    if select.select([fd], [], [], .05)[0]:
                        data = os.read(fd, 65536)
                        observed = time.monotonic()
                        self.events.extend((observed, i) for i in decode(data, watches))
            except (OSError, KeyError, ValueError, struct.error):
                self.overflow = True

        reader = threading.Thread(target=observe, daemon=True)
        reader.start()
        stack.callback(reader.join)
        stack.callback(stopped.set)
