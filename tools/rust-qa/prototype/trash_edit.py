"""Verify local edits survive remote trash, including writes through an open editor."""
import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
import threading

album = runpy.run_path(str(Path(__file__).with_name("album_unassign.py")))
flow = album["helpers"]["flow"]
ORIGINAL = flow["EXISTING"]
EDIT = b"x" * len(ORIGINAL)


class Peer(flow["Peer"]):
    def do_GET(self):
        if self.path == "/api/assets/remote-id/original" and self.server.edit:
            self.server.edit()
            self.server.edit = None
        super().do_GET()


def trial(worker, home, peer, title, nested, *, expect_refusal=False):
    media = home / "media"
    media.mkdir(parents=True)
    file = (media / "Summer" if nested else media) / "remote.jpg"
    peer.albums = {flow["COLLECTION"]: "Summer"}
    peer.assets = {"remote-id": dict(name=file.name, bytes=ORIGINAL, trashed=False,
                                     album=flow["COLLECTION"] if title or nested else None)}
    peer.uploads, peer.trash, peer.originals, peer.details = [], [], [], []
    peer.edit, peer.broken = None, False
    profile = home / "profile"
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(NO_PROXY="127.0.0.1", HOME=str(home), XDG_CONFIG_HOME=str(home / "config"))

    def call(action, payload=None, failure=False):
        result = subprocess.run([worker, "--profile", profile, action], env=env, text=True,
                                input=json.dumps(payload) if payload else None, capture_output=True, timeout=30)
        assert result.returncode == int(failure), (action, result.returncode, result.stderr)
        return json.loads(result.stdout)

    def state():
        with closing(sqlite3.connect(profile / "active/sync-state.db")) as db:
            return db.execute("SELECT asset_id, status FROM sync_entries").fetchall()

    draft = dict(call("describe"), serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                 apiKey=flow["KEY"], allowInsecureHttp=True, batchIntervalSeconds=1,
                 sources=[album["source"](media, "sync", title)])
    call("save", draft)
    assert call("scan")["downloaded"] == 1 and file.read_bytes() == ORIGINAL
    with closing(sqlite3.connect(profile / "active/sync-state.db")) as db:
        before, = db.execute("SELECT last_synchronized_at_utc FROM sync_entries").fetchone()
    first = file.stat()
    peer.assets["remote-id"]["trashed"] = True

    def replace_bytes(content):
        file.write_bytes(content)
        os.utime(file, ns=(first.st_atime_ns, first.st_mtime_ns))

    peer.edit = lambda: replace_bytes(EDIT)
    assert call("scan", failure=True)["failed"] and peer.edit is None
    assert file.read_bytes() == EDIT and state() == [("remote-id", 0)]
    replace_bytes(ORIGINAL)
    # A writer can outlive the last possible digest or metadata check. The
    # original handle must still have a recoverable name after the worker exits.
    with album["open_shared_writer"](file) as writer:
        assert call("scan")["failed"] == 0
        assert not file.exists() and state() == [("remote-id", 1)]
        writer.write(EDIT)
        writer.flush()
        os.fsync(writer.fileno())
    recovered, = (file.parent / album["RECOVERY"]).glob("*/remote.jpg")
    assert os.path.samestat(first, recovered.stat()) and recovered.read_bytes() == EDIT
    assert call("scan")["failed"] == 0 and not file.exists()
    assert recovered.read_bytes() == EDIT and not peer.uploads and not peer.trash
    assert state() == [("remote-id", 1)]
    # Reopen the exact pre-move mapping, as after a rollback. A restored
    # server original must not be mistaken for an intentional local deletion.
    with closing(sqlite3.connect(profile / "active/sync-state.db")) as db, db:
        db.execute("""UPDATE sync_entries SET status=0, tombstone_expires_at_utc=NULL,
                      last_synchronized_at_utc=? WHERE asset_id='remote-id'""", (before,))
    peer.assets["remote-id"]["trashed"] = False
    if expect_refusal:
        # Without a generation witness the missing original cannot authorize
        # a tombstone. A second restart must still preserve both sides.
        for _ in range(2):
            report = call("scan", failure=True)
            assert report["failed"] == 1 and not report["pending"]
            assert not report["downloaded"] and not report["uploaded"]
            error, = report["errors"]
            assert error.startswith(str(file) + ": ") and error.endswith("(os error 2)"), error
            assert state() == [("remote-id", 0)] and not peer.trash and not peer.uploads
            assert not peer.assets["remote-id"]["trashed"] and peer.assets["remote-id"]["bytes"] == ORIGINAL
            assert not file.exists() and os.path.samestat(first, recovered.stat()) and recovered.read_bytes() == EDIT
        return dict(lateEditRetained=True, sameTimeEditRefused=True, rollbackReconciled=False,
                    rollbackRefused=True, restarts=2, repeatedTransfers=0)
    assert call("scan")["failed"] == 0
    assert state() == [("remote-id", 1)] and not peer.trash and not peer.uploads
    assert recovered.read_bytes() == EDIT and not file.exists()
    return dict(lateEditRetained=True, sameTimeEditRefused=True, rollbackReconciled=True, repeatedTransfers=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect-rollback-refusal", action="store_true",
                        help="Linux OverlayFS only. Require safe refusal after restoring the old mapping.")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as tmp:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps({mode: trial(args.worker.resolve(), Path(tmp) / mode, peer, title, nested,
                                          expect_refusal=args.expect_rollback_refusal)
                              for mode, title, nested in (("named", "Summer", False), ("root", "", False),
                                                          ("subfolder", "", True))}, indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
