"""Identify the signed .NET upload permission check on one final, private launch."""
from contextlib import contextmanager
from io import BytesIO
import re


CONTENT_TYPE = re.compile(
    r'multipart/form-data; boundary="([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})"'
)


def expected_body(headers):
    """Only the fixed-size empty MultipartFormDataContent from .NET 3.0.4 is eligible."""
    types = headers.get_all('Content-Type', [])
    match = CONTENT_TYPE.fullmatch(types[0]) if len(types) == 1 else None
    if not match or 'Transfer-Encoding' in headers or 'Content-Encoding' in headers:
        return None
    marker = match[1]
    body = f'--{marker}\r\n\r\n--{marker}--\r\n'.encode('ascii')
    return body if headers.get_all('Content-Length', []) == [str(len(body))] else None


@contextmanager
def watch_uploads(peer):
    """Scope observation to this server and preserve its normal authentication and upload handling."""
    posts = []
    previous = peer.RequestHandlerClass

    class SignedRestart(previous):
        def do_POST(self):
            if self.path != '/api/assets':
                return super().do_POST()
            expected = expected_body(self.headers)
            if expected is None:
                posts.append(None)
                return super().do_POST()
            stream = self.rfile
            body = stream.read(len(expected))
            posts.append(len(body) if body == expected else None)
            self.rfile = BytesIO(body)
            try:
                return super().do_POST()
            finally:
                self.rfile = stream

    peer.RequestHandlerClass = SignedRestart
    try:
        yield posts
    finally:
        peer.RequestHandlerClass = previous


def verify_probe(posts, requests):
    responses = [status for method, path, status in requests if (method, path) == ('POST', '/api/assets')]
    if len(posts) != 1 or posts[0] is None or responses != [400]:
        raise AssertionError('Expected exactly one empty signed upload permission check and HTTP 400')
    return dict(kind='empty-permission-probe', bodyBytes=posts[0], status=responses[0])
