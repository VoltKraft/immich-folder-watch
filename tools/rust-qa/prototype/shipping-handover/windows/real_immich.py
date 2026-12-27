"""Prepare the Windows test DVD and verify its two desktop sessions against disposable Immich."""
import argparse
import base64
from contextlib import ExitStack, closing, nullcontext
from email import message_from_bytes, policy
import hashlib
import http.client
import json
from pathlib import Path
import re
import runpy
import select
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.parse import urlsplit
from uuid import UUID
import zipfile

HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
MEDIA = runpy.run_path(str(PROTO / 'windows_media.py'))
SERVER = runpy.run_path(str(PROTO / 'immich_server.py'))
sha = MEDIA['digest']


def copy_pair(package, root, label=''):
    with zipfile.ZipFile(package) as bundle:
        prefix = 'immich-folder-watch-windows-x64/'
        revision = bundle.read(prefix + 'REVISION.txt').decode().strip()
        assert re.fullmatch('[a-f0-9]{40}', revision)
        checks = dict((line[66:], line[:64]) for line in bundle.read(prefix + 'SHA256SUMS').decode().splitlines())
        for exe in ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe'):
            assert bundle.namelist().count(prefix + exe) == 1
            local = root / (label + exe)
            local.write_bytes(bundle.read(prefix + exe))
            assert sha(local) == checks[exe]
    return revision


def disc(package, output, mirror=False, scope_hints=False, library=False, filename_case=None, previous_package=None,
         scan_revision=None, key_display=None, wpf_seed=None, permission_report=None, reserved_album=None,
         album_separators=False, accepted_clock=None, transfer_logs=None, cleanup_retry=None, cleanup_albums=None, live_logs=None, contrast=None):
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=output) as temp:
        root = Path(temp)
        revision = copy_pair(package, root)
        previous = None
        if previous_package:
            previous = dict(revision=copy_pair(previous_package, root, 'previous-'), packageSha256=sha(previous_package))
            assert previous['revision'] != revision
            if album_separators:
                assert previous['revision'] == 'c432f31c25c6198d5c76bdd75f0068fec01ba49e'
        for src in (HERE / 'real_immich_guest.py', HERE / 'real_immich.ps1', HERE / 'launch_controls.ps1',
                    PROTO / 'windows_guest.py', PROTO / 'windows_editor.py',
                    PROTO.parent / 'realtime/windows_system_fixture.py', PROTO.parent / 'realtime/verify.py'):
            shutil.copyfile(src, root / src.name)
        (output / 'sample.png').write_bytes(SERVER['png']())
        shutil.copyfile(output / 'sample.png', root / 'sample.png')
        originals = ('local-mirror.png', 'nested-local.png') if mirror else ()
        if cleanup_retry or cleanup_albums:
            for path in (HERE / 'cleanup_retry_ntfs.py', HERE / 'cleanup_retry_overview.ps1', PROTO / 'cleanup_retry.py',
                         PROTO / 'cleanup_retry_connection.py', PROTO / 'accepted_clock.py',
                         PROTO / 'upload_new_stop.py', PROTO / 'worker_flow.py'):
                shutil.copyfile(path, root / path.name)
            if cleanup_albums:
                shutil.copyfile(PROTO / 'overlap_cleanup_albums.py', root / 'overlap_cleanup_albums.py')
        if contrast:
            for src in (HERE / 'contrast.py', HERE / 'contrast.ps1', HERE / 'contrast_pixels.ps1',
                        HERE / 'contrast_startup.ps1', PROTO.parent / 'appearance/windows_colors.py'):
                shutil.copyfile(src, root / src.name)
        if live_logs:
            for name in ('live_activity.py', 'open_logs.ps1', 'live_activity.ps1'):
                shutil.copyfile(HERE / name, root / name)
            if live_logs == 'fixed':
                for name in ('windows_file_error.py', 'worker_flow.py'):
                    shutil.copyfile(PROTO / name, root / name)
        if transfer_logs:
            for path in (HERE/'transfer_logs.py', HERE/'transfer_logs.ps1', PROTO/'accepted_clock.py',
                         PROTO/'upload_new_stop.py', PROTO/'worker_flow.py'):
                shutil.copyfile(path, root/path.name)
            originals = ('log-local-0.png','log-local-1.png','log-refused.png')
        if library:
            for name in ('library_immich.py', 'library_immich.ps1'):
                shutil.copyfile(HERE / name, root / name)
            originals = ('local-root.png', 'local-album.png')
        if filename_case:
            shutil.copyfile(HERE / 'filename_immich.py', root / 'filename_immich.py')
        if scan_revision:
            for name in ('scan_revision.py', 'scan_revision.ps1'):
                shutil.copyfile(HERE / name, root / name)
            scenario = runpy.run_path(str(HERE / 'scan_revision.py'))
            originals = (scenario['OLD'], scenario['NEW'])
        if key_display:
            for name in ('key_display.py', 'key_display.ps1'):
                shutil.copyfile(HERE / name, root / name)
        if permission_report:
            for path in (HERE / 'permission_report.py', HERE / 'permission_report.ps1', PROTO / 'worker_flow.py'):
                shutil.copyfile(path, root / path.name)
        if reserved_album or album_separators:
            for name in ('reserved_album_immich.py', 'reserved_album_immich.ps1'):
                shutil.copyfile(HERE / name, root / name)
        if album_separators:
            shutil.copyfile(HERE / 'album_separator_immich.py', root / 'album_separator_immich.py')
            for name in ('file_moves.py', 'large_folder_moves.py', 'sync_flow.py', 'upload_new_stop.py', 'worker_flow.py'):
                shutil.copyfile(PROTO / name, root / name)
        if reserved_album:
            for name in ('reserved_album.py', 'reserved_album_restart.py', 'reserved_album_retry.py', 'reserved_album_refresh.py',
                         'reserved_album_owned.py', 'album_title_ownership.py',
                         'duplicate_album_titles.py', 'duplicate_names.py', 'download_order.py', 'sync_flow.py',
                         'upload_new_stop.py', 'worker_flow.py', 'remote_filenames.py'):
                shutil.copyfile(PROTO / name, root / name)
        if wpf_seed:
            shutil.copyfile(wpf_seed, root / 'wpf-seed.json')
            if key_display:
                shutil.copyfile(HERE / 'key_import.py', root / 'key_import.py')
            for path in (HERE / 'import_trial.py', PROTO / 'windows_guest.py', PROTO / 'worker_flow.py'):
                target = root / path.relative_to(PROTO.parents[2])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
        if accepted_clock:
            for path in (HERE / 'accepted_clock_wpf.py', HERE / 'guided_import.ps1',
                         PROTO / 'accepted_clock.py', PROTO / 'upload_new_stop.py', PROTO / 'worker_flow.py'):
                shutil.copyfile(path, root / path.name)
            if accepted_clock != 'split-live':
                shutil.copyfile(PROTO / 'download_clock.py', root / 'download_clock.py')
        if filename_case == 'fixed':
            for name in ('remote_filenames.py', 'download_order.py', 'duplicate_names.py', 'sync_flow.py'):
                shutil.copyfile(PROTO / name, root / name)
        for name in originals:
            (output / name).write_bytes(SERVER['png']())
            shutil.copyfile(output / name, root / name)
        (root / 'run.ps1').write_text(MEDIA['BOOTSTRAP'].replace('windows_guest.py', 'real_immich_guest.py'), encoding='ascii')
        (root / 'run.cmd').write_bytes(b'@powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0run.ps1"\r\n')
        spec = dict(stage='real-immich', revision=revision, packageSha256=sha(package), mirror=mirror, scopeHints=scope_hints,
                    files={p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob('*')) if p.is_file()})
        if library:
            spec['library'] = True
        if filename_case:
            spec['filenameCase'] = filename_case
        if scan_revision:
            spec['scanRevision'] = scan_revision
        if key_display:
            spec['keyDisplay'] = key_display
        if permission_report:
            spec['permissionReport'] = permission_report
        if reserved_album:
            spec['reservedAlbum'] = reserved_album
        if album_separators:
            spec['albumSeparators'] = True
        if accepted_clock:
            spec['acceptedClock'] = accepted_clock
        if transfer_logs:
            spec['transferLogs'] = transfer_logs
        if contrast:
            spec['contrast'] = contrast
        if live_logs:
            spec['liveLogs'] = live_logs
        if cleanup_retry:
            spec['cleanupRetry'] = cleanup_retry
        if cleanup_albums:
            spec['cleanupAlbums'] = cleanup_albums
        if previous:
            spec['previous'] = previous
        (root / 'inputs.json').write_text(json.dumps(spec))
        iso = output / 'inputs.iso'
        subprocess.run(['xorriso', '-as', 'mkisofs', '-quiet', '-iso-level', '3', '-J', '-R',
                        '-V', 'IFWIMMICH', '-o', iso.resolve(), root], check=True)
        spec['dvdSha256'] = sha(iso)
        (output / 'inputs.json').write_text(json.dumps(spec, indent=2) + '\n')


def inventory(api, key):
    headers = {'x-api-key': key}
    page = api.call('POST', '/search/metadata', {'page': 1, 'size': 100}, headers)['assets']
    assert page.get('nextPage') is None
    return page['items']


def verify(api, key, sample, snap, *, filename='windows-camera.png', album_name='Windows Camera', asset_type=None):
    headers = {'x-api-key': key}
    asset, = inventory(api, key)
    asset_id = str(UUID(asset['id']))
    assert snap['assetId'] == asset_id and snap['filename'] == asset['originalFileName'] == filename
    if asset_type is not None:
        assert asset['type'] == asset_type, asset['type']
    album, = api.call('GET', '/albums', headers=headers)
    assert album['albumName'] == snap['album'] == album_name
    page = api.call('POST', '/search/metadata', {'albumIds': [album['id']], 'page': 1}, headers)['assets']
    assert page.get('nextPage') is None and [a['id'] for a in page['items']] == [asset_id]
    body = api.call('GET', '/assets/' + asset_id + '/original', headers=headers, raw=True)
    assert body == sample and snap['sha256'] == hashlib.sha256(body).hexdigest()
    return dict(assetId=asset_id, albumId=album['id'], albumName=album['albumName'],
                members=[asset_id], assetCount=1, originalBytes=len(body), sha256=snap['sha256'],
                **({'type': asset['type']} if asset_type is not None else {}))


def publish_remote(api, key, path, album):
    with path.open('xb') as f:
        f.write(SERVER['png']())
    # Pass the scoped key on stdin. The original here exists only on the host.
    cmd = ['curl', '--disable', '--silent', '--show-error', '--fail', '--noproxy', '*',
           '--max-time', '20', '--header', '@-', '--form', 'assetData=@' + str(path) + ';type=image/png',
           '--form-string', 'filename=' + path.name, '--form-string', 'fileCreatedAt=2026-01-02T03:04:05Z',
           '--form-string', 'fileModifiedAt=2026-01-02T03:04:05Z', api.url + '/assets']
    raw = subprocess.check_output(cmd, input=('x-api-key: ' + key + '\n').encode())
    uploaded = json.loads(raw)
    assert uploaded['status'] == 'created'
    remote = str(UUID(uploaded['id']))
    if album is not None:
        added, = api.call('PUT', '/albums/' + album + '/assets', {'ids': [remote]}, {'x-api-key': key})
        assert added['id'] == remote and added['success']
    return remote


def mirror_inventory(api, key, out, previous, remote, snap):
    headers = {'x-api-key': key}
    expected = {'windows-camera.png': out / 'sample.png', 'remote-camera.png': out / 'remote-camera.png',
                'local-mirror.png': out / 'local-mirror.png'}
    assets = inventory(api, key)
    assert len(assets) == 3
    library = {row['originalFileName']: row['id'] for row in assets}
    assert library['remote-camera.png'] == remote and library['windows-camera.png'] == previous['assetId']
    assert len(set(library.values())) == 3 and set(expected) == set(library) == set(snap['files'])
    album, = api.call('GET', '/albums', headers=headers)
    assert album['id'] == previous['albumId'] and album['albumName'] == previous['albumName']
    page = api.call('POST', '/search/metadata', {'albumIds': [album['id']], 'page': 1}, headers)['assets']
    members = sorted(row['id'] for row in page['items'])
    assert page.get('nextPage') is None and members == sorted(library.values())
    originals = {}
    for name, path in expected.items():
        row = snap['files'][name]
        assert row['assetId'] == library[name] and row['sha256'] == sha(path) and row['album'] == album['albumName']
        received = api.call('GET', '/assets/' + library[name] + '/original', headers=headers, raw=True)
        assert received == path.read_bytes()
        originals[name] = dict(assetId=library[name], sha256=row['sha256'], bytes=len(received))
    return dict(originals=originals, albumId=album['id'], members=members, assetCount=len(library))


def forward(origin, key, msg, uploads):
    # This transport has one fixed upstream in the fixture's internal Docker network.
    path = msg['path']
    target = urlsplit(path)
    assert not (target.scheme or target.netloc or target.fragment)
    if target.path.rstrip('/') == '/api/socket.io':
        return dict(status=404, contentType=None, body='')
    assert re.fullmatch(r'/api/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*', target.path), target.path
    assert path.isascii() and all(32 < ord(c) < 127 for c in path)
    assert msg['method'] in ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')
    data = base64.b64decode(msg['body'], validate=True)
    assert len(data) <= 65536
    headers = {'x-api-key': key} if msg['authenticated'] else {}
    if msg['contentType']:
        headers['Content-Type'] = msg['contentType']
    with closing(http.client.HTTPConnection(origin.hostname, origin.port, timeout=12)) as peer:
        peer.request(msg['method'], path, data, headers)
        response = peer.getresponse()
        raw = response.read(65537)
        assert len(raw) <= 65536
        # Both clients check permission with an empty multipart POST to this same
        # endpoint. Count only requests that actually carried the original field.
        if (msg['method'] == 'POST' and path == '/api/assets'
                and (msg['contentType'] or '').partition(';')[0].strip().lower() == 'multipart/form-data'):
            form = message_from_bytes(b'Content-Type: ' + msg['contentType'].encode('ascii') + b'\r\n\r\n' + data,
                                      policy=policy.default)
            if any(part.get_content_disposition() == 'form-data'
                   and part.get_param('name', header='content-disposition') == 'assetData'
                   for part in form.iter_parts()):
                asset_id = None
                if 200 <= response.status < 300:
                    try:
                        result = json.loads(raw)
                    except (ValueError, UnicodeDecodeError):
                        result = None
                    if isinstance(result, dict):
                        asset_id = result.get('id')
                uploads.append({'status': response.status, 'id': asset_id})
        return dict(status=response.status, contentType=response.getheader('Content-Type'), body=base64.b64encode(raw).decode())


def observe(work, out, spec, child, qmp, save, memory, paired_gnome=None):
    sample = (out / 'sample.png').read_bytes()
    assert hashlib.sha256(sample).hexdigest() == spec['files']['sample.png']
    guest_peer = (spec.get('contrast') or spec.get('permissionReport') or spec.get('acceptedClock')
                  or spec.get('cleanupRetry') or spec.get('cleanupAlbums'))
    server = nullcontext((None, None)) if guest_peer else SERVER['disposable_server']()
    with server as (_, api), closing(socket.socket(socket.AF_UNIX)) as port, ExitStack() as stack:
        version = None
        if api is not None:
            _, (key,) = SERVER['create_api_keys'](api, SERVER['PERMISSIONS'])
            assert not inventory(api, key)
            version = api.call('GET', '/server/version', headers={'x-api-key': key})
            assert [version[k] for k in ('major', 'minor', 'patch')] == [3, 4, 2]
            origin = urlsplit(api.url)
        pair = None
        if paired_gnome:
            paired = runpy.run_path(str(PROTO / 'paired_desktops.py'))['PairedDesktop']
            pair = paired(stack, paired_gnome, out, spec['revision'])
        port.connect(str(work / 'peer.sock'))
        snapshots, uploads, requests = {}, [], []
        phases = ['upload', 'restart'] + (['mirror', 'mirror-restart'] if spec.get('mirror') else [])
        if spec.get('keyDisplay') or guest_peer:
            phases = []
        library = None
        transfer_logs = None
        if spec.get('transferLogs'):
            transfer_logs = runpy.run_path(str(HERE/'transfer_logs.py'))['ServerTrial'](api, key, out, publish_remote)
            phases = ['log-first','log-restart','log-refusal']
        if spec.get('library'):
            library = runpy.run_path(str(HERE / 'library_immich.py'))['LibraryMirror'](api, key, out, publish_remote)
            phases = ['library', 'library-restart']
        reserved = None
        if spec.get('reservedAlbum'):
            observer = runpy.run_path(str(HERE / 'reserved_album_immich.py'))['ReservedAlbum']
            reserved = observer(api, key, out, spec['reservedAlbum'], publish_remote)
            phases = list(reserved.phases)
        elif spec.get('albumSeparators'):
            observer = runpy.run_path(str(HERE / 'album_separator_immich.py'))['SeparatorAlbums']
            reserved = observer(api, key, out, publish_remote)
            phases = list(reserved.phases)
        scan = None
        if spec.get('scanRevision'):
            observer = runpy.run_path(str(HERE / 'scan_revision.py'))['ScanRevision']
            scan = observer(api, key, out, spec['scanRevision'], inventory)
            phases = scan.phases
        filename_album = None
        if spec.get('filenameCase'):
            phases.extend(('filename', 'filename-restart'))
            if spec['filenameCase'] == 'upgrade':
                phases.extend(('filename-upgrade', 'filename-upgrade-restart'))
        remote_asset = None
        mirror_restart_offsets = None
        offset, buffer = 0, bytearray()
        deadline = time.monotonic() + 780  # Boot and standard-user logon.
        next_sample = 0
        high_pressure = 0
        def check_host():
            nonlocal high_pressure, next_sample
            if time.monotonic() >= next_sample:
                health = memory()
                high_pressure = high_pressure + 1 if health['some'] >= 6 or health['full'] >= 3 else 0
                assert health['availableMiB'] >= 2048 and high_pressure < 2, health
                next_sample = time.monotonic() + 4

        guest_started = False
        while child.poll() is None and time.monotonic() < deadline:
            check_host()
            if select.select([port], [], [], .08)[0]:
                part = port.recv(32768)
                assert part, 'Guest serial connection closed'
                buffer.extend(part)
                assert len(buffer) <= 100000
                while b'\n' in buffer:
                    line, _, rest = buffer.partition(b'\n')
                    buffer = bytearray(rest)
                    if not line.strip():
                        continue
                    if not guest_started:
                        # Earlier test DVDs start directly with the first JSON frame.
                        # UEFI can write its own boot banner before Windows opens COM2.
                        ready = line.strip() == b'IFW-IMMICH READY'
                        if not ready and not line.startswith(b'IFW-IMMICH {'):
                            continue
                        guest_started = True
                        deadline = time.monotonic() + 780
                        if ready:
                            continue
                    if not line.startswith(b'IFW-IMMICH '):
                        raise RuntimeError(f'Unexpected COM2 frame prefix {line[:16].hex()} after {list(snapshots)} and {len(requests)} API requests')
                    assert api is not None, 'The permission trial must contact only its guest loopback peer'
                    msg = json.loads(line[len(b'IFW-IMMICH '):])
                    if msg.get('publishRemote'):
                        assert spec.get('mirror') and list(snapshots) == phases[:2] and remote_asset is None
                        remote_asset = (pair.publish(check_host) if pair else
                                        publish_remote(api, key, out / 'remote-camera.png', snapshots['restart']['albumId']))
                        print('Published the independent Immich original for the running Windows mirror', flush=True)
                        reply = {'assetId': remote_asset}
                    elif 'check' in msg:
                        phase = phases[len(snapshots)]
                        assert msg['check'] == phase
                        if transfer_logs:
                            snapshots[phase] = transfer_logs.check(phase, msg['snapshot'], uploads, requests)
                        elif scan:
                            snapshots[phase] = scan.check(phase, msg['snapshot'], uploads, requests)
                        elif reserved:
                            snapshots[phase] = reserved.check(phase, msg['snapshot'], uploads, requests)
                        elif library:
                            snapshots[phase] = library.check(msg['snapshot'], uploads, requests)
                        elif phase.startswith('filename'):
                            snapshots[phase] = filename_album.check(msg['snapshot'], requests)
                        elif phase.startswith('mirror'):
                            assert remote_asset
                            snapshots[phase] = mirror_inventory(api, key, out, snapshots['restart'], remote_asset, msg['snapshot'])
                            if pair and phase == 'mirror':
                                mirror_restart_offsets = len(requests), len(uploads)
                        else:
                            snapshots[phase] = verify(api, key, sample, msg['snapshot'])
                            if pair and phase == 'upload':
                                pair.start(api, key, snapshots[phase])
                            if phase == 'upload' and spec.get('liveLogs'):
                                log = msg['liveLog']
                                assert log['mappedIdWhileOpen'] == snapshots[phase]['assetId']
                                assert log['whileOpen'] == (spec['liveLogs'] == 'fixed') and log['afterReopen']
                                assert log['workerHistoryMatches'] == log['savedFileMatches'] == 1
                                save(out / 'verified-live-window.json',
                                     dict(revision=spec['revision'], packageSha256=spec['packageSha256'],
                                          live=log, upload=snapshots[phase]))
                            if phase == 'restart' and spec.get('filenameCase'):
                                scenario = runpy.run_path(str(HERE / 'filename_immich.py'))
                                filename_album = scenario['FilenameAlbum'](api, key, out, snapshots[phase], publish_remote,
                                                                           spec['filenameCase'], len(requests))
                        print('Verified the server inventory after Windows ' + phase, flush=True)
                        reply = {'verified': phase}
                    else:
                        reply = forward(origin, key, msg, uploads)
                        requests.append([msg['method'], urlsplit(msg['path']).path, reply['status']])
                    port.sendall(json.dumps(reply, separators=(',', ':')).encode() + b'\n')
            with (work / 'serial.log').open('rb') as stream:
                stream.seek(offset)
                lines = stream.read().splitlines(keepends=True)
            for raw in lines:
                if not raw.endswith(b'\n'):
                    break
                offset += len(raw)
                if not raw.startswith(b'IFW-PROTOTYPE '):
                    continue
                receipt = json.loads(raw.split(b' ', 1)[1])
                if (spec.get('liveLogs') or spec.get('contrast')) and receipt['status'] != 'passed':
                    save(out / 'guest-failure.json', receipt)
                    qmp(work, 'system_powerdown')
                    assert child.wait(timeout=120) == 0
                assert receipt['status'] == 'passed', receipt.get('error', 'Guest trial failed')
                guest = receipt['result']
                assert guest['revision'] == spec['revision'] and guest['packageSha256'] == spec['packageSha256']
                assert guest['directRouteRestored'] and guest['preflight']['hasNetworkAdapter'] is False
                assert list(snapshots) == phases
                if spec.get('contrast'):
                    assert not requests and not uploads and not snapshots
                    test = guest['contrast']
                    save(out / 'observed-contrast.json', dict(revision=spec['revision'], packageSha256=spec['packageSha256'],
                         guestMemoryMiB=2048, preflight=guest['preflight'], contrast=test))
                    assert test['mode'] == spec['contrast'] and test['quitExit'] == 0
                    assert test['restoredPortable'] and test['restoredSystem']
                elif spec.get('cleanupRetry'):
                    cases = {'uploadAll-restore'}
                    if spec['cleanupRetry'] == 'fixed':
                        cases.update({'uploadAll-unlocked', 'uploadAll-replace-during-verification',
                                      'uploadAll-identical-replacement', 'uploadNew-restore'})
                    assert not requests and not uploads and guest['cleanupRetry'] == spec['cleanupRetry']
                    assert set(guest['cases']) == cases
                    reopened = guest['refusedOriginalAtRestart']
                    assert reopened['workerSha256'] == spec['files']['immich-folder-watch-worker.exe']
                    assert reopened['originalStatuses'] == ([200, 503, 200] if spec['cleanupRetry'] == 'fixed' else [200, 503])
                elif spec.get('cleanupAlbums'):
                    assert not requests and not uploads
                elif spec.get('liveLogs'):
                    assert snapshots['upload'] == snapshots['restart'] and len(uploads) == 1
                    assert guest['live']['whileOpen'] == (spec['liveLogs'] == 'fixed')
                    assert guest['live']['afterReopen'] and guest['live']['watcherPreserved']
                    assert guest['file']['watcherPreserved'] and guest['event']['watcherPreserved']
                    assert guest['event']['target'] == 'eventLog' and guest['event']['savedRecordPresent']
                    if spec['liveLogs'] == 'fixed':
                        error = guest['fileErrorDesktop']
                        assert error['normalQuit'] and error['rejectedUploads'] and error['fileId']
                        assert error['nativeFile'] in error['overviewError'] and error['savedActivity'].endswith(error['overviewError'])
                    assert uploads[0]['status'] in (200, 201) and uploads[0]['id'] == snapshots['restart']['assetId']
                elif transfer_logs:
                    assert guest['transferLogs'] == spec['transferLogs'] and guest['redacted'] and guest['failureLogged']
                    assert snapshots['log-first'] == snapshots['log-restart']
                    assert guest['refusedAssetId'] in snapshots['log-refusal']['originals']
                    assert len(guest['savedSuccessLines']) == (4 if spec['transferLogs'] == 'fixed' else 0)
                elif spec.get('acceptedClock'):
                    assert not requests and not uploads and guest['acceptedClock'] == spec['acceptedClock']
                    assert guest['wpfSeedSha256'] == spec['files']['wpf-seed.json'] and guest['donorFilesPreserved']
                    assert guest['desktop']['clock'] > guest['originalClock']
                    assert guest['desktop']['originalRow']['asset_id'] != guest['desktop']['recoveredRow']['asset_id']
                    worker_sha = spec['files']['immich-folder-watch-worker.exe']
                    if spec['acceptedClock'] != 'split-live':
                        assert guest['refusedDownload']['workerSha256'] == worker_sha
                    if spec['acceptedClock'] == 'atomic':
                        assert guest['nativeModes']['workerSha256'] == guest['nativeModes']['recoveryWorkerSha256'] == worker_sha
                    if spec.get('previous'):
                        assert guest['upgradeFrom'] == spec['previous'] and guest['upgradedModes']['recoveryWorkerSha256'] == worker_sha
                        assert guest['upgradedModes']['workerSha256'] == spec['files']['previous-immich-folder-watch-worker.exe']
                elif spec.get('permissionReport'):
                    assert guest['permissionReport'] == spec['permissionReport'] and guest['originalTransfers'] == 0
                    assert guest['optionalApplied'] and guest['blockedDraftNotSaved'] and guest['redactedOutput']
                    assert not requests and not uploads
                elif spec.get('keyDisplay'):
                    assert guest['keyDisplay'] == spec['keyDisplay'] and guest['ordinaryOutputRedacted']
                    assert not requests and not uploads and not inventory(api, key)
                    if spec['keyDisplay'] == 'imported':
                        assert guest['wpfSeedSha256'] == spec['files']['wpf-seed.json']
                        assert guest['originalWpfFilesPreserved'] and guest['bothHistoryReadbacksMatched']
                        assert guest['twoOrdinaryProcesses'] and guest['noRepeatedOriginalTransfers']
                elif scan:
                    assert guest['scanCase'] == spec['scanRevision'] and scan.seen_requests == len(requests)
                elif reserved:
                    assert guest['reservedCase'] == spec.get('reservedAlbum', 'separators') and not uploads
                    assert snapshots['restored'] == snapshots['restart']
                    if spec.get('albumSeparators'):
                        assert snapshots['collision'] == snapshots['collisionRestart']
                        assert set(guest['workerTrials']) == {'fileMoves', 'largeFolderMoves'}
                elif library:
                    assert snapshots['library'] == snapshots['library-restart']
                else:
                    assert snapshots['upload'] == snapshots['restart']
                    assert all(row['status'] in (200, 201) for row in uploads) and uploads[0]['id'] == snapshots['restart']['assetId']
                    assert len(uploads) == (2 if spec.get('mirror') else 1)
                    assert all(row['snapshot']['assetId'] == uploads[0]['id'] for row in guest['observations'])
                if spec.get('mirror'):
                    assert snapshots['mirror'] == snapshots['mirror-restart']
                    assert uploads[1]['id'] == snapshots['mirror']['originals']['local-mirror.png']['assetId']
                    incoming = ['GET', '/api/assets/' + remote_asset + '/original', 200]
                    assert requests.count(incoming) == 1
                if filename_album:
                    assert all(snapshots[p] == snapshots['filename'] for p in phases if p.startswith('filename'))
                    sessions = guest['filenameObservations']
                    for observation in sessions:
                        if spec['filenameCase'] != 'control' and observation['binaryRevision'] == spec['revision']:
                            displayed = observation['ui']['filenameError']
                            assert scenario['LITERAL'] in displayed.replace('\\\\', '\\'), displayed
                if spec.get('cleanupAlbums'):
                    albums = guest['overlappingAlbums']
                    assert albums['workerSha256'] == spec['files']['immich-folder-watch-worker.exe'] and albums['previousFilePreserved']
                    correct = spec['cleanupAlbums'] == 'fixed'
                    assert albums['membership']['Child'] == [albums['replacementAsset'] if correct else albums['oldAsset']]
                receipt = dict(guest=guest, server=version, image=SERVER['SERVER'] if api is not None else None, inventories=snapshots,
                               transfers=uploads, requests=requests, guestMemoryMiB=2048)
                if reserved or transfer_logs or spec.get('contrast') or spec.get('liveLogs') or spec.get('acceptedClock') or spec.get('cleanupRetry') or spec.get('cleanupAlbums'):
                    save(out / 'verified-before-shutdown.json', receipt)
                if spec.get('contrast') and guest['contrast'].get('guestShutdownScheduled'):
                    try:
                        child.wait(timeout=42)
                    except subprocess.TimeoutExpired:
                        pass
                if child.poll() is None:
                    qmp(work, 'system_powerdown')
                assert child.wait(timeout=120) == 0
                receipt['cleanShutdown'] = True
                if pair:
                    request_offset, upload_offset = mirror_restart_offsets
                    resumed = requests[request_offset:]
                    probe = ['GET', '/api/assets/not-a-valid-id/original', 400]
                    originals = [r for r in resumed if r[0] == 'GET' and r[1].endswith('/original') and r != probe]
                    receipt['windowsMirrorRestart'] = dict(requests=resumed, uploads=len(uploads) - upload_offset,
                                                           originalDownloads=len(originals), permissionProbes=resumed.count(probe))
                    save(out / 'paired-session.json', receipt)
                    assert ['POST', '/api/search/metadata', 200] in resumed, resumed
                    assert not uploads[upload_offset:] and not originals, receipt['windowsMirrorRestart']
                    receipt['gnome'] = pair.finish(snapshots['mirror-restart'])
                if filename_album:
                    receipt['filenameSessions'] = dict(zip(phases[2:], filename_album.sessions, strict=True))
                if spec.get('filenameCase') == 'fixed':
                    cases = guest['filenameWorkerChecks']
                    assert set(cases) == {'reserved', 'new-album', 'original-path'}
                    for name, result in cases.items():
                        save(out / ('worker-' + name + '.json'), result)
                    if any('error' in result for result in cases.values()):
                        save(out / 'desktop-verified.json', receipt)
                        raise RuntimeError('Native filename check failed. See the worker reports in ' + str(out))
                if spec.get('contrast') and guest['contrast'].get('mismatches'):
                    save(out / 'contrast-mismatch.json', receipt)
                    raise AssertionError(guest['contrast']['mismatches'])
                save(out / 'verified.json', receipt)
                return
        raise TimeoutError('No terminal receipt from the isolated Windows desktop')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('output', type=Path)
    scenarios = parser.add_mutually_exclusive_group()
    scenarios.add_argument('--mirror', action='store_true', help='Follow an independently published original into a Windows mirror')
    scenarios.add_argument('--library', action='store_true', help='Sync unassigned and album originals in an unnamed mirror')
    scenarios.add_argument('--filename-case', choices=('control', 'fixed', 'upgrade'), help='Receive a regular sibling of a Linux-only filename')
    scenarios.add_argument('--scan-revision', choices=('control', 'fixed'), help='Scan after an external edit to the saved folder')
    scenarios.add_argument('--key-display', choices=('control', 'fixed', 'imported'), help='Check explicit key visibility with synthetic test values')
    scenarios.add_argument('--permission-report', choices=('control', 'fixed'), help='Check optional and required album.update refusals on Windows')
    scenarios.add_argument('--reserved-album', choices=('control', 'fixed'), help='Receive independent Immich originals alongside a reserved album title')
    scenarios.add_argument('--album-separators', action='store_true', help='Reopen a real NTFS album collision created by the previous package')
    scenarios.add_argument('--accepted-clock', choices=('split', 'split-live', 'atomic'), help='Interrupt an acknowledged upload in an imported WPF profile')
    scenarios.add_argument('--transfer-logs', choices=('control','fixed'), help='Compare per-file upload and download activity with the real server')
    scenarios.add_argument('--contrast', choices=('control','fixed'), help='Inspect the live editor against native Windows contrast colors')
    scenarios.add_argument('--live-logs', choices=('control', 'fixed'), help='Follow an upload in the open Windows session log')
    scenarios.add_argument('--cleanup-retry', choices=('control', 'fixed'), help='Hold a native NTFS reader during verified local deletion')
    parser.add_argument('--overlap-cleanup-albums', choices=('old', 'fixed'),
                        help='Also verify a same-size replacement shared by two cleanup sources')
    parser.add_argument('--wpf-seed', type=Path, help='Retained x64 WPF test upload receipt for the imported-profile trial')
    parser.add_argument('--previous-package', type=Path, help='Previous Windows ZIP used to create the mappings for the upgrade trial')
    parser.add_argument('--scope-hints', action='store_true', help='Check both mirror scope explanations in place of the earlier checkbox')
    args = parser.parse_args()
    if args.scope_hints and not args.mirror:
        parser.error('--scope-hints requires --mirror')
    if args.overlap_cleanup_albums and any((args.mirror, args.library, args.filename_case, args.scan_revision,
            args.key_display, args.permission_report, args.reserved_album, args.album_separators, args.accepted_clock,
            args.transfer_logs, args.live_logs, args.contrast, args.cleanup_retry == 'control')):
        parser.error('--overlap-cleanup-albums can run alone or with --cleanup-retry fixed')
    if args.filename_case == 'upgrade' or args.album_separators:
        if not args.previous_package:
            parser.error('--filename-case upgrade and --album-separators require --previous-package')
    elif args.previous_package and args.accepted_clock != 'atomic':
        parser.error('--previous-package requires a filename, album separator or atomic clock upgrade trial')
    if bool(args.wpf_seed) != bool(args.key_display == 'imported' or args.accepted_clock):
        parser.error('the imported key and interrupted upload trials require --wpf-seed')
    disc(args.package, args.output, args.mirror, args.scope_hints, args.library, args.filename_case,
         args.previous_package, args.scan_revision, args.key_display, args.wpf_seed, args.permission_report,
         args.reserved_album, args.album_separators, args.accepted_clock, args.transfer_logs, args.cleanup_retry,
         args.overlap_cleanup_albums, args.live_logs, args.contrast)
