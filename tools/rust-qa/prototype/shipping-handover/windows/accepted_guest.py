"""Relay an interrupted Windows upload to an independently surviving, offline host peer."""
import base64
from contextlib import contextmanager
import email
from email import policy
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import tempfile
import threading

PWR = runpy.run_path(str(Path(__file__).with_name('powercut_guest.py')))
TRIAL = PWR['TRIAL']
ORIGINAL = b'\xff\xd8original accepted before the Windows worker recorded its mapping\xff\xd9'
NEW = TRIAL['MEDIA'] / 'accepted-before-mapping.jpg'
PORT = r"""
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM2',115200,'None',8,'One')
$port.ReadTimeout = 90000
$port.Open()
try {
    $port.WriteLine('')
    [Console]::WriteLine('ready')
    while ($null -ne ($line = [Console]::ReadLine())) {
        $port.WriteLine('IFW-UPLOAD ' + $line)
        [Console]::WriteLine($port.ReadLine())
    }
} finally { $port.Dispose() }
"""


class Relay(TRIAL['FIXTURE']['Peer']):
    def do_POST(self):
        if self.path != '/api/assets':
            return super().do_POST()
        assert self.headers.get('x-api-key') == TRIAL['FIXTURE']['KEY']
        length = int(self.headers['Content-Length'])
        assert 0 <= length < 8192
        data = self.rfile.read(length)
        assert len(data) == length
        content_type = self.headers['Content-Type']
        message = email.message_from_bytes(b'Content-Type: '+content_type.encode('ascii')+b'\r\n\r\n'+data,policy=policy.default)
        if not any(part.get_param('name',header='content-disposition') == 'assetData' for part in message.iter_parts()):
            assert all(not part.items() and part.get_payload(decode=True) == b'' for part in message.iter_parts())
            assert ORIGINAL not in data
            self.server.permission_probes.append(dict(length=length,sha256=hashlib.sha256(data).hexdigest()))
            return self.respond(400,{})
        self.server.upload_requests += 1
        # The worker is blocked in this HTTP request. Observe SQLite before
        # a response is available, including records that exist only in WAL.
        before = TRIAL['rows'](TRIAL['DEST']/'active', stopped=False)
        assert before == self.server.baseline
        message = dict(method=self.command, path=self.path, length=length, contentType=content_type,
                       body=base64.b64encode(data).decode('ascii'), localBeforeResponse=before)
        pipe = self.server.bridge
        pipe.stdin.write(json.dumps(message, separators=(',', ':')) + '\n')
        pipe.stdin.flush()
        # The host intentionally sends no HTTP result for the created asset.
        reply = json.loads(pipe.stdout.readline())
        self.server.transmissions.append(reply)
        return self.respond(reply['httpStatus'], reply['body'])


@contextmanager
def peer(seed):
    with subprocess.Popen([*TRIAL['WINDOWS']['PS'], PORT], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding='ascii') as bridge:
        try:
            assert bridge.stdout.readline().strip() == 'ready'
            with ThreadingHTTPServer(('127.0.0.1', seed['port']), Relay) as server:
                server.bridge, server.baseline, server.transmissions = bridge, seed['before'], []
                server.upload_requests = 0
                server.permission_probes = []
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    yield server
                finally:
                    server.shutdown()
                    thread.join(5)
        finally:
            bridge.stdin.close()


@contextmanager
def stopped_family(active):
    """Observe a stopped copy without letting SQLite rebuild the original WAL index."""
    def fingerprints(directory):
        files = {}
        for suffix in ("", "-wal", "-shm", "-journal"):
            path = directory / ("sync-state.db" + suffix)
            try:
                info = path.lstat()
            except FileNotFoundError:
                if not suffix:
                    raise
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Unexpected SQLite family member")
            files[path.name] = (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size,
                                hashlib.sha256(path.read_bytes()).digest())
        return files

    original = fingerprints(active)
    with tempfile.TemporaryDirectory(prefix="ifw-before-retry-") as name:
        copy = Path(name)
        try:
            for member in original:
                shutil.copyfile(active / member, copy / member)
            copied = fingerprints(copy)
            if (fingerprints(active) != original or copied.keys() != original.keys()
                    or any(item[3:] != original[key][3:] or item[:2] == original[key][:2]
                           for key, item in copied.items())):
                raise ValueError("Stopped SQLite family changed during copy")
            yield copy
        finally:
            if fingerprints(active) != original:
                raise ValueError("Stopped SQLite family changed during observation")


def trial(context, seed, previous):
    rows, invoke, dest = TRIAL['rows'], TRIAL['invoke'], TRIAL['DEST']
    active = dest/'active'
    # This read precedes any product invocation on the recovered boot.
    with stopped_family(active) as copy:
        assert rows(copy, stopped=True) == seed['before']
    imported = invoke(dest, 'import-legacy', TRIAL['SOURCE'])
    assert imported['alreadyImported'] and imported['importedProfile'] == previous['imported']['importedProfile']
    if context['stage'] == 'cut-accepted':
        assert not previous['imported']['alreadyImported']
        with TRIAL['peer'](seed['port'], 'unexpected') as server:
            PWR['unchanged'](invoke(dest, 'scan'), 1)
            assert not server.uploads
        with NEW.open('xb') as original:
            original.write(ORIGINAL)
            original.flush()
            os.fsync(original.fileno())
    else:
        assert previous['stage'] == 'cut-accepted' and NEW.stat().st_ino == previous['fileId']
    assert NEW.read_bytes() == ORIGINAL
    observed = dict(context, event='baseline', imported=imported, fileId=NEW.stat().st_ino, displayPath=str(NEW),
                    length=len(ORIGINAL), sha256=hashlib.sha256(ORIGINAL).hexdigest(),
                    modifiedTicks=621355968000000000 + NEW.stat().st_mtime_ns // 100,
                    local=seed['before'], packageSha256=previous['packageSha256'])
    PWR['emit'](observed)
    with peer(seed) as server:
        result = invoke(dest, 'scan')
        assert context['stage'] == 'recover-accepted', 'Worker returned before the host power cut'
        assert result['uploaded'] == result['unchanged'] == 1 and not result['failed'] and not result['pending']
        duplicate, = server.transmissions
        assert duplicate == {'httpStatus':200,'body':{'status':'duplicate','id':previous['asset']['id']}}
        recovered = rows(active, stopped=True)
        a,b = recovered['sync_entries']
        assert a == seed['before']['sync_entries'][0]
        assert b['asset_id'] == duplicate['body']['id'] and b['relative_path'] == NEW.name and b['file_size'] == len(ORIGINAL)
        prior_clock, = seed['before']['sync_account_status']
        clock, = recovered['sync_account_status']
        assert clock['rowid'] == prior_clock['rowid'] and clock['account_scope'] == prior_clock['account_scope'] == b['account_scope']
        assert result['lastSuccessfulSync'] == clock['last_successful_sync_utc'] > prior_clock['last_successful_sync_utc']
        scans = [invoke(dest, 'scan') for _ in range(2)]
        for scan in scans:
            PWR['unchanged'](scan,2)
        gui = TRIAL['WORKER'].with_name(TRIAL['WINDOWS']['GUI'])
        desktop = TRIAL['WINDOWS']['observe_gui'](gui,dest)
        final_rows = rows(active, stopped=True)
        assert server.upload_requests == len(server.transmissions) == 1, (server.upload_requests,server.transmissions)
        assert final_rows == recovered,(recovered,final_rows)
    PWR['checked_seed'](seed)
    assert NEW.stat().st_ino == previous['fileId'] and NEW.read_bytes() == ORIGINAL
    albums = runpy.run_path(str(Path(__file__).with_name('album_receipt.py')))
    album_results = albums['verify'](TRIAL['WORKER'],TRIAL['AREA']/'incomplete-album-receipts')
    # Read the retired install's event-source registration and the saved log
    # setting without changing the imported profile or touching system logs.
    import winreg
    event_source = r'SYSTEM\CurrentControlSet\Services\EventLog\Immich Folder Watch\Immich Folder Watch'
    registry_error = None
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,event_source,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY):
            event_source_exists = True
    except FileNotFoundError:
        event_source_exists = False
    except PermissionError as error:
        event_source_exists = None
        registry_error = error.winerror
    logging = invoke(dest,'describe')['logging']
    raw_section = []
    for line in (active/'config.yaml').read_text(encoding='utf-8-sig').splitlines():
        if line.startswith('logging:'):
            raw_section.append(line)
        elif raw_section:
            if line and not line.startswith(' '):
                break
            raw_section.append(line)
    log_observation = dict(registryPath='HKLM\\'+event_source, eventSourceExists=event_source_exists, registryError=registry_error,
                           effectiveTarget=logging['target'], serializedLogging=raw_section)
    PWR['emit'](dict(observed, event='recovered', result=result, scans=scans, rows=recovered,
                     replies=server.transmissions, donorFiles=TRIAL['fingerprints'](),
                     oldMediaId=PWR['FIRST'].stat().st_ino, laterUploadRequests=0, desktop=desktop,
                     permissionProbes=server.permission_probes, incompleteAlbumReceipts=album_results, retiredLogging=log_observation))
