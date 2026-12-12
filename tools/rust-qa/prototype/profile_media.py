"""Protect Linux profile data from an independent watcher's media and cleanup settings."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import threading

FLOW = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))


class Peer(ThreadingHTTPServer):
    connections = 0

    def get_request(self):
        client = super().get_request()
        self.connections += 1
        return client


def trial(worker, home, peer):
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_DATA_HOME=str(home / "data"),
               XDG_RUNTIME_DIR=str(home), NO_PROXY="127.0.0.1")
    profile = home / "independent"
    donor = home / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
    native = home / "config/immich-folder-watch"
    registry = home / ".local/share/immich-folder-watch-imports"
    current, retired = home / "current", home / "retained"
    default = home / "data/immich-folder-watch-prototype"
    stage = home / "ifw-import-1234-5678"
    for folder in (donor, native, registry, stage / "active", retired, default):
        folder.mkdir(parents=True, mode=0o700)
    original = donor / "config.yaml"
    original.write_bytes(b"logging: {target: journald}\n")
    # Simulate the durable claim after staging but before publishing the new directory.
    (stage / "active/config.yaml").write_bytes(original.read_bytes())
    (registry / "installed-profile-v1.json").write_text(json.dumps({
        "version": 1, "destination": str(current), "retainedDestinations": [str(retired)],
        "stagingName": stage.name
    }))
    alias = home / "alias"
    alias.symlink_to(donor, target_is_directory=True)
    media = donor.with_name("immich-folder-watch-photos")
    media.mkdir()
    photo = media / "original.jpg"
    photo.write_bytes(FLOW["PHOTO"])
    url = f"http://127.0.0.1:{peer.server_port}/api"

    def run(action, draft=None, refused=False):
        result = subprocess.run([worker, "--profile", profile, action], text=True, capture_output=True,
                                input=json.dumps(draft) if draft else "", env=env, timeout=30)
        assert FLOW["KEY"] not in result.stderr + result.stdout
        if refused:
            assert result.returncode == 1 and not result.stdout, action
            assert "separate directories" in json.loads(result.stderr)["error"], (action, result.stderr)
            assert peer.connections == 0 and not peer.uploads
            return
        assert result.returncode == 0, (action, result.stderr)
        return json.loads(result.stdout)

    def snapshot():
        return {p.relative_to(home): (p.stat().st_ino, p.read_bytes() if p.is_file() else None)
                for p in home.rglob("*")}

    draft = dict(run("describe"), serverUrl=url, apiKey=FLOW["KEY"], allowInsecureHttp=True)
    before = snapshot()
    paths = [donor, donor.parent, donor / "missing", alias, native, registry, current, retired, default,
             stage / "active", profile / "backups"]
    for folder in paths:
        source = dict(path=str(folder), mode="uploadAll", extensions=[".yaml"], deleteAfterUpload=True)
        for action in ("save", "check-draft", "apply"):
            run(action, dict(draft, sources=[source]), refused=True)
        assert snapshot() == before

    # A worker upgraded from an earlier build may already have saved the dangerous source.
    config = profile / "active/config.yaml"
    config.write_text(json.dumps({
        "immich": {"serverApiUrl": url, "apiKey": FLOW["KEY"], "allowInsecureHttp": True},
        "watch": {"sources": [{"path": str(donor), "syncMode": "uploadAll",
                              "extensions": [".yaml"], "deleteAfterUpload": True}]}
    }))
    saved = snapshot()
    for action in ("scan", "watch", "export-for-dotnet"):
        run(action, refused=True)
        assert snapshot() == saved

    # The user can fix the draft. A sibling with the same prefix remains usable.
    run("save", dict(run("describe"), sources=[dict(path=str(media), mode="uploadAll", extensions=[".jpg"])]))
    assert run("scan")["uploaded"] == 1
    assert run("scan")["unchanged"] == 1
    assert peer.uploads == [photo.read_bytes()] == [FLOW["PHOTO"]]
    assert snapshot()[original.relative_to(home)] == before[original.relative_to(home)]
    return dict(refusedFolders=len(paths), blockedSavedActions=3, requestsBeforeCorrection=0,
                originalPreserved=True, siblingUploads=len(peer.uploads))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    if sys.platform != "linux" or Path("/.flatpak-info").exists():
        parser.error("Use a portable Linux worker outside Flatpak.")
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="ifw-media-") as root, Peer(("127.0.0.1", 0), FLOW["Peer"]) as peer:
        peer.uploads = []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            result = trial(worker, Path(root).resolve(), peer)
            with worker.open("rb") as binary:
                result["workerSha256"] = hashlib.file_digest(binary, "sha256").hexdigest()
            print(json.dumps(result, indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
