"""Preserve an uploadNew edit while its recursive source cannot finish inventory.

Run with python3 -IB and an extracted worker. Each case uses a private
profile and a loopback peer. The 0e273981 worker assigned the older asset
to the overlapping album and skipped the edit even after recovery.
"""
import argparse
from contextlib import closing, contextmanager
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from upload_new_mapping_edits import MappingPeer, QUERY, STAMP, digest, watch, write


CASES = ("owner-first", "album-first")


@contextmanager
def incomplete_tree(media):
    # Even one-letter components exceed MAX_PATH in a normal NTFS guest profile.
    root = Path("\\\\?\\" + str(media.resolve())) if os.name == "nt" else media
    directory = root
    try:
        for _ in range(129):
            child = directory / "d"
            child.mkdir()
            directory = child
        yield
    finally:
        while directory != root:
            directory.rmdir()
            directory = directory.parent


def trial(worker, area, peer, case):
    media = area / "media"
    other = area / "other"
    media.mkdir()
    other.mkdir()
    baseline = media / "baseline.jpg"
    baseline.write_bytes(b"offline")
    path = media / "live.jpg"
    control = other / "new.jpg"
    profile = area / "profile"
    db = profile / "active/sync-state.db"
    argv = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(area), NO_PROXY="127.0.0.1")

    def call(verb, draft=None, *, status=0):
        run = subprocess.run([*argv, verb], env=env, input=json.dumps(draft) if draft else "",
                             text=True, encoding="utf-8", capture_output=True, timeout=30)
        assert run.returncode == status, (verb, run.returncode, run.stdout, run.stderr)
        return json.loads(run.stdout)

    def rows():
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as reader:
            return reader.execute(QUERY).fetchall()

    def scan(status):
        report = call("scan", status=status)
        return dict(uploaded=report["uploaded"], failed=report["failed"], pending=report["pending"],
                    downloaded=report["downloaded"], errors=report["errors"], mappings=rows(),
                    assignments=list(peer.assignments),
                    received=[(code, body.decode("ascii")) for code, body in peer.receipts])

    draft = dict(call("describe"), apiKey=watch.flow["KEY"], allowInsecureHttp=True,
                 serverUrl=f"http://127.0.0.1:{peer.server_port}/api", batchIntervalSeconds=1,
                 sources=[dict(path=str(media), mode="uploadNew", includeSubdirectories=True, extensions=[".jpg"])])
    source, = call("save", draft)["sources"]
    assert source["includeSubdirectories"] and not source["albumName"] and not source["deleteAfterUpload"]
    with watch.monitoring(argv, env) as (proc, reports):
        initial = watch.wait_report(reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not initial["failed"] and not peer.receipts
        write(path, b"prev", STAMP)
        watch.wait_report(reports, lambda r: r["uploaded"] == 1 and not r["pending"])
        previous = rows()
        assert len(previous) == 1 and previous[0][:5] == (path.name, digest(b"prev"), 0, 0, "")
        before = path.stat()
        write(path, b"sent", STAMP + 2)
        assert peer.received.wait(20) and peer.receipts == [(201, b"prev"), (201, b"sent")]
        assert rows() == previous and path.read_bytes() == b"sent"
        write(path, b"edit", STAMP)
        after = path.stat()
        assert os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns
        assert before.st_size == after.st_size and path.read_bytes() == b"edit"
        proc.stdin.write("stop\n")
        proc.stdin.flush()
        peer.release.set()
        status = proc.wait(timeout=25)
        assert status == 0, (status, proc.stderr.read())
    assert rows() == previous and not peer.assignments
    draft = call("describe")
    assert draft["sources"] == [source]
    album = dict(source, includeSubdirectories=False, albumName="A")
    draft["sources"].insert(1 if case == "owner-first" else 0, album)
    draft["sources"].append(dict(source, path=str(other), mode="uploadAll", includeSubdirectories=False))
    assert call("save", draft)["sources"] == draft["sources"]
    assert call("describe")["sources"] == draft["sources"] and rows() == previous

    # Keep an unrelated transfer eligible throughout the incomplete scan.
    write(control, b"free", STAMP + 3)
    with incomplete_tree(media):
        partial = scan(1)
        assert any("watch tree exceeds 128 levels" in e for e in partial["errors"]), partial
    recovered, repeated = scan(0), scan(0)
    sent = [(201, "prev"), (201, "sent"), (201, "free")]
    free = (control.name, digest(b"free"), 0, 0, "")
    passed = partial["uploaded"] == 1 and partial["received"] == sent and not partial["assignments"]
    partial_rows = partial["mappings"]
    passed &= len(partial_rows) == 2 and partial_rows[0] == previous[0] and partial_rows[1][:5] == free
    for record, count in ((recovered, 1), (repeated, 0)):
        assert not (record["failed"] or record["pending"] or record["downloaded"]), record
        passed &= record["uploaded"] == count and record["received"] == sent + [(201, "edit")]
        passed &= set(record["assignments"]) == {("one", digest(b"edit"))}
        passed &= [r[:4] for r in record["mappings"]] == [(path.name, digest(b"edit"), 0, 0), free[:4]]
    assert path.read_bytes() == b"edit" and baseline.read_bytes() == b"offline" and control.read_bytes() == b"free"
    return dict(passed=passed, nativeWatchSources=initial["nativeWatchSources"],
                periodicOnlySources=initial["periodicOnlySources"], stopExit=status, previous=previous,
                scans=[partial, recovered, repeated])


def run(worker, cases=CASES, *, root=None):
    if not __debug__:
        raise ValueError("The uploadNew observer requires enabled assertions.")
    results = dict(workerSha256=digest(worker.read_bytes()), cases={})
    for case in cases:
        with ThreadingHTTPServer(("127.0.0.1", 0), MappingPeer) as peer, tempfile.TemporaryDirectory(dir=root) as work:
            peer.receipts, peer.assignments, peer.reject = [], [], threading.Event()
            peer.received, peer.release = threading.Event(), threading.Event()
            server = threading.Thread(target=peer.serve_forever)
            server.start()
            try:
                results["cases"][case] = trial(worker, Path(work), peer, case)
            finally:
                peer.release.set()
                peer.shutdown()
                server.join()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    result = run(args.worker.resolve(strict=True), [args.case] if args.case else CASES)
    print(json.dumps(result, indent=2))
    missed = [case for case, evidence in result["cases"].items() if not evidence["passed"]]
    if missed:
        sys.exit("Upload or mapping mismatch in " + ", ".join(missed))


if __name__ == "__main__":
    main()
