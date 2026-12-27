"""Reconnect the signed-in portable watcher to the preceding session's private Immich."""
import argparse
from contextlib import closing
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import sys
import threading
import time
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
PHOTO = 'all-after-login.png'


def read_state(profile):
    with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        ids = dict(db.execute('SELECT relative_path, asset_id FROM sync_entries'))
        clocks = [clock for (clock,) in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
        assert len(ids) == db.execute('SELECT COUNT(*) FROM sync_entries').fetchone()[0] and len(clocks) == 1
        return dict(ids=ids, clock=clocks[0])


def observe(report_path, proceed):
    report = json.loads(report_path.read_bytes())
    profile = Path(report['profile']).resolve(strict=True)
    work = profile.parent.parent
    assert work.parent == Path(r'C:\ifw-ui') and work.name.startswith('ifw-portable-update-')
    assert report_path.parent == proceed.parent == work.parent
    prior = report['observations']['restart']
    previous = dict(ids={name: row['assetId'] for name, row in prior['rows'].items()}, clock=prior['clock'])
    assert len(previous['ids']) == len(set(previous['ids'].values())) == 5
    folder = work/'All inbox'
    assert any(s['path'] == str(folder) and s['mode'] == 'uploadAll' and s['albumName'] == 'QA All'
               for s in prior['settings'])
    disc = Path(HERE.anchor)
    spec = json.loads((disc/'manifest.json').read_bytes())
    assert spec['sourceRevision'] == report['sourceRevision'] and spec['portableUpdate']['checkLoginPeer']
    image = (disc/PHOTO).read_bytes()
    digest = hashlib.sha256(image).hexdigest()
    assert spec['files'][PHOTO] == digest and image.startswith(b'\x89PNG\r\n\x1a\n')
    assert 1024 <= report['loginPeerPort'] <= 65535
    online = threading.Event()
    compressed = {}

    def track(method, request_path, request, reply):
        route = urlsplit(request_path).path
        if (method, route) in (('POST', '/api/search/metadata'), ('GET', '/api/albums')) and 200 <= reply['status'] < 300:
            online.set()

    def prepare(server):
        server.after_forward = track
        if spec['portableUpdate'].get('checkEncodedInventory'):
            from functools import partial
            encode = runpy.run_path(str(HERE/'encoded_update.py'))['compress_reply']
            server.encode_metadata = partial(encode, compressed)

    bridge = runpy.run_path(str(HERE/'real_immich_guest.py'))['bridge']
    with bridge(fresh=True, listen_port=report['loginPeerPort'], prepare_listener=prepare) as server:
        deadline = time.monotonic() + 180
        while not proceed.is_file() and time.monotonic() < deadline:
            time.sleep(.2)
        assert proceed.is_file(), 'The real Explorer child was not acknowledged within 180 seconds.'
        assert online.wait(timeout=150), 'The signed-in watcher did not read an album from the private Immich.'
        assert read_state(profile) == previous
        assert server.exchange(dict(check='login-online', history=previous)) == {'verified': 'login-online'}
        photo = folder/PHOTO
        with photo.open('xb') as written:
            written.write(image)
        stat = photo.stat()
        assert stat.st_ino and photo.read_bytes() == image
        deadline = time.monotonic() + 150
        while True:
            current = read_state(profile)
            assert all(current['ids'].get(name) == asset for name, asset in previous['ids'].items())
            if set(current['ids']) == set(previous['ids']) | {PHOTO} and current['clock'] > previous['clock']:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError('No new mapping and account clock for the post-login original.')
            time.sleep(.25)
        assert len(set(current['ids'].values())) == 6 and photo.stat().st_ino == stat.st_ino
        sample = dict(name=PHOTO, sha256=digest, fileId=stat.st_ino)
        assert server.exchange(dict(check='login-upload', history=current, photo=sample)) == {'verified': 'login-upload'}
        result = dict(before=previous, after=current, photo=sample, port=server.server_port, observedAlbumRead=True)
        if spec['portableUpdate'].get('checkEncodedInventory'):
            result['compressedMetadata'] = compressed.copy()
        return result


def verify_raw_upload(server, before, after):
    uploads = server['uploads']
    assert len(uploads) == after['uploadCount'] == before['uploadCount'] + 1
    assert len(server['downloads']) == before['downloadCount'] == after['downloadCount']
    [new] = uploads[before['uploadCount']:]
    expected = dict(name=PHOTO, id=after['history']['ids'][PHOTO], sha256=after['photo']['sha256'],
                    status=201, result='created')
    assert all(new[key] == value for key, value in expected.items())
    assert all(old['name'] != PHOTO and old['id'] != new['id'] for old in uploads[:-1])
    requests = server['requests']
    count = after['requests'] - before['requests']
    assert 0 < count <= len(requests)
    successful_posts = [n for n, (method, path, status) in enumerate(requests)
                        if method == 'POST' and urlsplit(path).path == '/api/assets' and 200 <= status < 300]
    assert len(successful_posts) == 1
    index = successful_posts[0]
    assert index >= len(requests) - count and requests[index][2] == new['status']


def verify(inputs, guest, server):
    assert inputs['portableUpdate']['checkLoginPeer'] and guest['standardUser']
    assert server['sourceRevision'] == guest['sourceRevision'] == inputs['revision']
    assert server['packageSha256'] == guest['packageSha256'] == inputs['packageSha256']
    runpy.run_path(str(HERE/'portable_update.py'))['verify'](inputs, guest)
    signed_in = guest['windowsLogin']
    assert signed_in['previousLogon'] != signed_in['currentLogon'] and signed_in['parentPid'] == signed_in['explorer']
    process = signed_in['onlineProcess']
    assert process['pid'] > 0 and type(process['exit']) is int and process['exit'] == 0
    assert process['exitedInTime'] is True and process['wroteResult'] is True
    online = signed_in['online']
    before, after = (server['checks'][stage] for stage in ('login-online', 'login-upload'))
    verify_raw_upload(server, before, after)
    assert online['before'] == before['history'] == signed_in['history']
    assert online['after'] == after['history'] and online['port'] == guest['loginPeerPort']
    assert online['observedAlbumRead'] and online['after']['clock'] > online['before']['clock']
    ids, updated = online['before']['ids'], online['after']['ids']
    assert len(set(ids.values())) == 5 and len(set(updated.values())) == 6 and updated.keys() == ids.keys() | {PHOTO}
    assert all(updated[n] == value for n, value in ids.items())
    assert before['remote']['library'] == ids and after['remote']['library'] == updated
    assert (before['uploadCount'], before['downloadCount']) == (3, 2)
    assert (after['uploadCount'], after['downloadCount']) == (4, 2)
    assert online['photo'] == after['photo'] and online['photo']['name'] == PHOTO and online['photo']['fileId'] > 0
    assert online['photo']['sha256'] == after['remote']['originals'][PHOTO] == inputs['files'][PHOTO]
    assert after['remote']['albums']['QA All'][PHOTO] == updated[PHOTO]
    return {'before': [3, 2], 'after': [4, 2], 'photo': online['photo'], 'assetId': updated[PHOTO]}


if __name__ == '__main__':
    if sys.argv[1:2] == ['--verify'] and len(sys.argv) == 5:
        print(json.dumps(verify(*(json.loads(Path(arg).read_bytes()) for arg in sys.argv[2:]))))
        raise SystemExit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('proceed', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if os.name != 'nt' or os.environ.get('USERNAME', '').lower() != 'ifw-ui' or ctypes.windll.shell32.IsUserAnAdmin():
        parser.error('This check runs in the dedicated standard Windows desktop.')
    result = observe(args.report.resolve(strict=True), args.proceed.resolve())
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
