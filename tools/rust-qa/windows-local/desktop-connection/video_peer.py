"""Pass one bounded Windows multipart video upload over COM3 to the private Immich server."""
import base64
from contextlib import ExitStack
import email
from email import policy
import hashlib
import http.client
import json
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'prototype/shipping-handover/windows'))
from first_launch_peer import PREFIX, READY, line, main, ready_server, save
from real_immich import forward, verify
from video_slot import CHUNK, SlotReader


NAME = 'prototype-camera.mp4'
MAX_UPLOAD = 8 * 1024**2


class Upload:
    def __init__(self, resources, origin, key, msg, file_size):
        assert msg['path'] == '/api/assets' and msg['authenticated'] is True
        self.length = msg['length']
        assert type(self.length) is int and file_size < self.length <= min(file_size + 65536, MAX_UPLOAD)
        self.content_type = msg['contentType']
        assert re.fullmatch(r'multipart/form-data;\s*boundary=(?:"[\w-]{1,70}"|[\w-]{1,70})',
                            self.content_type, re.ASCII), self.content_type
        self.peer = http.client.HTTPConnection(origin.hostname, origin.port, timeout=30)
        resources.callback(self.peer.close)
        self.body = resources.enter_context(tempfile.TemporaryFile(dir='/tmp'))
        self.raw_digest = hashlib.sha256()
        self.count = self.received = 0
        self.started = time.monotonic()
        self.peer.putrequest('POST', '/api/assets')
        self.peer.putheader('Content-Type', self.content_type)
        self.peer.putheader('Content-Length', str(self.length))
        self.peer.putheader('x-api-key', key)
        self.peer.endheaders()

    def accept(self, index, data):
        assert type(index) is int and index == self.count
        assert len(data) == min(CHUNK, self.length - self.received) and data
        self.peer.send(data)
        self.body.write(data)
        self.raw_digest.update(data)
        self.received += len(data)
        self.count += 1
        return {'accepted': index}

    def finish(self, msg, sample):
        assert self.received == self.length and self.count == msg['chunks']
        assert self.raw_digest.hexdigest() == msg['sha256']
        self.body.seek(0)
        message = email.message_from_bytes(b'Content-Type: '+self.content_type.encode('ascii')+b'\r\n\r\n'
                                           + self.body.read(self.length), policy=policy.default)
        file, = [part for part in message.iter_parts() if part.get_param('name',header='content-disposition') == 'assetData']
        assert file.get_filename() == NAME and file.get_payload(decode=True) == sample
        with self.peer.getresponse() as response:
            data = response.read(65537)
            assert len(data) <= 65536 and response.status == 201, response.status
            result = json.loads(data)
            assert result['status'] == 'created' and result['id']
            reply = dict(status=response.status, contentType=response.getheader('Content-Type'),
                         body=base64.b64encode(data).decode())
        self.peer.close()
        self.body.close()
        return reply, dict(id=result['id'], status=reply['status'], result=result['status'], filename=NAME,
                           bytes=len(sample), sha256=hashlib.sha256(sample).hexdigest(),
                           frames=self.count, multipartBytes=self.received,
                           multipartSha256=msg['sha256'], seconds=round(time.monotonic()-self.started, 3))


def observe(port, stream, sample, inputs, out, *, socket_path):
    assert 2*1024**2 < len(sample) <= 7*1024**2
    assert hashlib.sha256(sample).hexdigest() == inputs['files'][NAME]
    with ready_server(sample, inputs, out) as (api, key, receipt), ExitStack() as resources:
        origin = urlsplit(api.url)
        port.sendall(b'IFW-IMMICH HOST-READY\n')
        requests, uploads, probes, checks = [], [], [], {}
        upload = route = slot = None
        while True:
            frame = line(stream)
            if frame == READY:
                save(out/'interrupted.json', dict(requests=requests, uploads=uploads, checks=checks,
                                                  bytesReceived=upload.received if upload else 0))
                return False
            if not frame:
                continue
            if not frame.startswith(PREFIX):
                raise ValueError('Unexpected COM3 video frame.')
            msg = json.loads(frame[len(PREFIX):])
            if 'videoProbe' in msg:
                index = msg['videoProbe']
                assert index == len(probes) and index < 4 and not requests
                block = base64.b64decode(msg['body'], validate=True)
                assert len(block) == CHUNK
                probes.append(hashlib.sha256(block).hexdigest())
                reply = {'accepted': index, 'sha256': probes[-1]}
            elif 'videoProbeSeconds' in msg:
                times = msg['videoProbeSeconds']
                assert len(probes) == len(times) == 4 and all(0 < t < 120 for t in times)
                route = 'usb-slot' if sum(times) > 2.1 else 'serial'
                if route == 'usb-slot':
                    slot = SlotReader(resources, socket_path, first_attempt=out.name == 'attempt-1')
                save(out/'probe.json', dict(chunkBytes=CHUNK, durations=times, sha256=probes, route=route,
                                            slot=slot.binding if slot else None))
                reply = {'verified': 'probe'}
            elif 'videoUpload' in msg:
                action = msg['videoUpload']
                if action == 'begin':
                    assert upload is None and not uploads and route
                    upload = Upload(resources, origin, key, msg, len(sample))
                    reply = {'ready': True}
                elif action in ('chunk','slot'):
                    assert upload is not None
                    if route == 'usb-slot':
                        assert action == 'slot'
                        data = slot.read(msg['length'], msg['sha256'])
                    else:
                        assert action == 'chunk'
                        data = base64.b64decode(msg['body'], validate=True)
                    reply = upload.accept(msg['index'], data)
                    if upload.count == 1 or upload.count % 32 == 0:
                        with (out/'stream-progress.jsonl').open('a') as log:
                            print(json.dumps(dict(frames=upload.count, bytes=upload.received,
                                                  seconds=round(time.monotonic()-upload.started,3))), file=log)
                elif action == 'finish':
                    assert upload is not None
                    reply, item = upload.finish(msg, sample)
                    upload = None
                    item['route'] = route
                    uploads.append(item)
                    requests.append(['POST', '/api/assets', reply['status']])
                    save(out/'stream.json', item)
                else:
                    raise ValueError('Unexpected video upload operation.')
            elif 'check' in msg:
                phase = 'restart' if checks else 'upload'
                assert msg['check'] == phase and upload is None and len(uploads) == 1
                snapshot = msg['snapshot']
                remote = verify(api, key, sample, snapshot, filename=NAME, album_name='HTTPS Video', asset_type='VIDEO')
                assert remote['assetId'] == uploads[0]['id'] and remote['originalBytes'] == len(sample)
                checks[phase] = dict(remote=remote, local=snapshot, requests=len(requests), uploads=len(uploads))
                save(out/(phase+'.json'), checks[phase])
                if phase == 'restart':
                    assert remote == checks['upload']['remote'] and snapshot == checks['upload']['local']
                    save(out/'server.json', dict(receipt, checks=checks, requests=requests, uploads=uploads))
                reply = {'verified': phase}
            else:
                small_uploads = []
                reply = forward(origin, key, msg, small_uploads)
                assert not small_uploads, 'A video original bypassed the measured stream.'
                requests.append([msg['method'], urlsplit(msg['path']).path, reply['status']])
            port.sendall(json.dumps(reply, separators=(',', ':')).encode()+b'\n')
            if 'restart' in checks:
                return True


if __name__ == '__main__':
    main(observe, trials=('real-immich-video',))
