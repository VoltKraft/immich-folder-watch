"""Change a disposable configuration during the ordinary worker's checked Apply."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import threading

worker_flow = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))
KEY, Peer = worker_flow["KEY"], worker_flow["Peer"]


class DelayedPeer(Peer):
    def do_GET(self):
        if self.path == "/api/server/ping" and self.server.hold:
            self.server.entered.set()
            if not self.server.resume.wait(timeout=15):
                return self.respond(503, {})
        return super().do_GET()


def trial(worker, root, peer):
    profile, media = root / "profile", root / "media"
    media.mkdir()
    command = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def action(verb, data=None, ok=True):
        result = subprocess.run([*command, verb], text=True, capture_output=True, timeout=30, env=env,
                                input=json.dumps(data) if data is not None else "")
        assert (result.returncode == 0) == ok, (verb, result.stderr)
        return json.loads(result.stdout if ok else result.stderr)

    draft = dict(action("describe"), apiKey=KEY, allowInsecureHttp=True, serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                 sources=[{"mode": "uploadAll", "path": str(media), "extensions": [".png"]}])
    saved = action("save", draft)
    active = profile / "active"
    config = active / "config.yaml"
    original = config.read_bytes()
    for overlap in (profile, active, root):
        edit = dict(saved, sources=[{"mode": "uploadAll", "path": str(overlap), "extensions": [".yaml"]}])
        assert "separate" in action("save", edit, ok=False)["error"]
        assert config.read_bytes() == original
    # The worker has already read and retained its original when the HTTP check arrives.
    for kind in ("file", "directory"):
        peer.hold = True
        peer.entered.clear()
        peer.resume.clear()
        process = subprocess.Popen([*command, "apply"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, env=env)
        try:
            process.stdin.write(json.dumps(dict(saved, maxBatchSize=12)))
            process.stdin.close()
            assert peer.entered.wait(timeout=15)
            if kind == "file":
                protected = active / "original-test-copy"
                config.rename(protected)
                config.write_bytes(original + b"\n# Independently edited while checking.\n")
                foreign = config.read_bytes()
            else:
                protected = profile / "original-directory"
                try:
                    active.rename(protected)
                except PermissionError:
                    if os.name != "nt":
                        raise
                    peer.resume.set()
                    assert process.wait(timeout=20) == 0
                    return {"foreignFilePreserved": True, "profileRenameExcluded": True, "overlapRefused": True}
                active.mkdir(mode=0o700)
                foreign = b"# External replacement directory.\n"
                config.write_bytes(foreign)
            peer.resume.set()
            assert process.wait(timeout=20) != 0
            assert config.read_bytes() == foreign
            if kind == "file":
                assert protected.read_bytes() == original
                config.unlink()
                protected.rename(config)
            else:
                assert (protected / "config.yaml").read_bytes() == original
        finally:
            peer.resume.set()
            if process.poll() is None:
                process.kill()
                process.wait()
    return {"foreignFilePreserved": True, "foreignDirectoryPreserved": True, "overlapRefused": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), DelayedPeer) as server, tempfile.TemporaryDirectory() as tmp:
        server.entered, server.resume, server.hold = threading.Event(), threading.Event(), False
        server.uploads, server.rejected_key_requests = [], 0
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(), Path(tmp), server)))
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
