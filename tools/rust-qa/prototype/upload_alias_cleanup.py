"""Check deleteAfterUpload conflicts across private Linux bind mounts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOTS = (Path("/first"), Path("/second"))


def observe(worker, nested, independent, delete_first, reverse):
    """Run only inside the disconnected namespace created by trial()."""
    from accepted_clock import ClockPeer, FILENAME, KEY, ORIGINAL, digest, identity, invoke, running_peer, state

    assert {name for _, name in socket.if_nameindex()} == {"lo"}
    mounts = {line.split()[4] for line in Path("/proc/self/mountinfo").read_text().splitlines()}
    assert {"/first", "/second", "/tmp"} <= mounts
    parent, other = ROOTS
    directories = (parent / "child" if nested else parent, other)
    photos = [folder / FILENAME for folder in directories]
    assert directories[0].samefile(directories[1]) != independent
    assert all(not list(folder.iterdir()) for folder in directories)
    control = b"\xff\xd8separate private photo\xff\xd9"
    edited = b"\xff\xd8edited through the second path\xff\xd9"

    class Peer(ClockPeer):
        expected_photos = ((FILENAME, ORIGINAL), (FILENAME, control), (FILENAME, edited))

    for path, data in zip(photos, (ORIGINAL, control) if independent else (ORIGINAL,)):
        with path.open("xb") as stream:
            stream.write(data)
    before = [identity(photo) for photo in photos]
    assert photos[0].samefile(photos[1]) != independent
    sources = [dict(path=str(folder), mode="uploadAll", extensions=[".jpg"],
                    includeSubdirectories=nested and i == 0, deleteAfterUpload=(i == 0) == delete_first)
               for i, folder in enumerate(ROOTS)]
    if reverse:
        sources.reverse()
    profile = Path("/tmp/profile")
    argv = [str(worker), "--profile", str(profile)]
    stages = []
    with running_peer(0, KEY, handler=Peer) as peer:
        peer.release.set()
        draft = invoke(argv, os.environ, "describe")
        invoke(argv, os.environ, "save", dict(draft, sources=sources, apiKey=KEY, allowInsecureHttp=True,
               serverUrl=f"http://127.0.0.1:{peer.server_port}/api", maxAttempts=1, batchIntervalSeconds=1))
        saved = invoke(argv, os.environ, "describe")["sources"]
        assert len(saved) == 2 and all(all(row[k] == v for k, v in src.items()) for row, src in zip(saved, sources))
        changed = None
        for step in range(2 if independent else 4):
            if step == 2:
                # Preserve the failed control if either name disappeared.
                if not all(photo.exists() for photo in photos):
                    break
                photos[1].write_bytes(edited)
                changed = [identity(photo) for photo in photos]
                assert changed[0] == changed[1] and changed[0][:2] == before[0][:2]
            peer.posts.clear()
            peer.reads.clear()
            scan = subprocess.run([*argv, "scan"], capture_output=True, encoding="utf-8", timeout=40)
            assert scan.returncode in (0, 1) and scan.stdout, scan.stderr
            stages.append(dict(exit=scan.returncode, report=json.loads(scan.stdout),
                               local=[identity(photo) if photo.exists() else None for photo in photos],
                               posts=peer.posts.copy(), originalReads=peer.reads.copy(),
                               rows=state(profile / "active/sync-state.db")["sync_entries"]))
        assert not peer.unexpected and peer.assets[digest(ORIGINAL)][0] == ORIGINAL
        if independent:
            assert peer.assets[digest(control)][0] == control
    return dict(nested=nested, independent=independent, deleteFirstRoot=delete_first,
                reversed=reverse, sources=sources, before=before, changed=changed, stages=stages)


def trial(worker, nested, independent, delete_first, reverse):
    with tempfile.TemporaryDirectory(prefix="ifw-alias-", dir="/tmp") as tmp:
        root = Path(tmp)
        first = root / "one"
        second = root / "two" if independent else first / "child" if nested else first
        first.mkdir()
        if second != first:
            second.mkdir()
        args = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
                "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "HOME", "/tmp", "--setenv", "LANG", "C.UTF-8",
                "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
                "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
                "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache", "--chdir", "/tmp",
                "--ro-bind", worker, "/worker", "--bind", first, ROOTS[0], "--bind", second, ROOTS[1]]
        for file in ("upload_alias_cleanup.py", "accepted_clock.py", "upload_new_stop.py", "worker_flow.py"):
            args.extend(["--ro-bind", HERE / file, "/qa/" + file])
        for file in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
                     "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem"):
            if Path(file).is_file():
                args.extend(["--ro-bind", str(Path(file).resolve()), "/etc/ssl/certs/ca-certificates.crt"])
                break
        params = json.dumps([nested, independent, delete_first, reverse])
        code = ("import sys,json; sys.path.insert(0,'/qa'); from upload_alias_cleanup import observe; "
                "print(json.dumps(observe('/worker', *json.loads(sys.argv[1]))))")
        return json.loads(subprocess.check_output([*args, "--", "python3", "-IB", "-c", code, params], timeout=100))


def check_pair(case, before, stages):
    expected = before.copy()
    if case["independent"]:
        expected[0 if case["deleteFirstRoot"] else 1] = None
    initial, restart = stages
    assert all(stage["local"] == expected for stage in stages), "Unexpected deletion or changed file"
    assert all(stage["exit"] == 0 and not stage["report"]["failed"] and not stage["report"]["pending"]
               for stage in stages), "Unsuccessful scan"
    # Each distinct absolute name owns its own row. Immich recognizes
    # the second submission of the same original as a duplicate.
    expected_ids = sorted(item[3] for item in before)
    assert sorted(post["id"] for post in initial["posts"]) == expected_ids
    assert [post["httpStatus"] for post in initial["posts"]] == [201, 201 if case["independent"] else 200]
    assert initial["report"]["uploaded"] == len(expected_ids)
    assert initial["originalReads"] == ([before[0][3]] if case["independent"] else [])
    assert not restart["report"]["uploaded"] and not restart["posts"] and not restart["originalReads"]
    assert initial["rows"] == restart["rows"]
    assert sorted(row["asset_id"] for row in restart["rows"]) == sorted(item[3] for item in expected if item)
    assert {row["source_path"] for row in restart["rows"]} == {
        str(root) for root, item in zip(ROOTS, expected) if item}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux":
        parser.error("Use Linux with Python assertions enabled")
    worker = args.worker.resolve(strict=True)
    cases = [trial(worker, nested, independent, delete_first, reverse)
             for nested, independent in ((False, False), (True, False), (False, True))
             for delete_first in ((True, False) if nested else (True,))
             for reverse in (False, True)]
    print(json.dumps(dict(workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), cases=cases), indent=2))
    for case in cases:
        check_pair(case, case["before"], case["stages"][:2])
        if not case["independent"]:
            check_pair(case, case["changed"], case["stages"][2:])
            labels = lambda stage: {(row["source_path"], row["relative_path"], row["rowid"])
                                    for row in stage["rows"]}
            assert labels(case["stages"][0]) == labels(case["stages"][2])


if __name__ == "__main__":
    main()
