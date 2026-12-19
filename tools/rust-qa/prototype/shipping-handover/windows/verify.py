"""Check returned guest bytes against the DVD, restored donor, installed WPF sessions and final SQLite state."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
CHECK = runpy.run_path(str(HERE.parents[1] / "checkpoint.py"))
COMMON = runpy.run_path(str(HERE.parent / "handover.py"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Disc directory with inputs.json, guest.json and guest-evidence.zip")
    args = parser.parse_args()
    inputs = json.loads((args.directory / "inputs.json").read_bytes())
    assert CHECK["sha"](args.directory / "inputs.iso") == inputs["dvdSha256"]
    guest = json.loads((args.directory / "guest.json").read_bytes())
    evidence = args.directory / "guest-evidence.zip"
    assert guest["status"] == "passed" and guest["result"]["revision"] == inputs["revision"]
    assert CHECK["sha"](evidence) == guest["result"]["evidenceSha256"]
    assert guest["result"]["files"] == inputs["files"]
    result = verify_evidence(evidence, inputs["files"]["immich-folder-watch-worker.exe"], fresh=False)
    print(json.dumps({"status": "passed", "revision": inputs["revision"], "evidenceSha256": CHECK["sha"](evidence),
                      "restoredSequence": result["restoredReceipt"]["sequence"], "installedStarts": len(result["wpf"]),
                      "newFileSha256": result["newFileSha256"]}, indent=2))


def verify_evidence(evidence, worker_sha256, *, fresh):
    """Check a local evidence ZIP or the in-memory copy from the fresh console."""
    with zipfile.ZipFile(evidence) as archive, tempfile.TemporaryDirectory() as tmp:
        if fresh and sum(item.file_size for item in archive.infolist()) > 12 * 1024**2:
            raise ValueError("Oversized handover evidence")
        assert archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist()))
        result = json.loads(archive.read("result.json"))
        assert result["installation"]["msiSha256"] == "419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187"
        assert result["installation"]["installExit"] == 0 and result["installation"]["exeSha256"] == "b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675"
        expected = r"ifw-desktop-qa\ifw-ui" if fresh else r"ifw-qa25\ifw-test"
        assert result["platform"]["account"].lower() == expected and not result["platform"]["hasNetworkAdapter"]
        assert result["rust"]["workerSha256"] == worker_sha256
        restored = result["restoredReceipt"]
        donor = result["dateCorrection"]["generation"]
        assert restored == donor["receipt"]
        def digest(member):
            return hashlib.sha256(archive.read(member)).hexdigest()
        prefix = "profile/" + donor["copy"] + "/"
        assert digest(prefix + "config.yaml") == digest("installed-profile/config.yaml") == restored["configSha256"]
        assert digest(prefix + "sync-state.db") == restored["databaseSha256"]
        for name, expected in result["donorFiles"].items():
            assert digest("profile/" + name.replace("\\", "/")) == expected
        assert archive.read("media/" + COMMON["ADDED_NAME"]) == COMMON["ADDED_BYTES"]
        assert archive.read("media/remote.jpg") == COMMON["FLOW"]["EXISTING"]
        assert archive.read("witness/local.jpg") == COMMON["FLOW"]["NEW"] and "media/local.jpg" not in archive.namelist()
        assert not result["irrelevantOrRepeatedMutations"]
        sessions = result["shippingSessions"]
        assert len(sessions) == len(result["wpf"]) == 2 and sessions[0]["rows"] == sessions[1]["rows"]
        assert result["wpf"][0]["created"] < result["wpf"][1]["created"]
        for seq, (wpf, rows) in enumerate(zip(result["wpf"], sessions), start=1):
            raw = json.loads(archive.read(f"quit-{seq}.json"))
            assert raw.items() <= wpf.items() and wpf["exitCode"] == 0
            assert wpf["logSha256"] == digest(f"wpf-{seq}.log")
            assert rows["sameDatabaseAndCorrectedFile"] and rows["inventoryReads"] >= 1
            assert rows["originals"].count(COMMON["ADDED_ID"]) == 1
            assert rows["correctedMtimeNs"] == result["dateCorrection"]["fileMtimeNsAfter"]
            assert rows["shippingReadback"]["clockUtcTicks"] > int(result["rust"]["accountClockUtcTicks"])
        target = Path(tmp) / "sync-state.db"
        target.write_bytes(archive.read("installed-profile/sync-state.db"))
        assert CHECK["database"](target) == sessions[-1]["rows"]
    return result


if __name__ == "__main__":
    main()
