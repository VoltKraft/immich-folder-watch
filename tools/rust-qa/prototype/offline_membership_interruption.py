"""Kill the packaged Linux x64 worker before its first local album-recovery move."""
import argparse
from email import policy
from email.parser import BytesParser
import hashlib
import json
import platform
from pathlib import Path
import re
import runpy
import subprocess
import tempfile


trial = runpy.run_path(str(Path(__file__).with_name("cold_album_membership.py")))
ASSET, FIRST, SECOND = (trial[key] for key in ("ASSET", "FIRST", "SECOND"))
KEY = trial["album"]["KEY"]
RECOVERY = trial["album"]["RECOVERY"]


class DuplicatePeer(trial["album"]["Peer"]):
    """Return the existing ID if the restarted worker resends the same photo."""

    def do_POST(self):
        if self.path != "/api/assets" or self.headers.get("x-api-key") != KEY:
            return super().do_POST()
        message = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + self.body())
        part, = [p for p in message.iter_parts() if p.get_param("name", header="content-disposition") == "assetData"]
        body = part.get_payload(decode=True)
        digest = hashlib.sha256(body).hexdigest()
        self.server.mutations.append(["POST", self.path, digest])
        if body != self.server.assets[ASSET]["bytes"] or part.get_filename() != "photo.jpg":
            return self.reply(400, {})
        return self.reply(200, {"id": ASSET, "status": "duplicate"})

    def do_PUT(self):
        if self.path != f"/api/albums/{FIRST}/assets" or self.headers.get("x-api-key") != KEY:
            return super().do_PUT()
        ids = json.loads(self.body()).get("ids")
        self.server.mutations.append(["PUT", self.path, ids])
        if ids != [ASSET]:
            return self.reply(400, {})
        self.server.assets[ASSET]["albums"].add(FIRST)
        return self.reply(200, [{"id": ASSET, "success": True}])


def interrupt(root, argv, env):
    # On Linux x86_64 the second C argument (mkdirat's leaf name) is in RSI.
    # Stop on entry, before the new recovery directory or relocated file exists.
    debugger = root / "interrupt.gdb"
    debugger.write_text("\n".join([
        "set confirm off", "set pagination off", "set debuginfod enabled off", "set auto-load off",
        "set startup-with-shell off", "set breakpoint pending on",
        f'break mkdirat if $_streq((char *) $rsi, "{RECOVERY}")', "run",
        'printf "Stopped before mkdirat: %s\\n", (char *) $rsi', "kill", "quit", "",
    ]), encoding="ascii")
    proc = subprocess.run(["gdb", "-q", "-nx", "-nh", "-batch", "-x", debugger, "--args", *argv, "scan"],
                          env=dict(env, LC_ALL="C", DEBUGINFOD_URLS=""), cwd=root, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=60)
    lines = proc.stdout.splitlines()
    assert proc.returncode == 0 and f"Stopped before mkdirat: {RECOVERY}" in lines, (proc.stdout, proc.stderr)
    assert any("Inferior" in line and "killed" in line for line in lines), lines
    return [line for line in lines if "Breakpoint" in line or "Stopped before mkdirat" in line or "killed" in line]


def scan(argv, env, root, peer):
    proc = subprocess.run([*argv, "scan"], env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=90)
    assert not proc.returncode, (proc.returncode, proc.stdout, proc.stderr)
    report = json.loads(proc.stdout)
    assert not any(report[k] for k in ("downloaded", "pending", "failed")), report
    return dict(report=report, state=trial["snapshot"](root), mutations=list(peer.mutations),
                memberships=sorted(peer.assets[ASSET]["albums"]), originalRequests=list(peer.originals))


def compare(worker, root, previous):
    with trial["receiver"](DuplicatePeer) as peer:
        argv, env = trial["prepare"](worker, root, peer)
        initial = trial["start"](argv, env, lambda r: r["downloaded"] == 2 and not r["failed"])
        before = trial["snapshot"](root)
        assert before["local"]["sha256"] == before["survivor"]["sha256"] == hashlib.sha256(trial["PHOTO"]).hexdigest()
        assert before["local"]["fileId"] != before["survivor"]["fileId"] and before["recovery"] is None
        assert all(row["id"] == ASSET and row["status"] == 0 for row in before["mappings"].values())
        peer.assets[ASSET]["albums"].remove(FIRST)
        trace = interrupt(root, argv, env)
        cut = trial["snapshot"](root)
        assert cut["local"] == before["local"] and cut["recovery"] is None and cut["clock"] == before["clock"]
        assert cut["survivor"] == before["survivor"] and cut["mappings"]["second"] == before["mappings"]["second"]
        assert peer.assets[ASSET]["albums"] == {SECOND} and not peer.mutations
        first = scan(argv, env, root, peer)
        state = first["state"]
        assert state["survivor"] == before["survivor"] and state["mappings"]["second"] == before["mappings"]["second"]
        if previous:
            assert cut["mappings"]["first"]["status"] == 1
            assert state["local"] == before["local"] and state["recovery"] is None and state["clock"] != before["clock"]
            assert state["mappings"]["first"]["id"] == ASSET and state["mappings"]["first"]["status"] == 0
            assert first["report"]["uploaded"] == 1 and set(first["memberships"]) == {FIRST, SECOND}
            assert first["mutations"] == [["POST", "/api/assets", before["local"]["sha256"]],
                                          ["PUT", f"/api/albums/{FIRST}/assets", [ASSET]]]
        else:
            assert state["local"] is None and state["recovery"] == before["local"], (
                "The first restart did not move the original file into recovery", first)
            assert state["clock"] == before["clock"]
            record = state["mappings"].get("first")
            assert record is None or (record["id"] == ASSET and record["status"] == 1)
            assert first["report"]["uploaded"] == 0 and first["memberships"] == [SECOND] and not first["mutations"]
        again = scan(argv, env, root, peer)
        assert again["state"] == state and again["report"]["uploaded"] == 0
        assert again["memberships"] == first["memberships"] and again["mutations"] == first["mutations"]
        assert again["originalRequests"] == first["originalRequests"] and not peer.assets[ASSET]["trashed"]
        return dict(previous=previous, assetId=ASSET, firstAlbumId=FIRST, survivorAlbumId=SECOND,
                    trace=trace, before=before, initial=initial, afterKill=cut, nextStart=first, secondStart=again)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--previous", action="store_true", help="require the old duplicate upload and reassignment")
    parser.add_argument("--temp-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("this debugger observation requires native Linux x64")
    worker = args.worker.resolve(strict=True)
    identity = trial["worker_identity"](worker)
    assert re.fullmatch(r"[a-f0-9]{40}", identity["sourceRevision"])
    manifest = (worker.parent / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    assert f"{identity['workerSha256']}  {worker.name}" in manifest
    revision_digest = hashlib.sha256((worker.parent / "REVISION.txt").read_bytes()).hexdigest()
    assert f"{revision_digest}  REVISION.txt" in manifest
    with tempfile.TemporaryDirectory(prefix="ifw-album-interruption-", dir=args.temp_root) as tmp:
        result = compare(worker, Path(tmp).resolve(), args.previous)
    args.output.write_text(json.dumps(dict(worker=identity, **result), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
