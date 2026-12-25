"""Verify uploads and album membership for a parent and child source on private Immich."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess

from PIL import Image

import immich_server
from large_album_unassign_immich import inventory


def observe(worker, root, api, key, order, old):
    profile, media = root / "profile", root / "Pictures"
    child = media / "Camera"
    child.mkdir(parents=True)
    paths = [media / "root.jpg", child / "both.jpg", child / "parent-only.png"]
    for path in paths:
        color = hashlib.sha256(f"{order}/{path.name}".encode()).digest()[:3]
        Image.new("RGB", (10, 10), tuple(color)).save(path)
    originals = {p.name: p.read_bytes() for p in paths}
    native_ids = {p.name: p.stat().st_ino for p in paths}
    headers = {"x-api-key": key}
    albums = {}
    for name in ("Parent", "Child"):
        title = f"{name} {order}"
        albums[title] = api.call("POST", "/albums", {"albumName": title}, headers)["id"]
    parent_title, child_title = albums.keys()
    broad = dict(path=str(media), includeSubdirectories=True, albumName=parent_title,
                 extensions=[".jpg", ".png"], mode="uploadAll")
    narrow = dict(path=str(child), includeSubdirectories=False, albumName=child_title,
                  extensions=[".jpg"], mode="uploadAll")
    sources = [broad, narrow] if order == "parent-first" else [narrow, broad]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(root), XDG_DATA_HOME=str(root / "data"), XDG_CONFIG_HOME=str(root / "config"))

    def run(verb, draft=None):
        response = subprocess.run([worker, "--profile", profile, verb], env=env, text=True,
                                  input=json.dumps(draft) if draft is not None else None,
                                  capture_output=True, check=True, timeout=90)
        assert key not in response.stdout + response.stderr
        return json.loads(response.stdout)

    def mappings():
        database = profile / "active/sync-state.db"
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            return [(row, Path(folder).name, relative, asset) for row, folder, relative, asset in db.execute(
                "SELECT rowid, source_path, relative_path, asset_id FROM sync_entries ORDER BY rowid")]

    def members():
        return {name: sorted(inventory(api, headers, album)) for name, album in albums.items()}

    run("save", dict(run("describe"), sources=sources, serverUrl=api.url, apiKey=key,
                     allowInsecureHttp=True, batchIntervalSeconds=1))
    first = run("scan")
    assert first["uploaded"] == (4 if old else 3) and not first["failed"], first
    before = mappings()
    ids = {Path(relative).name: asset for _, _, relative, asset in before}
    assert ids.keys() == originals.keys() and len(set(ids.values())) == 3
    owner = "Pictures" if order == "parent-first" else "Camera"
    assert {folder for _, folder, rel, _ in before if Path(rel).name == "both.jpg"} == (
        {"Pictures", "Camera"} if old else {owner})
    assert len(before) == (4 if old else 3)
    first_members = members()
    expected = {parent_title: {ids["root.jpg"], ids["parent-only.png"]}, child_title: set()}
    expected[sources[0]["albumName"]].add(ids["both.jpg"])
    if old:
        expected[sources[1]["albumName"]].add(ids["both.jpg"])
    assert first_members == {n: sorted(v) for n, v in expected.items()}, first_members
    restart = run("scan")
    assert not (restart["uploaded"] or restart["failed"]), restart
    assert mappings() == before
    final = members()
    assert final == {parent_title: sorted(ids.values()), child_title: [ids["both.jpg"]]}, final
    for path in paths:
        asset = ids[path.name]
        assert api.call("GET", "/assets/" + asset + "/original", headers=headers, raw=True) == originals[path.name]
        assert path.stat().st_ino == native_ids[path.name] and path.read_bytes() == originals[path.name]
    return {"uploads": first["uploaded"], "uploadsAfterRestart": restart["uploaded"], "mappings": before,
            "firstMemberships": first_members, "membershipsAfterRestart": final}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect-duplicate", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with immich_server.disposable_server() as (root, api):
        _, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
        version = api.call("GET", "/server/version", headers={"x-api-key": key})
        assert tuple(version[k] for k in ("major", "minor", "patch")) == (3, 4, 2)
        trials = {order: observe(worker, root / order, api, key, order, args.expect_duplicate)
                  for order in ("parent-first", "child-first")}
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps({"server": version, "image": immich_server.SERVER,
                           "workerSha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
                           "orders": trials}, indent=2) + "\n")
