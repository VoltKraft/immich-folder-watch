"""Compare delivery past an unavailable original with the signed .NET 3.0.4 worker."""
import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
fixture = runpy.run_path(str(HERE / "download_retry.py"))
ordered = fixture["ordered"]
compile_oracle = runpy.run_path(str(HERE / "overlapping_uploads.py"))["compile_oracle"]


class ShippingPeer(ordered["OrderedPeer"]):
    def do_GET(self):
        if (self.path == "/api/assets/offline/original" and
                self.headers.get("x-api-key") == ordered["KEY"] and not self.server.restored.is_set()):
            self.server.events.append(("original", "offline"))
            return self.reply(404, {})
        return super().do_GET()


def wait_for_rows(peer, child, home, database, keys):
    expected = sorted((key, peer.assets[key]["name"]) for key in keys)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        assert child.poll() is None, child.stderr.read()
        if database.exists():
            with closing(sqlite3.connect(database)) as conn:
                exists, = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='sync_entries'").fetchone()
                if exists:
                    rows = conn.execute("SELECT asset_id, relative_path FROM sync_entries ORDER BY asset_id").fetchall()
                    if rows == expected:
                        for key, name in rows:
                            record = peer.assets[key]
                            assert (home / record["album"] / name).read_bytes() == record["bytes"]
                        return rows
        time.sleep(0.05)
    raise AssertionError(f"Shipping mappings did not reach {expected}; observed peer events: {peer.events}")


def trial(args, home, peer):
    command, assemblies = compile_oracle(args.sdk.resolve(), args.signed_package.resolve(), home / "shipping")
    session = ordered["Session"](args.worker.resolve(strict=True), home, peer, [home / "one", home / "two"], batch=1)
    peer.restored = threading.Event()
    peer.assets = {"offline": ordered["asset"]("one", "offline.jpg", 2018), **fixture["FRESH"]}
    database = home / "shipping.db"
    env = dict(session.env, HOME=str(home), XDG_CONFIG_HOME=str(home / "conf"), XDG_DATA_HOME=str(home / "data"))
    with subprocess.Popen([*command, home / "profile/active/config.yaml", database], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            while_missing = wait_for_rows(peer, child, home, database, fixture["FRESH"])
            assert not (home / "one/offline.jpg").exists()
            first = [identifier for kind, identifier in peer.events if kind == "original"][:4]
            assert first == ["offline", "earlier", "middle", "later"], first
            peer.restored.set()
            recovered = wait_for_rows(peer, child, home, database, peer.assets)
            _, errors = child.communicate("stop\n", timeout=15)
            assert child.returncode == 0, errors
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    return {"signedAssemblies": assemblies, "firstOriginalRequests": first,
            "mappingsWhileUnavailable": while_missing, "mappingsAfterRecovery": recovered}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path, help="packaged Rust worker to save the private shared YAML")
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--signed-package", type=Path, required=True)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), ShippingPeer) as peer, tempfile.TemporaryDirectory() as temporary:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args, Path(temporary), peer), indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
