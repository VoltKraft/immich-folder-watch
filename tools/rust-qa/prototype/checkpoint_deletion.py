"""Read back two real worker checkpoints on either side of a recoverable remote trash."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import runpy
import shutil
import subprocess
import threading
import time


CHECK = runpy.run_path(str(Path(__file__).with_name("checkpoint.py")))
FLOW = CHECK["FLOW"]
sha, database, members = (CHECK[name] for name in ("sha", "database", "members"))
ticks = CHECK["utc_ticks"]


class Peer(FLOW["Peer"]):
    def parse_request(self):
        accepted = super().parse_request()
        if accepted:
            self.server.requests.append((self.command, self.path.partition("?")[0]))
        return accepted

    def body(self):
        body = super().body()
        if self.command == "DELETE":
            self.server.deletions.append({"path": self.path, "body": json.loads(body)})
        return body


def watch_deletion(argv, env, live, local, witness, peer):
    with subprocess.Popen([*argv, "watch", "--checkpoint"], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8") as proc:
        lines = queue.Queue()

        def collect():
            for line in proc.stdout:
                lines.put(line)
            lines.put(None)

        reader = threading.Thread(target=collect, daemon=True)
        reader.start()
        end = time.monotonic() + 45

        def event(allow_rename_guard=False):
            remaining = end - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Watcher did not complete the local deletion")
            line = lines.get(timeout=remaining)
            if line is None:
                raise AssertionError(f"Worker exited before its checkpoint: {proc.stderr.read()}")
            assert FLOW["KEY"] not in line
            item = json.loads(line)
            if "checkpoint" not in item:
                assert item["uploaded"] == item["downloaded"] == 0, item
                if item["failed"]:
                    reason = f"{local}: other changes, sources or memberships make local deletion ambiguous; remote original retained"
                    accepted_guards = [reason]
                    if (item.get("nativeWatchSources") == 1
                            and item.get("nativeWatchRegistrations", 0) > 0
                            and item.get("nativeWatchWarnings") == []):
                        accepted_guards.append(f"{local}: local unlink was not observed; remote original retained")
                    assert allow_rename_guard and item["failed"] == 1 and len(item["errors"]) == 1, item
                    assert item["errors"][0] in accepted_guards, item
            return item

        try:
            while event()["pending"] != 0:
                pass
            assert not peer.deletions and local.read_bytes() == FLOW["NEW"]
            outside = witness.with_name("renamed-original.jpg")
            local.rename(outside)
            while not (guard := event(allow_rename_guard=True))["failed"]:
                pass
            assert peer.trash == [] and peer.deletions == [] and not peer.assets["local-id"]["trashed"]
            assert outside.read_bytes() == FLOW["NEW"] and not local.exists()
            assert all(row["status"] == 0 for row in database(live)["sync_entries"])
            # A rename preserves the original inode. Keep an independent byte
            # witness, then remove the last name of the actual observed file.
            shutil.copyfile(outside, witness)
            assert not witness.samefile(outside) and sha(witness) == sha(outside)
            outside.unlink()
            while True:
                item = event(allow_rename_guard=True)
                assert "checkpoint" not in item
                if peer.trash == ["local-id"] and item["pending"] == item["failed"] == 0:
                    rows = database(live)["sync_entries"]
                    if any(row["asset_id"] == "local-id" and row["status"] == 1 for row in rows):
                        break
            proc.stdin.write("stop\n")
            proc.stdin.flush()
            while "checkpoint" not in (item := event()):
                pass
            assert proc.wait(timeout=15) == 0, proc.stderr.read()
            reader.join(5)
            assert not reader.is_alive() and lines.get_nowait() is None and lines.empty()
            return item["checkpoint"], guard["errors"][0]
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)


def trial(worker, dotnet, reader, root, peer):
    profile, media, witness_dir = root / "profile", root / "media", root / "witness"
    media.mkdir(mode=0o700)
    witness_dir.mkdir(mode=0o700)
    local, remote, witness = media / "local.jpg", media / "remote.jpg", witness_dir / "local.jpg"
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"
    argv = [worker, "--profile", profile]

    def command(*args, payload=None):
        completed = subprocess.run([*argv, *args], env=env, input=json.dumps(payload) if payload else "",
                                   text=True, encoding="utf-8", capture_output=True, timeout=45)
        assert FLOW["KEY"] not in completed.stdout + completed.stderr
        assert completed.returncode == 0, (args, completed.stderr)
        return [json.loads(line) for line in completed.stdout.splitlines()]

    api = f"http://127.0.0.1:{peer.server_port}/api"
    scope = hashlib.sha256((api + "\n" + FLOW["KEY"]).encode()).hexdigest()
    draft, = command("describe")
    source = {"path": str(media), "mode": "sync", "albumName": "Summer", "extensions": [".jpg"]}
    saved, = command("save", payload=dict(draft, serverUrl=api, allowInsecureHttp=True, apiKey=FLOW["KEY"],
                                          batchIntervalSeconds=1, sources=[source]))
    local.write_bytes(FLOW["NEW"])
    scan, result = command("scan", "--checkpoint")
    assert scan["failed"] == scan["pending"] == 0 and scan["uploaded"] == scan["downloaded"] == 1
    assert peer.originals == ["remote-id"] and peer.uploads == [FLOW["NEW"]] and not peer.deletions
    assert remote.read_bytes() == FLOW["EXISTING"]
    live = profile / "active/sync-state.db"
    before = result["checkpoint"]
    prior = database(live)
    after, rename_guard = watch_deletion(argv, env, live, local, witness, peer)
    subsequent = database(live)
    expected_trash = [{"path": "/api/assets", "body": {"ids": ["local-id"], "force": False}}]
    assert peer.trash == ["local-id"] and peer.deletions == expected_trash
    assert not local.exists() and witness.read_bytes() == FLOW["NEW"] and remote.read_bytes() == FLOW["EXISTING"]
    assert peer.originals == ["remote-id", "local-id"] and peer.uploads == [FLOW["NEW"]]
    assert peer.assets["local-id"] == {"name": "local.jpg", "bytes": FLOW["NEW"], "album": FLOW["COLLECTION"], "trashed": True}
    assert peer.assets["remote-id"] == {"name": "remote.jpg", "bytes": FLOW["EXISTING"], "album": FLOW["COLLECTION"], "trashed": False}

    def by_asset(state):
        rows = state["sync_entries"]
        assert len(rows) == 2 and {row["asset_id"] for row in rows} == {"remote-id", "local-id"}
        assert all(row["account_scope"] == scope and row["source_path"] == str(media) and row["album_name"] == "Summer" for row in rows)
        return {row["asset_id"]: row for row in rows}

    old, new = by_asset(prior), by_asset(subsequent)
    original, tombstone = old["local-id"], new["local-id"]
    assert (original["relative_path"], original["direction"], original["status"], original["file_size"], original["tombstone_expires_at_utc"]) == ("local.jpg", 0, 0, len(FLOW["NEW"]), None)
    control = old["remote-id"]
    assert (control["relative_path"], control["direction"], control["status"], control["file_size"]) == ("remote.jpg", 1, 0, len(FLOW["EXISTING"]))
    assert new["remote-id"] == control
    assert {k for k in original if original[k] != tombstone[k]} == {"status", "last_synchronized_at_utc", "tombstone_expires_at_utc"}
    assert tombstone["status"] == 1 and ticks(tombstone["last_synchronized_at_utc"]) > ticks(original["last_synchronized_at_utc"])
    lifetime = ticks(tombstone["tombstone_expires_at_utc"]) - ticks(tombstone["last_synchronized_at_utc"])
    assert lifetime == 120 * 10_000_000
    assert prior["sync_timestamp_repairs"] == subsequent["sync_timestamp_repairs"] == []
    assert prior["owned_albums"] == subsequent["owned_albums"] == []
    assert prior["sync_account_status"] == subsequent["sync_account_status"]
    account, = prior["sync_account_status"]
    assert account["account_scope"] == scope and account["last_successful_sync_utc"] == scan["lastSuccessfulSync"]

    assert before["profileId"] == after["profileId"] and before["configSha256"] == after["configSha256"] == sha(live.with_name("config.yaml"))
    assert before["databaseSha256"] != after["databaseSha256"] and int(before["sequence"]) < int(after["sequence"])
    backups = profile / "backups"

    def unchanged_inputs():
        return (members(live.parent), {p.relative_to(backups): sha(p) for p in backups.rglob("*") if p.is_file()},
                members(media), members(witness_dir), list(peer.requests))

    inputs = unchanged_inputs()
    generations = []
    for receipt, state in [(before, prior), (after, subsequent)]:
        seq = receipt["sequence"]
        assert re.fullmatch(r"[1-9][0-9]*", seq) and all(re.fullmatch("[a-f0-9]{64}", receipt[k]) for k in ("profileId", "configSha256", "databaseSha256"))
        sealed = backups / f"ifw-backup-{int(seq):016x}"
        assert members(sealed).keys() == {"snapshot.db", "config.yaml", "recovery.manifest"}
        response, = command("restore-copy", seq)
        restored = response["restoredCopy"]
        donor = Path(restored["directory"]).resolve(strict=True)
        assert all(restored[k] == v for k, v in receipt.items()) and donor == profile / f"ifw-restored-{int(seq):016x}"
        assert sha(donor / "config.yaml") == sha(sealed / "config.yaml") == receipt["configSha256"]
        assert sha(donor / "sync-state.db") == sha(sealed / "snapshot.db") == receipt["databaseSha256"]
        actual = database(donor / "sync-state.db")
        assert actual == state
        donor_files = members(donor)
        readback = CHECK["shipping_readback"](dotnet, reader, root / ("csharp-" + seq), donor, scope, media, actual, saved["maxAttempts"])
        assert members(donor) == donor_files and readback["clockUtcTicks"] == ticks(account["last_successful_sync_utc"])
        assert unchanged_inputs() == inputs
        generations.append({"receipt": receipt, "copy": donor.name, "rows": actual, "shippingReadback": readback})
    return {"workerSha256": sha(worker), "dotnetSha256": sha(dotnet), "generations": generations,
            "trashRequests": peer.deletions, "accountClockUtcTicks": str(ticks(account["last_successful_sync_utc"])),
            "tombstoneLifetimeTicks": lifetime, "originalRowId": original["rowid"], "controlRowId": control["rowid"],
            "witnessSha256": sha(witness), "untouchedMediaSha256": sha(remote), "originalRequests": peer.originals,
            "renameGuard": rename_guard,
            "peerOriginalSha256": {k: hashlib.sha256(v["bytes"]).hexdigest() for k, v in peer.assets.items()},
            "activeGenerationMediaPeerUnchangedByExports": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--dotnet", required=True, type=Path)
    parser.add_argument("--reader", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New private directory for disposable inputs and readback evidence")
    parser.add_argument("--repair-dates", action="store_true", help="Edit the surviving remote photo's dates and verify the next checkpoint")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        root = args.output.resolve()
        root.mkdir(mode=0o700, parents=True)
        peer.assets = {"remote-id": {"name": "remote.jpg", "bytes": FLOW["EXISTING"], "trashed": False, "album": FLOW["COLLECTION"]}}
        peer.albums = {FLOW["COLLECTION"]: "Summer"}
        peer.broken = False
        peer.details, peer.uploads, peer.originals, peer.trash, peer.deletions, peer.requests = [], [], [], [], [], []
        peer.renames, peer.removals, peer.creates = [], [], []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            inputs = [p.resolve(strict=True) for p in (args.worker, args.dotnet, args.reader)]
            result = trial(*inputs, root, peer)
            if args.repair_dates:
                repair = runpy.run_path(str(Path(__file__).with_name("checkpoint_dates.py")))["after_deletion"]
                result["dateRepair"] = repair(*inputs, root, peer, result)
            report = json.dumps(result, indent=2) + "\n"
            (root / "result.json").write_text(report, encoding="utf-8")
            print(report, end="")
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
