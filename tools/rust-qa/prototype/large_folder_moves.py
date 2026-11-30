"""Rename a downloaded photo in a synchronized album after its 257th photo arrives."""
import argparse
from collections import Counter
from contextlib import closing
import email
from email import policy
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

flow = runpy.run_path(str(Path(__file__).with_name("sync_flow.py")))
watch = runpy.run_path(str(Path(__file__).with_name("upload_new_stop.py")))
ALBUM = flow["COLLECTION"]
TITLE = "Large Album"
BASE_COUNT = 256


def photo(index):
    return f"photo-{index:03d}"


def original(asset):
    return {"name": asset + ".jpg", "bytes": ("synthetic original " + asset).encode(),
            "album": ALBUM, "trashed": False}


class Peer(flow["Peer"]):
    def do_GET(self):
        if (self.headers.get("x-api-key") == flow["KEY"] and self.server.wrong_original
                and self.path == f"/api/assets/{self.server.wrong_original}/original"):
            asset = self.server.wrong_original
            self.server.withheld.append(asset)
            return self.reply(200, b"x" * len(self.server.assets[asset]["bytes"]))
        return super().do_GET()

    def do_POST(self):
        if self.headers.get("x-api-key") != flow["KEY"]:
            return self.reply(401, {})
        if self.path == "/api/search/metadata":
            query = json.loads(self.body())
            page, size = query["page"], query["size"]
            if not (page > 0 and size > 0 and (query.get("albumIds") == [ALBUM] or query.get("isNotInAlbum"))):
                return self.reply(400, {})
            chosen = None if query.get("isNotInAlbum") else ALBUM
            rows = [{"id": asset, "originalFileName": row["name"], "fileModifiedAt": flow["MODIFIED"],
                     "fileCreatedAt": flow["CREATED"]} for asset, row in self.server.assets.items()
                    if row["album"] == chosen and not row["trashed"]]
            start = (page - 1) * size
            self.server.pages.append((chosen, page))
            return self.reply(200, {"assets": {"items": rows[start:start + size],
                               "nextPage": str(page + 1) if start + size < len(rows) else None}})
        if self.path == "/api/assets":
            message = email.message_from_bytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + self.body(),
                policy=policy.default)
            part, = [p for p in message.iter_parts()
                     if p.get_param("name", header="content-disposition") == "assetData"]
            data = part.get_payload(decode=True)
            # Model a peer that deduplicates an uploaded original by exact bytes.
            found = next((key for key, row in self.server.assets.items() if row["bytes"] == data), None)
            asset = found or f"new-{len(self.server.assets)}"
            if not found:
                self.server.assets[asset] = {"name": part.get_filename(), "bytes": data,
                                             "album": None, "trashed": False}
            status = "duplicate" if found else "created"
            self.server.mutations.append(["POST", self.path, part.get_filename(), hashlib.sha256(data).hexdigest(),
                                          asset, status])
            return self.reply(200 if found else 201, {"id": asset, "status": status})
        self.server.mutations.append(["POST", self.path])
        return self.reply(400, {})

    def do_PUT(self):
        body = json.loads(self.body())
        self.server.mutations.append(["PUT", self.path, body])
        ids = body.get("ids", [])
        if (self.headers.get("x-api-key") != flow["KEY"] or self.path != f"/api/albums/{ALBUM}/assets"
                or not ids or any(asset not in self.server.assets for asset in ids)):
            return self.reply(400, {})
        for asset in ids:
            self.server.assets[asset]["album"] = ALBUM
        self.reply(200, [{"id": asset, "success": True} for asset in ids])

    def do_DELETE(self):
        body = json.loads(self.body())
        self.server.mutations.append(["DELETE", self.path, body])
        self.reply(409, {})

    def do_PATCH(self):
        self.server.mutations.append(["PATCH", self.path, json.loads(self.body())])
        self.reply(409, {})


def media_handles(pid, media):
    if not sys.platform.startswith("linux"):
        return None
    names = set()
    for entry in Path(f"/proc/{pid}/fd").iterdir():
        try:
            target = Path(os.readlink(entry))
        except FileNotFoundError:
            continue
        if target.parent == media and target.suffix == ".jpg":
            names.add(target.name)
    return names


def trial(worker, root, peer, guard_checks):
    profile, media = root / "profile", root / "media"
    media.mkdir()
    argv = [str(worker), "--profile", str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(action, value=None):
        proc = subprocess.run([*argv, action], env=env, input=json.dumps(value) if value else "",
                              text=True, encoding="utf-8", capture_output=True, check=True, timeout=30)
        return json.loads(proc.stdout)

    def mappings():
        with closing(sqlite3.connect(profile / "active" / "sync-state.db")) as db:
            return {name: (rowid, asset, album, direction, status) for name, rowid, asset, album, direction, status
                    in db.execute("SELECT relative_path,rowid,asset_id,album_name,direction,status FROM sync_entries")}

    call("save", dict(call("describe"), apiKey=flow["KEY"], serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                      allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                      fileReadyTimeoutSeconds=3, sources=[dict(path=str(media), mode="sync", albumName=TITLE,
                                                               extensions=[".jpg"])]))
    peer.albums = {ALBUM: TITLE}
    peer.assets = {photo(i): original(photo(i)) for i in range(BASE_COUNT)}
    peer.originals, peer.details, peer.pages, peer.mutations = [], [], [], []
    peer.wrong_original, peer.withheld = None, []
    with watch["monitoring"](argv, env) as (process, reports):
        def ready(count):
            return lambda r: not r["pending"] and not r["failed"] and len(mappings()) == count

        watch["wait_report"](reports, ready(BASE_COUNT), timeout=240)
        assert set(peer.originals) == set(peer.assets) and len(peer.originals) == BASE_COUNT
        assert (ALBUM, 2) in peer.pages
        tail = photo(BASE_COUNT)
        # Publish the new remote item after the same worker admitted the earlier album.
        peer.assets = dict(peer.assets, **{tail: original(tail)})
        watch["wait_report"](reports, ready(BASE_COUNT + 1), timeout=100)
        initial = mappings()
        assert len(peer.originals) == BASE_COUNT + 1 and not peer.mutations
        for asset, row in peer.assets.items():
            assert initial[row["name"]][1:] == (asset, TITLE, 1, 0)
            assert (media / row["name"]).read_bytes() == row["bytes"]

        def rename(asset, filename):
            name = peer.assets[asset]["name"]
            old, new = media / name, media / filename
            before = old.stat()
            held = media_handles(process.pid, media)
            mark = len(peer.mutations)
            page = len(peer.pages)
            body_reads = len(peer.originals)
            old.rename(new)
            after = new.stat()
            assert os.path.samestat(before, after) and not old.exists()
            # Allow readiness debounce and several full inventories. A refusal or duplicate
            # must remain visible in the observation even if this worker never relinks.
            started = time.monotonic()
            following = []
            while (len(following) < 3 or time.monotonic() - started < 4
                   or peer.pages[page:].count((ALBUM, 2)) < 2):
                assert time.monotonic() - started < 100, "expected independent complete album inventories"
                following.append(watch["wait_report"](reports, lambda r: True, timeout=80))
            current = mappings()
            related = {key: row for key, row in current.items() if key in (name, filename) or row[1] == asset}
            mutations = peer.mutations[mark:]
            data = new.read_bytes()
            equivalent = [key for key, row in peer.assets.items() if row["bytes"] == data]
            return dict(asset=asset, before=initial[name], after=related, newName=filename,
                        fileIdentityBefore=[before.st_dev, before.st_ino], fileIdentityAfter=[after.st_dev, after.st_ino],
                        sourceAbsent=not old.exists(), bytesMatch=data == original(asset)["bytes"],
                        sha256=hashlib.sha256(data).hexdigest(), remoteWithSameBytes=equivalent,
                        album=peer.assets[asset]["album"], trashed=peer.assets[asset]["trashed"],
                        handlesBefore=None if held is None else {"photos": len(held), "held": name in held},
                        searchPageTwoResponses=peer.pages[page:].count((ALBUM, 2)),
                        mutations=mutations, originalReads=dict(Counter(peer.originals[body_reads:])),
                        totalMappings=len(current), lastInventory={key: following[-1][key]
                        for key in ("uploaded", "downloaded", "unchanged", "pending", "failed", "errors")})

        control = rename(photo(0), "renamed-control.jpg")
        last = rename(tail, "renamed-tail.jpg")
        guards = {}
        if guard_checks:
            # Keep the SQLite row under its previous name while the server
            # returns a same-length body from the wrong original.
            old, new = media / last["newName"], media / "verified-again.jpg"
            expected = initial[original(tail)["name"]]
            mark = len(peer.mutations)
            peer.wrong_original = tail
            old.rename(new)
            watch["wait_report"](reports, lambda r: r["failed"] and peer.withheld, timeout=60)
            assert mappings()[old.name] == expected and new.name not in mappings()
            assert new.read_bytes() == original(tail)["bytes"] and not peer.mutations[mark:]
            guards["mismatchedOriginal"] = {"preservedRow": expected[0], "refusedReads": len(peer.withheld)}
            peer.wrong_original = None
            watch["wait_report"](reports, lambda r: mappings().get(new.name) == expected, timeout=60)
            assert old.name not in mappings() and not peer.mutations[mark:]

            # An independent copy has identical bytes and timestamps. Keep
            # the real object alive outside the source so even reusable file
            # numbers cannot accidentally match while checking this control.
            copy = root / "incoming.jpg"
            shutil.copy2(new, copy)
            saved = root / "original.jpg"
            new.rename(saved)
            copy.rename(old)
            assert not os.path.samestat(old.stat(), saved.stat())
            pages = len(peer.pages)
            watch["wait_report"](reports, lambda r: peer.pages[pages:].count((ALBUM, 2)) >= 3, timeout=60)
            rows = mappings()
            assert rows[new.name] == expected and rows.get(old.name, (None,))[0] != expected[0]
            assert old.read_bytes() == saved.read_bytes() == original(tail)["bytes"]
            assert not peer.assets[tail]["trashed"] and peer.assets[tail]["album"] == ALBUM
            assert all(m[0] != "DELETE" for m in peer.mutations[mark:])
            guards["identicalCopy"] = {"originalRow": rows[new.name][0],
                                       "copyRow": rows.get(old.name, (None,))[0]}
        final_rows = mappings()
        mutations_before_stop = list(peer.mutations)
        exit_code = watch["stop"](process)
        stderr = process.stderr.read()
        assert exit_code == 0 and flow["KEY"] not in stderr
        assert mappings() == final_rows and peer.mutations == mutations_before_stop
    return {"initialAlbumSize": len(initial), "ordinaryStopExit": exit_code, "control": control,
            "lastArrival": last, "guards": guards}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--guards", action="store_true", help="also exercise a changed server body and an independent local copy")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as root:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            result = trial(args.worker.resolve(), Path(root), peer, args.guards)
        finally:
            peer.shutdown()
            thread.join()
    print(json.dumps(result, indent=2), flush=True)
    for case in (result["control"], result["lastArrival"]):
        assert case["after"] == {case["newName"]: case["before"]}, "rename did not preserve the sole mapping"
        assert case["sourceAbsent"] and case["bytesMatch"] and case["remoteWithSameBytes"] == [case["asset"]]
        assert case["album"] == ALBUM and not case["trashed"] and not case["mutations"]
        assert case["totalMappings"] == result["initialAlbumSize"]
        assert case["lastInventory"]["failed"] == case["lastInventory"]["pending"] == 0
    if result["lastArrival"]["handlesBefore"] is not None:
        assert result["lastArrival"]["handlesBefore"] == {"photos": BASE_COUNT, "held": False}
    assert result["lastArrival"]["originalReads"] == {result["lastArrival"]["asset"]: 1}


if __name__ == "__main__":
    main()
