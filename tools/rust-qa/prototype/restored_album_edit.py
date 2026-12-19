"""Reopen a pending album removal after membership returns during the last check."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile


cold = runpy.run_path(str(Path(__file__).with_name("cold_album_membership.py")))
ASSET, PHOTO = cold["ASSET"], cold["PHOTO"]


def trial(worker, root, case, control):
    with cold["receiver"]() as peer:
        peer.albums = {"one": "One", "two": "Two"}
        remote = peer.assets[ASSET]
        remote["albums"] = {"one", "two"}
        argv, env = cold["prepare"](worker, root, peer)

        def scan(failed=0):
            run = subprocess.run([*argv, "scan"], env=env, capture_output=True, timeout=40)
            assert cold["album"]["KEY"].encode() not in run.stdout + run.stderr
            report = json.loads(run.stdout)
            assert run.returncode == failed == report["failed"], (run.returncode, report, peer.details, peer.originals, remote["albums"])
            assert not report["uploaded"] and not report["pending"] and not peer.mutations
            return report

        assert scan()["downloaded"] == 2
        initial = cold["snapshot"](root)
        local = root / "first/photo.jpg"
        assert local.read_bytes() == PHOTO and initial["local"] != initial["survivor"]
        original = local.stat()
        remote["albums"].remove("one")

        def write(data):
            with cold["album"]["open_shared_writer"](local) as stream:
                stream.write(data)
                os.fsync(stream.fileno())
            os.utime(local, ns=(original.st_atime_ns, original.st_mtime_ns))
            assert os.path.samestat(original, local.stat())

        edit = b"E" * len(PHOTO)

        def restore():
            if case == "edited":
                write(edit)
            remote["albums"].add("one")

        # The second membership check follows the worker's content comparison
        # and durable move intent. Keep the public name and cancel the move.
        peer.on_original = lambda: setattr(peer, "after_comparison", restore)
        stopped = cold["start"](argv, env, lambda r: r["failed"] == 1)
        assert peer.on_original is None and peer.after_comparison is None
        assert remote["albums"] == {"one", "two"} and not stopped["downloaded"]
        if case == "replaced":
            local.rename(root / "saved.jpg")
            local.write_bytes(PHOTO)
            os.utime(local, ns=(original.st_atime_ns, original.st_mtime_ns))
            assert not os.path.samestat(original, local.stat())
        expected = cold["snapshot"](root)
        assert expected == dict(initial, local=expected["local"])
        assert expected["local"]["mtimeNs"] == initial["local"]["mtimeNs"]
        assert local.read_bytes() == (edit if case == "edited" else PHOTO)
        conflict = case == "replaced" or (case == "edited" and not control)
        reports = []
        for _ in range(2):
            report = scan(int(conflict))
            assert not report["downloaded"] and cold["snapshot"](root) == expected
            if case == "edited" and conflict:
                assert any("local original changed" in message for message in report["errors"])
            if not conflict:
                assert report["unchanged"] == 2
            reports.append({key: report[key] for key in ("failed", "unchanged")})
        if case == "edited":
            (root / "edit.jpg").write_bytes(local.read_bytes())
            write(PHOTO)
            for _ in range(2):
                result = scan()
                assert result["unchanged"] == 2 and not result["downloaded"]
                assert cold["snapshot"](root) == initial and (root / "edit.jpg").read_bytes() == edit
        if case == "replaced":
            assert cold["fingerprint"](root / "saved.jpg") == initial["local"]
        assert not peer.mutations and not remote["trashed"] and remote["bytes"] == PHOTO
        return dict(restarts=reports, mappings=initial["mappings"], original=initial["local"],
                    retained=expected["local"], explicitRecovery=case == "edited")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--control", action="store_true", help="Expect the missed edit at b38fec32")
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    results = {}
    for case in ("unchanged", "edited", "replaced"):
        with tempfile.TemporaryDirectory() as area:
            results[case] = trial(worker, Path(area), case, args.control)
    print(json.dumps(dict(workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                          control=args.control, cases=results), indent=2))
