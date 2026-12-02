"""Check native filenames and independent downloads while a mirror has an unusable name."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile

from download_order import OrderedPeer, Session, asset
from duplicate_names import state


LITERAL = r"Roll One\Slide Two.jpg"


class FilenamePeer(OrderedPeer):
    def reply(self, status, value):
        if self.path == "/api/search/metadata" and status == 200:
            for row in value["assets"]["items"]:
                path = self.server.assets[row["id"]].get("originalPath")
                if path is not None:
                    del row["originalFileName"]
                    row["originalPath"] = path
        return super().reply(status, value)


def fallback(worker, home, peer):
    root = home / "mirror"
    session = Session(worker, home, peer, [root], selection=("One",))
    peer.assets = {"literal": asset("one", LITERAL, 2023), "regular": asset("one", "regular.jpg", 2024)}
    peer.assets["literal"]["originalPath"] = "/library/" + LITERAL
    windows = os.name == "nt"
    expected = ["regular"] if windows else ["literal", "regular"]
    first = session.call("scan", ok=not windows)[-1]
    assert sorted(peer.originals) == expected and first["downloaded"] == len(expected)
    assert bool(first["failed"]) == windows
    rows, clock = state(home / "profile")
    for key in expected:
        record = peer.assets[key]
        assert (root / record["name"]).read_bytes() == record["bytes"] and rows[record["name"]][1] == key
    assert len(rows) == len(expected) and not (root / "Slide Two.jpg").exists() and not (root / "Roll One").exists()
    peer.originals.clear()
    reopened = session.call("scan", ok=not windows)[-1]
    assert not peer.originals and not peer.uploads and reopened["downloaded"] == 0
    assert state(home / "profile") == (rows, clock)
    return {"originalPath": peer.assets["literal"]["originalPath"], "originals": expected,
            "mappings": rows, "reopened": reopened, "transferClock": clock}


def signed_linux(worker, home, peer, sdk, package):
    from overlapping_uploads import compile_oracle
    from shipping_download_retry import wait_for_rows

    session = Session(worker, home, peer, [home / "one"], selection=("One",))
    peer.assets = {"literal": asset("one", LITERAL, 2023), "regular": asset("one", "regular.jpg", 2024)}
    command, assemblies = compile_oracle(sdk, package, home / "shipping")
    database = home / "shipping.db"
    env = dict(session.env, HOME=str(home), XDG_CONFIG_HOME=str(home / "conf"), XDG_DATA_HOME=str(home / "data"))
    with subprocess.Popen([*command, home / "profile/active/config.yaml", database], env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            rows = wait_for_rows(peer, child, home, database, peer.assets)
            _, errors = child.communicate("stop\n", timeout=15)
            assert child.returncode == 0, errors
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    assert sorted(peer.originals) == ["literal", "regular"] and not peer.uploads
    root = home / "one"
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*.jpg")) == sorted((LITERAL, "regular.jpg"))
    assert not (root / "Roll One").exists()
    return {"signedAssemblies": assemblies, "originals": peer.originals, "mappings": rows}


def mirror(worker, home, peer, prior, new_album):
    root = home / "library"
    session = Session(worker, home, peer, [root], selection=("",))
    peer.assets = {"kept": asset("one", "already-here.jpg", 2020)}
    assert session.call("scan")[-1]["downloaded"] == 1
    kept = root / "One" / "already-here.jpg"
    initial = kept.stat()
    profile = home / "profile"
    old_rows, old_clock = state(profile)
    peer.originals.clear()
    assert not (root / "Two").exists()
    # This remote change would normally remove the matching local original.
    # Incomplete destination information must keep that original recoverable.
    peer.assets["kept"]["trashed"] = True
    album, other = ("two", "one") if new_album else ("one", "two")
    filename = "A" * 296 + ".jpg" if new_album else ".ifw-internal-test-photo.jpg"
    peer.assets.update({"reserved": asset(album, filename, 2021),
                        "sibling": asset(album, "ordinary.jpg", 2022),
                        "other": asset(other, "another-album.jpg", 2023)})
    first = session.call("scan", ok=False)[-1]
    if prior and new_album:
        assert first["failed"] and first["downloaded"] == 2, first
        assert not kept.exists() and peer.assets["kept"]["trashed"]
        assert sorted(peer.originals) == ["kept", "other", "sibling"] and peer.details == ["kept", "kept"]
        return {"first": first, "originals": peer.originals, "assetDetailRequests": peer.details,
                "localFilePresent": kept.exists(), "remoteInTrash": True}
    expected = [] if prior else ["sibling", "other"]
    assert first["failed"] and first["downloaded"] == len(expected), first
    assert sorted(peer.originals) == sorted(expected), peer.events
    rows, clock = state(profile)
    assert len(rows) == 1 + len(expected) and old_clock and clock
    assert {k: rows[k] for k in old_rows} == old_rows
    for key in expected:
        record = peer.assets[key]
        path = root / peer.albums[record["album"]] / record["name"]
        assert path.read_bytes() == record["bytes"] and rows[str(path.relative_to(root))][1] == key
    if not expected:
        assert clock == old_clock
    peer.originals.clear()
    reopened = session.call("scan", ok=False)[-1]
    assert reopened["failed"] and reopened["downloaded"] == reopened["uploaded"] == 0
    assert state(profile) == (rows, clock) and not peer.originals
    assert kept.read_bytes() == peer.assets["kept"]["bytes"] and os.path.samestat(initial, kept.stat())
    assert not any(entry.name == filename for entry in (root / peer.albums[album]).iterdir())
    assert not peer.details and not peer.trash and not peer.uploads
    # Restore the first album's membership and offer a usable name for the
    # reserved asset. The next complete scan can consume the same remote ID.
    peer.assets["kept"]["trashed"] = False
    peer.assets["reserved"]["name"] = "visible-now.jpg"
    recovered = session.call("scan")[-1]
    recovery_ids = sorted({"reserved", "sibling", "other"}.difference(expected))
    assert recovered["failed"] == 0 and recovered["downloaded"] == len(recovery_ids)
    assert sorted(peer.originals) == recovery_ids
    final_rows, final_clock = state(profile)
    assert sorted(row[1] for row in final_rows.values()) == sorted(peer.assets)
    assert all(final_rows[k] == row for k, row in rows.items())
    assert (root / peer.albums[album] / "visible-now.jpg").read_bytes() == peer.assets["reserved"]["bytes"]
    peer.originals.clear()
    assert session.call("scan")[-1]["unchanged"] == 4 and state(profile) == (final_rows, final_clock)
    assert not peer.originals and not peer.uploads and not peer.trash
    return {"first": first, "reopened": reopened, "originalsWhileIncomplete": expected, "recoveryOriginals": recovery_ids,
            "mappedIds": sorted(row[1] for row in rows.values()), "keptIdentity": [initial.st_dev, initial.st_ino],
            "transferClock": clock, "trashRequests": peer.trash, "assetDetailRequests": peer.details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--prior", action="store_true", help="Check the earlier behavior for the selected case")
    cases = parser.add_mutually_exclusive_group()
    cases.add_argument("--new-album", action="store_true", help="Offer a 300-byte filename before its album folder exists")
    cases.add_argument("--original-path", action="store_true", help="Read a Linux server path when originalFileName is absent")
    parser.add_argument("--sdk", type=Path, help="Run the signed Linux worker instead")
    parser.add_argument("--signed-package", type=Path)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package) or args.sdk and (args.prior or args.new_album or args.original_path):
        parser.error("Use --sdk and --signed-package together for the separate shipping trial")
    if args.original_path and args.prior:
        parser.error("--original-path exercises the native result on the current worker")
    worker = args.worker.resolve(strict=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), FilenamePeer) as peer, tempfile.TemporaryDirectory() as work:
        with ThreadPoolExecutor(max_workers=1) as pool:
            serving = pool.submit(peer.serve_forever)
            try:
                home = Path(work).resolve()
                if args.sdk:
                    result = signed_linux(worker, home, peer, args.sdk.resolve(), args.signed_package.resolve())
                elif args.original_path:
                    result = fallback(worker, home, peer)
                else:
                    result = mirror(worker, home, peer, args.prior, args.new_album)
            finally:
                peer.shutdown()
            serving.result()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
