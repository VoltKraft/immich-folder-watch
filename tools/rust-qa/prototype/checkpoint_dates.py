"""Check a Rust-generated date correction on the same profile and peer as the deletion trial."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import subprocess


CHECK = runpy.run_path(str(Path(__file__).with_name("checkpoint.py")))
CREATED = "2021-06-17T12:13:14.0000000+00:00"
MODIFIED = "2021-07-18T14:15:16.0000000+00:00"


def after_deletion(worker, dotnet, reader, root, peer, deletion):
    """Seal the next ordinary scan after editing only the surviving remote asset's dates."""
    previous = deletion["generations"][-1]
    profile, media = root / "profile", root / "media"
    live = profile / "active/sync-state.db"
    photo = media / "remote.jpg"
    prior = previous["rows"]
    assert CHECK["database"](live) == prior
    digest = CHECK["sha"](photo)
    record = peer.assets["remote-id"]
    assert digest == hashlib.sha256(record["bytes"]).hexdigest()
    assert not record["trashed"] and peer.assets["local-id"]["trashed"]
    assert not (media / "local.jpg").exists()
    assert len(prior["sync_entries"]) == 2
    baseline = {r["asset_id"]: r for r in prior["sync_entries"]}
    remote, tombstone = baseline["remote-id"], baseline["local-id"]
    assert remote["direction"] == 1 and remote["status"] == 0 and tombstone["status"] == 1
    original_stat = photo.stat()
    old_copy = profile / previous["copy"]
    old_hashes = CHECK["members"](old_copy)
    requests = (peer.uploads.copy(), peer.originals.copy(), peer.deletions.copy())
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def command(*args):
        result = subprocess.run([worker, "--profile", profile, *args], stdin=subprocess.DEVNULL,
                                capture_output=True, encoding="utf-8", env=env, timeout=45)
        assert CHECK["FLOW"]["KEY"] not in result.stdout + result.stderr
        assert result.returncode == 0, (args, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    record.update(created=CREATED, modified=MODIFIED)
    scan, line = command("scan", "--checkpoint")
    assert all(scan[key] == 0 for key in ("failed", "pending", "uploaded", "downloaded")), scan
    receipt = line["checkpoint"]
    parent = previous["receipt"]
    assert int(receipt["sequence"]) > int(parent["sequence"])
    assert receipt["profileId"] == parent["profileId"] and receipt["configSha256"] == parent["configSha256"]
    assert receipt["databaseSha256"] != parent["databaseSha256"]
    expected = MODIFIED if os.name == "nt" else CREATED
    epoch_ticks = CHECK["utc_ticks"]("1970-01-01T00:00:00.0000000+00:00")
    def nanos(stamp):
        return (CHECK["utc_ticks"](stamp) - epoch_ticks) * 100
    current_stat = photo.stat()
    assert os.path.samestat(original_stat, current_stat)
    assert original_stat.st_mtime_ns != current_stat.st_mtime_ns == nanos(expected)
    if os.name == "nt":
        # Windows used st_ctime for creation time before Python 3.12.
        assert getattr(current_stat, "st_birthtime_ns", current_stat.st_ctime_ns) == nanos(CREATED)
    assert CHECK["sha"](photo) == digest
    assert requests == (peer.uploads, peer.originals, peer.deletions)
    state = CHECK["database"](live)
    expected_rows = [dict(row, last_write_time_utc=expected) if row["asset_id"] == "remote-id" else row
                     for row in prior["sync_entries"]]
    assert state == dict(prior, sync_entries=expected_rows) and state["sync_timestamp_repairs"] == []
    account, = state["sync_account_status"]
    assert scan["lastSuccessfulSync"] == account["last_successful_sync_utc"]
    before_export = list(peer.requests)
    response, = command("restore-copy", receipt["sequence"])
    restored = response["restoredCopy"]
    donor = Path(restored["directory"]).resolve(strict=True)
    assert donor == profile / f"ifw-restored-{int(receipt['sequence']):016x}"
    assert all(restored[k] == v for k, v in receipt.items())
    assert CHECK["sha"](donor / "sync-state.db") == receipt["databaseSha256"]
    assert CHECK["sha"](donor / "config.yaml") == receipt["configSha256"]
    assert CHECK["database"](donor / "sync-state.db") == state
    settings, = command("describe")
    donor_files = CHECK["members"](donor)
    readback = CHECK["shipping_readback"](dotnet, reader, root / ("csharp-" + receipt["sequence"]),
                                          donor, remote["account_scope"], media, state, settings["maxAttempts"])
    assert CHECK["members"](donor) == donor_files and CHECK["members"](old_copy) == old_hashes
    assert before_export == peer.requests and not (media / "local.jpg").exists()
    return {"generation": {"receipt": receipt, "copy": donor.name, "rows": state, "shippingReadback": readback},
            "previousSequence": parent["sequence"], "remoteCreated": CREATED, "remoteModified": MODIFIED,
            "fileMtimeNsBefore": str(original_stat.st_mtime_ns), "fileMtimeNsAfter": str(current_stat.st_mtime_ns),
            "originalSha256": digest, "originalRowId": remote["rowid"], "survivingTombstoneRowId": tombstone["rowid"],
            "accountClockUtcTicks": str(CHECK["utc_ticks"](account["last_successful_sync_utc"])),
            "noDuplicateMediaRequests": True}
