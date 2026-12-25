"""Verify a Windows editor's album switch against an independent private Immich server."""
import base64
import hashlib
import json
from pathlib import Path
import runpy
from urllib.parse import urlsplit

from three_folder_peer import PREFIX, READY, SERVER, forward, line, memory_before_start, private_server, save
from first_launch_peer import main
from gnome_album_selection import prepare_shared_photo, check_memberships


PHASES = ('initial', 'applied', 'restart')
EXPECTED_READS = dict(initial=1, applied=2, restart=2)


def verify_guest(inputs, result):
    fixture = result['fixture']
    if (result['packageSha256'] != inputs['packageSha256'] or fixture['sha256'] != inputs['files']['sample.png']
            or fixture['filename'] != 'shared-photo.png' or set(fixture['albums']) != {'Original album', 'Second album'}
            or len(set(fixture['albums'].values())) != 2 or not fixture['assetId']):
        raise ValueError('The Windows album switch used different package or fixture inputs.')
    checks = result['checks']
    if set(checks) != set(PHASES) or result['uploads'] or result['successfulMutations']:
        raise ValueError('Incomplete album switch or unexpected changes at the server.')
    initial = checks['initial']
    if result['filesystem'] != 'NTFS':
        raise ValueError('The album switch did not use NTFS.')
    for phase in PHASES:
        check = checks[phase]
        album = 'Original album' if phase == 'initial' else 'Second album'
        if (check['host'] != dict(verified=phase, originalReads=EXPECTED_READS[phase])
                or check['originalReads'] != EXPECTED_READS[phase] or check['clock'] != initial['clock']
                or not check['clock'] or check['source'] != dict(initial['source'], albumName=album)
                or check['source']['mode'] != 'sync' or check['file'] != initial['file']
                or check['file']['sha256'] != fixture['sha256'] or int(check['file']['fileId']) <= 0
                or check['row'] != dict(initial['row'], album_name=album)
                or check['row']['asset_id'] != fixture['assetId'] or check['row']['rowid'] <= 0
                or check['row']['relative_path'] != fixture['filename'] or check['row']['source_path'] != check['source']['path']
                or (check['row']['direction'],check['row']['status']) != (1,0)
                or check['row']['last_synchronized_at_utc'] != check['clock'] or check['row']['file_size'] != check['file']['bytes']):
            raise ValueError(f'The Windows file, mapping or server evidence differs at {phase}.')
    if initial['revision'] == checks['applied']['revision'] or checks['applied']['revision'] != checks['restart']['revision']:
        raise ValueError('The edited folder settings did not survive the ordinary restart.')
    validator = Path(__file__).resolve().parents[2]/'prototype/shipping-handover/windows/album_selection.py'
    runpy.run_path(str(validator))['verify_sessions'](result['sessions'])
    reads = [r for r in result['requests'] if r['method'] == 'GET' and r['path'].endswith('/original')
             and r['path'] != '/api/assets/not-a-valid-id/original']
    if len(reads) != 2 or any(r != dict(method='GET', path='/api/assets/'+fixture['assetId']+'/original',
                                         status=200, originalSha256=fixture['sha256'], bytes=initial['file']['bytes'])
                              for r in reads):
        raise ValueError('The Windows observer did not report both complete original reads.')


def attempt(port, stream, sample, inputs, out, *, socket_path):
    available = memory_before_start()
    with private_server(out) as (_, api, project):
        login, (key,) = SERVER['create_api_keys'](api, SERVER['PERMISSIONS'])
        version = api.call('GET', '/server/version', headers={'x-api-key': key})
        assert [version[name] for name in ('major', 'minor', 'patch')] == [3, 4, 2]
        donor = out/'shared-photo.png'
        donor.write_bytes(sample)
        albums, asset = prepare_shared_photo(api, login, donor)
        fixture = dict(albums=albums, assetId=asset, filename=donor.name, sha256=hashlib.sha256(sample).hexdigest())
        initial = check_memberships(api, key, donor, asset, albums.values())
        receipt = dict(sourceRevision=inputs['revision'], packageSha256=inputs['packageSha256'],
                       composeProject=project, hostAvailableBeforeStart=available, serverImage=SERVER['SERVER'],
                       server=version, fixture=fixture)
        save(out/'ready.json', receipt)
        port.sendall(b'IFW-IMMICH HOST-READY\n')
        origin = urlsplit(api.url)
        checks, requests, uploads, reads = {}, [], [], []
        original_reads = 0
        while True:
            frame = line(stream)
            if not frame:
                continue
            if frame == READY:
                save(out/'interrupted.json', dict(receipt, checks=checks, requests=requests))
                return False
            if not frame.startswith(PREFIX):
                raise ValueError('Unexpected frame from the Windows test port.')
            msg = json.loads(frame[len(PREFIX):])
            if msg == {'albumSelection': 'fixture'}:
                reply = fixture
            elif 'albumSelection' in msg:
                phase = PHASES[len(checks)]
                assert msg == dict(albumSelection=phase, assetId=asset, sha256=fixture['sha256'])
                assert original_reads == EXPECTED_READS[phase] and not uploads
                title = 'Original album' if phase == 'initial' else 'Second album'
                last_reads = checks['applied']['albumReads'] if phase == 'restart' else 0
                assert reads[last_reads:].count(albums[title]) > 0
                members = check_memberships(api, key, donor, asset, albums.values())
                assert members == initial
                reply = dict(verified=phase, originalReads=original_reads)
                checks[phase] = dict(reply, albumReads=len(reads), memberships=members)
                save(out/(phase+'.json'), checks[phase])
                if phase == 'restart':
                    save(out/'server.json', dict(receipt, requests=requests, checks=checks, uploads=uploads))
            else:
                reply = forward(origin, key, msg, uploads)
                method, path, status = msg['method'], urlsplit(msg['path']).path, reply['status']
                requests.append([method, path, status])
                if method == 'GET' and path.endswith('/original') and path != '/api/assets/not-a-valid-id/original':
                    assert path == '/api/assets/' + asset + '/original' and status == 200
                    assert base64.b64decode(reply['body'], validate=True) == sample
                    original_reads += 1
                elif 200 <= status < 300:
                    if (method, path) == ('POST', '/api/search/metadata'):
                        reads.extend(json.loads(base64.b64decode(msg['body'], validate=True)).get('albumIds', []))
                    elif method != 'GET':
                        raise ValueError('The album switch changed the remote library.')
            port.sendall(json.dumps(reply, separators=(',', ':')).encode() + b'\n')
            if msg.get('albumSelection') == 'restart':
                return True


if __name__ == '__main__':
    main(attempt, trials=('album-selection',))
