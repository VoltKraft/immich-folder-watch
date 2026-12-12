"""Recover from missing or malformed live files and refuse unsafe selections before output."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import runpy
import os
from pathlib import Path
import subprocess
import tempfile
import threading

FLOW = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))
KEY, Peer = FLOW["KEY"], FLOW["Peer"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def trial(worker, area, peer, case):
    profile, media = area / "profile", area / "media"
    media.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"
    def run(*args, data=None, ok=True):
        result = subprocess.run([worker, "--profile", profile, *args], input=json.dumps(data) if data else "",
                                text=True, capture_output=True, env=env, timeout=25)
        assert KEY not in result.stdout + result.stderr
        if ok:
            assert not result.returncode, result.stderr
            return [json.loads(line) for line in result.stdout.splitlines()]
        assert result.returncode == 1 and not result.stdout, result
        return json.loads(result.stderr)["error"]

    if case == "missing-profile":
        run("restore-copy", "1", ok=False)
        assert not profile.exists()
        return "not created"

    initial, = run("describe")
    run("save", data=dict(initial, serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                          apiKey=KEY, sources=[dict(path=str(media), mode="uploadAll", extensions=[".jpg"])]))
    _, report = run("scan", "--checkpoint")
    receipt = report["checkpoint"]
    seq = receipt["sequence"]
    dest = profile / f"ifw-restored-{int(seq):016x}"
    gen = profile / "backups" / f"ifw-backup-{int(seq):016x}"
    config, db = (profile / "active" / name for name in ("config.yaml", "sync-state.db"))
    expected_error = None
    if case == "missing-live-files":
        config.unlink()
        db.unlink()
    elif case == "malformed-live-yaml":
        config.write_bytes(b"watch: [unterminated\n")
        db.write_bytes(b"This synthetic active database cannot be opened.")
    elif case == "missing-source-inside-export":
        # A stale/manual profile can name the not-yet-created export as a media source.
        config.write_text(json.dumps({"watch": {"sources": [{"path": str(dest), "mode": "uploadAll"}]}}), encoding="utf-8")
        expected_error = "private prototype profile"
    elif case == "pending-settings-save":
        (config.parent / "settings-save.receipt").write_bytes(b"retained interrupted save")
        expected_error = "settings save"
    elif case == "unresolved-storage-transaction":
        (config.parent / "settings-transactions").mkdir()
        expected_error = "transaction"
    elif case == "foreign-profile":
        manifest = gen / "recovery.manifest"
        payload = bytearray(manifest.read_bytes())
        payload[16] ^= 1  # First byte of the selected profile identifier.
        manifest.write_bytes(payload)
        expected_error = "profile or sequence"
    elif case == "incomplete-generation":
        (gen / "snapshot.db").unlink()
        expected_error = "generation"
    else:
        raise ValueError(case)
    def contents(folder):
        return {p.name: sha(p.read_bytes()) if p.is_file() else "directory" for p in folder.iterdir()}
    live, sealed = contents(config.parent), contents(gen)
    if expected_error:
        message = run("restore-copy", seq, ok=False)
        assert expected_error in message.lower() and not dest.exists(), (case, message)
        outcome = "refused before output"
    else:
        restored, = run("restore-copy", seq)
        outcome = restored["restoredCopy"]["liveSettings"]
        assert outcome == ("missing" if case == "missing-live-files" else "undecodable")
        assert sha((dest / "config.yaml").read_bytes()) == receipt["configSha256"]
        assert sha((dest / "sync-state.db").read_bytes()) == receipt["databaseSha256"]
    assert contents(config.parent) == live and contents(gen) == sealed
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    cases = ["missing-profile", "missing-live-files", "malformed-live-yaml", "missing-source-inside-export",
             "pending-settings-save", "unresolved-storage-transaction", "foreign-profile", "incomplete-generation"]
    with tempfile.TemporaryDirectory(prefix="ifw-recovery-") as td, ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.uploads = []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            results = {case: trial(worker, Path(td) / case, peer, case) for case in cases}
            assert not peer.uploads
            print(json.dumps({"workerSha256": sha(worker.read_bytes()), "cases": results}, indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
