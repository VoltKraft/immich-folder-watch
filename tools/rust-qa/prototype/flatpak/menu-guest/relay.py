"""One fixed loopback endpoint for the menu trial. Never accept a destination from the guest."""
import base64
import contextlib
import email
from email import policy
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
import os
import re
import select
import socket
import time
import uuid
import threading
from urllib.parse import urlsplit


LIMIT = 1024 * 1024
FRAME = 2 * LIMIT
HEADERS = ("Content-Type", "x-api-key", "Authorization", "Range")
ROUTES = {
    "POST": r"/api/(?:auth/(?:admin-sign-up|login)|api-keys|assets|search/metadata)",
    "GET": r"/api/(?:server/(?:ping|version|features|config)|server-info(?:/ping)?|users/me|api-keys/me|albums|assets/[0-9a-fA-F-]{36}(?:/original)?)",
}


# rust/crates/ifw-immich/src/access/request.rs. No caller-supplied IDs,
# alternative JSON or valid album names belong in these permission checks.
INVALID_IDS = b'{"ids":["not-a-valid-id"]}'
INVALID_ALBUM = b'{"albumId":"not-a-valid-id","ids":["not-a-valid-id"]}'
PROBES = {
    ("POST", "/api/albums"): b"{}",
    ("GET", "/api/assets/not-a-valid-id/original"): b"",
    ("DELETE", "/api/assets"): b'{"ids":["not-a-valid-id"],"force":false}',
    ("DELETE", "/api/albums/not-a-valid-id"): b"",
    ("PATCH", "/api/albums/not-a-valid-id"): b'{"albumName":"probe"}',
    **{(verb, "/api/albums/not-a-valid-id/assets"): INVALID_IDS for verb in ("PUT", "POST", "DELETE")},
    **{(verb, "/api/albums/assets"): INVALID_ALBUM for verb in ("PUT", "POST")},
}


def check(method, path, headers, body):
    if (method, path) in PROBES:
        content_type = "application/json; charset=utf-8" if body else None
        if body != PROBES[method, path] or headers.get("Content-Type") != content_type:
            raise ValueError("Unexpected permission request")
    elif method not in ROUTES or not re.fullmatch(ROUTES[method], path):
        raise ValueError("Unexpected menu trial route")
    if (not set(headers) <= set(HEADERS) or len(body) > LIMIT
            or any(not isinstance(value, str) or len(value) > 1024 or not value.isprintable()
                   for value in headers.values())):
        raise ValueError("Unexpected menu trial request")
    if request_stage(method, path, headers, body) == "upload":
        photo_bytes(headers, body)


def send(stream, *fields):
    data = json.dumps(fields).encode() + b"\n"
    if len(data) > FRAME:
        raise ValueError("Oversized serial message")
    stream.write(data)
    stream.flush()


def receive(stream):
    data = stream.readline(FRAME)
    if not data:
        raise EOFError
    if not data.endswith(b"\n"):
        raise ValueError("Incomplete serial message")
    return json.loads(data)


def observations():
    return dict(uploads=0, originals=0, upload=None, readbacks=[])


def request_stage(method, path, headers, body):
    if (method, path) in PROBES:
        return "invalid-id" if method != "POST" or path != "/api/albums" else "empty-album"
    if (method, path) == ("POST", "/api/assets"):
        # Exact empty form emitted by ifw-http/access_http.rs. No part,
        # filename or request with a mismatched boundary qualifies.
        match = re.fullmatch(r'multipart/form-data; boundary="([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-'
                             r'[89ab][0-9a-f]{3}-[0-9a-f]{12})"', headers.get("Content-Type", ""))
        if match:
            boundary = b"--" + match[1].encode("ascii")
            if body == boundary + b"\r\n\r\n" + boundary + b"--\r\n":
                return "permission"
        return "upload"
    if method == "GET" and path.endswith("/original"):
        return "original"
    return "setup"


def photo_bytes(headers, body):
    content_type = headers.get("Content-Type", "").encode("ascii")
    form = email.message_from_bytes(b"Content-Type: " + content_type + b"\r\n\r\n" + body, policy=policy.default)
    parts = [part for part in form.iter_parts() if part.get_param("name", header="content-disposition") == "assetData"]
    if (form.get_content_type() != "multipart/form-data" or form.defects or len(parts) != 1
            or parts[0].get_filename() != "menu.png" or parts[0].get_content_disposition() != "form-data"
            or parts[0].get("Content-Transfer-Encoding") is not None):
        raise ValueError("Expected one synthetic menu.png")
    payload = parts[0].get_payload(decode=True)
    if not payload:
        raise ValueError("Expected a non-empty original")
    return payload


def observe(counts, method, path, headers, body, status, result):
    stage = request_stage(method, path, headers, body)
    if stage in ("invalid-id", "empty-album"):
        if status not in (400, 404, 422):
            raise ValueError("Expected an invalid request to be refused")
        return
    if stage == "permission":
        if status != 400:
            raise ValueError("Unexpected empty permission response")
        return
    if stage == "upload":
        if status != 201 or counts["uploads"] or counts["originals"]:
            raise ValueError("Expected one successful upload")
        payload = photo_bytes(headers, body)
        reply = json.loads(result)
        asset = uuid.UUID(reply["id"])
        if not asset.int or str(asset) != reply["id"] or reply["status"] != "created":
            raise ValueError("Unexpected upload receipt")
        counts["uploads"] += 1
        counts["upload"] = dict(id=str(asset), sha256=hashlib.sha256(payload).hexdigest(),
                                bytes=len(payload), status=status)
    if stage == "original":
        original = dict(id=path.split("/")[-2], sha256=hashlib.sha256(result).hexdigest(),
                        bytes=len(result), status=status)
        if (counts["originals"] >= 2 or not counts["upload"]
                or original != dict(counts["upload"], status=200)):
            raise ValueError("Unexpected original download")
        counts["originals"] += 1
        counts["readbacks"].append(original)


def disconnect(link):
    with contextlib.suppress(OSError):
        link.shutdown(socket.SHUT_RDWR)
    link.close()


def forward(link, peer, counts, trace=None):
    stage, status = "origin", None

    def record():
        if trace is not None:
            trace.append(dict(stage=stage, status=status))
            del trace[:-64]

    try:
        origin = urlsplit(peer.url)
        address = ipaddress.IPv4Address(origin.hostname)
        if not address.is_private or address.is_loopback or origin.port != 2283 or origin.path != "/api":
            raise ValueError("Expected the internal disposable Immich instance")
        with link.makefile("rwb") as stream:
            while True:
                stage, status = "receive", None
                try:
                    method, path, headers, data = receive(stream)
                except EOFError:
                    return
                stage = "request"
                body = base64.b64decode(data, validate=True)
                check(method, path, headers, body)
                kind = request_stage(method, path, headers, body)
                stage = kind + "-connect"
                with contextlib.closing(http.client.HTTPConnection(str(address), 2283, timeout=15)) as upstream:
                    upstream.request(method, path, body, headers)
                    stage = kind + "-response"
                    reply = upstream.getresponse()
                    status = reply.status
                    stage = kind + "-read"
                    result = reply.read(LIMIT+1)
                    if len(result) > LIMIT or 300 <= reply.status < 400:
                        raise ValueError("Unexpected menu trial response")
                    stage = kind + "-observe"
                    observe(counts, method, path, headers, body, status, result)
                    stage = kind + "-send"
                    send(stream, status, reply.getheader("Content-Type"), base64.b64encode(result).decode())
                    stage = kind
                    record()
    except Exception:
        record()
        raise RuntimeError("Immich relay aborted") from None
    finally:
        disconnect(link)


def exchange(port, fields, timeout=30):
    """Bound a complete request and reply, including a stalled virtio port."""
    fd = port.fileno()
    deadline = time.monotonic() + timeout

    def wait(reading):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd] if reading else [], [] if reading else [fd],
                                               [], remaining)[0 if reading else 1]:
            raise TimeoutError("Fixture channel timed out")

    request = memoryview(json.dumps(fields).encode()+b"\n")
    if len(request) > FRAME:
        raise ValueError("Oversized serial message")
    while request:
        wait(False)
        try:
            sent = os.write(fd, request)
        except BlockingIOError:
            continue
        if not sent:
            raise EOFError
        request = request[sent:]
    response = bytearray()
    while len(response) < FRAME:
        wait(True)
        try:
            chunk = os.read(fd, min(65536, FRAME-len(response)))
        except BlockingIOError:
            continue
        if not chunk:
            raise EOFError
        response.extend(chunk)
        if response.endswith(b"\n"):
            return json.loads(response)
    raise ValueError("Incomplete serial response")


class Local(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def request_origin(self):
        size = self.headers.get("Content-Length", "0")
        if (not re.fullmatch("[0-9]{1,7}", size) or int(size) > LIMIT or "Transfer-Encoding" in self.headers
                or any(len(self.headers.get_all(k, [])) > 1 for k in ("Content-Length", *HEADERS))):
            return self.send_error(413)
        body = self.rfile.read(int(size))
        if len(body) != int(size):
            return self.send_error(400)
        headers = {k: self.headers[k] for k in HEADERS if k in self.headers}
        if self.server.channel.closed:
            return self.send_error(502, "Fixture channel closed")
        stage = "request"
        try:
            check(self.command, self.path, headers, body)
            stage = "exchange"
            fields = (self.command, self.path, headers, base64.b64encode(body).decode())
            status, content_type, payload = exchange(self.server.channel, fields)
            result = base64.b64decode(payload, validate=True)
        except Exception:
            print(f"Menu relay {stage} 502", flush=True)
            self.server.channel.close()
            return self.send_error(502, "Fixture channel closed")
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(result)))
        self.end_headers()
        self.wfile.write(result)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = request_origin


@contextlib.contextmanager
def serve():
    with open("/dev/virtio-ports/org.ifw.menu", "r+b", buffering=0) as port, \
            HTTPServer(("127.0.0.1", 2283), Local) as server:
        os.set_blocking(port.fileno(), False)
        server.channel = port
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join(timeout=2)
