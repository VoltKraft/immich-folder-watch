"""Verify that returning to .NET waits for uploads on a temporarily absent source volume."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading

import upload_new_stop as uploads


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def trial(worker, home, peer):
    media = home / "media"
    media.mkdir()
    profile = home / "profile"
    argv = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_DATA_HOME=str(home / "data"),
               LOCALAPPDATA=str(home / "local"), NO_PROXY="127.0.0.1")

    def call(*args, draft=None, succeeds=True):
        response = subprocess.run([*argv, *args], env=env, input=json.dumps(draft) if draft else "",
                                  text=True, encoding="utf-8", capture_output=True, timeout=40)
        assert uploads.flow["KEY"] not in response.stdout + response.stderr
        assert (response.returncode == 0) == succeeds, (args, response.stderr)
        if not succeeds:
            assert not response.stdout
            return json.loads(response.stderr)["error"]
        return json.loads(response.stdout)

    original = b"photograph added while the original source was monitored"
    name = "arrival.jpg"
    asset = hashlib.sha256(original).hexdigest()
    saved = call("save", draft=dict(call("describe"), apiKey=uploads.flow["KEY"],
                 serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                 sources=[dict(path=str(media), mode="uploadNew", extensions=[".jpg"])],
                 batchIntervalSeconds=1, maxBatchSize=1, maxAttempts=1))
    export = ("export-for-dotnet", "--expect-revision", saved["revision"])
    peer.reject.set()
    with uploads.monitoring(argv, env) as (watch, reports):
        uploads.wait_report(reports, lambda r: r["failed"] == r["pending"] == 0)
        (media / name).write_bytes(original)
        uploads.wait_report(reports, lambda r: r["failed"] > 0)
        assert uploads.stop(watch) == 0
    assert peer.receipts == [(503, original)], peer.receipts
    peer.reject.clear()

    # Keep the original directory alive. Replacing it at the same path provides
    # a different filesystem identity while the approved upload belongs to the old one.
    held = home / "original-source"
    media.rename(held)
    media.mkdir()
    assert not held.samefile(media)
    clean = call("scan")
    assert all(clean[k] == 0 for k in ("uploaded", "downloaded", "pending", "failed"))
    assert clean["lastSuccessfulSync"] is None
    refused = call(*export, succeeds=False)
    assert "pending or failed" in refused and not list(profile.glob("ifw-restored-*"))
    assert peer.receipts == [(503, original)] and (held / name).read_bytes() == original

    media.rmdir()
    held.rename(media)
    receipt = call(*export)["dotnetExport"]
    copy = Path(receipt["directory"])
    assert copy == profile / f"ifw-restored-{int(receipt['sequence']):016x}"
    assert {p.name for p in copy.iterdir()} == {"config.yaml", "sync-state.db"}
    assert sha(copy / "config.yaml") == receipt["configSha256"] == saved["revision"]
    assert sha(copy / "sync-state.db") == receipt["databaseSha256"]
    with closing(sqlite3.connect((copy / "sync-state.db").as_uri() + "?mode=ro", uri=True)) as db:
        (scope, database_name, server_id), = db.execute(
            "SELECT account_scope, relative_path, asset_id FROM sync_entries").fetchall()
        assert (database_name, server_id) == (name, asset)
        assert receipt["lastSuccessfulSync"]
        assert db.execute("SELECT account_scope, last_successful_sync_utc FROM sync_account_status").fetchall() == [
            (scope, receipt["lastSuccessfulSync"])]
    restarted = call("scan")
    assert all(restarted[k] == 0 for k in ("uploaded", "downloaded", "pending", "failed"))
    assert restarted["unchanged"] == 1 and restarted["lastSuccessfulSync"] == receipt["lastSuccessfulSync"]
    assert peer.receipts == [(503, original), (201, original)] and (media / name).read_bytes() == original
    return dict(sourceRevision=worker.with_name("REVISION.txt").read_text().strip(), workerSha256=sha(worker),
                replacementScan=clean, exportRefusal=refused, restoredSequence=receipt["sequence"],
                configSha256=receipt["configSha256"], databaseSha256=receipt["databaseSha256"],
                lastSuccessfulSync=receipt["lastSuccessfulSync"], filename=name, assetId=asset,
                uploadStatuses=[status for status, _ in peer.receipts], restart=restarted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="New result JSON file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new result file.")
    with tempfile.TemporaryDirectory(prefix="ifw-return-") as home, ThreadingHTTPServer(
            ("127.0.0.1", 0), uploads.UploadPeer) as peer:
        peer.receipts = []
        peer.reject = threading.Event()
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            result = trial(args.worker.resolve(strict=True), Path(home).resolve(), peer)
        finally:
            peer.shutdown()
            server.join()
    text = json.dumps(result, indent=2) + "\n"
    with args.output.open("x", encoding="utf-8") as output:
        output.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
