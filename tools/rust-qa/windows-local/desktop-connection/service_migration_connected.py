"""Use the same private HTTPS account before and after the retired Windows service."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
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
    ps = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    script = r"""
$ErrorActionPreference='Stop'
if ([Security.Principal.WindowsIdentity]::GetCurrent().User.Value -ne 'S-1-5-18') { throw 'Expected LocalSystem' }
$file='C:\ifw-runtime\prototype-msi\qa-root.der'
if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ine $env:IFW_SERVICE_ROOT) { throw 'Root changed' }
$cert=[Security.Cryptography.X509Certificates.X509Certificate2]::new($file)
$store=[Security.Cryptography.X509Certificates.X509Store]::new('Root','LocalMachine')
$store.Open('ReadWrite')
try {
    $found=@($store.Certificates | Where-Object Thumbprint -eq $cert.Thumbprint)
    if ($env:IFW_SERVICE_TRUST -eq 'add') {
        if ($found.Count -ne 0) { throw 'Root was already present' }
        $store.Add($cert)
    } else {
        if ($found.Count -ne 1 -or [Convert]::ToBase64String($found[0].RawData) -cne [Convert]::ToBase64String($cert.RawData)) { throw 'Root changed' }
        $store.Remove($found[0])
    }
    $remaining=@($store.Certificates | Where-Object Thumbprint -eq $cert.Thumbprint)
    if ($remaining.Count -ne [int]($env:IFW_SERVICE_TRUST -eq 'add')) { throw 'Unexpected root store state' }
} finally { $store.Close(); $cert.Dispose() }
"""
    def operation(action):
        subprocess.run([ps, '-NoProfile', '-NonInteractive', '-Command', script], check=True,
                       env=dict(os.environ, IFW_SERVICE_ROOT=expected, IFW_SERVICE_TRUST=action), timeout=30)
    operation('add')
    try:
        yield
    finally:
        operation('remove')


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
        wait_for(READY.is_file, 980, 'The protected service observer did not report a live watcher.')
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
