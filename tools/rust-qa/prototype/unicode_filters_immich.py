"""Verify the two admitted JPEG originals from the shipping exclusion profile on private Immich."""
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
import unicode_filters as filters


def trial(worker, home, api):
    _, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {"x-api-key": key}
    version = api.call("GET", "/server/version", headers=headers)
    assert tuple(version[k] for k in ("major", "minor", "patch")) == (3, 4, 2)
    media, profile = home / "synthetic-media", home / "profile"
    originals = {}
    for name in sorted(filters.ALLOWED | filters.EXCLUDED):
        path = media / name
        path.parent.mkdir(parents=True, exist_ok=True)
        color = tuple(hashlib.sha256(name.encode()).digest()[:3])
        Image.new("RGB", (8, 8), color).save(path, "JPEG")
        originals[name] = path.read_bytes()
    assert len(set(originals.values())) == len(originals)
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}

    def run(action, draft=None):
        process = subprocess.run([worker, "--profile", profile, action], capture_output=True,
                                 encoding="utf-8", input=None if draft is None else json.dumps(draft),
                                 env=env, timeout=60, check=True)
        assert key not in process.stdout + process.stderr
        return json.loads(process.stdout)

    run("describe")
    config = profile / "active/config.yaml"
    config.write_bytes((filters.HERE / "dotnet/filter-profile.yaml").read_bytes())
    run("save", dict(run("describe"), serverUrl=api.url, apiKey=key))
    yaml = config.read_bytes()
    first, restart = run("scan"), run("scan")
    assert (first["uploaded"], first["failed"], restart["uploaded"], restart["unchanged"], restart["failed"]) == (2, 0, 0, 2, 0)
    assert config.read_bytes() == yaml
    with closing(sqlite3.connect((profile / "active/sync-state.db").as_uri() + "?mode=ro", uri=True)) as db:
        rows = dict(db.execute("SELECT relative_path, asset_id FROM sync_entries"))
    assert rows.keys() == filters.ALLOWED
    inventory = api.call("POST", "/search/metadata", {"size": 100, "page": 1}, headers)["assets"]
    assert not inventory["nextPage"] and {row["id"] for row in inventory["items"]} == set(rows.values())
    for name, asset in rows.items():
        assert api.call("GET", "/assets/" + asset + "/original", headers=headers, raw=True) == originals[name]
    assert all((media / name).read_bytes() == body for name, body in originals.items())
    return {"server": version, "image": immich_server.SERVER, "workerSha256": hashlib.sha256(worker.read_bytes()).hexdigest(),
            "serverOriginals": rows, "unchangedAfterRestart": restart["unchanged"], "retainedLocalFiles": len(originals)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with immich_server.disposable_server() as (home, api):
        report = trial(args.worker.resolve(), home, api)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
