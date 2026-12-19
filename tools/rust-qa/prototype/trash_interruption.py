"""Lose the worker after a local unlink while the soft-trash response is withheld."""

import argparse
from contextlib import ExitStack, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import runpy
import socket
import subprocess
import sys
import tempfile
import threading
import time

DELETE = {"ids": ["local-id"], "force": False}
HELPERS = ("checkpoint.py", "sync_flow.py", "upload_new_stop.py", "worker_flow.py")


def held_peer(flow):
    class Peer(flow["Peer"]):
        def parse_request(self):
            accepted = super().parse_request()
            if accepted and self.command != "GET":
                self.server.calls.append((self.command, self.path))
            return accepted

        def do_DELETE(self):
            p = self.server
            self.close_connection = True
            body = json.loads(self.body())
            p.deletions.append(body)
            if (self.path != "/api/assets" or self.headers.get("x-api-key") != flow["KEY"]
                    or p.deletions != [DELETE] or body.get("force") is not False):
                return self.reply(400, {})
            p.assets["local-id"]["trashed"] = p.trashed
            p.received_at = time.monotonic_ns()
            p.received.set()
            # Send neither status nor body. The parent must reap the watcher first.
            if not p.release.wait(30):
                p.timed_out = True
            p.finished.set()

    return Peer


@contextmanager
def server(flow, trashed):
    with ThreadingHTTPServer(("127.0.0.1", 0), held_peer(flow)) as peer:
        peer.trashed, peer.timed_out, peer.broken = trashed, False, False
        peer.received, peer.release, peer.finished = (threading.Event() for _ in range(3))
        peer.deletions, peer.calls, peer.details, peer.uploads, peer.originals = [], [], [], [], []
        peer.albums = {flow["COLLECTION"]: "Summer"}
        peer.assets = {"remote-id": dict(name="remote.jpg", bytes=flow["EXISTING"],
                                         album=flow["COLLECTION"], trashed=False)}
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.release.set()
            peer.shutdown()
            thread.join()


def check_peer(peer, flow, restored):
    assert not peer.timed_out and peer.finished.is_set()
    assert peer.deletions == [DELETE] and peer.deletions[0]["force"] is False
    changes = [pair for pair in peer.calls if pair != ("POST", "/api/search/metadata")]
    assert changes == [("POST", "/api/assets"), ("PUT", "/api/albums/" + flow["COLLECTION"] + "/assets"),
                       ("DELETE", "/api/assets")], changes
    assert peer.uploads == [flow["NEW"]]
    expected = ["remote-id", "local-id"] + (["local-id"] if restored else [])
    assert peer.originals == expected, peer.originals
    assert peer.albums == {flow["COLLECTION"]: "Summer"}
    assert peer.assets == {
        "local-id": dict(name="local.jpg", bytes=flow["NEW"], album=flow["COLLECTION"], trashed=peer.trashed),
        "remote-id": dict(name="remote.jpg", bytes=flow["EXISTING"], album=flow["COLLECTION"], trashed=False),
    }


def check_mark(old, marked, ticks):
    assert {k for k in old if old[k] != marked[k]} == {
        "status", "last_synchronized_at_utc", "tombstone_expires_at_utc"}
    start = ticks(marked["last_synchronized_at_utc"])
    expiry = ticks(marked["tombstone_expires_at_utc"])
    assert marked["status"] == 1 and start > ticks(old["last_synchronized_at_utc"])
    assert expiry - start == 120 * 10_000_000
    return (expiry - 621355968000000000) * 100


def counts(report, uploads=0, downloads=0):
    keys = ("uploaded", "downloaded", "failed", "pending")
    actual = {key: report[key] for key in keys}
    assert tuple(actual.values()) == (uploads, downloads, 0, 0), actual
    return actual


def prepare(worker, home, peer, check, watch, early_restart):
    flow, ticks = check["FLOW"], check["utc_ticks"]
    profile, media = home / "profile", home / "media"
    media.mkdir(parents=True)
    local, remote = media / "local.jpg", media / "remote.jpg"
    live = profile / "active/sync-state.db"
    argv = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "WINDIR", "PATH", "LANG")}
    env.update(HOME=str(home), USERPROFILE=str(home), NO_PROXY="127.0.0.1", TMPDIR=str(home),
               TEMP=str(home), TMP=str(home), APPDATA=str(home), LOCALAPPDATA=str(home))

    def call(command, draft=None):
        result = subprocess.run([*argv, command], input=json.dumps(draft) if draft else "",
                                env=env, encoding="utf-8", capture_output=True, timeout=45)
        assert flow["KEY"] not in result.stdout + result.stderr
        assert result.returncode == 0, (command, result.returncode, result.stderr)
        return json.loads(result.stdout)

    api = f"http://127.0.0.1:{peer.server_port}/api"
    scope = hashlib.sha256((api + "\n" + flow["KEY"]).encode()).hexdigest()

    def state():
        data = check["database"](live)
        assert not data["owned_albums"] and not data["sync_timestamp_repairs"]
        account, = data["sync_account_status"]
        assert account["account_scope"] == scope
        rows = {r["asset_id"]: r for r in data["sync_entries"]}
        assert len(rows) == len(data["sync_entries"]) and "remote-id" in rows
        assert set(rows) <= {"remote-id", "local-id"}
        for row in rows.values():
            assert row["account_scope"] == scope and row["source_path"] == str(media) and row["album_name"] == "Summer"
        return rows, account["last_successful_sync_utc"]

    source = dict(path=str(media), mode="sync", albumName="Summer", extensions=[".jpg"])
    call("save", dict(call("describe"), serverUrl=api, allowInsecureHttp=True, apiKey=flow["KEY"],
                      batchIntervalSeconds=1, fileReadyTimeoutSeconds=3, sources=[source]))
    local.write_bytes(flow["NEW"])
    initial = call("scan")
    evidence = dict(trashed=peer.trashed, initial=counts(initial, 1, 1))
    before, clock = state()
    old, control = before["local-id"], before["remote-id"]
    assert clock == initial["lastSuccessfulSync"]
    fields = ("relative_path", "direction", "status", "file_size", "tombstone_expires_at_utc")
    assert tuple(old[k] for k in fields) == ("local.jpg", 0, 0, len(flow["NEW"]), None)
    assert tuple(control[k] for k in fields) == ("remote.jpg", 1, 0, len(flow["EXISTING"]), None)
    identity = remote.stat()
    assert remote.read_bytes() == flow["EXISTING"] and local.read_bytes() == flow["NEW"]
    assert peer.originals == ["remote-id"] and not peer.deletions
    with watch["monitoring"](argv, env) as (proc, reports):
        ready = watch["wait_report"](reports, lambda item: not item["pending"], timeout=45)
        evidence["watch"] = counts(ready)
        local.unlink()
        assert peer.received.wait(45), "Expected DELETE was not observed"
        assert proc.poll() is None and not peer.finished.is_set()
        proc.kill()
        evidence["exit"] = proc.wait(timeout=10)
        assert evidence["exit"] == (1 if os.name == "nt" else -9)
        evidence["receivedToExitNs"] = time.monotonic_ns() - peer.received_at
        assert not peer.finished.is_set()
        peer.release.set()
        assert peer.finished.wait(5)
        assert flow["KEY"] not in proc.stderr.read()

    def inspect(restored):
        check_peer(peer, flow, restored)
        rows, current = state()
        assert rows["remote-id"] == control and os.path.samestat(identity, remote.stat())
        assert remote.read_bytes() == flow["EXISTING"]
        expected = {"local.jpg", "remote.jpg"} if restored else {"remote.jpg"}
        entries = {p.name: p for p in media.iterdir()}
        assert expected <= entries.keys(), sorted(entries)
        for name, path in entries.items():
            assert not path.is_symlink()
            if name in expected:
                assert path.is_file()
            else:
                assert re.fullmatch(r"\.ifw-internal-[0-9a-f]{32}", name), name
                assert path.is_dir() and not any(path.iterdir()), name
        if restored:
            assert local.read_bytes() == flow["NEW"]
            row = rows["local-id"]
            assert tuple(row[k] for k in fields) == ("local.jpg", 1, 0, len(flow["NEW"]), None)
            assert current == row["last_synchronized_at_utc"] > marked["tombstone_expires_at_utc"]
        else:
            assert current == clock
        return rows.get("local-id"), current

    marked, _ = inspect(False)
    expiry = check_mark(old, marked, ticks)
    evidence.update(before=old, control=control, marked=marked, clock=clock)
    assert not any(b"IFW-LOCAL-DELETE" in p.read_bytes() for p in profile.rglob("album-removals-*.pending"))

    def restart(restored, downloads=0):
        queries = peer.calls.count(("POST", "/api/search/metadata"))
        report = counts(call("scan"), downloads=downloads)
        assert peer.calls.count(("POST", "/api/search/metadata")) > queries
        row, current = inspect(restored)
        return dict(report=report, mapping=row, clock=current, nsFromExpiry=time.time_ns() - expiry)

    print(f"trashed={peer.trashed} early={early_restart} watcher stopped with DELETE pending.", file=sys.stderr, flush=True)
    evidence["earlyRestart"] = early_restart
    if early_restart:
        early = restart(False)
        assert early["nsFromExpiry"] < 0 and early["mapping"] == marked
        evidence["beforeExpiry"] = early

    def finish():
        delay = (expiry - time.time_ns()) / 1e9 + 1
        assert delay <= 123
        time.sleep(max(0, delay))
        assert time.time_ns() > expiry
        restored = not peer.trashed
        print(f"trashed={peer.trashed} checking expired mark and repeat.", file=sys.stderr, flush=True)
        late = restart(restored, int(restored))
        if not restored:
            assert late["mapping"] is None
        file = local.stat() if restored else None
        repeat = restart(restored)
        assert late["mapping"] == repeat["mapping"] and late["clock"] == repeat["clock"]
        assert not restored or os.path.samestat(file, local.stat())
        return dict(evidence, afterExpiry=late, repeat=repeat, deletions=peer.deletions, originals=peer.originals,
                    originalSha256={key: hashlib.sha256(row["bytes"]).hexdigest() for key, row in peer.assets.items()})

    return finish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--worker-sha256", required=True)
    parser.add_argument("--qa", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Keep assertions enabled.")
    if sys.platform.startswith("linux") and {name for _, name in socket.if_nameindex()} != {"lo"}:
        parser.error("Use a private loopback-only namespace.")
    check = runpy.run_path(str(args.qa / "checkpoint.py"))
    watch = runpy.run_path(str(args.qa / "upload_new_stop.py"))
    worker = args.worker.resolve(strict=True)
    assert check["sha"](worker) == args.worker_sha256
    result = dict(workerSha256=args.worker_sha256, observerSha256=check["sha"](Path(__file__)),
                  helpers={name: check["sha"](args.qa / name) for name in HELPERS})
    # Keep one peer per account. The four real expiry intervals overlap.
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        pending = []
        for early_restart in (True, False):
            for trashed in (False, True):
                peer = stack.enter_context(server(check["FLOW"], trashed))
                home = Path(tmp).resolve() / str(len(pending))
                pending.append(prepare(worker, home, peer, check, watch, early_restart))
        result["cases"] = [finish() for finish in pending]
    assert check["sha"](worker) == args.worker_sha256
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
