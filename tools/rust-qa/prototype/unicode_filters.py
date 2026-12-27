"""Compare watched filename and directory exclusions with a shipping .NET profile on x64."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from worker_flow import KEY, Peer


ALLOWED = {"allowed.jpg", "Trips/abc/allowed-nested.jpg"}
EXCLUDED = {"🦊.jpg", "ab.jpg", "Trips/🦊/inside.jpg", "Trips/ab/also-excluded.jpg"}


def prepare_media(media):
    bodies = {}
    for name in sorted(ALLOWED | EXCLUDED):
        body = hashlib.sha256(name.encode("utf-8")).digest()
        path = media / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        bodies[body] = name
    return bodies


class FilterPeer(Peer):
    def respond(self, code, data):
        if self.path == "/api/assets" and code == 201:
            data = {"id": hashlib.sha256(self.server.uploads[-1]).hexdigest()}
        super().respond(code, data)


def trial(worker, home):
    worker = worker.resolve()
    media = home / "synthetic-media"
    bodies = prepare_media(media)
    identities = {name: (media / name).stat() for name in bodies.values()}
    profile = home / "profile"
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(action, draft=None):
        run = subprocess.run([worker, "--profile", profile, action], cwd=home, env=env,
                             input=json.dumps(draft) if draft is not None else "", text=True,
                             encoding="utf-8", capture_output=True, check=True, timeout=40)
        return json.loads(run.stdout)

    call("describe")
    yaml = profile / "active/config.yaml"
    original = (HERE / "dotnet/filter-profile.yaml").read_bytes()
    yaml.write_bytes(original)
    opened = call("describe")
    source, = opened["sources"]
    assert source["excludeFileNames"] == ["??.jpg"] and source["excludeDirectories"] == ["Trips/??"]
    assert yaml.read_bytes() == original and opened["hasApiKey"]
    with ThreadingHTTPServer(("127.0.0.1", 0), FilterPeer) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        serving = threading.Thread(target=peer.serve_forever)
        serving.start()
        try:
            # Use the ordinary settings editor to point the original YAML at this trial's local peer.
            call("save", dict(opened, apiKey=KEY, serverUrl=f"http://127.0.0.1:{peer.server_port}/api"))
            assert call("describe")["sources"] == [source]
            config = yaml.read_bytes()
            first = call("scan")
            posted = sorted(bodies[body] for body in peer.uploads)
            second = call("scan")
            assert len(peer.uploads) == len(posted) and not second["uploaded"]
        finally:
            peer.shutdown()
            serving.join()
    database = profile / "active/sync-state.db"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        rows = sorted(Path(row[0]).as_posix() for row in db.execute("SELECT relative_path FROM sync_entries"))
    assert rows == posted and len(posted) == first["uploaded"] and not first["failed"]
    assert not second["failed"] and second["unchanged"] == len(posted) and yaml.read_bytes() == config
    assert all((media / name).read_bytes() == body and os.path.samestat((media / name).stat(), identities[name])
               for body, name in bodies.items())
    return {"workerSha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
            "shippingYamlSha256": hashlib.sha256(original).hexdigest(),
            "postedOriginals": posted, "mappedFiles": rows, "unchangedAfterRestart": second["unchanged"],
            "unexpectedPosts": sorted(set(posted) - ALLOWED), "missingPosts": sorted(ALLOWED - set(posted))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect-old-mismatch", action="store_true", help="compare a pre-fix worker")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        report = trial(args.worker, Path(work))
    print(json.dumps(report, indent=2))
    expected = ["Trips/🦊/inside.jpg", "🦊.jpg"] if args.expect_old_mismatch else []
    assert report["unexpectedPosts"] == expected and not report["missingPosts"]


if __name__ == "__main__":
    main()
