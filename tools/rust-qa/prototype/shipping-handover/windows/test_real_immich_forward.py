"""Count actual upload attempts without losing an empty multipart permission reply."""
import base64
from contextlib import nullcontext
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

import first_launch_peer
from real_immich import forward


class AssetPostTests(unittest.TestCase):
    def forward(self, body, status, reply, uploads):
        content_type = 'multipart/form-data; boundary="trial"'
        msg = dict(method='POST', path='/api/assets', authenticated=True,
                   contentType=content_type, body=base64.b64encode(body).decode())
        with patch('http.client.HTTPConnection') as connect:
            peer = connect.return_value
            response = peer.getresponse.return_value
            response.status = status
            response.read.return_value = reply
            response.getheader.return_value = 'application/json'
            actual = forward(urlsplit('http://127.0.0.1:8080'), 'synthetic', msg, uploads)
            peer.request.assert_called_once_with('POST', '/api/assets', body,
                                                 {'x-api-key': 'synthetic', 'Content-Type': content_type})
        self.assertEqual(status, actual['status'])
        self.assertEqual(reply, base64.b64decode(actual['body']))

    def test_permission_and_metadata_posts_preserve_the_refusal_without_counting_an_original(self):
        uploads = []
        refused = b'{"error":"Bad Request","statusCode":400}'
        self.forward(b'--trial\r\n\r\n--trial--\r\n', 400, refused, uploads)
        self.forward(b'--trial\r\nContent-Disposition: form-data; name="note"\r\n\r\nassetData\r\n--trial--\r\n',
                     400, refused, uploads)
        self.assertEqual([], uploads)

    def test_both_original_field_spellings_and_a_refused_file_record_the_attempt(self):
        uploads = []
        for field in (b'assetData', b'"assetData"'):
            body = b'--trial\r\nContent-Disposition: form-data; name=' + field + b'; filename="test.png"\r\n\r\npng-bytes\r\n--trial--\r\n'
            self.forward(body, 201, b'{"id":"sample"}', uploads)
        self.forward(body, 403, b'{"message":"Forbidden"}', uploads)
        self.assertEqual([{'id': 'sample', 'status': 201}, {'id': 'sample', 'status': 201},
                          {'id': None, 'status': 403}], uploads)


class ConnectedCompletionTests(unittest.TestCase):
    def test_only_the_requested_guard_waits_for_an_extra_desktop_open(self):
        phases = ['service-old', 'upload', 'restart']
        for guarded in (False, True):
            with self.subTest(guarded=guarded), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                frames = []
                for phase in phases:
                    if phase != 'restart':
                        frames.append({'method': 'POST', 'path': '/api/assets'})
                    frames.append({'check': phase, 'snapshot': {}})
                frames.extend([{'method': 'GET', 'path': '/api/server/version'}, {'check': 'complete'}])
                stream = BytesIO(b''.join(b'IFW-IMMICH ' + json.dumps(frame).encode() + b'\n' for frame in frames))
                settings = dict(trial='prototype-msi', files={'service-connected.json': True},
                                msiBuildInputs={'service-successor.json': True}, serviceProfileGuards=guarded)
                def respond(_origin, _key, message, uploads):
                    if message['method'] == 'POST':
                        uploads.append({'status': 201, 'id': str(len(uploads) + 1)})
                    return {'status': 201 if message['method'] == 'POST' else 200}
                api = Mock(url='http://127.0.0.1:8080')
                with patch('first_launch_peer.ready_server', return_value=nullcontext((api, 'synthetic', {}))), \
                     patch('first_launch_peer.forward', side_effect=respond), \
                     patch('service_migration_connected_peer.ServiceAlbum') as album:
                    album.return_value.verify.return_value = {'assetIds': ['1', '2']}
                    self.assertTrue(first_launch_peer.attempt(Mock(), stream, b'', settings, out, socket_path=None))
                    self.assertEqual(4 if guarded else 3, album.return_value.verify.call_count)
                report = json.loads((out/'server.json').read_bytes())
                self.assertEqual(phases, list(report['checks']))
                self.assertEqual(guarded, 'final' in report)
                if guarded:
                    self.assertEqual({'remote': report['checks']['restart']['remote'], 'uploads': 2}, report['final'])
                    self.assertEqual(['GET', '/api/server/version', 200], report['requests'][-1])


if __name__ == '__main__':
    unittest.main()
