"""Exercise local and remote deletion decisions in one live, multi-source worker."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import queue
import runpy
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer

flow = runpy.run_path(str(Path(__file__).with_name("sync_flow.py")))
KEY = flow["KEY"]


class Peer(flow["Peer"]):
    def do_GET(self):
        if self.path == "/api/albums" and self.server.hold_next_inventory:
            if not self.server.resume_inventory.wait(15):
                return self.reply(503, {})
        if self.path == "/api/assets/delay/original" and self.headers.get("x-api-key") == KEY:
            self.server.download_started.set()
            if not self.server.finish_download.wait(15):
                return self.reply(503, {})
        super().do_GET()


def image(name, album):
    return {"name": name, "bytes": ("private original " + name).encode(), "album": album, "trashed": False}


def source(path, mode, album="", *, remove=False):
    path.mkdir(parents=True, exist_ok=True)
    return {"path": str(path), "mode": mode, "albumName": album, "extensions": [".jpg"],
            "includeSubdirectories": True, "deleteAfterUpload": remove}


@contextmanager
def watching(worker, home, peer, sources, *, expected_stop_error=None, checkpoint_run=None):
    args = [str(worker), "--profile", str(home / "profile")]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(action, draft=None):
        run = subprocess.run([*args, action], input=json.dumps(draft) if draft else None, capture_output=True,
                             text=True, env=env, timeout=20)
        assert run.returncode == 0, (action, run.stderr)
        return json.loads(run.stdout)

    draft = dict(call("describe"), serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                 apiKey=KEY, allowInsecureHttp=True, sources=sources, batchIntervalSeconds=1)
    call("save", draft)
    watch = [*args, "watch"]
    if checkpoint_run is not None:
        watch.append("--checkpoint")
    with subprocess.Popen(watch, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, env=env) as proc:
        reports = queue.Queue()

        def read():
            for line in proc.stdout:
                item = json.loads(line)
                if checkpoint_run is not None and "checkpoint" in item:
                    checkpoint_run.setdefault("receipts", []).append(item["checkpoint"])
                else:
                    reports.put(item)
            reports.put(None)

        reader = threading.Thread(target=read, daemon=True)
        reader.start()

        def observe(condition, name):
            deadline = time.monotonic() + 20
            last = None
            while time.monotonic() < deadline:
                try:
                    last = reports.get(timeout=max(.01, deadline - time.monotonic()))
                except queue.Empty:
                    break
                if last is None:
                    raise AssertionError(f"Worker ended during {name}: {proc.stderr.read()}")
                if condition(last):
                    return last
            raise AssertionError(f"No worker report for {name}: {last}")

        try:
            yield observe
        finally:
            peer.finish_download.set()
            if proc.poll() is None:
                proc.stdin.write("stop\n")
                proc.stdin.flush()
            try:
                status = proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise
            reader.join(timeout=3)
            diagnostic = proc.stderr.read()
            if checkpoint_run is not None:
                checkpoint_run["exitCode"] = status
            assert not reader.is_alive(), diagnostic
            if expected_stop_error is None:
                assert status == 0, (status, diagnostic)
            else:
                assert status == 1, (status, diagnostic)
                assert json.loads(diagnostic) == {"error": expected_stop_error}, diagnostic


def overlap(worker, root, peer):
    outer, inner = root / "inbox", root / "inbox" / "mirror"
    sources = [source(outer, "uploadAll", remove=True), source(inner, "sync", "One")]
    peer.assets = {"inner-original": image("original.jpg", "one")}
    local = inner / "original.jpg"
    original = peer.assets["inner-original"]["bytes"]
    with watching(worker, root, peer, sources) as observe:
        observe(lambda r: r["downloaded"] == 1, "download into the nested mirror")
        assert local.read_bytes() == original and not peer.uploads
        # A failed second metadata page leaves the inner source inventory incomplete.
        peer.broken = True
        for _ in range(3):
            observe(lambda r: r["failed"] > 0, "incomplete nested scan")
            assert not peer.uploads and local.is_file(), (
                f"Incomplete nested inventory allowed an outer upload or unlink: "
                f"uploads={len(peer.uploads)}, originalPresent={local.exists()}")
        assert local.read_bytes() == original and not peer.trash
        peer.broken = False
        observe(lambda r: not r["failed"], "restored nested inventory")
        probe = outer / "outer-only.jpg"
        control = b"unambiguous outer inbox upload"
        probe.write_bytes(control)
        observe(lambda r: r["uploaded"] == 1, "ordinary outer upload after recovery")
        assert not probe.exists() and peer.uploads == [control] and local.read_bytes() == original
    return {"incompletePasses": 3, "nestedOriginalPreserved": True, "outerOnlyUploadRemoved": True}


def changed_during_pull(worker, root, peer):
    first, second = root / "first", root / "second"
    sources = [source(first, "sync", "One"), source(second, "sync", "Two")]
    # The base peer accepts the normal trash method and body for this exact ID.
    peer.assets = {"local-id": image("old.jpg", "one")}
    original = peer.assets["local-id"]["bytes"]
    with watching(worker, root, peer, sources) as observe:
        observe(lambda r: r["downloaded"] == 1, "original file observation")
        old = first / "old.jpg"
        assert old.read_bytes() == original
        old.unlink()
        observe(lambda r: r["pending"] and not r["failed"], "first observed absence during debounce")
        assert not peer.trash
        # The later-source download starts after the first source has planned its deletion.
        peer.assets["delay"] = image("delay.jpg", "two")
        assert peer.download_started.wait(12), "Missing the second source download"
        copied = first / "copied.jpg"
        copied.write_bytes(original)
        peer.finish_download.set()
        result = observe(lambda r: r["downloaded"] == 1, "completed later-source download")
        assert not peer.trash and not peer.assets["local-id"]["trashed"], (
            f"An unsettled local copy allowed trash: {peer.trash}, worker={result}")
        assert copied.read_bytes() == original
        assert (second / "delay.jpg").read_bytes() == peer.assets["delay"]["bytes"]
        assert not old.exists()
        copied.unlink()
        observe(lambda _: peer.trash == ["local-id"], "authorized trash after the copy was withdrawn")
        assert peer.assets["local-id"]["trashed"] and not peer.uploads
    return {"concurrentCopyPreserved": True, "originalRetainedWhileUnsettled": True,
            "laterDownloadCompleted": True, "authorizedTrashAfterWithdrawal": True}


def reoccupied_during_pull(worker, root, peer):
    first, second = root / "first", root / "second"
    sources = [source(first, "sync", "One"), source(second, "sync", "Two")]
    peer.assets = {"local-id": image("old.jpg", "one")}
    with watching(worker, root, peer, sources) as observe:
        observe(lambda r: r["downloaded"] == 1, "original downloaded")
        old, spare = first / "old.jpg", root / "spare.jpg"
        shutil.copy2(old, spare)
        assert not os.path.samestat(old.stat(), spare.stat())
        old.unlink()
        observe(lambda r: r["pending"] and not r["failed"], "first observed absence")
        peer.assets["delay"] = image("delay.jpg", "two")
        assert peer.download_started.wait(12), "Missing the second source download"
        spare.rename(old)
        peer.hold_next_inventory = True
        try:
            peer.finish_download.set()
            check = observe(lambda r: r["downloaded"] == 1, "completed later-source download")
            assert any("local filename changed during deletion check" in err for err in check["errors"]), check
            old.rename(spare)
        finally:
            peer.hold_next_inventory = False
            peer.resume_inventory.set()
        observed = []
        for _ in range(3):
            report = observe(lambda r: r["failed"] or peer.trash, "inventory after replacement was moved out")
            observed.append(report["failed"])
            assert not peer.trash, f"Soft-trashed the reoccupied original: {peer.trash}"
        assert spare.read_bytes() == peer.assets["local-id"]["bytes"] and not peer.uploads
        assert not peer.assets["local-id"]["trashed"]
    return {"observedReplacement": True, "completePassesAfterMove": len(observed), "survivingAsset": "local-id"}


def run_case(name, worker):
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as work:
        peer.albums = {"one": "One", "two": "Two"}
        peer.broken = False
        peer.download_started, peer.finish_download = threading.Event(), threading.Event()
        peer.hold_next_inventory = False
        peer.resume_inventory = threading.Event()
        peer.uploads, peer.originals, peer.details, peer.trash = [], [], [], []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            trial = {"overlap": overlap, "changed-during-pull": changed_during_pull,
                     "reoccupied-during-pull": reoccupied_during_pull}[name]
            return trial(worker, Path(work), peer)
        finally:
            peer.finish_download.set()
            peer.resume_inventory.set()
            peer.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    cases = ["overlap", "changed-during-pull", "reoccupied-during-pull"]
    parser.add_argument("--case", choices=cases)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with worker.open("rb") as binary:
        result = {"workerSha256": hashlib.file_digest(binary, "sha256").hexdigest()}
    failures = {}
    for name in ([args.case] if args.case else cases):
        try:
            result[name] = run_case(name, worker)
        except AssertionError as err:
            failures[name] = str(err)
    if failures:
        result["failures"] = failures
    print(json.dumps(result, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
