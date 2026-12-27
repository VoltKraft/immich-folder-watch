"""Verify a first Immich upload with a private mount of the normal Fedora CA bundle."""
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import ssl
import subprocess
import sys
import tempfile


# openssl-probe 0.2.2 searches this on Ubuntu and Fedora. Fedora resolves the
# name to /etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem.
SYSTEM_CA = Path('/etc/ssl/certs/ca-certificates.crt').resolve()
OVERRIDES = ('SSL_CERT_FILE', 'SSL_CERT_DIR')


def digest(data):
    return hashlib.sha256(data).hexdigest()


class TrustView:
    def __init__(self, work):
        self.work = work
        self.bundle = work/'desktop-ca-bundle.pem'
        self.original = SYSTEM_CA.read_bytes()
        self.bundle.write_bytes(self.original)
        self.parent_ns = os.readlink('/proc/self/ns/mnt')
        self.runs = []

    def launch(self, argv):
        proof = self.work / f'ca-view-{len(self.runs)}.json'
        self.runs.append(proof)
        return ['unshare', '--user', '--map-current-user', '--keep-caps', '--mount', '--propagation', 'private',
                '--', sys.executable, '-B', str(Path(__file__).resolve()), '--mount-for-editor',
                self.parent_ns, str(self.bundle), str(proof), *argv]

    def trust(self, ca):
        assert SYSTEM_CA.read_bytes() == self.original and ca not in self.original
        # All editor mounts point at this private inode. Preserve the inode across
        # the update so a fresh apply worker sees the new CA after the refusal.
        with self.bundle.open('ab') as stream:
            stream.write(b'\n' + ca)
            stream.flush()
            os.fsync(stream.fileno())
        assert self.bundle.read_bytes() == self.original + b'\n' + ca
        assert SYSTEM_CA.read_bytes() == self.original


def enter(parent_ns, bundle, receipt, argv):
    child_ns = os.readlink('/proc/self/ns/mnt')
    assert child_ns != parent_ns and not any(k in os.environ for k in OVERRIDES)
    opts = subprocess.check_output(['findmnt','-n','-o','PROPAGATION','-T',str(SYSTEM_CA)],text=True).strip()
    assert opts == 'private', opts
    subprocess.run(['mount','--bind',bundle,SYSTEM_CA], check=True)
    subprocess.run(['mount','-o','remount,bind,ro',SYSTEM_CA], check=True)
    assert SYSTEM_CA.samefile(bundle)
    options = subprocess.check_output(['findmnt','-n','-o','VFS-OPTIONS','--mountpoint',SYSTEM_CA],text=True).strip().split(',')
    assert 'ro' in options
    receipt.write_text(json.dumps(dict(parentMount=parent_ns, editorMount=child_ns, bundle=str(SYSTEM_CA),
              sha256=digest(SYSTEM_CA.read_bytes()), readOnly=True, processId=os.getpid(), trustOverrides=[])))
    os.execvp('setpriv',['setpriv','--no-new-privs','--inh-caps=-all','--ambient-caps=-all','--bounding-set=-all','--',*argv])


@contextmanager
def endpoint(work, api, **observer_options):
    from gnome_named_mirror import observe_transfers
    tls = runpy.run_path(str(Path(__file__).resolve().parents[1]/'realtime/verify.py'))
    with tempfile.TemporaryDirectory(dir=work, prefix='tls-') as name:
        private = Path(name)
        contexts, fingerprints = tls['make_trust'](private)
        ca = (private/'ca.crt').read_bytes()
        for path in private.glob('*.key'):
            path.unlink()
        accepted, rejected = [], []
        class EncryptedServer(ThreadingHTTPServer):
            scheme = 'https'
            def get_request(self):
                raw, address = super().get_request()
                try:
                    raw.settimeout(8)
                    secured = contexts['127.0.0.1'].wrap_socket(raw, server_side=True)
                except ssl.SSLError as error:
                    rejected.append(error.reason)
                    raw.close()
                    raise
                except BaseException:
                    raw.close()
                    raise
                accepted.append(secured.version())
                return secured, address
        with observe_transfers(api, server_factory=EncryptedServer, **observer_options) as (url, transfers, _):
            yield url, transfers, accepted, rejected, ca, fingerprints['127.0.0.1']


def verify(app, ui, media, profile, api, key, trust, exe, *, video=None):
    from immich_server import SERVER, https_first_png
    worker = exe.with_name('immich-folder-watch-worker')
    expected = {name: sha for sha, name in (line.split(None, 1) for line in exe.with_name('SHA256SUMS').read_text().splitlines())}
    for binary in (exe, worker):
        assert digest(binary.read_bytes()) == expected[binary.name]
    headers = {'x-api-key': key}
    version = api.call('GET', '/server/version', headers=headers)
    assert tuple(version[k] for k in ('major','minor','patch')) == (3,4,2)
    def inventory(**criteria):
        found = api.call('POST','/search/metadata',{'page':1,'size':20, **criteria}, headers)['assets']
        assert found.get('nextPage') is None
        return {asset['originalFileName']: asset['id'] for asset in found['items']}
    assert not inventory()
    gate = None
    observation = {}
    observer_options = {}
    title = 'HTTPS Camera'
    if video:
        from sync_flow import TransferGate
        from video_sample import NAME, inspect
        name, title = NAME, 'HTTPS Video'
        assert video.name == name
        clip = inspect(video)
        assert clip == json.loads(video.with_name('video.json').read_text())
        data = video.read_bytes()
        gate = TransferGate()
        def read_body(stream, length):
            if length <= 1048576:
                return stream.read(length)
            head = stream.read(65536)
            assert len(head) == 65536 and b'filename="' + name.encode('ascii') + b'"' in head
            observation.update(multipartLength=length,consumedPrefix=len(head))
            gate.hold('upload')
            return head + stream.read(length-len(head))
        observer_options.update(request_limit=len(data)+16384,read_body=read_body)
    else:
        name, data = 'https-camera.png', https_first_png()
    photo = media/name
    if not video:
        photo.write_bytes(data)
    def local():
        stat = photo.stat() if photo.exists() else None
        with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute('BEGIN')
            rows = [dict(row) for row in db.execute('SELECT rowid, * FROM sync_entries')]
            clocks = [dict(row) for row in db.execute('SELECT * FROM sync_account_status')]
        return dict(rows=rows,clocks=clocks,inode=stat.st_ino if stat else None,mtimeNs=stat.st_mtime_ns if stat else None,
                    sha256=digest(photo.read_bytes()) if stat else None)
    state_before = ui.state()
    before = local()
    assert before['rows'] == before['clocks'] == [] and before['sha256'] == (None if video else digest(data))
    with endpoint(trust.work, api, **observer_options) as (url, transfers, accepted, rejected, ca, fingerprint):
        chooser = ui.choose(media, media)
        ui.select('Synchronization mode','Upload all files')
        ui.tap(0xff1b)
        ui.type('Immich album', title)
        ui.click('Connection')
        assert not ui.checked('Allow an unencrypted HTTP connection')
        ui.type('Immich API URL', url)
        ui.type('API key', key)
        ui.click('Save and apply')
        refusal = ui.control('Immich did not accept the proposed connection, key or required permissions', ('label',), prefix=True).get_name()
        assert rejected and set(rejected) == {'TLSV1_ALERT_UNKNOWN_CA'} and not accepted and not transfers
        assert not inventory() and local() == before and not ui.watcher()
        assert ui.state()['revision'] == state_before['revision'] and not ui.state()['hasApiKey']
        assert ui.text('Immich API URL') == url and not ui.checked('Allow an unencrypted HTTP connection')
        ui.snapshot('httpsIssuerRefused')
        negative = dict(reason=refusal, handshakeAlerts=list(rejected), acceptedHandshakes=0, mappings=0, authenticatedTransfers=0)
        trust.trust(ca)
        ui.click('Save and apply')
        ui.control('Connection verified and configuration applied', ('label',))
        first = ui.wait(ui.watcher, 'started the packaged worker after system trust changed')
        if gate:
            ui.click('Overview')
            ui.control('Stop watching', ('button',))
            photo.write_bytes(data)
            try:
                assert gate.started['upload'].wait(55), 'No video multipart POST reached the TLS peer'
                for label in ('Uploading', name, '(0 of 1)'):
                    ui.control(label, ('label',))
                before = local()
                assert not before['rows'] and not before['clocks'] and not transfers and not inventory()
                assert before['sha256'] == digest(data)
                observation.update(overview=['Uploading', name, '(0 of 1)'], storedRows=0, uploadedOriginals=0)
                ui.snapshot('httpsVideoUploading')
            finally:
                gate.resume['upload'].set()
        ui.wait(lambda: len(local()['rows']) == 1, 'HTTPS upload in the selected folder', 70)
        state = ui.state()
        assert state['serverUrl'] == url and state['hasApiKey'] and not state['allowInsecureHttp']
        saved = local()
        assert len(saved['clocks']) == 1 and saved['clocks'][0]['last_successful_sync_utc'] == state['lastSuccessfulSync']
        row, = saved['rows']
        asset = row['asset_id']
        source, = state['sources']
        assert (source['path'], source['mode'], source['albumName']) == (str(media),'uploadAll',title)
        assert (row['relative_path'],row['source_path'],row['album_name'],row['direction'],row['status'],row['file_size']) == (name,str(media),title,0,0,len(data))
        assert [(r['name'],r['id'],r['sha256'],r['status'],r['result']) for r in transfers] == [(name,asset,digest(data),201,'created')]
        def remote():
            album, = api.call('GET','/albums',headers=headers)
            assert album['albumName'] == title and inventory() == inventory(albumIds=[album['id']]) == {name:asset}
            returned = api.call('GET','/assets/'+asset+'/original',headers=headers,raw=True)
            assert returned == data
            if video:
                detail = api.call('GET','/assets/'+asset, headers=headers)
                assert detail['type'] == 'VIDEO' and detail['originalFileName'] == name
                observation['immichAssetType'] = detail['type']
                observation.setdefault('independentReads', []).append(dict(bytes=len(returned),sha256=digest(returned),assetId=asset))
            return album['id']
        album_id = remote()
        assert set(accepted) <= {'TLSv1.2','TLSv1.3'} and accepted
        ui.click('Overview')
        ui.snapshot('httpsFirstUpload')
        ui.click('Quit')
        assert app.wait(timeout=14) == 0
        original_requests = list(transfers)
        reopened = ui.restart()
        second = ui.wait(ui.watcher,'a new watcher with the saved HTTPS profile')
        overview = ui.control('0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed',('label',)).get_name()
        assert second != first and reopened.pid != app.pid
        assert local() == saved and transfers == original_requests and remote() == album_id
        final = ui.state()
        assert final['revision'] == state['revision'] and final['lastSuccessfulSync'] == state['lastSuccessfulSync']
        assert final['serverUrl'] == url and not final['allowInsecureHttp']
        assert before['inode'] == saved['inode'] and before['mtimeNs'] == saved['mtimeNs'] and before['sha256'] == saved['sha256']
        ui.snapshot('httpsRestart')
        ui.click('Quit')
        assert reopened.wait(timeout=14) == 0
        mounts = [json.loads(path.read_text()) for path in trust.runs]
        assert [m['processId'] for m in mounts] == [app.pid,reopened.pid]
        assert [m['sha256'] for m in mounts] == [digest(trust.original),digest(trust.bundle.read_bytes())]
        assert SYSTEM_CA.read_bytes() == trust.original and ca not in trust.original
        return dict(sourceRevision=exe.with_name('REVISION.txt').read_text().strip(),desktop=subprocess.check_output(['gnome-shell','--version'],text=True).strip(),
                    protocol='Wayland',server=version,serverImage=SERVER,endpoint=url,allowInsecureHttp=False,chooser=chooser,
                    unknownIssuer=negative,desktopMounts=mounts,hostBundleSha256=digest(trust.original),hostBundleUnchanged=True,
                    caDerSha256=digest(ssl.PEM_cert_to_DER_cert(ca.decode('ascii'))),leafDerSha256=fingerprint,
                    acceptedTls=accepted,editorPids=[app.pid,reopened.pid],watcherPids=[first,second],normalExits=[0,0],
                    transfer=transfers[0],local=saved,assetId=asset,albumId=album_id,originalSha256=digest(data),
                    reopenedOverview=overview,repeatTransfers=0,configRevision=state['revision'],lastSuccessfulSync=state['lastSuccessfulSync'],
                    **({'video': clip, 'inFlight': observation} if video else {}))

if __name__ == '__main__':
    if len(sys.argv) < 6 or sys.argv[1] != '--mount-for-editor':
        raise SystemExit('Use gnome_desktop.py --https-first-upload.')
    enter(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5:])
