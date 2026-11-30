"""Verify that a sealed recovery pair cannot be exported through a watched Linux bind mount."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

FLOW = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))
KEY, Peer = FLOW["KEY"], FLOW["Peer"]


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def trial(worker, area, peer):
    media, profile = area / "media", area / "profile"
    media.mkdir()
    alias = media / "ordinary folder with spaces"
    alias.mkdir()
    base = [str(worker), "--profile", str(profile)]
    def call(verb, *args, draft=None):
        proc = subprocess.run([*base, verb, *args], input=json.dumps(draft) if draft else "",
                              capture_output=True, text=True, timeout=25)
        assert not proc.returncode, (verb, proc.stderr)
        return [json.loads(line) for line in proc.stdout.splitlines()]
    initial, = call("describe")
    call("save", draft=dict(initial, serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                            apiKey=KEY, allowInsecureHttp=True, sources=[
                                dict(path=str(media), mode="uploadAll", includeSubdirectories=True, extensions=[".jpg"])]))
    scan, result = call("scan", "--checkpoint")
    assert not scan["failed"] and not scan["pending"]
    seq = result["checkpoint"]["sequence"]
    generation = profile / "backups" / f"ifw-backup-{int(seq):016x}"
    before = {p: digest(p) for p in [*generation.iterdir(), profile / "active/config.yaml", profile / "active/sync-state.db"]}
    restored = profile / f"ifw-restored-{int(seq):016x}"
    prefix = ["bwrap", "--die-with-parent", "--unshare-user", "--unshare-net",
              "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/lib", "/lib",
              "--proc", "/proc", "--dev", "/dev", "--dir", "/tmp", "--bind", str(area), str(area),
              "--ro-bind", str(worker), "/worker"]
    args = ["/worker", "--profile", str(profile), "restore-copy", seq]
    # The visible path to the profile is disjoint from the media path in both cases.
    receipts = []
    for name, source, dest in [("nested bind", profile, alias), ("media root bind", area, media)]:
        refused = subprocess.run([*prefix, "--bind", str(source), str(dest), *args],
                                 capture_output=True, text=True, timeout=25)
        assert refused.returncode == 1 and not refused.stdout, refused
        reason = json.loads(refused.stderr)["error"]
        assert "overlaps" in reason and "Linux mount" in reason, reason
        assert not restored.exists() and all(digest(p) == sha for p, sha in before.items())
        receipts.append(name)
    # A container runtime may leave an nsfs file under a mount visible to
    # the user. Its kernel root is net:[inode] and contains no media directory.
    target = area / "ordinary network namespace"
    target.touch()
    exported = subprocess.run(
        ["unshare", "--user", "--map-root-user", "--mount", "--net",
         sys.executable, "-B", __file__, "--netns-restore", str(target),
         str(worker), str(profile), seq], capture_output=True, text=True, timeout=25)
    assert not exported.returncode, exported.stderr
    copy = json.loads(exported.stdout)
    assert Path(copy["restoredCopy"]["directory"]) == restored
    assert digest(restored / "config.yaml") == result["checkpoint"]["configSha256"]
    assert digest(restored / "sync-state.db") == result["checkpoint"]["databaseSha256"]
    return {"workerSha256": digest(worker), "blocked": receipts, "activeAndSealedUnchanged": True,
            "ordinaryExportAfterUnmount": True, "unrelatedNetworkNamespaceFile": True}


def restore_with_netns(target, worker, profile, sequence):
    subprocess.run(["mount", "--bind", "/proc/self/ns/net", target], check=True)
    try:
        mount_point = os.fsencode(target).replace(b" ", b"\\040")
        row, = [fields for line in Path("/proc/self/mountinfo").read_bytes().splitlines()
                if (fields := line.split())[4] == mount_point]
        assert row[3].startswith(b"net:[") and row[row.index(b"-") + 1] == b"nsfs", row
        subprocess.run([worker, "--profile", profile, "restore-copy", sequence], check=True)
    finally:
        subprocess.run(["umount", target], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ifw-restore-mount-", dir="/tmp") as td, ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.uploads = []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(strict=True), Path(td), peer), indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "--netns-restore":
        restore_with_netns(*sys.argv[2:])
    else:
        main()
