"""Synchronize one named album in both directions through the packaged GNOME desktop."""
from contextlib import closing, contextmanager
import email
from email import policy
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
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
def observe_transfers(api, assigned=None, *, server_factory=ThreadingHTTPServer, request_limit=1048576, read_body=None,
                      encode_inventory=None):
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
            assert 0 <= size <= request_limit and 'Transfer-Encoding' not in self.headers
            body = read_body(self.rfile, size) if read_body else self.rfile.read(size)
            assert len(body) == size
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
            if assigned and self.command == 'PUT' and 200 <= status < 300:
                match = re.fullmatch(r'/api/albums/([0-9a-fA-F-]{36})/assets', path.path)
                if match:
                    assigned(match[1], json.loads(body)['ids'])
            encoding = None
            if encode_inventory and 200 <= status < 300 and (self.command, path.path) in (
                    ('GET', '/api/albums'), ('POST', '/api/search/metadata')):
                data, encoding = encode_inventory(path.path, self.headers.get('Accept-Encoding'), data)
            self.send_response(status)
            if kind:
                self.send_header('Content-Type', kind)
            if encoding:
                self.send_header('Content-Encoding', encoding)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = forward

    with server_factory(('127.0.0.1', 0), Relay) as relay:
        service = threading.Thread(target=relay.serve_forever, daemon=True)
        service.start()
        try:
            yield f'{getattr(relay, "scheme", "http")}://127.0.0.1:{relay.server_port}/api', transfers, inventory_reads
        finally:
            relay.shutdown()
            service.join()


def publish(api, token, album_id, outside, device_asset_id=None):
    headers = {'Authorization': 'Bearer ' + token}
    cmd = ['curl', '--disable', '--silent', '--show-error', '--fail', '--noproxy', '*', '--max-time', '20',
           '--header', '@-', '--form-string', 'deviceId=independent-client', '--form-string', 'deviceAssetId=' + (device_asset_id or outside.name),
           '--form-string', 'filename=' + outside.name,
           '--form-string', 'fileCreatedAt=2025-01-02T03:04:05.000Z', '--form-string', 'fileModifiedAt=2025-01-02T03:04:05.000Z',
           '--form', 'assetData=@' + str(outside) + ';type=image/png', api.url + '/assets']
    created = json.loads(subprocess.run(cmd, text=True, input='Authorization: Bearer ' + token + '\n',
                                       capture_output=True, check=True, timeout=22).stdout)
    assert created['status'] == 'created'
    asset_id = str(uuid.UUID(created['id']))
    if album_id is not None:
        added, = api.call('PUT', '/albums/' + album_id + '/assets', {'ids': [asset_id]}, headers)
        assert added.get('success') and added['id'] == asset_id
    return asset_id


def verify(app, ui, media, profile, api, token, key, scope_case, worker):
    album_name = 'GNOME two-way album'
    donor = media.parent / 'remote-original.png'
    donor.write_bytes(png())
    remote, local = media / donor.name, media / 'desktop-original.png'
    access = {'x-api-key': key}
    album_id = api.call('POST', '/albums', {'albumName': album_name}, {'Authorization': 'Bearer ' + token})['id']
    remote_id = publish(api, token, album_id, donor)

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
        assert any((role, 'Excluded folders') in controls for role in ('entry', 'text'))
        return controls

    def scope(hint):
        controls = filter_controls()
        present = ('check box', checkbox) in controls
        assert present == (scope_case == 'checkbox-control'), (scope_case, present)
        if present:
            assert ui.checked(checkbox)
        labels = {name for role, name in controls if role == 'label'}
        visible_hints = labels.intersection((named_hint, library_hint))
        assert visible_hints == (set() if present else {hint}), visible_hints
        return dict(recursionCheckboxVisible=present, excludedFoldersVisible=True, hints=sorted(visible_hints))

    def mode(option):
        ui.tap(0xff1b)
        ui.select('Synchronization mode', option)
        ui.tap(0xff1b)

    assignments = []
    with observe_transfers(api, lambda album, ids: assignments.append((album, ids))) as (url, transfers, inventory_reads):
        chooser = ui.choose(media, media)
        assert not ui.checked(checkbox)
        filter_controls()
        ui.type('Excluded folders', 'private-folder', focus_accessible=True)
        ui.click(checkbox)
        assert ui.text('Excluded folders') == 'private-folder'
        mode('Bidirectional sync')
        assert ui.text('Immich album') == ''
        library_scope = scope(library_hint)
        ui.type('Immich album', album_name)
        named_scope = scope(named_hint)
        mode('Upload all files')
        assert ui.checked(checkbox) and ui.text('Excluded folders') == 'private-folder'
        mode('Bidirectional sync')
        assert scope(named_hint) == named_scope and ui.text('Immich album') == album_name
        literal = media / r'private-folder\inside.png'
        literal.write_bytes(png())
        assert literal.is_file() and literal.parent == media
        literal_identity = (literal.stat().st_ino, digest(literal.read_bytes()))
        if scope_case == 'large-filtered':
            fs = os.statvfs(media)
            if fs.f_files and fs.f_favail < 102000:
                raise RuntimeError('Insufficient free inodes for the large synthetic folder')
            for index in range(100000):
                (media / f'ignored-{index}.txt').touch(exist_ok=False)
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
        def server_matches(members, library=None, independent=()):
            library = members if library is None else library
            assert [(a['albumName'], a['id']) for a in api.call('GET', '/albums', headers=access)] == [(album_name, album_id)]
            actual_members, actual_library = inventory(album_id), inventory()
            assert (actual_members, actual_library) == (members, library), (actual_members, actual_library)
            outside = {photo.name: photo for photo in independent}
            for name, identity in library:
                original = outside.get(name, media/name)
                assert api.call('GET', '/assets/' + identity + '/original', headers=access, raw=True) == original.read_bytes()
        server_matches(expected)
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
        if scope_case in ('offline-removal', 'offline-removal-control', 'offline-upload-removal',
                          'interrupted-removal', 'interrupted-removal-control',
                          'interrupted-journal', 'interrupted-journal-control', 'hot-journal', 'hot-journal-control'):
            from gnome_offline_album import after_quit
            photo, sibling = (local, remote) if scope_case == 'offline-upload-removal' else (remote, local)
            return after_quit(ui, api, access, album_id, photo, sibling, before, mappings,
                              inventory, transfers, inventory_reads, first_worker,
                              case=scope_case, assignments=assignments,
                              interrupt_worker=(worker, profile) if scope_case.startswith(('interrupted-', 'hot-journal')) else None)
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
        assert ui.text('Excluded folders') == 'private-folder'
        ui.snapshot('mirrorAfterRestart')
        assert transfers == first_transfers and mappings() == before and identities() == first_files
        assert (nested.stat().st_ino, digest(nested.read_bytes())) == nested_original
        assert (literal.stat().st_ino, digest(literal.read_bytes())) == literal_identity
        server_matches(expected)
        restart_reads = inventory_reads.count(album_id) - read_count
        if scope_case == 'large-filtered':
            with os.scandir(media) as entries:
                excluded = sum(e.name.endswith('.txt') for e in entries)
            assert excluded == 100000
            ui.click('Quit')
            assert reopened.wait(timeout=12) == 0
            return dict(server=version, albumId=album_id, albumName=album_name, serverMembers=expected,
                        excludedFiles=excluded, transfers=first_transfers, mappings=before, files=first_files,
                        restartScan=scan, accountClock=reopened_state['lastSuccessfulSync'],
                        workerPids=[first_worker, second_worker], normalExits=[0, 0])
        def save_rules(rules):
            ui.type('Excluded folders', '\n'.join(rules), focus_accessible=True)
            ui.click('Connection')
            ui.click('Save and apply')
            ui.control('Connection verified and configuration applied', ('label',))
            assert ui.state()['sources'][0]['excludeDirectories'] == rules

        def edit_source():
            ui.click('Folders')
            ui.click(str(media))
            assert ui.text('Immich album') == album_name and scope(named_hint) == named_scope

        extended = ['private-folder', 'second-private']
        save_rules(extended)
        edit_source()
        assert ui.text('Excluded folders').splitlines() == extended
        assert transfers == first_transfers and mappings() == before
        save_rules([])
        ui.wait(lambda: len(mappings()) == 3, 'newly included Linux basename uploaded to the named album', 45)
        final_rows = mappings()
        literal_row, = [row for row in final_rows if row['relative_path'] == literal.name]
        assert [row for row in final_rows if row != literal_row] == before
        assert literal_row['direction'] == 0 and literal_row['status'] == 0 and literal_row['album_name'] == album_name
        assert literal_row['file_size'] == literal.stat().st_size
        final_id = str(uuid.UUID(literal_row['asset_id']))
        assert final_id not in (uploaded_id, remote_id)
        assert ui.state()['sources'][0]['excludeDirectories'] == []
        added, = transfers[len(first_transfers):]
        assert added == dict(method='POST', id=final_id, result='created', name=literal.name,
                             sha256=literal_identity[1], status=201), added
        final_members = sorted([*expected, (literal.name, final_id)])
        server_matches(final_members)
        assert identities() == first_files and (literal.stat().st_ino, digest(literal.read_bytes())) == literal_identity

        ui.click('Overview')
        ui.click('Stop watching')
        ui.control('Watching stopped', ('label',))
        reason = 'remote asset has an unsafe filename'
        if scope_case in ('linux-backslash', 'linux-backslash-control'):
            independent = [media.parent / name for name in ('same-album-sibling.png', r'remote-folder\independent.png')]
            fresh = {}
            for photo in independent:
                photo.write_bytes(png())
                fresh[photo.name] = publish(api, token, album_id, photo)
                assert not (media / photo.name).exists()
            members = sorted([*final_members, *fresh.items()])
            server_matches(members, independent=independent)
            prior_requests = [*first_transfers, added]
            assert transfers == prior_requests
            blocked = scope_case == 'linux-backslash-control'

            def wait_for_album(previous, restart=False):
                ui.wait(lambda: inventory_reads.count(album_id) > previous, 'watcher read the album with both names', 45)
                if blocked or restart:
                    summary = reason if blocked else '0 uploaded  ·  0 downloaded  ·  5 unchanged  ·  0 pending  ·  0 failed'
                    ui.wait(lambda: any(n.get_role_name() == 'label' and summary in n.get_name() for n in ui.nodes()),
                            'completed album inventory in Overview: ' + summary, 45)
                else:
                    ui.wait(lambda: set(fresh.values()) <= {r['asset_id'] for r in mappings()},
                            'both server originals from the same album downloaded and mapped', 50)

            def verify_files():
                assert identities() == first_files
                assert (literal.stat().st_ino, digest(literal.read_bytes())) == literal_identity
                assert (nested.stat().st_ino, digest(nested.read_bytes())) == nested_original
                assert not (media / 'private-folder').exists() and not (media / 'remote-folder').exists()
                names = {path.relative_to(media) for path in media.rglob('*') if path.is_file()}
                expected_names = {p.relative_to(media) for p in (remote, local, literal, nested)}
                if not blocked:
                    expected_names.update(p.relative_to(media.parent) for p in independent)
                assert names == expected_names

            album_reads = inventory_reads.count(album_id)
            ui.click('Start watching')
            sibling_worker = ui.wait(ui.watcher, 'started the watcher with both new server originals')
            wait_for_album(album_reads)
            ui.snapshot('sameAlbumSibling')
            ui.click('Quit')
            assert reopened.wait(timeout=12) == 0
            verify_files()
            rows = mappings()
            assert [r for r in rows if r['asset_id'] not in fresh.values()] == final_rows
            new_files = {}
            if blocked:
                assert rows == final_rows
            else:
                for photo in independent:
                    row, = [r for r in rows if r['asset_id'] == fresh[photo.name]]
                    assert (row['direction'], row['status'], row['relative_path'], row['album_name']) == (1, 0, photo.name, album_name)
                    target = media / photo.name
                    assert target.read_bytes() == photo.read_bytes()
                    info = target.stat()
                    new_files[photo.name] = (info.st_dev, info.st_ino, info.st_mtime_ns)
                    prior_requests.append(dict(method='GET', id=fresh[photo.name], sha256=digest(photo.read_bytes()), status=200))
            first_session = list(transfers)
            assert sorted(first_session, key=lambda e: e['id']) == sorted(prior_requests, key=lambda e: e['id']), first_session
            server_matches(members, independent=independent)
            previous_clock = ui.state()['lastSuccessfulSync']
            album_reads = inventory_reads.count(album_id)
            third = ui.restart()
            third_worker = ui.wait(ui.watcher, 'named mirror watcher after the sibling trial')
            assert third.pid not in (app.pid, reopened.pid) and third_worker not in (first_worker, second_worker, sibling_worker)
            ui.click('Overview')
            wait_for_album(album_reads, restart=True)
            ui.snapshot('sameAlbumSiblingRestart')
            ui.click('Quit')
            assert third.wait(timeout=12) == 0
            assert transfers == first_session and mappings() == rows
            server_matches(members, independent=independent)
            verify_files()
            for photo in independent:
                if photo.name in new_files:
                    target = media / photo.name
                    info = target.stat()
                    assert (info.st_dev, info.st_ino, info.st_mtime_ns) == new_files[photo.name]
                    assert target.read_bytes() == photo.read_bytes()
            assert ui.state()['lastSuccessfulSync'] == previous_clock
            return dict(server=version, serverImage=SERVER, albumName=album_name, albumId=album_id,
                        scopeCase=scope_case, serverMembers=members, transfers=first_session,
                        repeatedTransfers=0, mappings=rows, originalsAfterRestart=first_files,
                        linuxBasename={'name': literal.name, 'id': final_id, 'inode': literal_identity[0],
                                       'sha256': literal_identity[1]}, fileError=reason if blocked else None,
                        independentOriginals=[dict(name=p.name, id=fresh[p.name], sha256=digest(p.read_bytes()),
                                                   localIdentity=new_files.get(p.name)) for p in independent],
                        accountClock=previous_clock, albumReadsAfterRestart=inventory_reads.count(album_id) - album_reads,
                        guiPids=[app.pid, reopened.pid, third.pid], workerPids=[first_worker, second_worker, sibling_worker, third_worker],
                        normalExits=[0, 0, 0])

        # The archived control removes the conflicting membership before another original arrives.
        ui.click('Start watching')
        ui.wait(lambda: any(n.get_role_name() == 'label' and reason in n.get_name() for n in ui.nodes()),
                'named mirror reports the unsafe server original', 40)
        ui.snapshot('unsafeRemoteOriginal')
        ui.click('Stop watching')
        ui.control('Watching stopped', ('label',))

        # Remove only the conflicting membership. The original must stay in the Immich library.
        removed, = api.call('DELETE', '/albums/' + album_id + '/assets', {'ids': [final_id]}, access)
        assert removed['success'] and removed['id'] == final_id
        independent = media.parent / 'after-recovery.png'
        independent.write_bytes(png())
        recovered_id = publish(api, token, album_id, independent)
        recovered = media / independent.name
        edit_source()
        save_rules(['private-folder'])
        ui.click('Overview')
        ui.click('Start watching')
        ui.wait(lambda: recovered.is_file() and recovered.read_bytes() == independent.read_bytes(),
                'download from the same album after clearing the conflicting membership', 50)
        ui.wait(lambda: any(row['asset_id'] == recovered_id for row in mappings()), 'record the recovered download')
        recovered_rows = mappings()
        row, = [r for r in recovered_rows if r['asset_id'] == recovered_id]
        assert row['direction'] == 1 and row['status'] == 0 and row['relative_path'] == recovered.name
        assert [r for r in recovered_rows if r['asset_id'] in (uploaded_id, remote_id)] == before
        assert identities() == first_files and (literal.stat().st_ino, digest(literal.read_bytes())) == literal_identity
        recovered_members = sorted([*expected, (recovered.name, recovered_id)])
        library_members = sorted([*recovered_members, (literal.name, final_id)])
        server_matches(recovered_members, library_members)
        recovery_get, = transfers[len(first_transfers) + 1:]
        assert recovery_get == dict(method='GET', id=recovered_id, sha256=digest(independent.read_bytes()), status=200)
        ui.click('Overview')
        ui.snapshot('sameAlbumRecovered')
        ui.click('Quit')
        assert reopened.wait(timeout=12) == 0
    return dict(server=version, serverImage=SERVER, albumName=album_name, albumId=album_id, chooser=chooser,
                seedAssetId=remote_id, localAssetId=uploaded_id, serverMembers=expected, mappings=before,
                originalsAfterRestart=first_files, firstTransfers=first_transfers, repeatTransfers=0, reopenedScan=scan,
                scopeCase=scope_case, libraryScope=library_scope, namedScope=named_scope,
                uploadRecursionRetained=True, persistedExcludedFolders=source['excludeDirectories'],
                albumInventoriesBeforeRestart=read_count, albumInventoriesAfterRestart=restart_reads,
                nestedFileOutsideNamedMirror={'inode': nested_original[0], 'sha256': nested_original[1]},
                excludedLinuxBasename={'name': literal.name, 'inode': literal_identity[0], 'sha256': literal_identity[1]},
                extraRulesSavedThroughEditor=extended,
                afterClearingExclusion={'transfer': added, 'mapping': literal_row, 'serverMembers': final_members,
                                        'nextScanError': reason},
                afterMembershipRemoval={'originalRetainedInLibrary': final_id, 'albumMembers': recovered_members,
                                        'transfer': recovery_get, 'mappings': recovered_rows, 'ruleRestored': 'private-folder'},
                accountClock=reopened_state['lastSuccessfulSync'], savedRevision=saved['revision'],
                guiPids=[app.pid, reopened.pid], workerPids=[first_worker, second_worker], normalExits=[0, 0])
