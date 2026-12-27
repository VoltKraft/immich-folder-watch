"""Restore a packaged worker's pre-transfer and post-transfer checkpoints to isolated copies."""
import argparse
from contextlib import closing
from datetime import datetime
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import runpy
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time


FLOW = runpy.run_path(str(Path(__file__).with_name("sync_flow.py")))
FIELDS = {
    "AccountScope": "account_scope", "SourcePath": "source_path", "RelativePath": "relative_path",
    "AssetId": "asset_id", "AlbumName": "album_name", "FileSize": "file_size",
    "LastWriteTimeUtc": "last_write_time_utc", "Direction": "direction", "Status": "status",
    "LastSynchronizedAtUtc": "last_synchronized_at_utc", "TombstoneExpiresAtUtc": "tombstone_expires_at_utc",
}
TABLES = ("sync_entries", "sync_account_status", "sync_timestamp_repairs", "owned_albums")


def sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def database(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        db.row_factory = sqlite3.Row
        return {name: [dict(row) for row in db.execute(f"SELECT rowid, * FROM {name} ORDER BY rowid")]
                for name in TABLES}


def members(directory):
    return {child.name: sha(child) for child in directory.iterdir() if child.is_file()}


def utc_ticks(stamp):
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{7}\+00:00", stamp), stamp
    seconds = datetime.fromisoformat(stamp[:19]) - datetime(1, 1, 1)
    return (seconds.days * 86400 + seconds.seconds) * 10_000_000 + int(stamp[20:27])


def watch_checkpoint(worker, profile, env, try_restore):
    with subprocess.Popen([worker, "--profile", profile, "watch", "--checkpoint"], env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8") as proc:
        lines = queue.Queue()
        def read():
            for line in proc.stdout:
                lines.put(line)
            lines.put(None)
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            deadline = time.monotonic() + 40
            def event():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Watcher did not reach the expected checkpoint")
                line = lines.get(timeout=remaining)
                if line is None:
                    raise AssertionError(f"Watcher exited before reporting its checkpoint: {proc.stderr.read()}")
                return json.loads(line)
            uploaded = downloaded = 0
            while uploaded != 1 or downloaded != 1:
                item = event()
                assert "checkpoint" not in item and item["failed"] == 0, item
                uploaded += item["uploaded"]
                downloaded += item["downloaded"]
                assert uploaded <= 1 and downloaded <= 1
            try_restore()
            proc.stdin.write("stop\n")
            proc.stdin.flush()
            while True:
                item = event()
                if "checkpoint" in item:
                    break
                assert not any(item[k] for k in ("uploaded", "downloaded", "failed")), item
            assert proc.wait(timeout=15) == 0, proc.stderr.read()
            reader.join(5)
            assert not reader.is_alive() and lines.get_nowait() is None and lines.empty()
            return item["checkpoint"]
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)


def shipping_readback(runtime, assembly, cwd, donor, scope, media, state, attempts):
    # The existing development reader restricts its disposable copies to cwd/artifacts/rust.
    root = cwd / "artifacts/rust"
    root.mkdir(mode=0o700, parents=True)
    driver = [runtime, "exec", "--fx-version", "10.0.12", "--roll-forward", "Disable", assembly]

    def check(option, marker, files, extra=()):
        area = root / option.removeprefix("--")
        area.mkdir(mode=0o700)
        (area / "qa.marker").write_bytes(marker)
        for name, content in files.items():
            if isinstance(content, Path):
                shutil.copyfile(content, area / name)
            else:
                (area / name).write_text(json.dumps(content), encoding="utf-8")
        result = subprocess.run([*driver, option, area, *extra], cwd=cwd, check=True,
                                capture_output=True, encoding="utf-8", timeout=30)
        out = json.loads(result.stdout)
        (area / "shipping-result.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        identity = out.get("identity", out)
        assert identity["assembly"] == sha(assembly)
        assert identity["core"] == sha(assembly.with_name("ImmichFolderWatch.Core.dll"))
        assert identity["runtime"] == "10.0.12"
        return out

    config = check("--read-config-paths", b"ifw-recovery-profile-v1", {"config.yaml": donor / "config.yaml"})
    assert config["sha256"] == sha(donor / "config.yaml")
    sources = [str(path) for path in media] if isinstance(media, (list, tuple)) else [str(media)]
    for view in ("editing", "normalized"):
        assert config[view]["sources"] == sources and config[view]["attempts"] == attempts, config
    cases = []
    assert all(r["source_path"] in sources and r["account_scope"] == scope for r in state["sync_entries"])
    for source in sources:
        entries = sorted((r for r in state["sync_entries"] if r["source_path"] == source),
                         key=lambda r: r["relative_path_key"])
        fields = [{k: r[col] for k, col in FIELDS.items()} for r in entries]
        cases.append({"account": scope, "source": source, "shipping": {"outcome": "list", "value": fields}})
        cases.append({"account": scope, "source": source, "operation": "repairs",
                      "shipping": {"outcome": "repairs", "value": []}})
        cases.extend({"account": scope, "source": source, "relative": row["RelativePath"],
                      "shipping": {"outcome": "point", "value": row}} for row in fields)
    physical = donor / "sync-state.db"
    rows = check("--product-source-reads", b"ifw-source-reads-v1", {"cases.json": cases, "csharp.db": physical}, ["native"])
    assert rows["outcomes"] == [case["shipping"]["outcome"] for case in cases]
    clock = check("--product-clock", b"ifw-account-clock-v1", {"state.db": physical, "read.json": [{"scope": scope}]}, ["read"])
    expected = [r["last_successful_sync_utc"] for r in state["sync_account_status"]]
    assert clock["values"] == ([utc_ticks(expected[0])] if expected else [None])
    return {"coreSha256": rows["identity"]["core"], "readerSha256": rows["identity"]["assembly"],
            "runtime": rows["identity"]["runtime"], "outcomes": rows["outcomes"], "clockUtcTicks": clock["values"][0],
            "normalizedConfigModelSha256": config["normalizedModel"]}


def trial(worker, root, peer, dotnet, reader):
    area = root / "synthetic profiles"
    area.mkdir(mode=0o700)
    acl = None
    if os.name == "nt":
        acl = runpy.run_path(str(Path(__file__).with_name("checkpoint_acl.py")))
        acl["add_parent_rule"](area)
    profile, media = area / "profile", root / "media"
    media.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"
    api = f"http://127.0.0.1:{peer.server_port}/api"
    scope = hashlib.sha256((api + "\n" + FLOW["KEY"]).encode()).hexdigest()

    def command(*args, payload=None, succeeds=True):
        response = subprocess.run([worker, "--profile", profile, *args], env=env, text=True, encoding="utf-8",
                                  input=json.dumps(payload) if payload is not None else "", capture_output=True, timeout=45)
        assert FLOW["KEY"] not in response.stdout + response.stderr
        assert (response.returncode == 0) == succeeds, (args, response.stderr)
        if not succeeds:
            assert json.loads(response.stderr)["error"]
            return None
        return [json.loads(line) for line in response.stdout.splitlines()]

    original, = command("describe")
    source = {"path": str(media), "mode": "sync", "albumName": "Summer", "extensions": [".jpg"]}
    saved, = command("save", payload=dict(original, serverUrl=api, allowInsecureHttp=True, apiKey=FLOW["KEY"],
                                          batchIntervalSeconds=1, sources=[source]))
    baseline = saved["maxAttempts"]
    live = profile / "active"
    checks = []

    def record(receipt):
        assert re.fullmatch("[1-9][0-9]*", receipt["sequence"])
        assert all(re.fullmatch("[0-9a-f]{64}", receipt[k]) for k in ("profileId", "configSha256", "databaseSha256"))
        generation = profile / "backups" / f"ifw-backup-{int(receipt['sequence']):016x}"
        assert members(generation).keys() == {"recovery.manifest", "config.yaml", "snapshot.db"}
        assert receipt["configSha256"] == sha(live / "config.yaml") == sha(generation / "config.yaml")
        assert receipt["databaseSha256"] == sha(generation / "snapshot.db")
        checks.append((receipt, database(live / "sync-state.db")))
        return receipt

    summary, line = command("scan", "--checkpoint")
    assert not any(summary[k] for k in ("failed", "pending", "uploaded", "downloaded"))
    before = record(line["checkpoint"])
    saved, = command("describe")
    changed = baseline + 1
    command("save", payload=dict(saved, maxAttempts=changed))
    peer.assets["remote-id"] = dict(name="remote.jpg", bytes=FLOW["EXISTING"], album=FLOW["COLLECTION"], trashed=False)
    (media / "local.jpg").write_bytes(FLOW["NEW"])
    def active_writer_refusal():
        destination = profile / f"ifw-restored-{int(before['sequence']):016x}"
        assert not destination.exists()
        command("restore-copy", before["sequence"], succeeds=False)
        assert not destination.exists()

    after = record(watch_checkpoint(worker, profile, env, active_writer_refusal))
    assert before["profileId"] == after["profileId"] and int(before["sequence"]) < int(after["sequence"])
    assert before["configSha256"] != after["configSha256"] and before["databaseSha256"] != after["databaseSha256"]
    assert peer.uploads == [FLOW["NEW"]] and (media / "remote.jpg").read_bytes() == FLOW["EXISTING"]
    assert peer.originals == ["remote-id"] and peer.assets["local-id"]["album"] == FLOW["COLLECTION"]
    active_files = members(live)
    sealed_files = {path.relative_to(profile / "backups"): sha(path)
                    for path in (profile / "backups").rglob("*") if path.is_file()}
    media_hashes = members(media)
    snapshots = []
    for (receipt, expected), attempts in zip(checks, (baseline, changed), strict=True):
        result, = command("restore-copy", receipt["sequence"])
        restored = result["restoredCopy"]
        assert all(restored[k] == v for k, v in receipt.items())
        donor = Path(restored["directory"])
        assert donor.resolve(strict=True) == profile / f"ifw-restored-{int(receipt['sequence']):016x}"
        assert sha(donor / "config.yaml") == receipt["configSha256"]
        assert sha(donor / "sync-state.db") == receipt["databaseSha256"]
        data = database(donor / "sync-state.db")
        assert data == expected
        state = [(row["relative_path"], row["asset_id"], row["direction"], row["status"], row["file_size"])
                 for row in sorted(data["sync_entries"], key=lambda row: row["relative_path"])]
        transferred = receipt == after
        expected_state = [("local.jpg", "local-id", 0, 0, len(FLOW["NEW"])),
                          ("remote.jpg", "remote-id", 1, 0, len(FLOW["EXISTING"]))] if transferred else []
        assert state == expected_state
        clocks = data["sync_account_status"]
        assert all(row["account_scope"] == scope for row in [*clocks, *data["sync_entries"]])
        assert len(clocks) <= 1 and (not transferred or clocks)
        donor_files = members(donor)
        checked = shipping_readback(dotnet, reader, root / ("csharp-" + receipt["sequence"]),
                                    donor, scope, media, data, attempts) if reader else None
        access = acl["verify"](profile, donor) if acl else None
        command("restore-copy", receipt["sequence"], succeeds=False)
        assert members(donor) == donor_files
        snapshots.append({"receipt": receipt, "copy": str(donor.relative_to(profile)), "mappedFiles": len(state),
                          "accountHistory": clocks[0]["last_successful_sync_utc"] if clocks else None,
                          "shippingReadback": checked, "windowsAcl": access})
    assert snapshots[0]["copy"] != snapshots[1]["copy"]
    original_entries = set(profile.iterdir())
    command("restore-copy", "1", succeeds=False)
    command("restore-copy", after["sequence"], root / "unrequested", succeeds=False)
    assert not (root / "unrequested").exists() and set(profile.iterdir()) == original_entries
    assert members(live) == active_files and members(media) == media_hashes
    assert sealed_files == {path.relative_to(profile / "backups"): sha(path)
                            for path in (profile / "backups").rglob("*") if path.is_file()}
    current, = command("describe")
    assert current["revision"] == after["configSha256"] and current["lastSuccessfulSync"] == snapshots[-1]["accountHistory"]
    return {"workerSha256": sha(worker), "generations": snapshots, "uploadedSha256": sha(media / "local.jpg"),
            "downloadedSha256": sha(media / "remote.jpg"), "duplicateRestoreRefused": True, "wrongGenerationRefused": True,
            "activeAndSealedInputsPreserved": True, "restoreWhileWatchingRefused": True,
            "watchCheckpointAfterStop": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path, help="Retain synthetic sources, live profile, restored copies and evidence in a new directory")
    parser.add_argument("--dotnet", type=Path)
    parser.add_argument("--reader", type=Path, help="StorageReadback.dll with the native shipping Core and SQLite dependencies")
    options = parser.parse_args()
    if bool(options.dotnet) != bool(options.reader):
        parser.error("Supply both --dotnet and --reader for independent shipping readback")
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), FLOW["Peer"]) as peer:
        root = options.output.resolve() if options.output else Path(tmp).resolve() / "trial"
        root.mkdir(mode=0o700, parents=True)
        peer.albums = {FLOW["COLLECTION"]: "Summer"}
        peer.assets, peer.originals, peer.details, peer.uploads, peer.trash = {}, [], [], [], []
        peer.broken = False
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            result = trial(options.worker.resolve(strict=True), root, peer,
                           options.dotnet.resolve(strict=True) if options.dotnet else None,
                           options.reader.resolve(strict=True) if options.reader else None)
            report = json.dumps(result, indent=2) + "\n"
            if options.output:
                (root / "checkpoint-result.json").write_text(report, encoding="utf-8")
            print(report, end="")
        finally:
            peer.shutdown()
            server.join()


if __name__ == "__main__":
    main()
