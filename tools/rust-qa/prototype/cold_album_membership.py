"""Reopen two named album mirrors after an offline change to one membership."""
import argparse
import base64
from contextlib import closing, contextmanager
from email import policy
from email.parser import BytesParser
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
album = runpy.run_path(str(HERE / "album_unassign.py"))
watch = runpy.run_path(str(HERE / "upload_new_stop.py"))
FIRST = "990e07da-bafd-46f2-8e61-d408c2ac3633"
SECOND = "c57d474a-1148-4d54-9188-be30f52c011f"
RECREATED = "8936a90d-271d-48e8-90e7-9be7f00f676c"
ASSET = "afc16e7d-4594-4193-88bd-96d955c2c69a"
CONTROL = "ff1275ef-e1a2-4f61-b528-c0510998300d"
PHOTO = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYW"
    "ICwgIyYnKSopGR8tMC0oMCUoKSj/wAALCAADAAMBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACP/EABQQAQAAAAAAAAAA"
    "AAAAAAAAAAD/2gAIAQEAAD8AP7//2Q==")
CASES = ("removed", "uploaded-local", "same-bytes-replacement", "recreated-album", "legacy-profile",
         "incomplete-inventory", "restored-membership")


@contextmanager
def receiver(handler=album["Peer"]):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as peer:
        peer.albums = {FIRST: "One", SECOND: "Two"}
        peer.observed_asset = ASSET
        peer.assets = {ASSET: dict(name="photo.jpg", albums={FIRST, SECOND}, bytes=PHOTO, trashed=False)}
        peer.mutations, peer.details, peer.originals, peer.failed_pages = [], [], [], []
        peer.incomplete, peer.on_original, peer.after_comparison = None, None, None
        peer.wrong_detail = peer.hold_next_inventory = False
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def prepare(worker, root, peer):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"
    argv = [str(worker), "--profile", str(root / "profile")]
    sources = [album["source"](root / path, "sync", name) for path, name in (("first", "One"), ("second", "Two"))]
    def call(verb, draft=None):
        run = subprocess.run([*argv, verb], input=json.dumps(draft) if draft else None,
                             env=env, text=True, capture_output=True, timeout=30, check=True)
        return json.loads(run.stdout)
    draft = dict(call("describe"), apiKey=album["KEY"], serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                 allowInsecureHttp=True, batchIntervalSeconds=1, sources=sources)
    call("save", draft)
    return argv, env


def fingerprint(path):
    if not path.exists():
        return None
    st = path.stat()
    assert st.st_ino, f"No file identity for {path.name}"
    return dict(device=st.st_dev, fileId=str(st.st_ino), mtimeNs=str(st.st_mtime_ns),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def snapshot(root, dbpath=None):
    database = dbpath or root / "profile/active/sync-state.db"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("SELECT source_path, relative_path, asset_id, album_name, status, direction, rowid, "
                          "last_synchronized_at_utc FROM sync_entries ORDER BY source_path").fetchall()
        clocks = db.execute("SELECT last_successful_sync_utc FROM sync_account_status").fetchall()
    entries = {Path(path).name.lower(): dict(path=rel, id=aid, album=name, status=status,
                                             direction=direction, rowId=rid, synchronizedAt=when)
               for path, rel, aid, name, status, direction, rid, when in rows}
    assert len(entries) == len(rows) and len(clocks) == 1
    recovered = list((root / "first" / album["RECOVERY"]).glob("*/photo.jpg"))
    assert len(recovered) <= 1
    return dict(local=fingerprint(root / "first/photo.jpg"), survivor=fingerprint(root / "second/photo.jpg"),
                recovery=fingerprint(recovered[0]) if recovered else None, mappings=entries, clock=clocks[0][0])


def start(argv, env, predicate):
    with watch["monitoring"](argv, env) as (proc, reports):
        report = watch["wait_report"](reports, predicate, timeout=40)
        assert watch["stop"](proc) == 0, proc.stderr.read()
        return {"pid": proc.pid, **{key: report[key] for key in
                                    ("uploaded", "downloaded", "unchanged", "pending", "failed", "errors")}}


class FirstUploadPeer(album["Peer"]):
    def body(self):
        body = super().body()
        peer = self.server
        if self.path == "/api/search/metadata" and peer.accept_first_upload and ASSET in peer.assets:
            if FIRST in peer.assets[ASSET]["albums"] and FIRST in (json.loads(body).get("albumIds") or []):
                peer.inventory_after_assignment += 1
        return body

    def do_POST(self):
        peer = self.server
        if self.path != "/api/assets" or not peer.accept_first_upload or self.headers.get("x-api-key") != album["KEY"]:
            return super().do_POST()
        message = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + self.body())
        files = [p for p in message.iter_parts() if p.get_param("name", header="content-disposition") == "assetData"]
        if len(files) != 1 or ASSET in peer.assets:
            return self.reply(409, {})
        part = files[0]
        peer.assets[ASSET] = dict(name=part.get_filename(), bytes=part.get_payload(decode=True), albums=set(), trashed=False)
        peer.first_requests.append(["POST", self.path, ASSET])
        return self.reply(201, {"id": ASSET})

    def do_PUT(self):
        peer = self.server
        if (self.path != f"/api/albums/{FIRST}/assets" or not peer.accept_first_upload
                or self.headers.get("x-api-key") != album["KEY"]):
            return super().do_PUT()
        if ASSET not in peer.assets or json.loads(self.body()) != {"ids": [ASSET]}:
            return self.reply(400, {})
        peer.assets[ASSET]["albums"].add(FIRST)
        peer.first_requests.append(["PUT", self.path, ASSET])
        return self.reply(200, [{"id": ASSET, "success": True}])


def first_upload(argv, env, root, peer):
    local = root / "first/photo.jpg"
    local.write_bytes(PHOTO)
    original = fingerprint(local)
    with watch["monitoring"](argv, env) as (proc, reports):
        downloads = 0
        def uploaded(report):
            nonlocal downloads
            downloads += report["downloaded"]
            return report["uploaded"] > 0
        last = watch["wait_report"](reports, uploaded, timeout=40)
        assert watch["stop"](proc) == 0, proc.stderr.read()
        report = {"pid": proc.pid, **last, "downloaded": downloads}
    peer.accept_first_upload = False
    assert report["uploaded"] == report["downloaded"] == 1 and not report["failed"], report
    assert peer.first_requests == [["POST", "/api/assets", ASSET], ["PUT", f"/api/albums/{FIRST}/assets", ASSET]]
    assert peer.assets[ASSET] == dict(name="photo.jpg", bytes=PHOTO, albums={FIRST}, trashed=False)
    assert fingerprint(local) == original and peer.inventory_after_assignment == 0, (
        original, fingerprint(local), peer.inventory_after_assignment, report)
    return report


def run_case(worker, seed, case, root):
    uploaded = case in ("uploaded-local", "previous-uploaded")
    with receiver(FirstUploadPeer if uploaded else album["Peer"]) as peer:
        survivor_id, survivor_bytes = ASSET, PHOTO
        if uploaded:
            survivor_id = CONTROL
            # A JPEG comment gives the unrelated control its own Immich checksum.
            survivor_bytes = PHOTO[:2] + b"\xff\xfe\x00\x09Control" + PHOTO[2:]
            peer.assets = {CONTROL: dict(name="photo.jpg", bytes=survivor_bytes, albums={SECOND}, trashed=False)}
            peer.accept_first_upload, peer.first_requests, peer.inventory_after_assignment = True, [], 0
        argv, env = prepare(seed, root, peer)
        initial = first_upload(argv, env, root, peer) if uploaded else start(
            argv, env, lambda r: r["downloaded"] == 2 and r["failed"] == 0)
        before = snapshot(root)
        first_requests = list(peer.originals)
        assert first_requests == ([CONTROL] if uploaded else [ASSET, ASSET]), first_requests
        assert before["local"]["sha256"] == hashlib.sha256(PHOTO).hexdigest()
        assert before["survivor"]["sha256"] == hashlib.sha256(survivor_bytes).hexdigest()
        assert before["local"]["fileId"] != before["survivor"]["fileId"] and before["recovery"] is None
        for folder, title in (("first", "One"), ("second", "Two")):
            row = before["mappings"][folder]
            expected_id = ASSET if folder == "first" else survivor_id
            expected_direction = int(folder != "first" or not uploaded)
            assert (row["id"], row["album"], row["status"], row["direction"]) == (expected_id, title, 0, expected_direction)
        argv[0] = str(worker)
        peer.details.clear()
        peer.assets[ASSET]["albums"].remove(FIRST)
        local = root / "first/photo.jpg"
        # Retain both identities so an unlinked file number cannot be recycled.
        if case == "same-bytes-replacement":
            saved = local.stat()
            local.rename(root / "original.jpg")
            local.write_bytes(PHOTO)
            os.utime(local, ns=(saved.st_atime_ns, saved.st_mtime_ns))
        elif case == "recreated-album":
            del peer.albums[FIRST]
            peer.albums[RECREATED] = "One"
        elif case == "incomplete-inventory":
            peer.incomplete = FIRST
        elif case == "restored-membership":
            def restore():
                assert ASSET in peer.details, "Original requested before the missing membership was investigated"
                peer.assets[ASSET]["albums"].add(FIRST)
            peer.on_original = restore
        expected_file = fingerprint(local)
        removed = case in ("removed", "uploaded-local")
        def decided(report):
            return (not local.exists() and not report["failed"]) if removed else report["failed"]
        cold = start(argv, env, decided)
        cold_requests = peer.originals[len(first_requests):]
        after = snapshot(root)
        if case == "incomplete-inventory":
            assert peer.failed_pages and set(peer.failed_pages) == {FIRST}
            peer.incomplete = None
        if case == "restored-membership":
            assert peer.on_original is None and peer.assets[ASSET]["albums"] == {FIRST, SECOND}
        moved_after_restart = removed or case == "incomplete-inventory"
        def restarted(report):
            if moved_after_restart:
                return not local.exists() and not report["failed"]
            return not report["failed"] if case == "restored-membership" else report["failed"]
        later = start(argv, env, restarted)
        later_requests = peer.originals[len(first_requests) + len(cold_requests):]
        reopened = snapshot(root)
        for state, moved in ((after, removed), (reopened, moved_after_restart)):
            assert state["local"] == (None if moved else expected_file), state
            assert state["recovery"] == (before["local"] if moved else None), state
            assert state["clock"] == before["clock"] and state["survivor"] == before["survivor"], state
            assert state["mappings"]["second"] == before["mappings"]["second"], state
            if moved:
                assert state["mappings"]["first"]["status"] == 1 and state["mappings"]["first"]["id"] == ASSET
            else:
                assert state["mappings"] == before["mappings"], state
        assert all(r["uploaded"] == r["downloaded"] == 0 for r in (cold, later)), (cold, later)
        if removed:
            assert cold_requests and set(cold_requests) == {ASSET} and not later_requests
        assert not peer.mutations and not peer.assets[ASSET]["trashed"] and peer.assets[ASSET]["bytes"] == PHOTO
        memberships = set() if uploaded else ({FIRST, SECOND} if case == "restored-membership" else {SECOND})
        assert peer.assets[ASSET]["albums"] == memberships
        assert SECOND in peer.assets[survivor_id]["albums"] and peer.assets[survivor_id]["bytes"] == survivor_bytes
        if case == "same-bytes-replacement":
            assert fingerprint(root / "original.jpg") == before["local"] and expected_file["fileId"] != before["local"]["fileId"]
            assert expected_file["mtimeNs"] == before["local"]["mtimeNs"]
        result = dict(case=case, assetId=ASSET, before=before, after=after, reopened=reopened,
                      initialScan=initial, coldScan=cold, restartScan=later, remoteMutations=peer.mutations,
                      memberships=sorted(peer.assets[ASSET]["albums"]), failedInventoryPages=peer.failed_pages,
                      originalRequests=dict(initial=first_requests, cold=cold_requests, restart=later_requests),
                      albumsAfterChange=dict(peer.albums))
        if uploaded:
            result.update(initialMutations=peer.first_requests, survivorAssetId=CONTROL,
                          initialAlbumReadsAfterAssignment=peer.inventory_after_assignment)
        if case == "legacy-profile":
            peer.assets[ASSET]["albums"].add(FIRST)
            observed = start(argv, env, lambda r: not r["failed"] and r["unchanged"] == 2)
            assert snapshot(root) == before
            peer.assets[ASSET]["albums"].remove(FIRST)
            confirmed = start(argv, env, lambda r: not r["failed"] and not local.exists())
            upgraded = snapshot(root)
            assert upgraded["local"] is None and upgraded["recovery"] == before["local"]
            assert upgraded["survivor"] == before["survivor"] and upgraded["clock"] == before["clock"]
            assert upgraded["mappings"]["first"]["status"] == 1
            assert upgraded["mappings"]["second"] == before["mappings"]["second"]
            assert not peer.mutations and peer.assets[ASSET]["albums"] == {SECOND}
            assert all(r["uploaded"] == r["downloaded"] == 0 for r in (observed, confirmed))
            result["afterObservingRestoredMembership"] = dict(observed=observed, coldScan=confirmed, state=upgraded)
        return result


def worker_identity(worker):
    with worker.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(sourceRevision=(worker.parent / "REVISION.txt").read_text().strip(), workerSha256=digest)


def signed_reference(worker, root, sdk, package):
    helpers = runpy.run_path(str(HERE / "overlapping_uploads.py"))
    command, assemblies = helpers["compile_oracle"](sdk, package, root / "shipping-reader")
    class SignedPeer(album["Peer"]):
        body = helpers["Peer"].body
    with receiver(SignedPeer) as peer:
        _, env = prepare(worker, root, peer)
        database = root / "shipping.db"
        def watch_until(complete):
            with tempfile.TemporaryFile() as logs, subprocess.Popen(
                [*command, root / "profile/active/config.yaml", database],
                env=env, stdin=subprocess.PIPE, stdout=logs, stderr=logs, text=True,
            ) as proc:
                try:
                    deadline = time.monotonic() + 40
                    while time.monotonic() < deadline and proc.poll() is None:
                        if database.exists() and (root / "second/photo.jpg").exists():
                            state = snapshot(root, database)
                            if complete(state):
                                break
                        time.sleep(.05)
                    else:
                        logs.seek(0)
                        raise AssertionError(("Signed worker did not finish", proc.poll(), logs.read()[-2000:],
                                              peer.originals, peer.mutations))
                    proc.communicate("stop\n", timeout=15)
                    if proc.returncode:
                        logs.seek(0)
                        raise AssertionError(("Signed worker stop", proc.returncode, logs.read()[-2000:]))
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
            return snapshot(root, database)
        before = watch_until(lambda st: st["local"] and len(st["mappings"]) == 2)
        assert before["local"]["sha256"] == before["survivor"]["sha256"] == hashlib.sha256(PHOTO).hexdigest()
        assert all(row["id"] == ASSET and row["direction"] == 1 for row in before["mappings"].values())
        peer.assets[ASSET]["albums"].remove(FIRST)
        after = watch_until(lambda st: st["local"] is None and set(st["mappings"]) == {"second"})
        assert after["survivor"] == before["survivor"] and after["mappings"]["second"] == before["mappings"]["second"]
        assert after["clock"] == before["clock"] and peer.originals == [ASSET, ASSET]
        assert peer.assets[ASSET]["albums"] == {SECOND} and not peer.assets[ASSET]["trashed"] and not peer.mutations
        return dict(assemblies=assemblies, before=before, after=after, memberships=[SECOND],
                    originalRequests=peer.originals, remoteMutations=peer.mutations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--previous-worker", type=Path, required=True)
    parser.add_argument("--previous-only", action="store_true")
    parser.add_argument("--sdk", type=Path)
    parser.add_argument("--signed-package", type=Path)
    parser.add_argument("--temp-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error("--sdk and --signed-package must be supplied together")
    current = args.worker.resolve(strict=True)
    old = args.previous_worker.resolve(strict=True)
    result = dict(worker=worker_identity(current), previousWorker=worker_identity(old),
                  albumIds=dict(first=FIRST, survivor=SECOND), assetId=ASSET, cases={})
    controls = {"previous": "previous", "previous-uploaded": "previousUploaded"}
    for case in (*controls, *([] if args.previous_only else CASES)):
        seed = old if case == "legacy-profile" or case in controls else current
        worker = old if case in controls else current
        with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp:
            outcome = run_case(worker, seed, case, Path(tmp).resolve())
        if case in controls:
            result[controls[case]] = outcome
        else:
            result["cases"][case] = outcome
    if args.sdk:
        with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp:
            result["shipping"] = signed_reference(current, Path(tmp).resolve(), args.sdk.resolve(),
                                                  args.signed_package.resolve())
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
