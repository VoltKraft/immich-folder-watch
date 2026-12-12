"""Check the worker's live connection indicator against the three shipping ping routes."""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading

KEY = "disposable-connectivity-key"
ROUTES = ["/api/server/ping", "/api/server-info/ping", "/api/server-info"]


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.requests.append((self.path, self.headers.get("x-api-key") == KEY))
        if self.server.pending_ping is not None:
            started, release = self.server.pending_ping
            started.set()
            release.wait(timeout=20)
            return
        reachable = self.server.online and self.path == ROUTES[-1]
        self.send_response(200 if reachable else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()


@contextmanager
def watching(args, env, rows):
    with subprocess.Popen([*args, "watch", "--connection-status"], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        def read():
            for line in proc.stdout:
                row = json.loads(line)
                if "serverReachable" in row:
                    rows.put(row)
            rows.put(None)

        reader = threading.Thread(target=read)
        reader.start()
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.stdin.write("stop\n")
                proc.stdin.flush()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise
            reader.join(timeout=5)
            assert not reader.is_alive() and proc.returncode == 0, proc.stderr.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    exe = parser.parse_args().worker.resolve(strict=True)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        root = Path(tmp)
        folder = root / "media"
        folder.mkdir()
        args = [exe, "--profile", root / "profile"]
        draft = json.loads(subprocess.check_output([*args, "describe"], env=env, text=True))
        draft.update(serverUrl=f"http://127.0.0.1:{peer.server_port}/api", apiKey=KEY,
                     allowInsecureHttp=True, batchIntervalSeconds=180,
                     sources=[{"mode": "uploadAll", "path": str(folder), "extensions": [".jpg"]}])
        subprocess.run([*args, "save"], input=json.dumps(draft), text=True,
                       env=env, check=True, capture_output=True, timeout=15)
        peer.requests = []
        peer.online = True
        peer.pending_ping = None
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        rows = queue.Queue()
        try:
            with watching(args, env, rows):
                assert rows.get(timeout=15) == {"serverReachable": True}
                assert peer.requests == [(path, True) for path in ROUTES], peer.requests
                peer.online = False
                assert rows.get(timeout=40) == {"serverReachable": False}
                assert peer.requests == [(path, True) for path in ROUTES] * 2, peer.requests
            completed_routes = len(peer.requests)
            started, release = threading.Event(), threading.Event()
            peer.pending_ping = started, release
            pending_rows = queue.Queue()
            try:
                with watching(args, env, pending_rows):
                    assert started.wait(timeout=10), "the status ping did not start"
                assert pending_rows.get(timeout=1) is None, "published a status for the unanswered ping"
                assert peer.requests[completed_routes:] == [(ROUTES[0], True)], peer.requests
            finally:
                release.set()
        finally:
            peer.shutdown()
            server.join()
        print(json.dumps({"fallback": ROUTES[-1], "statusChanges": [True, False],
                          "routesChecked": completed_routes, "scanIntervalSeconds": 180,
                          "stoppedDuringUnansweredPing": True}))


if __name__ == "__main__":
    main()
