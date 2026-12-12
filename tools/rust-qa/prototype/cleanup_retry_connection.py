"""Reopen a pending inbox cleanup while Immich briefly refuses its original."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from accepted_clock import ALBUM, FILENAME, KEY, ORIGINAL, ClockPeer, digest, identity, invoke, running_peer, state
from cleanup_retry import deny_directory_write
from upload_new_stop import monitoring, stop, wait_report


class BrieflyUnavailable(ClockPeer):
    def respond(self, status, payload):
        requests = self.server.original_statuses
        if self.command == "GET" and self.path.endswith("/original") and status == 200:
            assert payload == ORIGINAL
            if len(requests) == 1:
                status, payload = 503, {}
            requests.append(status)
        super().respond(status, payload)


@contextmanager
def serving():
    with running_peer(0, KEY, handler=BrieflyUnavailable) as peer:
        peer.original_statuses = []
        peer.release.set()
        yield peer


def trial(worker, area, peer, old, *, deny_delete=deny_directory_write):
    profile, inbox = area / "profile", area / "Inbox"
    inbox.mkdir(mode=0o700)
    photo = inbox / FILENAME
    photo.write_bytes(ORIGINAL)
    first_identity = identity(photo)
    asset = digest(ORIGINAL)
    database = profile / "active" / "sync-state.db"
    argv = [str(worker), "--profile", str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(area), XDG_CONFIG_HOME=str(area / "config"), XDG_DATA_HOME=str(area / "data"),
               NO_PROXY="127.0.0.1")
    draft = invoke(argv, env, "describe")
    draft.update(serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                 apiKey=KEY, maxAttempts=1, batchIntervalSeconds=120,
                 sources=[dict(path=str(inbox), mode="uploadAll", extensions=[".jpg"],
                               albumName=ALBUM, deleteAfterUpload=True)])
    invoke(argv, env, "save", draft)
    with deny_delete(photo):
        started = time.monotonic()
        one = subprocess.run([*argv, "scan"], env=env, capture_output=True, text=True, timeout=15)
        elapsed = time.monotonic() - started
        assert one.returncode == 1 and "scan ended with pending or failed files" in one.stderr, one.stderr
        first = json.loads(one.stdout)
        assert first["failed"] == 1 and any(str(photo) in msg for msg in first["errors"]), first
        assert first["uploaded"] == (0 if old else 1) and first["pending"] == 0, first
    saved = state(database)
    row, = saved["sync_entries"]
    clock, = saved["sync_account_status"]
    first_clock = clock["last_successful_sync_utc"]
    assert row["asset_id"] == asset and row["last_synchronized_at_utc"] == first_clock
    assert identity(photo) == first_identity and first["lastSuccessfulSync"] == (None if old else first_clock)
    # An existing uploadNew file needs the durable mapping to be eligible at startup.
    restored = invoke(argv, env, "describe")
    restored["sources"][0]["mode"] = "uploadNew"
    invoke(argv, env, "save", restored)
    with monitoring(argv, env) as (watcher, reports):
        failed_get = wait_report(reports, lambda r: r["failed"] == 1)
        assert failed_get["uploaded"] == 0 and failed_get["lastSuccessfulSync"] == first_clock
        assert any("503" in msg for msg in failed_get["errors"]), failed_get
        assert peer.original_statuses == [200, 503] and state(database) == saved
        assert peer.assignments == [asset] * (2 if old else 1)
        assert identity(photo) == first_identity
        wait_started = time.monotonic()
        if old:
            time.sleep(8)
            assert watcher.poll() is None and state(database) == saved and identity(photo) == first_identity
            assert peer.original_statuses == [200, 503]
            recovered = None
        else:
            recovered = wait_report(reports, lambda r: r["uploaded"] == 1 and r["failed"] == 0, timeout=18)
            assert not recovered["errors"] and not recovered["syncError"] and not photo.exists()
            assert peer.original_statuses == [200, 503, 200]
        wait_elapsed = time.monotonic() - wait_started
        stop(watcher)
    final = state(database)
    if not old:
        assert not final["sync_entries"]
        end_clock, = final["sync_account_status"]
        assert end_clock["last_successful_sync_utc"] == recovered["lastSuccessfulSync"] > first_clock
        quiet = invoke(argv, env, "scan")
        assert all(quiet[k] == 0 for k in ("uploaded", "failed", "pending"))
        assert quiet["lastSuccessfulSync"] == recovered["lastSuccessfulSync"]
    assert [p["httpStatus"] for p in peer.posts] == ([201, 200] if old else [201, 200, 200])
    assert peer.reads == [asset] * len(peer.posts)
    # The current worker only assigns a previously mapped file after verifying its original.
    assert peer.assignments == [asset] * 2
    assert set(peer.assets) == peer.members == {asset} and not peer.unexpected
    assert peer.assets[asset][0] == ORIGINAL
    return dict(workerSha256=digest(worker.read_bytes()), sourceModeAtRestart="uploadNew",
                maxAttempts=1, batchIntervalSeconds=120, oneShotSeconds=round(elapsed, 3),
                oneShot=first, originalStatuses=peer.original_statuses, posts=peer.posts,
                firstClock=first_clock, persistedWhileUnavailable=failed_get["lastSuccessfulSync"],
                watchingAfterRefusalSeconds=round(wait_elapsed, 3), recovered=recovered)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--old-package", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ifw-reopen-cleanup-") as directory, serving() as server:
        print(json.dumps(trial(args.worker.resolve(), Path(directory), server, args.old_package), indent=2))
