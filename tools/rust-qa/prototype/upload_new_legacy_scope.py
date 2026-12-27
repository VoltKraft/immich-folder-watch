"""Reopen an older queue after its settings were already changed by the previous editor."""
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading


@contextmanager
def receiver(handler):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as peer:
        peer.receipts, peer.reject = [], threading.Event()
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def scenario(previous, worker, mode, expect_stale, watch):
    with tempfile.TemporaryDirectory() as work, receiver(watch.UploadPeer) as first, receiver(watch.UploadPeer) as second:
        root = Path(work)
        profile, media, other = (root / name for name in ("profile", "original-folder", "other-folder"))
        media.mkdir()
        other.mkdir()
        (media / "existing.jpg").write_bytes(b"baseline")
        key = watch.flow["KEY"]
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        env["NO_PROXY"] = "127.0.0.1"
        def argv(exe):
            return [str(exe), "--profile", str(profile)]
        def url(peer):
            return f"http://127.0.0.1:{peer.server_port}/api"
        def settings(exe, action, draft=None):
            result = subprocess.run([*argv(exe), action], input=json.dumps(draft) if draft else "",
                                    env=env, encoding="utf-8", capture_output=True, timeout=25, check=True)
            return json.loads(result.stdout)
        def select(exe, endpoint, path, extensions):
            draft = settings(exe, "describe")
            draft.update(serverUrl=endpoint, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1,
                         maxAttempts=1, sources=[dict(path=str(path), mode="uploadNew", albumName="", extensions=extensions)])
            result = settings(exe, "save", draft)
            assert result["serverUrl"] == endpoint and result["sources"][0]["extensions"] == extensions
        def mappings():
            path = (profile / "active/sync-state.db").as_uri() + "?mode=ro"
            with closing(sqlite3.connect(path, uri=True)) as db:
                return sorted(db.execute("SELECT account_scope,relative_path,asset_id FROM sync_entries"))
        def row(peer, name, body):
            account = hashlib.sha256((url(peer) + "\n" + key).encode()).hexdigest()
            return account, name, hashlib.sha256(body).hexdigest()
        def idle(reports):
            return watch.wait_report(reports, lambda r: not r["pending"] and not r["failed"])
        def monitor(exe):
            return watch.monitoring(argv(exe), env)
        original_order = [".png", ".jpg"]
        assert not settings(previous, "describe")["hasApiKey"]
        configuration = profile / "active/config.yaml"
        initial_configuration = configuration.read_bytes()
        select(previous, url(first), media, original_order)
        first.reject.set()
        stale = b"queued before the old editor moved away"
        queued = media / "queued.jpg"
        with monitor(previous) as (proc, reports):
            assert idle(reports)["unchanged"] == 1
            queued.write_bytes(stale)
            old_id = queued.stat().st_ino
            watch.wait_report(reports, lambda r: r["failed"] and (503, stale) in first.receipts)
            status = watch.stop(proc)
            assert status == 0 or (status == 1 and proc.stderr.read().strip())
        assert first.receipts == [(503, stale)] and not mappings()
        legacy = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in profile.glob("upload-new-*.pending")}
        assert legacy
        wanted = []
        if mode == "account":
            select(previous, url(second), media, original_order)
            fresh = b"added under the second endpoint"
            with monitor(worker) as (proc, reports):
                assert idle(reports)["unchanged"] == 2 and not second.receipts
                (media / "second.jpg").write_bytes(fresh)
                watch.wait_report(reports, lambda r: r["uploaded"] == 1)
                assert watch.stop(proc) == 0
            assert second.receipts == [(201, fresh)]
            wanted.append(row(second, "second.jpg", fresh))
        elif mode == "missing-account":
            # An independently restored configuration can predate account setup.
            # Restore the original generated YAML to the stopped test profile.
            configuration.write_bytes(initial_configuration)
            assert not settings(previous, "describe")["hasApiKey"]
        else:
            assert mode == "source"
            select(previous, url(first), other, original_order)
            select(previous, url(first), media, list(reversed(original_order)))
        # The first edit by the candidate must not revive rows in a dormant account
        # or rows that merely happen to use the proposed destination's filter order.
        select(worker, url(first), media, original_order)
        first.reject.clear()
        current = b"first observed after the confirmed switch"
        with monitor(worker) as (proc, reports):
            idle(reports)
            (media / "current.jpg").write_bytes(current)
            watch.wait_report(reports, lambda r: r["uploaded"] and (201, current) in first.receipts)
            assert watch.stop(proc) == 0
        if expect_stale:
            wanted.append(row(first, "queued.jpg", stale))
        wanted.append(row(first, "current.jpg", current))
        expected_requests = [(503, stale)] + ([(201, stale)] if expect_stale else []) + [(201, current)]
        assert first.receipts == expected_requests and mappings() == sorted(wanted), (mode, first.receipts, mappings(), wanted)
        for _ in range(2):
            with monitor(worker) as (proc, reports):
                assert idle(reports)["uploaded"] == 0 and watch.stop(proc) == 0
            assert mappings() == sorted(wanted) and first.receipts == expected_requests
        assert queued.stat().st_ino == old_id and queued.read_bytes() == stale
        return {"oldJournal": legacy, "queuedFileId": old_id, "staleOriginalUploaded": (201, stale) in first.receipts,
                "serverReceipts": [[status, data.decode()] for status, data in first.receipts],
                "sqliteMappings": mappings(), "quietRestarts": 2}


def trial(previous, worker, expect_stale, watch):
    return {"previousWorkerSha256": hashlib.sha256(previous.read_bytes()).hexdigest(),
            "workerSha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
            **{name: scenario(previous, worker, name, expect_stale, watch)
               for name in ("account", "missing-account", "source")}}
