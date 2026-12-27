"""Compare Rust scans using raw and .NET-normalized lists with the signed filter's decisions."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from worker_flow import KEY, PHOTO, Peer


REFERENCE = "31a40ac3ed0303ddc57b1688ac4c08c45155154c8fa9dbf6478b79abafaaf8b3"
CASES = (
    (".jpg", "Média.JPG", []),
    (".jpg", "Äpfel.jpg", ["äPFEL.JPG"]),
    (".꟒", "photo.ꟓ", []),
    (".꟒", "photo.꟒", []),
    (".ƛ", "photo.Ƛ", []),
    (".jpg", "ꟓ.jpg", ["꟒.jpg"]),
    (".jpg", "ꟓ.jpg", ["꟒.jpg", "ꟓ.jpg"]),
)


def reference(data):
    if hashlib.sha256(data).hexdigest() != REFERENCE:
        raise ValueError("Expected the two signed 3.0.4 filter observations.")
    icu, invariant = map(json.loads, data.splitlines())
    for record, lower in [(icu, "ꟓƛƛ"), (invariant, "꟒ƛƛ")]:
        assert record["version"] == "10.0.12" and record["lower"] == lower
        assert [row["photo"] for row in record["answers"]] == [name for _, name, _ in CASES]
    # Invariant mode preserved both exclusions in the last case. ICU merged them.
    # Check all three inputs, since the two cases share the same photo name.
    assert [([ext], name, excluded) for ext, name, excluded in CASES] == [
        (row["Extensions"], row["photo"], row["ExcludeFileNames"]) for row in invariant["answers"]
    ]
    return {"icu": icu["answers"], "invariant": invariant["answers"]}


def selection(worker, home, name, extensions, exclusions):
    media, profile = home / "media", home / "profile"
    media.mkdir()
    env = {"PATH": "/usr/bin:/bin", "HOME": str(home), "LANG": "C.UTF-8", "NO_PROXY": "127.0.0.1"}

    def call(verb, draft=None):
        proc = subprocess.run([worker, "--profile", profile, verb], env=env, timeout=40,
                              input=json.dumps(draft) if draft is not None else "",
                              capture_output=True, encoding="utf-8", check=True)
        return json.loads(proc.stdout)

    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        thread = threading.Thread(target=peer.serve_forever, args=(0.02,))
        thread.start()
        try:
            source = dict(path=str(media), mode="uploadAll", extensions=extensions, excludeFileNames=exclusions)
            call("save", dict(call("describe"), sources=[source], apiKey=KEY, allowInsecureHttp=True,
                              serverUrl=f"http://127.0.0.1:{peer.server_port}/api"))
            saved, = call("describe")["sources"]
            photo = media / name
            photo.write_bytes(PHOTO)
            first, second = call("scan"), call("scan")
            assert photo.read_bytes() == PHOTO and not peer.rejected_key_requests
            assert all(scan["failed"] == scan["pending"] == 0 for scan in (first, second))
            assert first["uploaded"] == len(peer.uploads) == second["unchanged"]
            assert second["uploaded"] == 0 and peer.uploads in ([], [PHOTO])
            db = profile / "active/sync-state.db"
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
                rows = conn.execute("SELECT relative_path FROM sync_entries").fetchall()
            assert rows == ([(name,)] if peer.uploads else [])
            return dict(uploaded=bool(rows), extensions=saved["extensions"], exclusions=saved["excludeFileNames"])
        finally:
            peer.shutdown()
            thread.join()


def compare(worker, records):
    result = []
    for index, (extension, name, excluded) in enumerate(CASES):
        row = dict(photo=name, inputExtensions=[extension], inputExclusions=excluded)
        with tempfile.TemporaryDirectory() as work:
            row["original"] = selection(worker, Path(work), name, [extension], excluded)
        for mode, observations in records.items():
            ref = observations[index]
            with tempfile.TemporaryDirectory() as work:
                normalized = selection(worker, Path(work), name, ref["Extensions"], ref["ExcludeFileNames"])
            row[mode] = dict(reference=ref["match"], inputExtensions=ref["Extensions"],
                             inputExclusions=ref["ExcludeFileNames"], normalized=normalized,
                             originalDiffers=row["original"]["uploaded"] != ref["match"],
                             normalizedDiffers=normalized["uploaded"] != ref["match"])
        result.append(row)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    if not __debug__ or os.getuid() == 0 or {n for _, n in socket.if_nameindex()} != {"lo"}:
        parser.error("Use an isolated Linux network namespace as an ordinary user with assertions enabled.")
    worker = args.worker.resolve(strict=True)
    records = reference(args.observations.read_bytes())
    print(json.dumps(dict(workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                          referenceSha256=REFERENCE, cases=compare(worker, records)), indent=2))


if __name__ == "__main__":
    main()
