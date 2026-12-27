"""Forward the ordinary worker's loopback HTTP requests to its host-side test origin."""
import base64
import json
import threading

from worker_flow import KEY, Peer


class Relay(Peer):
    lock = threading.Lock()

    def request(self):
        length = int(self.headers.get("Content-Length", 0))
        if not 0 <= length < 65536:
            return self.respond(413, {})
        data = self.rfile.read(length)
        frame = dict(method=self.command, path=self.path, length=length, type=self.headers.get("Content-Type"),
                     authenticated=self.headers.get("x-api-key") == KEY, body=base64.b64encode(data).decode())
        with self.lock:
            self.server.origin.write(json.dumps(frame).encode() + b"\n")
            status, response = json.loads(self.server.origin.readline(8192))
        if self.command == "POST" and self.path == "/api/assets":
            self.server.uploads.append(response)
        self.respond(status, response)

    do_GET = do_POST = do_DELETE = do_PUT = do_PATCH = request
