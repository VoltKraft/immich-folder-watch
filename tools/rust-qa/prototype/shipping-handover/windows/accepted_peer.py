"""An independent host-side upload peer for the isolated Windows serial relay."""
import base64
from datetime import datetime, timedelta
import email
from email import policy
import hashlib
import json
import os
from pathlib import Path
import select
import socket
import uuid

ORIGINAL = b'\xff\xd8original accepted before the Windows worker recorded its mapping\xff\xd9'


def parse(request, baseline):
    assert request['method'] == 'POST' and request['path'] == '/api/assets'
    assert request['localBeforeResponse'] == baseline['local']
    body = base64.b64decode(request['body'], validate=True)
    assert 0 < len(body) == request['length'] < 8192
    message = email.message_from_bytes(b'Content-Type: '+request['contentType'].encode('ascii')+b'\r\n\r\n'+body, policy=policy.default)
    assert message.get_content_type() == 'multipart/form-data' and not message.defects
    parts = {part.get_param('name',header='content-disposition'):part for part in message.iter_parts()}
    assert len(parts) == len(list(message.iter_parts()))
    assert set(parts) == {'assetData','filename','fileCreatedAt','fileModifiedAt','isFavorite'}
    original = parts.pop('assetData')
    assert original.get_filename() == 'accepted-before-mapping.jpg'
    data = original.get_payload(decode=True)
    assert data == ORIGINAL and len(data) == baseline['length'] and hashlib.sha256(data).hexdigest() == baseline['sha256']
    fields = {k:v.get_payload(decode=True).decode('utf-8') for k,v in parts.items()}
    assert fields['filename'] == original.get_filename() and fields['isFavorite'] == 'false'
    seconds, fraction = divmod(baseline['modifiedTicks'],10_000_000)
    date = datetime(1,1,1) + timedelta(seconds=seconds)
    assert fields['fileModifiedAt'] == date.strftime('%Y-%m-%dT%H:%M:%S') + f'.{fraction:07}Z'
    return fields, data


class HostPeer:
    def __init__(self, work, phase, cfg, save):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.connect(str(work/'peer.sock'))
        self.buffer = b''
        self.phase = phase
        self.stage = cfg['stage']
        self.save = save
        self.count = 0
        self.store = phase.parent/'remote-assets'
        if self.stage == 'cut-accepted':
            self.store.mkdir()
        else:
            assert self.store.is_dir()

    def poll(self, baseline):
        if select.select([self.socket],[],[],0)[0]:
            block = self.socket.recv(65536)
            assert block, 'Upload serial channel closed before result'
            self.buffer += block
            assert len(self.buffer) < 32768
        if b'\n' not in self.buffer:
            return
        line, self.buffer = self.buffer.split(b'\n',1)
        # Windows probes the serial device during boot. The relay starts a
        # fresh line when it opens COM2; only its framed requests reach the peer.
        if not line.startswith(b'IFW-UPLOAD '):
            return
        request = json.loads(line.removeprefix(b'IFW-UPLOAD '))
        assert baseline and self.count == 0
        fields, data = parse(request,baseline)
        self.count += 1
        self.save(self.phase/'upload-request.json', request)
        key = hashlib.sha256(data).hexdigest()
        record_path = self.store/(key+'.json')
        if self.stage == 'cut-accepted':
            assert not list(self.store.iterdir())
            asset = dict(id=str(uuid.uuid4()), original=base64.b64encode(data).decode('ascii'), length=len(data), sha256=key, fields=fields)
            self.save(record_path, asset)
            fd = os.open(self.store, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            return dict(baseline, event='ack', asset=asset, remoteOutcome='created', responseDelivered=False,
                        withheldResponse={'httpStatus':201,'body':{'id':asset['id'],'status':'created'}})
        assert sorted(self.store.iterdir()) == [record_path]
        asset = json.loads(record_path.read_bytes())
        assert base64.b64decode(asset['original'],validate=True) == data and asset['fields'] == fields
        assert asset['sha256'] == key and asset['length'] == len(data)
        reply = {'httpStatus':200, 'body':{'id':asset['id'],'status':'duplicate'}}
        self.save(self.phase/'peer-response.json', reply)
        self.socket.sendall(json.dumps(reply).encode()+b'\n')
