"""Time a disconnected album pull in the released .NET application inside its private Flatpak."""
import hashlib
import json
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing
from email import message_from_bytes, policy

from handover import FLOW, Peer, serving_peer


UPLOAD_BODY = b'local photo queued during a disconnected shipping album pull'


class PollPeer(Peer):
    def do_GET(self):
        if self.path == '/socket.io/?EIO=4&transport=polling':
            self.server.refused_sockets += 1
            return self.reply(404, {})
        return super().do_GET()

    def do_POST(self):
        if self.path != '/api/assets':
            return super().do_POST()
        if self.headers.get('x-api-key') != FLOW['KEY']:
            return self.reply(401, {})
        body = self.rfile.read(int(self.headers['Content-Length']))
        form = message_from_bytes(b'Content-Type: ' + self.headers['Content-Type'].encode() + b'\r\n\r\n' + body,
                                  policy=policy.default)
        parts = [part for part in form.iter_parts() if part.get_param('name', header='content-disposition')]
        if not parts:
            return self.reply(400, {'message': 'Asset data is required'})
        images = [part for part in parts if part.get_param('name', header='content-disposition') == 'assetData']
        if len(images) != 1 or images[0].get_filename() != 'local.jpg' or images[0].get_payload(decode=True) != UPLOAD_BODY:
            self.server.unexpected.append('unexpected shipping upload')
            return self.reply(400, {})
        self.server.uploads.append(time.monotonic())
        return self.reply(201, {'id': 'shipping-local-poll-test', 'status': 'created'})


def trial(root, profile, launch):
    media = root / 'media'
    media.mkdir()
    mirror, inbox = media / 'mirror', media / 'inbox'
    mirror.mkdir()
    inbox.mkdir()
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert not list(profile.iterdir())
    asset_id = 'shipping-poll-original'
    original = b'photo introduced after the shipping worker completed its album inventory'
    photo = mirror / 'polled.jpg'
    with serving_peer(PollPeer) as peer:
        peer.assets.clear()
        peer.shipping = True
        peer.refused_sockets = 0
        writer = ['/worker', '--profile', str(root / 'config-source')]
        draft = json.loads(subprocess.check_output([*writer, 'describe']))
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=FLOW['KEY'],
                     allowInsecureHttp=True, batchIntervalSeconds=120,
                     maxBatchSize=10,
                     sources=[dict(path=str(mirror), mode='sync', albumName='Summer', extensions=['.jpg']),
                              dict(path=str(inbox), mode='uploadNew', extensions=['.jpg'])])
        subprocess.run([*writer, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True)
        shutil.copyfile(root / 'config-source/active/config.yaml', profile / 'config.yaml')
        with launch(profile, media):
            deadline = time.monotonic() + 16
            while not peer.inventory_times:
                assert time.monotonic() < deadline, 'Initial shipping album query timed out'
                time.sleep(.05)
            initial = peer.inventory_times[-1]
            count = len(peer.inventory_times)
            # Shipping rebuilds the uploadNew baseline on both sides of its
            # initial album query. Introduce the new file after the second pass.
            log = root.parent / 'desktop-1.log'
            baseline = f'Persistent reconciliation for uploadNew queued 0 changed file(s) from {inbox}.'
            while log.read_text().count(baseline) < 2:
                assert time.monotonic() < deadline, 'Initial shipping uploadNew baseline timed out'
                time.sleep(.05)
            assert not peer.originals and not photo.exists()
            (inbox / 'local.jpg').write_bytes(UPLOAD_BODY)
            peer.assets[asset_id] = dict(name=photo.name, bytes=original, trashed=False, album=FLOW['COLLECTION'])
            while not photo.exists() or photo.read_bytes() != original:
                assert time.monotonic() < initial + 16, 'No original from the periodic shipping album query'
                time.sleep(.05)
            assert len(peer.inventory_times) > count and peer.refused_sockets and not peer.unexpected
            interval = peer.inventory_times[count] - initial
            assert 8 <= interval <= 14, interval
            assert not peer.uploads, 'The isolated remote album pull also flushed a new local file'
            stop_requested = time.monotonic()
        with closing(sqlite3.connect((profile / 'sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
            assert sorted(row[0] for row in db.execute('SELECT asset_id FROM sync_entries')) == sorted(
                [asset_id, 'shipping-local-poll-test'])
        assert len(peer.uploads) == 1 and peer.uploads[0] >= stop_requested and not peer.unexpected
        assert peer.originals == [asset_id] and photo.read_bytes() == original
        return dict(batchIntervalSeconds=120, secondsBetweenAlbumQueries=round(interval, 3),
                    refusedSocketRequests=peer.refused_sockets, exactOriginalReads=1, savedAssetId=asset_id,
                    localSha256=hashlib.sha256(original).hexdigest(), localUploadDuringAlbumPull=False,
                    localUploadFlushedOnQuit=True, uploadSha256=hashlib.sha256(UPLOAD_BODY).hexdigest())
