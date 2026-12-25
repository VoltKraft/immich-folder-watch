"""One private host-side asset store, retained across both upload attempts."""
import base64
from email import policy
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import socket
import tempfile


def require(test, detail):
    if not test:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def durable(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


class Origin:
    def __init__(self, root):
        self.root = root / "origin"
        self.root.mkdir()
        self.requests = []
        self.posts = []
        self.temp = tempfile.TemporaryDirectory(prefix="ifw-upload-origin-")
        self.path = Path(self.temp.name) / "peer.sock"
        self.listener = socket.socket(socket.AF_UNIX)
        self.listener.bind(str(self.path))
        self.listener.listen(1)
        self.listener.setblocking(False)
        self.connection = None
        self.buffer = b""
        self.accepted = None

    def disconnect(self):
        if self.connection is not None:
            self.connection.close()
        self.connection = None
        self.buffer = b""

    def close(self):
        self.disconnect()
        self.listener.close()
        self.temp.cleanup()

    def poll(self, stage):
        try:
            if self.connection is None:
                self.connection, _ = self.listener.accept()
                self.connection.setblocking(False)
            received = self.connection.recv(65536)
        except BlockingIOError:
            return
        self.buffer += received
        require(len(self.buffer) < 131072, "Oversized synthetic peer frame")
        while b"\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\n", 1)
            reply = self.request(json.loads(line), stage)
            if reply is not None:
                self.connection.sendall(json.dumps(reply).encode() + b"\n")

    def request(self, frame, stage):
        method, path = frame["method"], frame["path"]
        self.requests.append([stage, method, path])
        require(frame["authenticated"] or path == "/api/server/ping", "Missing private API key")
        if method == "GET":
            require(path in ("/api/server/ping", "/api/albums"), (method, path))
            return [200, [] if path == "/api/albums" else {"res": "pong"}]
        require((method, path) == ("POST", "/api/assets"), ("Unexpected mutation", method, path))
        data = base64.b64decode(frame["body"], validate=True)
        require(len(data) == frame["length"], "Incomplete multipart request")
        message = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + frame["type"].encode() + b"\r\n\r\n" + data)
        parts = list(message.iter_parts())
        fields = {p.get_param("name", header="content-disposition"): p for p in parts}
        require(not message.defects and len(fields) == len(parts) and
                {"assetData", "fileCreatedAt", "fileModifiedAt"} <= fields.keys(), "Invalid upload fields")
        original = fields.pop("assetData")
        contents = original.get_payload(decode=True)
        filename = original.get_filename()
        require(filename == "after-import.jpg", ("Unexpected uploaded original", filename))
        meta = {k: v.get_payload(decode=True).decode() for k, v in fields.items()}
        asset = self.root / "after-import-id.original"
        created = not asset.exists()
        record = dict(stage=stage, assetId="after-import-id", status="created" if created else "duplicate",
                      httpStatus=201 if created else 200, originalSha256=digest(contents), filename=filename,
                      fields=meta, length=len(data), multipartSha256=digest(data))
        if created:
            require(stage == "transfer" and not self.posts, "Expected first upload on transfer boot")
            durable(asset, contents)
        else:
            require(stage == "recover" and len(self.posts) == 1 and asset.read_bytes() == contents
                    and self.posts[0]["fields"] == meta, "Expected exactly one byte-identical retry")
        durable(self.root / f"upload-{len(self.posts) + 1}.json", (json.dumps(record) + "\n").encode())
        self.posts.append(record)
        if created:
            # The host now owns the complete original. Withhold the HTTP response through power loss.
            self.accepted = record
            return None
        return [200, {"id": record["assetId"], "status": record["status"]}]
