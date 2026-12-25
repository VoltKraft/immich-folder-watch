"""Replace the second photo's parent during a two-photo periodic upload on Linux."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accepted_clock import ClockPeer, FILENAME, KEY, ORIGINAL, digest, identity, invoke, running_peer, state
from upload_new_stop import monitoring, stop, wait_report


BEFORE = b"\xff\xd8old photo\xff\xd9"
AFTER = b"\xff\xd8new photo\xff\xd9"
NAME = "second.jpg"
STAMP = 1_700_000_000_000_000_000
CHANGED = "upload directory changed after inventory; local file retained"


class Peer(ClockPeer):
    expected_photos = ((FILENAME, ORIGINAL), (NAME, AFTER))


def trial(worker, home, peer, expected):
    media, profile, replacement = home / "media", home / "profile", home / "replacement"
    sub = media / "sub"
    sub.mkdir(parents=True)
    replacement.mkdir()
    # One recursive uploadAll root over the native watch limit forces periodic scans.
    for i in range(255):
        (media / f"empty-{i}").mkdir()
    first, second = media / FILENAME, sub / NAME
    for path, data, stamp in ((first, ORIGINAL, STAMP), (second, BEFORE, STAMP + 10**9),
                              (replacement / NAME, AFTER, STAMP + 10**9)):
        path.write_bytes(data)
        os.utime(path, ns=(stamp, stamp))
    old, new = identity(second), identity(replacement / NAME)
    assert old[:2] != new[:2] and old[2] == new[2] and len(BEFORE) == len(AFTER)
    argv = [str(worker), "--profile", str(profile)]
    env = dict(HOME=str(home), XDG_DATA_HOME=str(home / "data"), XDG_CONFIG_HOME=str(home / "config"),
               NO_PROXY="127.0.0.1", LANG="C.UTF-8")
    draft = invoke(argv, env, "describe")
    draft["logging"]["level"] = "none"
    saved = invoke(argv, env, "save", dict(draft, apiKey=KEY, allowInsecureHttp=True,
                   serverUrl=f"http://127.0.0.1:{peer.server_port}/api", maxBatchSize=2,
                   transferOrder="oldestFirst", batchIntervalSeconds=1,
                   sources=[dict(path=str(media), mode="uploadAll", extensions=[".jpg"],
                                 includeSubdirectories=True, deleteAfterUpload=True)]))
    source, = saved["sources"]
    assert source["deleteAfterUpload"] and source["includeSubdirectories"] and source["mode"] == "uploadAll"
    assert saved["maxBatchSize"] == 2 and saved["transferOrder"] == "oldestFirst"
    scans = []
    with monitoring(argv, env) as (proc, reports):
        def read():
            report = wait_report(reports, lambda _: True)
            assert (report["nativeWatchSources"], report["periodicOnlySources"]) == (0, 1)
            scans.append({key: report[key] for key in ("uploaded", "failed", "pending", "unchanged")})
            return report

        try:
            initial = read()
            assert initial["pending"] == 2 and not initial["failed"]
            assert peer.received.wait(20) and [p["filename"] for p in peer.posts] == [FILENAME]
            assert identity(second) == old and first.read_bytes() == ORIGINAL
            sub.rename(home / "previous")
            replacement.rename(sub)
            assert identity(second) == new and not sub.samefile(home / "previous")
        finally:
            peer.release.set()
        batch = read()
        assert not first.exists() and batch["uploaded"] == (2 if expected == "immediate" else 1), scans
        if expected == "stalled":
            for report in (batch, read(), read()):
                assert report["failed"] == 1 and not report["pending"] and any(CHANGED in s for s in report["errors"])
            assert identity(second) == new and len(peer.posts) == 1
        else:
            assert not batch["failed"], scans
            if expected == "refreshed":
                assert batch["pending"] == 1
                for _ in range(5):
                    report = read()
                    assert not report["failed"], scans
                    if report["uploaded"]:
                        assert report["uploaded"] == 1 and not report["pending"]
                        break
                else:
                    raise AssertionError(scans)
            assert not second.exists() and len(peer.posts) == 2
        assert stop(proc) == 0
    database = profile / "active/sync-state.db"
    assert not state(database)["sync_entries"]
    restarted = invoke(argv, env, "scan")
    assert restarted["uploaded"] == int(expected == "stalled")
    assert not restarted["pending"] and not restarted["failed"] and not second.exists()
    assert identity(home / "previous" / NAME) == old and not state(database)["sync_entries"]
    ids = [digest(ORIGINAL), digest(AFTER)]
    assert peer.reads == ids and [p["id"] for p in peer.posts] == ids
    assert not peer.unexpected and not peer.assignments
    return dict(workerSha256=digest(worker.read_bytes()), expectation=expected, periodicOnlySources=1,
                scans=scans, uploadedAfterRestart=restarted["uploaded"], verifiedOriginals=ids)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect", choices=("refreshed", "immediate", "stalled"), default="refreshed")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux" or os.path.lexists(args.output):
        parser.error("Use Linux with assertions enabled and a new output file")
    os.umask(0o077)
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="ifw-parent-") as tmp, running_peer(0, KEY, handler=Peer) as peer:
        result = trial(worker, Path(tmp).resolve(), peer, args.expect)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
