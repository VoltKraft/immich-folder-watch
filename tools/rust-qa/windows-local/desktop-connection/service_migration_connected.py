"""Use the same private HTTPS account before and after the retired Windows service."""
from contextlib import contextmanager
import csv
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import ssl
import struct
import subprocess
import time
from uuid import UUID
import zlib

PORT = 39763
URL = f'https://localhost:{PORT}/api'
KEY = b'private-windows-immich-trial'
NAME = 'service-original.png'
FOLDER = Path('C:/IFW Service Photos/FromService')
READY = Path('C:/ifw-runtime/msi-state/connected-watching.json')


def original(sample):
    """Make a second valid original by inserting a PNG text chunk before IEND."""
    end = bytes.fromhex('0000000049454e44ae426082')
    if not sample.startswith(b'\x89PNG\r\n\x1a\n') or not sample.endswith(end):
        raise ValueError('Expected the sealed PNG from the private server fixture.')
    content = b'tEXtSource\0Windows service 1.6.3'
    chunk = struct.pack('>I', len(content) - 4) + content + struct.pack('>I', zlib.crc32(content))
    return sample[:-len(end)] + chunk + end


def config_bytes(data):
    endpoint = b'https://127.0.0.1:1/api'
    key = b'synthetic-key-for-local-test'
    if data.count(endpoint) != 1 or data.count(key) != 1:
        raise ValueError('Expected the isolated service configuration.')
    return data.replace(endpoint, URL.encode('ascii')).replace(key, KEY)


def guest():
    if os.name != 'nt' or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA':
        raise RuntimeError('This fixture requires the disposable Windows desktop.')


@contextmanager
def connected_machine_trust(disk):
    guest()
    disk = Path(disk)
    if disk.resolve() != Path('C:/ifw-runtime/prototype-msi').resolve():
        raise ValueError('The SYSTEM certificate must come from the protected staging directory.')
    cert = (disk/'qa-root.der').read_bytes()
    expected = json.loads((disk/'service-connected.json').read_bytes())['rootDerSha256']
    if hashlib.sha256(cert).hexdigest() != expected:
        raise ValueError('The machine and guest TLS inputs do not match.')
    system32 = Path(os.environ['SystemRoot'])/'System32'
    identity = subprocess.check_output([system32/'whoami.exe', '/user', '/fo', 'csv', '/nh'], timeout=60)
    if next(csv.reader(identity.decode('oem').splitlines()))[1] != 'S-1-5-18':
        raise RuntimeError('Expected LocalSystem to install the private service test root.')

    # Keep the context returned by ADD_NEW. Cleanup then refers to precisely
    # the root installed by this process, including when the trial raises.
    from ctypes import wintypes
    crypt = ctypes.WinDLL(str(system32/'crypt32.dll'), use_last_error=True)
    handle, dword = wintypes.HANDLE, wintypes.DWORD
    crypt.CertOpenStore.argtypes = [ctypes.c_void_p, dword, handle, dword, wintypes.LPCWSTR]
    crypt.CertOpenStore.restype = handle
    crypt.CertAddEncodedCertificateToStore.argtypes = [
        handle, dword, ctypes.c_char_p, dword, dword, ctypes.POINTER(handle)]
    crypt.CertAddEncodedCertificateToStore.restype = wintypes.BOOL
    crypt.CertDeleteCertificateFromStore.argtypes = [handle]
    crypt.CertDeleteCertificateFromStore.restype = wintypes.BOOL
    crypt.CertCloseStore.argtypes = [handle, dword]
    crypt.CertCloseStore.restype = wintypes.BOOL

    def present():
        return any(data == cert for data, encoding, _ in ssl.enum_certificates('ROOT')
                   if encoding == 'x509_asn')

    cert_store_prov_system_w = 10
    cert_system_store_local_machine = 2 << 16
    cert_store_open_existing = 0x4000
    x509_asn_encoding = 1
    cert_store_add_new = 1
    if present():
        raise RuntimeError('The test root was already present.')
    store = crypt.CertOpenStore(cert_store_prov_system_w, 0, None,
                                cert_system_store_local_machine | cert_store_open_existing, 'ROOT')
    if not store:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        context = handle()
        if not crypt.CertAddEncodedCertificateToStore(store, x509_asn_encoding, cert, len(cert),
                                                       cert_store_add_new, ctypes.byref(context)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not present():
                raise RuntimeError('Windows did not expose the private service test root.')
            yield
        finally:
            if not crypt.CertDeleteCertificateFromStore(context):
                raise ctypes.WinError(ctypes.get_last_error())
            if present():
                raise RuntimeError('The private service test root remained after cleanup.')
    finally:
        if not crypt.CertCloseStore(store, 0):
            raise ctypes.WinError(ctypes.get_last_error())


def wait_for(check, seconds, message):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        result = check()
        if result:
            return result
        time.sleep(.3)
    raise TimeoutError(message)


def run_service(disk, windows, donor, photos, ps):
    guest()
    if not (disk/'service-connected.json').is_file():
        raise ValueError('Missing connected service trial inputs.')
    if photos != FOLDER or donor != Path(os.environ['ProgramData'])/'Immich Folder Watch/config.yaml':
        raise ValueError('Unexpected machine source or watched folder.')
    if READY.exists():
        raise ValueError('A prior connected run used this system.')
    logs = donor.parent/'logs'
    def find(pattern):
        for path in sorted(logs.glob('immich-folder-watch-????????.log'), reverse=True):
            found = re.search(pattern, path.read_text(encoding='utf-8-sig', errors='replace'))
            if found:
                return found
        return None
    def state(name):
        service = ps('service')
        return service if service and service['state'] == name else None
    sc = windows/'sc.exe'
    subprocess.run([sc, 'start', 'ImmichFolderWatch'], check=True, timeout=60, capture_output=True)
    try:
        running = wait_for(lambda: state('Running'), 45, 'The released service did not reach Running.')
        wait_for(lambda: find(r'Folder watcher started with 1 source\(s\)\.'), 45,
                 'The original daemon did not register the source.')
        with READY.open('x') as marker:
            json.dump({'processId': running['pid']}, marker)
        name = re.escape(str(photos/NAME))
        uploaded = wait_for(lambda: find(r'Upload succeeded for ' + name +
                            r' \(Album: Legacy Album FromService, AssetId: ([0-9a-fA-F-]{36})\)\.'),
                            100, 'The old service did not confirm the original in its album.')
        asset = str(UUID(uploaded.group(1)))
    finally:
        subprocess.run([sc, 'stop', 'ImmichFolderWatch'], check=True, timeout=60, capture_output=True)
        stopped = wait_for(lambda: state('Stopped'), 45, 'The released service did not stop.')
    return dict(running=running, stopped=stopped, assetId=asset, source=str(photos/NAME), serverUrl=URL)


class Peer:
    def __init__(self, server, sample):
        self.server = server
        self.sample = sample

    def add_legacy_photo(self):
        def watcher_ready():
            state = READY.parent
            for error in (state/'error.txt', state.parent/'msi-task-error.txt', state.parent/'vc-runtime-error.txt'):
                if error.is_file():
                    raise RuntimeError(f'The service trial stopped during setup. See {error.name}.')
            return READY.is_file()
        wait_for(watcher_ready, 980, 'The protected service observer did not report a live watcher.')
        with (FOLDER/NAME).open('xb') as photo:
            photo.write(original(self.sample))

    def check_legacy(self, service):
        path = FOLDER/NAME
        assert path.read_bytes() == original(self.sample) and service['running']['pid']
        self.check('service-old', dict(assetId=service['assetId'], filename=NAME,
                   fileId=path.stat().st_ino, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))

    def check(self, phase, snapshot):
        if self.server.exchange(dict(check=phase, snapshot=snapshot)) != {'verified': phase}:
            raise RuntimeError('The private Immich server did not confirm ' + phase)


@contextmanager
def connected_session(disk):
    guest()
    if os.environ.get('USERNAME', '').lower() != 'ifw-ui':
        raise ValueError('Use the disposable standard account for the HTTPS relay.')
    disk = Path(disk)
    relay = runpy.run_path(str(disk/'real_immich_guest.py'))
    assert relay['MARKER'].encode('ascii') == KEY
    spec = json.loads((disk/'manifest.json').read_bytes())
    tls = runpy.run_path(str(disk/'https_first.py'))['HttpsTrial'](disk, spec)
    assert json.loads((disk/'service-connected.json').read_bytes())['rootDerSha256'] == tls.report['rootDerSha256']
    with relay['bridge'](fresh=True, prepare_listener=tls.listener, listen_port=PORT) as server:
        yield Peer(server, (disk/'sample.png').read_bytes())
        if spec.get('serviceProfileGuards'):
            # Repair verification reopens the editor after the transfer's restart.
            # Keep its original server available through that final process exit.
            if server.exchange({'check':'complete'}) != {'verified':'complete'}:
                raise RuntimeError('The private server did not confirm both originals after the last editor closed.')
        assert tls.versions and all(v in ('TLSv1.2', 'TLSv1.3') for v in tls.versions)
