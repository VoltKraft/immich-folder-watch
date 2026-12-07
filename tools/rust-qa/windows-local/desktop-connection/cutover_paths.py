"""Read-only comparison of both spellings of the same original candidate in the failed guest."""
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import sys

if os.environ['COMPUTERNAME'] != 'IFW-DESKTOP-QA' or os.environ['USERNAME'] != 'ifw-ui':
    raise SystemExit('Expected the disposable standard account.')
candidate = Path(r'C:\ifw-runtime\msi-state\candidate\prototype.msi')
kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.GetVolumeNameForVolumeMountPointW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
volume = ctypes.create_unicode_buffer(50)
if not kernel.GetVolumeNameForVolumeMountPointW(candidate.anchor, volume, len(volume)):
    raise ctypes.WinError(ctypes.get_last_error())
msi = ctypes.WinDLL('msi')
msi.MsiOpenPackageW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.UINT)]
msi.MsiCloseHandle.argtypes = [wintypes.UINT]
result = {}
for path in [str(candidate), volume.value + str(candidate.relative_to(candidate.anchor))]:
    with open(path, 'rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    handle = wintypes.UINT()
    status = msi.MsiOpenPackageW(path, ctypes.byref(handle))
    close = msi.MsiCloseHandle(handle) if handle.value else None
    result[path] = dict(sha256=digest, openPackageStatus=status, closeStatus=close)
print('Read-only MsiOpenPackageW observation ' + json.dumps(result), file=sys.stderr)
sys.exit(1)  # Return diagnostics through the failed observer channel.
