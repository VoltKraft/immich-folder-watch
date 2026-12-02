"""Synchronize one named album in both directions through the packaged GNOME desktop."""
from contextlib import closing, contextmanager
import email
from email import policy
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import sqlite3
import subprocess
import threading
from urllib.parse import urlsplit
import uuid

from immich_server import SERVER, png


def digest(body):
    return hashlib.sha256(body).hexdigest()


@contextmanager
def observe_transfers(api):
    """Forward only to the fixture's fixed private origin and count actual original-file requests."""
    origin = urlsplit(api.url)
    transfers = []
    inventory_reads = []

    class Relay(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def forward(self):
            path = urlsplit(self.path)
            if path.scheme or path.netloc or not path.path.startswith('/api/'):
                self.send_error(400)
                return
            size = int(self.headers.get('Content-Length', 0))
            assert 0 <= size <= 1048576 and 'Transfer-Encoding' not in self.headers
            body = self.rfile.read(size)
            headers = {n: self.headers[n] for n in ('Content-Type', 'x-api-key', 'Range') if n in self.headers}
            with closing(http.client.HTTPConnection(origin.hostname, origin.port, timeout=15)) as upstream:
                upstream.request(self.command, self.path, body, headers)
                reply = upstream.getresponse()
                data = reply.read(1048577)
                assert len(data) <= 1048576
                status = reply.status
                kind = reply.getheader('Content-Type')
            if self.command == 'POST' and path.path == '/api/search/metadata' and 200 <= status < 300:
                inventory_reads.extend(json.loads(body).get('albumIds', []))
            if self.command == 'POST' and path.path == '/api/assets' and headers.get('Content-Type', '').startswith('multipart/'):
                form = email.message_from_bytes(b'Content-Type: ' + headers['Content-Type'].encode() + b'\r\n\r\n' + body,
                                                policy=policy.default)
                for part in form.iter_parts():
                    if part.get_param('name', header='content-disposition') == 'assetData':
                        response = json.loads(data)
                        transfers.append(dict(method='POST', id=response.get('id'), result=response.get('status'),
                                              name=part.get_filename(), sha256=digest(part.get_payload(decode=True)),
                                              status=status))
            elif self.command == 'GET':
                match = re.fullmatch(r'/api/assets/([0-9a-fA-F-]{36})/original', path.path)
                if match:
                    transfers.append(dict(method='GET', id=str(uuid.UUID(match[1])), sha256=digest(data), status=status))
            self.send_response(status)
            if kind:
                self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = forward

    with ThreadingHTTPServer(('127.0.0.1', 0), Relay) as relay:
        service = threading.Thread(target=relay.serve_forever, daemon=True)
        service.start()
        try:
            yield f'http://127.0.0.1:{relay.server_port}/api', transfers, inventory_reads
        finally:
            relay.shutdown()
            service.join()


def seed(api, token, album_name, outside):
    headers = {'Authorization': 'Bearer ' + token}
    album = api.call('POST', '/albums', {'albumName': album_name}, headers)
    cmd = ['curl', '--disable', '--silent', '--show-error', '--fail', '--noproxy', '*', '--max-time', '20',
           '--header', '@-', '--form-string', 'deviceId=independent-client', '--form-string', 'deviceAssetId=' + outside.name,
           '--form-string', 'fileCreatedAt=2025-01-02T03:04:05.000Z', '--form-string', 'fileModifiedAt=2025-01-02T03:04:05.000Z',
           '--form', 'assetData=@' + str(outside) + ';type=image/png', api.url + '/assets']
    created = json.loads(subprocess.run(cmd, text=True, input='Authorization: Bearer ' + token + '\n',
                                       capture_output=True, check=True, timeout=22).stdout)
    assert created['status'] == 'created'
    asset_id = str(uuid.UUID(created['id']))
    added, = api.call('PUT', '/albums/' + album['id'] + '/assets', {'ids': [asset_id]}, headers)
    assert added.get('success') and added['id'] == asset_id
    return album['id'], asset_id


def verify(app, ui, media, profile, api, token, key, scope_case):
    album_name = 'GNOME two-way album'
    donor = media.parent / 'remote-original.png'
    donor.write_bytes(png())
    remote, local = media / donor.name, media / 'desktop-original.png'
    album_id, remote_id = seed(api, token, album_name, donor)
    access = {'x-api-key': key}

    def inventory(album=None):
        search = {'page': 1, 'size': 100}
        if album:
            search['albumIds'] = [album]
        page = api.call('POST', '/search/metadata', search, access)['assets']
        assert page.get('nextPage') is None
        return sorted((entry['originalFileName'], entry['id']) for entry in page['items'])

    def mappings():
        db = profile/'active/sync-state.db'
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as reader:
            reader.row_factory = sqlite3.Row
            return [dict(row) for row in reader.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid')]

    def identities():
        return {p.name: {'device': p.stat().st_dev, 'inode': p.stat().st_ino, 'mtimeNs': p.stat().st_mtime_ns,
                         'sha256': digest(p.read_bytes())} for p in (remote, local)}

    assert inventory(album_id) == inventory() == [(donor.name, remote_id)]
    assert not list(media.iterdir())
    version = api.call('GET', '/server/version', headers=access)
    assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
    checkbox = 'Include subfolders'
    named_hint = 'Only files in the selected folder sync with this album.'
    library_hint = 'Immich albums sync to subfolders. Unassigned files sync in the selected folder.'
    def filter_controls():
        if not any(n.get_name() == 'File extensions' and n.get_role_name() in ('entry', 'text') for n in ui.nodes()):
            ui.click('File filters')
        controls = {(n.get_role_name(), n.get_name()) for n in ui.nodes()}
        assert any((role, 'File extensions') in controls for role in ('entry', 'text'))
        excluded_folders = any((role, 'Excluded folders') in controls for role in ('entry', 'text'))
        return controls, excluded_folders

    def scope(hint):
        controls, excluded_folders = filter_controls()
        assert excluded_folders == (scope_case == 'checkbox-control' or hint == library_hint)
        present = ('check box', checkbox) in controls
        assert present == (scope_case == 'checkbox-control'), (scope_case, present)
        if present:
            assert ui.checked(checkbox)
        labels = {name for role, name in controls if role == 'label'}
        visible_hints = labels.intersection((named_hint, library_hint))
        assert visible_hints == ({hint} if scope_case == 'explained' else set()), visible_hints
        return dict(recursionCheckboxVisible=present, excludedFoldersVisible=excluded_folders, hints=sorted(visible_hints))

    def mode(option):
        ui.tap(0xff1b)
        ui.select('Synchronization mode', option)
        ui.tap(0xff1b)

    with observe_transfers(api) as (url, transfers, inventory_reads):
        chooser = ui.choose(media, media)
        assert not ui.checked(checkbox)
        assert filter_controls()[1] == (scope_case == 'checkbox-control')
        ui.click(checkbox)
        assert filter_controls()[1]
        ui.type('Excluded folders', 'private-folder', focus_accessible=True)
        mode('Bidirectional sync')
        assert ui.text('Immich album') == ''
        library_scope = scope(library_hint)
        ui.type('Immich album', album_name)
        named_scope = scope(named_hint)
        mode('Upload all files')
        assert ui.checked(checkbox) and ui.text('Excluded folders') == 'private-folder'
        mode('Bidirectional sync')
        assert scope(named_hint) == named_scope and ui.text('Immich album') == album_name
        ui.snapshot('namedMirrorScope')
        ui.click('Connection')
        ui.type('Immich API URL', url)
        ui.type('API key', key)
        ui.click('Allow an unencrypted HTTP connection')
        ui.click('Save and apply')
        ui.control('Connection verified and configuration applied', ('label',))
        first_worker = ui.wait(ui.watcher, 'started the named album watcher')
        ui.wait(lambda: remote.is_file() and remote.read_bytes() == donor.read_bytes(), 'downloaded server original', 40)
        ui.wait(lambda: len(mappings()) == 1, 'mapping for the downloaded original')
        downloaded, = mappings()
        assert downloaded['asset_id'] == remote_id and downloaded['relative_path'] == remote.name
        downloaded_id = (remote.stat().st_dev, remote.stat().st_ino)
        local.write_bytes(png())
        local_id = (local.stat().st_dev, local.stat().st_ino)
        nested = media / 'outside named mirror' / 'nested.png'
        nested.parent.mkdir()
        nested.write_bytes(png())
        nested_original = (nested.stat().st_ino, digest(nested.read_bytes()))
        ui.wait(lambda: len(mappings()) == 2, 'new local original uploaded to the named album', 45)
        ui.click('Overview')
        ui.control('Stop watching', ('button',))
        saved = ui.state()
        source, = saved['sources']
        assert source['path'] == str(media) and source['mode'] == 'sync' and source['albumName'] == album_name
        assert source['includeSubdirectories'] is True and source['excludeDirectories'] == ['private-folder']
        before = mappings()
        by_file = {row['relative_path']: row for row in before}
        assert set(by_file) == {remote.name, local.name}
        uploaded_id = str(uuid.UUID(by_file[local.name]['asset_id']))
        assert uploaded_id != remote_id
        for name, direction in ((local.name, 0), (remote.name, 1)):
            assert by_file[name]['direction'] == direction and by_file[name]['status'] == 0
            assert by_file[name]['album_name'] == album_name and by_file[name]['source_path'] == str(media)
            assert by_file[name]['file_size'] == (media/name).stat().st_size
        expected = sorted(((remote.name, remote_id), (local.name, uploaded_id)))
        def server_matches():
            assert [(a['albumName'], a['id']) for a in api.call('GET', '/albums', headers=access)] == [(album_name, album_id)]
            assert inventory(album_id) == inventory() == expected
            for name, identity in expected:
                assert api.call('GET', '/assets/' + identity + '/original', headers=access, raw=True) == (media/name).read_bytes()
        server_matches()
        first_transfers = list(transfers)
        assert [(t['method'], t['id'], t['sha256']) for t in first_transfers] == [
            ('GET', remote_id, digest(donor.read_bytes())), ('POST', uploaded_id, digest(local.read_bytes()))], first_transfers
        assert first_transfers[0]['status'] == 200 and first_transfers[1]['result'] == 'created'
        assert first_transfers[1]['name'] == local.name and 200 <= first_transfers[1]['status'] < 300
        first_files = identities()
        assert (first_files[remote.name]['device'], first_files[remote.name]['inode']) == downloaded_id
        assert (first_files[local.name]['device'], first_files[local.name]['inode']) == local_id
        assert saved['lastSuccessfulSync']
        ui.snapshot('mirrorAfterTransfers')
        ui.click('Quit')
        assert app.wait(timeout=12) == 0
        read_count = inventory_reads.count(album_id)
        assert read_count > 0
        reopened = ui.restart()
        second_worker = ui.wait(ui.watcher, 'named mirror watcher after normal restart')
        ui.wait(lambda: inventory_reads.count(album_id) > read_count, 'restarted watcher reads the named album')
        ui.click('Overview')
        scan = '0 uploaded  ·  0 downloaded  ·  2 unchanged  ·  0 pending  ·  0 failed'
        ui.wait(lambda: any(n.get_role_name() == 'label' and n.get_name() == scan for n in ui.nodes()),
                'completed restart reconciliation for both originals', 50)
        assert reopened.pid != app.pid and second_worker != first_worker
        reopened_state = ui.state()
        assert reopened_state['revision'] == saved['revision'] and reopened_state['sources'] == saved['sources']
        assert reopened_state['lastSuccessfulSync'] == saved['lastSuccessfulSync']
        ui.click('Folders')
        ui.click(str(media))
        assert ui.text('Immich album') == album_name
        assert scope(named_hint) == named_scope
        ui.snapshot('mirrorAfterRestart')
        ui.click('Quit')
        assert reopened.wait(timeout=12) == 0
        assert transfers == first_transfers and mappings() == before and identities() == first_files
        assert (nested.stat().st_ino, digest(nested.read_bytes())) == nested_original
        server_matches()
    return dict(server=version, serverImage=SERVER, albumName=album_name, albumId=album_id, chooser=chooser,
                seedAssetId=remote_id, localAssetId=uploaded_id, serverMembers=expected, mappings=before,
                originalsAfterRestart=first_files, firstTransfers=first_transfers, repeatTransfers=0, reopenedScan=scan,
                scopeCase=scope_case, libraryScope=library_scope, namedScope=named_scope,
                uploadRecursionRetained=True, persistedExcludedFolders=source['excludeDirectories'],
                albumInventoriesBeforeRestart=read_count, albumInventoriesAfterRestart=inventory_reads.count(album_id) - read_count,
                nestedFileOutsideNamedMirror={'inode': nested_original[0], 'sha256': nested_original[1]},
                accountClock=reopened_state['lastSuccessfulSync'], savedRevision=saved['revision'],
                guiPids=[app.pid, reopened.pid], workerPids=[first_worker, second_worker], normalExits=[0, 0])
