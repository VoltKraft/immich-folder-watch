"""Observe an ordinary sync worker when an already downloaded Immich asset returns 404."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import tempfile
import threading

overlap = runpy.run_path(str(Path(__file__).with_name("overlap_delete.py")))
ASSET = "purged-id"
ALBUM = "album-one"


class Peer(overlap["flow"]["Peer"]):
    def reply(self, code, value):
        if self.path == "/api/search/metadata" and code == 200:
            page = value["assets"]
            self.server.pages.append(([item["id"] for item in page["items"]], page.get("nextPage")))
        elif self.path == f"/api/assets/{ASSET}":
            self.server.details_status.append(code)
        if self.command in ("DELETE", "PATCH", "PUT") or (self.command == "POST" and self.path != "/api/search/metadata"):
            self.server.mutations.append((self.command, self.path, code))
        return super().reply(code, value)


def stored(profile):
    uri = (profile / "active" / "sync-state.db").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        row, = db.execute("SELECT rowid, * FROM sync_entries")
        clock, = db.execute("SELECT * FROM sync_account_status")
        return dict(row), dict(clock)


def trial(worker, root, peer):
    media = root / "media"
    local = media / "photo.jpg"
    profile = root / "profile"
    source = overlap["source"](media, "sync", "One")
    asset = overlap["image"](local.name, ALBUM)
    peer.albums, peer.assets = {ALBUM: "One"}, {ASSET: asset}
    peer.broken = False
    peer.originals, peer.uploads, peer.details, peer.trash = [], [], [], []
    peer.pages, peer.details_status, peer.mutations = [], [], []
    peer.finish_download = threading.Event()
    with overlap["watching"](worker, root, peer, [source]) as observe:
        observe(lambda r: r["downloaded"] == 1 and not r["failed"], "initial download from the named album")
        before, clock = stored(profile)
        identity = local.stat()
        assert before["asset_id"] == ASSET and before["direction"] == 1 and before["status"] == 0
        assert peer.originals == [ASSET] and ([ASSET], None) in peer.pages and local.read_bytes() == asset["bytes"]
        # A purge while the worker was between scans leaves no observable trashed asset.
        peer.assets = {}
        failed = observe(lambda r: r["failed"] and any("404" in e for e in r["errors"]), "missing asset detail")
        assert failed["uploaded"] == failed["downloaded"] == 0
        assert ([], None) in peer.pages and 404 in peer.details_status
        assert stored(profile) == (before, clock)
    assert stored(profile) == (before, clock)
    assert os.path.samestat(identity, local.stat()) and local.read_bytes() == asset["bytes"]
    assert not peer.assets and not peer.mutations and peer.originals == [ASSET]
    return {"assetId": ASSET, "albumId": ALBUM, "downloadedBeforePurge": 1, "completeEmptyAlbumPage": True,
            "assetLookupStatus": 404, "failedScanCount": failed["failed"], "serverMutations": peer.mutations,
            "sqliteRowId": before["rowid"], "completeMappingAndClockPreservedAfterStop": True,
            "sameLocalFile": True, "localOriginalSha256": hashlib.sha256(asset["bytes"]).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as work:
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            result = trial(worker, Path(work), peer)
        finally:
            peer.shutdown()
            thread.join()
    with worker.open("rb") as binary:
        result["workerSha256"] = hashlib.file_digest(binary, "sha256").hexdigest()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
