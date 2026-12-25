"""Use the ordinary synthetic peer without a network or desktop session."""
from email.message import Message
from io import BytesIO
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signed_restart import verify_probe, watch_uploads


FIXTURE = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'worker_flow.py'))
MARKER = '01234567-89ab-4cde-affe-0123456789ab'
TYPE = f'multipart/form-data; boundary="{MARKER}"'
BODY = f'--{MARKER}\r\n\r\n--{MARKER}--\r\n'.encode()


class Peer(FIXTURE['Peer']):
    def respond(self, code, data):
        self.server.requests.append((self.command, self.path, code))


def send(peer, body=BODY, *, content_type=TYPE, path='/api/assets', key=FIXTURE['KEY'], extra=()):
    handler = object.__new__(peer.RequestHandlerClass)
    handler.command, handler.path, handler.server = 'POST', path, peer
    handler.headers = Message()
    handler.headers['x-api-key'] = key
    handler.headers['Content-Type'] = content_type
    handler.headers['Content-Length'] = str(len(body))
    for name, value in extra:
        handler.headers[name] = value
    stream = handler.rfile = BytesIO(body)
    handler.do_POST()
    assert handler.rfile is stream and stream.tell() == len(body)


class SignedRestart(unittest.TestCase):
    def setUp(self):
        self.peer = SimpleNamespace(RequestHandlerClass=Peer, requests=[], uploads=[])

    def test_exact_empty_probe_and_unrelated_traffic(self):
        with watch_uploads(self.peer) as posts:
            send(self.peer, b'{}', path='/api/search/metadata', content_type='application/json')
            send(self.peer)
        self.assertIs(self.peer.RequestHandlerClass, Peer)
        self.assertEqual(self.peer.uploads, [])
        self.assertEqual(verify_probe(posts, self.peer.requests),
                         dict(kind='empty-permission-probe', bodyBytes=84, status=400))
        self.assertEqual(posts, [84])

    def test_real_original_reaches_peer_and_fails_restart_check(self):
        body = BODY.replace(b'\r\n\r\n', b'\r\nContent-Disposition: form-data; name="assetData"; '
                           b'filename="A.jpg"\r\n\r\nphoto\r\n')
        with watch_uploads(self.peer) as posts:
            send(self.peer, body)
        self.assertEqual(self.peer.uploads, [b'photo'])
        self.assertEqual(self.peer.requests[-1][-1], 201)
        with self.assertRaises(AssertionError):
            verify_probe(posts, self.peer.requests)

    def test_other_bad_requests_are_not_permission_checks(self):
        for kwargs in (dict(body=b''), dict(body=BODY[:-1]), dict(body=BODY+b'x'),
                       dict(body=BODY.replace(b'0123', b'ffff', 1)), dict(body=BODY.replace(b'\r\n', b'xx')),
                       dict(content_type=TYPE.replace('4cde', '3cde')), dict(content_type=TYPE.replace('"', '')),
                       dict(content_type='application/octet-stream'), dict(extra=[('Content-Type', TYPE)]),
                       dict(extra=[('Content-Length', '84')]), dict(extra=[('Transfer-Encoding', 'chunked')]),
                       dict(extra=[('Content-Encoding', 'gzip')])):
            with self.subTest(fields=list(kwargs)), watch_uploads(self.peer) as posts:
                self.peer.requests.clear()
                send(self.peer, **kwargs)
                self.assertEqual(self.peer.requests[-1][-1], 400)
                with self.assertRaises(AssertionError):
                    verify_probe(posts, self.peer.requests)

    def test_wrong_key_never_passes(self):
        with watch_uploads(self.peer) as posts:
            send(self.peer, key='invalid-test-key')
        self.assertEqual(self.peer.requests[-1][-1], 401)
        with self.assertRaises(AssertionError):
            verify_probe(posts, self.peer.requests)

    def test_missing_duplicate_or_late_asset_request(self):
        with watch_uploads(self.peer) as posts:
            with self.assertRaises(AssertionError):
                verify_probe(posts, self.peer.requests)
            send(self.peer)
            send(self.peer)
        for observed, requests in ((posts, self.peer.requests), (posts[:1], self.peer.requests),
                                   (posts, self.peer.requests[:1]), ([], self.peer.requests[:1])):
            with self.assertRaises(AssertionError):
                verify_probe(observed, requests)

    def test_unrelated_peer_and_cleanup_after_failure(self):
        other = SimpleNamespace(RequestHandlerClass=Peer, requests=[], uploads=[])
        with self.assertRaises(RuntimeError), watch_uploads(self.peer) as posts:
            send(other)
            raise RuntimeError('simulated launch failure')
        self.assertEqual(posts, [])
        self.assertIs(self.peer.RequestHandlerClass, Peer)
        self.assertIs(other.RequestHandlerClass, Peer)


if __name__ == '__main__':
    unittest.main()
