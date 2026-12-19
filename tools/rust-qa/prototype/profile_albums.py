"""Protect private profiles during album sync, queued uploads and watcher shutdown."""
import argparse
from contextlib import closing
import hashlib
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
from profile_media import environment
from sync_flow import EXISTING, KEY, Peer
from upload_new_stop import monitoring, stop, wait_report


CASES = ("profile", "stage", "during-download", "new-local", "queued", "queued-root", "queued-parent", "shutdown")
STAGE = "ifw-import-1234-5678"
MARKER = b"Immich Folder Watch private Rust prototype profile v1\n"


class AlbumPeer(Peer):
    def do_POST(self):
        if self.path == "/api/assets" and self.server.arrival:
            action, self.server.arrival = self.server.arrival, None
            action()
        return super().do_POST()

    def do_GET(self):
        if self.path == "/api/assets/target/original" and self.server.arrival:
            action, self.server.arrival = self.server.arrival, None
            action()
        return super().do_GET()


def snapshot(folder):
    return {p.relative_to(folder): (p.stat().st_ino, p.read_bytes() if p.is_file() else None)
            for p in [folder, *folder.rglob("*")]}


def trial(worker, home, peer, case):
    media, profile, private = home / "media", home / "watcher", home / "independent"
    media.mkdir()
    env = environment(home)
    argv = [worker, "--profile", profile]

    def call(command, draft=None, *, allow_failure=False, selection=profile):
        result = subprocess.run([worker, "--profile", selection, command], env=env, text=True,
                                input=json.dumps(draft) if draft else "", capture_output=True, timeout=30)
        assert KEY not in result.stdout + result.stderr
        assert result.returncode == 0 or (allow_failure and result.returncode == 1), result.stderr
        if result.returncode and not result.stdout:
            assert "separate directories" in json.loads(result.stderr)["error"], result.stderr
            return None
        return json.loads(result.stdout)

    def rows():
        db = profile / "active/sync-state.db"
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as cx:
            records = cx.execute("SELECT asset_id, relative_path, status FROM sync_entries").fetchall()
            mappings = {asset: (Path(path), status) for asset, path, status in records}
            assert len(mappings) == len(records)
            return mappings

    peer.details, peer.originals, peer.uploads, peer.trash = [], [], [], []
    peer.creates, peer.renames, peer.removals = [], [], []
    peer.broken, peer.arrival = False, None
    peer.albums, peer.assets = {}, {}
    if case in ("queued", "queued-root", "queued-parent"):
        # A copied profile can gain its marker after inventory. Finish copying
        # the marker during the preceding file's multipart request.
        folder = media / "copy" if case == "queued" else media
        (folder / "active").mkdir(parents=True)
        watch = folder / "active" if case == "queued-parent" else media
        settings = folder / "active/config.yaml"
        original = b"logging: {target: journald}\n"
        settings.write_bytes(original)
        os.utime(settings, (1500000000, 1500000000))
        before = settings.stat()
        marker = folder / "prototype-v1"
        sibling = watch / "ordinary.yaml"
        other = b"ordinary: true\n"
        sibling.write_bytes(other)
        call("save", dict(call("describe"), apiKey=KEY, allowInsecureHttp=True,
                          serverUrl=f"http://127.0.0.1:{peer.server_port}/api", batchIntervalSeconds=1,
                          transferOrder="newestFirst",
                          sources=[dict(path=str(watch), mode="uploadAll", extensions=[".yaml"],
                                        includeSubdirectories=True, deleteAfterUpload=True)]))
        peer.arrival = lambda: marker.write_bytes(MARKER)
        call("scan", allow_failure=True)
        assert marker.read_bytes() == MARKER and peer.uploads == [other], case
        assert os.path.samestat(before, settings.stat()) and settings.read_bytes() == original
        assert all(path == Path("ordinary.yaml") for path, _ in rows().values())
        return dict(case=case, protected=True, privateUploads=0)

    if case == "shutdown":
        # A profile conflict in one source ends the watcher. Keep the final
        # arrival in an independent uploadNew inbox across that shutdown.
        inbox = home / "inbox"
        inbox.mkdir()
        (media / "active").mkdir()
        call("save", dict(call("describe"), apiKey=KEY, allowInsecureHttp=True,
                          serverUrl=f"http://127.0.0.1:{peer.server_port}/api", batchIntervalSeconds=1,
                          sources=[dict(path=str(media), mode="uploadAll", extensions=[".yaml"],
                                        includeSubdirectories=True, deleteAfterUpload=True),
                                   dict(path=str(inbox), mode="uploadNew", extensions=[".jpg"])]))
        with monitoring(argv, env) as (proc, reports):
            wait_report(reports, lambda r: not r["pending"] and not r["failed"])
            marker = media / "prototype-v1"
            marker.write_bytes(MARKER)
            arrival = inbox / "arrival.jpg"
            arrival.write_bytes(EXISTING)
            assert proc.wait(timeout=15) == 1
            error = proc.stderr.read()
            assert KEY not in error and "separate directories" in json.loads(error)["error"], error
        assert not peer.uploads and not rows()
        marker.rename(home / "retired-marker")
        resume = call("scan")
        assert resume["uploaded"] == 1 and not resume["failed"], resume
        assert not call("scan")["uploaded"] and peer.uploads == [EXISTING]
        assert rows() == {"local-id": (Path("arrival.jpg"), 0)} and arrival.read_bytes() == EXISTING
        return dict(case=case, resumedUploads=1, repeatedTransfers=0)

    call("describe", selection=private)
    call("save", dict(call("describe"), apiKey=KEY, allowInsecureHttp=True,
                      serverUrl=f"http://127.0.0.1:{peer.server_port}/api", batchIntervalSeconds=1,
                      sources=[dict(path=str(media), mode="sync", albumName="", extensions=[".jpg"])]))

    title = STAGE if case == "stage" else "Summer"
    destination = media / title
    if case == "new-local":
        # A newly observed first-level directory normally creates an owned album.
        with monitoring(argv, env) as (proc, reports):
            wait_report(reports, lambda r: not r["pending"] and not r["failed"])
            before = snapshot(private)
            private.rename(destination)
            (media / STAGE).mkdir()
            reads = peer.album_reads
            wait_report(reports, lambda _: peer.album_reads >= reads + 3)
            assert stop(proc) == 0, proc.stderr.read()
        assert not peer.creates and not peer.albums, peer.albums
        assert snapshot(destination) == before and not rows()
        destination.rename(private)
        (media / STAGE).rmdir()
    else:
        peer.albums["album"] = title
        peer.assets["target"] = dict(name="remote.jpg", bytes=EXISTING, album="album", trashed=False)
        if case == "during-download":
            # The worker has already selected the parent and opened a private
            # download stage. Supply the profile before releasing the HTTP body.
            before = snapshot(private)

            def arrive():
                for entry in list(private.iterdir()):
                    entry.rename(destination / entry.name)

            peer.arrival = arrive
        else:
            if case == "stage":
                # The importer has not published its marker or registry entry.
                destination.mkdir()
                (destination / "active").mkdir()
                (destination / "active/config.yaml").write_bytes(b"logging: {target: journald}\n")
            else:
                private.rename(destination)
            before = snapshot(destination)
        result = call("scan", allow_failure=True)
        assert not (destination / "remote.jpg").exists() and not rows(), (case, result)
        assert result is None or (not result["uploaded"] and not result["downloaded"])
        if case == "during-download":
            assert peer.arrival is None and peer.originals == ["target"]
            after = snapshot(destination)
            # The existing destination can retain its empty internal container.
            assert all(after.get(name) == saved for name, saved in before.items() if name != Path("."))
        else:
            assert snapshot(destination) == before and not peer.originals
        destination.rename(home / "preserved")

    # Resolve any reserved name. An unrelated album and the formerly
    # conflicting album must both download once and survive another start.
    peer.albums.update(album="Summer", other="Summer pictures")
    peer.assets.update(target=dict(name="remote.jpg", bytes=EXISTING, album="album", trashed=False),
                       sibling=dict(name="other.jpg", bytes=b"another photo", album="other", trashed=False))
    count = len(peer.originals)
    ready = call("scan")
    assert ready["downloaded"] == 2 and not ready["failed"] and not ready["uploaded"], ready
    expected = {"target": (Path("Summer/remote.jpg"), 0), "sibling": (Path("Summer pictures/other.jpg"), 0)}
    assert rows() == expected
    again = call("scan")
    assert not any(again[k] for k in ("downloaded", "uploaded", "failed", "pending")), again
    assert rows() == expected and sorted(peer.originals[count:]) == ["sibling", "target"]
    assert all((media / path).read_bytes() == peer.assets[asset]["bytes"] for asset, (path, _) in expected.items())
    assert not any((peer.uploads, peer.trash, peer.creates, peer.renames, peer.removals))
    return dict(case=case, protected=True, downloadsAfterResolution=2, repeatedTransfers=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with worker.open("rb") as binary:
        digest = hashlib.file_digest(binary, "sha256").hexdigest()
    cases = []
    for case in [args.case] if args.case else CASES:
        with tempfile.TemporaryDirectory() as home, ThreadingHTTPServer(("127.0.0.1", 0), AlbumPeer) as peer:
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                cases.append(trial(worker, Path(home).resolve(), peer, case))
            finally:
                peer.shutdown()
                thread.join()
    with worker.open("rb") as binary:
        assert digest == hashlib.file_digest(binary, "sha256").hexdigest(), "worker changed during test"
    print(json.dumps(dict(workerSha256=digest, cases=cases), indent=2))


if __name__ == "__main__":
    main()
