"""Verify album membership before removing a replacement from two upload inboxes."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from accepted_clock import FILENAME, KEY, ORIGINAL, ClockPeer, digest, identity, invoke, running_peer, state
from cleanup_retry import REPLACEMENT, deny_directory_write


class AlbumPeer(ClockPeer):
    expected_photos = ((FILENAME, ORIGINAL), (FILENAME, REPLACEMENT))

    def request(self):
        peer = self.server
        if self.headers.get("x-api-key") != peer.key:
            return self.respond(401, {})
        if self.command == "GET" and self.path == "/api/albums":
            return self.respond(200, [dict(id=name.lower(), albumName=name) for name in peer.albums])
        for album, members in peer.albums.items():
            if self.command == "PUT" and self.path == f"/api/albums/{album.lower()}/assets":
                asset, = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["ids"]
                assert asset in peer.assets
                denied = album == "Child" and asset == digest(REPLACEMENT) and peer.refuse_new
                peer.attempts.append(dict(album=album, asset=asset, accepted=not denied))
                if denied:
                    return self.respond(403, {})
                members.add(asset)
                return self.respond(200, [dict(id=asset, success=True)])
        return super().request()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = request


def trial(worker, area, *, old=False):
    area.mkdir(parents=True, exist_ok=True)
    profile, parent = area / "profile", area / "Parent"
    child = parent / "Child"
    child.mkdir(parents=True)
    photo, previous = child / FILENAME, area / "retained.jpg"
    photo.write_bytes(ORIGINAL)
    initial = identity(photo)
    old_id, new_id = digest(ORIGINAL), digest(REPLACEMENT)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"
    argv = [str(worker.resolve()), "--profile", str(profile)]
    db = profile / "active" / "sync-state.db"
    with running_peer(0, KEY, handler=AlbumPeer) as peer:
        peer.release.set()
        peer.albums, peer.attempts, peer.refuse_new = {"Parent": set(), "Child": set()}, [], True
        sources = [dict(path=str(folder), albumName=folder.name, mode="uploadAll", extensions=[".jpg"],
                        includeSubdirectories=folder == parent, deleteAfterUpload=False) for folder in (parent, child)]
        draft = invoke(argv, env, "describe")
        invoke(argv, env, "save", dict(draft, sources=sources, apiKey=KEY, allowInsecureHttp=True,
               serverUrl=f"http://127.0.0.1:{peer.server_port}/api", maxAttempts=1, batchIntervalSeconds=1))
        assert invoke(argv, env, "scan")["uploaded"] == 1
        saved = state(db)
        row, = saved["sync_entries"]
        assert row["asset_id"] == old_id and peer.albums == {"Parent": {old_id}, "Child": set()}
        draft = invoke(argv, env, "describe")
        for source in draft["sources"]:
            source["deleteAfterUpload"] = True
        invoke(argv, env, "save", draft)
        photo.rename(previous)
        photo.write_bytes(REPLACEMENT)
        os.utime(photo, ns=(initial[2], initial[2]))
        replacement = identity(photo)
        assert len(ORIGINAL) == len(REPLACEMENT) and replacement[2] == initial[2] and replacement[:2] != initial[:2]
        run = subprocess.run([*argv, "scan"], env=env, text=True, capture_output=True, timeout=30)
        observed = json.loads(run.stdout)
        assert run.returncode == (0 if old else 1), (observed, run.stderr)
        if old:
            assert observed["uploaded"] == 1 and not photo.exists()
            assert peer.albums == {"Parent": {old_id, new_id}, "Child": {old_id}}
        else:
            assert observed["failed"] == 1 and observed["uploaded"] == 0
            assert identity(photo) == replacement and identity(previous) == initial
            assert state(db) == saved and peer.albums == {"Parent": {old_id, new_id}, "Child": set()}
            assert peer.attempts[-1] == dict(album="Child", asset=new_id, accepted=False)
            peer.refuse_new = False
            retry = invoke(argv, env, "scan")
            assert retry["uploaded"] == 1 and not retry["failed"]
            assert peer.albums == {"Parent": {old_id, new_id}, "Child": {new_id}}
        quiet = invoke(argv, env, "scan")
        assert not any(quiet[k] for k in ("uploaded", "failed", "pending")) and not photo.exists()
        assert not state(db)["sync_entries"] and identity(previous) == initial
        assert [p["id"] for p in peer.posts] == ([old_id, new_id] if old else [old_id, new_id, new_id])
        assert set(peer.assets) == {old_id, new_id} and not peer.unexpected
        assert peer.assets[old_id][0] == ORIGINAL and peer.assets[new_id][0] == REPLACEMENT
        return dict(workerSha256=digest(worker.read_bytes()), oldAsset=old_id, replacementAsset=new_id,
                    membership={a: sorted(m) for a, m in peer.albums.items()}, assignments=peer.attempts,
                    posts=peer.posts, refusedScan=observed, quietRestart=quiet, previousFilePreserved=True)


def real_server(worker, old):
    """Keep the original inode outside the inbox and read both originals back from Immich."""
    from immich_server import PERMISSIONS, create_api_keys, disposable_server, png

    with disposable_server() as (root, peer):
        _, (key,) = create_api_keys(peer, PERMISSIONS)
        auth = {"x-api-key": key}
        parent, profile = root / "Parent", root / "profile"
        child = parent / "Child"
        child.mkdir(parents=True)
        photo, previous = child / "photo.png", root / "kept-original.png"
        albums = {p.name: peer.call("POST", "/albums", {"albumName": p.name}, auth)["id"] for p in (parent, child)}

        def memberships():
            return {name: {r["id"] for r in peer.call("POST", "/search/metadata", {"albumIds": [album], "page": 1},
                                                     auth)["assets"]["items"]} for name, album in albums.items()}

        argv = [str(worker), "--profile", str(profile)]
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        env.update(HOME=str(root), XDG_CONFIG_HOME=str(root / "config"), XDG_DATA_HOME=str(root / "data"))
        draft = invoke(argv, env, "describe")
        sources = [dict(path=str(p), mode="uploadAll", albumName=p.name, extensions=[".png"],
                        includeSubdirectories=p == parent, deleteAfterUpload=True) for p in (parent, child)]
        invoke(argv, env, "save", dict(draft, sources=sources, apiKey=key, serverUrl=peer.url,
                                      allowInsecureHttp=True, maxAttempts=1, batchIntervalSeconds=1))
        first, second = png(), png()
        while len(first) != len(second) or first == second:
            second = png()
        photo.write_bytes(first)
        initial = identity(photo)
        with deny_directory_write(photo):
            held = subprocess.run([*argv, "scan"], env=env, text=True, capture_output=True, timeout=40)
            assert held.returncode == 1
            report = json.loads(held.stdout)
            assert report["uploaded"] == report["failed"] == 1 and identity(photo) == initial
        row, = state(profile / "active/sync-state.db")["sync_entries"]
        first_id = row["asset_id"]
        assert memberships() == {"Parent": {first_id}, "Child": set()}
        photo.rename(previous)
        photo.write_bytes(second)
        os.utime(photo, ns=(initial[2], initial[2]))
        replacement = identity(photo)
        assert replacement[:2] != initial[:2] and replacement[2] == initial[2]
        assert invoke(argv, env, "scan")["uploaded"] == 1 and not photo.exists()
        quiet = invoke(argv, env, "scan")
        assert not any(quiet[k] for k in ("uploaded", "failed", "pending"))
        after = memberships()
        second_id, = after["Parent"] - {first_id}
        assert after == {"Parent": {first_id, second_id}, "Child": {first_id if old else second_id}}
        for asset, expected in ((first_id, first), (second_id, second)):
            assert peer.call("GET", f"/assets/{asset}/original", headers=auth, raw=True) == expected
        assert not state(profile / "active/sync-state.db")["sync_entries"] and identity(previous) == initial
        return dict(workerSha256=digest(worker.read_bytes()), server=peer.call("GET", "/server/version", headers=auth),
                    oldAsset=first_id, replacementAsset=second_id, originalDigests=[digest(first), digest(second)],
                    membership={a: sorted(m) for a, m in after.items()}, previousFilePreserved=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--old-package", action="store_true")
    parser.add_argument("--real-immich", action="store_true", help="use a disposable Immich instance on Linux")
    args = parser.parse_args()
    if args.real_immich:
        result = real_server(args.worker.resolve(), args.old_package)
    else:
        with tempfile.TemporaryDirectory(prefix="ifw-cleanup-albums-") as root:
            result = trial(args.worker, Path(root), old=args.old_package)
    print(json.dumps(result, indent=2))
